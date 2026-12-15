"""Exact deterministic projected-points lineup optimization reference implementation."""

from __future__ import annotations

import math
from collections import Counter, OrderedDict
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Mapping

from fantasy_football.canonical.model import (
    LeagueRules,
    LeagueSnapshot,
    LineupSlotRule,
    Player,
    PlayerWeek,
    RosterEntry,
    SlotKind,
)
from fantasy_football.canonical.validation import (
    supports_immutable_snapshot_reuse,
    validate_snapshot,
)
from fantasy_football.exact_scores import score_units
from fantasy_football.observed_overflow import (
    retains_observed_roster,
    scoring_overflow_teams,
)


class LineupOptimizationError(ValueError):
    """Raised when an optimizer input or alternate roster state is invalid."""


@dataclass(frozen=True, slots=True, order=True)
class StartingSlot:
    """One expanded mandatory starting destination within a configured slot type."""

    lineup_slot_id: int
    position_index: int


@dataclass(frozen=True, slots=True)
class LineupAssignment:
    slot: StartingSlot
    player_id: int
    effective_projection: float


class VacancyReason(StrEnum):
    OBSERVED_UNFILLED_SLOT = "observed_unfilled_slot"
    NO_ROSTERED_ELIGIBLE_PLAYER = "no_rostered_eligible_player"
    ELIGIBLE_PLAYERS_ON_RESERVE = "eligible_players_on_reserve"
    NO_POSITIVE_PROJECTION = "no_positive_projection"
    ELIGIBLE_PLAYERS_ASSIGNED_ELSEWHERE = "eligible_players_assigned_elsewhere"


@dataclass(frozen=True, slots=True)
class LineupVacancy:
    slot: StartingSlot
    reason: VacancyReason


@dataclass(frozen=True, slots=True)
class OptimizedLineup:
    team_id: int
    season: int
    scoring_week: int
    assignments: tuple[LineupAssignment, ...]
    total_projected_points: float
    required_starting_slot_count: int
    filled_starting_slot_count: int
    vacancy_count: int
    vacancies: tuple[LineupVacancy, ...]
    is_complete: bool


@dataclass(frozen=True, slots=True)
class CandidateLineup:
    """Exact assignment over an explicitly supplied player universe."""

    assignments: tuple[LineupAssignment, ...]
    vacant_slots: tuple[StartingSlot, ...]
    total_projected_points: float


@dataclass(frozen=True, slots=True)
class AcquisitionSlots:
    ordinary: tuple[tuple[int, int], ...]
    ordinary_by_player: Mapping[int, tuple[int, ...]]
    starters: tuple[int, ...]
    starter_eligibility: Mapping[int, tuple[int, ...]]


def ordinary_acquisition_slots(snapshot: LeagueSnapshot) -> tuple[tuple[int, int], ...]:
    return tuple(
        (rule.slot_id, rule.capacity)
        for rule in snapshot.rules.lineup_slots
        if rule.kind is not SlotKind.RESERVE and rule.capacity > 0
    )


def ordinary_acquisition_slot_index(
    snapshot: LeagueSnapshot, ordinary: tuple[tuple[int, int], ...]
) -> Mapping[int, tuple[int, ...]]:
    slot_ids = {slot for slot, _ in ordinary}
    return {
        player.player_id: tuple(sorted(slot_ids.intersection(player.eligible_lineup_slot_ids)))
        for player in snapshot.players
    }


