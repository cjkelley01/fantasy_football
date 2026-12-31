import { useEffect, useId, useState } from "react";
import { ManagerSelectionStatus, type useManagerPerspective } from "./ManagerPerspective";
import { InjuryBadge, injuryTone, PlayerIdentity } from "./PlayerIdentity";
import { MatchupScoreChart } from "./MatchupScoreChart";
import { positionName } from "./SimulationCenter";
import { CircleCheck, CircleHelp, TriangleAlert } from "lucide-react";
import type {ProjectedSeasonState} from "./useProjectedSeason";
import { currentMatchupPeriod } from "./LeagueOverviewContext";
import { api, ApiError } from "./lib/api";
import type { ProjectedBaselineResult, RecentLeagueResults, SnapshotSummary, WeeklyLineupDecision, WeeklyStarter } from "./types/api";

const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

const kickoffTime = new Intl.DateTimeFormat(undefined, {weekday:"short", hour:"numeric", minute:"2-digit"});
const fullKickoffTime = new Intl.DateTimeFormat(undefined, {dateStyle:"full", timeStyle:"long"});

type TeamProps = {
  snapshot: SnapshotSummary; managerState: ReturnType<typeof useManagerPerspective>;
  projected?: ProjectedBaselineResult; openTransactions?: () => void;
  openPlayoffRace?:()=>void; openMatchup?:(period:number)=>void;
  projectionStatus?:ProjectedSeasonState["state"]; viewingPeriod?:number; periods?:readonly RecentLeagueResults[]|null;
};

export function TeamOverview(props:TeamProps) {
  const {team}=props.managerState;
  return <div className="surface workspace-page team-workspace">
    <header className="workspace-page-heading team-identity">
      <div><h1>My Team</h1><p>{team?.display_name ?? props.snapshot.league_name ?? "Current league"} / {props.snapshot.season}</p></div>
      <p className="home-freshness">Snapshot retrieved {snapshotTime.format(new Date(props.snapshot.retrieval_finished_at_utc))}</p>
    </header>
    {team ? <TeamWorkspace key={`${props.snapshot.snapshot_id}:${props.snapshot.canonical_sha256}:${team.team_id}`}
      {...props} team={team}/> : <ManagerSelectionStatus state={props.managerState}/>}
  </div>;
}

