"""Private indexed weekly boundary. Phase order and selection live in the executor."""

from contextvars import ContextVar
from dataclasses import dataclass, replace

from fantasy_football.canonical.validation import supports_immutable_snapshot_reuse
from fantasy_football.compact_season_state import CompactSeasonState
from fantasy_football.evolving_state import (
    TransactionAction, TransactionPhase, _successful_waiver_record,
)
from fantasy_football.lineup_optimizer import _optimize_indexed_team_lineup
from fantasy_football.path_arrays import PATH_ARRAY_FIELDS, PathArray


_INDEXED_WEEKLY = ContextVar("indexed_weekly_kernel", default=False)
_WORKER_INDEXED_PROOF = ContextVar("worker_indexed_snapshot_proof", default=None)


def supports_indexed_snapshot(snapshot, workspace):
    proof = _WORKER_INDEXED_PROOF.get()
    if proof is not None and proof[0] is snapshot and proof[1] is workspace:
        return True
    return supports_immutable_snapshot_reuse(snapshot)


_TRIAL_FIELDS = PATH_ARRAY_FIELDS + ("season_acquisitions", "matchup_acquisitions")


@dataclass
class KernelCounts:
    imports: int = 0
    materializations: int = 0
    candidate_deltas: int = 0
    boundary_validations: int = 0
    commits: int = 0


class _SparseVector:
    """Fixed-size read-through vector for a candidate's changed cells only."""

    def __init__(self, base):
        self.base = base
        self.changes = {}

    def __getitem__(self, index):
        if index in self.changes:
            return self.changes[index]
        return self.base[index]

    def __setitem__(self, index, value):
        self.changes[index] = value

    def __iter__(self):
        return (self[i] for i in range(len(self.base)))

class _LedgerTail:
    def __init__(self, base):
        self.base = base
        self.start = len(base)
        self.records = []

    def __len__(self):
        return self.start + len(self.records)

    def append(self, record):
        self.records.append(record)


@dataclass(frozen=True, slots=True)
class AcquisitionTrialInput:
    team_id: int
    acquired_player_id: int
    destination_slot_id: int
    drop_player_id: int | None
    phase: TransactionPhase


@dataclass(frozen=True, slots=True)
class HorizonRosterInput:
    first_week: int
    ordinary_player_ids: tuple[int, ...]


class AcquisitionTrial:
    def __init__(self, parent):
        self.parent = parent
        self.source = parent.source
        self.team_index_rows = parent.team_index_rows
        self.boundary = (parent.scoring_week, parent.cycle_id, parent.matchup_period_id)
        self.tail = _LedgerTail(parent.ledger)
        self.vectors = {
            name: _SparseVector(getattr(parent, name)) for name in _TRIAL_FIELDS
        }
        # The existing add/drop operations only write these vectors and append
        # to the trial ledger. Priority is committed separately after selection.
        self.state = replace(
            parent, **self.vectors, ledger=self.tail,
            waiver_priority=tuple(parent.waiver_priority),
            initial_waiver_priority=tuple(parent.initial_waiver_priority),
        )

    def apply(self, request: AcquisitionTrialInput) -> None:
        """Apply the exact ordered drop/add against an isolated candidate state."""
        if request.drop_player_id is not None:
            self.state.drop_player(
                team_id=request.team_id, player_id=request.drop_player_id, phase=request.phase,
            )
        self.state.add_player(
            team_id=request.team_id, player_id=request.acquired_player_id,
            lineup_slot_id=request.destination_slot_id, phase=request.phase,
        )

    def valuation_input(self, team: int) -> HorizonRosterInput:
        state = self.state
        prepared = state.prepared
        return HorizonRosterInput(state.scoring_week, tuple(
            prepared.player_ids[i] for i in state.team_players(team)
            if prepared.slot_kinds[state.slot_by_player[i]] != "reserve"
        ))

    def changes_for(self, parent, team_id, phase):
        if (
            parent is not self.parent or parent.source is not self.source
            or parent.team_index_rows is not self.team_index_rows
            or (parent.scoring_week, parent.cycle_id, parent.matchup_period_id) != self.boundary
            or parent.ledger is not self.tail.base or len(parent.ledger) != self.tail.start
            or tuple(parent.waiver_priority) != self.state.waiver_priority
            or tuple(parent.initial_waiver_priority) != self.state.initial_waiver_priority
            or any(getattr(parent, name) is not vector.base for name, vector in self.vectors.items())
        ):
            raise ValueError("indexed acquisition trial no longer matches its parent")
        records = tuple(self.tail.records)
        if (
            tuple(record.action for record in records) not in (
                (TransactionAction.ADD,), (TransactionAction.DROP, TransactionAction.ADD),
            )
            or any(
                record.team_id != team_id or record.phase is not phase
                or record.sequence != self.tail.start + offset
                for offset, record in enumerate(records, 1)
            )
        ):
            raise ValueError("indexed acquisition trial has an invalid commit ledger")
        cells = tuple(
            (vector.base, index, vector.base[index], value)
            for vector in self.vectors.values() if not isinstance(vector.base, PathArray)
            for index, value in vector.changes.items()
        )
        arrays = tuple(
            (name, vector.base, vector.base.with_changes(vector.changes))
            for name, vector in self.vectors.items()
            if isinstance(vector.base, PathArray) and vector.changes
        )
        return cells, arrays, records


