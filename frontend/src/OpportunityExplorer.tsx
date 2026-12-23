import {sameSavedBuild} from "./lib/savedResultIdentity";
import {SavedDecisionSummary,SavedTeamImpact} from "./SavedDecisionSummary";
import {hasObservedBenchOverflow} from "./lib/rosterCapacity";
import {RetainedTransactionFreshness} from "./RetainedTransactionFreshness";
import {formatPairedProbabilityPoints} from "./lib/pairedProbability";
import type {DiscoveryDraft} from "./TradeLab";
import {TradeDiscovery} from "./TradeDiscovery";
import {ProjectedOpportunities} from "./ProjectedOpportunities";
import {useEffect,useId,useMemo,useRef,useState} from "react";
import {AlertTriangle,ArrowDown,ArrowRight,GitCompare,RefreshCw,Search,ShieldAlert} from "lucide-react";
import {api,ApiError} from "./lib/api";
import type {ActionOrdering,BackgroundActionSearchResultSummary,BackgroundRunRecord,CandidateDetail,CandidateQueryPage,CandidateSummary,CompletedStateDetail,SnapshotSummary} from "./types/api";

type Props={readonly onPlan?:React.ComponentProps<typeof TradeDiscovery>["onPlan"];readonly retainedOnly?:boolean;readonly reopenVersion?:number;readonly advancedSearch?:React.ReactNode;readonly snapshot:SnapshotSummary;readonly runs:readonly BackgroundRunRecord[];readonly runListStatus?:"loading"|"loaded"|"unavailable";readonly preferredRunId?:string|null;readonly embedded?:boolean;readonly managerTeamId?:number;readonly onHandoff?:(draft:DiscoveryDraft,trigger:HTMLButtonElement)=>void};
const PAGE_SIZE=25;

function AcquisitionComparison({snapshot, runId, first, second}: {
  snapshot: SnapshotSummary;
  runId: string;
  first: CandidateSummary;
  second: CandidateSummary;
}) {
  const [evidence, setEvidence] = useState<ReadonlyMap<string, {
    detail: CandidateDetail;
    state: CompletedStateDetail | null;
  } | null>>(new Map());

  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    const states = new Map<string, Promise<CompletedStateDetail | null>>();
    const loadState = (hash: string) => {
      const existing = states.get(hash);
      if (existing) return existing;
      const request = api.completedState(runId, hash, signal).then(
        value => value.run_id === runId && value.completed_state_sha256 === hash ? value : null,
        () => null,
      );
      states.set(hash, request);
      return request;
    };

    for (const candidate of [first, second]) {
      const id = candidate.candidate_id;
      void api.candidate(runId, id, signal).then(async detail => {
        if (signal.aborted || detail.run_id !== runId || detail.candidate.candidate_id !== id ||
            detail.candidate.completed_state_sha256 !== candidate.completed_state_sha256 ||
            detail.candidate.ordering !== candidate.ordering) return null;
        const state = detail.candidate.evaluated_paths > 0
          ? await loadState(detail.candidate.completed_state_sha256) : null;
        return {detail, state};
      }, () => null).then(value => {
        if (!signal.aborted) setEvidence(current => new Map(current).set(id, value));
      });
    }
    return () => controller.abort();
  }, [runId, first, second]);

  return <section className="acquisition-comparison" aria-label="Standalone acquisition comparison">
    <h3>Compare add/drop options</h3>
    <p>Each option is compared with the same unchanged roster. These intervals do not compare the two moves directly.</p>
    {first.completed_state_sha256===second.completed_state_sha256 &&
      <p>Both paths lead to the same completed state and share its evaluation evidence.</p>}
    <div className="acquisition-comparison-grid">
      {[first, second].map((candidate, index) => {
        const value = evidence.get(candidate.candidate_id);
        return <section className="acquisition-comparison-option" aria-label={`Option ${index + 1}`} key={candidate.candidate_id}>
          {value === undefined ? <p role="status">Loading retained add/drop evidence…</p>
            : (value && acquisitionEvidence(snapshot, value.detail, value.state, false)) ??
              <p>Retained add/drop details are unavailable for this path.</p>}
        </section>;
      })}
    </div>
  </section>;
}

