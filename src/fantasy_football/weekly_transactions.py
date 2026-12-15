"""Deterministic sequential M2.3d essential-acquisition execution."""

from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import wraps
from typing import Mapping

from fantasy_football.automatic_rosters import AutomaticRosterPolicy
from fantasy_football.canonical.model import LeagueSnapshot, SlotKind
from fantasy_football.canonical.validation import validate_snapshot, validated_snapshot
from fantasy_football.compact_season_state import CompactSeasonState
from fantasy_football.compact_weekly_search import (
    compact_correction_states,
    optimistic_coverage_possible,
)
from fantasy_football.evolving_state import (
    AcquisitionAvailability,
    EvolvingLeagueState,
    IREligibility,
    IRPolicy,
    TransactionErrorCode,
    TransactionPhase,
    TransactionStateError,
    acquisition_blocking_ir_players,
    activate_from_ir,
    add_player,
    apply_successful_waiver_priority,
    drop_player,
    evolving_state_validation_scope,
    place_on_ir,
    validate_evolving_state,
)
from fantasy_football.indexed_weekly import AcquisitionTrial, IndexedWeeklyWindow
from fantasy_football.lineup_optimizer import (
    LineupOptimizationWorkspace,
    optimize_starting_lineup,
    ordinary_acquisition_slot_index,
    ordinary_acquisition_slots,
    prepare_lineup_optimization,
)
from fantasy_football.observed_overflow import (
    has_overflow_permission,
    overflow_scoring_scope,
)
from fantasy_football.prepared_season import PreparedSeason, prepare_season
from fantasy_football.roster_value import (
    opponent_valuation_cache_scope,
    value_roster_for_ordering,
)


class WeeklyTransactionError(ValueError):
    """Raised when the weekly transaction capability cannot execute safely."""


def require_supported_transaction_rules(snapshot: LeagueSnapshot) -> None:
    """Gate the V1 execution policy to its verified traditional-waiver scope."""

    acquisition = snapshot.rules.acquisition
    if acquisition.acquisition_type != "WAIVERS_TRADITIONAL" or acquisition.uses_budget:
        raise WeeklyTransactionError(
            "weekly transaction execution supports only verified non-budget "
            f"WAIVERS_TRADITIONAL leagues; observed {acquisition.acquisition_type!r} "
            f"uses_budget={acquisition.uses_budget}"
        )


def require_supported_weekly_policy(policy):
    if not isinstance(policy, WeeklyTransactionPolicy):
        raise WeeklyTransactionError("policy must be WeeklyTransactionPolicy")
    if not isinstance(policy.waiver_boundary, WaiverBoundaryPolicy):
        raise WeeklyTransactionError(
            f"unsupported waiver boundary policy {policy.waiver_boundary!r}"
        )
    if not policy.reject_incomplete_valuations:
        raise WeeklyTransactionError(
            "ranking incomplete roster valuations has no approved capability policy"
        )


class DecisionOutcome(StrEnum):
    NO_ESSENTIAL_VACANCY = "no_essential_vacancy"
    NO_SUITABLE_CANDIDATE = "no_suitable_candidate"
    NO_LEGAL_PLAN = "no_legal_plan"
    UNRESOLVED_AUTHORIZATION = "unresolved_authorization"
    UNRESOLVED_VALUATION = "unresolved_valuation"
    ACQUIRED = "acquired"


class WaiverBoundaryPolicy(StrEnum):
    """Controlled weekly waiver-processing authorization.

    No live ESPN boundary provider exists yet.  The modeled value is an
    approved simulation assumption; unresolved never authorizes processing.
    """

    UNRESOLVED = "unresolved"
    MODELED_WEEKLY_V1 = "modeled_weekly_v1"


@dataclass(frozen=True, slots=True)
class WeeklyTransactionPolicy:
    waiver_boundary: WaiverBoundaryPolicy = WaiverBoundaryPolicy.UNRESOLVED
    reject_incomplete_valuations: bool = True
    automatic_rosters: AutomaticRosterPolicy | None = None

    def __post_init__(self):
        if self.automatic_rosters is not None and not isinstance(self.automatic_rosters, AutomaticRosterPolicy):
            raise WeeklyTransactionError("automatic_rosters must be AutomaticRosterPolicy or None")


@dataclass(frozen=True, slots=True)
class CandidateRejectionSummary:
    reason: str
    count: int


@dataclass(frozen=True, slots=True)
class SelectedAcquisition:
    phase: TransactionPhase
    pass_number: int
    team_id: int
    acquired_player_id: int
    dropped_player_ids: tuple[int, ...]
    ir_activated_player_ids: tuple[int, ...]
    ir_placed_player_ids: tuple[int, ...]
    vacancy_count_before: int
    vacancy_count_after: int
    resulting_roster_value: float
    tie_break_key: tuple[object, ...]
    ledger_sequences: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class TeamDecision:
    phase: TransactionPhase
    pass_number: int
    team_id: int
    outcome: DecisionOutcome
    vacancy_count_before: int
    candidate_players_considered: int
    correction_states_explored: int
    transaction_sequences_attempted: int
    legally_executable_plans: int
    essential_qualified_plans: int
    valuation_complete_plans: int
    incomplete_valuation_plans: int
    unresolved_authorization_plans: int
    rejection_summaries: tuple[CandidateRejectionSummary, ...]
    selected_player_id: int | None
    failure_codes: tuple[CandidateRejectionSummary, ...] = ()


