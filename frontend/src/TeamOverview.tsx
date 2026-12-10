import { useEffect, useState } from "react";
import { ManagerSelectionStatus, type useManagerPerspective } from "./ManagerPerspective";
import { positionName } from "./SimulationCenter";
import { api } from "./lib/api";
import type { ProjectedBaselineResult, SnapshotSummary, WeeklyLineupDecision, WeeklyStarter } from "./types/api";

const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function TeamOverview({ snapshot, managerState, projected, openTransactions }: {
  snapshot: SnapshotSummary; managerState: ReturnType<typeof useManagerPerspective>;
  projected?: ProjectedBaselineResult; openTransactions?: () => void;
}) {
  const {team} = managerState;
  const [view,setView] = useState("Lineup");
  const outlook = projected?.status==="complete" && projected.snapshot_id===snapshot.snapshot_id &&
    projected.canonical_sha256===snapshot.canonical_sha256 ? projected.teams.find(row=>row.team_id===team?.team_id) : undefined;
  return <div className="surface workspace-page">
    <section className="hero workspace-page-heading">
      <div><h1>My Team</h1><p>{snapshot.league_name ?? "Current league"} ? {snapshot.season}</p></div>
    </section>
    {team ? <>
      <nav className="transaction-views" aria-label="My Team views">
        {["Lineup","Rest of Season","Performance"].map(label=><button key={label} type="button"
          aria-current={view===label?"page":undefined} onClick={()=>setView(label)}>{label}</button>)}
      </nav>
      <div hidden={view!=="Lineup"}>
        <WeeklyLineup key={`${snapshot.snapshot_id}:${snapshot.canonical_sha256}:${team.team_id}`}
          snapshot={snapshot} teamId={team.team_id}/>
        <ObservedTeam snapshot={snapshot} team={team}/>
      </div>
      {view==="Rest of Season" && <section className="card"><h2>Rest of Season</h2>
        {outlook ? <p>Deterministic season projection for {team.display_name}: regular-season rank {outlook.final_regular_rank}.
          This is one projected outcome.</p> : <p>A supported season projection is unavailable for this snapshot.</p>}
      </section>}
      {view==="Performance" && <section className="card"><h2>Performance</h2>
        <p>{team.display_name} ? {team.wins}?{team.losses}?{team.ties} ? {team.points_for.toFixed(1)} points for</p>
        <p>Totals come from the saved league standings. Player-level performance is unavailable here.</p>
      </section>}
      {openTransactions && <button type="button" className="workspace-action" onClick={openTransactions}>Explore roster improvements</button>}
    </> : <ManagerSelectionStatus state={managerState}/>}
  </div>;
}

