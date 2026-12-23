"""Read-only, bounded two-team trade discovery using saved roster evidence."""

from dataclasses import replace
from datetime import UTC, datetime
from time import monotonic

from ..canonical.model import SlotKind
from ..current_week import CurrentWeekEvidenceError, build_current_week_input
from ..effective_trades import (
    EffectiveTradeError,
    TradeTransfer,
    inspect_trade_timing,
    resolve_effective_trades,
    traded_roster,
)
from ..evolving_state import (
    IRPolicy,
    TransactionStateError,
    initialize_evolving_state,
    validate_evolving_state,
)
from ..lineup_optimizer import LineupOptimizationError, prepare_lineup_optimization
from ..observed_overflow import observed_bench_overflow_teams
from ..roster_value import RosterValuationError, value_roster_for_ordering
from ..scenario_evaluator import ManualScenario, prepare_manual_transaction
from ..trade_candidates import (
    SingleTradeCandidate,
    SingleTradeSearchConfiguration,
    TradeCandidateError,
    TradeShape,
    breadth_first_trade_candidates,
)
from .acquisition_outlook import (
    COOPERATIVE_SECONDS,
    DISPLAY_LIMIT,
    VALUATION_LIMIT,
    _current_value,
    _missing_ros_evidence,
    _pregame_projections,
    _ros_has_evidence,
)
from .contracts import TradeDiscoveryOption, TradeDiscoveryRequest, TradeDiscoveryResult
from .decision_performance import annotate, measure_call, measured, observed
from .service import ApplicationServiceError


def _outlook(pair):
    if None in pair:
        return "unresolved"
    left, right = pair
    if min(left, right) > 0:
        return "mutual_gain"
    if min(left, right) < 0 < max(left, right):
        return "one_sided"
    if max(left, right) > 0:
        return "gain_and_neutral"
    return "no_modeled_gain"


def _rank(rows, index):
    scored = [
        (option, values[index]) for option, *values in rows if None not in values[index]
    ]
    scored.sort(key=lambda item: (-min(item[1]), -sum(item[1]), item[0].candidate_id))
    return tuple(option for option, _ in scored[:DISPLAY_LIMIT])


@observed("trade_discovery", "explicit_preview")
def discover_trades(service, request: TradeDiscoveryRequest) -> TradeDiscoveryResult:
    deadline = monotonic() + COOPERATIVE_SECONDS
    loaded = service._load(request.snapshot)
    snapshot = loaded.snapshot
    digest = loaded.metadata.canonical_sha256
    team = request.requesting_team_id

    @measured("source_verification")
    def verify_source():
        latest = service.dependencies.store.newest_metadata(
            snapshot.league_id, snapshot.season
        )
        if (
            request.canonical_sha256 != digest
            or latest is None
            or (latest.snapshot_id, latest.canonical_sha256)
            != (snapshot.snapshot_id, digest)
        ):
            raise ApplicationServiceError(
                "trade_discovery_stale",
                "unsupported_configuration",
                "Trade discovery requires the latest saved roster and its exact digest.",
            )

    verify_source()
    rules = snapshot.rules.trades
    if not rules.enabled or rules.trade_limit == 0:
        raise ApplicationServiceError(
            "trade_discovery_blocked",
            "unsupported_configuration",
            "League rules prohibit trades.",
        )
    if (
        rules.deadline_utc is not None
        and max(datetime.now(UTC), snapshot.retrieval_finished_at_utc)
        > rules.deadline_utc
    ):
        raise ApplicationServiceError(
            "trade_discovery_blocked",
            "unsupported_configuration",
            "The league trade deadline has passed.",
        )
    if observed_bench_overflow_teams(snapshot):
        raise ApplicationServiceError(
            "trade_discovery_overflow",
            "unsupported_configuration",
            "Saved roster overflow is unsupported for discovery. Trade Lab remains available.",
        )
    teams = {row.team_id for row in snapshot.teams}
    partners = teams - {team}
    if team not in teams or (
        request.counterparty_team_id is not None
        and request.counterparty_team_id not in partners
    ):
        raise ApplicationServiceError(
            "trade_discovery_team", "invalid_request", "Select distinct saved teams."
        )
    if request.counterparty_team_id is not None:
        partners = {request.counterparty_team_id}
    try:
        output = _evaluate(service, loaded, request, partners, deadline)
    except (
        TradeCandidateError,
        TransactionStateError,
        LineupOptimizationError,
        RosterValuationError,
    ) as exc:
        raise ApplicationServiceError(
            "trade_discovery_unsupported", "unsupported_configuration", str(exc)
        ) from exc
    verify_source()
    annotate(
        stop_reason=output["stop_reason"],
        attempted=output["attempted"],
        simulation_paths=0,
    )
    return TradeDiscoveryResult(
        snapshot_id=snapshot.snapshot_id,
        canonical_sha256=digest,
        requesting_team_id=team,
        scoring_week=snapshot.first_simulation_week,
        **output,
    )


