import {useState} from "react";
import {currentMatchupPeriod} from "./LeagueOverviewContext";
import {joinMatchupResults} from "./leagueMatchupEvidence";
import {pairings} from "./LeagueMatchups";
import {LineupFinding,supportsCurrentLineup,useWeeklyLineup} from "./TeamOverview";
import type {RecentLeagueResults,SnapshotSummary} from "./types/api";

export function LeagueWeeklyOutlook({snapshot,results,openManager,managerTeams,earlier}:{
  snapshot:SnapshotSummary;results:readonly RecentLeagueResults[];earlier:boolean;
  openManager?:(id:number)=>void;managerTeams?:ReadonlySet<number>;
}){
  const [selected,setSelected]=useState<number>();
  const period=currentMatchupPeriod(snapshot);
  const evidence=joinMatchupResults(snapshot,results);
  const rows=period?pairings(snapshot,period.matchup_period_id,period.scoring_weeks,
    evidence.scoresByPeriod.get(period.matchup_period_id)??[],
    evidence.invalidPeriods.has(period.matchup_period_id)):[];
  const confirmed=rows.filter(row=>row.status!=="Pairing evidence unavailable");
  const matchup=confirmed.find(row=>row.id===selected && row.status==="Scheduled");
  const canCheck=!earlier&&supportsCurrentLineup(snapshot,period?.matchup_period_id);
  const home=useWeeklyLineup(snapshot,matchup?.home??-1,Boolean(canCheck&&matchup?.home!=null));
  const away=useWeeklyLineup(snapshot,matchup?.away??-1,Boolean(canCheck&&matchup?.away!=null));
  const teams=new Map(snapshot.teams.map(team=>[team.team_id,team.display_name]));
  const represented=new Set(confirmed.flatMap(row=>[row.home,row.away]));
  const links=(id:number|null)=>id==null?null:
    openManager&&managerTeams?.has(id)?<button type="button" className="workspace-action" onClick={()=>openManager(id)}>
      {teams.get(id)} outlook
    </button>:teams.get(id)??"Unknown team";
  return <section className="card" aria-labelledby="league-weekly-outlook-heading">
    <h2 id="league-weekly-outlook-heading">Weekly league outlook</h2>
    {period?<p>Week {period.scoring_weeks.join("/")} / {period.phase==="postseason"?"Postseason":"Regular season"}</p>:
      <p>The current matchup period is unavailable in this saved source.</p>}
    {earlier&&<p>Earlier saved source. Current lineup checks are unavailable for this view.</p>}
    {period&&!canCheck&&!earlier&&<p>Pregame lineup projection is unavailable for this period.</p>}
    {confirmed.length>0&&<div className="table-wrap"><table aria-label="Saved weekly pairings">
      <thead><tr><th scope="col">Away</th><th scope="col">Home</th><th scope="col">Matchup evidence</th></tr></thead>
      <tbody>{confirmed.map(row=><tr key={row.id}><td>{links(row.away)}</td><td>{links(row.home)}</td><td>
        {row.status}{row.score&&` / ${row.score.away_score.toFixed(1)} to ${row.score.home_score.toFixed(1)}`}
        {canCheck&&row.status==="Scheduled"&&<button type="button" className="workspace-action"
          aria-label={`Check lineups for ${teams.get(row.away!)} at ${teams.get(row.home!)}`}
          aria-expanded={selected===row.id} onClick={()=>setSelected(current=>current===row.id?undefined:row.id)}>Check lineups</button>}
      </td></tr>)}</tbody>
    </table></div>}
    {[...teams].filter(([id])=>!represented.has(id)).length>0&&<details>
      <summary>Teams without verified pairings</summary><ul>{[...teams].filter(([id])=>!represented.has(id)).map(([id])=><li key={id}>{links(id)}</li>)}</ul>
    </details>}
    {matchup&&canCheck&&<div className="home-decision-grid" aria-label="Verified matchup lineup evidence">
      <section><h3>{teams.get(matchup.away!)}</h3><LineupFinding snapshot={snapshot} lineup={away} compact/></section>
      <section><h3>{teams.get(matchup.home!)}</h3><LineupFinding snapshot={snapshot} lineup={home} compact/></section>
    </div>}
  </section>;
}