function TeamWorkspace({snapshot,team,projected,projectionStatus,viewingPeriod,openTransactions,openPlayoffRace,openMatchup,periods}: TeamProps & {team:SnapshotSummary["teams"][number]}) {
  const [view,setView] = useState("Lineup");
  const currentPeriod=currentMatchupPeriod(snapshot);
  const eligibleView=viewingPeriod===undefined || viewingPeriod===currentPeriod?.matchup_period_id;
  const lineup=useWeeklyLineup(snapshot,team.team_id,eligibleView);
  const {result}=lineup;
  const outlook = projected?.status==="complete" && projected.snapshot_id===snapshot.snapshot_id &&
    projected.canonical_sha256===snapshot.canonical_sha256 ? projected.teams.find(row=>row.team_id===team.team_id) : undefined;
  const gain=result ? result.optimized_projected_points-result.saved_projected_points : undefined;

  return <>
    <nav className="transaction-views" aria-label="My Team views">
      {["Lineup","Rest of Season","Performance"].map(label=><button key={label} type="button"
        aria-current={view===label?"page":undefined} onClick={()=>setView(label)}>{label}</button>)}
    </nav>
    {view==="Lineup" && result && <dl className="home-headline-metrics team-headline-metrics" role="region" aria-label="Lineup metrics">
      <div><dt>Saved lineup</dt><dd>{result.saved_projected_points.toFixed(2)}</dd><small>Projected points</small></div>
      <div><dt>Legal optimal lineup</dt><dd>{result.optimized_projected_points.toFixed(2)}</dd><small>Projected points</small></div>
      <div><dt>Potential gain</dt><dd>{gain?.toFixed(2)}</dd><small>Projected points</small></div>
      <div><dt>Lineup evidence</dt><dd>Week {result.scoring_week}</dd><small>Verified pregame snapshot</small></div>
    </dl>}
    {view==="Lineup" && <div className="team-lineup-grid">
      <ObservedTeam snapshot={snapshot} team={team} lineup={result}/>
      <aside className="team-intelligence" aria-label="Lineup intelligence">
        <LineupFinding snapshot={snapshot} lineup={lineup}/>
        <RosterIntelligence snapshot={snapshot} teamId={team.team_id}/>
        {openTransactions && <section className="card"><h2>Roster opportunities</h2>
          <button type="button" className="workspace-action" onClick={openTransactions}>Explore roster improvements</button>
        </section>}
      </aside>
    </div>}
    {view==="Rest of Season" && <div className="team-lineup-grid"><section className="card team-season-view" aria-label="Rest of Season">
      <h2>Rest of Season</h2>
      {outlook ? <><p>Deterministic projection from the saved snapshot.</p>
        <dl className="team-season-facts">
          <div><dt>Regular-season rank</dt><dd>{outlook.final_regular_rank ?? "Unavailable"}</dd></div>
          <div><dt>Projected record</dt><dd>{outlook.final_regular_standing.wins}-{outlook.final_regular_standing.losses}-{outlook.final_regular_standing.ties}</dd></div>
          <div><dt>Projected points for</dt><dd>{outlook.final_regular_standing.points_for.toFixed(1)}</dd></div>
        </dl></> : <>
        <p>{projectionStatus?.status==="preparing"?"Preparing the season projection...":
          projectionStatus?.status==="not_requested"?"No season projection has been prepared for this snapshot. Open Playoff Race to request one.":
            "A supported season projection is unavailable for this snapshot."}</p>
        {projectionStatus && "message" in projectionStatus && <details><summary>Projection limitation</summary><p>{projectionStatus.message}</p></details>}
      </>}
      <RemainingSchedule snapshot={snapshot} teamId={team.team_id}/>
      {openPlayoffRace && <button type="button" className="workspace-action" onClick={openPlayoffRace}>View Playoff Race</button>}
    </section><aside className="team-intelligence">
      <RosterIntelligence snapshot={snapshot} teamId={team.team_id}/>
      {openTransactions && <button type="button" className="workspace-action" onClick={openTransactions}>Explore roster improvements</button>}
    </aside></div>}
    {view==="Performance" && <TeamPerformance periods={periods} snapshot={snapshot} team={team} openMatchup={openMatchup}/>}
  </>;
}

function RemainingSchedule({snapshot,teamId}:{snapshot:SnapshotSummary;teamId:number}) {
  const periods=new Map(snapshot.matchup_periods.map(period=>[period.matchup_period_id,period]));
  const remaining=snapshot.matchups.flatMap(match=>{
    if(match.home_team_id!==teamId && match.away_team_id!==teamId)return [];
    const period=periods.get(match.matchup_period_id);
    if(!period?.scoring_weeks.some(week=>week>=snapshot.first_simulation_week))return [];
    return [{match,weeks:period.scoring_weeks,phase:period.phase}];
  }).sort((a,b)=>a.weeks[0]-b.weeks[0]);
  const schedule=remaining.filter(({match})=>match.entry_status==="scheduled" &&
    match.home_team_id!==null && match.away_team_id!==null);
  const byes=remaining.filter(({match})=>match.entry_status==="bye");
  const postseasonPeriods=snapshot.matchup_periods.filter(period=>period.phase==="postseason" &&
    period.scoring_weeks.some(week=>week>=snapshot.first_simulation_week));
  return <>
    <h3>Remaining confirmed schedule</h3>
    {schedule.length ? <div className="table-wrap workspace-table"><table aria-label="Remaining saved schedule">
      <thead><tr><th scope="col">Week</th><th scope="col">Opponent</th><th scope="col">Competition</th></tr></thead>
      <tbody>{schedule.map(({match,weeks,phase})=>{
        const opponentId=match.home_team_id===teamId?match.away_team_id:match.home_team_id;
        return <tr key={match.matchup_id}><td>{weeks.join(", ")}</td><th scope="row">
          {snapshot.teams.find(row=>row.team_id===opponentId)?.display_name ?? "Unavailable"}
        </th><td>{phase==="postseason"?"Postseason":"Regular season"}</td></tr>;
      })}</tbody>
    </table></div> : <p>No remaining pairings are verified for this team.</p>}
    {byes.length>0 && <p>Saved bye: {byes.map(({weeks})=>weeks.join("/")).join(", ")}.</p>}
    {postseasonPeriods.length>0 && <p>Remaining league postseason periods: {postseasonPeriods.map(period=>period.scoring_weeks.join("/")).join(", ")}. Unconfirmed opponents depend on bracket results.</p>}
  </>;
}

