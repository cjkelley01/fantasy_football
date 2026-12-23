"""Bounded, deterministic acquisition outlook on one verified saved snapshot."""

from itertools import islice
from time import monotonic

from ..acquisition_candidates import (
    AcquisitionCandidateError,
    AcquisitionDisposition,
    ImmediateAcquisitionSearchConfiguration,
    iter_immediate_acquisition_candidates,
)
from ..canonical.model import ProjectionClass, SlotKind
from ..evolving_state import (
    AcquisitionAvailability,
    IRPolicy,
    TransactionStateError,
    initialize_evolving_state,
)
from ..lineup_optimizer import (
    LineupOptimizationError,
    optimize_starting_lineup,
    prepare_lineup_optimization,
)
from ..observed_overflow import observed_bench_overflow_teams
from ..roster_value import RosterValuationError, value_roster_for_ordering
from ..weekly_engine import WeeklyEngineError, _regular_matchups
from ..weekly_transactions import WaiverBoundaryPolicy
from .contracts import (
    AcquisitionOutlookMove,
    AcquisitionOutlookRequest,
    AcquisitionOutlookResult,
)
from .service import ApplicationService, ApplicationServiceError

ATTEMPT_LIMIT = 1200
VALUATION_LIMIT = 64
DISPLAY_LIMIT = 20
COOPERATIVE_SECONDS = 5.0
LEGAL = {AcquisitionDisposition.AUTHORIZED_IMMEDIATE, AcquisitionDisposition.CONDITIONAL_WAIVER}