def _evaluate(service, loaded, request, partners, deadline):
    snapshot = loaded.snapshot
    week, requester = snapshot.first_simulation_week, request.requesting_team_id
    state = initialize_evolving_state(
        snapshot, scoring_week=week, ir_policy=IRPolicy.PROJECTION_BASED
    )
    reserve = {
        row.slot_id
        for row in snapshot.rules.lineup_slots
        if row.kind is SlotKind.RESERVE
    }
    starts = {
        row.slot_id
        for row in snapshot.rules.lineup_slots
        if row.kind is SlotKind.STARTER
    }
    starter_ids = {
        row.player_id
        for row in snapshot.players
        if starts.intersection(row.eligible_lineup_slot_ids)
    }
    universe = tuple(
        row.player_id
        for row in state.roster_entries
        if row.team_id in {requester, *partners} and row.lineup_slot_id not in reserve
    )
    targets = frozenset(
        row.player_id
        for row in snapshot.players
        if row.player_id in universe
        and (
            request.target_player_id is None
            or request.target_player_id == row.player_id
        )
        and (
            request.position_id is None
            or request.position_id == row.default_position_id
        )
    )
    shapes = (TradeShape(1, 1),)
    if request.include_multi_player:
        shapes += (TradeShape(1, 2), TradeShape(2, 1), TradeShape(2, 2))
    total, candidates = (0, iter(()))
    if targets and partners:
        total, candidates = measure_call(
            "candidate_generation",
            breadth_first_trade_candidates,
            snapshot,
            state,
            SingleTradeSearchConfiguration(
                requester,
                tuple(sorted(partners)),
                universe,
                shapes,
            ),
            targets=targets
            if request.position_id is not None or request.target_player_id is not None
            else frozenset(),
        )
    partial = None
    supported_weeks, player_weeks = (), {}
    timing_issue = "Trade timing was not verified within the discovery budget."
    if total and monotonic() < deadline:
        responses = tuple(item.response for item in loaded.raw_sources)
        try:
            supported_weeks, player_weeks = measure_call(
                "feasibility_eligibility", inspect_trade_timing, snapshot, responses
            )
        except EffectiveTradeError as exc:
            timing_issue = str(exc)
        try:
            partial = measure_call(
                "input_preparation", build_current_week_input, snapshot, responses
            )
        except CurrentWeekEvidenceError:
            pass
    projections = (
        _pregame_projections(loaded, partial, week) if partial is not None else {}
    )
    has_future = week < snapshot.final_simulation_week
    weekly_cutoff = (monotonic() + deadline) / 2 if has_future else deadline
    allowed_current = {}
    current_cache = {}

    def weekly_value(variant, team):
        if not projections:
            return None
        if team not in allowed_current:
            try:
                service._weekly_lineup_from_loaded(loaded, team, partial=partial)
            except ApplicationServiceError as exc:
                if exc.code != "weekly_lineup_unavailable":
                    raise
                allowed_current[team] = False
            else:
                allowed_current[team] = True
        if not allowed_current[team]:
            return None
        key = (
            team,
            tuple(row for row in variant.roster_entries if row.team_id == team),
        )
        if key not in current_cache:
            current_cache[key] = _current_value(
                snapshot, variant.roster_entries, team, projections
            )
        return current_cache[key]

    examined, rejected, stop = 0, 0, "complete"
    examples, admitted = [], []
    for _ in range(total):
        if examined >= VALUATION_LIMIT:
            stop = "attempt_limit"
            break
        if monotonic() >= weekly_cutoff:
            stop = "time_limit"
            break
        item = measure_call("candidate_and_feasibility", next, candidates)
        examined += 1
        if not isinstance(item, SingleTradeCandidate):
            rejected += 1
            if item.reason not in examples and len(examples) < 3:
                examples.append(item.reason)
            continue
        participants = (requester, item.counterparty_team_id)
        eligibility, effective_week, compatible, detail, variant = _prepare_exchange(
            snapshot,
            state,
            item,
            supported_weeks,
            player_weeks,
            partial,
            timing_issue,
        )
        weekly = ((None, None), (None, None))
        if variant is not None and effective_week == week:
            weekly = tuple(
                _difference(weekly_value(variant, team), weekly_value(state, team))
                for team in participants
            )
        admitted.append(
            (
                item,
                participants,
                weekly,
                eligibility,
                effective_week,
                compatible,
                detail,
                variant,
            )
        )

    assessed = 0
    rows = []
    ros_cache = {}
    if admitted and has_future and monotonic() < deadline:
        workspace = prepare_lineup_optimization(snapshot)
        missing = _missing_ros_evidence(snapshot)
    else:
        workspace = None

    @measured("remaining_season_valuation")
    def future_value(variant, team, first_week):
        key = (
            team,
            first_week,
            variant.roster_entries,
            variant.availability,
            variant.current_waiver_priority,
        )
        if key not in ros_cache:
            result, exact = value_roster_for_ordering(
                snapshot,
                variant,
                team,
                first_scoring_week=first_week,
                lineup_workspace=workspace,
            )
            ros_cache[key] = (
                (result.total_value, exact)
                if _ros_has_evidence(
                    result,
                    variant,
                    team,
                    reserve,
                    starter_ids,
                    missing,
                )
                else None
            )
        return ros_cache[key]

    for (
        item,
        participants,
        weekly,
        eligibility,
        effective_week,
        compatible,
        detail,
        variant,
    ) in admitted:
        ros = ((None, None), (None, None))
        if variant is not None and workspace is not None and monotonic() < deadline:
            first_week = max(week + 1, effective_week)
            ros = tuple(
                _difference(
                    future_value(variant, team, first_week),
                    future_value(state, team, first_week),
                )
                for team in participants
            )
            assessed += 1
        rows.append(
            _option(
                item,
                participants,
                weekly,
                ros,
                eligibility,
                effective_week,
                compatible,
                detail,
            )
        )
    unresolved = tuple(
        option
        for option, week_values, future_values in rows
        if None in (*week_values, *future_values)
    )[:DISPLAY_LIMIT]
    return {
        "combinations": total,
        "attempted": examined,
        "structurally_rejected": rejected,
        "current_week_scored": sum(None not in weekly for _, weekly, _ in rows),
        "rest_of_season_assessed": assessed,
        "rest_of_season_scored": sum(None not in future for _, _, future in rows),
        "stop_reason": stop,
        "rejection_examples": tuple(examples),
        "current_week": _rank(rows, 0),
        "rest_of_season": _rank(rows, 1),
        "unresolved": unresolved,
    }