class LineupOptimizationWorkspace:
    """Bounded, identity-scoped exact-lineup memoization for one snapshot.

    Eviction changes performance only. Keys contain the complete player universe,
    limited-player policy, team, week, and roster state used by the exact solver.
    """

    __slots__ = (
        "_acquisition_slots",
        "_acquisition_weeks",
        "_reuse_acquisition_inputs",
        "_last_validated_roster",
        "candidate_cache",
        "candidate_hits",
        "execution",
        "maximum_cache_entries",
        "outcomes",
        "ownership_cache",
        "players",
        "prepared_season",
        "projected_values",
        "projection_profiles",
        "reserve_slot_ids",
        "slots",
        "snapshot",
        "starting_cache",
        "starting_hits",
        "team_ids",
        "validated_rosters",
        "week_records",
    )

    def __init__(
        self, snapshot: LeagueSnapshot, *, maximum_cache_entries: int = 20_000
    ):
        if maximum_cache_entries <= 0:
            raise LineupOptimizationError("maximum_cache_entries must be positive")
        self.snapshot = snapshot
        self.players = {player.player_id: player for player in snapshot.players}
        self.team_ids = frozenset(team.team_id for team in snapshot.teams)
        self.week_records = {
            week: {
                record.player_id: record
                for record in snapshot.player_weeks
                if record.season == snapshot.season and record.scoring_week == week
            }
            for week in range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1)
        }
        self.slots = _starting_slots(snapshot)
        self.reserve_slot_ids = frozenset(
            rule.slot_id for rule in snapshot.rules.lineup_slots
            if rule.kind is SlotKind.RESERVE
        )
        self.candidate_cache: OrderedDict[tuple[object, ...], CandidateLineup] = OrderedDict()
        self.starting_cache: OrderedDict[tuple[object, ...], OptimizedLineup] = OrderedDict()
        self.maximum_cache_entries = maximum_cache_entries
        self.candidate_hits = 0
        self.starting_hits = 0
        self._acquisition_slots: AcquisitionSlots | None = None
        self._acquisition_weeks: dict[int, frozenset[int]] = {}
        self._reuse_acquisition_inputs: bool | None = None
        self.prepared_season = None
        self.validated_rosters = OrderedDict()
        self._last_validated_roster = None
        self.ownership_cache = OrderedDict()
        self.execution = None
        self.outcomes = None
        self.projected_values = OrderedDict()
        self.projection_profiles = OrderedDict()

    def _prepare_acquisition_slots(self) -> AcquisitionSlots:
        ordinary = ordinary_acquisition_slots(self.snapshot)
        starters = tuple(slot.lineup_slot_id for slot in self.slots)
        starter_ids = frozenset(starters)
        return AcquisitionSlots(
            ordinary,
            MappingProxyType(ordinary_acquisition_slot_index(self.snapshot, ordinary)),
            starters,
            MappingProxyType({
                player.player_id: tuple(
                    sorted(starter_ids.intersection(player.eligible_lineup_slot_ids))
                )
                for player in self.players.values()
            }),
        )

    def _prepare_acquisition_week(self, week: int) -> frozenset[int]:
        return frozenset(
            player_id
            for player_id, record in self.week_records[week].items()
            if record.projected_lineup_available
        )

    def _immutable_acquisition_source(self) -> bool:
        # Only fields used by the indexes are relevant. In particular, avoid
        # walking unrelated source evidence or every field in each player-week.
        snapshot = self.snapshot
        return (
            type(snapshot) is LeagueSnapshot
            and type(snapshot.rules) is LeagueRules
            and type(snapshot.rules.lineup_slots) is tuple
            and type(snapshot.players) is tuple
            and type(snapshot.player_weeks) is tuple
            and all(
                type(rule) is LineupSlotRule
                and type(rule.slot_id) is int
                and type(rule.capacity) is int
                and type(rule.kind) is SlotKind
                for rule in snapshot.rules.lineup_slots
            )
            and all(
                type(player) is Player
                and type(player.player_id) is int
                and type(player.eligible_lineup_slot_ids) is tuple
                and all(type(slot) is int for slot in player.eligible_lineup_slot_ids)
                for player in snapshot.players
            )
            and all(
                type(row) is PlayerWeek
                and type(row.player_id) is int
                and type(row.season) is int
                and type(row.scoring_week) is int
                and type(row.effective_projection) in (int, float)
                for row in snapshot.player_weeks
            )
        )

    def acquisition_preparation(self, week: int) -> tuple[AcquisitionSlots, frozenset[int]]:
        if self._reuse_acquisition_inputs is None:
            self._reuse_acquisition_inputs = self._immutable_acquisition_source()
        if not self._reuse_acquisition_inputs:
            return self._prepare_acquisition_slots(), self._prepare_acquisition_week(week)
        if self._acquisition_slots is None:
            self._acquisition_slots = self._prepare_acquisition_slots()
        if week not in self._acquisition_weeks:
            self._acquisition_weeks[week] = self._prepare_acquisition_week(week)
        return self._acquisition_slots, self._acquisition_weeks[week]

    def validate_roster(self, entries):
        self._validated_roster_input(entries)

    def _validated_roster_input(self, entries):
        # Temporary observed permissions must never populate the strict cache.
        if scoring_overflow_teams(self.snapshot):
            validate_roster_state(self.snapshot, entries)
            return None
        # Keep a strong reference. Only exact tuples of immutable records with
        # plain integer IDs are admitted, so identity proves unchanged input.
        last = self._last_validated_roster
        if last is not None and last[0] is entries:
            return last[1]

        # Strict type checks precede equality-based caching: True == 1 must
        # never let a malformed record alias an accepted integer ID.
        cacheable = type(entries) is tuple and all(
            type(entry) is RosterEntry
            and type(entry.player_id) is int
            and type(entry.team_id) is int
            and type(entry.lineup_slot_id) is int
            and (
                entry.raw_owner_team_id is None or type(entry.raw_owner_team_id) is int
            )
            for entry in entries
        )
        if not cacheable:
            validate_roster_state(self.snapshot, entries)
            return None
        team_rosters = self._get(self.validated_rosters, entries)
        if team_rosters is None:
            validate_roster_state(self.snapshot, entries)
            team_rosters = {}
            self.validated_rosters[entries] = team_rosters
            while len(self.validated_rosters) > 128:
                self.validated_rosters.popitem(last=False)
        self._last_validated_roster = entries, team_rosters
        return team_rosters

    def team_roster(self, entries, team_id):
        team_rosters = self._validated_roster_input(entries)
        if team_rosters is None:
            return tuple(
                sorted(
                    (entry for entry in entries if entry.team_id == team_id),
                    key=lambda item: item.player_id,
                )
            )
        if not team_rosters:
            # Sort once for the whole roster. Each team's slice has the same
            # ordering used by the independent starting-lineup cache.
            grouped = {}
            for entry in sorted(entries, key=lambda item: item.player_id):
                grouped.setdefault(entry.team_id, []).append(entry)
            team_rosters.update(
                (team, tuple(grouped.get(team, ()))) for team in self.team_ids
            )
        return team_rosters.get(team_id, ())

    def _get(self, cache, key):
        value = cache.get(key)
        if value is not None:
            cache.move_to_end(key)
        return value

    def _put(self, cache, key, value) -> None:
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > self.maximum_cache_entries:
            cache.popitem(last=False)