@dataclass(frozen=True, slots=True)
class WeeklyTransactionResult:
    initial_waiver_priority: tuple[int, ...]
    frozen_initial_priority: tuple[int, ...]
    final_waiver_priority: tuple[int, ...]
    waiver_passes: int
    free_agent_passes: int
    waiver_acquisitions: int
    free_agent_acquisitions: int
    candidate_players_considered: int
    correction_states_explored: int
    transaction_sequences_attempted: int
    unique_legal_resulting_states: int
    roster_value_evaluations: int
    valuation_seconds: float
    decisions: tuple[TeamDecision, ...]
    acquisitions: tuple[SelectedAcquisition, ...]
    assumptions: tuple[str, ...]
    state: EvolvingLeagueState


@dataclass(frozen=True, slots=True)
class _Plan:
    state: EvolvingLeagueState | AcquisitionTrial
    player_id: int
    before_vacancies: int
    after_vacancies: int
    value: float
    exact_value: int
    tie_key: tuple[object, ...]


@dataclass(frozen=True, slots=True)
class _PlanDiagnostics:
    candidate_players: int
    correction_states: int
    sequences_attempted: int
    legal_plans: int
    essential_plans: int
    complete_plans: int
    incomplete_plans: int
    unresolved_plans: int
    rejections: tuple[CandidateRejectionSummary, ...]
    evaluations: int
    valuation_seconds: float
    failure_codes: tuple[CandidateRejectionSummary, ...] = ()


def _ordinary_slot_ids(
    snapshot: LeagueSnapshot,
    player_id: int,
    slot_index: Mapping[int, tuple[int, ...]] | None = None,
) -> tuple[int, ...]:
    if slot_index is not None:
        return slot_index[player_id]
    return ordinary_acquisition_slot_index(snapshot, ordinary_acquisition_slots(snapshot))[player_id]


def _team_owned(state: EvolvingLeagueState, team_id: int) -> tuple[int, ...]:
    return tuple(
        sorted(
            entry.player_id
            for entry in state.roster_entries
            if entry.team_id == team_id
        )
    )


def _ledger_delta(before: EvolvingLeagueState, after: EvolvingLeagueState):
    return after.ledger[len(before.ledger) :]


def _state_effect_key(state: EvolvingLeagueState) -> EvolvingLeagueState:
    """Canonicalize effects while ignoring only the explanatory ledger path."""

    return replace(state, ledger=())


def _required_ir_blockers(
    snapshot: LeagueSnapshot,
    state: EvolvingLeagueState,
    team_id: int,
    *,
    workspace: LineupOptimizationWorkspace | None = None,
) -> tuple[int, ...]:
    """Find recovered reserve occupants in player-ID order."""
    if workspace is not None and state.ir_policy is IRPolicy.PROJECTION_BASED:
        if workspace.snapshot is not snapshot:
            raise WeeklyTransactionError(
                "IR blocker workspace belongs to a different snapshot"
            )
        validate_evolving_state(state, snapshot)
        # Use the post-placement roster and the canonical week's values.
        # Missing and explicit-zero records both fail the positive test.
        records = workspace.week_records[state.scoring_week]
        team_roster = workspace.team_roster(state.roster_entries, team_id)
        return tuple(
            entry.player_id
            for entry in team_roster
            if entry.lineup_slot_id in workspace.reserve_slot_ids
            and records[entry.player_id].effective_projection > 0
        )

    reserve_ids = {
        item.slot_id
        for item in snapshot.rules.lineup_slots
        if item.kind is SlotKind.RESERVE
    }
    owned_reserve = {
        item.player_id
        for item in state.roster_entries
        if item.team_id == team_id and item.lineup_slot_id in reserve_ids
    }
    if state.ir_policy is IRPolicy.PROJECTION_BASED:
        return tuple(
            sorted(
                owned_reserve.intersection(
                    acquisition_blocking_ir_players(state, snapshot)
                )
            )
        )
    evidence = {
        item.player_id: item
        for item in state.ir_eligibility_evidence
        if item.scoring_week == state.scoring_week
    }
    return tuple(
        sorted(
            player_id
            for player_id in owned_reserve
            if player_id in evidence
            and evidence[player_id].eligibility is IREligibility.INELIGIBLE
        )
    )


