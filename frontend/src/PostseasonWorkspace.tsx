import {useEffect,useState,type ReactNode} from "react";
import {PlacementHeatmap,PlayoffBands,PrecisionNotice,ProbabilityPlot,RunDisclosure} from "./LeagueOverview";
import {ProjectedBracket} from "./ProjectedBracket";
import {ObservedLineupProjection,ProjectedBaseline} from "./ProjectedBaseline";
import {api} from "./lib/api";
import {formatProbability} from "./SavedForecast";
import {useSharedForecast} from "./useSharedForecast";
import type {ProjectedSeasonState} from "./useProjectedSeason";
import type {ProbabilityValue,ProjectedBaselineResult,SharedForecast,SnapshotSummary} from "./types/api";

const dateTime = new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"});

export default function PostseasonWorkspace({snapshot,teamId,projection,prepareProjection,openEvidence,openSimulation,advanced}:{
  snapshot:SnapshotSummary;teamId?:number;projection:ProjectedSeasonState;prepareProjection:()=>void;
  openEvidence:(runId:string)=>void;openSimulation:()=>void;advanced:ReactNode;
}) {
  const {forecast,status,loading,failed,retry}=useSharedForecast(snapshot);
  const [advancedOpen,setAdvancedOpen]=useState(false);
  const [projectionOpen,setProjectionOpen]=useState(false);
  const projected=projection.state.status==="available" && projection.state.result.status==="complete"?projection.state.result:null;

  return <div className="postseason-workspace">
    <section className="card" aria-label="Shared postseason forecast">
      <h2>Shared Monte Carlo forecast</h2>
      <p>Active snapshot retrieved {dateTime.format(new Date(snapshot.retrieval_finished_at_utc))}</p>
      {status && <p role="status">{status}</p>}
      {loading && <p role="status">Checking for a saved forecast…</p>}
      {failed && <p role="status">Saved forecasts could not be checked. <button type="button" onClick={retry}>Retry forecast lookup</button></p>}
      {!loading && !failed && !forecast && <p>No compatible saved forecast is available.</p>}
      {forecast && <ForecastViews key={`${forecast.run.run_id}:${teamId}`} active={snapshot}
        forecast={forecast} teamId={teamId} openEvidence={openEvidence}/>}
    </section>
    <details onToggle={event=>{
      setProjectionOpen(event.currentTarget.open);
      if (event.currentTarget.open) prepareProjection();
    }}><summary>Projected season details</summary>
      {projectionOpen && <>
        <section className="analytics-panel" aria-label="Deterministic postseason bracket">
          <h2>Deterministic postseason bracket</h2>
          <p>One projected outcome from the active snapshot. Matchups and seeds shown here do not carry probabilities.</p>
          <Bracket snapshot={snapshot} projected={projected} teamId={teamId}/>
        </section>
        <ProjectedBaseline snapshot={snapshot} projection={projection}/>
        <ObservedLineupProjection snapshot={snapshot}/>
      </>}
    </details>
    <details onToggle={event=>{
      setAdvancedOpen(event.currentTarget.open);
      if (event.currentTarget.open) prepareProjection();
    }}><summary>Advanced forecast tools</summary>
      <button className="workspace-action" type="button" onClick={openSimulation}>Open Simulation Center</button>
      {advancedOpen && advanced}
    </details>
  </div>;
}