def prepare_lineup_optimization(
    snapshot: LeagueSnapshot, *, maximum_cache_entries: int = 20_000
) -> LineupOptimizationWorkspace:
    """Prepare bounded immutable-snapshot indexes for repeated exact solves."""

    validate_snapshot(snapshot)
    return LineupOptimizationWorkspace(
        snapshot, maximum_cache_entries=maximum_cache_entries
    )


def prepare_projected_lineup_analysis(
    snapshot: LeagueSnapshot, workspace: LineupOptimizationWorkspace
):
    """Prepare bounded, exact team/week solves."""
    _workspace(snapshot, workspace)
    if not supports_immutable_snapshot_reuse(snapshot):
        raise LineupOptimizationError(
            "lineup analysis requires an immutable canonical snapshot"
        )
    validate_snapshot(snapshot)
    results = OrderedDict()

    def solve(team_id: int, week: int, roster: tuple[RosterEntry, ...]) -> OptimizedLineup:
        key = None
        if (
            type(team_id) is int
            and type(week) is int
            and workspace._validated_roster_input(roster) is not None
        ):
            key = (
                team_id, week, workspace.team_roster(roster, team_id),
            )
            cached = workspace._get(results, key)
            if cached is not None:
                return cached

        result = optimize_starting_lineup(
            snapshot, team_id, week, roster_entries=roster, workspace=workspace
        )
        if key is not None:
            workspace._put(results, key, result)
        return result

    return solve