function TeamPerformance({snapshot,team,openMatchup,periods}:{
  snapshot:SnapshotSummary;team:SnapshotSummary["teams"][number];openMatchup?:TeamProps["openMatchup"];periods:TeamProps["periods"];
}){
  const teamIds=new Set(snapshot.teams.map(row=>row.team_id));
  const scores=(periods ?? []).flatMap(period=>{
    const entries=period.results.flatMap(match=>[
      [match.home_team_id,match.home_score] as const, [match.away_team_id,match.away_score] as const,
    ]);
    const complete=teamIds.size>0 && entries.length===teamIds.size &&
      new Set(entries.map(([id])=>id)).size===teamIds.size &&
      entries.every(([id,score])=>teamIds.has(id) && Number.isFinite(score));
    const leagueAverage=complete ? entries.reduce((mean,[,score])=>mean+score/entries.length,0) : undefined;
    return period.results.flatMap(match=>{
      const home=match.home_team_id===team.team_id;
      if((!home && match.away_team_id!==team.team_id) || !Number.isFinite(match.home_score) || !Number.isFinite(match.away_score))return [];
      const opponent = snapshot.teams.find(row=>row.team_id===(home?match.away_team_id:match.home_team_id));
      const outcome = match.winner==="TIE" ? "T" : (match.winner==="HOME")===home ? "W" : "L";
      return [{weeks:period.scoring_weeks,period:period.matchup_period_id,match,
        opponent:opponent?.display_name ?? "Unavailable opponent",outcome,leagueAverage,
        points:home?match.home_score:match.away_score,against:home?match.away_score:match.home_score}] as const;
    });
  }).sort((a,b)=>a.weeks[0]-b.weeks[0]);
  const games=team.wins+team.losses+team.ties;
  const coverage=games>0 && scores.length===games;
  const comparableSeason=coverage && scores.every(row=>row.weeks.length===scores[0].weeks.length);
  const avg=(values:typeof scores)=>values.length
    ? (values.reduce((sum,row)=>sum+row.points,0)/values.length).toFixed(1) : "Unavailable";
  const extremes=(value:number)=>scores.filter(row=>row.points===value)
    .map(row=>`W${row.weeks.join("/")}`).join(", ");
  const high=Math.max(...scores.map(row=>row.points));
  const low=Math.min(...scores.map(row=>row.points));
  const recent=scores.slice(-4);
  return <section className="card team-season-view" aria-label="Performance">
    <h2>Performance</h2>
    <dl className="team-season-facts">
      <div><dt>Observed regular-season record</dt><dd>{team.wins}-{team.losses}-{team.ties}</dd></div>
      <div><dt>Season scoring average</dt><dd>{games>0?(team.points_for/games).toFixed(1):"Unavailable"}</dd><small>Points per recorded matchup</small></div>
      <div><dt>Highest reconciled score</dt><dd>{scores.length?high.toFixed(1):"Unavailable"}</dd><small>{extremes(high)}</small></div>
      <div><dt>Lowest reconciled score</dt><dd>{scores.length?low.toFixed(1):"Unavailable"}</dd><small>{extremes(low)}</small></div>
      <div><dt>Recent scoring average</dt><dd>{avg(recent)}</dd><small>{recent.length?`Last ${recent.length} reconciled matchups`:"No verified matchups"}</small></div>
    </dl>
    {periods===undefined ? <p role="status">Checking saved matchup results...</p> : scores.length ? <>
      <p className="home-freshness">{coverage?`${scores.length} reconciled regular-season matchups`:
        `Partial coverage: ${scores.length} reconciled matchups / ${games} recorded standings results`}. Multiweek matchups use a single combined total.</p>
      <MatchupScoreChart scores={scores} average={games>0 && comparableSeason ? team.points_for/games : undefined} openMatchup={openMatchup}/>
      <details><summary>View all results</summary>
      <div className="table-wrap workspace-table"><table aria-label="Reconciled scoring by matchup">
        <thead><tr><th scope="col">Week</th><th scope="col">Result</th><th scope="col">Points for</th><th scope="col">Points against</th></tr></thead>
        <tbody>{scores.map(row=><tr key={row.match.matchup_id}><th scope="row">{row.weeks.join(", ")}</th>
          <td>{row.outcome}</td><td>{row.points.toFixed(1)}</td><td>{row.against.toFixed(1)}</td></tr>)}</tbody>
      </table></div></details>
    </> : <p>No reconciled matchup scores are available for this team.</p>}
    <p className="home-freshness">Observed results only. Historical lineup efficiency is unavailable.</p>
  </section>;
}

