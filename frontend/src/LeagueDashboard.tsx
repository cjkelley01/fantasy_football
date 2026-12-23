import {useOutlookPerformance} from "./outlookPerformance";
import {comparableRecentWindow,isRemainingPeriod,reconciledPeriods} from "./leagueMatchupEvidence";
import {useState} from "react";
import {Activity, BarChart3, GitCompare, Trophy} from "lucide-react";
import {LeagueWeeklyOutlook} from "./LeagueWeeklyOutlook";
import {CurrentMatchups, ObservedScoresTable, PreviousChampionship} from "./LeagueOverviewContext";
import {MatchupScoreChart} from "./MatchupScoreChart";
import {formatProbability} from "./SavedForecast";
import {useSharedForecast} from "./useSharedForecast";
import {positionName} from "./SimulationCenter";
import type {RecentLeagueResults, SnapshotSummary, TeamSummary} from "./types/api";

const points = new Intl.NumberFormat(undefined,{maximumFractionDigits:2});
const date = new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"});
const tabs = ["Standings","Power Rankings","Team Comparison","League Activity"] as const;
const format = (value:number|undefined) => value===undefined ? "Unavailable" : points.format(value);
const record = (team:TeamSummary) => [team.wins,team.losses,team.ties].join("-");
const periodLabel = (weeks:readonly number[]) => `${weeks.length===1?"Week":"Weeks"} ${weeks.join("/")}`;
type Props = {
  snapshot:SnapshotSummary; managerId?:number; periods?:readonly RecentLeagueResults[]|null; invalidPeriods?:ReadonlySet<number>;
  diagnosticBuild?:string|null; earlierSource?:boolean; managerTeams?:ReadonlySet<number>; openManager?:(team:number)=>void;
  openArchive:(year:number)=>void; openForecast:(run:string)=>void; openPlayoffRace:()=>void;
};

function observed(snapshot:SnapshotSummary, periods:readonly RecentLeagueResults[]) {
  const teams = new Map(snapshot.teams.map(team=>[team.team_id,team.display_name]));
  const verified=reconciledPeriods(snapshot,periods);
  const ordered=verified ?? [];
  const rowsFor=(id:number)=>ordered.flatMap(period=>period.results.flatMap(match=>{
    const home=match.home_team_id===id;
    if (!home && match.away_team_id!==id) return [];
    const opponentId=home?match.away_team_id:match.home_team_id;
    return [{
      period:period.matchup_period_id,weeks:period.scoring_weeks,opponentId,
      opponent:teams.get(opponentId) ?? "Unavailable",points:home?match.home_score:match.away_score,
      against:home?match.away_score:match.home_score,
      outcome:(match.winner==="TIE"?"T":(match.winner==="HOME")===home?"W":"L") as "W"|"L"|"T",
    }];
  }));
  return {ordered,rowsFor,invalid:verified===null};
}

const sum=(values:readonly number[])=>values.reduce((total,value)=>total+value,0);

