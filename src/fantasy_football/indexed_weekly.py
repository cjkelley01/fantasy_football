"""Private indexed weekly boundary. Phase order and selection live in the executor."""

from contextvars import ContextVar
from dataclasses import dataclass, replace

from fantasy_football.compact_season_state import CompactSeasonState
from fantasy_football.evolving_state import (
    TransactionAction, TransactionPhase, _successful_waiver_record,
)
from fantasy_football.lineup_optimizer import _optimize_indexed_team_lineup


_INDEXED_WEEKLY = ContextVar("indexed_weekly_kernel", default=False)

_TRIAL_FIELDS = (
    "owner_by_player", "slot_by_player", "raw_owner_by_player",
    "availability_by_player", "season_acquisitions", "matchup_acquisitions",
)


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


class AcquisitionTrial:
    def __init__(self, parent):
        self.parent = parent
        self.source = parent.source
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

    def ordinary_ids(self, team, team_indices):
        state = self.state
        prepared = state.prepared
        candidates = team_indices | self.vectors["owner_by_player"].changes.keys()
        return tuple(
            prepared.player_ids[i] for i in sorted(candidates)
            if state.owner_by_player[i] == team
            and prepared.slot_kinds[state.slot_by_player[i]] != "reserve"
        )

    def changes_for(self, parent, team_id, phase):
        if (
            parent is not self.parent or parent.source is not self.source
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
            for vector in self.vectors.values() for index, value in vector.changes.items()
        )
        return cells, records


class IndexedWeeklyWindow:
    def __init__(self, prepared, counts, *, incoming=None, reference=None):
        self.prepared = prepared
        self.counts = counts
        self.state = None
        self.committed = False
        self.incoming = incoming
        self.reference = reference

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

    def trial(self):
        self.counts.candidate_deltas += 1
        return AcquisitionTrial(self.state)

    def priority(self):
        return tuple(self.prepared.team_ids[i] for i in self.state.waiver_priority)

    def lineup(self, workspace, team_id):
        return indexed_lineup(self.state, workspace, team_id)

    def commit(self, trial, team_id, waiver):
        state = self.state
        start = len(state.ledger)
        phase = TransactionPhase.WAIVER if waiver else TransactionPhase.FREE_AGENT
        cells, records = trial.changes_for(state, team_id, phase)
        before_priority = state.waiver_priority.copy() if waiver else None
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
        except BaseException:
            for vector, index, previous, _ in cells:
                list.__setitem__(vector, index, previous)
            if waiver:
                list.__setitem__(state.waiver_priority, slice(None), before_priority)
            list.__delitem__(state.ledger, slice(start, None))
            raise
        self.committed = True
        self.counts.commits += 1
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