function acquisitionEvidence(snapshot: SnapshotSummary, detail: CandidateDetail, state: CompletedStateDetail | null, stateLoading: boolean) {
  const [action] = detail.actions;
  const candidate = detail.candidate;
  if (candidate.ordering !== "standalone_acquisition" || detail.actions.length !== 1 ||
      action.action_type !== "acquisition" || action.acquired_player_id === null ||
      candidate.acquisition_condition === "not_applicable") return null;

  const team = snapshot.teams.find(row => row.team_id === action.team_id)?.display_name ?? `Team ${action.team_id}`;
  const playerName = (id: number) =>
    snapshot.players.find(player => player.player_id === id)?.display_name ?? `Player ${id}`;
  const conditional = action.conditional || candidate.acquisition_condition === "conditional_waiver";
  const impact = candidate.evaluated_paths > 0 && state && state.evaluated_paths > 0 &&
    state.candidate_ids.includes(candidate.candidate_id)
    ? state.all_team_impacts.find(row => row.team_id === action.team_id)
    : undefined;

  return <section aria-label="Add/drop evidence">
    <h3>{conditional ? "Waiver claim" : "Free-agent move"} for {team}</h3>
    <ul>
      <li>Add {playerName(action.acquired_player_id)}</li>
      <li>{action.dropped_player_id === null ? "No drop in this path" : `Drop ${playerName(action.dropped_player_id)}`}</li>
    </ul>
    <p>These are roster moves. This result does not report week-by-week starters.</p>
    {conditional && <p>Season impact assumes the claim succeeds. Claim success odds are unavailable.</p>}
    {candidate.evaluated_paths === 0 ? <p>Season impact was not evaluated for this path.</p>
      : impact ? <div className="table-wrap"><table>
        <caption>Modeled season impact for {team}</caption>
        <thead><tr><th scope="col">Outcome</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change (pp)</th><th scope="col">Paired interval (pp)</th></tr></thead>
        <tbody>{([
          ["Playoffs", impact.playoff_qualification],
          ["Championship", impact.championship],
        ] as const).map(([name, metric]) => <tr key={name}>
          <th scope="row">{name}</th>
          <td>{formatPercent(metric.baseline_probability, 2)}</td>
          <td>{formatPercent(metric.scenario_probability, 2)}</td>
          <td>{formatPairedProbabilityPoints(metric.difference_probability_points)}</td>
          <td>{formatPairedProbabilityPoints(metric.interval_lower_probability_points)} to {formatPairedProbabilityPoints(metric.interval_upper_probability_points)}</td>
        </tr>)}</tbody>
      </table><p>Changes are in percentage points. The interval reflects simulation sampling uncertainty.</p>
        {[impact.playoff_qualification,impact.championship].some(metric=>
          metric.interval_lower_probability_points<=0 && metric.interval_upper_probability_points>=0) &&
          <p>An interval that includes zero leaves the direction of that change inconclusive.</p>}
        {!candidate.precision_reached && <p>This analysis did not reach its precision target.</p>}
      </div> : !stateLoading && <p>Completed-state impact evidence is unavailable for this path.</p>}
  </section>;
}

export function OpportunityExplorer({snapshot,runs,preferredRunId,reopenVersion,runListStatus="loaded",embedded,managerTeamId,onHandoff,advancedSearch,retainedOnly,onPlan}:Props){
  const usable=useMemo(()=>runs.filter(run=>run.snapshot_id===snapshot.snapshot_id&&run.run_type==="action_search"&&run.status==="completed"&&run.result_available).sort((a,b)=>(b.finished_at_utc??b.created_at_utc).localeCompare(a.finished_at_utc??a.created_at_utc)||a.run_id.localeCompare(b.run_id)),[runs,snapshot.snapshot_id]);
  const [runId,setRunId]=useState<string|null>(usable[0]?.run_id??null),[summary,setSummary]=useState<BackgroundActionSearchResultSummary|null>(null),[summaryError,setSummaryError]=useState<string|null>(null);const summaryRequest=useRef(0);
  useEffect(()=>setRunId(current=>usable.some(run=>run.run_id===current)?current:usable[0]?.run_id??null),[usable]);
  const preferred = usable.some(run=>run.run_id===preferredRunId) ? preferredRunId : undefined;
  const handledReopen = useRef<string | undefined>(undefined);
  useEffect(()=>{
    if (!preferred) return;
    const intent = JSON.stringify([preferred,reopenVersion]);
    if (handledReopen.current===intent) return;
    handledReopen.current=intent;
    setRunId(preferred);
  },[preferred,reopenVersion]);
  useEffect(()=>{const version=++summaryRequest.current,controller=new AbortController();setSummary(null);setSummaryError(null);if(runListStatus!=="loaded"||!runId||!usable.some(run=>run.run_id===runId))return()=>controller.abort();api.actionResult(runId,controller.signal).then(value=>{if(controller.signal.aborted||version!==summaryRequest.current)return;const issue=validateSummary(value,snapshot,runId,retainedOnly?usable.find(run=>run.run_id===runId):undefined);issue?setSummaryError(issue):setSummary(value)}).catch(reason=>{if(!controller.signal.aborted&&version===summaryRequest.current&&!aborted(reason))setSummaryError(message(reason,"Search result unavailable."))});return()=>controller.abort()},[runId,snapshot,usable,runListStatus,reopenVersion,retainedOnly]);
  const matching=runs.filter(run=>run.snapshot_id===snapshot.snapshot_id&&run.run_type==="action_search");
  const chooser=<div className="retained-search-control">{runListStatus==="loaded"&&usable.length>0&&<label><span>Completed search</span><select aria-label="Completed action search" value={runId??""} onChange={event=>setRunId(event.target.value)}>{usable.map(run=><option key={run.run_id} value={run.run_id}>{formatDate(run.finished_at_utc??run.created_at_utc)} · {short(run.run_id)}</option>)}</select></label>}</div>;
  const retained=runListStatus!=="loaded"?<ExplorerState title={runListStatus==="loading"?"Checking retained searches":"Retained searches unavailable"} body={runListStatus==="loading"?"Loading the run list.":"Use Retry run list to check for retained searches."}/>:summaryError?<ExplorerState title="Search result unavailable" body={summaryError}/>:summary?<Explorer key={`${snapshot.snapshot_id}:${snapshot.canonical_sha256}:${summary.run.run_id}`} snapshot={snapshot} summary={summary} decisionFirst={retainedOnly}/>:runId?<section className="explorer-state" aria-live="polite"><RefreshCw/><div><span className="overline">Opportunity status</span><h2>Loading retained search</h2></div></section>:<NoSearch runs={matching}/>;
  if (retainedOnly) return <div className="opportunity">{retained}</div>;
  return <div className="opportunity">
    {!embedded && <header className="opportunity-mast"><div><h1>Find the moves that change the league</h1>
      <p>Explore projected exchanges or inspect a retained probability search.</p></div>{chooser}</header>}
    {!hasObservedBenchOverflow(snapshot) && <TradeDiscovery
      key={`${snapshot.snapshot_id}:${snapshot.canonical_sha256}:${managerTeamId}`}
      snapshot={snapshot} managerTeamId={managerTeamId} onHandoff={onHandoff} onPlan={onPlan}/>}
    {hasObservedBenchOverflow(snapshot) ? <p role="status">Trade Finder is unavailable for this overflow snapshot. The verified overflow exception supports standalone acquisitions only in action search.</p> : <ProjectedOpportunities key={`${snapshot.snapshot_id}:${snapshot.canonical_sha256}`} snapshot={snapshot}
      managerTeamId={managerTeamId} onHandoff={onHandoff}/> }
    {advancedSearch}
    {embedded ? <details className="transaction-retained" open={preferredRunId?true:undefined}>
      <summary>Retained action searches</summary>
      <p>Inspect trade chains, waivers, and other saved search paths with their original coverage and evidence.</p>
      {usable.length>1 && chooser}{retained}
    </details> : retained}
  </div>;
}