function ForecastViews({active,forecast,teamId,openEvidence}:{
  active:SnapshotSummary;forecast:SharedForecast;teamId?:number;openEvidence:(runId:string)=>void;
}) {
  const {snapshot,run,result}=forecast;
  const [focused,setFocused]=useState(teamId);
  const earlier=snapshot.snapshot_id!==active.snapshot_id;
  const [source,setSource]=useState<SnapshotSummary|null>();
  const {snapshot_id,canonical_sha256,league_id,season}=snapshot;
  useEffect(()=>{
    if (!earlier) return;
    const controller=new AbortController();
    void api.snapshot(snapshot_id,controller.signal).then(value=>{
      if (controller.signal.aborted) return;
      setSource(value.snapshot_id===snapshot_id && value.canonical_sha256===canonical_sha256 &&
        value.league_id===league_id && value.season===season ? value : null);
    },()=>{if(!controller.signal.aborted)setSource(null);});
    return ()=>controller.abort();
  },[earlier,snapshot_id,canonical_sha256,league_id,season]);
  const teams=earlier?source?.teams:active.teams;
  const manager=teams?.find(team=>team.team_id===teamId);
  const estimates=result.teams.find(team=>team.team_id===manager?.team_id);
  const results=new Map(result.teams.map(row=>[row.team_id,row]));
  const charts={teams:teams??[],results,selected:focused,onSelect:setFocused};
  const summary={api_schema_version:"1.0" as const,run,result};
  const precision=result.league_wide_precision_reached?"Met":"Unmet";

  return <>
    <p>{earlier?"Earlier snapshot forecast. The active roster and standings may differ.":"Active snapshot forecast"}</p>
    <p>Forecast snapshot {dateTime.format(new Date(snapshot.retrieval_finished_at_utc))} · Run completed {dateTime.format(new Date(run.finished_at_utc ?? run.created_at_utc))}</p>
    <p>{result.completed_paths.toLocaleString()} completed paths · Precision target {precision}</p>
    {teams ? <>{manager ? <section aria-label="Your postseason outlook">
      <h3>{manager.display_name}</h3>
      <dl className="postseason-outlook">
        <OutlookMetric label="Playoff qualification" estimate={estimates?.playoff_qualification}/>
        <OutlookMetric label="Championship" estimate={estimates?.championship}/>
        <div><dt>Observed seed at forecast snapshot</dt><dd>{manager.playoff_seed ?? "Unavailable"}</dd></div>
        <div><dt>Bye and seed probabilities</dt><dd>Unavailable in the shared forecast</dd></div>
      </dl>
    </section> : <p>Select a manager whose team is in the forecast to see their outlook.</p>}
    <PrecisionNotice summary={summary}/>
    <div className="postseason-charts">
      <section className="analytics-panel" aria-label="Title race">
        <h3>Championship probability</h3>
        <ProbabilityPlot {...charts} compact/>
      </section>
      <section className="analytics-panel" aria-label="Qualification race">
        <h3>Playoff qualification probability</h3>
        <PlayoffBands {...charts}/>
      </section>
    </div>
    <section className="analytics-panel" aria-label="Final placement distribution">
      <h3>Final placement distribution</h3>
      <PlacementHeatmap {...charts} compact/>
    </section>
    </> : <p role="status">{source===null?"Teams from the forecast source are unavailable.":"Loading teams from the forecast source?"}</p>}
    <details><summary>Source and exact retained run</summary>
      <p>Snapshot {snapshot.snapshot_id} · Run {run.run_id}</p>
      <button type="button" className="workspace-action" onClick={()=>openEvidence(run.run_id)}>Open exact forecast evidence</button>
    </details>
    <RunDisclosure summary={summary}/>
  </>;
}

function OutlookMetric({label,estimate}:{label:string;estimate?:ProbabilityValue}) {
  const interval=estimate?.interval;
  return <div><dt>{label}</dt><dd>{formatProbability(estimate?.probability ?? null)}</dd>
    <dd>{interval?`${formatProbability(interval.lower_probability)} to ${formatProbability(interval.upper_probability)} sampling interval`:"Interval unavailable"}</dd>
    {estimate && !estimate.precision_reached && <dd>Precision target unmet</dd>}
  </div>;
}

function Bracket({snapshot,projected,teamId}:{
  snapshot:SnapshotSummary;projected:ProjectedBaselineResult|null;teamId?:number;
}) {
  const [focused,setFocused]=useState(teamId);
  return <ProjectedBracket snapshot={snapshot} result={projected} selected={focused} onSelect={setFocused} mobileSelector/>;
}
