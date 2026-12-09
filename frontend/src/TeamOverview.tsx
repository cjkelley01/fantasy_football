import { useEffect, useState } from "react";
import { ManagerSelectionStatus, type useManagerPerspective } from "./ManagerPerspective";
import { api } from "./lib/api";
import type { SnapshotSummary, WeeklyLineupDecision, WeeklyStarter } from "./types/api";

const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function TeamOverview({ snapshot, managerState }: { snapshot: SnapshotSummary; managerState: ReturnType<typeof useManagerPerspective> }) {
  const state = managerState;
  return <div className="surface workspace-page">
    <section className="hero workspace-page-heading">
      <div><h1>Team Overview</h1><p>{snapshot.league_name ?? "Current league"} · {snapshot.season}</p></div>
    </section>
    {state.team ? <>
      <ObservedTeam snapshot={snapshot} team={state.team}/>
      <WeeklyLineup key={`${snapshot.snapshot_id}:${snapshot.canonical_sha256}:${state.team.team_id}`}
        snapshot={snapshot} teamId={state.team.team_id}/>
    </>
      : <ManagerSelectionStatus state={state}/>}
  </div>;
}

function WeeklyLineup({snapshot, teamId}: {snapshot: SnapshotSummary; teamId: number}) {
  const [requested, setRequested] = useState(false);
  const [outcome, setOutcome] = useState<
    {key: string; result: WeeklyLineupDecision} | {key: string; error: string}
  >();
  const {snapshot_id, canonical_sha256, first_simulation_week, retrieval_finished_at_utc} = snapshot;
  const key = JSON.stringify([snapshot_id, canonical_sha256, teamId, first_simulation_week, retrieval_finished_at_utc]);
  const current = outcome?.key === key ? outcome : undefined;
  const result = current && "result" in current ? current.result : undefined;
  const error = current && "error" in current ? current.error : undefined;

  useEffect(() => {
    if (!requested) return;
    setOutcome(undefined);
    const controller = new AbortController();
    void api.weeklyLineup(snapshot_id, teamId, controller.signal).then(value => {
      if (controller.signal.aborted) return;
      if (value.snapshot_id !== snapshot_id || value.canonical_sha256 !== canonical_sha256 ||
          value.team_id !== teamId || value.scoring_week !== first_simulation_week ||
          Date.parse(value.retrieval_finished_at_utc) !== Date.parse(retrieval_finished_at_utc)) {
        setOutcome({key, error: "Lineup guidance did not match the selected snapshot, week and team."});
      } else setOutcome({key, result: value});
    }, reason => {
      if (!controller.signal.aborted) {
        setOutcome({key, error: reason instanceof Error ? reason.message : "Lineup guidance is unavailable."});
      }
    });
    return () => controller.abort();
  }, [requested, snapshot_id, canonical_sha256, first_simulation_week, retrieval_finished_at_utc, teamId, key]);

  const date = new Date(retrieval_finished_at_utc);
  const name = (id: number) => snapshot.players.find(player => player.player_id === id)?.display_name ?? `Player ${id}`;
  const labels = new Map(snapshot.league_structure?.lineup_slot_capacities.map(([id, , label]) => [id, label]));
  const slotName = (id: number) => labels.get(id) ?? `Slot ${id}`;
  const savedSlots = new Map(result?.saved_starters.map(row => [row.player_id, row.lineup_slot_id]));
  const projectedIds = new Set(result?.projected_starters.map(row => row.player_id));
  const starts = result?.projected_starters.filter(row => !savedSlots.has(row.player_id)) ?? [];
  const sits = result?.saved_starters.filter(row => !projectedIds.has(row.player_id)) ?? [];
  const reassignments = result?.projected_starters.flatMap(row => {
    const from = savedSlots.get(row.player_id);
    return from !== undefined && from !== row.lineup_slot_id ? [{row, from}] : [];
  }) ?? [];
  const gain = result ? result.optimized_projected_points - result.saved_projected_points : 0;
  const table = (title: string, rows: readonly WeeklyStarter[], points: number) =>
    <div className="table-wrap workspace-table"><table>
      <caption>{title} · {points.toFixed(2)} projected points</caption>
      <thead><tr><th scope="col">Slot</th><th scope="col">Player</th><th scope="col">Projected points</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.player_id}>
        <td>{slotName(row.lineup_slot_id)}</td>
        <th scope="row">{name(row.player_id)}</th><td>{row.projected_points.toFixed(2)}</td>
      </tr>)}</tbody>
    </table></div>;

  return <section className="card" aria-labelledby="weekly-lineup-heading">
    <h2 id="weekly-lineup-heading">Weekly lineup decision</h2>
    {Number.isFinite(date.getTime()) && <p>Snapshot retrieved <time dateTime={date.toISOString()}>{snapshotTime.format(date)}</time></p>}
    {!requested && <button type="button" className="workspace-action" onClick={() => setRequested(true)}>Compare weekly lineup</button>}
    {requested && !result && !error && <p role="status">Checking saved lineup and permissions…</p>}
    {error && <p role="status">Lineup guidance unavailable. {error}</p>}
    {result && <>
      <p>Week {result.scoring_week} pregame projection from the saved snapshot. Check current locks in ESPN before acting.</p>
      {gain >= 0.005 && <p>Projected gain: {gain.toFixed(2)} points.</p>}
      {gain < 0.005 && <p>The projection shows no points gain from changing the saved lineup.</p>}
      {gain >= 0.005 && starts.length > 0 && <p>Projected starts: {starts.map(row => name(row.player_id)).join(", ")}.</p>}
      {gain >= 0.005 && sits.length > 0 && <p>Projected sits: {sits.map(row => name(row.player_id)).join(", ")}.</p>}
      {starts.length === 0 && sits.length === 0 && <p>The projected lineup uses the same starters.</p>}
      {reassignments.length > 0 && <>
        <h3>Starter slot reassignments</h3>
        <ul>{reassignments.map(({row, from}) => <li key={row.player_id}>
          {name(row.player_id)} moves from {slotName(from)} to {slotName(row.lineup_slot_id)}.
        </li>)}</ul>
      </>}
      {table("Saved starters", result.saved_starters, result.saved_projected_points)}
      {table("Legal projected lineup", result.projected_starters, result.optimized_projected_points)}
    </>}
  </section>;
}

