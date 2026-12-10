import { Archive, SearchX } from "lucide-react";
import { useEffect, useState } from "react";
import { WeeklyLineup } from "./TeamOverview";
import { api } from "./lib/api";
import { SavedForecastSummary, formatProbability } from "./SavedForecast";
import {useSharedForecast} from "./useSharedForecast";
import { currentMatchupPeriod } from "./LeagueOverviewContext";
import type { useManagerPerspective } from "./ManagerPerspective";
import type { BackgroundRunRecord, RecentLeagueResults, ProjectedBaselineResult, SnapshotSummary, TeamSummary } from "./types/api";

const points = new Intl.NumberFormat(undefined,{minimumFractionDigits:1,maximumFractionDigits:1});
const standing = (rank:number|null) => rank===null?"Unavailable":`#${rank}`;
const record = (team:TeamSummary) => `${team.wins}-${team.losses}-${team.ties}`;
const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function HomeDashboard({snapshot, projected, runs, runListStatus, openTransaction, openSavedAnalyses, profileUnavailable, managerState, openTeam, openMatchups, openLeague, openSavedForecast, lastSuccessfulCheck, viewingPeriod}: {
  snapshot: SnapshotSummary;
  projected?: ProjectedBaselineResult;
  runs: readonly BackgroundRunRecord[];
  runListStatus: "loading"|"loaded"|"unavailable";
  openTransaction: (runId:string)=>void;
  openSavedAnalyses: ()=>void;
  profileUnavailable: boolean;
  managerState: ReturnType<typeof useManagerPerspective>;
  openTeam: () => void;
  openMatchups: () => void;
  openLeague: () => void;
  openSavedForecast: (runId: string) => void;
  lastSuccessfulCheck?: string;
  viewingPeriod?: number;
}) {
  const state = managerState;
  const currentPeriod = currentMatchupPeriod(snapshot);
  const period = viewingPeriod===undefined ? currentPeriod :
    snapshot.matchup_periods.find(row=>row.matchup_period_id===viewingPeriod);
  const scoringWeek = snapshot.live_scoring?.current_scoring_period;
  const selectedWeek = period?.scoring_weeks[0];
  const context = period?.matchup_period_id===currentPeriod?.matchup_period_id && currentPeriod ? "Current" :
    selectedWeek!==undefined && scoringWeek!==undefined ? (selectedWeek<scoringWeek ? "Past" : "Upcoming") : "Selected";
  const currentView=viewingPeriod===undefined || context==="Current";
  const team = state.team;
  const matchups = period && team ? snapshot.matchups.filter(item =>
    item.matchup_period_id === period.matchup_period_id &&
    (item.home_team_id === team.team_id || item.away_team_id === team.team_id),
  ) : [];

  const [scores,setScores] = useState<RecentLeagueResults>();
  const periodId = period?.matchup_period_id;
  const snapshotId = snapshot.snapshot_id;
  useEffect(()=>{
    if (periodId===undefined) return;
    const controller = new AbortController();
    void api.leagueResults(snapshotId,controller.signal).then(value=>{
      if (!controller.signal.aborted && Array.isArray(value)) setScores(value.find(item=>
        item.snapshot_id===snapshotId && item.matchup_period_id===periodId && Array.isArray(item.results)));
    },()=>{ /* The briefing already labels unavailable scores. */ });
    return ()=>controller.abort();
  },[periodId,snapshotId]);
  const analyses = runs.filter(run=>run.snapshot_id===snapshotId && run.run_type==="action_search" &&
    run.status==="completed" && run.result_available && run.action_search_context?.includes_acquisitions &&
    run.action_search_context.requesting_team_id===team?.team_id)
    .sort((a,b)=>(b.finished_at_utc??b.created_at_utc).localeCompare(a.finished_at_utc??a.created_at_utc)).slice(0,1);
  const projectedMatchups = currentView && period?.scoring_weeks.length===1 && projected?.status==="complete" &&
    projected.missing_projection_count===0 && projected.snapshot_id===snapshotId &&
    projected.canonical_sha256===snapshot.canonical_sha256 &&
    snapshot.live_scoring?.supported_simulation_week===scoringWeek &&
    snapshot.live_scoring?.next_fully_unplayed_period===scoringWeek
    ? projected.weeks.find(week=>week.scoring_week===scoringWeek)?.matchups : undefined;
  const checked = lastSuccessfulCheck ? new Date(lastSuccessfulCheck) : null;

  const lookup=useSharedForecast(snapshot);
  const forecast=lookup.forecast;
  const title=forecast?.result.teams.find(row=>row.team_id===team?.team_id)?.championship;
  const titlePreliminary=title?.probability!=null && (!title.precision_reached || !forecast?.result.league_wide_precision_reached);
  const titleEarlier=forecast && forecast.snapshot.snapshot_id!==snapshotId;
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
        {!profileUnavailable && <p className="home-freshness">Last successful ESPN check: {checked && Number.isFinite(checked.getTime())
          ? <time dateTime={checked.toISOString()}>{snapshotTime.format(checked)}</time>
          : "No verified check since service startup"}</p>}
        {profileUnavailable && <p className="home-freshness" role="status">ESPN connection unavailable. This snapshot has not been verified against the configured league.</p>}
      </div>
    </section>
    {team ? <>
      <dl className="home-headline-metrics" role="region" aria-label="Headline metrics">
        <div><dt>Record</dt><dd>{record(team)}</dd><small>Regular season</small></div>
        <div><dt>Standing</dt><dd>{standing(team.standing)}</dd><small>Saved league standings</small></div>
        <div><dt>Points for</dt><dd>{points.format(team.points_for)}</dd><small>{games>0?`${points.format(team.points_for/games)} per recorded matchup`:"Observed season total"}</small></div>
        <div className={titlePreliminary?"home-title-preliminary":undefined}><dt>Title odds</dt>
          <dd>{lookup.loading?"Checking...":formatProbability(title?.probability ?? null)}</dd>
          <small>{title?.probability!=null
            ? [titleEarlier?"Earlier snapshot":null,titlePreliminary?"Preliminary":null].filter(Boolean).join(" / ") || "Shared forecast"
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
        </> : <p>No confirmed pairing for this team in the viewing period.</p>}
        <button id="home-current-matchup" className="workspace-action" type="button" onClick={openMatchups}>View my matchups</button>
      </section>
      <section className="card home-action-center" aria-labelledby="home-actions-title">
        <h2 id="home-actions-title">Manager action center</h2>
        <WeeklyLineup key={`${snapshotId}:${snapshot.canonical_sha256}:${team.team_id}`}
          compact snapshot={snapshot} teamId={team.team_id} openTeam={openTeam} enabled={currentView}/>
        <section aria-labelledby="home-transactions-title">
          <h3 id="home-transactions-title" className="home-action-label">{analyses.length ? <Archive aria-hidden="true"/> : <SearchX aria-hidden="true"/>} Saved transaction evidence</h3>
          {runListStatus!=="loaded" ? <p>{runListStatus==="loading"?"Checking saved analyses...":"Saved analyses are unavailable."}</p> :
            analyses.length ? <><p>Review the saved analysis and its uncertainty.</p>
              <ul>{analyses.map(run=><li key={run.run_id}>
                <button type="button" className="workspace-action" onClick={()=>openTransaction(run.run_id)}>
                  Open acquisition analysis {run.run_id.slice(0,8)}
                </button>
              </li>)}</ul></> : <p>No saved acquisition analysis for this team and snapshot.</p>}
          <button type="button" className="workspace-action" onClick={openSavedAnalyses}>Browse saved analyses</button>
        </section>
      </section>
      </div>
    </> : <p>Select a manager to see their matchup, lineup and transaction evidence.</p>}
    <div className="home-outlook-grid">
      <SavedForecastSummary snapshot={snapshot} team={team} lookup={lookup} heading="Championship outlook" compact openRun={openSavedForecast}/>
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
      </section>
    </div>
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
