"""Read-only compatibility for one explicit drop-and-acquire action search."""

import sqlite3
from dataclasses import dataclass, replace
from enum import StrEnum

from pydantic import ValidationError

from ..acquisition_candidates import (
    AcquisitionCandidateError,
    AcquisitionDisposition,
    ImmediateAcquisitionSearchConfiguration,
    enumerate_immediate_acquisition_candidates,
)
from ..automatic_rosters import AutomaticRosterError, ownership_percentages
from ..canonical.validation import authoritative_current_matchup_period_scoring_weeks
from ..evolving_state import AcquisitionAvailability, TransactionStateError
from ..live_scoring import has_safe_v1_boundary
from ..monte_carlo import monte_carlo_run_identity, simulation_configuration_fingerprint
from ..settlement_lifecycle import SettlementLifecycle
from ..snapshot_store import SnapshotStoreError
from ..source_changes import SourceChangeError, compare_publication
from ..weekly_transactions import WaiverBoundaryPolicy
from .background import BackgroundRunStore
from .contracts import ActionSearchRequest, ActionSearchResult
from .service import (
    ApplicationService,
    ApplicationServiceError,
    _sha256,
    build_run_identity,
)


class CompatibilityDisposition(StrEnum):
    EXACT_REUSE_ELIGIBLE = "exact_reuse_eligible"
    CHANGED_INPUTS = "changed_analytical_inputs"
    POTENTIAL_IMPACT = "potential_analytical_impact"
    INSUFFICIENT = "insufficient_evidence"
    UNSUPPORTED = "unsupported_analytical_state"
    INVALID_TRANSACTION = "invalid_transaction_request"


@dataclass(frozen=True, slots=True)
class RetainedAddDrop:
    store: BackgroundRunStore
    run_id: str
    candidate_id: str


@dataclass(frozen=True, slots=True)
class TransactionCompatibility:
    disposition: CompatibilityDisposition
    reasons: tuple[str, ...]
    current_request_sha256: str
    current_snapshot_id: str
    reference_request_sha256: str | None = None
    reference_snapshot_id: str | None = None
    exact_request_identity: bool = False
    same_source: bool = False
    retained_run_id: str | None = None
    retained_candidate_id: str | None = None
    retained_precision_reached: bool | None = None
    retained_coverage_complete: bool | None = None
    retained_identity_verified: bool = False
    retained_source_relation: str | None = None
    current_canonical_sha256: str | None = None
    reference_canonical_sha256: str | None = None
    publication_receipt_identity: str | None = None


AddDropCompatibility = TransactionCompatibility


def _request_digest(request):
    return _sha256(request.model_dump(mode="json"))


def _single_pair(request):
    scope = request.candidate_search
    if (
        scope.action_families != ("acquisition",)
        or scope.action_orderings != ("standalone_acquisition",)
        or len(scope.acquisition_player_ids) != 1
        or len(scope.eligible_drop_player_ids or ()) != 1
        or scope.counterparty_team_ids
        or scope.tradeable_player_ids
        or scope.trade_shapes
    ):
        return None
    return (
        scope.requesting_team_id,
        scope.acquisition_player_ids[0],
        scope.eligible_drop_player_ids[0],
    )


