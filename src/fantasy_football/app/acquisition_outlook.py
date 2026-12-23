"""Bounded, deterministic acquisition outlook on one verified saved snapshot."""

from dataclasses import replace
from math import fsum
from time import monotonic

from ..acquisition_candidates import (
    AcquisitionCandidateError,
    AcquisitionDisposition,
    ImmediateAcquisitionSearchConfiguration,
    breadth_first_immediate_acquisition_candidates,
)
from ..canonical.model import ProjectionClass, SlotKind
from ..current_week import CurrentWeekEvidenceError, build_current_week_input
from ..evolving_state import (
    AcquisitionAvailability,
    IRPolicy,
    TransactionStateError,
    initialize_evolving_state,
)
from ..exact_scores import score_units
from ..lineup_optimizer import (
    LineupOptimizationError,
    optimize_roster_slots,
    prepare_lineup_optimization,
    validate_roster_state,
)
from ..live_scoring import NFLGameStatus
from ..observed_overflow import observed_bench_overflow_teams
from ..partial_week import PlayerScoreState
from ..roster_value import RosterValuationError, value_roster_for_ordering
from ..weekly_engine import WeeklyEngineError, _regular_matchups
from ..weekly_transactions import WaiverBoundaryPolicy
from .decision_performance import annotate, measure_call, measured, observed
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


def _pregame_projections(loaded, partial, week):
    """Bind unrostered evidence to the same current-player sources as the saved lineup."""
    snapshot = loaded.snapshot
    projections = {
        row.player_id: (
            row.full_game_projection if row.score_state is PlayerScoreState.UNSTARTED else None
        )
        for row in partial.evidence.players
        if row.score_state in (PlayerScoreState.UNSTARTED, PlayerScoreState.NONPARTICIPATING)
    }
    live = snapshot.live_scoring
    observed_sources = {row.player_id: row.source_id for row in live.observations if row.scoring_week == week}
    entries = {}
    for record in loaded.raw_sources:
        response = record.response
        if response.view != "kona_player_info" or dict(response.parameters).get("scoringPeriodId") != week:
            continue
        for row in response.payload.get("players", []):
            pid = row.get("id")
            if response.source_id == observed_sources.get(pid):
                entries[pid] = row
    week_rows = {row.player_id: row for row in snapshot.player_weeks if row.scoring_week == week}
    byes = {row.nfl_team_id for row in snapshot.nfl_teams if row.bye_week == week}
    games = {}
    for game in snapshot.nfl_games:
        if game.scoring_week == week:
            for nfl_team in (game.home_nfl_team_id, game.away_nfl_team_id):
                games.setdefault(nfl_team, []).append(game.status)
    for player in snapshot.players:
        pid, nfl_team = player.player_id, player.nfl_team_id
        if pid in projections or pid not in entries:
            continue
        row = entries[pid]
        if row.get("lineupLocked") is not False or row.get("rosterLocked", False) is not False:
            continue
        statuses = games.get(nfl_team, [])
        projection = week_rows.get(pid)
        if not statuses and nfl_team in byes:
            projections[pid] = None  # Verified nonparticipation has no starter edge.
        elif (statuses == [NFLGameStatus.SCHEDULED] and projection is not None
              and projection.projection_class is not ProjectionClass.MISSING
              and projection.raw_projection is not None):
            projections[pid] = projection.effective_projection  # Includes explicit zero.
    return projections


@measured("current_week_valuation")
def _current_value(snapshot, entries, team, projections):
    rules = sorted(snapshot.rules.lineup_slots, key=lambda slot: slot.slot_id)
    kinds = {rule.slot_id: rule.kind for rule in rules}
    slots = {
        kind: tuple((rule.slot_id, ordinal) for rule in rules if rule.kind is kind
                    for ordinal in range(rule.capacity))
        for kind in (SlotKind.STARTER, SlotKind.BENCH)
    }
    players = {row.player_id: row for row in snapshot.players}
    ordinary = {row.player_id for row in entries
                if row.team_id == team and kinds[row.lineup_slot_id] is not SlotKind.RESERVE}
    if ordinary - projections.keys():
        return None
    scored = {pid: projections[pid] for pid in ordinary if projections[pid] is not None}
    placement = optimize_roster_slots(
        slots[SlotKind.STARTER], slots[SlotKind.BENCH],
        {pid: players[pid].eligible_lineup_slot_ids for pid in ordinary}, scored,
    )
    if placement is None or placement.keys() != ordinary:
        return None
    validate_roster_state(snapshot, tuple(
        replace(row, lineup_slot_id=placement[row.player_id])
        if row.team_id == team and row.player_id in placement else row for row in entries
    ))
    points = [scored[pid] for pid, slot in placement.items() if kinds[slot] is SlotKind.STARTER]
    if len(points) != len(slots[SlotKind.STARTER]):
        return None
    return fsum(points), sum(score_units(value) for value in points)


