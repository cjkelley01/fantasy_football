"""Offline compatibility assessment for one explicit, source-bound timed trade."""

import sqlite3
from dataclasses import replace

from pydantic import ValidationError

from ..effective_trades import (
    EffectiveTradeError,
    TradeTransfer,
    inspect_trade_timing,
    resolve_effective_trades,
    validate_transfers,
)
from ..monte_carlo import monte_carlo_run_identity, simulation_configuration_fingerprint
from ..monte_carlo_precision import precision_configuration_fingerprint
from ..scenario_evaluator import effective_trade_scenario_digest
from ..snapshot_store import SnapshotStoreError
from .add_drop_compatibility import (
    CompatibilityDisposition,
    TransactionCompatibility,
    _compare_published_dependencies,
    _request_digest,
    _simulation_changes,
)
from .background import BackgroundRunStore
from .contracts import ManualScenarioRequest, ManualScenarioResult
from .service import (
    ApplicationService,
    ApplicationServiceError,
    _manual_scenario,
    build_run_identity,
)


def _timed_trade(request):
    timeline = request.scenario.effective_trades
    if len(timeline) != 1 or timeline[0].selected_week is None:
        return None
    proposed = timeline[0]
    teams = {
        team
        for move in proposed.transfers
        for team in (move.from_team_id, move.to_team_id)
    }
    if None in teams or len(teams) != 2:
        return None
    return proposed, teams


def _preflight(service, loaded, request, proposed):
    snapshot = loaded.snapshot
    rules = snapshot.rules.trades
    if not rules.enabled or (
        rules.deadline_utc and snapshot.retrieval_finished_at_utc > rules.deadline_utc
    ):
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "trade_disabled_or_deadline_passed",
        )
    if rules.trade_limit is not None:
        return None, (
            CompatibilityDisposition.UNSUPPORTED,
            "remaining_trade_limit_unverified",
        )
    transfers = tuple(
        TradeTransfer(move.player_id, move.from_team_id, move.to_team_id)
        for move in proposed.transfers
    )
    try:
        validate_transfers(
            {entry.player_id: entry.team_id for entry in snapshot.roster_entries},
            {team.team_id for team in snapshot.teams},
            transfers,
        )
    except EffectiveTradeError:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "trade_ownership_or_legs_invalid",
        )
    try:
        weeks, eligibility = inspect_trade_timing(
            snapshot, tuple(row.response for row in loaded.raw_sources)
        )
    except EffectiveTradeError:
        return None, (
            CompatibilityDisposition.INSUFFICIENT,
            "trade_timing_evidence_unverified",
        )
    if any(move.player_id not in eligibility for move in transfers):
        return None, (
            CompatibilityDisposition.INSUFFICIENT,
            "trade_player_eligibility_unverified",
        )
    try:
        trades = resolve_effective_trades(
            snapshot, ((proposed.selected_week, transfers),), weeks, eligibility
        )
    except EffectiveTradeError:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "trade_week_no_longer_eligible",
        )
    try:
        configuration = request.simulation.model_copy(
            update={"use_observed_current_week_lineup": True}
        )
        simulation = service._simulation(configuration, loaded=loaded)
        precision = service._precision(request.precision)
        service._validate_precision_paths(simulation, precision)
    except ApplicationServiceError as exc:
        disposition = (
            CompatibilityDisposition.INVALID_TRANSACTION
            if exc.category == "invalid_request"
            else CompatibilityDisposition.UNSUPPORTED
        )
        return None, (disposition, exc.code)
    if simulation.partial_week is None:
        return None, (
            CompatibilityDisposition.UNSUPPORTED,
            "observed_week_evidence_required",
        )
    try:
        state = service._validated_timed_trade_state(
            loaded,
            request,
            _manual_scenario(request.scenario),
            simulation,
            trades,
        )
    except ValueError:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "trade_roster_or_explicit_intent_invalid",
        )
    baseline = replace(simulation, initial_evolving_state=state)
    return (
        state,
        baseline,
        replace(baseline, effective_trades=trades),
        precision,
    ), None