def _validate_move(service, loaded, request, pair):
    team, acquisition, drop = pair
    snapshot = loaded.snapshot
    live = snapshot.live_scoring
    if (
        request.simulation.use_observed_current_week_lineup
        or live is None
        or live.partial_week_simulation_required
        or live.current_scoring_period != snapshot.first_simulation_week
        or not has_safe_v1_boundary(
            live,
            authoritative_current_matchup_period_scoring_weeks=(
                authoritative_current_matchup_period_scoring_weeks(snapshot)
            ),
        )
    ):
        return None, (
            CompatibilityDisposition.UNSUPPORTED,
            "verified_full_week_boundary_required",
        )
    state, overflow = service._action_search_state(loaded, request)
    owners = {entry.player_id: entry.team_id for entry in state.roster_entries}
    if team not in {row.team_id for row in snapshot.teams} or acquisition == drop:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "invalid_add_drop_identity",
        )
    if owners.get(drop) != team:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "drop_player_not_owned",
        )
    if acquisition in owners:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "acquisition_player_already_owned",
        )
    if drop in request.candidate_search.protected_player_ids:
        return None, (
            CompatibilityDisposition.INVALID_TRANSACTION,
            "drop_player_protected",
        )
    if acquisition not in {player.player_id for player in snapshot.players}:
        return None, (
            CompatibilityDisposition.INSUFFICIENT,
            "acquisition_player_evidence_missing",
        )
    filters = request.candidate_search.acquisition_status_filter
    configuration = ImmediateAcquisitionSearchConfiguration(
        team,
        (acquisition,),
        (drop,),
        acquisition_status_filter=None
        if filters is None
        else tuple(AcquisitionAvailability(item) for item in filters),
        waiver_boundary=WaiverBoundaryPolicy(request.candidate_search.waiver_boundary),
    )
    choices = enumerate_immediate_acquisition_candidates(snapshot, state, configuration)
    matching_ids = {
        item.candidate_id
        for item in choices.candidates
        if item.dropped_player_id == drop
        and item.resulting_state is not None
        and item.disposition
        in {
            AcquisitionDisposition.AUTHORIZED_IMMEDIATE,
            AcquisitionDisposition.CONDITIONAL_WAIVER,
        }
    }
    if not matching_ids:
        indeterminate = any(
            item.disposition is AcquisitionDisposition.UNRESOLVED
            for item in choices.candidates
        )
        return None, (
            CompatibilityDisposition.INSUFFICIENT
            if indeterminate
            else CompatibilityDisposition.INVALID_TRANSACTION,
            "add_drop_authority_unresolved"
            if indeterminate
            else "add_drop_not_eligible",
        )
    simulation = service._simulation(
        request.simulation, loaded=loaded, initial_state=state if overflow else None
    )
    return (state, simulation, matching_ids), None


def _request_changes(old, new, old_pair, new_pair):
    reasons = [
        reason
        for prior, current, reason in zip(
            old_pair,
            new_pair,
            (
                "requesting_team_changed",
                "acquisition_player_changed",
                "drop_player_changed",
            ),
            strict=True,
        )
        if prior != current
    ]
    if old.candidate_search != new.candidate_search and not reasons:
        reasons.append("candidate_policy_changed")
    reasons.extend(_simulation_changes(old, new))
    if (old.sampling, old.evaluation_mode) != (new.sampling, new.evaluation_mode):
        reasons.append("precision_or_coverage_requirements_changed")
    if (old.resources, old.response_candidate_limit) != (
        new.resources,
        new.response_candidate_limit,
    ):
        reasons.append("request_execution_or_presentation_changed")
    return tuple(reasons)


def _simulation_changes(old, new):
    reasons = []
    if (
        old.simulation.master_seed,
        old.simulation.first_path_index,
        old.simulation.path_count,
    ) != (
        new.simulation.master_seed,
        new.simulation.first_path_index,
        new.simulation.path_count,
    ):
        reasons.append("seed_or_path_identity_changed")
    excluded = {"master_seed", "first_path_index", "path_count"}
    if (
        old.simulation.model_dump(exclude=excluded)
        != new.simulation.model_dump(exclude=excluded)
        or old.outcome_model != new.outcome_model
    ):
        reasons.append("analytical_configuration_changed")
    return tuple(reasons)


