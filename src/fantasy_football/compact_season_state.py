"""Compact per-path roster/availability state.

The reference transaction engine remains authoritative. This mutable representation
is isolated from canonical objects and supports exact round-trip reconstruction.
The consolidated manager policy uses native transitions with reference parity.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from operator import is_

from fantasy_football.canonical.model import RosterEntry, SlotKind
from fantasy_football.evolving_state import (
    AcquisitionAvailability,
    EvidenceBasis,
    EvolvingLeagueState,
    IREligibility,
    IRPolicy,
    PlayerAvailability,
    TransactionAction,
    TransactionErrorCode,
    TransactionPhase,
    TransactionRecord,
    TransactionStateError,
    _validate_drop_permission,
)
from fantasy_football.path_arrays import PATH_ARRAY_FIELDS, PathArray
from fantasy_football.prepared_season import PreparedSeason
from fantasy_football.team_roster_index import TeamRosterIndex, build_team_rosters
from fantasy_football.observed_overflow import has_overflow_permission
from fantasy_football import evolving_state as reference_transactions


def _same_fork_items(left: list, right: list) -> bool:
    """Prove shallow-fork contents, including values that compare equal across types."""
    return len(left) == len(right) and all(map(is_, left, right))


@dataclass(frozen=True, slots=True)
class _IRTrialRoster:
    source: EvolvingLeagueState
    entries: tuple[RosterEntry, ...]
    entry_index: int


@dataclass(slots=True)
class CompactSeasonState:
    prepared: PreparedSeason
    source: EvolvingLeagueState
    owner_by_player: list[int] | PathArray[int]
    slot_by_player: list[int] | PathArray[int]
    raw_owner_by_player: list[int | None] | PathArray[int | None]
    availability_by_player: list[PlayerAvailability] | PathArray[PlayerAvailability]
    waiver_priority: list[int]
    initial_waiver_priority: list[int]
    season_acquisitions: list[int | None]
    matchup_acquisitions: list[int | None]
    ledger: list[TransactionRecord]
    scoring_week: int
    cycle_id: int
    matchup_period_id: int
    team_index_rows: tuple[TeamRosterIndex, ...] | None = None

    @classmethod
    def from_reference(
        cls, prepared: PreparedSeason, state: EvolvingLeagueState
    ) -> CompactSeasonState:
        if (
            state.source_snapshot_id != prepared.snapshot.snapshot_id
            or state.source_schema_version != prepared.snapshot.schema_version
            or state.season != prepared.snapshot.season
        ):
            raise ValueError("compact state does not match prepared snapshot")
        team_index = {value: i for i, value in enumerate(prepared.team_ids)}
        player_index = {value: i for i, value in enumerate(prepared.player_ids)}
        slot_index = {value: i for i, value in enumerate(prepared.slot_ids)}
        count = len(prepared.player_ids)
        owners = [-1] * count
        slots = [-1] * count
        raw_owners: list[int | None] = [None] * count
        for entry in state.roster_entries:
            index = player_index[entry.player_id]
            if owners[index] != -1:
                raise ValueError(
                    f"duplicate roster ownership for player {entry.player_id}"
                )
            owners[index] = team_index[entry.team_id]
            slots[index] = slot_index[entry.lineup_slot_id]
            raw_owners[index] = entry.raw_owner_team_id
        availability: list[PlayerAvailability | None] = [None] * count
        for item in state.availability:
            index = player_index[item.player_id]
            if availability[index] is not None:
                raise ValueError(f"duplicate availability for player {item.player_id}")
            availability[index] = item
        if any(item is None for item in availability):
            raise ValueError("compact state requires availability for every player")
        season_counts = dict(state.season_acquisition_counts)
        matchup_counts = dict(state.matchup_acquisition_counts)
        return cls(
            prepared,
            state,
            owners,
            slots,
            raw_owners,
            list(availability),  # type: ignore[arg-type]
            [team_index[value] for value in state.current_waiver_priority],
            [team_index[value] for value in state.initial_window_waiver_priority],
            [season_counts[value] for value in prepared.team_ids],
            [matchup_counts[value] for value in prepared.team_ids],
            list(state.ledger),
            state.scoring_week,
            state.cycle_id,
            state.current_matchup_period_id,
        )

    def _player_arrays(self):
        arrays = tuple(getattr(self, name) for name in PATH_ARRAY_FIELDS)
        frozen_count = sum(isinstance(array, PathArray) for array in arrays)
        if frozen_count not in (0, len(arrays)):
            raise ValueError("compact player arrays must be all immutable or all mutable")
        return arrays, bool(frozen_count)

    def fork(self) -> CompactSeasonState:
        """Isolated compact branch for candidate exploration.

        Copy only mutable per-path arrays. Immutable prepared data and the
        canonical source metadata are shared; neither is modified by a fork.
        """
        arrays, frozen = self._player_arrays()
        if not frozen:
            arrays = tuple(array.copy() for array in arrays)
        return type(self)(
            self.prepared,
            self.source,
            *arrays,
            self.waiver_priority.copy(),
            self.initial_waiver_priority.copy(),
            self.season_acquisitions.copy(),
            self.matchup_acquisitions.copy(),
            self.ledger.copy(),
            self.scoring_week,
            self.cycle_id,
            self.matchup_period_id,
            self.team_index_rows,
        )

    def freeze_path_arrays(self) -> None:
        """Admit immutable player storage at an indexed coordinator boundary."""
        arrays, frozen = self._player_arrays()
        if not frozen:
            replacements = tuple(PathArray(tuple(array)) for array in arrays)
            for name, replacement in zip(PATH_ARRAY_FIELDS, replacements, strict=True):
                setattr(self, name, replacement)

    def team_roster(self, team_id: int) -> tuple[RosterEntry, ...]:
        prepared = self.prepared
        team = prepared.team_index(team_id)
        return tuple(
            RosterEntry(
                prepared.player_ids[player], team_id,
                prepared.slot_ids[self.slot_by_player[player]], self.raw_owner_by_player[player],
            )
            for player in self.team_players(team)
        )

    def enable_team_indexes(self) -> None:
        if self.team_index_rows is None:
            self.team_index_rows = build_team_rosters(
                self.prepared, self.owner_by_player, self.slot_by_player,
            )

    def team_players(self, team: int) -> Iterable[int]:
        if self.team_index_rows is not None:
            return tuple(sorted(self.team_index_rows[team].players))
        return (i for i, owner in enumerate(self.owner_by_player) if owner == team)

    def _occupancy(self, team: int, slot: int) -> int:
        if self.team_index_rows is not None:
            return self.team_index_rows[team].slots[slot]
        return sum(
            owner == team and self.slot_by_player[i] == slot
            for i, owner in enumerate(self.owner_by_player)
        )

    def _position_count(self, team: int, position: int) -> int:
        if self.team_index_rows is not None:
            return self.team_index_rows[team].position_count(position)
        return sum(
            owner == team and self.prepared.player_positions[i] == position
            for i, owner in enumerate(self.owner_by_player)
        )

    def _set_assignment(self, player: int, team: int, slot: int, raw_owner: int | None):
        if isinstance(self.owner_by_player, PathArray):
            raise ValueError("immutable path assignment requires an isolated acquisition trial")
        rows = self.team_index_rows
        if rows is not None:
            prior_team = self.owner_by_player[player]
            prior_slot = self.slot_by_player[player]
            position = self.prepared.player_positions[player]
            changed = list(rows)
            if prior_team == team and team >= 0:
                changed[team] = rows[team].change(player, position, prior_slot, slot)
            elif prior_team != team:
                if prior_team >= 0:
                    changed[prior_team] = rows[prior_team].change(player, position, prior_slot, -1)
                if team >= 0:
                    changed[team] = rows[team].change(player, position, -1, slot)
            self.team_index_rows = tuple(changed)
        self.owner_by_player[player] = team
        self.slot_by_player[player] = slot
        self.raw_owner_by_player[player] = raw_owner

    def to_reference(self) -> EvolvingLeagueState:
        """Reconstruct every reference field, preserving provenance and ledger."""
        prepared = self.prepared
        entries = []
        for player, owner in enumerate(self.owner_by_player):
            slot = self.slot_by_player[player]
            if owner == -1:
                if slot != -1:
                    raise ValueError("unowned player has assigned roster slot")
                continue
            if (
                owner < 0
                or owner >= len(prepared.team_ids)
                or slot < 0
                or slot >= len(prepared.slot_ids)
            ):
                raise ValueError("compact roster index is out of bounds")
            entries.append(
                RosterEntry(
                    prepared.player_ids[player],
                    prepared.team_ids[owner],
                    prepared.slot_ids[slot],
                    self.raw_owner_by_player[player],
                )
            )
        return self._reference_with_roster(
            tuple(sorted(entries, key=lambda entry: (entry.team_id, entry.player_id)))
        )

    def _reference_with_roster(self, entries: tuple[RosterEntry, ...]) -> EvolvingLeagueState:
        prepared = self.prepared
        if len(self.availability_by_player) != len(prepared.player_ids):
            raise ValueError("compact availability size mismatch")
        if any(
            item.player_id != prepared.player_ids[i]
            for i, item in enumerate(self.availability_by_player)
        ):
            raise ValueError("compact availability player ordering mismatch")
        if len(self.season_acquisitions) != len(prepared.team_ids) or len(
            self.matchup_acquisitions
        ) != len(prepared.team_ids):
            raise ValueError("compact acquisition count size mismatch")
        return replace(
            self.source,
            scoring_week=self.scoring_week,
            cycle_id=self.cycle_id,
            current_matchup_period_id=self.matchup_period_id,
            roster_entries=entries,
            availability=tuple(self.availability_by_player),
            current_waiver_priority=tuple(
                prepared.team_ids[i] for i in self.waiver_priority
            ),
            initial_window_waiver_priority=tuple(
                prepared.team_ids[i] for i in self.initial_waiver_priority
            ),
            season_acquisition_counts=tuple(
                (team_id, self.season_acquisitions[i])
                for i, team_id in enumerate(prepared.team_ids)
            ),
            matchup_acquisition_counts=tuple(
                (team_id, self.matchup_acquisitions[i])
                for i, team_id in enumerate(prepared.team_ids)
            ),
            ledger=tuple(self.ledger),
        )

    def _ir_trial_parent_roster(
        self, *, team_id: int, player_id: int
    ) -> _IRTrialRoster | None:
        """Index the immutable roster of a parent freshly built by from_reference."""
        entries = self.source.roster_entries
        if (
            type(self.source) is not EvolvingLeagueState
            or has_overflow_permission(self.source, team_id)
            or type(entries) is not tuple
            or any(
                type(entry) is not RosterEntry
                or type(entry.player_id) is not int
                or type(entry.team_id) is not int
                or type(entry.lineup_slot_id) is not int
                or (
                    entry.raw_owner_team_id is not None
                    and type(entry.raw_owner_team_id) is not int
                )
                for entry in entries
            )
        ):
            return None
        ordered = tuple(sorted(entries, key=lambda entry: (entry.team_id, entry.player_id)))
        position = next(
            (index for index, entry in enumerate(ordered)
             if entry.team_id == team_id and entry.player_id == player_id),
            None,
        )
        return None if position is None else _IRTrialRoster(self.source, ordered, position)

    def _incremental_ir_reference(
        self,
        parent: CompactSeasonState,
        indexed_roster: _IRTrialRoster | None,
        ordinary_slot_id: int,
    ) -> EvolvingLeagueState | None:
        """Prove a no-drop activation delta before reusing the parent's roster."""
        if (
            indexed_roster is None
            or self.prepared is not parent.prepared
            or self.source is not parent.source
            or self.source is not indexed_roster.source
            or self.scoring_week is not parent.scoring_week
            or self.cycle_id is not parent.cycle_id
            or self.matchup_period_id is not parent.matchup_period_id
            or len(self.ledger) != len(parent.ledger) + 1
            or not _same_fork_items(self.ledger[:-1], parent.ledger)
            or any(
                not _same_fork_items(getattr(self, field), getattr(parent, field))
                for field in (
                    "owner_by_player",
                    "raw_owner_by_player",
                    "availability_by_player",
                    "waiver_priority",
                    "initial_waiver_priority",
                    "season_acquisitions",
                    "matchup_acquisitions",
                )
            )
        ):
            return None

        entries, entry_index = indexed_roster.entries, indexed_roster.entry_index
        entry = entries[entry_index]
        record = self.ledger[-1]
        if (
            type(record) is not TransactionRecord
            or record.action is not TransactionAction.IR_ACTIVATE
            or record.phase is not TransactionPhase.IR
            or record.sequence != len(self.ledger)
            or record.scoring_week != self.scoring_week
            or record.cycle_id != self.cycle_id
            or record.related_player_id is not None
            or record.prior_availability is not None
            or record.resulting_availability is not None
            or record.priority_before != record.priority_after
            or record.player_id != entry.player_id
            or record.team_id != entry.team_id
            or record.prior_team_id != entry.team_id
            or record.resulting_team_id != entry.team_id
            or record.prior_slot_id != entry.lineup_slot_id
            or record.resulting_slot_id != ordinary_slot_id
        ):
            return None

        try:
            player_index = self.prepared.player_index(entry.player_id)
            previous_slot_index = self.prepared.slot_index(entry.lineup_slot_id)
            slot_index = self.prepared.slot_index(ordinary_slot_id)
        except ValueError:
            return None
        branch_slots = self.slot_by_player
        parent_slots = parent.slot_by_player
        if (
            len(branch_slots) != len(parent_slots)
            or player_index >= len(parent_slots)
            or parent_slots[player_index] != previous_slot_index
            or type(branch_slots[player_index]) is not int
            or branch_slots[player_index] != slot_index
            or not _same_fork_items(branch_slots[:player_index], parent_slots[:player_index])
            or not _same_fork_items(
                branch_slots[player_index + 1 :], parent_slots[player_index + 1 :]
            )
        ):
            return None
        changed = replace(entry, lineup_slot_id=ordinary_slot_id)
        return self._reference_with_roster(
            entries[:entry_index] + (changed,) + entries[entry_index + 1 :]
        )

    def drop_player(
        self,
        *,
        team_id: int,
        player_id: int,
        phase: TransactionPhase = TransactionPhase.ROSTER_CORRECTION,
    ) -> None:
        """Execute a reference-equivalent drop using indexed in-place updates.

        The caller must provide a valid state. This method checks ownership and
        canonical drop protection before mutation; failures leave state intact.
        """
        if has_overflow_permission(self.source, team_id):
            self.apply_reference_transition(reference_transactions.drop_player(
                self.to_reference(), self.prepared.snapshot,
                team_id=team_id, player_id=player_id, phase=phase,
            ))
            return
        prepared = self.prepared
        try:
            team = prepared.team_index(team_id)
            player = prepared.player_index(player_id)
        except ValueError:
            raise TransactionStateError(
                f"team {team_id} does not own player {player_id}",
                TransactionErrorCode.OWNERSHIP,
            ) from None
        if self.owner_by_player[player] != team:
            raise TransactionStateError(
                f"team {team_id} does not own player {player_id}",
                TransactionErrorCode.OWNERSHIP,
            )
        evidence = _validate_drop_permission(prepared.snapshot, player_id)
        prior = self.availability_by_player[player]
        slot = self.slot_by_player[player]
        held = PlayerAvailability(
            player_id,
            AcquisitionAvailability.HOLD,
            None,
            None,
            self.cycle_id,
            evidence,
        )
        priority = tuple(prepared.team_ids[index] for index in self.waiver_priority)
        record = TransactionRecord(
            len(self.ledger) + 1,
            self.scoring_week,
            self.cycle_id,
            phase,
            TransactionAction.DROP,
            team_id,
            player_id,
            None,
            team_id,
            None,
            prepared.slot_ids[slot],
            None,
            prior.status,
            held.status,
            priority,
            priority,
            evidence,
            None,
            ("same_cycle_drop_reentry_prohibited_v1",),
        )
        self._set_assignment(player, -1, -1, None)
        self.availability_by_player[player] = held
        self.ledger.append(record)

    def add_player(
        self,
        *,
        team_id: int,
        player_id: int,
        lineup_slot_id: int,
        phase: TransactionPhase = TransactionPhase.FREE_AGENT,
    ) -> None:
        """Native indexed acquisition with reference-order authorization checks.

        Requires a validated starting state. All rejection checks precede mutation.
        """
        if has_overflow_permission(self.source, team_id):
            self.apply_reference_transition(reference_transactions.add_player(
                self.to_reference(), self.prepared.snapshot, team_id=team_id,
                player_id=player_id, lineup_slot_id=lineup_slot_id, phase=phase,
            ))
            return
        prepared = self.prepared
        snapshot = prepared.snapshot

        def fail(message: str, code: TransactionErrorCode) -> None:
            raise TransactionStateError(message, code)

        try:
            team = prepared.team_index(team_id)
            player = prepared.player_index(player_id)
        except ValueError:
            fail(
                f"unknown team {team_id} or player {player_id}",
                TransactionErrorCode.UNKNOWN_REFERENCE,
            )
        if team not in self.waiver_priority:
            fail(
                f"unknown team {team_id} or player {player_id}",
                TransactionErrorCode.UNKNOWN_REFERENCE,
            )
        available = self.availability_by_player[player]
        required = (
            AcquisitionAvailability.WAIVERS
            if phase is TransactionPhase.WAIVER
            else AcquisitionAvailability.FREE_AGENT
        )
        if available.status is not required:
            fail(
                f"player {player_id} is {available.status.value}, not {required.value}",
                TransactionErrorCode.AVAILABILITY_MISMATCH,
            )
        if available.prohibited_cycle_id == self.cycle_id:
            fail(
                f"player {player_id} is prohibited from reentry in cycle {self.cycle_id}",
                TransactionErrorCode.PROHIBITED_REENTRY,
            )
        try:
            slot = prepared.slot_index(lineup_slot_id)
        except ValueError:
            slot = -1
        if (
            slot < 0
            or prepared.slot_capacities[slot] <= 0
            or prepared.slot_kinds[slot] == SlotKind.RESERVE.value
        ):
            fail(
                f"lineup slot {lineup_slot_id} is not an ordinary configured destination",
                TransactionErrorCode.SLOT_ELIGIBILITY,
            )
        if not (prepared.player_eligible_slot_masks[player] & (1 << slot)):
            fail(
                f"player {player_id} is ineligible for slot {lineup_slot_id}",
                TransactionErrorCode.SLOT_ELIGIBILITY,
            )
        for label, count, limit in (
            (
                "season",
                self.season_acquisitions[team],
                snapshot.rules.acquisition.season_limit,
            ),
            (
                "matchup-period",
                self.matchup_acquisitions[team],
                snapshot.rules.acquisition.matchup_limit,
            ),
        ):
            if limit is None:
                continue
            if count is None:
                fail(
                    f"team {team_id} {label} acquisition count is unknown; finite limit {limit} cannot be authorized",
                    TransactionErrorCode.AUTHORIZATION_UNRESOLVED,
                )
            if count >= limit:
                fail(
                    f"team {team_id} has reached {label} acquisition limit {limit}",
                    TransactionErrorCode.ACQUISITION_LIMIT,
                )

        reserve_slot_indices = {
            i
            for i, kind in enumerate(prepared.slot_kinds)
            if kind == SlotKind.RESERVE.value
        }
        reserve_players = sorted(
            prepared.player_ids[i]
            for i in self.team_players(team)
            if self.slot_by_player[i] in reserve_slot_indices
        )
        if self.source.ir_policy is IRPolicy.STRICT:
            evidence = {
                item.player_id: item
                for item in self.source.ir_eligibility_evidence
                if item.scoring_week == self.scoring_week
            }
            unresolved = tuple(
                pid
                for pid in reserve_players
                if pid not in evidence
                or evidence[pid].eligibility is IREligibility.UNKNOWN
            )
            if unresolved:
                fail(
                    f"team {team_id} strict IR acquisition legality is unresolved for reserve occupant(s) {unresolved}; "
                    "separately verified evidence is required",
                    TransactionErrorCode.IR_EVIDENCE_UNRESOLVED,
                )
            ineligible = tuple(
                pid
                for pid in reserve_players
                if evidence[pid].eligibility is IREligibility.INELIGIBLE
            )
            if ineligible:
                fail(
                    f"team {team_id} has IR-ineligible reserve occupant(s) {ineligible}; "
                    "explicit roster correction is required before acquisition",
                    TransactionErrorCode.IR_CORRECTION_REQUIRED,
                )
        if self.source.ir_policy is IRPolicy.PROJECTION_BASED and reserve_players:
            week = prepared.weeks.index(self.scoring_week)
            blockers = tuple(
                pid
                for pid in reserve_players
                if (prepared.projections[week][prepared.player_index(pid)] or 0) > 0
            )
            if blockers:
                fail(
                    f"team {team_id} has projection-based recovered reserve occupant(s) {blockers}; "
                    "explicit roster correction is required before acquisition",
                    TransactionErrorCode.IR_CORRECTION_REQUIRED,
                )

        occupancy = self._occupancy(team, slot)
        if occupancy >= prepared.slot_capacities[slot]:
            fail(
                f"team {team_id} slot {lineup_slot_id} occupancy {occupancy + 1} "
                f"exceeds capacity {prepared.slot_capacities[slot]}",
                TransactionErrorCode.SLOT_CAPACITY,
            )
        position = prepared.player_positions[player]
        position_limit = next(
            (
                rule.maximum
                for rule in snapshot.rules.position_limits
                if rule.position_id == position
            ),
            None,
        )
        if position_limit is not None:
            position_count = self._position_count(team, position)
            if position_count >= position_limit:
                fail(
                    f"team {team_id} position {position} count {position_count + 1} "
                    f"exceeds limit {position_limit}",
                    TransactionErrorCode.POSITION_LIMIT,
                )
        rostered = PlayerAvailability(
            player_id,
            AcquisitionAvailability.ROSTERED,
            None,
            None,
            None,
            available.source_id,
        )
        priority = tuple(prepared.team_ids[i] for i in self.waiver_priority)
        record = TransactionRecord(
            len(self.ledger) + 1,
            self.scoring_week,
            self.cycle_id,
            phase,
            TransactionAction.ADD,
            team_id,
            player_id,
            None,
            None,
            team_id,
            None,
            lineup_slot_id,
            available.status,
            rostered.status,
            priority,
            priority,
            available.source_id,
            None,
            (),
        )
        self._set_assignment(player, team, slot, team_id)
        self.availability_by_player[player] = rostered
        if self.season_acquisitions[team] is not None:
            self.season_acquisitions[team] += 1
        if self.matchup_acquisitions[team] is not None:
            self.matchup_acquisitions[team] += 1
        self.ledger.append(record)

    def place_on_ir(
        self,
        *,
        team_id: int,
        player_id: int,
        reserve_slot_id: int,
    ) -> None:
        """Native ordinary-to-reserve correction; reject before mutation."""
        if has_overflow_permission(self.source, team_id):
            self.apply_reference_transition(reference_transactions.place_on_ir(
                self.to_reference(), self.prepared.snapshot, team_id=team_id,
                player_id=player_id, reserve_slot_id=reserve_slot_id,
            ))
            return
        prepared = self.prepared
        try:
            team = prepared.team_index(team_id)
            player = prepared.player_index(player_id)
        except ValueError:
            raise TransactionStateError(
                f"team {team_id} does not own player {player_id}",
                TransactionErrorCode.OTHER,
            ) from None
        if self.owner_by_player[player] != team:
            raise TransactionStateError(
                f"team {team_id} does not own player {player_id}",
                TransactionErrorCode.OTHER,
            )
        try:
            slot = prepared.slot_index(reserve_slot_id)
        except ValueError:
            slot = -1
        if (
            slot < 0
            or prepared.slot_kinds[slot] != SlotKind.RESERVE.value
            or prepared.slot_capacities[slot] <= 0
        ):
            raise TransactionStateError(
                f"slot {reserve_slot_id} is not configured reserve capacity",
                TransactionErrorCode.OTHER,
            )
        if not prepared.player_eligible_slot_masks[player] & (1 << slot):
            raise TransactionStateError(
                f"player {player_id} is not eligible for reserve slot {reserve_slot_id}",
                TransactionErrorCode.OTHER,
            )
        injury = next(
            item.injury_status
            for item in prepared.snapshot.players
            if item.player_id == player_id
        )
        if injury not in {"OUT", "IR"}:
            raise TransactionStateError(
                f"player {player_id} injury status {injury!r} does not establish IR placement eligibility",
                TransactionErrorCode.OTHER,
            )
        occupancy = self._occupancy(team, slot)
        if occupancy >= prepared.slot_capacities[slot]:
            raise TransactionStateError(
                f"team {team_id} slot {reserve_slot_id} occupancy {occupancy + 1} exceeds capacity {prepared.slot_capacities[slot]}",
                TransactionErrorCode.SLOT_CAPACITY,
            )
        prior_slot = prepared.slot_ids[self.slot_by_player[player]]
        priority = tuple(prepared.team_ids[i] for i in self.waiver_priority)
        record = TransactionRecord(
            len(self.ledger) + 1,
            self.scoring_week,
            self.cycle_id,
            TransactionPhase.IR,
            TransactionAction.IR_PLACE,
            team_id,
            player_id,
            None,
            team_id,
            team_id,
            prior_slot,
            reserve_slot_id,
            None,
            None,
            priority,
            priority,
            None,
            None,
            (),
        )
        self._set_assignment(player, team, slot, self.raw_owner_by_player[player])
        self.ledger.append(record)

    def activate_from_ir(
        self,
        *,
        team_id: int,
        player_id: int,
        ordinary_slot_id: int,
        drop_player_id: int | None = None,
    ) -> None:
        """Native reserve activation; all checks occur on an isolated branch."""
        if has_overflow_permission(self.source, team_id):
            self.apply_reference_transition(reference_transactions.activate_from_ir(
                self.to_reference(), self.prepared.snapshot, team_id=team_id,
                player_id=player_id, ordinary_slot_id=ordinary_slot_id,
                drop_player_id=drop_player_id,
            ))
            return
        prepared = self.prepared

        def fail(message: str) -> None:
            raise TransactionStateError(message, TransactionErrorCode.OTHER)

        try:
            team = prepared.team_index(team_id)
            player = prepared.player_index(player_id)
        except ValueError:
            fail(f"team {team_id} does not own player {player_id}")
        if self.owner_by_player[player] != team:
            fail(f"team {team_id} does not own player {player_id}")
        prior_slot_index = self.slot_by_player[player]
        if prepared.slot_kinds[prior_slot_index] != SlotKind.RESERVE.value:
            fail(f"player {player_id} is not currently in reserve")
        evidence = None
        if self.source.ir_policy is IRPolicy.PROJECTION_BASED:
            projection = prepared.projections[prepared.weeks.index(self.scoring_week)][
                player
            ]
            if projection is None or projection <= 0:
                fail(
                    f"player {player_id} lacks the positive projection required by projection_based activation"
                )
        else:
            evidence = next(
                (
                    item
                    for item in self.source.ir_eligibility_evidence
                    if item.player_id == player_id
                    and item.scoring_week == self.scoring_week
                ),
                None,
            )
            if evidence is None or evidence.eligibility is IREligibility.UNKNOWN:
                fail(
                    f"strict IR activation eligibility is unresolved for player={player_id}, week={self.scoring_week}"
                )
            if evidence.eligibility is IREligibility.ELIGIBLE:
                fail(
                    f"strict IR evidence says player={player_id} remains IR-eligible in week={self.scoring_week}"
                )
        candidate = self
        if drop_player_id is not None:
            candidate = self.fork()
            candidate.drop_player(team_id=team_id, player_id=drop_player_id)
        try:
            slot = prepared.slot_index(ordinary_slot_id)
        except ValueError:
            slot = -1
        if (
            slot < 0
            or prepared.slot_kinds[slot] == SlotKind.RESERVE.value
            or prepared.slot_capacities[slot] <= 0
        ):
            fail(f"slot {ordinary_slot_id} is not ordinary configured capacity")
        if not prepared.player_eligible_slot_masks[player] & (1 << slot):
            fail(f"player {player_id} is ineligible for slot {ordinary_slot_id}")
        occupancy = candidate._occupancy(team, slot)
        if occupancy >= prepared.slot_capacities[slot]:
            fail(
                f"team {team_id} slot {ordinary_slot_id} occupancy {occupancy + 1} exceeds capacity {prepared.slot_capacities[slot]}"
            )
        prior_slot = prepared.slot_ids[prior_slot_index]
        priority = tuple(prepared.team_ids[i] for i in candidate.waiver_priority)
        record = TransactionRecord(
            len(candidate.ledger) + 1,
            self.scoring_week,
            self.cycle_id,
            TransactionPhase.IR,
            TransactionAction.IR_ACTIVATE,
            team_id,
            player_id,
            drop_player_id,
            team_id,
            team_id,
            prior_slot,
            ordinary_slot_id,
            None,
            None,
            priority,
            priority,
            evidence.source_id if evidence is not None else None,
            evidence.evidence_basis
            if evidence is not None
            else EvidenceBasis.APPROVED_ASSUMPTION,
            (f"ir_policy:{self.source.ir_policy.value}",),
        )
        candidate._set_assignment(player, team, slot, candidate.raw_owner_by_player[player])
        candidate.ledger.append(record)
        for field in (
            "owner_by_player",
            "slot_by_player",
            "raw_owner_by_player",
            "availability_by_player",
            "ledger",
            "team_index_rows",
        ):
            setattr(self, field, getattr(candidate, field))

    def apply_reference_transition(self, result: EvolvingLeagueState) -> None:
        """Temporary differential adapter, NOT a fast transaction implementation."""
        updated = type(self).from_reference(self.prepared, result)
        if self.team_index_rows is not None:
            updated.enable_team_indexes()
        if isinstance(self.owner_by_player, PathArray):
            updated.freeze_path_arrays()
        for name in (
            "source",
            "owner_by_player",
            "slot_by_player",
            "raw_owner_by_player",
            "availability_by_player",
            "waiver_priority",
            "initial_waiver_priority",
            "season_acquisitions",
            "matchup_acquisitions",
            "ledger",
            "scoring_week",
            "cycle_id",
            "matchup_period_id",
            "team_index_rows",
        ):
            setattr(self, name, getattr(updated, name))