def _trade_changes(old, new, old_move, new_move):
    reasons = list(_simulation_changes(old, new))
    old_trade, old_teams = old_move
    new_trade, new_teams = new_move
    if old_teams != new_teams:
        reasons.append("trade_participants_changed")
    if old_trade.transfers != new_trade.transfers:
        reasons.append("trade_legs_changed")
    if old_trade.selected_week != new_trade.selected_week:
        reasons.append("trade_effective_week_changed")
    if (
        old.scenario.changes,
        old.scenario.protected_players,
        old.scenario.scenario_id,
    ) != (
        new.scenario.changes,
        new.scenario.protected_players,
        new.scenario.scenario_id,
    ):
        reasons.append("trade_scenario_intent_changed")
    if old.precision != new.precision:
        reasons.append("precision_or_coverage_requirements_changed")
    return tuple(reasons)


def assess_timed_trade(
    service: ApplicationService,
    requested: ManualScenarioRequest,
    reference: ManualScenarioRequest | str,
    *,
    retained_store: BackgroundRunStore | None = None,
    observation_id: int | None = None,
) -> TransactionCompatibility:
    """Assess one explicit two-team timed trade without executing any season paths."""
    retained_run = reference if isinstance(reference, str) else None
    result = TransactionCompatibility(
        CompatibilityDisposition.INSUFFICIENT,
        (),
        _request_digest(requested),
        requested.snapshot.snapshot_id,
        retained_run_id=retained_run,
    )

    def finish(disposition, *reasons):
        return replace(result, disposition=disposition, reasons=reasons)

    if retained_run is not None:
        if retained_store is None:
            return finish(
                CompatibilityDisposition.INSUFFICIENT, "retained_store_required"
            )
        try:
            reference = retained_store.retained_manual_scenario_request(retained_run)
        except (ApplicationServiceError, ValidationError, sqlite3.Error):
            return finish(
                CompatibilityDisposition.INSUFFICIENT, "retained_request_unverified"
            )
    if requested.mixed_plan is not None or reference.mixed_plan is not None:
        return finish(CompatibilityDisposition.UNSUPPORTED, "mixed_plan_compatibility_unverified")
    old_move, new_move = _timed_trade(reference), _timed_trade(requested)
    if old_move is None or new_move is None:
        return finish(
            CompatibilityDisposition.UNSUPPORTED,
            "single_explicit_two_team_timed_trade_required",
        )
    reference_digest = _request_digest(reference)
    result = replace(
        result,
        reference_request_sha256=reference_digest,
        reference_snapshot_id=reference.snapshot.snapshot_id,
        exact_request_identity=reference_digest == result.current_request_sha256,
    )
    try:
        old, new = service._load(reference.snapshot), service._load(requested.snapshot)
    except (SnapshotStoreError, ApplicationServiceError):
        return finish(
            CompatibilityDisposition.INSUFFICIENT,
            "snapshot_identity_or_evidence_unverified",
        )
    same_source = old.metadata.snapshot_id == new.metadata.snapshot_id
    result = replace(
        result,
        same_source=same_source,
        current_canonical_sha256=new.metadata.canonical_sha256,
        reference_canonical_sha256=old.metadata.canonical_sha256,
        retained_source_relation=(
            (
                "same_source"
                if same_source
                else "earlier_source"
                if old.metadata.published_at_utc < new.metadata.published_at_utc
                else "not_earlier"
            )
            if retained_run
            else None
        ),
    )
    if (old.snapshot.league_id, old.snapshot.season) != (
        new.snapshot.league_id,
        new.snapshot.season,
    ):
        return finish(
            CompatibilityDisposition.UNSUPPORTED, "snapshot_scope_incompatible"
        )
    current, failure = _preflight(service, new, requested, new_move[0])
    if failure:
        return finish(failure[0], failure[1])
    previous = None
    retention_reason = "exact_request_matches_no_retained_result"
    if retained_run:
        if result.exact_request_identity and same_source:
            previous = current
        else:
            previous, failure = _preflight(service, old, reference, old_move[0])
        if previous is None:
            retention_reason = "retained_reference_scope_unverified"
        else:
            coverage, retention_reason = _retained_trade(
                service,
                retained_store,
                retained_run,
                reference,
                old,
                previous,
                old_move[1],
            )
            result = replace(
                result,
                retained_coverage_complete=coverage,
                retained_identity_verified=coverage is not None,
            )
    reasons = _trade_changes(reference, requested, old_move, new_move)
    if reasons:
        return finish(CompatibilityDisposition.CHANGED_INPUTS, *reasons)
    if not same_source:
        if previous is None:
            previous, failure = _preflight(service, old, reference, old_move[0])
        if previous is None:
            return finish(
                CompatibilityDisposition.INSUFFICIENT,
                "reference_trade_state_unverified",
            )
        return _compare_published_dependencies(
            result,
            service.dependencies.store,
            observation_id,
            old,
            new,
            previous[0],
            current[0],
            previous[1],
            current[1],
            new_move[1],
        )
    if not result.exact_request_identity:
        return finish(
            CompatibilityDisposition.CHANGED_INPUTS, "exact_request_identity_changed"
        )
    return finish(CompatibilityDisposition.INSUFFICIENT, retention_reason)