def _source_dependencies(old, new, old_state, new_state, teams):
    before, after = old.snapshot, new.snapshot
    reasons = []
    for label, requesting in (
        ("requesting_roster_changed", True),
        ("other_manager_roster_changed", False),
    ):
        if tuple(
            row for row in before.roster_entries if (row.team_id in teams) == requesting
        ) != tuple(
            row for row in after.roster_entries if (row.team_id in teams) == requesting
        ):
            reasons.append(label)
    for reason, left, right in (
        ("availability_changed", old_state.availability, new_state.availability),
        (
            "waiver_priority_changed",
            old_state.current_waiver_priority,
            new_state.current_waiver_priority,
        ),
        (
            "transaction_history_or_counts_changed",
            (
                old_state.ledger,
                old_state.initial_window_waiver_priority,
                old_state.season_acquisition_counts,
                old_state.matchup_acquisition_counts,
            ),
            (
                new_state.ledger,
                new_state.initial_window_waiver_priority,
                new_state.season_acquisition_counts,
                new_state.matchup_acquisition_counts,
            ),
        ),
        (
            "ir_or_injury_evidence_changed",
            old_state.ir_eligibility_evidence,
            new_state.ir_eligibility_evidence,
        ),
        (
            "league_rules_or_permissions_changed",
            (before.rules, before.rule_gaps),
            (after.rules, after.rule_gaps),
        ),
        (
            "schedule_scoring_or_standings_changed",
            (
                before.matchup_periods,
                before.fantasy_matchups,
                before.nfl_games,
                before.teams,
                before.live_scoring,
            ),
            (
                after.matchup_periods,
                after.fantasy_matchups,
                after.nfl_games,
                after.teams,
                after.live_scoring,
            ),
        ),
    ):
        if left != right:
            reasons.append(reason)
    return tuple(reasons)