def _correction_states(
    snapshot: LeagueSnapshot,
    state: EvolvingLeagueState,
    team_id: int,
    slot_index: Mapping[int, tuple[int, ...]] | None = None,
) -> tuple[EvolvingLeagueState, ...]:
    """Exhaustively enumerate finite reactive IR correction effects.

    Each owned player can move ordinary->IR or required IR->ordinary at most
    once in this search. Drops are irreversible within the cycle. Therefore
    every edge consumes an unconsumed player transition and the graph is
    finite without an artificial depth cap.
    """

    reserve_slots = tuple(
        sorted(
            rule.slot_id
            for rule in snapshot.rules.lineup_slots
            if rule.kind is SlotKind.RESERVE and rule.capacity > 0
        )
    )
    player_map = {item.player_id: item for item in snapshot.players}
    # state, players activated by this search, players placed by this search
    frontier = [(state, frozenset(), frozenset())]
    discovered_effects: dict[EvolvingLeagueState, EvolvingLeagueState] = {
        _state_effect_key(state): state
    }
    visited = {(_state_effect_key(state), frozenset(), frozenset())}
    cursor = 0
    while cursor < len(frontier):
        candidate, activated, placed = frontier[cursor]
        cursor += 1
        transitions: list[
            tuple[EvolvingLeagueState, frozenset[int], frozenset[int]]
        ] = []

        for blocker in _required_ir_blockers(snapshot, candidate, team_id):
            if blocker in placed:
                continue
            for slot_id in _ordinary_slot_ids(snapshot, blocker, slot_index):
                try:
                    corrected = activate_from_ir(
                        candidate,
                        snapshot,
                        team_id=team_id,
                        player_id=blocker,
                        ordinary_slot_id=slot_id,
                    )
                except TransactionStateError:
                    pass
                else:
                    transitions.append((corrected, activated | {blocker}, placed))
                    continue
                # A drop is reactive only when activation without it is not
                # legal for this destination.
                for drop_id in tuple(
                    player_id
                    for player_id in _team_owned(candidate, team_id)
                    if player_id != blocker
                ):
                    try:
                        corrected = activate_from_ir(
                            candidate,
                            snapshot,
                            team_id=team_id,
                            player_id=blocker,
                            ordinary_slot_id=slot_id,
                            drop_player_id=drop_id,
                        )
                    except TransactionStateError:
                        continue
                    transitions.append((corrected, activated | {blocker}, placed))

        # A verified injured ordinary occupant may move to IR to create the
        # capacity needed by the eventual essential add. It cannot be moved
        # back during this same correction search.
        for entry in tuple(
            sorted(candidate.roster_entries, key=lambda item: item.player_id)
        ):
            if (
                entry.team_id != team_id
                or entry.player_id in activated
                or entry.player_id in placed
            ):
                continue
            if entry.lineup_slot_id in reserve_slots:
                continue
            player = player_map[entry.player_id]
            if player.injury_status not in {"OUT", "IR"}:
                continue
            for reserve_id in reserve_slots:
                try:
                    corrected = place_on_ir(
                        candidate,
                        snapshot,
                        team_id=team_id,
                        player_id=entry.player_id,
                        reserve_slot_id=reserve_id,
                    )
                except TransactionStateError:
                    continue
                transitions.append((corrected, activated, placed | {entry.player_id}))

        for corrected, next_activated, next_placed in sorted(
            transitions,
            key=lambda item: (
                repr(item[0].roster_entries),
                tuple(sorted(item[1])),
                tuple(sorted(item[2])),
            ),
        ):
            key = _state_effect_key(corrected)
            search_key = (key, next_activated, next_placed)
            if search_key in visited:
                continue
            visited.add(search_key)
            discovered_effects.setdefault(key, corrected)
            frontier.append((corrected, next_activated, next_placed))
    return tuple(
        discovered_effects[key] for key in sorted(discovered_effects, key=repr)
    )


def _corrections_are_relevant(
    before: EvolvingLeagueState, after: EvolvingLeagueState
) -> bool:
    """Require every IR placement to enable a later activation or final add.

    Relevance is evaluated on the complete path, not greedily at the
    intermediate placement. Slot capacities are units, so each placement must
    have a distinct later consumer of the ordinary slot unit it released.
    """

    records = _ledger_delta(before, after)
    consumers = [
        record for record in records if record.action.value in {"ir_activate", "add"}
    ]
    consumed: set[int] = set()
    for placement in (
        record for record in records if record.action.value == "ir_place"
    ):
        match = next(
            (
                index
                for index, consumer in enumerate(consumers)
                if index not in consumed
                and consumer.sequence > placement.sequence
                and consumer.resulting_slot_id == placement.prior_slot_id
            ),
            None,
        )
        if match is None:
            return False
        consumed.add(match)
    return True


def _optimistic_coverage_possible(
    snapshot: LeagueSnapshot,
    state: EvolvingLeagueState,
    team_id: int,
    candidate_id: int,
    baseline_filled: int,
    workspace: LineupOptimizationWorkspace,
) -> bool:
    """Necessary (not sufficient) condition for an essential acquisition.

    Ignore roster capacities and potential drops, and allow every currently
    ordinary owned player plus the candidate to be reassigned to any eligible
    starting slot. If even this relaxed bipartite matching cannot exceed the
    original coverage, no legal drop/add outcome from this correction state can.
    This deliberately does not use projection rankings or fixed candidate caps.
    """
    week = workspace.week_records[state.scoring_week]
    players = workspace.players
    candidate_week = week.get(candidate_id)
    if candidate_week is None or not candidate_week.projected_lineup_available:
        return False
    starter_slots = tuple(slot.lineup_slot_id for slot in workspace.slots)
    if not set(players[candidate_id].eligible_lineup_slot_ids).intersection(
        starter_slots
    ):
        return False
    ordinary = (
        entry.player_id
        for entry in state.roster_entries
        if entry.team_id == team_id
        and entry.lineup_slot_id not in workspace.reserve_slot_ids
    )
    eligible_ids = tuple(ordinary) + (candidate_id,)
    assigned: dict[int, int] = {}

    def assign(player_id: int, visited: set[int]) -> bool:
        for slot_index, slot_id in enumerate(starter_slots):
            if (
                slot_index in visited
                or slot_id not in players[player_id].eligible_lineup_slot_ids
            ):
                continue
            visited.add(slot_index)
            incumbent = assigned.get(slot_index)
            if incumbent is None or assign(incumbent, visited):
                assigned[slot_index] = player_id
                return True
        return False

    filled = 0
    for player_id in eligible_ids:
        record = week.get(player_id)
        if record is None or not record.projected_lineup_available:
            continue
        if assign(player_id, set()):
            filled += 1
            if filled > baseline_filled:
                return True
    return False


def _experimental_compact_add(
    prepared: PreparedSeason,
    state: EvolvingLeagueState,
    *,
    team_id: int,
    player_id: int,
    lineup_slot_id: int,
    phase: TransactionPhase,
) -> EvolvingLeagueState:
    """Experimental transaction boundary; reference state remains authoritative.

    Conversion and reconstruction are included in performance measurements.
    This must not be enabled by default before end-to-end parity gates pass.
    """
    compact = CompactSeasonState.from_reference(prepared, state)
    compact.add_player(
        team_id=team_id,
        player_id=player_id,
        lineup_slot_id=lineup_slot_id,
        phase=phase,
    )
    return compact.to_reference()