def _workspace(
    snapshot: LeagueSnapshot,
    workspace: LineupOptimizationWorkspace | None,
) -> LineupOptimizationWorkspace:
    if workspace is None:
        return LineupOptimizationWorkspace(snapshot, maximum_cache_entries=1)
    if workspace.snapshot is not snapshot:
        raise LineupOptimizationError(
            "lineup workspace belongs to a different canonical snapshot object"
        )
    return workspace


@dataclass(frozen=True, slots=True)
class _Candidate:
    player_id: int
    projection: float
    exact_projection: int
    eligible_slot_indices: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class _State:
    exact_total: int
    assignment: tuple[int | None, ...]

    @property
    def filled_count(self) -> int:
        return sum(player_id is not None for player_id in self.assignment)


def _assignment_tie_key(
    assignment: tuple[int | None, ...],
) -> tuple[tuple[int, int], ...]:
    # Assigned players precede vacancies; lower stable IDs win at the earliest
    # configured slot identity. This is policy only for exact objective ties.
    return tuple(
        (1, 0) if player_id is None else (0, player_id) for player_id in assignment
    )


def _prefer_projected_points(
    candidate: _State, incumbent: _State | None, starter_count: int | None = None
) -> bool:
    """Current selection policy, isolated from legal state enumeration."""

    if incumbent is None:
        return True
    if candidate.exact_total != incumbent.exact_total:
        return candidate.exact_total > incumbent.exact_total
    if starter_count is None:
        candidate_count, incumbent_count = (
            candidate.filled_count,
            incumbent.filled_count,
        )
    else:
        candidate_count = sum(
            pid is not None for pid in candidate.assignment[:starter_count]
        )
        incumbent_count = sum(
            pid is not None for pid in incumbent.assignment[:starter_count]
        )
    if candidate_count != incumbent_count:
        return candidate_count > incumbent_count
    return _assignment_tie_key(candidate.assignment) < _assignment_tie_key(
        incumbent.assignment
    )