function RosterIntelligence({snapshot,teamId}:{snapshot:SnapshotSummary;teamId:number}) {
  const roster=snapshot.roster_assignments.filter(row=>row.team_id===teamId);
  const slots=snapshot.league_structure?.lineup_slot_capacities;
  const count=(id:number)=>roster.filter(row=>row.lineup_slot_id===id).length;
  const tally=(kind:string)=>slots?.filter(row=>row[2]===kind).reduce((sum,[id])=>sum+count(id),0);
  const vacancies=slots?.filter(row=>row[2]==="starter")
    .reduce((sum,[id,capacity])=>sum+Math.max(0,capacity-count(id)),0);
  const assigned=new Set(roster.map(row=>row.player_id));
  const composition = new Map<number, number>();
  for (const player of snapshot.players) {
    if (!assigned.has(player.player_id)) continue;
    const position = player.default_position_id;
    composition.set(position, (composition.get(position) ?? 0) + 1);
  }
  const starters=new Set(roster.filter(row=>slots?.some(([id,,kind])=>id===row.lineup_slot_id && kind==="starter")).map(row=>row.player_id));
  const concerns=snapshot.players.filter(player=>assigned.has(player.player_id) && injuryTone(player.injury_status));
  return <section className="card" aria-label="Saved roster context">
    <h2>Saved roster context</h2>
    {vacancies!==undefined ? <p>{vacancies} vacant starter slots / {tally("bench")} on bench / {tally("reserve")} on IR</p> :
      <p>Roster slot configuration is unavailable.</p>}
    {composition.size>0 && <ul className="team-position-summary" aria-label="Roster composition">{[...composition].sort(([a],[b])=>a-b).map(([position,count])=>
      <li key={position}>{positionName(position)} <b>{count}</b></li>)}</ul>}
    {concerns.length>0 && <><h3>Saved availability concerns</h3><ul className="team-injury-list">{concerns.map(player=><li key={player.player_id}>
      {player.display_name ?? `Player ${player.player_id}`} <InjuryBadge status={player.injury_status}/> {starters.has(player.player_id) && <small>Starter</small>}
    </li>)}</ul></>}
    <p className="home-freshness">Injury tags are from the saved snapshot. Check ESPN for current availability.</p>
  </section>;
}

export function WeeklyLineup({snapshot, teamId, compact=false, openTeam, enabled=true, showLineups=false}: {
  snapshot:SnapshotSummary; teamId:number; compact?:boolean; openTeam?:()=>void; enabled?:boolean; showLineups?:boolean;
}) {
  const lineup=useWeeklyLineup(snapshot,teamId,enabled);
  return <LineupFinding snapshot={snapshot} lineup={lineup} compact={compact} openTeam={openTeam} showLineups={showLineups}/>;
}

export function supportsCurrentLineup(snapshot:SnapshotSummary,periodId:number|undefined) {
  const week=snapshot.first_simulation_week,live=snapshot.live_scoring;
  const periods=snapshot.matchup_periods.filter(period=>period.scoring_weeks.includes(week));
  return periods.length===1 && periods[0].matchup_period_id===periodId &&
    (periods[0].phase==="postseason" ? live?.current_week_execution_available===true : periods[0].scoring_weeks.length===1) &&
    live?.current_scoring_period===week && live.supported_simulation_week===week &&
    live.next_fully_unplayed_period===week && !live.partial_week_simulation_required &&
    live.weeks?.some(row=>row.scoring_week===week && row.status==="unplayed")===true;
}

