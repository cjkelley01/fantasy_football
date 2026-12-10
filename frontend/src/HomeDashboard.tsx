import { useEffect, useState } from "react";
import { WeeklyLineup } from "./TeamOverview";
import { api } from "./lib/api";
import { SavedForecast } from "./SavedForecast";
import { currentMatchupPeriod } from "./LeagueOverviewContext";
import type { useManagerPerspective } from "./ManagerPerspective";
import type { BackgroundRunRecord, RecentLeagueResults, ProjectedBaselineResult, SnapshotSummary } from "./types/api";

const snapshotTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function HomeDashboard({snapshot, projected, runs, runListStatus, openTransaction, openSavedAnalyses, profileUnavailable, managerState, openTeam, openMatchups, openLeague, openPlayoffRace, openSavedForecast, lastSuccessfulCheck}: {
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
  openPlayoffRace: () => void;
  openSavedForecast: (runId: string) => void;
  lastSuccessfulCheck?: string;
}) {
  const state = managerState;
  const period = currentMatchupPeriod(snapshot);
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
    .sort((a,b)=>(b.finished_at_utc??b.created_at_utc).localeCompare(a.finished_at_utc??a.created_at_utc)).slice(0,3);
  const scoringWeek = snapshot.live_scoring?.current_scoring_period;
  const projectedMatchups = period?.scoring_weeks.length===1 && projected?.status==="complete" &&
    projected.missing_projection_count===0 && projected.snapshot_id===snapshotId &&
    projected.canonical_sha256===snapshot.canonical_sha256 &&
    snapshot.live_scoring?.supported_simulation_week===scoringWeek &&
    snapshot.live_scoring?.next_fully_unplayed_period===scoringWeek
    ? projected.weeks.find(week=>week.scoring_week===scoringWeek)?.matchups : undefined;
  const freshness = new Date(snapshot.retrieval_finished_at_utc);
  const checked = lastSuccessfulCheck ? new Date(lastSuccessfulCheck) : null;

  return <div className="surface workspace-page product-home">
    <section className="home-season-lead" aria-label="League season">
      <div className="home-edition">
        <p className="home-kicker">{snapshot.season} season{scoringWeek!=null && ` / Week ${scoringWeek}`}</p>
        <h1>{snapshot.league_name ?? "Current league"}</h1>
        {Number.isFinite(freshness.getTime()) && <p className="home-freshness">
          Snapshot retrieved <time dateTime={freshness.toISOString()}>{snapshotTime.format(freshness)}</time>
        </p>}
        {!profileUnavailable && <p className="home-freshness">Last successful ESPN check: {checked && Number.isFinite(checked.getTime())
          ? <time dateTime={checked.toISOString()}>{snapshotTime.format(checked)}</time>
          : "No verified check since service startup"}</p>}
        {profileUnavailable && <p className="home-freshness" role="status">ESPN connection unavailable. This snapshot has not been verified against the configured league.</p>}
      </div>
    </section>
    {team && <details className="home-personal" open>
      <summary>Your team / {team.display_name}</summary>
      <div className="home-briefing">
      <section className="home-summary">
        <h2>{team.display_name}</h2>
        <p>{state.perspective?.display_name}</p>
        <dl>
          <div><dt>Record</dt><dd>{team.wins}–{team.losses}–{team.ties}</dd></div>
          <div><dt>Standing</dt><dd>{team.standing ?? "Unavailable"}</dd></div>
          <div><dt>Points for</dt><dd>{team.points_for.toFixed(1)}</dd></div>
        </dl>
        <button id="home-roster" className="workspace-action" type="button" onClick={openTeam}>View team roster</button>
      </section>
      <section className="home-summary">
        <h2>Current matchup</h2>
        {period && matchups.length ? <>
          <p>Snapshot pairings / Scoring {period.scoring_weeks.length === 1 ? "week" : "weeks"} {period.scoring_weeks.join(", ")}</p>
          <ul>{matchups.map(item => {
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
            return <li key={item.matchup_id}>
              {opponent ? `${home ? "Home vs." : "Away at"} ${opponent.display_name}` : "Opponent unavailable"}
              {score ? <span> / Reconciled score {home?score.home_score:score.away_score}–{home?score.away_score:score.home_score}</span> :
                estimate ? <span> / Pregame projection {(home?estimate.home_score:estimate.away_score).toFixed(1)}–{(home?estimate.away_score:estimate.home_score).toFixed(1)}</span> :
                <small className="bracket-context"> / Verified matchup score or projection unavailable</small>}
            </li>;
          })}</ul>
        </> : <p>No confirmed pairing for this team in the current scoring period.</p>}
        <button id="home-current-matchup" className="workspace-action" type="button" onClick={openMatchups}>View my matchups</button>
      </section>
      </div>
    </details>}
    {!team && <p>Select a manager to see their matchup, lineup and transaction evidence.</p>}
    {team && <div className="home-briefing home-weekly-decisions">
      <WeeklyLineup key={`${snapshotId}:${snapshot.canonical_sha256}:${team.team_id}`}
        compact snapshot={snapshot} teamId={team.team_id} openTeam={openTeam}/>
      <section className="card" aria-labelledby="home-transactions-title">
        <h2 id="home-transactions-title">Saved transaction evidence</h2>
        {runListStatus!=="loaded" ? <p>{runListStatus==="loading"?"Checking saved analyses?":"Saved analyses are unavailable."}</p> :
          analyses.length ? <><p>Acquisition analyses for this team and snapshot. Check coverage and uncertainty before acting.</p>
            <ul>{analyses.map(run=><li key={run.run_id}>
              <button type="button" className="workspace-action" onClick={()=>openTransaction(run.run_id)}>
                Open acquisition analysis {run.run_id.slice(0,8)}
              </button>
              <p>Saved {snapshotTime.format(new Date(run.finished_at_utc??run.created_at_utc))}</p>
            </li>)}</ul></> : <p>No saved acquisition analysis matches this team and snapshot.</p>}
        <button type="button" className="workspace-action" onClick={openSavedAnalyses}>Browse saved analyses</button>
      </section>
    </div>}
    <SavedForecast snapshot={snapshot} team={team} openRun={openSavedForecast}/>
    <section className="home-detail-links" aria-label="League details">
      <button id="home-league-overview" className="workspace-action" type="button" onClick={openLeague}>View league overview</button>
      <button id="home-playoff-race" className="workspace-action" type="button" onClick={openPlayoffRace}>View playoff race</button>
    </section>
  </div>;
}