def validate_roster_state(snapshot: LeagueSnapshot, entries: tuple[RosterEntry, ...]) -> None:
    """Validate a complete modeled ownership/occupancy state without mutating it."""
    if not isinstance(entries, tuple):
        raise LineupOptimizationError("alternate roster state must be an immutable tuple of RosterEntry records")
    team_ids = {team.team_id for team in snapshot.teams}
    players = {player.player_id: player for player in snapshot.players}
    slots = {slot.slot_id: slot for slot in snapshot.rules.lineup_slots}
    owners: dict[int, int] = {}
    occupancy: Counter[tuple[int, int]] = Counter()
    positions: Counter[tuple[int, int]] = Counter()
    limits = {limit.position_id: limit.maximum for limit in snapshot.rules.position_limits}

    for entry in entries:
        if not isinstance(entry, RosterEntry):
            raise LineupOptimizationError(f"alternate roster state contains non-RosterEntry value {entry!r}")
        if isinstance(entry.player_id, bool) or not isinstance(entry.player_id, int) or entry.player_id == 0:
            raise LineupOptimizationError(f"RosterEntry {entry.player_id!r}: player_id must be a nonzero integer")
        if entry.player_id not in players:
            raise LineupOptimizationError(f"RosterEntry {entry.player_id}: references unknown player")
        if isinstance(entry.team_id, bool) or not isinstance(entry.team_id, int) or entry.team_id not in team_ids:
            raise LineupOptimizationError(f"RosterEntry {entry.player_id}: references unknown team {entry.team_id!r}")
        previous = owners.get(entry.player_id)
        if previous is not None:
            raise LineupOptimizationError(
                f"RosterEntry {entry.player_id}: duplicate ownership by teams {previous} and {entry.team_id}"
            )
        owners[entry.player_id] = entry.team_id
        slot = slots.get(entry.lineup_slot_id)
        if slot is None or slot.capacity <= 0:
            raise LineupOptimizationError(
                f"RosterEntry {entry.player_id}: occupied lineup slot {entry.lineup_slot_id!r} is not configured with positive capacity"
            )
        player = players[entry.player_id]
        if entry.lineup_slot_id not in player.eligible_lineup_slot_ids:
            raise LineupOptimizationError(
                f"RosterEntry {entry.player_id}: occupied slot {entry.lineup_slot_id} is absent from player eligibility"
            )
        if entry.raw_owner_team_id is not None and entry.raw_owner_team_id != entry.team_id:
            raise LineupOptimizationError(
                f"RosterEntry {entry.player_id}: raw_owner_team_id {entry.raw_owner_team_id} contradicts team_id {entry.team_id}"
            )
        occupancy[(entry.team_id, entry.lineup_slot_id)] += 1
        positions[(entry.team_id, player.default_position_id)] += 1

    for (team_id, slot_id), count in occupancy.items():
        capacity = slots[slot_id].capacity
        if count > capacity and not (
            slots[slot_id].kind is SlotKind.BENCH
            and team_id in scoring_overflow_teams(snapshot)
            and retains_observed_roster(snapshot, entries, team_id)
        ):
            raise LineupOptimizationError(
                f"FantasyTeam {team_id}: slot {slot_id} occupancy {count} exceeds configured capacity {capacity}"
            )
    for (team_id, position_id), count in positions.items():
        maximum = limits.get(position_id)
        if maximum is not None and count > maximum:
            raise LineupOptimizationError(
                f"FantasyTeam {team_id}: position {position_id} count {count} exceeds configured maximum {maximum}"
            )


def _starting_slots(snapshot: LeagueSnapshot) -> tuple[StartingSlot, ...]:
    return tuple(
        StartingSlot(rule.slot_id, position_index)
        for rule in sorted(snapshot.rules.lineup_slots, key=lambda item: item.slot_id)
        if rule.kind is SlotKind.STARTER
        for position_index in range(1, rule.capacity + 1)
    )


def _vacancy_reason(
    *,
    slot: StartingSlot,
    team_entries: tuple[RosterEntry, ...],
    players: dict[int, Player],
    reserve_slot_ids: set[int],
    projections: dict[int, float],
) -> VacancyReason:
    eligible = tuple(
        entry for entry in team_entries if slot.lineup_slot_id in players[entry.player_id].eligible_lineup_slot_ids
    )
    if not eligible:
        return VacancyReason.NO_ROSTERED_ELIGIBLE_PLAYER
    nonreserve = tuple(entry for entry in eligible if entry.lineup_slot_id not in reserve_slot_ids)
    if not nonreserve:
        return VacancyReason.ELIGIBLE_PLAYERS_ON_RESERVE
    positive = tuple(entry for entry in nonreserve if projections[entry.player_id] > 0)
    if not positive:
        return VacancyReason.NO_POSITIVE_PROJECTION
    return VacancyReason.ELIGIBLE_PLAYERS_ASSIGNED_ELSEWHERE