function Explorer({snapshot,summary,decisionFirst}:{snapshot:SnapshotSummary;summary:BackgroundActionSearchResultSummary;decisionFirst?:boolean}){
  const [offset,setOffset]=useState(0),[sort,setSort]=useState("requester_improvement"),[direction,setDirection]=useState("desc"),[ordering,setOrdering]=useState(""),[authorization,setAuthorization]=useState(""),[condition,setCondition]=useState(""),[evaluated,setEvaluated]=useState(""),[page,setPage]=useState<CandidateQueryPage|null>(null),[selected,setSelected]=useState<string|null>(null),[detail,setDetail]=useState<CandidateDetail|null>(null),[state,setState]=useState<CompletedStateDetail|null>(null),[comparison,setComparison]=useState<readonly CandidateSummary[]>([]),[pageError,setPageError]=useState<string|null>(null),[detailError,setDetailError]=useState<string|null>(null),[stateError,setStateError]=useState<string|null>(null),[detailLoading,setDetailLoading]=useState(false),[stateLoading,setStateLoading]=useState(false);const pageRequest=useRef(0),detailRequest=useRef(0);
  // Only a persisted focused request identifies a manager-selected acquisition.
  // A sorted candidate page cannot establish the scope of a broad search.
  const focusedReadout=Boolean(decisionFirst && summary.run.action_search_context?.focused_move);
  const autoInspect=!decisionFirst || focusedReadout;
  const query=useMemo(()=>{const value=new URLSearchParams({offset:String(offset),limit:String(PAGE_SIZE),sort_key:sort,direction});if(ordering)value.set("ordering",ordering);if(authorization)value.set("authorization",authorization);if(condition)value.set("acquisition_status",condition);if(evaluated)value.set("evaluated",evaluated);return value.toString()},[offset,sort,direction,ordering,authorization,condition,evaluated]);
  useEffect(()=>{const version=++pageRequest.current,controller=new AbortController();setPage(null);setPageError(null);api.candidates(summary.run.run_id,query,controller.signal).then(value=>{if(version!==pageRequest.current)return;if(value.run_id!==summary.run.run_id){setPageError("Candidate page belongs to another run.");return}setPage(value);setSelected(current=>value.candidates.some(item=>item.candidate_id===current)?current:autoInspect?(value.candidates[0]?.candidate_id??null):null)}).catch(reason=>{if(version===pageRequest.current&&!aborted(reason))setPageError(message(reason,"Candidate page unavailable."))});return()=>controller.abort()},[summary.run.run_id,query,autoInspect]);
  useEffect(()=>{const version=++detailRequest.current,detailController=new AbortController(),stateController=new AbortController();setDetail(null);setState(null);setDetailError(null);setStateError(null);setDetailLoading(Boolean(selected));setStateLoading(false);if(!selected)return()=>{detailController.abort();stateController.abort()};api.candidate(summary.run.run_id,selected,detailController.signal).then(async value=>{if(version!==detailRequest.current)return;if(value.run_id!==summary.run.run_id||value.candidate.candidate_id!==selected){setDetailError("Candidate detail identity mismatch.");setDetailLoading(false);return}setDetail(value);setDetailLoading(false);setStateLoading(true);try{const stateValue=await api.completedState(summary.run.run_id,value.candidate.completed_state_sha256,stateController.signal);if(version!==detailRequest.current)return;if(stateValue.run_id!==summary.run.run_id||stateValue.completed_state_sha256!==value.candidate.completed_state_sha256)setStateError("Completed-state identity mismatch.");else setState(stateValue)}catch(reason){if(version===detailRequest.current&&!aborted(reason))setStateError(message(reason,"Completed-state evaluation unavailable."))}finally{if(version===detailRequest.current)setStateLoading(false)}}).catch(reason=>{if(version===detailRequest.current&&!aborted(reason)){setDetailError(message(reason,"Candidate detail unavailable."));setDetailLoading(false)}});return()=>{detailController.abort();stateController.abort()}},[selected,summary.run.run_id]);
  const applyFilter=(setter:(value:string)=>void,value:string)=>{setOffset(0);setter(value)};
const search = summary.run.action_search_context;
  const requester = search && snapshot.teams.find(team=>team.team_id===search.requesting_team_id);
  const visibleDetail=detail?.candidate.candidate_id===selected?detail:null;
  const scopeNote=search?.includes_acquisitions && <p className="workspace-panel-note">
    Retained acquisition search for {requester?.display_name ?? `Team ${search.requesting_team_id}`}.
    {" "}Results use this saved snapshot's waiver pool.
  </p>;
  const advanced=<>{!decisionFirst && scopeNote}{!decisionFirst && <Coverage result={summary.result}/>}<div className="explorer-layout"><section className="candidate-browser" aria-labelledby="ranking-title"><header><div><span className="overline">Discovery surface</span><h2 id="ranking-title">Requester championship-probability change</h2></div><small>Probability points · {summary.result.coverage.ranking_resolved?"estimated order under the current ranking rule":"provisional evaluated evidence; ranking unresolved"} · server-wide sorting</small></header><div className="filter-strip"><label>Action<select value={ordering} onChange={event=>applyFilter(setOrdering,event.target.value)}><option value="">All actions</option>{orderings.map(value=><option key={value} value={value}>{label(value)}</option>)}</select></label><label>Authorization<select value={authorization} onChange={event=>applyFilter(setAuthorization,event.target.value)}><option value="">All</option><option value="transaction_authorized">Authorized</option><option value="structural_hypothetical">Structural hypothetical</option></select></label><label>Acquisition<select value={condition} onChange={event=>applyFilter(setCondition,event.target.value)}><option value="">All</option><option value="not_applicable">Not applicable</option><option value="immediate_free_agent">Immediate free agent</option><option value="conditional_waiver">Conditional waiver</option></select></label><label>Evaluation<select value={evaluated} onChange={event=>applyFilter(setEvaluated,event.target.value)}><option value="">All</option><option value="true">Evaluated</option><option value="false">Unevaluated</option></select></label><label>Sort<select value={`${sort}:${direction}`} onChange={event=>{const [key,dir]=event.target.value.split(":");setOffset(0);setSort(key);setDirection(dir)}}><option value="requester_improvement:desc">Impact high to low</option><option value="requester_improvement:asc">Impact low to high</option><option value="evaluated_paths:desc">Most paths</option><option value="candidate_id:asc">Candidate ID</option></select></label></div>{pageError&&<InlineError title="Candidate discovery failed" body={pageError}/>} {page?<><ImpactList candidates={page.candidates} selected={selected} onSelect={setSelected} compared={comparison} toggleCompare={candidate=>setComparison(current=>current.some(item=>item.candidate_id===candidate.candidate_id)?current.filter(item=>item.candidate_id!==candidate.candidate_id):current.length<4?[...current,candidate]:current)}/>{selected&&<a className="mobile-detail-link" href="#opportunity-detail">View selected path <ArrowRight/></a>}<div className="pagination"><span>{page.total?`${page.offset+1}–${Math.min(page.offset+page.candidates.length,page.total)} of ${page.total}`:summary.result.coverage.candidate_coverage_complete&&summary.result.coverage.retained_candidates===0?"No eligible candidates in this search":"No retained candidates match this page or filter"}</span><button disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-PAGE_SIZE))}>Previous</button><button disabled={offset+PAGE_SIZE>=page.total} onClick={()=>setOffset(offset+PAGE_SIZE)}>Next</button></div></>:!pageError&&<p className="loading-inline"><RefreshCw/>Loading bounded candidate page…</p>}</section><aside id="opportunity-detail" className="opportunity-detail" aria-live="polite"><CandidateInspection snapshot={snapshot} detail={detail} state={state} detailLoading={detailLoading} stateLoading={stateLoading} detailError={detailError} stateError={stateError}/>
{detail && (!focusedReadout || detail.candidate.ordering!=="standalone_acquisition") && <RetainedTransactionFreshness key={detail.candidate.candidate_id} runId={summary.run.run_id}
  requestSha={summary.run.request_sha256} snapshotId={snapshot.snapshot_id} canonicalSha={snapshot.canonical_sha256}
  candidateId={detail.candidate.candidate_id}/>}</aside></div>{comparison.length>0&&<ComparisonTray snapshot={snapshot} runId={summary.run.run_id} candidates={comparison} remove={id=>setComparison(current=>current.filter(item=>item.candidate_id!==id))}/>}</>;
  if (!decisionFirst) return advanced;
  return <>
    {scopeNote}
    {focusedReadout ? <SavedAcquisitionDecision snapshot={snapshot} summary={summary} detail={visibleDetail}
      state={visibleDetail && state?.completed_state_sha256===visibleDetail.candidate.completed_state_sha256?state:null}
      pending={!page && !pageError || Boolean(selected && (!visibleDetail && !detailError || stateLoading))}
      error={pageError ?? detailError ?? stateError}/> :
      <section className="scenario-analysis saved-decision" aria-label="Saved search summary">
        <h2>Saved search summary</h2>
        <p>This result compares generated candidates within the saved request. Select a candidate below to inspect its ordered actions and modeled impact.</p>
        <Coverage result={summary.result}/>
      </section>}
    <details className="transaction-retained"><summary>Advanced search and candidate details</summary>{advanced}</details>
  </>;
}