@opponent_valuation_cache_scope
def _enumerate_plans(
    snapshot: LeagueSnapshot,
    state: EvolvingLeagueState,
    *,
    team_id: int,
    phase: TransactionPhase,
    lineup_workspace: LineupOptimizationWorkspace | None = None,
    experimental_prepared: PreparedSeason | None = None,
    experimental_indexed_coverage: bool = False,
    experimental_compact_corrections: bool = False,
    valuation_cache: OrderedDict[tuple[int, EvolvingLeagueState], tuple[bool, float, int]]
    | None = None,
) -> tuple[
    tuple[_Plan, ...],
    _PlanDiagnostics,
    int,
    tuple[EvolvingLeagueState, ...],
    tuple[EvolvingLeagueState, ...],
]:
    def acquire(
        candidate_state: EvolvingLeagueState,
        *,
        team_id: int,
        player_id: int,
        lineup_slot_id: int,
        phase: TransactionPhase,
    ) -> EvolvingLeagueState:
        if experimental_prepared is None:
            return add_player(
                candidate_state,
                snapshot,
                team_id=team_id,
                player_id=player_id,
                lineup_slot_id=lineup_slot_id,
                phase=phase,
            )
        return _experimental_compact_add(
            experimental_prepared,
            candidate_state,
            team_id=team_id,
            player_id=player_id,
            lineup_slot_id=lineup_slot_id,
            phase=phase,
        )

    workspace = lineup_workspace or prepare_lineup_optimization(snapshot)
    values = valuation_cache if valuation_cache is not None else OrderedDict()
    baseline = optimize_starting_lineup(
        snapshot, team_id, state.scoring_week, roster_entries=state.roster_entries,
        workspace=workspace,
    )
    required_status = (
        AcquisitionAvailability.WAIVERS
        if phase is TransactionPhase.WAIVER
        else AcquisitionAvailability.FREE_AGENT
    )
    available = tuple(
        sorted(
            item.player_id
            for item in state.availability
            if item.status is required_status
        )
    )
    reasons: dict[str, int] = {}
    failure_codes: dict[str, int] = {}

    def record_failure(stage: str, error: TransactionStateError) -> None:
        code = (
            error.code.value
            if isinstance(error.code, TransactionErrorCode)
            else str(error.code)
        )
        key = f"{stage}:{code}"
        failure_codes[key] = failure_codes.get(key, 0) + 1

    plans_by_state: dict[EvolvingLeagueState, _Plan] = {}
    legal_states: dict[EvolvingLeagueState, EvolvingLeagueState] = {}
    essential_states: dict[EvolvingLeagueState, EvolvingLeagueState] = {}
    correction_count = 0
    attempted = 0
    legal = 0
    essential = 0
    complete = 0
    incomplete = 0
    unresolved = 0
    evaluations = 0
    valuation_seconds = 0.0
    # Correction reachability depends on the acting roster, evidence, and IR
    # policy—not on the eventual acquisition identity. Explore this exact graph
    # once and reuse its immutable states for every declared pool candidate.
    slots, projected_available = workspace.acquisition_preparation(state.scoring_week)
    slot_index = slots.ordinary_by_player
    if experimental_compact_corrections:
        correction_prepared = experimental_prepared or prepare_season(snapshot)
        compact_states = compact_correction_states(
            correction_prepared,
            CompactSeasonState.from_reference(correction_prepared, state),
            team_id,
        )
        corrections = tuple(
            sorted(
                (candidate.to_reference() for candidate in compact_states),
                key=lambda candidate: repr(_state_effect_key(candidate)),
            )
        )
    else:
        corrections = _correction_states(snapshot, state, team_id, slot_index)
    correction_count = len(corrections)
    dropped_states: dict[tuple[int, int], EvolvingLeagueState | TransactionStateError] = {}
    # Multiple legal transaction paths can yield the same roster. Lineup
    # coverage depends on roster entries, not transaction ledger history.
    # Bound the cache so large searches do not retain every explored roster.
    lineup_vacancies: OrderedDict[tuple, tuple[int, float]] = OrderedDict()
    prepared_coverage = (
        (
            experimental_prepared
            if experimental_prepared is not None
            else prepare_season(snapshot)
        )
        if experimental_indexed_coverage
        else None
    )
    compact_corrections = (
        {
            id(corrected): CompactSeasonState.from_reference(
                prepared_coverage, corrected
            )
            for corrected in corrections
        }
        if prepared_coverage is not None
        else {}
    )
    # Vacancy-first candidate discovery: group available players by their
    # starting-slot eligibility and projection availability. Coverage feasibility
    # depends on this signature and the corrected roster, not player identity.
    # Resolve the matching problem once per signature/correction, then visit
    # only feasible candidates in the original player-ID order. The existing
    # transaction/waiver executor remains authoritative and sequential.
    signature_players: dict[tuple[tuple[int, ...], bool], list[int]] = {}
    for player_id in available:
        signature = (
            slots.starter_eligibility[player_id],
            player_id in projected_available,
        )
        signature_players.setdefault(signature, []).append(player_id)
    feasible_by_player: dict[int, list[EvolvingLeagueState]] = {}
    rejected_coverage = 0
    for corrected in corrections:
        for signature, players in signature_players.items():
            representative = players[0]
            if prepared_coverage is not None:
                possible = optimistic_coverage_possible(
                    prepared_coverage,
                    compact_corrections[id(corrected)],
                    team_id=team_id,
                    candidate_id=representative,
                    baseline_filled=baseline.filled_starting_slot_count,
                    starting_slot_ids=slots.starters,
                    projected_available=projected_available,
                )
            else:
                possible = _optimistic_coverage_possible(
                    snapshot,
                    corrected,
                    team_id,
                    representative,
                    baseline.filled_starting_slot_count,
                    workspace,
                )
            if possible:
                for player_id in players:
                    feasible_by_player.setdefault(player_id, []).append(corrected)
            else:
                rejected_coverage += len(players)
    if rejected_coverage:
        reasons["cannot_improve_starter_coverage"] = rejected_coverage
    # Preserve the reference rejection accounting for candidates with no
    # feasible correction, without entering the expensive transaction search.
    reasons["ineligible_for_configured_slots"] = sum(
        player_id not in feasible_by_player for player_id in available
    )
    if not reasons["ineligible_for_configured_slots"]:
        del reasons["ineligible_for_configured_slots"]
    for player_id in available:
        if player_id not in feasible_by_player:
            continue
        player_had_structural_option = False
        for corrected in feasible_by_player[player_id]:
            owned = _team_owned(corrected, team_id)
            for slot_id in _ordinary_slot_ids(snapshot, player_id, slot_index):
                player_had_structural_option = True
                operations: list[tuple[int | None, EvolvingLeagueState]] = []
                attempted += 1
                try:
                    direct = acquire(
                        corrected,
                        team_id=team_id,
                        player_id=player_id,
                        lineup_slot_id=slot_id,
                        phase=phase,
                    )
                except TransactionStateError as exc:
                    record_failure("direct_add", exc)
                    direct_error = str(exc)
                    direct_exception = exc
                else:
                    direct_error = None
                    direct_exception = None
                    operations.append((None, direct))
                if direct_error is not None:
                    # Drops are reactive only when the no-drop add is illegal.
                    for drop_id in owned:
                        # A drop in a different slot cannot resolve a full
                        # destination slot. Avoid constructing a doomed state;
                        # all other failure types still use the authoritative
                        # transaction engine.
                        if (
                            isinstance(direct_exception, TransactionStateError)
                            and direct_exception.code
                            is TransactionErrorCode.SLOT_CAPACITY
                            and next(
                                entry.lineup_slot_id
                                for entry in corrected.roster_entries
                                if entry.team_id == team_id
                                and entry.player_id == drop_id
                            )
                            != slot_id
                        ):
                            continue
                        attempted += 1
                        drop_key = (id(corrected), drop_id)
                        dropped = dropped_states.get(drop_key)
                        if dropped is None:
                            try:
                                dropped = drop_player(
                                    corrected,
                                    snapshot,
                                    team_id=team_id,
                                    player_id=drop_id,
                                    phase=TransactionPhase.ROSTER_CORRECTION,
                                )
                            except TransactionStateError as exc:
                                dropped = exc
                            dropped_states[drop_key] = dropped
                        try:
                            if isinstance(dropped, TransactionStateError):
                                raise dropped
                            if experimental_prepared is None:
                                resulting = acquire(
                                    dropped,
                                    team_id=team_id,
                                    player_id=player_id,
                                    lineup_slot_id=slot_id,
                                    phase=phase,
                                )
                            else:
                                # Keep both operations indexed; reconstruct only
                                # the successful resulting state, not each step.
                                compact = CompactSeasonState.from_reference(
                                    experimental_prepared,
                                    corrected,
                                )
                                compact.drop_player(
                                    team_id=team_id,
                                    player_id=drop_id,
                                    phase=TransactionPhase.ROSTER_CORRECTION,
                                )
                                compact.add_player(
                                    team_id=team_id,
                                    player_id=player_id,
                                    lineup_slot_id=slot_id,
                                    phase=phase,
                                )
                                resulting = compact.to_reference()
                        except TransactionStateError as exc:
                            record_failure(
                                "drop"
                                if isinstance(dropped, TransactionStateError)
                                else "add_after_drop",
                                exc,
                            )
                            text = str(exc)
                            if "unknown" in text or "unresolved" in text:
                                category = "unresolved_authorization"
                                unresolved += 1
                            elif "undroppable" in text or "protected" in text:
                                category = "drop_protection"
                            elif "acquisition limit" in text:
                                category = "acquisition_limit"
                            elif "capacity" in text:
                                category = "roster_capacity"
                            elif "prohibited" in text or "hold" in text:
                                category = "availability_restriction"
                            else:
                                category = "illegal_transaction"
                            reasons[category] = reasons.get(category, 0) + 1
                            continue
                        operations.append((drop_id, resulting))
                    # The failed direct attempt is itself diagnostic evidence.
                    text = direct_error
                    if "unknown" in text or "unresolved" in text:
                        category = "unresolved_authorization"
                        unresolved += 1
                    elif "acquisition limit" in text:
                        category = "acquisition_limit"
                    elif "capacity" in text:
                        category = "roster_capacity"
                    elif "prohibited" in text or "hold" in text:
                        category = "availability_restriction"
                    else:
                        category = "illegal_transaction"
                    reasons[category] = reasons.get(category, 0) + 1

                for drop_id, resulting in operations:
                    legal += 1
                    legal_states.setdefault(_state_effect_key(resulting), resulting)
                    if not _corrections_are_relevant(state, resulting):
                        reasons["irrelevant_ir_correction"] = (
                            reasons.get("irrelevant_ir_correction", 0) + 1
                        )
                        continue
                    roster_key = resulting.roster_entries
                    lineup_result = lineup_vacancies.get(roster_key)
                    if lineup_result is None:
                        optimized = optimize_starting_lineup(
                            snapshot,
                            team_id,
                            state.scoring_week,
                            roster_entries=roster_key,
                            workspace=workspace,
                        )
                        lineup_result = (
                            optimized.vacancy_count,
                            optimized.total_projected_points,
                        )
                        lineup_vacancies[roster_key] = lineup_result
                        if len(lineup_vacancies) > 1024:
                            lineup_vacancies.popitem(last=False)
                    else:
                        lineup_vacancies.move_to_end(roster_key)
                    after_vacancies, _current_week_points = lineup_result
                    if after_vacancies >= baseline.vacancy_count:
                        reasons["no_coverage_improvement"] = (
                            reasons.get("no_coverage_improvement", 0) + 1
                        )
                        continue
                    essential += 1
                    effect_key = _state_effect_key(resulting)
                    essential_states.setdefault(effect_key, resulting)
                    state_key = (team_id, effect_key)
                    cached_value = values.get(state_key)
                    if cached_value is None:
                        started = time.perf_counter()
                        value, exact_value = value_roster_for_ordering(
                            snapshot,
                            resulting,
                            team_id,
                            lineup_workspace=workspace,
                        )
                        cached_value = (value.is_complete, value.total_value, exact_value)
                        elapsed = time.perf_counter() - started
                        evaluations += 1
                        valuation_seconds += elapsed
                        values[state_key] = cached_value
                        values.move_to_end(state_key)
                        # A single candidate sweep can revisit the same effect
                        # through different correction/drop paths. Keep enough
                        # exact-state valuations to avoid early eviction during
                        # that sweep, while retaining a bounded cache.
                        while len(values) > 2048:
                            values.popitem(last=False)
                    else:
                        values.move_to_end(state_key)
                    value_complete, total_value, exact_value = cached_value
                    if not value_complete:
                        reasons["incomplete_valuation"] = (
                            reasons.get("incomplete_valuation", 0) + 1
                        )
                        incomplete += 1
                        continue
                    complete += 1
                    records = _ledger_delta(state, resulting)
                    dropped = tuple(
                        sorted(
                            record.player_id
                            for record in records
                            if record.action.value == "drop"
                            and record.player_id is not None
                        )
                    )
                    activated = tuple(
                        sorted(
                            record.player_id
                            for record in records
                            if record.action.value == "ir_activate"
                            and record.player_id is not None
                        )
                    )
                    placed = tuple(
                        sorted(
                            record.player_id
                            for record in records
                            if record.action.value == "ir_place"
                            and record.player_id is not None
                        )
                    )
                    tie_key = (player_id, dropped, activated, placed, slot_id)
                    plan = _Plan(
                        resulting,
                        player_id,
                        baseline.vacancy_count,
                        after_vacancies,
                        total_value,
                        exact_value,
                        tie_key,
                    )
                    key = _state_effect_key(resulting)
                    incumbent = plans_by_state.get(key)
                    if incumbent is None or plan.tie_key < incumbent.tie_key:
                        plans_by_state[key] = plan
        if not player_had_structural_option:
            reasons["ineligible_for_configured_slots"] = (
                reasons.get("ineligible_for_configured_slots", 0) + 1
            )
    # If the bounded shortlist cannot produce an essential legal acquisition,
    # retry the authoritative full pool. This preserves the existing fallback
    # for teams whose best projected players cannot actually be acquired.
    plans = tuple(plans_by_state[key] for key in sorted(plans_by_state, key=repr))
    return (
        plans,
        _PlanDiagnostics(
            len(available),
            correction_count,
            attempted,
            legal,
            essential,
            complete,
            incomplete,
            unresolved,
            tuple(
                CandidateRejectionSummary(reason, count)
                for reason, count in sorted(reasons.items())
            ),
            evaluations,
            valuation_seconds,
            tuple(
                CandidateRejectionSummary(reason, count)
                for reason, count in sorted(failure_codes.items())
            ),
        ),
        len(legal_states),
        (tuple(legal_states[key] for key in sorted(legal_states, key=repr))),
        tuple(essential_states[key] for key in sorted(essential_states, key=repr)),
    )