def _retained_trade(service, store, run_id, request, loaded, prepared, teams):
    try:
        envelope = store.result(run_id)
        result = ManualScenarioResult.model_validate(envelope.result)
    except (ApplicationServiceError, ValidationError, sqlite3.Error, ValueError):
        return None, "retained_trade_result_unverified"
    provenance = result.provenance
    _, baseline, hypothetical, precision = prepared
    snapshot = loaded.snapshot
    model = service._model(request.outcome_model)
    expected_request = _request_digest(request)
    expected_run = build_run_identity(
        analytical_identity=provenance.application_run.analytical_equivalence_sha256,
        request_identity=expected_request,
        execution_nonce=provenance.application_run.execution_nonce,
        build=envelope.run.build,
    )
    if (
        provenance.snapshot_id != loaded.metadata.snapshot_id
        or envelope.run.snapshot_id != provenance.snapshot_id
        or provenance.canonical_sha256 != loaded.metadata.canonical_sha256
        or provenance.effective_request_sha256 != expected_request
        or result.scenario_id != request.scenario.scenario_id
        or result.scenario_sha256
        != effective_trade_scenario_digest(snapshot, hypothetical.effective_trades)
        or result.affected_team_ids != tuple(sorted(teams))
        or result.baseline_simulation_config_sha256
        != simulation_configuration_fingerprint(snapshot, baseline, model)
        or result.hypothetical_simulation_config_sha256
        != simulation_configuration_fingerprint(snapshot, hypothetical, model)
        or provenance.simulation_config_sha256
        != result.hypothetical_simulation_config_sha256
        or result.baseline_engine_run_identity_sha256
        != monte_carlo_run_identity(snapshot, baseline, model)
        or result.hypothetical_engine_run_identity_sha256
        != monte_carlo_run_identity(snapshot, hypothetical, model)
        or provenance.engine_run_identity_sha256
        != result.hypothetical_engine_run_identity_sha256
        or result.precision_config_sha256
        != precision_configuration_fingerprint(precision)
        or (provenance.model_id, provenance.model_parameters)
        != (model.model_id, model.parameters)
        or (
            provenance.master_seed,
            provenance.first_path_index,
            provenance.requested_path_count,
        )
        != (
            hypothetical.master_seed,
            hypothetical.first_path_index,
            hypothetical.path_count,
        )
        or provenance.application_run != expected_run
        or envelope.run.build != service.build
    ):
        return None, "retained_trade_identity_mismatch"
    team_ids = {team.team_id for team in snapshot.teams}
    full_coverage = (
        result.matched_path_count == hypothetical.path_count
        and len(result.teams) == len(team_ids)
        and {team.team_id for team in result.teams} == team_ids
        and all(
            tuple(place for place, _ in team.final_placements)
            == tuple(range(1, len(team_ids) + 1))
            and all(
                metric.improved_paths + metric.worsened_paths + metric.unchanged_paths
                == result.matched_path_count
                for metric in (
                    team.championship,
                    team.playoff_qualification,
                    *(metric for _, metric in team.final_placements),
                )
            )
            for team in result.teams
        )
    )
    return (
        (True, "retained_trade_achieved_precision_unverified")
        if full_coverage
        else (False, "retained_trade_coverage_insufficient")
    )
