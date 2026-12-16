from dataclasses import replace

from fantasy_football.canonical.model import LineupSlotNamespace, LineupSlotRule, Player, ProjectionClass, ProjectionSource, RosterEntry, SlotKind
from tests.test_automatic_rosters import _owned_policy
from tests.test_indexed_weekly import _weekly_fixture


def fixture_source(name):
    snapshot, policy = _weekly_fixture()
    if name == "frozen":
        return snapshot, policy.automatic_rosters
    assert name == "nine-slot"
    extra = ((2, 2, "RB", 2), (4, 4, "WR", 1), (6, 6, "TE", 1),
             (7, 2, "Flex", 1), (16, 16, "DST", 1), (17, 17, "K", 1))
    players = list(snapshot.players)
    records = list(snapshot.player_weeks)
    roster = list(snapshot.roster_entries)
    for team in snapshot.teams:
        base = next(p for p in snapshot.players if p.player_id == 100 + team.team_id)
        template = [r for r in snapshot.player_weeks if r.player_id == base.player_id]
        for slot, position, label, capacity in extra:
            for row in range(capacity):
                pid = team.team_id * 1000 + slot * 10 + row
                eligible = (slot,) if slot not in (2, 4, 6, 7) else tuple(sorted({slot, 7}))
                players.append(Player(pid, f"{label} {pid}", position, eligible, base.nfl_team_id,
                                      "ACTIVE", "ONTEAM", False, snapshot.sources[0].source_id))
                roster.append(RosterEntry(pid, team.team_id, slot, team.team_id))
                for item in template:
                    points = 8.0 + (pid % 13) + (item.scoring_week - snapshot.first_simulation_week) / 4
                    records.append(replace(item, player_id=pid, raw_projection=points,
                                           effective_projection=points, projection_class=ProjectionClass.PRESENT,
                                           effective_source=ProjectionSource.ESPN))
    return _owned_policy(replace(
        snapshot, players=tuple(players), player_weeks=tuple(records), roster_entries=tuple(roster),
        lineup_slot_namespace=LineupSlotNamespace(tuple(sorted({0, 20, 23, *(row[0] for row in extra)}))),
        rules=replace(snapshot.rules,
                      lineup_slots=snapshot.rules.lineup_slots + tuple(
                          LineupSlotRule(slot, n, SlotKind.STARTER, label) for slot, _, label, n in extra
                      ),
                      position_limits=()),
    ))