class IndexedWeeklyWindow:
    def __init__(self, prepared, counts, *, incoming=None, reference=None):
        self.prepared = prepared
        self.counts = counts
        self.state = None
        self.committed = False
        self.incoming = incoming
        self.reference = reference
        self._initial_team_rosters = None

    def start(self, state):
        if self.state is not None:
            raise ValueError("indexed weekly window was already started")
        if self.incoming is not None and state is self.reference:
            if self.incoming.prepared is not self.prepared:
                raise ValueError("indexed weekly input has a different preparation")
            self.state = self.incoming
            self.state.source = state
        else:
            self.state = CompactSeasonState.from_reference(self.prepared, state)
            self.counts.imports += 1
            if self.incoming is not None and isinstance(self.incoming.owner_by_player, PathArray):
                self.state.freeze_path_arrays()
        self.state.enable_team_indexes()

    def trial(self):
        self.counts.candidate_deltas += 1
        return AcquisitionTrial(self.state)

    def priority(self):
        return tuple(self.prepared.team_ids[i] for i in self.state.waiver_priority)

    def lineup(self, workspace, team_id):
        return indexed_lineup(self.state, workspace, team_id)

    def drop_roster(self, team_id):
        if self.committed:
            return self.state.team_roster(team_id)
        # Before the first winner, the reference's source order governs the
        # first permission error. Index that order at most once per window.
        if self._initial_team_rosters is None:
            teams = {key: [] for key in self.prepared.team_ids}
            for entry in self.state.source.roster_entries:
                teams[entry.team_id].append(entry)
            self._initial_team_rosters = teams
        return self._initial_team_rosters[team_id]

    def commit(self, trial, team_id, waiver):
        state = self.state
        start = len(state.ledger)
        phase = TransactionPhase.WAIVER if waiver else TransactionPhase.FREE_AGENT
        cells, arrays, records = trial.changes_for(state, team_id, phase)
        before_priority = state.waiver_priority.copy() if waiver else None
        previous_indexes = state.team_index_rows
        next_indexes = trial.state.team_index_rows
        next_commit_count = self.counts.commits + 1
        if waiver:
            team = self.prepared.team_index(team_id)
            priority = self.priority()
            if team_id not in priority:
                raise ValueError("indexed acquisition team is absent from waiver priority")
            record = _successful_waiver_record(
                start + len(records) + 1, state.scoring_week, state.cycle_id, priority, team_id,
            )
            after_priority = [index for index in before_priority if index != team] + [team]
            records += (record,)
        # No observer can see a path-private intermediate state. Restore the
        # affected cells, priority and ledger if any write fails, then abort.
        try:
            for vector, index, _, value in cells:
                vector[index] = value
            if waiver:
                state.waiver_priority[:] = after_priority
            state.ledger.extend(records)
            for name, _, replacement in arrays:
                setattr(state, name, replacement)
            state.team_index_rows = next_indexes
        except BaseException:
            for vector, index, previous, _ in cells:
                list.__setitem__(vector, index, previous)
            if waiver:
                list.__setitem__(state.waiver_priority, slice(None), before_priority)
            list.__delitem__(state.ledger, slice(start, None))
            for name, original, _ in arrays:
                setattr(state, name, original)
            state.team_index_rows = previous_indexes
            raise
        self.committed = True
        self.counts.commits = next_commit_count
        return records

    def finish(self, unchanged):
        if not self.committed:
            return unchanged
        self.counts.materializations += 1
        return self.state.to_reference()


def indexed_lineup(state, workspace, team_id):
    return _optimize_indexed_team_lineup(
        workspace, team_id, state.scoring_week, state.team_roster(team_id),
    )