def _missing_ros_evidence(snapshot):
    recorded = {(row.player_id, row.scoring_week) for row in snapshot.player_weeks
                if row.projection_class is not ProjectionClass.MISSING and row.raw_projection is not None}
    byes = {(row.nfl_team_id, row.bye_week) for row in snapshot.nfl_teams if row.bye_week is not None}
    scheduled = {(team, game.scoring_week) for game in snapshot.nfl_games
                 for team in (game.home_nfl_team_id, game.away_nfl_team_id)}
    return {
        week: {player.player_id for player in snapshot.players
               if (player.player_id, week) not in recorded and (
                   (player.nfl_team_id, week) not in byes or (player.nfl_team_id, week) in scheduled
               )}
        for week in range(snapshot.first_simulation_week + 1, snapshot.final_simulation_week + 1)
    }


def _ros_has_evidence(result, state, team, reserve, starter_ids, missing):
    owned = {row.player_id for row in state.roster_entries
             if row.lineup_slot_id not in reserve and row.player_id in starter_ids}
    target = {row.player_id for row in state.roster_entries
              if row.team_id == team and row.player_id in owned}
    accessible = {row.player_id for row in state.availability
                  if row.status in (AcquisitionAvailability.FREE_AGENT, AcquisitionAvailability.UNRESOLVED)
                  and row.player_id in starter_ids}
    # Opponent and pool coverage matters when replacement access can change this team's result.
    return result.is_complete and all(not (
        missing[week.scoring_week] & (
            (owned | accessible) if week.mandatory_vacancy_count else target
        )
    ) for week in result.weeks)


def _rank(rows):
    return tuple(move for move, _ in sorted(
        ((move, score) for move, score in rows if score is not None),
        key=lambda item: (-item[1], item[0].candidate_id),
    )[:DISPLAY_LIMIT])


@observed("acquisition_discovery", "explicit_preview")
def discover_acquisitions(
    service: ApplicationService, request: AcquisitionOutlookRequest,
) -> AcquisitionOutlookResult:
    deadline = monotonic() + COOPERATIVE_SECONDS
    loaded = service._load(request.snapshot)
    snapshot, digest = loaded.snapshot, loaded.metadata.canonical_sha256
    team, week = request.requesting_team_id, snapshot.first_simulation_week

    @measured("source_verification")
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
    try:
        partial = measure_call("input_preparation", build_current_week_input, snapshot, tuple(item.response for item in loaded.raw_sources))
    except CurrentWeekEvidenceError as exc:
        raise ApplicationServiceError(
            "weekly_lineup_unavailable", "unsupported_configuration", str(exc),
        ) from exc
    lineup = service._weekly_lineup_from_loaded(loaded, team, partial=partial)
    try:
        decisions = _evaluate(snapshot, team, week, request.position_id, _pregame_projections(loaded, partial, week), deadline)
    except (AcquisitionCandidateError, TransactionStateError, LineupOptimizationError, RosterValuationError) as exc:
        raise ApplicationServiceError(
            "acquisition_outlook_unsupported", "unsupported_configuration", str(exc),
        ) from exc
    verify_source()
    annotate(stop_reason=decisions["stop_reason"], attempted=decisions["attempted"], simulation_paths=0)
    return AcquisitionOutlookResult(
        snapshot_id=snapshot.snapshot_id, canonical_sha256=digest, requesting_team_id=team,
        matchup_id=pairing.matchup_id, opponent_team_id=opponent, lineup=lineup,
        final_scoring_week=snapshot.final_simulation_week, **decisions,
    )


