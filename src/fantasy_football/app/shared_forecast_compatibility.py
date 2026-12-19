"""Read-only R5D comparison of one retained shared forecast to a saved publication."""

import sqlite3
from dataclasses import dataclass, replace
from enum import StrEnum

from pydantic import ValidationError

from ..automatic_rosters import AutomaticRosterError, ownership_percentages
from ..canonical.model import LeagueSnapshot
from ..monte_carlo import (
    baseline_configuration_fingerprint_scope,
    monte_carlo_run_identity,
    simulation_configuration_fingerprint,
)
from ..monte_carlo_precision import precision_configuration_fingerprint
from ..settlement_lifecycle import SettlementLifecycle
from ..snapshot_store import SnapshotStoreError
from ..source_changes import SourceChangeError, compare_publication
from .background import BackgroundRunStore
from .contracts import SnapshotSelector
from .service import (
    ApplicationService,
    ApplicationServiceError,
    _saved_championship_structure,
)
from .shared_forecast import SharedForecast, shared_forecast


class SharedForecastDisposition(StrEnum):
    EXACT_CURRENT = "exact_current"
    EARLIER = "earlier_evidence"
    CHANGED = "material_dependencies_changed"
    INSUFFICIENT = "insufficient_evidence"
    UNSUPPORTED = "unsupported_state"


@dataclass(frozen=True, slots=True)
class SharedForecastCompatibility:
    disposition: SharedForecastDisposition
    reason: str
    target_snapshot_id: str
    forecast: SharedForecast | None = None
    publication_receipt_identity: str | None = None
    changed_dependencies: tuple[str, ...] = ()


def _canonical_changes(old: LeagueSnapshot, new: LeagueSnapshot) -> tuple[str, ...]:
    # Compare inputs in canonical order. Source-only identity changes are not
    # evidence of equivalence, even when no modeled dependency is detected.
    groups = (
        (
            "simulation_horizon",
            (old.first_simulation_week, old.final_simulation_week),
            (new.first_simulation_week, new.final_simulation_week),
        ),
        ("scoring_rules", old.rules.scoring, new.rules.scoring),
        ("league_rules", old.rules, new.rules),
        ("standings", old.teams, new.teams),
        (
            "schedule_and_results",
            (old.matchup_periods, old.fantasy_matchups),
            (new.matchup_periods, new.fantasy_matchups),
        ),
        (
            "postseason_rules",
            (old.rules.championship, old.rules.consolation),
            (new.rules.championship, new.rules.consolation),
        ),
        ("player_pool", old.players, new.players),
        ("rosters", old.roster_entries, new.roster_entries),
        ("player_week_inputs", old.player_weeks, new.player_weeks),
        ("live_scoring_inputs", old.live_scoring, new.live_scoring),
    )
    return tuple(name for name, before, after in groups if before != after)