def _native_unlimited_assignment(candidates, slot_count):
    """Exact integer DP with integer-encoded lexicographic assignments.

    Each slot is a fixed-width digit: ascending player-ID rank, then None.
    Integer order therefore equals the reference tie key, including vacancies.
    This avoids constructing assignment tuples on every legal DP edge. Integer
    additions retain every stored score bit.
    """
    player_ids = tuple(sorted(candidate.player_id for candidate in candidates))
    ranks = {player: rank for rank, player in enumerate(player_ids)}
    empty = len(player_ids)
    width = max(1, empty.bit_length())
    shifts = tuple(width * (slot_count - slot - 1) for slot in range(slot_count))
    initial = sum(empty << shift for shift in shifts)
    states = {0: (0, initial)}
    for candidate in candidates:
        moves = tuple(
            (1 << slot, (ranks[candidate.player_id] - empty) << shifts[slot])
            for slot in candidate.eligible_slot_indices
        )
        updated = dict(states)
        for mask, (total, assignment) in states.items():
            value = None
            for bit, delta in moves:
                if mask & bit:
                    continue
                if value is None:
                    value = total + candidate.exact_projection
                target = mask | bit
                old = updated.get(target)
                if old is not None and value < old[0]:
                    continue
                proposed = assignment + delta
                if old is None or value > old[0] or proposed < old[1]:
                    updated[target] = value, proposed
        states = updated
    best = None
    best_mask = 0
    for mask, (total, assignment) in states.items():
        if (
            best is None
            or total > best[0]
            or (
                total == best[0]
                and (
                    mask.bit_count() > best_mask.bit_count()
                    or (
                        mask.bit_count() == best_mask.bit_count()
                        and assignment < best[1]
                    )
                )
            )
        ):
            best = total, assignment
            best_mask = mask
    digits = player_ids + (None,)
    digit_mask = (1 << width) - 1
    assignment = tuple(digits[(best[1] >> shift) & digit_mask] for shift in shifts)
    return _State(best[0], assignment)


def _reference_assignment(
    candidates,
    slots,
    limited_player_ids,
    maximum_limited_players,
    *,
    starter_count=None,
):
    """Readable general oracle, also used for genuinely limited-player cases."""
    empty_assignment = (None,) * len(slots)
    states = {(0, 0): _State(0, empty_assignment)}
    bench_predecessors = {
        index: 1 << (index - 1)
        for index in range(max(1, starter_count or 0), len(slots))
        if starter_count is not None
        and index > starter_count
        and slots[index - 1][0] == slots[index][0]
    }
    for candidate in candidates:
        updated = dict(states) if starter_count is None else {}
        for (mask, limited_count), state in states.items():
            next_limited_count = limited_count + (
                candidate.player_id in limited_player_ids
            )
            if (
                maximum_limited_players is not None
                and next_limited_count > maximum_limited_players
            ):
                continue
            for slot_index in candidate.eligible_slot_indices:
                bit = 1 << slot_index
                if mask & bit or (bench_predecessors.get(slot_index, 0) & ~mask):
                    continue
                assignment = list(state.assignment)
                assignment[slot_index] = candidate.player_id
                proposed = _State(
                    state.exact_total
                    + (
                        candidate.exact_projection
                        if starter_count is None or slot_index < starter_count
                        else 0
                    ),
                    tuple(assignment),
                )
                target_key = mask | bit, next_limited_count
                if _prefer_projected_points(
                    proposed, updated.get(target_key), starter_count
                ):
                    updated[target_key] = proposed
        states = updated
    best = None
    for state in states.values():
        if _prefer_projected_points(state, best, starter_count):
            best = state
    return best


def optimize_roster_slots(
    starter_slots, bench_slots, player_slots, starter_projections
):
    """Use the reference lineup objective with mandatory legal bench placement.

    Slots are ordered (configured slot ID, ordinal) pairs. Fixed assignments
    are excluded by the caller. Only explicitly scoreable players have starter
    edges. Equivalent bench positions are filled in ascending player-ID order.
    """
    slots = (*starter_slots, *bench_slots)
    starter_count = len(starter_slots)
    candidates = [
        _Candidate(
            player_id,
            starter_projections.get(player_id, 0.0),
            score_units(float(starter_projections.get(player_id, 0.0))),
            tuple(
                index
                for index, (slot_id, _) in enumerate(slots)
                if slot_id in eligible
                and (index >= starter_count or player_id in starter_projections)
            ),
        )
        for player_id, eligible in sorted(player_slots.items())
    ]
    best = _reference_assignment(
        candidates, slots, frozenset(), None, starter_count=starter_count
    )
    if best is None:
        return None
    return {
        pid: slot_id
        for (slot_id, _), pid in zip(slots, best.assignment, strict=True)
        if pid is not None
    }