@measured("feasibility_eligibility")
def _prepare_exchange(snapshot, state, item, weeks, earliest, partial, timing_issue):
    scenario = item.completed_scenario
    if not weeks:
        return "unresolved", None, False, timing_issue, None
    transfers = tuple(
        TradeTransfer(move.player_id, move.from_team_id, move.to_team_id)
        for move in item.explicit_changes
    )
    try:
        (trade,) = resolve_effective_trades(
            snapshot, ((None, transfers),), weeks, earliest
        )
    except EffectiveTradeError as exc:
        return "unresolved", None, False, str(exc), None
    week = trade.scoring_week
    current = week == snapshot.first_simulation_week
    eligibility = "verified_eligible" if current else "later_eligible"
    if scenario.forced_drops or scenario.automatic_additions:
        return (
            "structural_hypothetical",
            week,
            False,
            "Structural completion requires extra moves that timed Trade Lab cannot reproduce.",
            None,
        )
    if current and partial is None:
        return (
            eligibility,
            week,
            False,
            "Trade timing is verified. Current-week analysis evidence is unavailable.",
            None,
        )

    evidence = partial.evidence if partial is not None else None
    try:
        entries = traded_roster(
            snapshot,
            state.roster_entries,
            trade,
            evidence=evidence if current else None,
        )
        variant = replace(state, roster_entries=entries)
        validate_evolving_state(variant, snapshot)
        if partial is not None:
            prepare_manual_transaction(
                snapshot,
                state,
                ManualScenario(scenario.scenario_id, item.explicit_changes),
                trades=(trade,),
                observed_evidence=evidence,
            )
    except (EffectiveTradeError, TransactionStateError) as exc:
        return "blocked", week, False, str(exc), None
    if partial is None:
        return (
            eligibility,
            week,
            False,
            "Later timing is verified. Timed analysis needs current-week evidence.",
            variant,
        )
    return (
        eligibility,
        week,
        True,
        "Saved timing and atomic roster placement verified.",
        variant,
    )


def _difference(value, baseline):
    if value is None or baseline is None:
        return None, None
    return value[0] - baseline[0], value[1] - baseline[1]


def _option(
    item, participants, weekly, ros, eligibility, effective_week, compatible, detail
):
    scenario = item.completed_scenario
    week_values, future_values = (
        tuple(pair[1] for pair in horizon) for horizon in (weekly, ros)
    )
    option = TradeDiscoveryOption(
        candidate_id=item.candidate_id,
        counterparty_team_id=item.counterparty_team_id,
        outgoing_player_ids=item.outgoing_player_ids,
        incoming_player_ids=item.incoming_player_ids,
        eligibility=eligibility,
        effective_week=effective_week,
        analysis_compatible=compatible,
        eligibility_detail=detail,
        completion=tuple(
            {"action": action, "team_id": row.team_id, "player_id": row.player_id}
            for action, events in (
                ("drop", scenario.forced_drops),
                ("add", scenario.automatic_additions),
            )
            for row in events
        ),
        impacts=tuple(
            {
                "team_id": team,
                "current_week_delta": weekly[index][0],
                "rest_of_season_delta": ros[index][0],
            }
            for index, team in enumerate(participants)
        ),
        assumptions=(*item.execution_caveats, *scenario.assumptions),
        current_week_outlook=_outlook(week_values),
        rest_of_season_outlook=_outlook(future_values),
        conflicting_horizons=any(
            left is not None and right is not None and left * right < 0
            for left, right in zip(week_values, future_values, strict=True)
        ),
    )
    return option, week_values, future_values
