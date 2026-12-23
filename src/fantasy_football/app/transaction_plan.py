"""Deterministic ordered transaction planning at one saved full-week boundary."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from time import monotonic

from ..acquisition_candidates import (
    AcquisitionCandidateError,
    AcquisitionDisposition,
    ImmediateAcquisitionSearchConfiguration,
    iter_immediate_acquisition_candidates,
)
from ..canonical.model import SlotKind
from ..canonical.validation import authoritative_current_matchup_period_scoring_weeks
from ..current_week import CurrentWeekEvidenceError, build_current_week_input
from ..effective_trades import (
    EffectiveTradeError,
    TradeTransfer,
    apply_effective_trade,
    inspect_trade_timing,
    resolve_effective_trades,
)
from ..evolving_state import (
    IRPolicy,
    TransactionStateError,
    drop_player,
    initialize_evolving_state,
    state_to_json,
)
from ..lineup_optimizer import prepare_lineup_optimization
from ..live_scoring import has_safe_v1_boundary
from ..observed_overflow import observed_bench_overflow_teams
from ..roster_value import value_roster_for_ordering
from ..trade_candidates import TradeShape
from ..unified_actions import (
    ActionFamily,
    ActionOrdering,
    UnifiedActionError,
    UnifiedActionSearchConfiguration,
    enumerate_unified_action_candidates,
)
from ..weekly_transactions import (
    WaiverBoundaryPolicy,
    WeeklyTransactionError,
    require_supported_transaction_rules,
)
from .acquisition_outlook import (
    COOPERATIVE_SECONDS,
    _current_value,
    _missing_ros_evidence,
    _pregame_projections,
    _ros_has_evidence,
)
from .contracts import TransactionPlanAction
from .decision_performance import annotate, measure_call, measured, observed
from .service import ApplicationServiceError


class PlanBlocked(ValueError):
    """An action cannot be applied to the preceding state."""


def _rosters(state, teams):
    return [
        {
            "team_id": row.team_id,
            "player_id": row.player_id,
            "slot_id": row.lineup_slot_id,
        }
        for row in state.roster_entries
        if row.team_id in teams
    ]


def _trade(snapshot, state, team, action, timing, evidence):
    partner = action.partner_id
    if not action.outgoing or not action.incoming or partner is None or partner == team:
        raise PlanBlocked(
            "A trade requires a distinct partner and transfers in both directions."
        )
    rules = snapshot.rules.trades
    if rules.deadline_utc is not None and datetime.now(UTC) > rules.deadline_utc:
        raise PlanBlocked("The league trade deadline has passed.")
    transfers = (
        *(TradeTransfer(pid, team, partner) for pid in action.outgoing),
        *(TradeTransfer(pid, partner, team) for pid in action.incoming),
    )
    # Verify the exact current exchange using current ownership, not snapshot ownership.
    # Timing evidence follows the player. Unrostered acquisitions have no trade lock proof.
    weeks, earliest = timing
    (trade,) = resolve_effective_trades(
        replace(snapshot, roster_entries=state.roster_entries),
        ((action.effective_week, transfers),),
        weeks,
        earliest,
    )
    if trade.scoring_week != state.scoring_week:
        raise PlanBlocked(
            "This ordered preview supports one boundary. A later trade cannot be moved earlier."
        )
    return apply_effective_trade(snapshot, state, trade, evidence=evidence)


@measured("feasibility_eligibility")
def _apply(snapshot, state, team, action, timing, evidence, projections):
    if action.kind == "trade":
        if any(
            value is not None
            for value in (action.player_id, action.drop_id, action.slot_id)
        ):
            raise PlanBlocked("A trade cannot include an implicit add or drop.")
        return _trade(snapshot, state, team, action, timing, evidence)
    if (
        action.partner_id is not None
        or action.outgoing
        or action.incoming
        or action.effective_week is not None
    ):
        raise PlanBlocked("Acquisition and drop actions cannot include trade fields.")
    if action.player_id is None:
        raise PlanBlocked("Select the player for this action.")
    require_supported_transaction_rules(snapshot)
    release = action.player_id if action.kind == "drop" else action.drop_id
    if release is not None:
        row = next(
            (item for item in state.roster_entries if item.player_id == release), None
        )
        reserves = {
            slot.slot_id
            for slot in snapshot.rules.lineup_slots
            if slot.kind is SlotKind.RESERVE
        }
        if row is not None and row.lineup_slot_id in reserves:
            raise PlanBlocked("A reserve move needs separate verified correction.")
        if release not in projections:
            raise PlanBlocked("The dropped player's pregame permission is unresolved.")
    if action.kind == "drop":
        if action.slot_id is not None or action.drop_id is not None:
            raise PlanBlocked("An explicit drop takes only the released player.")
        return drop_player(state, snapshot, team_id=team, player_id=action.player_id)
    if action.slot_id is None:
        raise PlanBlocked("Select the exact acquisition destination.")
    if action.player_id not in projections:
        raise PlanBlocked(
            "The acquired player's pregame permission or projection is unresolved."
        )
    configuration = ImmediateAcquisitionSearchConfiguration(
        team,
        (action.player_id,),
        (action.drop_id,) if action.drop_id is not None else (),
        include_add_only=action.drop_id is None,
        include_drop_and_add=action.drop_id is not None,
        waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1,
    )
    expected = (
        AcquisitionDisposition.CONDITIONAL_WAIVER
        if action.kind == "waiver"
        else AcquisitionDisposition.AUTHORIZED_IMMEDIATE
    )
    for candidate in iter_immediate_acquisition_candidates(
        snapshot, state, configuration
    ):
        if candidate.destination_slot_id == action.slot_id:
            if (
                candidate.disposition is expected
                and candidate.resulting_state is not None
            ):
                return candidate.resulting_state
            raise PlanBlocked(
                candidate.rejection_reason
                or "The selected acquisition type is incompatible with availability."
            )
    raise PlanBlocked(
        "The exact acquisition destination is not in the legal candidate scope."
    )


def _replay(
    snapshot,
    initial,
    team,
    actions,
    timing,
    evidence,
    projections,
    *,
    failed_index=None,
):
    state = initial
    teams = {
        team,
        *(
            a.partner_id
            for a in actions
            if a.kind == "trade" and a.partner_id is not None
        ),
    }
    steps = []
    for index, action in enumerate(actions):
        if index == failed_index:
            steps.append(
                {
                    "state_sha256": _state_digest(snapshot, state),
                    "index": index,
                    "status": "claim_failed",
                    "roster": _rosters(state, teams),
                    "reason": "Claim did not clear. The player, linked drop and priority remain unchanged.",
                }
            )
            continue
        try:
            state = _apply(snapshot, state, team, action, timing, evidence, projections)
        except (
            PlanBlocked,
            TransactionStateError,
            EffectiveTradeError,
            AcquisitionCandidateError,
            WeeklyTransactionError,
        ) as exc:
            steps.append(
                {
                    "state_sha256": _state_digest(snapshot, state),
                    "index": index,
                    "status": "blocked",
                    "roster": _rosters(state, teams),
                    "reason": str(exc),
                }
            )
            break
        steps.append(
            {
                "state_sha256": _state_digest(snapshot, state),
                "index": index,
                "status": "conditional" if action.kind == "waiver" else "applied",
                "roster": _rosters(state, teams),
                "reason": None,
            }
        )
    complete = len(steps) == len(actions) and steps[-1]["status"] != "blocked"
    return state, teams, steps, complete


def _impact(
    snapshot,
    initial,
    final,
    teams,
    projections,
    deadline,
    weekly_teams,
    *,
    exact_scores=None,
):
    week = initial.scoring_week
    reserve = {
        slot.slot_id
        for slot in snapshot.rules.lineup_slots
        if slot.kind is SlotKind.RESERVE
    }
    starters = {
        slot.slot_id
        for slot in snapshot.rules.lineup_slots
        if slot.kind is SlotKind.STARTER
    }
    starter_ids = {
        p.player_id
        for p in snapshot.players
        if starters.intersection(p.eligible_lineup_slot_ids)
    }
    missing = _missing_ros_evidence(snapshot)
    workspace = prepare_lineup_optimization(snapshot)

    @measured("remaining_season_valuation")
    def future(state, team):
        value, exact = value_roster_for_ordering(
            snapshot,
            state,
            team,
            first_scoring_week=week + 1,
            lineup_workspace=workspace,
        )
        if _ros_has_evidence(value, state, team, reserve, starter_ids, missing):
            return value.total_value, exact
        return None, None

    for team in sorted(teams):
        weekly, ros = None, None
        weekly_exact, ros_exact = None, None
        if team in weekly_teams and monotonic() < deadline:
            before = _current_value(snapshot, initial.roster_entries, team, projections)
            after = _current_value(snapshot, final.roster_entries, team, projections)
            if before is not None and after is not None:
                weekly = after[0] - before[0]
                weekly_exact = after[1] - before[1]
        if week < snapshot.final_simulation_week and monotonic() < deadline:
            before, before_exact = future(initial, team)
            after, after_exact = future(final, team)
            if before is not None and after is not None:
                ros = after - before
                ros_exact = after_exact - before_exact
        if exact_scores is not None:
            exact_scores[team] = (weekly_exact, ros_exact)
        yield {
            "team_id": team,
            "current_week_delta": weekly,
            "remaining_season_delta": ros,
        }


def _recommend(
    snapshot,
    state,
    team,
    actions,
    timing,
    evidence,
    projections,
    deadline,
    weekly_teams,
):
    """Use explicit nominated pools and established M5 paths, then replay strictly."""
    trades = [a for a in actions if a.kind == "trade"]
    adds = {
        a.player_id: a
        for a in actions
        if a.kind in ("add", "waiver") and a.player_id is not None
    }
    partners = tuple(sorted({a.partner_id for a in trades if a.partner_id is not None}))
    nominated = {
        pid for action in trades for pid in (*action.outgoing, *action.incoming)
    }
    universe = tuple(
        sorted(
            row.player_id
            for row in state.roster_entries
            if row.player_id in nominated and row.team_id in (team, *partners)
        )
    )
    if not adds or not partners or not universe or len(universe) > 4 or len(adds) > 2:
        return {
            "options": [],
            "complete": False,
            "detail": "Nominate a trade and up to two acquisitions within a four-player trade pool.",
        }
    drop_ids = tuple(
        sorted({a.drop_id for a in adds.values() if a.drop_id is not None})
    )
    orderings = [
        ActionOrdering.TRADE_THEN_ACQUISITION,
        ActionOrdering.ACQUISITION_THEN_TRADE,
    ]
    families = [ActionFamily.TRADE, ActionFamily.ACQUISITION]
    if len(partners) > 1 and len(actions) >= 3:
        orderings.append(ActionOrdering.CHAIN_THEN_ACQUISITION)
        families.append(ActionFamily.TRADE_CHAIN)
    configuration = UnifiedActionSearchConfiguration(
        team,
        tuple(families),
        tuple(orderings),
        counterparty_team_ids=partners,
        tradeable_player_ids=universe,
        acquisition_player_ids=tuple(sorted(adds)),
        eligible_drop_player_ids=drop_ids,
        trade_shapes=(TradeShape(1, 1),),
        maximum_total_action_count=len(actions),
        waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1,
        maximum_completed_paths=20,
    )
    try:
        result = measure_call(
            "candidate_and_feasibility",
            enumerate_unified_action_candidates,
            snapshot,
            state,
            configuration,
            should_stop=lambda: monotonic() >= deadline,
        )
    except (
        UnifiedActionError,
        AcquisitionCandidateError,
        EffectiveTradeError,
        TransactionStateError,
        WeeklyTransactionError,
    ) as exc:
        return {"options": [], "complete": False, "detail": str(exc)}
    options, seen = [], set()
    requester_scores = []
    withheld_completion = blocked_replay = examined = 0
    for candidate in result.candidates:
        if monotonic() >= deadline:
            break
        examined += 1
        if (
            candidate.structural_intermediate_only
            or candidate.completed_scenario.forced_drops
            or candidate.completed_scenario.automatic_additions
        ):
            withheld_completion += 1
            continue
        draft = tuple(
            TransactionPlanAction(
                kind="trade",
                partner_id=a.counterparty_team_id,
                outgoing=a.outgoing_player_ids,
                incoming=a.incoming_player_ids,
            )
            if a.action_type == "trade"
            else TransactionPlanAction(
                kind="waiver" if a.conditional else "add",
                player_id=a.acquired_player_id,
                drop_id=a.dropped_player_id,
                slot_id=adds[a.acquired_player_id].slot_id,
            )
            for a in candidate.actions
        )
        key = tuple(a.model_dump_json() for a in draft)
        if key in seen:
            continue
        final, teams, _, complete = _replay(
            snapshot, state, team, draft, timing, evidence, projections
        )
        if complete:
            seen.add(key)
            exact_scores = {}
            impacts = list(
                _impact(
                    snapshot,
                    state,
                    final,
                    teams,
                    projections,
                    deadline,
                    weekly_teams,
                    exact_scores=exact_scores,
                )
            )
            requester_scores.append(exact_scores[team])
            options.append({"actions": draft, "impacts": impacts})
        else:
            blocked_replay += 1

    def order(objective):
        scored = [
            index
            for index, scores in enumerate(requester_scores)
            if scores[objective] is not None
        ]
        return sorted(
            scored, key=lambda index: (-requester_scores[index][objective], index)
        )

    return {
        "options": options,
        "current_week_order": order(0),
        "remaining_season_order": order(1),
        "complete": result.coverage.complete and monotonic() < deadline,
        "generated": result.coverage.generated_path_count,
        "examined": examined,
        "withheld_completion": withheld_completion,
        "blocked_replay": blocked_replay,
        "detail": result.coverage.truncation_reason,
    }


def _prepare_plan(service, request, loaded):
    snapshot, digest = loaded.snapshot, loaded.metadata.canonical_sha256
    team = request.requesting_team_id

    @measured("source_verification")
    def verify_source():
        latest = service.dependencies.store.newest_metadata(
            snapshot.league_id, snapshot.season
        )
        if (
            digest != request.canonical_sha256
            or latest is None
            or (latest.snapshot_id, latest.canonical_sha256)
            != (snapshot.snapshot_id, digest)
        ):
            raise ApplicationServiceError(
                "transaction_plan_stale",
                "unsupported_configuration",
                "Select the latest saved source before checking this plan.",
            )

    verify_source()
    if team not in {
        row.team_id for row in snapshot.teams
    } or observed_bench_overflow_teams(snapshot):
        raise ApplicationServiceError(
            "transaction_plan_unsupported",
            "unsupported_configuration",
            "The selected manager or roster capacity is unsupported.",
        )
    responses = tuple(row.response for row in loaded.raw_sources)
    try:
        partial = measure_call(
            "input_preparation", build_current_week_input, snapshot, responses
        )
        service._weekly_lineup_from_loaded(loaded, team, partial=partial)
    except CurrentWeekEvidenceError as exc:
        raise ApplicationServiceError(
            "transaction_plan_unsupported", "unsupported_configuration", str(exc)
        ) from exc
    timing = (), {}
    if any(action.kind == "trade" for action in request.actions):
        try:
            timing = inspect_trade_timing(snapshot, responses)
        except EffectiveTradeError:
            pass
    projections = _pregame_projections(loaded, partial, snapshot.first_simulation_week)
    state = initialize_evolving_state(
        snapshot,
        scoring_week=snapshot.first_simulation_week,
        ir_policy=IRPolicy.PROJECTION_BASED,
    )
    return state, partial, timing, projections, verify_source


def _state_digest(snapshot, state):
    return sha256(state_to_json(state, snapshot).encode()).hexdigest()


def _supports_analysis(snapshot):
    live = snapshot.live_scoring
    return (
        live is not None
        and not live.partial_week_simulation_required
        and has_safe_v1_boundary(
            live,
            authoritative_current_matchup_period_scoring_weeks=authoritative_current_matchup_period_scoring_weeks(
                snapshot
            ),
        )
    )


def _checked_digest(loaded, request, initial, steps, failed_index):
    payload = {
        "contract": "ordered-plan-pregame-optimal-v1",
        "canonical_sha256": loaded.metadata.canonical_sha256,
        "request": request.model_dump(mode="json", exclude={"discover"}),
        "failed_claim_index": failed_index,
        "boundary": initial.scoring_week,
        "initial_state_sha256": _state_digest(loaded.snapshot, initial),
        "ordered_states": [(step["status"], step["state_sha256"]) for step in steps],
    }
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@observed("mixed_plan_check", "explicit_preview")
def inspect_plan(service, request):
    deadline = monotonic() + COOPERATIVE_SECONDS
    loaded = service._load(request.snapshot)
    snapshot, digest = loaded.snapshot, loaded.metadata.canonical_sha256
    team = request.requesting_team_id
    state, partial, timing, projections, verify_source = _prepare_plan(
        service, request, loaded
    )
    final, teams, steps, complete = _replay(
        snapshot, state, team, request.actions, timing, partial.evidence, projections
    )
    supported = bool(service.build.build_revision) and _supports_analysis(snapshot)
    failures = []
    for i, action in enumerate(request.actions):
        if action.kind != "waiver":
            continue
        _, _, branch_steps, branch_complete = _replay(
            snapshot,
            state,
            team,
            request.actions,
            timing,
            partial.evidence,
            projections,
            failed_index=i,
        )
        failures.append(
            {
                "index": i,
                "steps": branch_steps,
                "analysis_sha256": _checked_digest(
                    loaded, request, state, branch_steps, i
                )
                if supported and branch_complete
                else None,
            }
        )
    weekly_teams = {team}
    for partner in sorted(teams - {team}):
        if monotonic() >= deadline:
            break
        try:
            service._weekly_lineup_from_loaded(loaded, partner, partial=partial)
        except ApplicationServiceError:
            continue
        weekly_teams.add(partner)
    impacts = (
        list(
            _impact(snapshot, state, final, teams, projections, deadline, weekly_teams)
        )
        if complete
        else []
    )
    recommendations = (
        _recommend(
            snapshot,
            state,
            team,
            request.actions,
            timing,
            partial.evidence,
            projections,
            deadline,
            weekly_teams,
        )
        if request.discover
        else None
    )
    verify_source()
    annotate(
        completed_actions=sum(step["status"] != "blocked" for step in steps),
        complete=complete,
        simulation_paths=0,
    )
    return {
        "ordinary_capacity": sum(
            rule.capacity
            for rule in snapshot.rules.lineup_slots
            if rule.kind is not SlotKind.RESERVE
        ),
        "reserve_slot_ids": tuple(
            rule.slot_id
            for rule in snapshot.rules.lineup_slots
            if rule.kind is SlotKind.RESERVE
        ),
        "snapshot_id": snapshot.snapshot_id,
        "canonical_sha256": digest,
        "requesting_team_id": team,
        "week": state.scoring_week,
        "steps": steps,
        "complete": complete,
        "initial_roster": _rosters(state, teams),
        "impacts": impacts,
        "analysis_sha256": _checked_digest(loaded, request, state, steps, None)
        if supported and complete
        else None,
        "analysis_lineup_policy": "projected_optimal_full_week" if supported else None,
        "analysis_build": service.build,
        "claim_failure_cases": failures,
        "recommendations": recommendations,
    }