def optimize_candidate_lineup(
    snapshot: LeagueSnapshot,
    scoring_week: int,
    player_ids: tuple[int, ...],
    *,
    limited_player_ids: frozenset[int] = frozenset(),
    maximum_limited_players: int | None = None,
    workspace: LineupOptimizationWorkspace | None = None,
    use_exact_limited_dominance: bool = True,
) -> CandidateLineup:
    """Apply the M2.1 exact objective to a caller-defined player universe."""

    prepared = _workspace(snapshot, workspace)
    players = prepared.players
    if len(player_ids) != len(set(player_ids)):
        raise LineupOptimizationError("candidate player IDs must be unique")
    canonical_player_ids = tuple(sorted(player_ids))
    key = (
        scoring_week,
        canonical_player_ids,
        tuple(sorted(limited_player_ids)),
        maximum_limited_players,
        use_exact_limited_dominance,
    )
    cached = prepared._get(prepared.candidate_cache, key)
    if cached is not None:
        prepared.candidate_hits += 1
        return cached
    week_records = prepared.week_records.get(scoring_week, {})
    slots = prepared.slots
    candidates: list[_Candidate] = []
    for player_id in sorted(player_ids):
        if player_id not in players or player_id not in week_records:
            raise LineupOptimizationError(
                f"candidate player {player_id} lacks canonical identity or week={scoring_week} projection"
            )
        record = week_records[player_id]
        if not record.projected_lineup_available:
            continue
        eligible_indices = tuple(
            index for index, slot in enumerate(slots)
            if slot.lineup_slot_id in players[player_id].eligible_lineup_slot_ids
        )
        if eligible_indices:
            candidates.append(_Candidate(
                player_id,
                record.effective_projection,
                score_units(record.effective_projection),
                eligible_indices,
            ))

    if use_exact_limited_dominance and maximum_limited_players is not None:
        # Players with the same eligible destination set are interchangeable in
        # the assignment graph. No feasible result can use more than the global
        # limited-player cap, so every lower-ranked member beyond that cap is
        # dominated by retained players with the same edges. Exact projection,
        # then stable player ID, matches the solver's complete objective.
        retained_limited: set[int] = set()
        by_eligibility: dict[tuple[int, ...], list[_Candidate]] = {}
        for candidate in candidates:
            if candidate.player_id in limited_player_ids:
                by_eligibility.setdefault(candidate.eligible_slot_indices, []).append(
                    candidate
                )
        for equivalent in by_eligibility.values():
            equivalent.sort(
                key=lambda item: (-item.exact_projection, item.player_id)
            )
            retained_limited.update(
                item.player_id for item in equivalent[:maximum_limited_players]
            )
        candidates = [
            candidate
            for candidate in candidates
            if candidate.player_id not in limited_player_ids
            or candidate.player_id in retained_limited
        ]

    # Identical ordered player/projection/eligibility vectors have identical
    # week-free CandidateLineup results. The higher-level team/week artifact
    # is still constructed separately.
    profile_key = (
        canonical_player_ids,
        tuple(
            (c.player_id, type(c.projection), c.projection, c.eligible_slot_indices)
            for c in candidates
        ),
        tuple(sorted(limited_player_ids)),
        maximum_limited_players,
        use_exact_limited_dominance,
    )
    profile = prepared._get(prepared.projection_profiles, profile_key)
    if profile is not None:
        prepared._put(prepared.candidate_cache, key, profile)
        return profile

    if maximum_limited_players is not None and maximum_limited_players < 0:
        raise LineupOptimizationError("maximum_limited_players cannot be negative")
    if not limited_player_ids and maximum_limited_players is None:
        best = _native_unlimited_assignment(candidates, len(slots))
    else:
        best = _reference_assignment(
            candidates, slots, limited_player_ids, maximum_limited_players
        )
    assert best is not None
    assignments = tuple(
        LineupAssignment(slot, player_id, week_records[player_id].effective_projection)
        for slot, player_id in zip(slots, best.assignment, strict=True)
        if player_id is not None
    )
    vacancies = tuple(
        slot for slot, player_id in zip(slots, best.assignment, strict=True) if player_id is None
    )
    result = CandidateLineup(
        assignments,
        vacancies,
        math.fsum(item.effective_projection for item in assignments),
    )
    prepared._put(prepared.candidate_cache, key, result)
    prepared._put(
        prepared.projection_profiles,
        profile_key,
        result,
    )
    return result