export function useWeeklyLineup(snapshot:SnapshotSummary,teamId:number,requested:boolean) {
  const [attempt,setAttempt]=useState(0);
  const [outcome, setOutcome] = useState<
    {key: string; result: WeeklyLineupDecision} | {key: string; error: string; blocked?:boolean}
  >();
  const {snapshot_id, canonical_sha256, first_simulation_week, retrieval_finished_at_utc} = snapshot;
  const periods = snapshot.matchup_periods.filter(period => period.scoring_weeks.includes(first_simulation_week));
  const periodId = periods.length === 1 ? periods[0].matchup_period_id : undefined;
  const key = JSON.stringify([snapshot_id, canonical_sha256, teamId, first_simulation_week, periodId, retrieval_finished_at_utc]);
  const current = requested && outcome?.key === key ? outcome : undefined;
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
          periodId === undefined || value.matchup_period_id !== periodId ||
          Date.parse(value.retrieval_finished_at_utc) !== Date.parse(retrieval_finished_at_utc)) {
        setOutcome({key, error: "Lineup guidance did not match the selected snapshot, week, matchup period and team."});
      } else setOutcome({key, result: value});
    }, reason => {
      if (!controller.signal.aborted) {
        setOutcome({key, error: reason instanceof Error ? reason.message : "Lineup guidance is unavailable.",
          blocked:reason instanceof ApiError && reason.code==="weekly_lineup_unavailable"});
      }
    });
    return () => controller.abort();
  }, [attempt, requested, snapshot_id, canonical_sha256, first_simulation_week, retrieval_finished_at_utc, teamId, periodId, key]);

  return {requested,result,error,blocked:current && "blocked" in current && current.blocked, retry:()=>{setOutcome(undefined);setAttempt(value=>value+1);}};
}