export function ObservedTeam({ snapshot, team }: {
  snapshot: SnapshotSummary;
  team: SnapshotSummary["teams"][number];
}) {
  const roster = snapshot.roster_assignments.filter(assignment => assignment.team_id === team.team_id);
  const players = new Map(snapshot.players.map(player => [player.player_id, player]));
  const slots = new Map(snapshot.league_structure?.lineup_slot_capacities.map(
    ([id, , label]) => [id, label],
  ));
  return <section className="card">
    <div className="card-head"><div>
      <h2>{team.display_name}</h2>
      <p>Record {team.wins}–{team.losses}–{team.ties} · Standing {team.standing ?? "Unavailable"} · {team.points_for.toFixed(1)} PF</p>
    </div></div>
    {roster.length ? <div className="table-wrap workspace-table" role="region" aria-label="Team roster" tabIndex={0}>
      <table aria-label="Snapshot roster">
        <thead><tr><th scope="col">Player</th><th scope="col">Slot</th></tr></thead>
        <tbody>{roster.map(({ player_id, lineup_slot_id }) => <tr key={player_id}>
          <th scope="row">{players.get(player_id)?.display_name ?? `Player ${player_id}`}</th>
          <td>{slots.get(lineup_slot_id) ?? `Slot ${lineup_slot_id}`}</td>
        </tr>)}</tbody>
      </table>
    </div> : <p>No roster assignments are available for this team.</p>}
  </section>;
}