def _evaluate(snapshot, team, week, position_id, projections, deadline):
    state = initialize_evolving_state(snapshot, scoring_week=week, ir_policy=IRPolicy.PROJECTION_BASED)
    availability = {row.player_id: row.status for row in state.availability}
    pool = tuple(player.player_id for player in snapshot.players
                 if (position_id is None or position_id == player.default_position_id)
                 and availability[player.player_id] in (AcquisitionAvailability.FREE_AGENT, AcquisitionAvailability.WAIVERS))
    total, candidates = measure_call(
        "candidate_generation", breadth_first_immediate_acquisition_candidates, snapshot, state, ImmediateAcquisitionSearchConfiguration(
            team, pool, waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1,
        ),
    ) if pool else (0, iter(()))
    # Give the more expensive objective a chance to run even in a broad search.
    current_deadline = (deadline + monotonic()) / 2 if week < snapshot.final_simulation_week else deadline
    baseline_current = _current_value(snapshot, state.roster_entries, team, projections)
    current_cache = {}
    legal = []
    ros_states = {}
    rejected = attempted = 0
    blocked = []
    stop = "complete"
    for _ in range(total):
        if attempted == ATTEMPT_LIMIT:
            stop = "attempt_limit"
            break
        if monotonic() >= current_deadline:
            stop = "time_limit"
            break
        candidate = measure_call("candidate_and_feasibility", next, candidates)
        attempted += 1
        move = AcquisitionOutlookMove(
            candidate_id=candidate.candidate_id, acquired_player_id=candidate.acquired_player_id,
            dropped_player_id=candidate.dropped_player_id, destination_slot_id=candidate.destination_slot_id,
            disposition=candidate.disposition.value, reason=candidate.rejection_reason,
            assumptions=(*candidate.required_assumptions, *candidate.unresolved_evidence, *candidate.execution_caveats),
        )
        if candidate.disposition not in LEGAL or candidate.resulting_state is None:
            rejected += 1
            if len(blocked) < DISPLAY_LIMIT:
                blocked.append(move)
            continue
        # Within one parent, ordinary destination changes leave ownership, reserves,
        # availability and waiver priority identical for this exact add/drop.
        key = (candidate.acquired_player_id, candidate.dropped_player_id)
        if key not in current_cache and len(current_cache) < VALUATION_LIMIT and monotonic() < current_deadline:
            current_cache[key] = _current_value(snapshot, candidate.resulting_state.roster_entries, team, projections)
        legal.append((key, move))
        if len(ros_states) < VALUATION_LIMIT and key not in ros_states:
            ros_states[key] = candidate.resulting_state

    ros_cache = _remaining_values(snapshot, state, ros_states, team, week, deadline)
    current_rows, ros_rows, unranked = [], [], []
    unresolved_current = unresolved_ros = checked_current = checked_ros = 0
    for key, move in legal:
        current = current_cache.get(key)
        ros = ros_cache.get(key)
        checked_current += key in current_cache
        checked_ros += key in ros_cache
        if key in current_cache:
            unresolved_current += current is None or baseline_current is None
        if key in ros_cache:
            unresolved_ros += ros is None
        current_delta = current[0] - baseline_current[0] if current is not None and baseline_current is not None else None
        current_score = current[1] - baseline_current[1] if current_delta is not None else None
        move = move.model_copy(update={
            "current_week_delta": current_delta, "rest_of_season_delta": ros[0] if ros is not None else None,
        })
        current_rows.append((move, current_score))
        ros_rows.append((move, ros[1] if ros is not None else None))
        if (current_delta is None or ros is None) and len(unranked) < DISPLAY_LIMIT:
            unranked.append(move)
    return {
        "pool_players": len(pool), "scope_destinations": total, "attempted": attempted, "rejected": rejected,
        "stop_reason": stop, "evaluated": checked_current, "evaluated_rest_of_season": checked_ros,
        "unevaluated_current_week": len(legal)-checked_current, "unevaluated_rest_of_season": len(legal)-checked_ros,
        "unresolved_current_week": unresolved_current, "unresolved_rest_of_season": unresolved_ros,
        "current_week": _rank(current_rows), "rest_of_season": _rank(ros_rows), "blocked": tuple(blocked),
        "unranked": tuple(unranked),
    }


@measured("remaining_season_valuation")
def _remaining_values(snapshot, state, ros_states, team, week, deadline):
    if not ros_states or week == snapshot.final_simulation_week or monotonic() >= deadline:
        return {}
    missing = _missing_ros_evidence(snapshot)
    reserve = {slot.slot_id for slot in snapshot.rules.lineup_slots if slot.kind is SlotKind.RESERVE}
    starters = {slot.slot_id for slot in snapshot.rules.lineup_slots if slot.kind is SlotKind.STARTER}
    starter_ids = {player.player_id for player in snapshot.players if starters.intersection(player.eligible_lineup_slot_ids)}
    workspace = prepare_lineup_optimization(snapshot)
    baseline, exact = value_roster_for_ordering(
        snapshot, state, team, first_scoring_week=week + 1, lineup_workspace=workspace,
    )
    if not _ros_has_evidence(baseline, state, team, reserve, starter_ids, missing):
        return dict.fromkeys(ros_states)
    cache = {}
    for key, candidate_state in ros_states.items():
        if monotonic() >= deadline:
            break
        scenario, value = value_roster_for_ordering(
            snapshot, candidate_state, team, first_scoring_week=week + 1, lineup_workspace=workspace,
        )
        cache[key] = (scenario.total_value - baseline.total_value, value - exact) if (
            _ros_has_evidence(scenario, candidate_state, team, reserve, starter_ids, missing)
        ) else None
    return cache