export function LineupFinding({snapshot,lineup,compact=false,openTeam,showLineups=false}:{
  snapshot:SnapshotSummary; lineup:ReturnType<typeof useWeeklyLineup>; compact?:boolean;openTeam?:()=>void;showLineups?:boolean;
}) {
  const {requested,retry,result,error,blocked}=lineup;
  const headingId = useId();
  const date = new Date(snapshot.retrieval_finished_at_utc);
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
  const affected = new Set([...(result?.saved_starters ?? []), ...(result?.saved_bench ?? [])].map(row => row.player_id));
  const earliestKickoff = (result?.player_context ?? []).reduce((earliest, row) => {
    const kickoff = row.kickoff_utc === null ? NaN : Date.parse(row.kickoff_utc);
    return affected.has(row.player_id) && Number.isFinite(kickoff) ? Math.min(earliest, kickoff) : earliest;
  }, Infinity);
  const [passedKickoff, setPassedKickoff] = useState<number>();
  useEffect(() => {
    if (!Number.isFinite(earliestKickoff)) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const checkKickoff = () => {
      clearTimeout(timer);
      const remaining = earliestKickoff - Date.now();
      if (remaining <= 0) setPassedKickoff(earliestKickoff);
      else timer = setTimeout(checkKickoff, Math.min(remaining, 2_147_483_647));
    };
    checkKickoff();
    document.addEventListener("visibilitychange", checkKickoff);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", checkKickoff);
    };
  }, [earliestKickoff]);
  const kickoffPassed = earliestKickoff === passedKickoff || earliestKickoff <= Date.now();
  const table = (title: string, rows: readonly WeeklyStarter[], points: number) =>
    <div className="table-wrap workspace-table"><table>
      <caption>{title} · {points.toFixed(2)} projected points</caption>
      <thead><tr><th scope="col">Slot</th><th scope="col">Player</th><th scope="col">Projected points</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.player_id}>
        <td>{slotName(row.lineup_slot_id)}</td>
        <th scope="row">{name(row.player_id)}</th><td>{row.projected_points.toFixed(2)}</td>
      </tr>)}</tbody>
    </table></div>;

  return <section className="card" aria-labelledby={headingId}>
    <h2 id={headingId} className={compact?"home-action-label":undefined}>
      {compact && (result?<CircleCheck aria-hidden="true"/>:error?<TriangleAlert aria-hidden="true"/>:<CircleHelp aria-hidden="true"/>)}
      Weekly lineup decision
    </h2>

    {!requested && <p>Lineup guidance uses the saved pregame week. It was not requested for this viewing period.</p>}
    {requested && !result && !error && <p role="status">Checking saved lineup and permissions…</p>}
    {error && <p role="status">{blocked?"Lineup guidance blocked.":"Lineup guidance unavailable."} {error} {!blocked && <button type="button" onClick={retry}>Retry lineup check</button>}</p>}
    {result && <>
      <p><strong>{gain <= -0.005 ? `Full legal lineup projects ${(-gain).toFixed(2)} fewer points than the saved assignments.` : gain >= 0.005 ? `Projected gain: ${gain.toFixed(2)} points.`
        : compact?"No projected gain from a lineup change.":"The projection shows no points gain from changing the saved lineup."}</strong></p>
      {!kickoffPassed && gain >= 0.005 && starts.length > 0 && <p>Projected starts: {starts.map(row => name(row.player_id)).join(", ")}.</p>}
      {!kickoffPassed && gain >= 0.005 && sits.length > 0 && <p>Projected sits: {sits.map(row => name(row.player_id)).join(", ")}.</p>}
      {!compact && reassignments.length > 0 && starts.length === 0 && sits.length === 0 && <p>The projected lineup uses the same starters.</p>}
      {!kickoffPassed && reassignments.length > 0 && <>
        <h3>Starter slot reassignments</h3>
        <ul>{reassignments.map(({row, from}) => <li key={row.player_id}>
          {name(row.player_id)} moves from {slotName(from)} to {slotName(row.lineup_slot_id)}.
        </li>)}</ul>
      </>}
      {kickoffPassed && <p>A saved kickoff has passed. This is a historical pregame comparison. Check current ESPN permissions before making changes.</p>}
      {compact && <p>Week {result.scoring_week} / Saved {result.saved_projected_points.toFixed(2)} pts / Legal optimal {result.optimized_projected_points.toFixed(2)} pts. Check current ESPN locks before acting.</p>}
      {(!compact || showLineups) && <details><summary>{gain>=0.005?"Legal lineup comparison and evidence":"Lineup evidence"}</summary>
        <p>Week {result.scoring_week} pregame. Check current locks in ESPN before acting.</p>
        {Number.isFinite(date.getTime()) && <p>Snapshot retrieved <time dateTime={date.toISOString()}>{snapshotTime.format(date)}</time></p>}
        {table("Saved starters", result.saved_starters, result.saved_projected_points)}
        {table("Legal projected lineup", result.projected_starters, result.optimized_projected_points)}
        {result.bench_alternatives && <section>
          <h3>Direct bench alternatives</h3>
          <p>Each comparison exchanges one saved starter and bench player. Other slots stay the same.</p>
          {result.bench_alternatives.length ? <div className="table-wrap workspace-table"><table>
            <caption>Projected points after one legal exchange</caption>
            <thead><tr><th scope="col">Starts</th><th scope="col">Sits</th><th scope="col">Slot</th>
              <th scope="col">Team points</th><th scope="col">Change</th></tr></thead>
            <tbody>{result.bench_alternatives.map(row => {
              const delta = row.projected_points - result.saved_projected_points;
              return <tr key={`${row.bench_player_id}:${row.starter_player_id}`}>
                <th scope="row">{name(row.bench_player_id)}</th><td>{name(row.starter_player_id)}</td>
                <td>{slotName(row.starter_slot_id)}</td><td>{row.projected_points.toFixed(2)}</td>
                <td>{delta >= 0.005 ? "+" : ""}{(Math.abs(delta) < 0.005 ? 0 : delta).toFixed(2)}</td>
              </tr>;
            })}</tbody>
          </table></div> : <p>No direct exchange is supported by the saved lineup and permissions.</p>}
        </section>}
      </details>}
    </>}
    {openTeam && <button id={compact?"home-roster":undefined} type="button" className="workspace-action" onClick={openTeam}>View team roster</button>}
  </section>;
}

