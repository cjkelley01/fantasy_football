"""Path-local roster indexes. Immutable team rows are shared by isolated forks."""

from dataclasses import dataclass, replace


@dataclass(frozen=True, slots=True)
class TeamRosterIndex:
    players: frozenset[int]
    slots: tuple[int, ...]
    positions: tuple[tuple[int, int], ...]

    def position_count(self, position: int) -> int:
        return next((count for pos, count in self.positions if pos == position), 0)

    def change(self, player: int, position: int, prior: int, destination: int):
        slots = list(self.slots)
        if prior >= 0:
            slots[prior] -= 1
        if destination >= 0:
            slots[destination] += 1
        if prior == -1:
            players = self.players | {player}
            change = 1
        elif destination == -1:
            players = self.players - {player}
            change = -1
        else:
            return replace(self, slots=tuple(slots))
        positions = dict(self.positions)
        count = positions.get(position, 0) + change
        if count:
            positions[position] = count
        else:
            del positions[position]
        return TeamRosterIndex(players, tuple(slots), tuple(sorted(positions.items())))


def build_team_rosters(prepared, owners, assignments) -> tuple[TeamRosterIndex, ...]:
    members = [set() for _ in prepared.team_ids]
    slots = [[0] * len(prepared.slot_ids) for _ in prepared.team_ids]
    positions = [{} for _ in prepared.team_ids]
    for player, owner in enumerate(owners):
        if owner >= 0:
            members[owner].add(player)
            slots[owner][assignments[player]] += 1
            position = prepared.player_positions[player]
            counts = positions[owner]
            counts[position] = counts.get(position, 0) + 1
    return tuple(
        TeamRosterIndex(frozenset(player_ids), tuple(occupancy), tuple(sorted(counts.items())))
        for player_ids, occupancy, counts in zip(members, slots, positions, strict=True)
    )