function SavedAcquisitionDecision({snapshot,summary,detail,state,pending,error}:{
  snapshot:SnapshotSummary; summary:BackgroundActionSearchResultSummary;
  detail:CandidateDetail|null; state:CompletedStateDetail|null; pending:boolean; error:string|null;
}) {
  const context=summary.run.action_search_context;
  const focused=context?.focused_move;
  const candidate=detail?.candidate;
  const singleAction=detail?.actions.length===1?detail.actions[0]:undefined;
  const acquisition=singleAction?.action_type==="acquisition" && singleAction.acquired_player_id!==null &&
    candidate?.ordering==="standalone_acquisition"?singleAction:undefined;
  const mismatch=focused && detail && (!acquisition || acquisition.team_id!==context?.requesting_team_id ||
    acquisition.acquired_player_id!==focused.acquired_player_id || acquisition.dropped_player_id!==focused.dropped_player_id);
  const acquired=focused?.acquired_player_id ?? acquisition?.acquired_player_id;
  const drop=focused?focused.dropped_player_id:acquisition?.dropped_player_id;
  const teamId=focused?context?.requesting_team_id:acquisition?.team_id;
  const teamName=snapshot.teams.find(team=>team.team_id===teamId)?.display_name ?? `Team ${teamId}`;
  const playerName=(id:number)=>snapshot.players.find(player=>player.player_id===id)?.display_name ?? `Player ${id}`;
  const destination=mismatch?undefined:detail?.destination_slot_id;
  const slotName=snapshot.league_structure?.lineup_slot_capacities.find(([id])=>id===destination)?.[2];
  const conditional=!mismatch && (acquisition?.conditional || candidate?.acquisition_condition==="conditional_waiver");
  const impact=!mismatch && candidate?.evaluated_paths && state?.evaluated_paths &&
    state.candidate_ids.includes(candidate.candidate_id)?state.all_team_impacts.find(row=>row.team_id===teamId):undefined;
  const c=summary.result.coverage;
  const selectionAvailable=Boolean(acquisition || focused);
  const assumptions=!mismatch && detail && acquisition?[...new Set([...detail.required_assumptions,...candidate!.caveats])]:[];
  return <SavedDecisionSummary
    move={selectionAvailable && acquired!==null && acquired!==undefined?<dl>
      <dt>Team</dt><dd>{teamName}</dd>
      <dt>Action scope</dt><dd>{focused?"Exact checked acquisition":"Selected candidate from a saved search"}</dd>
      <dt>Add</dt><dd>{playerName(acquired)}</dd>
      <dt>Drop</dt><dd>{drop===null || drop===undefined?"None":playerName(drop)}</dd>
      <dt>Eligibility</dt><dd>{mismatch || !candidate?"Unresolved":conditional?"Conditional waiver":label(candidate.transaction_authorization)}</dd>
      <dt>Destination</dt><dd>{destination===null || destination===undefined?"Unavailable":slotName ?? `Slot ${destination}`}</dd>
    </dl>:<p>{pending?"Loading the retained candidate.":"No standalone acquisition is available for this selection. Inspect ordered paths below."}</p>}
    impact={<>
      {conditional && <p>Conditional waiver: modeled impact assumes a successful claim. Claim success and competing claims are unverified.</p>}
      {assumptions.length>0 && <ul aria-label="Acquisition assumptions">{assumptions.map(item=><li key={item}>{label(item)}</li>)}</ul>}
      {impact?<SavedTeamImpact name={teamName} impact={impact}/>:
        <p>{pending?"Loading modeled impact.":"Modeled impact is unavailable for this selection."}</p>}
    </>}
    interpretation={<p>{impact?"Changes compare this roster with the unchanged roster. ":""}
      {c.ranking_resolved && c.candidate_coverage_complete && c.evaluation_coverage_complete && c.statistical_precision_complete && !mismatch && !error
        ?"The retained ranking rule was met within this search scope."
        :"This analysis does not establish a preferred move."}</p>}
    trust={<>
      <Coverage result={summary.result}/>
      <p>Selected destination precision: {!candidate || mismatch || !impact?"Unavailable":candidate.precision_reached?"Target met":"Target unmet"}.</p>
      {!mismatch && acquisition && candidate?<RetainedTransactionFreshness key={candidate.candidate_id} runId={summary.run.run_id}
        requestSha={summary.run.request_sha256} snapshotId={snapshot.snapshot_id} canonicalSha={snapshot.canonical_sha256}
        candidateId={candidate.candidate_id}/>:<p>Candidate freshness unavailable.</p>}
    </>}
    unresolved={<>
      {mismatch && <p role="alert">The retained candidate does not match the checked move.</p>}
      {error && <p role="alert">{error}</p>}
      {!pending && !candidate && <p>No retained candidate is available for this selection. Eligibility and impact cannot be established here.</p>}
      <p>These hypothetical results do not submit an ESPN transaction or establish claim success.</p>
    </>}/>;
}