def optimize_starting_lineup(
    snapshot: LeagueSnapshot,
    team_id: int,
    scoring_week: int,
    *,
    roster_entries: tuple[RosterEntry, ...] | None = None,
    workspace: LineupOptimizationWorkspace | None = None,
) -> OptimizedLineup:
    """Return the exact projected-points optimum for one team and scoring week.

    The optional roster state is a complete modeled league ownership/occupancy
    state. Snapshot-time acquisition-status strings are intentionally not used
    to reject a valid override because future transaction paths may change
    ownership while the immutable source snapshot remains unchanged.
    """

    validate_snapshot(snapshot)
    prepared = _workspace(snapshot, workspace)
    team_ids = prepared.team_ids
    if isinstance(team_id, bool) or not isinstance(team_id, int) or team_id not in team_ids:
        raise LineupOptimizationError(f"unknown fantasy team ID {team_id!r}")
    if (
        isinstance(scoring_week, bool)
        or not isinstance(scoring_week, int)
        or scoring_week < snapshot.first_simulation_week
        or scoring_week > snapshot.final_simulation_week
    ):
        raise LineupOptimizationError(
            f"scoring week {scoring_week!r} is outside snapshot horizon "
            f"{snapshot.first_simulation_week}-{snapshot.final_simulation_week}"
        )

    modeled_roster = snapshot.roster_entries if roster_entries is None else roster_entries
    # A team's exact starting lineup is unaffected by other teams' rosters.
    team_entries = prepared.team_roster(modeled_roster, team_id)
    return _optimize_indexed_team_lineup(prepared, team_id, scoring_week, team_entries)


def _optimize_indexed_team_lineup(
    prepared: LineupOptimizationWorkspace,
    team_id: int,
    scoring_week: int,
    team_entries: tuple[RosterEntry, ...],
) -> OptimizedLineup:
    """Solve from an already validated, player-ordered team roster."""
    snapshot = prepared.snapshot
    cache_key = (team_id, scoring_week, team_entries)
    cached = prepared._get(prepared.starting_cache, cache_key)
    if cached is not None:
        prepared.starting_hits += 1
        return cached
    players = prepared.players
    week_records = prepared.week_records[scoring_week]
    slots = prepared.slots
    reserve_slot_ids = prepared.reserve_slot_ids
    projections = {entry.player_id: week_records[entry.player_id].effective_projection for entry in team_entries}

    candidate_ids = tuple(
        entry.player_id for entry in team_entries if entry.lineup_slot_id not in reserve_slot_ids
    )
    candidate_lineup = optimize_candidate_lineup(
        snapshot, scoring_week, candidate_ids, workspace=prepared
    )
    assignments = candidate_lineup.assignments
    vacancies = tuple(
        LineupVacancy(
            slot,
            _vacancy_reason(
                slot=slot,
                team_entries=team_entries,
                players=players,
                reserve_slot_ids=reserve_slot_ids,
                projections=projections,
            ),
        )
        for slot in candidate_lineup.vacant_slots
    )
    total = candidate_lineup.total_projected_points
    filled = len(assignments)
    required = len(slots)
    result = OptimizedLineup(
        team_id=team_id,
        season=snapshot.season,
        scoring_week=scoring_week,
        assignments=assignments,
        total_projected_points=total,
        required_starting_slot_count=required,
        filled_starting_slot_count=filled,
        vacancy_count=len(vacancies),
        vacancies=vacancies,
        is_complete=filled == required,
    )
    prepared._put(prepared.starting_cache, cache_key, result)
    return result
