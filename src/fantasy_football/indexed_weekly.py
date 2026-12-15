"""Private indexed weekly boundary. Phase order and selection live in the executor."""

from contextvars import ContextVar
from dataclasses import dataclass, replace

from fantasy_football.compact_season_state import CompactSeasonState
from fantasy_football.evolving_state import _successful_waiver_record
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

    def commit(self):
        for index, value in self.changes.items():
            self.base[index] = value


class _LedgerTail:
    def __init__(self, base):
        self.start = len(base)
        self.records = []

    def __len__(self):
        return self.start + len(self.records)

    def append(self, record):
        self.records.append(record)


class AcquisitionTrial:
    def __init__(self, parent):
        self.parent = parent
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

    def commit(self, parent):
        if parent is not self.parent or len(parent.ledger) != self.tail.start:
            raise ValueError("indexed acquisition trial no longer matches its parent")
        for vector in self.vectors.values():
            vector.commit()
        parent.ledger.extend(self.tail.records)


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
        trial.commit(state)
        if waiver:
            record = _successful_waiver_record(
                len(state.ledger) + 1, state.scoring_week, state.cycle_id,
                self.priority(), team_id,
            )
            team = self.prepared.team_index(team_id)
            state.waiver_priority.remove(team)
            state.waiver_priority.append(team)
            state.ledger.append(record)
        self.committed = True
        self.counts.commits += 1
        return state.ledger[start:]

    def finish(self, unchanged):
        if not self.committed:
            return unchanged
        self.counts.materializations += 1
        return self.state.to_reference()


def indexed_lineup(state, workspace, team_id):
    return _optimize_indexed_team_lineup(
        workspace, team_id, state.scoring_week, state.team_roster(team_id),
    )