function Coverage({result}:{result:BackgroundActionSearchResultSummary["result"]}){const c=result.coverage,reasons=[!c.candidate_coverage_complete&&"candidate generation stopped before complete coverage",!c.evaluation_coverage_complete&&"not every retained state was evaluated",!c.statistical_precision_complete&&"the search did not establish the configured precision target",!c.ranking_resolved&&c.unique_completed_states<2&&"fewer than two unique states were available for comparison"].filter(Boolean);return <section className={`search-integrity ${!c.candidate_coverage_complete||!c.evaluation_coverage_complete||!c.ranking_resolved?"qualified":""}`}><div><span className="overline">Search status</span><strong>{c.ranking_resolved?"Ranking rule met":"Ranking unresolved"}</strong><small>{label(result.stop_reason)}</small></div><Status label="Candidate coverage" value={c.candidate_coverage_complete}/><Status label="State evaluation" value={c.evaluation_coverage_complete}/><Status label="Statistical precision" value={c.statistical_precision_complete}/><Status label="Current ranking rule" value={c.ranking_resolved}/><span><b>{c.retained_candidates.toLocaleString()}</b> retained paths · <b>{c.unique_completed_states.toLocaleString()}</b> unique states</span>{c.ranking_resolved&&<p>Ranking reflects model estimates under the current comparison rule. Sequential confidence remains unverified.</p>}{!c.ranking_resolved&&<p><AlertTriangle/>Available evaluated results remain inspectable, but they do not establish a best action: {reasons.join("; ")||"the current comparison rule did not distinguish a leader"}. Stop reason: {label(result.stop_reason)}.</p>}</section>}
function ImpactList({candidates,selected,onSelect,compared,toggleCompare}:{candidates:readonly CandidateSummary[];selected:string|null;onSelect:(id:string)=>void;compared:readonly CandidateSummary[];toggleCompare:(item:CandidateSummary)=>void}){const descriptionId=useId();const extent=Math.max(1,...candidates.map(item=>Math.abs(item.requester_championship_difference_probability_points??0)));return <div className="impact-list">{candidates.map(candidate=>{const value=candidate.requester_championship_difference_probability_points;return <article key={candidate.candidate_id} className={selected===candidate.candidate_id?"selected":""}><button className="candidate-select" onClick={()=>onSelect(candidate.candidate_id)} aria-label={`${label(candidate.ordering)}, ${value===null?"requester impact unavailable":`${formatPairedProbabilityPoints(value)} requester championship probability points`}`}><span><b>{label(candidate.ordering)}</b><small id={`${descriptionId}-${candidate.candidate_id}`}>{short(candidate.candidate_id)} · {candidate.evaluated_paths.toLocaleString()} paths</small></span><span className="impact-axis">{value!==null&&<i className={value>=0?"positive":"negative"} style={value>=0?{left:"50%",width:`${Math.abs(value)/extent*50}%`}:{right:"50%",width:`${Math.abs(value)/extent*50}%`}}/>}<em>{value===null?"Unavailable":formatPairedProbabilityPoints(value)}</em></span><span className="candidate-flags"><i>{candidate.evaluated_paths>0?"Evaluated":"Unevaluated"}</i><i>{candidate.evaluated_paths===0?"Precision not assessed":candidate.precision_reached?"Precision target met":"Precision target unmet"}</i>{candidate.evaluated_paths>0&&!candidate.statistically_competitive&&<i>Excluded by the current rule</i>}{candidate.transaction_authorization==="structural_hypothetical"&&<i>Structural</i>}{candidate.acquisition_condition==="conditional_waiver"&&<i>Conditional waiver</i>}</span></button><button className="compare-toggle" aria-describedby={`${descriptionId}-${candidate.candidate_id}`} aria-label={`${compared.some(item=>item.candidate_id===candidate.candidate_id)?"Remove from":"Add to"} comparison`} onClick={()=>toggleCompare(candidate)}><GitCompare/></button></article>})}</div>}