def discover_acquisitions(
    service: ApplicationService, request: AcquisitionOutlookRequest,
) -> AcquisitionOutlookResult:
    deadline = monotonic() + COOPERATIVE_SECONDS
    loaded = service._load(request.snapshot)
    snapshot, digest = loaded.snapshot, loaded.metadata.canonical_sha256
    team, week = request.requesting_team_id, snapshot.first_simulation_week

    def verify_source():
        latest = service.dependencies.store.newest_metadata(snapshot.league_id, snapshot.season)
        if request.canonical_sha256 != digest:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request", "The saved roster digest differs.",
            )
        if latest is None or (latest.snapshot_id, latest.canonical_sha256) != (snapshot.snapshot_id, digest):
            raise ApplicationServiceError(
                "acquisition_outlook_stale", "unsupported_configuration", "Select the latest saved snapshot.",
            )

    verify_source()
    lineup = service._weekly_lineup_from_loaded(loaded, team)
    if observed_bench_overflow_teams(snapshot):
        raise ApplicationServiceError(
            "acquisition_outlook_overflow_unsupported", "unsupported_configuration",
            "Discovery requires standard roster capacity. Use the focused move check for this snapshot.",
        )
    try:
        (pairing,) = tuple(row for row in _regular_matchups(snapshot, week)
                           if team in (row.home_team_id, row.away_team_id))
    except (WeeklyEngineError, ValueError) as exc:
        raise ApplicationServiceError(
            "acquisition_outlook_pairing_unsupported", "unsupported_configuration",
            "Discovery requires one verified regular-season pairing.",
        ) from exc
    opponent = pairing.away_team_id if pairing.home_team_id == team else pairing.home_team_id
    state = initialize_evolving_state(snapshot, scoring_week=week, ir_policy=IRPolicy.PROJECTION_BASED)
    owned = {row.player_id for row in state.roster_entries}
    availability = {row.player_id: row.status for row in state.availability}
    pool = tuple(player.player_id for player in snapshot.players if player.player_id not in owned
                 and (request.position_id is None or request.position_id == player.default_position_id)
                 and availability.get(player.player_id) in (
                     AcquisitionAvailability.FREE_AGENT, AcquisitionAvailability.WAIVERS,
                 ))
    workspace = prepare_lineup_optimization(snapshot)
    missing = {row.player_id for row in snapshot.player_weeks
               if row.scoring_week == week and row.projection_class is ProjectionClass.MISSING}
    reserve = {slot.slot_id for slot in snapshot.rules.lineup_slots if slot.kind is SlotKind.RESERVE}
    baseline_current = optimize_starting_lineup(
        snapshot, team, week, roster_entries=state.roster_entries, workspace=workspace,
    )
    same_current_basis = baseline_current.is_complete and (
        baseline_current.total_projected_points == lineup.optimized_projected_points
    )
    baseline_ros = None
    valued = []
    blocked = []
    attempted = rejected = unresolved_current = unresolved_ros = 0
    stop = "complete"
    if pool:
        candidates = iter_immediate_acquisition_candidates(
            snapshot, state, ImmediateAcquisitionSearchConfiguration(
                team, pool, waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1,
            ),
        )
        try:
            for candidate in islice(candidates, ATTEMPT_LIMIT + 1):
                if monotonic() >= deadline:
                    stop = "time_limit"
                    break
                if attempted == ATTEMPT_LIMIT:
                    stop = "attempt_limit"
                    break
                attempted += 1
                move = AcquisitionOutlookMove(
                    candidate_id=candidate.candidate_id,
                    acquired_player_id=candidate.acquired_player_id,
                    dropped_player_id=candidate.dropped_player_id,
                    destination_slot_id=candidate.destination_slot_id,
                    disposition=candidate.disposition.value,
                    reason=candidate.rejection_reason,
                    assumptions=(*candidate.required_assumptions, *candidate.unresolved_evidence, *candidate.execution_caveats),
                )
                if candidate.disposition not in LEGAL or candidate.resulting_state is None:
                    rejected += 1
                    if len(blocked) < DISPLAY_LIMIT:
                        blocked.append(move)
                    continue
                if len(valued) >= VALUATION_LIMIT:
                    stop = "valuation_limit"
                    break
                result = candidate.resulting_state
                current = None
                if same_current_basis and not any(row.player_id in missing and row.team_id == team and row.lineup_slot_id not in reserve
                           for row in result.roster_entries):
                    optimized = optimize_starting_lineup(
                        snapshot, team, week, roster_entries=result.roster_entries, workspace=workspace,
                    )
                    if optimized.is_complete:
                        current = optimized.total_projected_points - baseline_current.total_projected_points
                ros = ros_order = None
                if week < snapshot.final_simulation_week:
                    if baseline_ros is None:
                        baseline_ros = value_roster_for_ordering(
                            snapshot, state, team, first_scoring_week=week + 1, lineup_workspace=workspace,
                        )
                    if baseline_ros[0].is_complete:
                        scenario, value = value_roster_for_ordering(
                            snapshot, result, team, first_scoring_week=week + 1, lineup_workspace=workspace,
                        )
                        if scenario.is_complete:
                            ros = scenario.total_value - baseline_ros[0].total_value
                            ros_order = value - baseline_ros[1]
                unresolved_current += current is None
                unresolved_ros += ros is None
                valued.append((move.model_copy(update={"current_week_delta": current, "rest_of_season_delta": ros}), ros_order))
        except (AcquisitionCandidateError, TransactionStateError, LineupOptimizationError, RosterValuationError) as exc:
            raise ApplicationServiceError(
                "acquisition_outlook_unsupported", "unsupported_configuration", str(exc),
            ) from exc

    verify_source()

    def ordered(which):
        scores = [(move, move.current_week_delta if which == "current" else ros)
                  for move, ros in valued]
        ranked = sorted(((move, score) for move, score in scores if score is not None),
                        key=lambda item: (-item[1], item[0].candidate_id))
        return tuple(move for move, _ in ranked[:DISPLAY_LIMIT])

    return AcquisitionOutlookResult(
        snapshot_id=snapshot.snapshot_id, canonical_sha256=digest, requesting_team_id=team,
        matchup_id=pairing.matchup_id, opponent_team_id=opponent, lineup=lineup,
        final_scoring_week=snapshot.final_simulation_week, pool_players=len(pool),
        attempted=attempted, evaluated=len(valued), rejected=rejected, stop_reason=stop,
        unresolved_current_week=unresolved_current, unresolved_rest_of_season=unresolved_ros,
        current_week=ordered("current"), rest_of_season=ordered("ros"), blocked=tuple(blocked),
        unranked=tuple(move for move, _ in valued if move.current_week_delta is None or move.rest_of_season_delta is None)[:DISPLAY_LIMIT],
    )