def assess_add_drop(
    service: ApplicationService,
    requested: ActionSearchRequest,
    reference: ActionSearchRequest | RetainedAddDrop,
    *,
    observation_id: int | None = None,
) -> AddDropCompatibility:
    """Assess compatibility only. This function never submits, computes or caches a simulation."""
    result = AddDropCompatibility(
        CompatibilityDisposition.INSUFFICIENT,
        (),
        _request_digest(requested),
        requested.snapshot.snapshot_id,
    )

    def finish(disposition, *reasons):
        return replace(result, disposition=disposition, reasons=reasons)

    retained = reference if isinstance(reference, RetainedAddDrop) else None
    if retained:
        result = replace(
            result,
            retained_run_id=retained.run_id,
            retained_candidate_id=retained.candidate_id,
        )
        try:
            reference = retained.store.retained_action_search_request(retained.run_id)
        except (ApplicationServiceError, ValidationError, sqlite3.Error):
            return finish(
                CompatibilityDisposition.INSUFFICIENT, "retained_request_unverified"
            )
    requested_pair, reference_pair = _single_pair(requested), _single_pair(reference)
    if requested_pair is None or reference_pair is None:
        return finish(
            CompatibilityDisposition.UNSUPPORTED,
            "explicit_standalone_add_drop_required",
        )
    result = replace(
        result,
        reference_request_sha256=_request_digest(reference),
        reference_snapshot_id=reference.snapshot.snapshot_id,
        exact_request_identity=result.current_request_sha256
        == _request_digest(reference),
    )
    try:
        old, new = service._load(reference.snapshot), service._load(requested.snapshot)
    except (SnapshotStoreError, ApplicationServiceError):
        return finish(
            CompatibilityDisposition.INSUFFICIENT,
            "snapshot_identity_or_evidence_unverified",
        )
    result = replace(
        result,
        same_source=old.metadata.snapshot_id == new.metadata.snapshot_id,
        current_canonical_sha256=new.metadata.canonical_sha256,
        reference_canonical_sha256=old.metadata.canonical_sha256,
        retained_source_relation=(
            (
                "same_source"
                if old.metadata.snapshot_id == new.metadata.snapshot_id
                else "earlier_source"
                if old.metadata.published_at_utc < new.metadata.published_at_utc
                else "not_earlier"
            )
            if retained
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
    try:
        prepared, failure = _validate_move(service, new, requested, requested_pair)
    except ApplicationServiceError as exc:
        return finish(CompatibilityDisposition.UNSUPPORTED, exc.code)
    except (TransactionStateError, AcquisitionCandidateError):
        return finish(
            CompatibilityDisposition.INSUFFICIENT, "transaction_state_unverified"
        )
    if failure:
        disposition, reason = failure
        return finish(disposition, reason)
    state, simulation, _ = prepared
    retained_refusal = None
    if retained is not None:
        try:
            if result.exact_request_identity and result.same_source:
                reference_prepared, reference_failure = prepared, None
            else:
                reference_prepared, reference_failure = _validate_move(
                    service, old, reference, reference_pair
                )
            if reference_failure:
                retained_refusal = "retained_reference_scope_unverified"
            else:
                _, old_simulation, old_candidate_ids = reference_prepared
                precision, coverage, retained_refusal = _verify_retained(
                    service,
                    retained,
                    reference,
                    old,
                    old_simulation,
                    reference_pair,
                    old_candidate_ids,
                )
                result = replace(
                    result,
                    retained_precision_reached=precision,
                    retained_coverage_complete=coverage,
                    retained_identity_verified=coverage is not None,
                )
        except (
            ApplicationServiceError,
            AcquisitionCandidateError,
            TransactionStateError,
        ):
            retained_refusal = "retained_reference_scope_unverified"

    request_changes = _request_changes(
        reference, requested, reference_pair, requested_pair
    )
    if request_changes:
        return finish(CompatibilityDisposition.CHANGED_INPUTS, *request_changes)

    if not result.same_source:
        try:
            old_state, old_overflow = service._action_search_state(old, reference)
            old_simulation = service._simulation(
                reference.simulation,
                loaded=old,
                initial_state=old_state if old_overflow else None,
            )
        except (TransactionStateError, ApplicationServiceError):
            return finish(
                CompatibilityDisposition.INSUFFICIENT,
                "reference_transaction_state_unverified",
            )
        return _compare_published_dependencies(
            result,
            service.dependencies.store,
            observation_id,
            old,
            new,
            old_state,
            state,
            old_simulation,
            simulation,
            {requested_pair[0]},
        )

    if not result.exact_request_identity:
        return finish(
            CompatibilityDisposition.CHANGED_INPUTS, "exact_request_identity_changed"
        )
    if retained is None:
        return finish(
            CompatibilityDisposition.INSUFFICIENT,
            "exact_request_matches_no_retained_result",
        )
    if retained_refusal:
        return finish(CompatibilityDisposition.INSUFFICIENT, retained_refusal)
    return finish(
        CompatibilityDisposition.EXACT_REUSE_ELIGIBLE,
        "exact_retained_request_and_source_verified",
    )


def _compare_published_dependencies(
    result,
    store,
    observation_id,
    old,
    new,
    old_state,
    state,
    old_simulation,
    simulation,
    teams,
):
    """Reuse the single verified source-comparison boundary for explicit transactions."""
    pair_identity = None

    def finish(disposition, *reasons):
        return replace(
            result,
            disposition=disposition,
            reasons=reasons,
            publication_receipt_identity=pair_identity,
        )

    if observation_id is None:
        return finish(
            CompatibilityDisposition.INSUFFICIENT,
            "verified_publication_lineage_required",
        )
    try:
        changes = compare_publication(SettlementLifecycle(store), observation_id)
    except (SourceChangeError, SnapshotStoreError, sqlite3.Error):
        reasons = ("verified_publication_lineage_required",)
        if old.snapshot.rules != new.snapshot.rules:
            reasons += ("league_rules_differ",)
        return finish(CompatibilityDisposition.INSUFFICIENT, *reasons)
    if (
        changes.prior_snapshot_id,
        changes.current_snapshot_id,
        changes.prior_canonical_sha256,
        changes.current_canonical_sha256,
    ) != (
        old.metadata.snapshot_id,
        new.metadata.snapshot_id,
        old.metadata.canonical_sha256,
        new.metadata.canonical_sha256,
    ):
        return finish(
            CompatibilityDisposition.INSUFFICIENT, "publication_pair_mismatch"
        )
    pair_identity = changes.publication_receipt_identity
    try:
        old_percent = ownership_percentages(
            old.snapshot, old_simulation.transaction_policy.automatic_rosters
        )
        new_percent = ownership_percentages(
            new.snapshot, simulation.transaction_policy.automatic_rosters
        )
    except (TransactionStateError, ApplicationServiceError, AutomaticRosterError):
        return finish(
            CompatibilityDisposition.INSUFFICIENT,
            "ownership_policy_evidence_unverified",
        )
    reasons = _source_dependencies(old, new, old_state, state, teams)
    if old_percent != new_percent:
        reasons += ("automatic_manager_percent_owned_changed",)
    reasons += tuple(
        sorted({str(event.category) + "_changed" for event in changes.events})
    )
    if reasons:
        return finish(CompatibilityDisposition.CHANGED_INPUTS, *dict.fromkeys(reasons))
    if changes.limitations or changes.game_state_issues:
        return finish(
            CompatibilityDisposition.INSUFFICIENT, "dependency_coverage_incomplete"
        )
    return finish(
        CompatibilityDisposition.POTENTIAL_IMPACT, "cross_snapshot_reuse_unapproved"
    )


def _verify_retained(
    service, retained, requested, loaded, simulation, pair, immediate_ids
):
    try:
        envelope = retained.store.result(retained.run_id)
        result = ActionSearchResult.model_validate(envelope.result)
        detail = retained.store.candidate_detail(retained.run_id, retained.candidate_id)
    except (ApplicationServiceError, ValidationError, sqlite3.Error, ValueError):
        return None, None, "retained_result_or_candidate_unverified"
    provenance = result.provenance
    model = service._model(requested.outcome_model)
    candidate = detail.candidate
    expected_run = build_run_identity(
        analytical_identity=result.search_run_sha256,
        request_identity=_request_digest(requested),
        execution_nonce=provenance.application_run.execution_nonce,
        build=envelope.run.build,
    )
    if (
        provenance.snapshot_id != loaded.metadata.snapshot_id
        or provenance.canonical_sha256 != loaded.metadata.canonical_sha256
        or provenance.effective_request_sha256 != _request_digest(requested)
        or provenance.simulation_config_sha256
        != simulation_configuration_fingerprint(loaded.snapshot, simulation, model)
        or provenance.engine_run_identity_sha256
        != monte_carlo_run_identity(loaded.snapshot, simulation, model)
        or (provenance.model_id, provenance.model_parameters)
        != (model.model_id, model.parameters)
        or (
            provenance.master_seed,
            provenance.first_path_index,
            provenance.requested_path_count,
        )
        != (simulation.master_seed, simulation.first_path_index, simulation.path_count)
        or envelope.run.run_id != retained.run_id
        or envelope.run.snapshot_id != provenance.snapshot_id
        or detail.run_id != retained.run_id
        or candidate.candidate_id != retained.candidate_id
        or any(
            summary != candidate
            for summary in result.candidates
            if summary.candidate_id == candidate.candidate_id
        )
        or provenance.application_run != expected_run
        or envelope.run.build != service.build
        or len(detail.actions) != 1
        or detail.structural_intermediate_only
        or detail.actions[0].action_type != "acquisition"
        or detail.actions[0].source_candidate_id not in immediate_ids
        or (
            detail.actions[0].team_id,
            detail.actions[0].acquired_player_id,
            detail.actions[0].dropped_player_id,
        )
        != pair
        or candidate.ordering != "standalone_acquisition"
        or candidate.transaction_authorization != "transaction_authorized"
    ):
        return None, None, "retained_result_or_candidate_identity_mismatch"
    precision = (
        candidate.precision_reached and result.coverage.statistical_precision_complete
    )
    coverage = (
        result.coverage.candidate_coverage_complete
        and result.coverage.evaluation_coverage_complete
        and 0 < candidate.evaluated_paths <= requested.sampling.maximum_paths_per_state
    )
    if not precision or not coverage:
        return precision, coverage, "retained_precision_or_coverage_insufficient"
    return precision, coverage, None