def assess_shared_forecast(
    service: ApplicationService,
    store: BackgroundRunStore,
    target: SnapshotSelector,
    *,
    run_id: str,
    observation_id: int | None = None,
) -> SharedForecastCompatibility:
    """Assess an explicit run without substituting another result or admitting work."""
    D = SharedForecastDisposition
    assessment = SharedForecastCompatibility(D.INSUFFICIENT, "", target.snapshot_id)

    def finish(disposition, reason, **evidence):
        return replace(assessment, disposition=disposition, reason=reason, **evidence)

    try:
        request = store.retained_baseline_request(run_id)
        original = service._load(request.snapshot)
        scope = original.metadata
        selector = SnapshotSelector(
            snapshot_id=scope.snapshot_id,
            league_id=scope.league_id,
            season=scope.season,
        )
        forecast = shared_forecast(service, store, selector, exact_run_id=run_id)
        if forecast is None:
            return finish(D.INSUFFICIENT, "retained_shared_forecast_unverified")
        service.validate_baseline_scoring_boundary(request, original.snapshot)
        initial = service.baseline_overflow_initial_state(original, request)
        simulation = service._simulation(
            request.simulation, loaded=original, initial_state=initial
        )
        model = service._model(request.outcome_model)
        with baseline_configuration_fingerprint_scope(
            original.snapshot, simulation, model
        ):
            fingerprints = (
                simulation_configuration_fingerprint(
                    original.snapshot, simulation, model
                ),
                monte_carlo_run_identity(original.snapshot, simulation, model),
                precision_configuration_fingerprint(
                    service._precision(request.precision)
                ),
            )
        result = forecast.result
        provenance = result.provenance
        if (
            fingerprints
            != (
                provenance.simulation_config_sha256,
                provenance.engine_run_identity_sha256,
                result.precision_config_sha256,
            )
            or provenance.application_run.build != forecast.run.build
        ):
            return finish(D.INSUFFICIENT, "retained_forecast_identity_mismatch")
    except ApplicationServiceError as exc:
        return finish(
            D.UNSUPPORTED
            if exc.category == "unsupported_configuration"
            else D.INSUFFICIENT,
            exc.code,
        )
    except (SnapshotStoreError, sqlite3.Error, ValidationError, AutomaticRosterError):
        return finish(D.INSUFFICIENT, "retained_forecast_evidence_unverified")

    assessment = replace(assessment, forecast=forecast)
    snapshots = service.dependencies.store
    try:
        current = service._load(target)
        if (current.metadata.league_id, current.metadata.season) != (
            scope.league_id,
            scope.season,
        ):
            return finish(D.UNSUPPORTED, "snapshot_scope_incompatible")
        if snapshots.newest_metadata(scope.league_id, scope.season) != current.metadata:
            return finish(D.INSUFFICIENT, "target_is_not_latest_publication")
        current_request = request.model_copy(update={"snapshot": target})
        service.validate_baseline_scoring_boundary(current_request, current.snapshot)
        initial = service.baseline_overflow_initial_state(current, current_request)
        current_simulation = service._simulation(
            request.simulation, loaded=current, initial_state=initial
        )
    except ApplicationServiceError as exc:
        return finish(
            D.UNSUPPORTED
            if exc.category == "unsupported_configuration"
            else D.INSUFFICIENT,
            exc.code,
        )
    except (SnapshotStoreError, sqlite3.Error, AutomaticRosterError):
        return finish(D.INSUFFICIENT, "target_source_evidence_unverified")

    structure = _saved_championship_structure(current.snapshot)
    if structure is None or structure.routing != "fixed":
        return finish(D.UNSUPPORTED, "championship_structure_unavailable")
    if result.incomplete_capabilities:
        return finish(D.UNSUPPORTED, "retained_forecast_capabilities_incomplete")
    if scope == current.metadata:
        return finish(D.EXACT_CURRENT, "exact_current_retained_forecast")
    if observation_id is None:
        return finish(D.INSUFFICIENT, "verified_publication_lineage_required")

    try:
        comparison = compare_publication(SettlementLifecycle(snapshots), observation_id)
        if (
            comparison.prior_snapshot_id,
            comparison.prior_canonical_sha256,
            comparison.current_snapshot_id,
            comparison.current_canonical_sha256,
        ) != (
            scope.snapshot_id,
            scope.canonical_sha256,
            current.metadata.snapshot_id,
            current.metadata.canonical_sha256,
        ):
            return finish(D.INSUFFICIENT, "publication_pair_mismatch")
        ownership_changed = ownership_percentages(
            original.snapshot, simulation.transaction_policy.automatic_rosters
        ) != ownership_percentages(
            current.snapshot, current_simulation.transaction_policy.automatic_rosters
        )
    except (SourceChangeError, SnapshotStoreError, sqlite3.Error, AutomaticRosterError):
        return finish(D.INSUFFICIENT, "publication_lineage_or_dependencies_unverified")

    changes = _canonical_changes(original.snapshot, current.snapshot)
    if ownership_changed:
        changes += ("automatic_manager_percent_owned",)
    changes = tuple(
        dict.fromkeys(
            (*changes, *(event.category.value for event in comparison.events))
        )
    )
    evidence = {
        "publication_receipt_identity": comparison.publication_receipt_identity,
        "changed_dependencies": changes,
    }
    if changes:
        return finish(D.CHANGED, "cross_snapshot_reuse_unapproved", **evidence)
    if comparison.limitations or comparison.game_state_issues:
        return finish(D.INSUFFICIENT, "dependency_coverage_incomplete", **evidence)
    return finish(D.EARLIER, "cross_snapshot_reuse_unapproved", **evidence)