export function WeeklyLineup({snapshot, teamId, compact=false, openTeam}: {
  snapshot: SnapshotSummary; teamId: number; compact?: boolean; openTeam?:()=>void;
}) {
  const [requested, setRequested] = useState(compact);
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
  const slotName = (id: number) => lineupSlotName(id,labels.get(id));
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
    {!compact && Number.isFinite(date.getTime()) && <p>Snapshot retrieved <time dateTime={date.toISOString()}>{snapshotTime.format(date)}</time></p>}
    {!requested && <button type="button" className="workspace-action" onClick={() => setRequested(true)}>Compare weekly lineup</button>}
    {requested && !result && !error && <p role="status">Checking saved lineup and permissions…</p>}
    {error && <p role="status">Lineup guidance unavailable. {error}</p>}
    {result && <>
      <p>{compact
        ? `Week ${result.scoring_week} pregame. Check ESPN locks before acting.`
        : `Week ${result.scoring_week} pregame projection from the saved snapshot. Check current locks in ESPN before acting.`}</p>
      {gain >= 0.005 && <p>Projected gain: {gain.toFixed(2)} points.</p>}
      {gain < 0.005 && <p>The projection shows no points gain from changing the saved lineup.</p>}
      {gain >= 0.005 && starts.length > 0 && <p>Projected starts: {starts.map(row => name(row.player_id)).join(", ")}.</p>}
      {gain >= 0.005 && sits.length > 0 && <p>Projected sits: {sits.map(row => name(row.player_id)).join(", ")}.</p>}
      {(!compact || gain>=0.005) && starts.length === 0 && sits.length === 0 && <p>The projected lineup uses the same starters.</p>}
      {reassignments.length > 0 && <>
        <h3>Starter slot reassignments</h3>
        <ul>{reassignments.map(({row, from}) => <li key={row.player_id}>
          {name(row.player_id)} moves from {slotName(from)} to {slotName(row.lineup_slot_id)}.
        </li>)}</ul>
      </>}
      {!compact && <p>Saved lineup {result.saved_projected_points.toFixed(2)} points ? Recommended {result.optimized_projected_points.toFixed(2)} points.</p>}
      {!compact && gain>=0.005 && table("Legal projected lineup", result.projected_starters, result.optimized_projected_points)}
    </>}
    {openTeam && <button id={compact?"home-roster":undefined} type="button" className="workspace-action" onClick={openTeam}>View team roster</button>}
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
    {roster.length ? <>
      {(["Starters","Bench","IR","Other assignments"] as const).map(group=>{
        const assigned = roster.filter(({lineup_slot_id:id})=>{
          const kind=slots.get(id)?.toLowerCase();
          const category=kind==="bench"?"Bench":kind==="reserve"?"IR":
            kind===undefined || kind==="other"?"Other assignments":"Starters";
          return group===category;
        });
        const vacancies = group==="Starters" ? (snapshot.league_structure?.lineup_slot_capacities ?? [])
          .flatMap(([id,capacity,kind])=>kind==="starter" ? Array.from({
            length:Math.max(0,capacity-assigned.filter(row=>row.lineup_slot_id===id).length),
          },()=>({lineup_slot_id:id,player_id:null})) : []) : [];
        const slotsToShow = [...assigned,...vacancies].sort((a,b)=>a.lineup_slot_id-b.lineup_slot_id);
        if (!slotsToShow.length && group==="Other assignments") return null;
        return <div key={group}>
          <h3>{group}</h3>
          {slotsToShow.length ? <div className="table-wrap workspace-table"><table aria-label={group==="Starters"?"Snapshot roster":group}>
            <thead><tr><th scope="col">Slot</th><th scope="col">Player</th><th scope="col">Position</th><th scope="col">Injury status</th></tr></thead>
            <tbody>{slotsToShow.map(({player_id,lineup_slot_id},index)=>{
              if (player_id===null) return <tr key={`vacancy-${index}`}>
                <td>{lineupSlotName(lineup_slot_id,slots.get(lineup_slot_id))}</td><td colSpan={3}>Vacant in saved lineup</td>
              </tr>;
              const player=players.get(player_id);
              return <tr key={player_id}><td>{lineupSlotName(lineup_slot_id,slots.get(lineup_slot_id))}</td>
                <th scope="row">{player?.display_name ?? `Player ${player_id}`}</th>
                <td>{player?positionName(player.default_position_id):"Unavailable"}</td><td>{player?.injury_status ?? "Unavailable"}</td></tr>;
            })}</tbody>
          </table></div> : <p>No saved assignments.</p>}
        </div>;
      })}
    </> : <p>No roster assignments are available for this team.</p>}
  </section>;
}

function lineupSlotName(id:number, kind?:string) {
  if (kind==="bench") return "Bench";
  if (kind==="reserve") return "IR";
  if (kind && kind!=="starter" && kind!=="other" && kind!=="flex") return kind;
  const names:Record<number,string>={0:"QB",1:"TQB",2:"RB",3:"RB/WR",4:"WR",5:"WR/TE",6:"TE",7:"OP",
    8:"DT",9:"DE",10:"LB",11:"DL",12:"CB",13:"S",14:"DB",15:"DP",16:"D/ST",17:"K",18:"P",19:"HC",
    20:"Bench",21:"IR",23:"FLEX",24:"EDGE",25:"P/S"};
  return names[id] ?? `Slot ${id}`;
}
