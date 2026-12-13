import {SavedChampionshipBracket} from "./SavedChampionshipBracket";
import {useEffect,useRef,useState,type ReactNode} from "react";
import {PlacementHeatmap,PlayoffBands,PrecisionNotice,ProbabilityPlot,RunDisclosure} from "./LeagueOverview";
import {ProjectedBracket} from "./ProjectedBracket";
import {ObservedLineupProjection,ProjectedBaseline} from "./ProjectedBaseline";
import {api} from "./lib/api";
import {formatProbability} from "./SavedForecast";
import {useSharedForecast} from "./useSharedForecast";
import type {ProjectedSeasonState} from "./useProjectedSeason";
import type {ProbabilityValue,ProjectedBaselineResult,SharedForecast,SnapshotSummary} from "./types/api";

const dateTime = new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"});

export default function PostseasonWorkspace({snapshot,teamId,projection,prepareProjection,openEvidence,openSimulation,openArchive,advanced,commandCenter=false}:{
  snapshot:SnapshotSummary;teamId?:number;projection:ProjectedSeasonState;prepareProjection:()=>void;
  openEvidence:(runId:string)=>void;openSimulation:()=>void;openArchive?:()=>void;advanced:ReactNode;commandCenter?:boolean;
}) {
  const {forecast,status,loading,failed,incompatible,retry}=useSharedForecast(snapshot);
  const [advancedOpen,setAdvancedOpen]=useState(commandCenter);
  const advancedSummary=useRef<HTMLElement>(null);
  useEffect(()=>{if(commandCenter)advancedSummary.current?.focus();},[commandCenter]);
  const [projectionOpen,setProjectionOpen]=useState(false);
  const projected=projection.state.status==="available" && projection.state.result.status==="complete"?projection.state.result:null;

  const manager=snapshot.teams.find(team=>team.team_id===teamId);
  return <div className="postseason-workspace">
    <nav className="transaction-views" aria-label="Playoff Race sections">
      <a href="#postseason-overview">Overview</a>
      <a href="#postseason-paths">Season Paths</a>
      <a href="#postseason-bracket">Playoff bracket</a>
      <a href="#postseason-scenarios">Scenarios</a>
      <a href="#postseason-history">Forecast History</a>
    </nav>
    <section id="postseason-overview" aria-label="Shared postseason forecast" className="race-overview">
      <header className="race-overview-heading">
        <div><h2>{manager?.display_name ?? snapshot.league_name ?? "League outlook"}</h2>
          <p>{snapshot.season} season{manager ? ` / ${manager.wins}-${manager.losses}-${manager.ties} observed record` : ""}</p></div>
        <p>Active snapshot retrieved {dateTime.format(new Date(snapshot.retrieval_finished_at_utc))}</p>
      </header>
      {status && !forecast && <p role="status">{status}</p>}
      {loading && <p role="status">Checking for a saved forecast...</p>}
      {failed && <p role="status">{incompatible?"Saved forecasts could not be checked. The returned forecast is incompatible with this view.":"Saved forecasts could not be checked."} <button type="button" onClick={retry}>Retry forecast lookup</button></p>}
      {!loading && !failed && !forecast && <p>No compatible saved forecast is available.</p>}
      {forecast ? <ForecastViews key={JSON.stringify([forecast.run.run_id,teamId])} active={snapshot}
        forecast={forecast} teamId={teamId} openEvidence={openEvidence}/> : <HeadlineMetrics/>}
    </section>
    <section id="postseason-bracket" className="card race-bracket" aria-labelledby="race-bracket-heading">
      <h2 id="race-bracket-heading">Playoff bracket</h2>
      {openArchive && <button id="playoff-season-archive" className="workspace-action" type="button" onClick={openArchive}>
        Browse historical championship results
      </button>}
      <SavedChampionshipBracket key={JSON.stringify([snapshot.snapshot_id,teamId])} snapshot={snapshot} teamId={teamId}/>
      <details onToggle={event=>setProjectionOpen(event.currentTarget.open)}>
        <summary>Projected season details</summary>
        {projectionOpen && <>
          <section className="analytics-panel" aria-label="Deterministic postseason bracket">
            <h3>Deterministic postseason bracket</h3>
            <p>A single projected season. The matchups and seeds shown here carry no probabilities.</p>
            <Bracket key={teamId} snapshot={snapshot} projected={projected} teamId={teamId}/>
            {projection.state.status==="not_requested" && <button type="button" className="workspace-action"
              onClick={prepareProjection}>Prepare deterministic projection</button>}
          </section>
          {projection.state.status!=="not_requested" && <ProjectedBaseline snapshot={snapshot} projection={projection}/>}
          <ObservedLineupProjection snapshot={snapshot}/>
        </>}
      </details>
    </section>
    <div className="race-evidence-navigation">
      <section id="postseason-paths" className="card" aria-labelledby="race-paths-heading">
        <h2 id="race-paths-heading">Season Paths</h2>
        <p>Week-by-week probability paths require retained joint outcomes. The shared forecast provides final placements.</p>
        {forecast && <a href="#postseason-placement">View final placement distribution</a>}
      </section>
      <section id="postseason-scenarios" className="card" aria-labelledby="race-scenarios-heading">
        <h2 id="race-scenarios-heading">Scenarios</h2>
        <p>Conditional probabilities and potential opponents require linked postseason outcomes and valid sample coverage.</p>
        <a href="#postseason-bracket">Inspect saved and projected bracket evidence</a>
      </section>
      <section id="postseason-history" className="card" aria-labelledby="race-history-heading">
        <h2 id="race-history-heading">Forecast History</h2>
        <p>Comparable forecasts over time and replay require compatible saved checkpoints.</p>
        {forecast && <><p>Available forecast source {dateTime.format(new Date(forecast.snapshot.retrieval_finished_at_utc))}</p>
          <button type="button" className="workspace-action" onClick={()=>openEvidence(forecast.run.run_id)}>Open this retained run</button></>}
      </section>
    </div>
    <details open={advancedOpen} onToggle={event=>setAdvancedOpen(event.currentTarget.open)}><summary id="advanced-forecast-tools" ref={advancedSummary}>Advanced forecast tools</summary>
      <button className="workspace-action" type="button" onClick={openSimulation}>Open Simulation Center</button>
      {advancedOpen && advanced}
    </details>
  </div>;
}