function CandidateInspection({snapshot,detail,state,detailLoading,stateLoading,detailError,stateError}:{snapshot:SnapshotSummary;detail:CandidateDetail|null;state:CompletedStateDetail|null;detailLoading:boolean;stateLoading:boolean;detailError:string|null;stateError:string|null}){const teams=new Map(snapshot.teams.map(team=>[team.team_id,team.display_name])),players=new Map(snapshot.players.map(player=>[player.player_id,player.display_name??`Player ${player.player_id}`]));if(detailLoading)return <p className="loading-inline"><RefreshCw/>Loading selected path…</p>;if(detailError)return <InlineError title="Candidate detail failed" body={detailError}/>;if(!detail)return <div className="detail-empty"><Search/><h2>Select an opportunity</h2><p>Inspect its exact transaction path and available numerical evidence.</p></div>;return <><span className="overline">Selected path</span><h2>{label(detail.candidate.ordering)}</h2><p>Retained path is available for inspection. Its result does not provide an editable effective trade timeline.</p><div className="detail-badges"><span>{label(detail.candidate.transaction_authorization)}</span><span>{label(detail.candidate.acquisition_condition)}</span><span>{detail.candidate.evaluated_paths>0?"Evaluated":"Unevaluated"}</span>{detail.candidate.evaluated_paths>0&&<span>{detail.candidate.statistically_competitive?"Competitive under the current rule":"Excluded by the current comparison rule"}</span>}{detail.structural_intermediate_only&&<span>Structural intermediate</span>}</div>{acquisitionEvidence(snapshot, detail, state, stateLoading) ?? <div className="transaction-flow" aria-label="Ordered transaction actions">{[...detail.actions].sort((a,b)=>a.action_index-b.action_index).map((action,index)=><div key={`${action.action_index}-${action.source_candidate_id}`} className="flow-step"><i>{index+1}</i><div><strong>{label(action.action_type)}</strong><span>{teams.get(action.team_id)??`Team ${action.team_id}`}{action.counterparty_team_id?` ↔ ${teams.get(action.counterparty_team_id)??`Team ${action.counterparty_team_id}`}`:""}</span><small>{action.outgoing_player_ids.length>0&&`Out: ${action.outgoing_player_ids.map(id=>players.get(id)??id).join(", ")} `}{action.incoming_player_ids.length>0&&`In: ${action.incoming_player_ids.map(id=>players.get(id)??id).join(", ")} `}{action.acquired_player_id!==null&&`Acquire: ${players.get(action.acquired_player_id)??action.acquired_player_id} `}{action.dropped_player_id!==null&&`Drop: ${players.get(action.dropped_player_id)??action.dropped_player_id}`}</small>{action.conditional&&<em>Conditional</em>}</div>{index<detail.actions.length-1&&<ArrowDown/>}</div>)}</div>}{detail.candidate.caveats.length>0&&<details className="path-disclosure" open><summary>Candidate caveats</summary><ul>{detail.candidate.caveats.map(item=><li key={item}>{item}</li>)}</ul></details>}{detail.required_assumptions.length>0&&<details className="path-disclosure"><summary>Required assumptions</summary><ul>{detail.required_assumptions.map(item=><li key={item}>{item}</li>)}</ul></details>}{stateError?<InlineError title="Shared-state evaluation failed" body={stateError}/>:<StateImpact snapshot={snapshot} state={state} loading={stateLoading}/>}</>}
function StateImpact({snapshot,state,loading}:{snapshot:SnapshotSummary;state:CompletedStateDetail|null;loading:boolean}){if(loading)return <p className="loading-inline">Loading shared-state evaluation…</p>;if(!state)return null;return <section className="state-impact"><header><span className="overline">Shared canonical completed state</span><strong>{short(state.completed_state_sha256)}</strong><small>{state.candidate_ids.length} ordered path{state.candidate_ids.length===1?"":"s"} produce this state · {state.evaluated_paths>0?`${state.evaluated_paths.toLocaleString()} simulated paths`:"Unevaluated"}</small></header>{state.all_team_impacts.length?<><ImpactMetric snapshot={snapshot} impacts={state.all_team_impacts} metric="championship" title="Championship probability change"/><ImpactMetric snapshot={snapshot} impacts={state.all_team_impacts} metric="playoff_qualification" title="Playoff probability change"/></>:<p>All-team evaluation unavailable.</p>}</section>}
function ImpactMetric({snapshot,impacts,metric,title}:{snapshot:SnapshotSummary;impacts:CompletedStateDetail["all_team_impacts"];metric:"championship"|"playoff_qualification";title:string}){const extent=Math.max(1,...impacts.flatMap(item=>[Math.abs(item[metric].difference_probability_points),Math.abs(item[metric].interval_lower_probability_points),Math.abs(item[metric].interval_upper_probability_points)]));return <div className="impact-metric"><h3>{title}</h3><div className="league-impact" aria-label={`League-wide ${title.toLowerCase()}`}>{impacts.map(item=>{const team=snapshot.teams.find(team=>team.team_id===item.team_id),value=item[metric],lower=50+value.interval_lower_probability_points/extent*50,upper=50+value.interval_upper_probability_points/extent*50,point=50+value.difference_probability_points/extent*50;return <div key={item.team_id} role="group" aria-label={`${team?.display_name??`Team ${item.team_id}`}: ${formatPercent(value.baseline_probability)} to ${formatPercent(value.scenario_probability)}, ${formatPairedProbabilityPoints(value.difference_probability_points)} probability points, interval ${formatPairedProbabilityPoints(value.interval_lower_probability_points)} to ${formatPairedProbabilityPoints(value.interval_upper_probability_points)}`}><b>{team?.display_name??`Team ${item.team_id}`}</b><span className="probability-pair">{formatPercent(value.baseline_probability)} → {formatPercent(value.scenario_probability)}</span><span className="difference-axis" aria-hidden="true"><i className="zero"/><i className="paired-interval" style={{left:`${lower}%`,width:`${Math.max(0,upper-lower)}%`}}/><i className="difference-point" style={{left:`${point}%`}}/></span><em>{formatPairedProbabilityPoints(value.difference_probability_points)} pp<small>CI {formatPairedProbabilityPoints(value.interval_lower_probability_points)} to {formatPairedProbabilityPoints(value.interval_upper_probability_points)} pp</small></em></div>})}</div></div>}
function ComparisonTray({snapshot,runId,candidates,remove}:{
  snapshot:SnapshotSummary;runId:string;candidates:readonly CandidateSummary[];remove:(id:string)=>void;
}){
  const descriptionId=useId();
  const acquisitions = candidates.filter(item=>item.ordering==="standalone_acquisition");
const counts=new Map<string,number>();for(const candidate of candidates)counts.set(candidate.completed_state_sha256,(counts.get(candidate.completed_state_sha256)??0)+1);return <section className="comparison-tray"><header><GitCompare/><div><span className="overline">Local ordered-path comparison</span><strong>{candidates.length} paths · {counts.size} unique completed states</strong></div></header><div>{candidates.map(item=><article key={item.candidate_id}><button aria-label="Remove from comparison" aria-describedby={`${descriptionId}-${item.candidate_id}`} onClick={()=>remove(item.candidate_id)}>×</button><strong id={`${descriptionId}-${item.candidate_id}`}>{label(item.ordering)} / {short(item.candidate_id)}</strong><b>{item.requester_championship_difference_probability_points===null?"Unavailable":`${formatPairedProbabilityPoints(item.requester_championship_difference_probability_points)} pp`}</b><small>{item.evaluated_paths===0?"Precision not assessed":item.precision_reached?"Precision target met":"Precision target unmet"} · {short(item.completed_state_sha256)}</small>{counts.get(item.completed_state_sha256)!>1&&<em>Same canonical state</em>}{item.caveats.map(caveat=><span key={caveat}>{caveat}</span>)}</article>)}</div>{counts.size<candidates.length&&<p><AlertTriangle/>Different ordered transaction paths can produce the same canonical completed state. Distinct paths retain their descriptions and share numerical evidence when evaluated. Duplicate paths do not increase statistical confidence.</p>}
  {acquisitions.length===2 && <AcquisitionComparison key={JSON.stringify(acquisitions.map(item=>item.candidate_id))}
    snapshot={snapshot} runId={runId} first={acquisitions[0]} second={acquisitions[1]}/>}
  {acquisitions.length>2 && <p>Keep two standalone acquisitions in the tray to compare their add/drop evidence.</p>}
</section>}
function InlineError({title,body}:{title:string;body:string}){return <p className="explorer-error" role="alert"><AlertTriangle/><span><b>{title}</b>{body}</span></p>}
function NoSearch({runs}:{runs:readonly BackgroundRunRecord[]}){const active=runs.filter(run=>["queued","running","cancel_requested"].includes(run.status)),ended=runs.filter(run=>["failed","cancelled","interrupted"].includes(run.status));const unsupported=ended.find(run=>run.error_code==="partial_week_action_search_unsupported"||run.error_code==="transaction_valuation_unresolved");if(!active.length&&unsupported?.error_message)return <ExplorerState title="Action search unsupported for this snapshot" body={unsupported.error_message}/>;return <ExplorerState title={active.length?"Action search in progress":"No retained opportunity search"} body={active.length?"A matching search is active. Exploration remains read-only and will not submit work.":ended.length?`No usable result. Matching runs ended as ${[...new Set(ended.map(run=>run.status))].join(", ")}.`:"No completed action-search result matches this snapshot."}/>}
function ExplorerState({title,body}:{title:string;body:string}){return <section className="explorer-state"><ShieldAlert/><div><span className="overline">Opportunity status</span><h2>{title}</h2><p>{body}</p></div></section>}
function Status({label:caption,value}:{label:string;value:boolean}){return <span className={value?"complete":"pending"}><b>{value?"Complete":"Incomplete"}</b>{caption}</span>}
function validateSummary(value:BackgroundActionSearchResultSummary,snapshot:SnapshotSummary,runId:string,expected?:BackgroundRunRecord){if(expected && (value.run.request_sha256!==expected.request_sha256 || !sameSavedBuild(value.run.build,expected.build)))return "Saved search request or build mismatch.";if(value.api_schema_version!=="1.0"||value.result.api_schema_version!=="1.0")return "Unsupported action-search schema.";if(value.run.run_id!==runId||value.run.run_type!=="action_search")return "Selected run identity mismatch.";if(value.run.snapshot_id!==snapshot.snapshot_id||value.result.provenance.snapshot_id!==snapshot.snapshot_id||value.result.provenance.canonical_sha256!==snapshot.canonical_sha256)return "Search provenance does not match the active snapshot.";return null}
const orderings:readonly ActionOrdering[]=["standalone_trade","standalone_chain","standalone_acquisition","trade_then_acquisition","acquisition_then_trade","chain_then_acquisition","multiple_acquisitions"];
function aborted(reason:unknown){return reason instanceof DOMException&&reason.name==="AbortError"}function message(reason:unknown,fallback:string){return reason instanceof ApiError?reason.message:fallback}function label(value:string){return value.replaceAll("_"," ").replace(/\b\w/g,letter=>letter.toUpperCase())}function short(value:string){return value.length>18?`${value.slice(0,8)}…${value.slice(-6)}`:value}function formatPercent(value:number, digits=1){return `${(value*100).toFixed(digits)}%`}function formatDate(value:string){return new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(new Date(value))}
