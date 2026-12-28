import {CurrentObservedAnalytics} from "./ObservedLeagueAnalytics";
import {useOutlookPerformance} from "./outlookPerformance";
import { WeeklyLineup } from "./TeamOverview";
import { SavedForecastSummary, formatProbability } from "./SavedForecast";
import {useSharedForecast} from "./useSharedForecast";
import {joinMatchupResults} from "./leagueMatchupEvidence";
import {ManagerSavedDecision} from "./ManagerSavedDecision";
import { currentMatchupPeriod } from "./LeagueOverviewContext";
import type { useManagerPerspective } from "./ManagerPerspective";
import type { BackgroundRunRecord, RecentLeagueResults, ProjectedBaselineResult, SnapshotSummary, TeamSummary } from "./types/api";

const points = new Intl.NumberFormat(undefined,{minimumFractionDigits:1,maximumFractionDigits:1});
const standing = (rank:number|null) => rank===null?"Unavailable":`#${rank}`;
const record = (team:TeamSummary) => `${team.wins}-${team.losses}-${team.ties}`;
const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function HomeDashboard({snapshot, projected, runs, runListStatus, openTransaction, openSavedAnalyses, profileUnavailable, earlierSource=false, openDecision, managerState, openTeam, openMatchups, openLeague, openArchive, openSavedForecast, diagnosticBuild, lastSuccessfulCheck, viewingPeriod,reconciled}: {
  snapshot: SnapshotSummary;
  projected?: ProjectedBaselineResult;
  runs: readonly BackgroundRunRecord[];
  runListStatus: "loading"|"loaded"|"unavailable";
  openTransaction: (runId:string)=>void;
  openSavedAnalyses: ()=>void;
  profileUnavailable: boolean;
  earlierSource?:boolean;
  openDecision?:(target:"waivers"|"opportunities"|"trades")=>void;
  managerState: ReturnType<typeof useManagerPerspective>;
  openTeam: () => void;
  openMatchups: () => void;
  openLeague: () => void;
  openArchive?: () => void;
  openSavedForecast: (runId: string) => void;
  diagnosticBuild?:string|null;
  lastSuccessfulCheck?: string;
  viewingPeriod?: number;
  reconciled: readonly RecentLeagueResults[];
}) {
  const state = managerState;
  const currentPeriod = currentMatchupPeriod(snapshot);
  const period = viewingPeriod===undefined ? currentPeriod :
    snapshot.matchup_periods.find(row=>row.matchup_period_id===viewingPeriod) ??
    reconciled.find(row=>row.matchup_period_id===viewingPeriod);
  const scoringWeek = snapshot.live_scoring?.current_scoring_period;
  const selectedWeek = period?.scoring_weeks[0];
  const context = period?.matchup_period_id===currentPeriod?.matchup_period_id && currentPeriod ? "Current" :
    selectedWeek!==undefined && scoringWeek!==undefined ? (selectedWeek<scoringWeek ? "Past" : "Upcoming") : "Selected";
  const currentView=viewingPeriod===undefined || context==="Current";
  const snapshotWeeks = currentPeriod?.scoring_weeks ?? (scoringWeek===undefined ? [] : [scoringWeek]);
  const savedSnapshot = snapshotWeeks.length ? `saved Week ${snapshotWeeks.join("/")} snapshot` : "saved snapshot";
  const team = state.team;
  const periodId=period?.matchup_period_id;
  const snapshotId=snapshot.snapshot_id;
  const scores=reconciled.find(row=>row.matchup_period_id===periodId && row.snapshot_id===snapshotId);
  const invalidPeriod=periodId!==undefined && joinMatchupResults(snapshot,reconciled).invalidPeriods.has(periodId);
  const schedule=invalidPeriod?[]:snapshot.matchups.filter(item=>item.matchup_period_id===periodId &&
    (item.entry_status==="scheduled" || item.entry_status==="bye"));
  const pairings=schedule.length ? schedule : (scores?.results ?? []).map(row=>({...row,entry_status:"reconciled"}));
  const matchups=period && team ? pairings.filter(item=>item.home_team_id===team.team_id || item.away_team_id===team.team_id) : [];
  const projectedMatchups = !earlierSource && currentView && period?.scoring_weeks.length===1 && projected?.status==="complete" &&
    projected.missing_projection_count===0 && projected.snapshot_id===snapshotId &&
    projected.canonical_sha256===snapshot.canonical_sha256 &&
    snapshot.live_scoring?.supported_simulation_week===scoringWeek &&
    snapshot.live_scoring?.next_fully_unplayed_period===scoringWeek
    ? projected.weeks.find(week=>week.scoring_week===scoringWeek)?.matchups : undefined;
  const checked = lastSuccessfulCheck ? new Date(lastSuccessfulCheck) : null;

  const lookup=useSharedForecast(snapshot);
  useOutlookPerformance("home",snapshot,lookup.loading||managerState.loading||runListStatus==="loading"?
    "loading":lookup.failed||managerState.error||runListStatus==="unavailable"?"unavailable":"ready",diagnosticBuild);
  const saved=lookup.forecast;
  const forecast=!earlierSource&&!lookup.failed&&saved?.snapshot.snapshot_id===snapshotId?saved:null;
  const title=forecast?.result.teams.find(row=>row.team_id===team?.team_id)?.championship;
  const titlePreliminary=title?.probability!=null && (!title.precision_reached || !forecast?.result.league_wide_precision_reached);

  const ranked=[...snapshot.teams].filter(row=>row.standing!==null)
    .sort((a,b)=>(a.standing ?? Infinity)-(b.standing ?? Infinity));
  const leaders=ranked.filter(row=>row.standing===1);
  const playoffSpots=snapshot.league_structure?.championship_qualifier_count;
  const cutoff=playoffSpots && playoffSpots<=6 && ranked.some(row=>row.standing===playoffSpots) &&
    ranked.filter(row=>row.standing===playoffSpots).length===1 &&
    ranked.some(row=>row.standing===playoffSpots+1) ? playoffSpots : undefined;
  const games=team?team.wins+team.losses+team.ties:0;
  const leadership=leaders.length===1 ? leaders[0].display_name :
    leaders.length ? `${leaders.length} teams tied at first` : "Unavailable";

  return <div className="surface workspace-page home-workspace">
    <section className="home-identity" aria-label="League season">
      <div>
        <p className="home-kicker">{snapshot.season} season{period ? ` / ${currentView?"Week":"Viewing week"} ${period.scoring_weeks.join("/")}` : ""}</p>
        <h1>{team?.display_name ?? snapshot.league_name ?? "Current league"}</h1>
        {team && <div className="home-identity-context">
          {state.perspective && <span>{state.perspective.display_name}</span>}
          <h2>{snapshot.league_name ?? "Current league"}</h2>
        </div>}
      </div>
      <div className="home-identity-source">
        <p className="home-freshness">{earlierSource?"Earlier saved source":"Selected saved source"} /
          {" "}{snapshotTime.format(new Date(snapshot.retrieval_finished_at_utc))}</p>
        {!profileUnavailable && <p className="home-freshness">Last successful ESPN check: {checked && Number.isFinite(checked.getTime())
          ? <time dateTime={checked.toISOString()}>{snapshotTime.format(checked)}</time>
          : "No verified check since service startup"}</p>}
        {profileUnavailable && <p className="home-freshness" role="status">ESPN connection unavailable. This snapshot has not been verified against the configured league.</p>}
      </div>
    </section>
    {period && !currentView && <p className="home-freshness">
      Matchup shows Week {period.scoring_weeks.join("/")}. Standings and points reflect the {savedSnapshot}.
      {" "}Championship outlook uses eligible saved forecast evidence for the latest saved source.
    </p>}
    {team ? <>
      <dl className="home-headline-metrics" role="region" aria-label="Headline metrics">
        <div><dt>Record</dt><dd>{record(team)}</dd><small>Regular season</small></div>
        <div><dt>Standing</dt><dd>{standing(team.standing)}</dd><small>Saved league standings</small></div>
        <div><dt>Points for</dt><dd>{points.format(team.points_for)}</dd><small>{games>0?`${points.format(team.points_for/games)} per recorded matchup`:"Observed season total"}</small></div>
        <div className={titlePreliminary?"home-title-preliminary":undefined}><dt>Title odds</dt>
          <dd>{lookup.loading?"Checking...":formatProbability(title?.probability ?? null)}</dd>
          <small>{title?.probability!=null
            ? titlePreliminary?"Preliminary retained estimate":"Retained model estimate"
            : lookup.failed?"Forecast lookup failed":"No estimate for this team"}</small>
        </div>
      </dl>
      <div className="home-decision-grid">
      <section className="home-summary home-featured-matchup" aria-labelledby="home-featured-title">
        <h2 id="home-featured-title">{context} matchup</h2>
        {period && matchups.length ? <>
          <p>Snapshot pairings / Scoring {period.scoring_weeks.length === 1 ? "week" : "weeks"} {period.scoring_weeks.join(", ")}</p>
          <ul className="home-pairings">{matchups.map(item => {
            if (item.entry_status === "bye") return <li key={item.matchup_id}>Bye</li>;
            const home = item.home_team_id === team.team_id;
            const opponentId = home ? item.away_team_id : item.home_team_id;
            const opponent = opponentId === null ? undefined : state.teams.get(opponentId);
            const score = scores?.snapshot_id===snapshotId && scores.matchup_period_id===periodId
              ? scores.results.find(row=>row.matchup_id===item.matchup_id &&
                row.home_team_id===item.home_team_id && row.away_team_id===item.away_team_id &&
                Number.isFinite(row.home_score) && Number.isFinite(row.away_score)) : undefined;
            const estimate=projectedMatchups?.find(row=>row.matchup_id===item.matchup_id &&
              row.home_team_id===item.home_team_id && row.away_team_id===item.away_team_id &&
              Number.isFinite(row.home_score) && Number.isFinite(row.away_score));
            const scorePair=score ? [home?score.home_score:score.away_score,home?score.away_score:score.home_score] :
              estimate ? [home?estimate.home_score:estimate.away_score,home?estimate.away_score:estimate.home_score] : null;
            return <li key={item.matchup_id}>
              <div className="home-pairing-teams">
                <MatchupTeam team={team} side={home?"Home":"Away"} pointsValue={scorePair?.[0]}/>
                <span className="home-versus">vs</span>
                <MatchupTeam team={opponent} side={home?"Away":"Home"} pointsValue={scorePair?.[1]}/>
              </div>
              <p className="home-freshness">{score?"Reconciled score":estimate?"Pregame projection":"Verified matchup score or projection unavailable"}</p>
            </li>;
          })}</ul>
        </> : <p>{invalidPeriod?"Verified matchup score or projection unavailable. Saved pairing evidence conflicts.":"No confirmed pairing for this team in the viewing period."}</p>}
        <button id="home-current-matchup" className="workspace-action" type="button" onClick={openMatchups}>View my matchups</button>
      </section>
      <section className="card home-action-center" aria-labelledby="home-actions-title">
        <h2 id="home-actions-title">Manager action center</h2>
        <WeeklyLineup key={`${snapshotId}:${snapshot.canonical_sha256}:${team.team_id}`}
          compact showLineups snapshot={snapshot} teamId={team.team_id} openTeam={openTeam} enabled={currentView&&!earlierSource}/>
        {openDecision && <div className="home-detail-links" aria-label="Roster decisions">
          <button type="button" onClick={()=>openDecision("waivers")}>Explore waivers and free agents</button>
          <button type="button" onClick={()=>openDecision("opportunities")}>Find a trade</button>
          <button type="button" onClick={()=>openDecision("trades")}>Build a transaction plan</button>
        </div>}
        <ManagerSavedDecision snapshot={snapshot} teamId={team.team_id} runs={runs} runListStatus={runListStatus}
          openTransaction={openTransaction} openSavedAnalyses={openSavedAnalyses} earlierSource={earlierSource}/>
      </section>
      </div>
    </> : <p>Select a manager to see their matchup, lineup and transaction evidence.</p>}
    <div className="home-outlook-grid">
      <SavedForecastSummary snapshot={snapshot} team={team} lookup={{...lookup,forecast}} heading="Championship outlook" compact openRun={openSavedForecast}/>
      {saved&&!forecast&&!lookup.failed&&<section className="card" aria-label="Historical forecast evidence">
        <h2>Historical forecast evidence</h2><p>Earlier snapshot forecast. Separate from this manager outlook.</p>
        <button type="button" onClick={()=>openSavedForecast(saved.run.run_id)}>Open earlier retained forecast</button>
      </section>}
      <section className="card" aria-label="League snapshot">
        <h2>League snapshot</h2>
        <p>League leader: <strong>{leadership}</strong></p>
        <div className="table-wrap"><table className="home-standing-preview" aria-label="Top six observed teams">
          <thead><tr><th scope="col">Rank</th><th scope="col">Team</th><th scope="col">Record</th><th scope="col">PF</th></tr></thead>
          <tbody>{ranked.slice(0,6).map(row=><tr key={row.team_id} className={row.team_id===team?.team_id?"home-standing-selected":undefined} data-cutoff={cutoff!==undefined && row.standing===cutoff || undefined}>
            <td>{standing(row.standing)}</td><th scope="row">{row.display_name}</th><td>{record(row)}</td><td>{points.format(row.points_for)}</td>
          </tr>)}</tbody>
        </table></div>
        {cutoff && <p className="home-freshness">{cutoff} championship playoff spots. The standings above are a snapshot.</p>}
        <button id="home-league-overview" className="workspace-action" type="button" onClick={openLeague}>View league overview</button>
        {openArchive && <button id="home-season-archive" className="workspace-action" type="button" onClick={openArchive}>Browse season archive</button>}
      </section>
    </div>
    <CurrentObservedAnalytics key={snapshot.snapshot_id+snapshot.canonical_sha256} snapshot={snapshot}/>
  </div>;
}

function MatchupTeam({team,side,pointsValue}:{team?:TeamSummary;side:string;pointsValue?:number}) {
  const initials=team?.display_name.trim().split(/\s+/).slice(0,2).map(word=>word[0]).join("").toUpperCase();
  return <div>
    <span>{side}</span>
    {initials && <span className="home-team-mark" aria-hidden="true">{initials}</span>}
    <strong>{team?.display_name ?? "Opponent unavailable"}</strong>
    {team && <small>{record(team)} / {standing(team.standing)}</small>}
    {pointsValue!==undefined && <b>{points.format(pointsValue)}</b>}
  </div>;
}