export function ObservedTeam({ snapshot, team, lineup }: {
  snapshot: SnapshotSummary;
  team: SnapshotSummary["teams"][number];
  lineup?:WeeklyLineupDecision;
}) {
  const projections = new Map([...(lineup?.saved_starters ?? []), ...(lineup?.saved_bench ?? [])].map(row=>[row.player_id,row]));
  const context = new Map(lineup?.player_context?.map(row=>[row.player_id,row]));
  const roster = snapshot.roster_assignments.filter(assignment => assignment.team_id === team.team_id);
  const players = new Map(snapshot.players.map(player => [player.player_id, player]));
  const slots = new Map(snapshot.league_structure?.lineup_slot_capacities.map(
    ([id, , label]) => [id, label],
  ));
  return <section className="card team-observed-roster">
    <div className="card-head"><div>
      <h2>{team.display_name}</h2>
      <p>Record {team.wins}–{team.losses}–{team.ties} · Standing {team.standing ?? "Unavailable"} · {team.points_for.toFixed(1)} PF</p>
    </div></div>
    {(["Starters","Bench","IR","Other assignments"] as const).map(group=>{
        const groupForSlot = (id:number) => {
          const kind=slots.get(id)?.toLowerCase();
          return kind==="bench"?"Bench":kind==="reserve"?"IR":
            kind===undefined || kind==="other"?"Other assignments":"Starters";
        };
        const assigned=roster.filter(row=>group===groupForSlot(row.lineup_slot_id));
        const vacancies=group==="Other assignments" ? [] : (snapshot.league_structure?.lineup_slot_capacities ?? [])
          .flatMap(([id,capacity])=>group===groupForSlot(id) ? Array.from({
            length:Math.max(0,capacity-assigned.filter(row=>row.lineup_slot_id===id).length),
          },()=>({lineup_slot_id:id,player_id:null})) : []);
        const slotsToShow = [...assigned,...vacancies].sort((a,b)=>a.lineup_slot_id-b.lineup_slot_id);
        if (!slotsToShow.length && group==="Other assignments") return null;
        return <div key={group}>
          <h3 className="team-roster-section">{group} <small>{assigned.length}{group==="Starters" && lineup ? ` / ${lineup.saved_projected_points.toFixed(2)} projected pts` : ""}</small></h3>
          {slotsToShow.length ? <div className="table-wrap workspace-table"><table aria-label={group==="Starters"?"Snapshot roster":group}>
            <thead><tr><th scope="col">Slot</th><th scope="col">Player</th>
              <th scope="col">NFL opponent</th><th scope="col">Projection</th><th scope="col">Kickoff / lock</th>
            </tr></thead>
            <tbody>{slotsToShow.map(({player_id,lineup_slot_id},index)=>{
              if (player_id===null) return <tr key={`vacancy-${index}`}>
                <td>{lineupSlotName(lineup_slot_id,slots.get(lineup_slot_id))}</td><td colSpan={4}>Vacant in saved lineup</td>
              </tr>;
              const player=players.get(player_id);
              const game=context.get(player_id);
              const projection=projections.get(player_id);
              const verified=projection?.lineup_slot_id===lineup_slot_id;
              const kickoff=game?.kickoff_utc ? new Date(game.kickoff_utc) : undefined;
              const points=group==="IR" ? game?.reserve_projected_points : verified ? projection.projected_points : undefined;
              const opponent=game?.nfl_opponent ? [game.nfl_home==null?null:game.nfl_home?"vs":"@",game.nfl_opponent].filter(Boolean).join(" ") : undefined;
              return <tr key={player_id}><td>{lineupSlotName(lineup_slot_id,slots.get(lineup_slot_id))}</td>
                <th scope="row"><PlayerIdentity name={player?.display_name ?? `Player ${player_id}`}
                  nflTeam={game?.nfl_team ?? player?.nfl_team_abbreviation} position={player && positionName(player.default_position_id)}
                  injuryStatus={player?.injury_status ?? null}/></th>
                <td>{opponent ?? <UnavailableCell/>}</td>
                <td>{points==null ? <UnavailableCell/> : points.toFixed(2)}</td>
                <td>{kickoff && Number.isFinite(kickoff.getTime()) ? <time dateTime={kickoff.toISOString()}
                  title={fullKickoffTime.format(kickoff)} aria-label={fullKickoffTime.format(kickoff)}>{kickoffTime.format(kickoff)}</time> :
                  verified ? "Changeable when saved" : <UnavailableCell/>}</td></tr>;
            })}</tbody>
          </table></div> : <p>No saved assignments.</p>}
        </div>;
      })}
  </section>;
}

function UnavailableCell() {
  return <span title="Unavailable" aria-label="Unavailable">{"\u2014"}</span>;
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