function HeadlineMetrics({qualification,title}:{qualification?:ProbabilityValue;title?:ProbabilityValue}) {
  return <section aria-label="Your postseason outlook"><dl className="home-headline-metrics race-headline">
    <OutlookMetric label="Playoff qualification" estimate={qualification}/>
    <div><dt>First-round bye</dt><dd>Unavailable</dd><dd className="race-note">No saved probability</dd></div>
    <div><dt>No. 1 seed</dt><dd>Unavailable</dd><dd className="race-note">No saved probability</dd></div>
    <OutlookMetric label="Championship" estimate={title}/>
  </dl></section>;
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

  const preliminary=precision==="Unmet" || Boolean(estimates && [estimates.playoff_qualification,estimates.championship].some(metric=>!metric.precision_reached));
  return <>
    <div className="race-run-status">
      <strong className={preliminary?"race-preliminary":undefined}>{preliminary?"Preliminary forecast":"Saved forecast"}</strong>
      <span>{earlier?"Earlier snapshot forecast. The active roster and standings may differ.":"Active snapshot forecast"}</span>
      <span>{result.completed_paths.toLocaleString()} completed paths / Precision target {precision}</span>
      {(result.incomplete_paths>0 || result.incomplete_capabilities.length>0) && <span className="race-preliminary">Incomplete forecast coverage</span>}
    </div>
    <HeadlineMetrics qualification={estimates?.playoff_qualification} title={estimates?.championship}/>
    {teams ? <>
      {!manager && <p>Select a manager whose team is in the forecast to see their outlook.</p>}
      <div className="postseason-charts">
        <section className="card" aria-label="Title race">
          <h3>Championship probability</h3>
          <ProbabilityPlot {...charts} compact/>
        </section>
        <section className="card" aria-label="Qualification race">
          <h3>Playoff qualification probability</h3>
          <PlayoffBands {...charts}/>
        </section>
      </div>
      <section id="postseason-placement" className="card" aria-label="Final placement distribution">
        <h3>Final placement distribution</h3>
        <PlacementHeatmap {...charts} compact/>
      </section>
    </> : <p role="status">{source===null?"Teams from the forecast source are unavailable.":"Loading teams from the forecast source..."}</p>}
    <details><summary>Source and exact retained run</summary>
      <PrecisionNotice summary={summary}/>
      <p>Forecast snapshot {dateTime.format(new Date(snapshot.retrieval_finished_at_utc))} / Run completed {dateTime.format(new Date(run.finished_at_utc ?? run.created_at_utc))}</p>
      <p>Snapshot {snapshot.snapshot_id} · Run {run.run_id}</p>
      <button type="button" className="workspace-action" onClick={()=>openEvidence(run.run_id)}>Open exact forecast evidence</button>
    </details>
    <RunDisclosure summary={summary}/>
  </>;
}

function OutlookMetric({label,estimate}:{label:string;estimate?:ProbabilityValue}) {
  const interval=estimate?.interval;
  return <div><dt>{label}</dt><dd>{formatProbability(estimate?.probability ?? null)}</dd>
    <dd className="race-note">{interval?`${formatProbability(interval.lower_probability)} to ${formatProbability(interval.upper_probability)} sampling interval`:"Interval unavailable"}</dd>
    {estimate && !estimate.precision_reached && <dd className="race-note race-preliminary">Precision target unmet</dd>}
  </div>;
}

function Bracket({snapshot,projected,teamId}:{
  snapshot:SnapshotSummary;projected:ProjectedBaselineResult|null;teamId?:number;
}) {
  const [focused,setFocused]=useState(teamId);
  return <ProjectedBracket snapshot={snapshot} result={projected} selected={focused} onSelect={setFocused} mobileSelector/>;
}
