"""Snapshot-bound bench overflow permissions for observed season execution."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from functools import wraps

from fantasy_football.canonical.model import SlotKind
from fantasy_football.canonical.validation import validate_snapshot

_PREFIX = "observed_bench_overflow_v1:"
VERIFIED_PREGAME_OVERFLOW = "source_verified_initial_bench_overflow_v1"
_SCORING = ContextVar("observed_bench_overflow_scoring", default=None)


def observed_bench_overflow_teams(snapshot):
    capacities = {
        slot.slot_id: slot.capacity for slot in snapshot.rules.lineup_slots
        if slot.kind is SlotKind.BENCH
    }
    counts = Counter(
        (entry.team_id, entry.lineup_slot_id) for entry in snapshot.roster_entries
        if entry.lineup_slot_id in capacities
    )
    return frozenset(team for (team, slot), count in counts.items() if count > capacities[slot])


def retains_observed_roster(snapshot, entries, team_id):
    def assignments(rows):
        return sorted((row.player_id, row.lineup_slot_id) for row in rows if row.team_id == team_id)

    return assignments(entries) == assignments(snapshot.roster_entries)


def overflow_assumptions(snapshot):
    return tuple(f"{_PREFIX}{team}" for team in sorted(observed_bench_overflow_teams(snapshot)))


def has_overflow_permission(state, team_id):
    return f"{_PREFIX}{team_id}" in state.assumption_ids


def revoke_overflow_permissions(state, team_ids):
    revoked = {f"{_PREFIX}{team}" for team in team_ids}
    if revoked.isdisjoint(state.assumption_ids):
        return state
    return replace(
        state,
        assumption_ids=tuple(item for item in state.assumption_ids if item not in revoked),
    )


@contextmanager
def overflow_scoring_scope(snapshot, teams):
    """Permit exact observed assignments in this scoring call only."""
    if not teams:
        yield
        return
    token = _SCORING.set((snapshot, teams))
    try:
        yield
    finally:
        _SCORING.reset(token)


def observed_scoring_scope(function):
    @wraps(function)
    def wrapped(snapshot, *args, **kwargs):
        if kwargs.get("partial_week") is not None:
            validate_snapshot(snapshot)
            with overflow_scoring_scope(snapshot, observed_bench_overflow_teams(snapshot)):
                return function(snapshot, *args, **kwargs)
        initial_state = kwargs.get("initial_evolving_state")
        if VERIFIED_PREGAME_OVERFLOW not in getattr(initial_state, "assumption_ids", ()):
            return function(snapshot, *args, **kwargs)
        validate_snapshot(snapshot)
        teams = frozenset(
            team for team in observed_bench_overflow_teams(snapshot)
            if has_overflow_permission(initial_state, team)
        )
        with overflow_scoring_scope(snapshot, teams):
            return function(snapshot, *args, **kwargs)

    return wrapped


def scoring_overflow_teams(snapshot):
    scope = _SCORING.get()
    return scope[1] if scope is not None and scope[0] is snapshot else ()
