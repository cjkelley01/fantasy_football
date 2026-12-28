import {gameCorpus,hasCompleteRegularResults} from "./recordBookEvidence";
import {LeagueReporting} from "./LeagueReporting";
import {useEffect,useState} from "react";
import {api} from "./lib/api";
import type {SnapshotSummary,RecentLeagueResults} from "./types/api";
import type {HistoricalGame,HistoricalSeason} from "./historicalEvidence";
import {archivePeriods,observedAnalytics,type ObservedPeriod,type ObservedTeamIdentity} from "./leaguePerformanceEvidence";
const fmt=(v:number|null)=>v===null?"Unavailable":new Intl.NumberFormat(undefined,{maximumFractionDigits:2}).format(v);
export function ObservedAnalytics({teams,periods,stage,source,season,scheduleVerified}:{teams:readonly ObservedTeamIdentity[];periods:readonly ObservedPeriod[];stage:HistoricalGame["stage"];source:string;season:number;scheduleVerified:boolean}){
 const [length,setLength]=useState(1);const [team,setTeam]=useState("");const [other,setOther]=useState("");
 const result=observedAnalytics(teams,periods,stage,length);
 const visible=result.rows.filter(r=>!team||String(r.id)===team||String(r.id)===other);
 return <section className="card analytics-panel" aria-label="Observed league performance">
  <h2>{season} observed league performance</h2><p>{stage==="regular_season"?"Regular season, complete league score periods":"Championship postseason, saved competing-team population"}. Only returned saved periods are evaluated.</p>
  <label>Scoring-period length <select value={length} onChange={e=>setLength(Number(e.target.value))}>{[...new Set([1,...periods.map(p=>p.weeks.length)])].sort((a,b)=>a-b).map(n=><option key={n} value={n}>{n===1?"Single week":`${n} weeks combined`}</option>)}</select></label>{" "}
  <label>Team comparison <select value={team} onChange={e=>setTeam(e.target.value)}><option value="">All teams</option>{teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>{" "}
  {team&&<label>Compare with <select value={other} onChange={e=>setOther(e.target.value)}><option value="">None</option>{teams.filter(t=>String(t.id)!==team).map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>}
  <p>{result.included.length} comparable periods; {result.excluded.length} excluded. All-play fractions count ties as half wins. Schedule luck is descriptive.</p>
  <div className="table-wrap workspace-table" tabIndex={0}><table aria-label="Observed performance metrics"><thead><tr><th>Team</th><th>All-play W-L-T</th><th>Rate</th><th>Neutral wins</th><th>Matched games</th><th>Actual equivalents</th><th>Schedule luck</th><th>PF</th><th>PA</th><th>Margin</th><th>Mean score</th><th>Score SD</th><th>Score range</th></tr></thead><tbody>{visible.map(r=><tr key={r.id}><th scope="row">{r.name}</th><td>{r.scored.length?`${r.wins}-${r.losses}-${r.ties}`:"Unavailable"}</td><td>{r.rate===null?"Unavailable":fmt(r.rate*100)+"%"}</td><td>{fmt(r.scored.length?r.neutral:null)}</td><td>{r.matched}</td><td>{fmt(r.matched?r.actual:null)}</td><td>{fmt(r.luck)}</td><td>{fmt(r.matched?r.for:null)}</td><td>{fmt(r.matched?r.against:null)}</td><td>{fmt(r.matched?r.for-r.against:null)}</td><td>{fmt(r.mean)}</td><td>{fmt(r.sd)}</td><td>{r.scored.length?`${fmt(Math.min(...r.scored))} to ${fmt(Math.max(...r.scored))}`:"Unavailable"}</td></tr>)}</tbody></table></div>
  <LeagueReporting key={season+":"+stage+":"+length} teams={teams} periods={periods} stage={stage} length={length} source={source} season={season} scheduleVerified={scheduleVerified}/>
  <details><summary>Period coverage and observed scores</summary><p>{source}</p><p>Included matchup periods: {result.included.join(", ")||"None"}. PF, PA and actual wins use matched head-to-head periods only. Score SD uses the population denominator.</p><ul>{result.excluded.map(p=><li key={p.id}>{p.id}: {p.reason}</li>)}</ul>{visible.map(r=><p key={r.id}>{r.name}: {r.scored.map(fmt).join(", ")||"No comparable scores"}{r.byes.map(b=>` | Bye ${b.period}: ${fmt(b.score)} (saved score, no head-to-head result)`)}</p>)}</details>
 </section>;
}
export function ArchivedObservedAnalytics({season,source,managerNames}:{season:HistoricalSeason;source:string;managerNames?:ReadonlyMap<string,string>}){
 const [stage,setStage]=useState<HistoricalGame["stage"]>("regular_season");
 return <><label>Competition <select value={stage} onChange={e=>setStage(e.target.value as HistoricalGame["stage"])}><option value="regular_season">Regular season</option><option value="championship_playoffs">Championship postseason</option></select></label><ObservedAnalytics scheduleVerified={stage==="regular_season"?season.teams.every(t=>hasCompleteRegularResults(season,t)):gameCorpus(season,"playoffs")!==null} season={season.season} key={stage} teams={season.teams.map(t=>({id:t.team_id,name:t.team_name+(t.manager_ids?.length&&managerNames?` (${t.manager_ids.map(id=>managerNames.get(id)??"Unmapped manager").join(" / ")})`:""),managerIds:t.manager_ids}))} periods={archivePeriods(season,stage)} stage={stage} source={source}/></>;
}
export function CurrentObservedAnalytics({snapshot}:{snapshot:SnapshotSummary}){
 const [results,setResults]=useState<readonly RecentLeagueResults[]|null>();const [failed,setFailed]=useState(false);const [requested,setRequested]=useState(false);
 useEffect(()=>{if(!requested)return;const controller=new AbortController();void api.leagueResults(snapshot.snapshot_id,controller.signal).then(value=>{if(!controller.signal.aborted)setResults(value);},()=>{if(!controller.signal.aborted)setFailed(true);});return ()=>controller.abort();},[snapshot.snapshot_id,requested]);
 if(!requested)return <section className="analytics-panel"><h2>Observed league performance</h2><p>Read verified saved regular-season results for this snapshot.</p><button type="button" onClick={()=>setRequested(true)}>Open observed performance</button></section>;
 if(failed||!Array.isArray(results)||new Set(results.map(r=>r.source_id)).size>1||results.some(r=>r.snapshot_id!==snapshot.snapshot_id||!Array.isArray(r.results)||!Array.isArray(r.scoring_weeks)||!r.source_id||!snapshot.matchup_periods.some(p=>p.matchup_period_id===r.matchup_period_id&&p.scoring_weeks.join()===r.scoring_weeks.join())))return <section className="analytics-panel"><h2>Observed league performance</h2><p>{failed?"Saved results unavailable":results===undefined?"Loading saved results":"No verified comparable results"}</p></section>;
 const periods:ObservedPeriod[]=results.map(r=>({id:String(r.matchup_period_id),weeks:r.scoring_weeks,games:r.results.map((g:RecentLeagueResults["results"][number])=>({...g,scoring_periods:[...r.scoring_weeks],stage:"regular_season",playoff_round:null}))}));
 return <ObservedAnalytics scheduleVerified={true} season={snapshot.season} teams={snapshot.teams.map(t=>({id:t.team_id,name:t.display_name}))} periods={periods} stage="regular_season" source={`Snapshot ${snapshot.snapshot_id}; canonical ${snapshot.canonical_sha256}; result sources ${[...new Set(results.map(r=>r.source_id))].join(", ")}`}/>;
}