def _choose(plans: tuple[_Plan, ...]) -> _Plan | None:
    if not plans:
        return None
    return min(plans, key=lambda item: (-item.exact_value, item.tie_key))


def _validated_weekly_snapshot(function):
    """Validate one immutable snapshot for the duration of a weekly search."""

    @wraps(function)
    def wrapped(snapshot, state, *args, **kwargs):
        overflow_teams = tuple(
            team for team in state.current_waiver_priority
            if has_overflow_permission(state, team)
        )
        with validated_snapshot(snapshot), overflow_scoring_scope(snapshot, overflow_teams):
            return function(snapshot, state, *args, **kwargs)

    return wrapped


@_validated_weekly_snapshot
@evolving_state_validation_scope
def execute_weekly_essential_transactions(
    snapshot: LeagueSnapshot,
    state: EvolvingLeagueState,
    policy: WeeklyTransactionPolicy,
    *,
    eligible_team_ids: tuple[int, ...] | None = None,
    experimental_compact_acquisitions: bool = False,
    experimental_indexed_coverage: bool = False,
    experimental_compact_corrections: bool = False,
    lineup_workspace: LineupOptimizationWorkspace | None = None,
    _indexed: IndexedWeeklyWindow | None = None,
) -> WeeklyTransactionResult:
    """Execute one immutable sequential weekly waiver/free-agent window.

    ``eligible_team_ids`` controls only which managers may act in this window.
    Shared ownership, availability, opponent demand, and valuation still use the
    complete league state.  ``None`` preserves the accepted all-team behavior.
    """

    validate_snapshot(snapshot)
    validate_evolving_state(state, snapshot)
    if _indexed is not None:
        _indexed.counts.boundary_validations += 1
        if (
            _indexed.prepared.snapshot is not snapshot
            or state.ir_policy is not IRPolicy.PROJECTION_BASED
            or policy.automatic_rosters is None
            or policy.waiver_boundary is not WaiverBoundaryPolicy.MODELED_WEEKLY_V1
            or any(has_overflow_permission(state, team) for team in state.current_waiver_priority)
        ):
            raise WeeklyTransactionError("unsupported indexed weekly input")
    require_supported_transaction_rules(snapshot)
    if (
        state.scoring_week < snapshot.first_simulation_week
        or state.scoring_week > snapshot.final_simulation_week
    ):
        raise WeeklyTransactionError(
            "state scoring week is outside the canonical simulation horizon"
        )
    require_supported_weekly_policy(policy)
    team_ids = {item.team_id for item in snapshot.teams}
    if eligible_team_ids is None:
        eligible = team_ids
    else:
        if not isinstance(eligible_team_ids, tuple):
            raise WeeklyTransactionError("eligible_team_ids must be an immutable tuple")
        if len(eligible_team_ids) != len(set(eligible_team_ids)):
            raise WeeklyTransactionError("eligible_team_ids must be unique")
        unknown = set(eligible_team_ids) - team_ids
        if unknown:
            raise WeeklyTransactionError(
                f"eligible_team_ids contain unknown teams {sorted(unknown)}"
            )
        eligible = set(eligible_team_ids)

    initial = state.current_waiver_priority
    frozen = state.initial_window_waiver_priority
    current = state
    decisions: list[TeamDecision] = []
    acquisitions: list[SelectedAcquisition] = []
    total_candidates = 0
    total_corrections = 0
    total_attempted = 0
    total_unique_legal = 0
    total_evaluations = 0
    valuation_seconds = 0.0
    lineup_workspace = lineup_workspace or prepare_lineup_optimization(snapshot)
    valuation_cache: OrderedDict[
        tuple[int, EvolvingLeagueState], tuple[bool, float, int]
    ] = OrderedDict()
    experimental_prepared = None
    if experimental_compact_acquisitions or policy.automatic_rosters is not None:
        if lineup_workspace.prepared_season is None:
            lineup_workspace.prepared_season = prepare_season(snapshot)
        experimental_prepared = lineup_workspace.prepared_season
    ownership = None
    if policy.automatic_rosters is not None:
        from fantasy_football.automatic_rosters import (
            prepared_ownership,
            reconcile_ir,
            release_modeled_drops,
        )

        ownership = prepared_ownership(
            snapshot, policy.automatic_rosters, lineup_workspace
        )
        current = release_modeled_drops(snapshot, current, modeled_boundary=(
            policy.waiver_boundary is WaiverBoundaryPolicy.MODELED_WEEKLY_V1))
        current = reconcile_ir(
            snapshot,
            current,
            eligible,
            lineup_workspace,
            experimental_prepared,
            ownership,
        )

    if _indexed is not None:
        if _indexed.prepared is not experimental_prepared:
            raise WeeklyTransactionError("indexed weekly preparation identity changed")
        _indexed.start(current)

    def run_phase(phase: TransactionPhase, order_factory) -> tuple[int, int]:
        nonlocal current, total_candidates, total_corrections, total_attempted
        nonlocal total_unique_legal, total_evaluations, valuation_seconds
        pass_number = 0
        successes = 0
        while True:
            pass_number += 1
            progress = False
            order = tuple(
                team_id for team_id in order_factory(current) if team_id in eligible
            )
            for team_id in order:
                lineup = (
                    _indexed.lineup(lineup_workspace, team_id) if _indexed is not None
                    else optimize_starting_lineup(
                        snapshot, team_id, current.scoring_week,
                        roster_entries=current.roster_entries, workspace=lineup_workspace,
                    )
                )
                if lineup.vacancy_count == 0:
                    decisions.append(
                        TeamDecision(
                            phase,
                            pass_number,
                            team_id,
                            DecisionOutcome.NO_ESSENTIAL_VACANCY,
                            0,
                            0,
                            0,
                            0,
                            0,
                            0,
                            0,
                            0,
                            0,
                            (),
                            None,
                        )
                    )
                    continue
                if policy.automatic_rosters is not None:
                    from fantasy_football.automatic_rosters import acquisition_plans

                    (
                        plans,
                        diagnostic,
                        unique_legal,
                        _legal_states,
                        _essential_states,
                    ) = acquisition_plans(
                        snapshot,
                        current,
                        team_id,
                        phase,
                        lineup_workspace,
                        experimental_prepared,
                        ownership,
                        indexed=_indexed,
                        before=lineup,
                    )
                else:
                    (
                        plans,
                        diagnostic,
                        unique_legal,
                        _legal_states,
                        _essential_states,
                    ) = _enumerate_plans(
                        snapshot,
                        current,
                        team_id=team_id,
                        phase=phase,
                        lineup_workspace=lineup_workspace,
                        experimental_prepared=experimental_prepared,
                        experimental_indexed_coverage=experimental_indexed_coverage,
                        experimental_compact_corrections=experimental_compact_corrections,
                        valuation_cache=valuation_cache,
                    )
                total_candidates += diagnostic.candidate_players
                total_corrections += diagnostic.correction_states
                total_attempted += diagnostic.sequences_attempted
                total_unique_legal += unique_legal
                total_evaluations += diagnostic.evaluations
                valuation_seconds += diagnostic.valuation_seconds
                selected = None if diagnostic.incomplete_plans else _choose(plans)
                if selected is None:
                    outcome = (
                        DecisionOutcome.UNRESOLVED_VALUATION
                        if diagnostic.incomplete_plans
                        else DecisionOutcome.UNRESOLVED_AUTHORIZATION
                        if diagnostic.unresolved_plans
                        else DecisionOutcome.NO_LEGAL_PLAN
                        if diagnostic.sequences_attempted
                        else DecisionOutcome.NO_SUITABLE_CANDIDATE
                    )
                    decisions.append(
                        TeamDecision(
                            phase,
                            pass_number,
                            team_id,
                            outcome,
                            lineup.vacancy_count,
                            diagnostic.candidate_players,
                            diagnostic.correction_states,
                            diagnostic.sequences_attempted,
                            diagnostic.legal_plans,
                            diagnostic.essential_plans,
                            diagnostic.complete_plans,
                            diagnostic.incomplete_plans,
                            diagnostic.unresolved_plans,
                            diagnostic.rejections,
                            None,
                            diagnostic.failure_codes,
                        )
                    )
                    if outcome is DecisionOutcome.UNRESOLVED_VALUATION:
                        return pass_number, successes
                    continue
                if _indexed is None:
                    before = current
                    current = selected.state
                    if phase is TransactionPhase.WAIVER:
                        current = apply_successful_waiver_priority(
                            current, snapshot, team_id=team_id
                        )
                    records = _ledger_delta(before, current)
                else:
                    records = _indexed.commit(
                        selected.state, team_id, phase is TransactionPhase.WAIVER,
                    )
                dropped = tuple(
                    sorted(
                        record.player_id
                        for record in records
                        if record.action.value == "drop"
                        and record.player_id is not None
                    )
                )
                activated = tuple(
                    sorted(
                        record.player_id
                        for record in records
                        if record.action.value == "ir_activate"
                        and record.player_id is not None
                    )
                )
                placed = tuple(
                    sorted(
                        record.player_id
                        for record in records
                        if record.action.value == "ir_place"
                        and record.player_id is not None
                    )
                )
                acquisitions.append(
                    SelectedAcquisition(
                        phase,
                        pass_number,
                        team_id,
                        selected.player_id,
                        dropped,
                        activated,
                        placed,
                        selected.before_vacancies,
                        selected.after_vacancies,
                        selected.value,
                        selected.tie_key,
                        tuple(record.sequence for record in records),
                    )
                )
                decisions.append(
                    TeamDecision(
                        phase,
                        pass_number,
                        team_id,
                        DecisionOutcome.ACQUIRED,
                        selected.before_vacancies,
                        diagnostic.candidate_players,
                        diagnostic.correction_states,
                        diagnostic.sequences_attempted,
                        diagnostic.legal_plans,
                        diagnostic.essential_plans,
                        diagnostic.complete_plans,
                        diagnostic.incomplete_plans,
                        diagnostic.unresolved_plans,
                        diagnostic.rejections,
                        selected.player_id,
                        diagnostic.failure_codes,
                    )
                )
                successes += 1
                progress = True
            if not progress:
                return pass_number, successes

    if policy.waiver_boundary is WaiverBoundaryPolicy.MODELED_WEEKLY_V1:
        waiver_passes, waiver_successes = run_phase(
            TransactionPhase.WAIVER,
            lambda current_state: (
                current_state.current_waiver_priority if _indexed is None else _indexed.priority()
            ),
        )
    else:
        waiver_passes, waiver_successes = 0, 0
        if any(
            item.status is AcquisitionAvailability.WAIVERS
            for item in current.availability
        ):
            for team_id in current.current_waiver_priority:
                vacancy_count = optimize_starting_lineup(
                    snapshot,
                    team_id,
                    current.scoring_week,
                    roster_entries=current.roster_entries,
                ).vacancy_count
                if vacancy_count == 0:
                    continue
                decisions.append(
                    TeamDecision(
                        TransactionPhase.WAIVER,
                        0,
                        team_id,
                        DecisionOutcome.UNRESOLVED_AUTHORIZATION,
                        vacancy_count,
                        0,
                        0,
                        0,
                        0,
                        0,
                        0,
                        0,
                        1,
                        (
                            CandidateRejectionSummary(
                                "waiver_processing_boundary_unresolved", 1
                            ),
                        ),
                        None,
                    )
                )

    free_agent_order = tuple(reversed(frozen))
    free_agent_passes, free_agent_successes = (
        (0, 0) if decisions and decisions[-1].outcome is DecisionOutcome.UNRESOLVED_VALUATION
        else run_phase(TransactionPhase.FREE_AGENT, lambda _current_state: free_agent_order)
    )
    if _indexed is not None:
        current = _indexed.finish(current)
        _indexed.counts.boundary_validations += 1
    validate_evolving_state(current, snapshot)
    assumptions = (
        "essential_coverage_improvement_only_v1",
        "highest_resulting_remaining_season_value_v1",
        "reverse_frozen_initial_priority_free_agents_v1",
    ) + (
        ("modeled_weekly_waiver_boundary_v1",)
        if policy.waiver_boundary is WaiverBoundaryPolicy.MODELED_WEEKLY_V1
        else ()
    )
    if policy.automatic_rosters is not None:
        assumptions = tuple(
            item
            for item in assumptions
            if item != "highest_resulting_remaining_season_value_v1"
        ) + (
            "mandatory-marginal-lineup-v1",
            "modeled_own_drop_future_weekly_release_v1",
        )
    return WeeklyTransactionResult(
        initial,
        frozen,
        current.current_waiver_priority,
        waiver_passes,
        free_agent_passes,
        waiver_successes,
        free_agent_successes,
        total_candidates,
        total_corrections,
        total_attempted,
        total_unique_legal,
        total_evaluations,
        valuation_seconds,
        tuple(decisions),
        tuple(acquisitions),
        assumptions,
        current,
    )