export function LeagueDashboard({snapshot,managerId,periods,invalidPeriods,openArchive,openForecast,openPlayoffRace,earlierSource=false,managerTeams,openManager,diagnosticBuild}:Props) {
  const [tab,setTab]=useState<typeof tabs[number]>(()=>
    globalThis.history.state?.warRoomFocus==="home-previous-championship"?"League Activity":"Standings");
  const [ranking,setRanking]=useState<"season"|"recent">("season");
  const [sort,setSort]=useState<"official"|"scoring">("official");
  const [left,setLeft]=useState<number>();
  const [right,setRight]=useState<number>();
  const lookup=useSharedForecast(snapshot);
  useOutlookPerformance("league_overview",snapshot,lookup.loading||periods===undefined?
    "loading":lookup.failed||periods===null?"unavailable":"ready",diagnosticBuild);
  const forecast=!earlierSource && !lookup.failed && lookup.forecast?.snapshot.snapshot_id===snapshot.snapshot_id ? lookup.forecast : null;
  const manager=snapshot.teams.find(team=>team.team_id===managerId);
  const teams=[...snapshot.teams].sort((a,b)=>
    (a.standing ?? Infinity)-(b.standing ?? Infinity) || a.display_name.localeCompare(b.display_name) || a.team_id-b.team_id);
  const {ordered,rowsFor,invalid:invalidRows}=observed(snapshot,periods ?? []);
  const invalid=periods===null || invalidRows;
  const rowIndex=new Map(teams.map(team=>[team.team_id,rowsFor(team.team_id)]));
  const window=comparableRecentWindow(snapshot,ordered);
  const recent=new Map(teams.flatMap(team=>{
    const rows=rowIndex.get(team.team_id)!.filter(row=>window.some(period=>period.matchup_period_id===row.period));
    if(!window.length || rows.length!==window.length || new Set(rows.map(row=>row.period)).size!==window.length)return [];
    return [[team.team_id,{pf:sum(rows.map(row=>row.points)),pa:sum(rows.map(row=>row.against))}] as const];
  }));
  const complete=(team:TeamSummary)=>{
    const rows=rowIndex.get(team.team_id)!;
    return rows.length>0 && rows.filter(row=>row.outcome==="W").length===team.wins &&
      rows.filter(row=>row.outcome==="L").length===team.losses && rows.filter(row=>row.outcome==="T").length===team.ties;
  };
  const byPoints=[...teams].sort((a,b)=>b.points_for-a.points_for || a.display_name.localeCompare(b.display_name));
  const leaders=byPoints.filter(team=>team.points_for===byPoints[0]?.points_for);
  const first=teams.filter(team=>team.standing===1);
  const cutoff=snapshot.league_structure?.championship_qualifier_count;
  const boundary=cutoff!=null && teams.filter(team=>team.standing===cutoff).length===1 &&
    teams.filter(team=>team.standing!=null && team.standing<=cutoff).length===cutoff &&
    teams.some(team=>team.standing===cutoff+1) ? cutoff : undefined;
  const firstTeam=teams.find(team=>team.team_id===left) ?? manager ?? teams[0];
  const secondTeam=teams.find(team=>team.team_id===right && team.team_id!==firstTeam?.team_id) ??
    teams.find(team=>team.team_id!==firstTeam?.team_id);
  const hasRejectedPeriods=Boolean(invalidPeriods?.size);
  const recentScope=invalid?"Recent form unavailable: matchup-period evidence is inconsistent." : !periods?"Checking reconciled results..." : window.length ?
    `${window.length} comparable completed periods: ${window.map(p=>periodLabel(p.scoring_weeks)).join(", ")}.` +
    (ordered.some(p=>p.scoring_weeks.length!==window[0].scoring_weeks.length) ? " Periods of a different length are excluded." : "") :
    ordered.length?"Recent form unavailable: completed matchup periods are missing from the comparison window.":"No comparable completed regular-season periods are available.";
  function streak(team:TeamSummary) {
    if(!complete(team))return "Unavailable";
    const rows=rowIndex.get(team.team_id)!;
    const last=rows.at(-1)!;
    let count=0;
    for(let i=rows.length-1;i>=0 && rows[i].outcome===last.outcome;i--)count++;
    return `${last.outcome}${count}`;
  }
  function comparison(team:TeamSummary,opponent:TeamSummary) {
    const headToHead=rowIndex.get(team.team_id)!.filter(row=>row.opponentId===opponent.team_id);
    const composition=new Map<number,number>();
    const players=new Map(snapshot.players.map(player=>[player.player_id,player]));
    for(const row of snapshot.roster_assignments){
      if(row.team_id!==team.team_id)continue;
      const player=players.get(row.player_id);
      if(player)composition.set(player.default_position_id,(composition.get(player.default_position_id) ?? 0)+1);
    }
    const upcoming=snapshot.matchups.filter(match=> match.entry_status==="scheduled" && match.home_team_id!=null &&
      match.away_team_id!=null && (match.home_team_id===team.team_id || match.away_team_id===team.team_id))
      .flatMap(match=>{
        const period=snapshot.matchup_periods.find(row=>row.matchup_period_id===match.matchup_period_id);
        const other=teams.find(row=>row.team_id===(match.home_team_id===team.team_id?match.away_team_id:match.home_team_id));
        return period && other && !invalidPeriods?.has(period.matchup_period_id) && isRemainingPeriod(snapshot,period.scoring_weeks) ?
          [{id:match.matchup_id,weeks:period.scoring_weeks,name:other.display_name}] : [];
      }).sort((a,b)=>a.weeks[0]-b.weeks[0]);
    return <article className="card"><h3>{team.display_name}</h3>
      <dl className="league-comparison-facts">
        <div><dt>Official record</dt><dd>{record(team)}</dd></div>
        <div><dt>Season points for</dt><dd>{format(team.points_for)}</dd></div>
        <div><dt>Recent points for / against</dt><dd>{recent.has(team.team_id)?`${format(recent.get(team.team_id)?.pf)} / ${format(recent.get(team.team_id)?.pa)}`:"Unavailable"}</dd></div>
        <div><dt>Reconciled head-to-head W-L-T</dt><dd>{headToHead.length ?
          ["W","L","T"].map(result=>headToHead.filter(row=>row.outcome===result).length).join("-") : "Unavailable"}</dd></div>
      </dl>
      {headToHead.length>0 && <p className="home-freshness">Head-to-head coverage: {headToHead.map(row=>periodLabel(row.weeks)).join(", ")}</p>}
      <h4>Saved roster composition</h4>
      {composition.size?<ul className="team-position-summary">{[...composition].sort(([a],[b])=>a-b).map(([id,count])=><li key={id}>{positionName(id)} <b>{count}</b></li>)}</ul>:<p>Unavailable</p>}
      <h4>Next confirmed pairings at the saved snapshot</h4>
      {upcoming.length?<ul>{upcoming.slice(0,3).map(match=><li key={match.id}>{periodLabel(match.weeks)} · {match.name}</li>)}</ul>:<p>No remaining pairing verified.</p>}
    </article>;
  }
  const displayed=sort==="official"?teams:byPoints;
  const ranked=ranking==="season" ? byPoints : [...teams].sort((a,b)=>
    (recent.get(b.team_id)?.pf ?? -Infinity)-(recent.get(a.team_id)?.pf ?? -Infinity) || a.display_name.localeCompare(b.display_name));
  const trendTeam=firstTeam;
  const trendRows=trendTeam?rowIndex.get(trendTeam.team_id)!:[];
  let cumulative=0;
  return <div className="league-dashboard">
    {hasRejectedPeriods && <p role="status">Some results could not be verified against the saved schedule.</p>}
    <header className="league-dashboard-heading">
      <div><h2>{snapshot.league_name ?? "Saved league"}</h2><p>{snapshot.season} season · {teams.length} teams{manager && ` · Your team: ${manager.display_name}`}</p></div>
      <p className="home-freshness">Snapshot retrieved {date.format(new Date(snapshot.retrieval_finished_at_utc))}</p>
    </header>
    <dl className="home-headline-metrics league-metrics">
      <div><dt>League leader</dt><dd>{first.map(team=>team.display_name).join(" / ") || "Unavailable"}</dd><small>Official standings</small></div>
      <div><dt>Scoring leader</dt><dd>{leaders.map(team=>team.display_name).join(" / ") || "Unavailable"}</dd><small>{leaders.length ? `${format(leaders[0].points_for)} points for` : "Saved season totals"}</small></div>
      <div><dt>Your standing</dt><dd>{manager?.standing==null?"Unavailable":`#${manager.standing}`}</dd><small>{manager?record(manager):"Select a manager"}</small></div>
      <div><dt>Championship field</dt><dd>{cutoff ?? "Unavailable"}</dd><small>Imported league rules</small></div>
    </dl>
    <nav className="transaction-views" aria-label="League Overview views">{tabs.map((name,index)=>{
      const Icon=[Trophy,BarChart3,GitCompare,Activity][index];
      return <button key={name} type="button" aria-current={tab===name?"page":undefined} onClick={()=>setTab(name)}><Icon aria-hidden="true"/>{name}</button>;
    })}</nav>
    {tab==="Standings" && <LeagueWeeklyOutlook snapshot={snapshot} results={periods??[]} earlier={earlierSource}
      managerTeams={managerTeams} openManager={openManager}/>}
    {tab==="Standings" && <div className="league-dashboard-grid">
      <section className="card" aria-label="Current league standings">
        <header className="league-card-heading"><h3>Current league standings</h3>
          <label>Sort by <select value={sort} onChange={event=>setSort(event.target.value==="scoring"?"scoring":"official")}>
            <option value="official">Official rank</option><option value="scoring">Points for</option>
          </select></label>
        </header>
        <div className="table-wrap workspace-table" role="region" aria-label="Standings table" tabIndex={0}><table>
          <thead><tr><th scope="col" aria-sort={sort==="official"?"ascending":undefined}>Rank</th><th scope="col">Team</th><th scope="col">W-L-T</th><th scope="col" aria-sort={sort==="scoring"?"descending":undefined}>PF</th><th scope="col">PA</th><th scope="col">Streak</th><th scope="col">Playoffs</th></tr></thead>
          <tbody>{displayed.map(team=>{
            const estimate=forecast?.result.teams.find(row=>row.team_id===team.team_id)?.playoff_qualification;
            return <tr key={team.team_id} data-manager={team.team_id===managerId || undefined}
              data-cutoff={sort==="official" && boundary!==undefined && team.standing===boundary || undefined}>
              <td>{team.standing ?? "—"}</td><th scope="row"><button type="button" className="league-team-link" aria-label={`Compare ${team.display_name}`}
                onClick={()=>{setLeft(team.team_id);setTab("Team Comparison");}}>{team.display_name}</button>
                {team.team_id===managerId && <small> Your team</small>}</th>
              <td>{record(team)}</td><td>{format(team.points_for)}</td>
              <td>{format(complete(team)?sum(rowIndex.get(team.team_id)!.map(row=>row.against)):undefined)}</td>
              <td>{streak(team)}</td><td>{estimate?.probability==null?"Unavailable":formatProbability(estimate.probability)}
                {estimate?.probability!=null && (!estimate.precision_reached || !forecast?.result.league_wide_precision_reached) && <small className="race-preliminary"> Preliminary</small>}</td>
            </tr>;
          })}</tbody>
        </table></div>
        {sort==="official" && (boundary!==undefined ? <p className="home-freshness">Line after #{boundary} marks the championship field in this ordering.</p> :
          <p className="home-freshness">Championship cutoff unavailable in this ordering.</p>)}
        {forecast&&<p className="home-freshness">Playoff column uses the retained {forecast.result.provenance.model_id} model.
          Precision and predictive validation are separate.</p>}
        <details><summary>Standings and forecast evidence</summary>
          <p>Rank, record and points for come from the active snapshot. Points against and streak require a reconciled record matching the saved standings. A bye cutoff requires verified bye rules and an unambiguous boundary.</p>
          {forecast ? <><p>Retained model: {forecast.result.provenance.model_id}. Predictive calibration is unverified.</p>
            <button type="button" className="workspace-action" onClick={()=>openForecast(forecast.run.run_id)}>Open exact playoff forecast</button></> :
            <p>{lookup.loading?"Checking saved forecast.":lookup.failed?"Forecast lookup unavailable.":lookup.forecast?"Earlier forecast available in Playoff Race.":"No eligible active-snapshot forecast available."}</p>}
        </details>
      </section>
      <aside className="league-dashboard-aside">
        <section className="card"><h3>Scoring leaders</h3><p className="home-freshness">Saved season points for</p>
          <ol className="league-leaders">{byPoints.filter((team,i)=>i<5 || team.points_for===byPoints[4]?.points_for).map(team=>
            <li key={team.team_id}><span>{team.display_name}</span><b>{format(team.points_for)}</b></li>)}</ol>
        </section>
        <section className="card"><h3>Recent form</h3><p>{recentScope}</p>
          <button type="button" className="workspace-action" onClick={()=>{setRanking("recent");setTab("Power Rankings");}}>Compare recent scoring</button>
        </section>
      </aside>
    </div>}
    {tab==="Power Rankings" && <section className="card" aria-label="Observed scoring rankings">
      <h3>Observed scoring rankings</h3>
      <div className="transaction-views" role="group" aria-label="Ranking window">
        <button type="button" aria-pressed={ranking==="season"} onClick={()=>setRanking("season")}>Season performance</button>
        <button type="button" aria-pressed={ranking==="recent"} onClick={()=>setRanking("recent")}>Recent form</button>
      </div>
      <p>{ranking==="season"?"Observed points for, highest first. Official standings remain in Standings.":recentScope}</p>
      <div className="table-wrap workspace-table" role="region" aria-label="Scoring ranking table" tabIndex={0}><table>
        <thead><tr><th scope="col">Team</th><th scope="col">Points for</th>{ranking==="recent" && <><th scope="col">Points against</th><th scope="col">Margin</th></>}</tr></thead>
        <tbody>{ranked.map(team=>{
          const stats=recent.get(team.team_id);
          return <tr key={team.team_id} data-manager={team.team_id===managerId || undefined}><th scope="row">{team.display_name}</th>
            <td>{format(ranking==="season"?team.points_for:stats?.pf)}</td>{ranking==="recent" && <><td>{format(stats?.pa)}</td><td>{format(stats?stats.pf-stats.pa:undefined)}</td></>}</tr>;
        })}</tbody>
      </table></div>
      <p><button type="button" className="workspace-action" onClick={openPlayoffRace}>View postseason outlook</button></p>
      <details><summary>Forward-looking strength and methodology</summary>
        <p>These rankings describe observed scoring. Roster-strength and composite rankings require an approved methodology.</p>
        <p>All-play requires a verified comparable score population and tie rules. Schedule luck needs approved win equivalents and a matching observed baseline. Schedule swaps additionally require self-matchup and reciprocal rules.</p>
      </details>
    </section>}
    {tab==="Team Comparison" && <section aria-label="Team comparison">
      <div className="card"><header className="league-card-heading"><h3>Compare two teams</h3><p>{recentScope}</p></header>
        <div className="league-comparison-selects">{([[firstTeam,secondTeam,setLeft],[secondTeam,firstTeam,setRight]] as const).map(([team,other,set],index)=>
          <label key={index}>Team {index+1} <select aria-label={`Team ${index+1}`} value={team?.team_id ?? ""} onChange={event=>set(Number(event.target.value))}>
            {teams.filter(row=>row.team_id!==other?.team_id).map(row=><option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}
          </select></label>)}</div>
      </div>
      {firstTeam && secondTeam ? <div className="league-comparison-grid">{comparison(firstTeam,secondTeam)}{comparison(secondTeam,firstTeam)}</div> : <p>At least two teams are needed for comparison.</p>}
      <section className="card" aria-label="Observed scoring history">
        <h3>{trendTeam?.display_name ?? "Team"} scoring history</h3>
        {trendRows.length ? <>
          <p>Reconciled regular-season results. Multiweek totals retain their original matchup periods.</p>
          <MatchupScoreChart key={trendTeam?.team_id} scores={trendRows}/>
          <details><summary>Cumulative observed points</summary><ol>{trendRows.map(row=>{
            cumulative+=row.points;
            return <li key={row.period}>{periodLabel(row.weeks)} · {format(cumulative)} points</li>;
          })}</ol></details>
        </> : <p>No reconciled scoring history is available for this team.</p>}
        <p className="home-freshness">Historical rank points require a verified standings sequence.</p>
      </section>
    </section>}
    {tab==="League Activity" && <div className="league-dashboard-grid">
      <section className="card" aria-label="Reconciled league activity">
        <h3>Completed results</h3>
        {ordered.length ? [...ordered].reverse().map((period,index)=><details key={period.matchup_period_id} open={index===0 || undefined}>
          <summary>{periodLabel(period.scoring_weeks)} · {period.results.length} reconciled results</summary>
          <ObservedScoresTable snapshot={snapshot} result={period} label={`${periodLabel(period.scoring_weeks)} results`}/>
        </details>) : <p>{periods?"No reconciled activity is available.":"Checking reconciled results..."}</p>}
      </section>
      <aside className="league-dashboard-aside">
        <section className="card"><h3>Verified scoring and streaks</h3>
          {leaders.length>0 && <p>Scoring lead: {leaders.map(team=>team.display_name).join(" / ")} · {format(leaders[0].points_for)} PF</p>}
          {teams.some(complete) ? <ul className="league-leaders">{teams.filter(complete).map(team=><li key={team.team_id}><span>{team.display_name}</span><b>{streak(team)}</b></li>)}</ul> :
            <p>Streaks are unavailable without reconciled results matching the saved record.</p>}
        </section>
        <CurrentMatchups snapshot={snapshot}/>
        <PreviousChampionship leagueId={snapshot.league_id} season={snapshot.season} openArchive={openArchive}/>
      </aside>
    </div>}
  </div>;
}
