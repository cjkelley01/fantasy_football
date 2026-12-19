"""Read one compatible, retained baseline for the manager briefing."""

import hashlib

from pydantic import ValidationError

from fantasy_football.app.background import BackgroundRunStore
from fantasy_football.app.contracts import (
    BackgroundRunRecord,
    BaselineAnalysisRequest,
    BaselineAnalysisResult,
    ContractModel,
    ProjectedBaselineRequest,
    SnapshotListQuery,
    SnapshotSelector,
    SnapshotSummary,
)
from fantasy_football.app.service import ApplicationService, ApplicationServiceError, _sha256


class SharedForecast(ContractModel):
    snapshot: SnapshotSummary
    run: BackgroundRunRecord
    result: BaselineAnalysisResult


def shared_forecast(
    service: ApplicationService, store: BackgroundRunStore, selector: SnapshotSelector,
    *, exact_run_id: str | None = None,
) -> SharedForecast | None:
    snapshots = service.list_snapshots(SnapshotListQuery(
        league_id=selector.league_id, season=selector.season,
    ))
    snapshot_by_id = {item.snapshot_id: item for item in snapshots}
    active = snapshot_by_id.get(selector.snapshot_id)
    if active is None or active.league_id != selector.league_id or active.season != selector.season:
        raise ApplicationServiceError(
            "shared_forecast_snapshot_unavailable", "invalid_request",
            "The selected snapshot is unavailable for this league and season.",
        )
    eligible = {
        item.snapshot_id: item for item in snapshots
        if item.league_id == active.league_id and item.season == active.season
        and (item.snapshot_id == active.snapshot_id or item.published_at_utc < active.published_at_utc)
    }
    rows = [
        row for row in store.retained_baselines()
        if row["snapshot_id"] in eligible
        and (exact_run_id is None or row["run_id"] == exact_run_id)
    ]
    rows.sort(key=lambda row: (
        row["snapshot_id"] == active.snapshot_id,
        eligible[row["snapshot_id"]].published_at_utc,
    ), reverse=True)
    for row in rows:
        source = eligible[row["snapshot_id"]]
        try:
            request = BaselineAnalysisRequest.model_validate_json(row["request_json"])
        except ValidationError:
            continue
        if (
            row["request_sha256"] != hashlib.sha256(row["request_json"].encode()).hexdigest()
            or request.snapshot.snapshot_id != source.snapshot_id
            or request.snapshot.league_id not in (None, source.league_id)
            or request.snapshot.season not in (None, source.season)
        ):
            continue
        simulation = request.simulation
        policy = ProjectedBaselineRequest(snapshot=request.snapshot, canonical_sha256=source.canonical_sha256)
        if (
            simulation.ir_policy != policy.ir_policy
            or simulation.waiver_boundary != policy.waiver_boundary
            or simulation.reject_incomplete_valuations != policy.reject_incomplete_valuations
            or simulation.standings_fallback_seed != policy.standings_fallback_seed
            or not simulation.require_complete
            or simulation.path_count != request.precision.maximum_paths
        ):
            continue
        try:
            retained = store.result(row["run_id"])
            result = BaselineAnalysisResult.model_validate(retained.result)
        except ValidationError:
            continue
        except ApplicationServiceError as error:
            if error.code not in {"run_not_found", "run_expired", "result_not_available"}:
                raise
            continue
        run = retained.run
        if run.request_sha256 != row["request_sha256"] or run.finished_at_utc is None:
            continue
        provenance = result.provenance
        model = service._model(request.outcome_model)
        if (
            provenance.snapshot_id != source.snapshot_id
            or provenance.canonical_sha256 != source.canonical_sha256
            or provenance.effective_request_sha256 != _sha256(request.model_dump(mode="json"))
            or provenance.model_id != model.model_id
            or provenance.model_parameters != model.parameters
            or provenance.master_seed != simulation.master_seed
            or provenance.first_path_index != simulation.first_path_index
            or provenance.requested_path_count != result.requested_paths
            or not 0 < result.completed_paths == result.requested_paths <= simulation.path_count
            or result.incomplete_paths
        ):
            continue
        if simulation.use_observed_current_week_lineup:
            live = service.inspect_snapshot(request.snapshot).live_scoring
            if live is not None and not live.partial_week_simulation_required:
                continue
        else:
            loaded = service._load(request.snapshot)
            try:
                state = service.baseline_overflow_initial_state(loaded, request)
            except ApplicationServiceError as error:
                if error.code != "baseline_observed_overflow_unverified":
                    raise
                continue
            identity = service.baseline_overflow_identity(loaded, request, state)
            if identity is not None and identity != (
                provenance.simulation_config_sha256,
                provenance.engine_run_identity_sha256,
                result.precision_config_sha256,
            ):
                continue
        return SharedForecast(snapshot=source, run=run, result=result)
    return None
