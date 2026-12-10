import type {SnapshotSummary} from "../types/api";

export function hasObservedBenchOverflow(snapshot: SnapshotSummary) {
  const bench = new Map(snapshot.league_structure?.lineup_slot_capacities
    .filter(([, , kind]) => kind === "bench").map(([slot, capacity]) => [slot, capacity]));
  const counts = new Map<string, number>();
  return snapshot.roster_assignments.some(row => {
    const capacity = bench.get(row.lineup_slot_id);
    if (capacity === undefined) return false;
    const key = `${row.team_id}:${row.lineup_slot_id}`;
    const count = (counts.get(key) ?? 0) + 1;
    counts.set(key, count);
    return count > capacity;
  });
}
