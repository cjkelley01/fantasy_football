import {formatPairedProbabilityPoints} from "./lib/pairedProbability";
import {useEffect,useMemo,useRef,useState} from "react";
import {ArrowDown,ArrowLeftRight,ChevronDown,ChevronUp,FlaskConical,Lock,RefreshCw,RotateCcw,Search,ShieldAlert,Trash2} from "lucide-react";
import {PlayerIdentity} from "./PlayerIdentity";
import {positionName} from "./SimulationCenter";
import {ProjectedTradeResult} from "./ProjectedTradeResult";
import {SavedDecisionSummary,SavedTeamImpact} from "./SavedDecisionSummary";
import {RetainedTransactionFreshness} from "./RetainedTransactionFreshness";
import {sameSavedBuild} from "./lib/savedResultIdentity";
import type {BackgroundRunRecord} from "./types/api";
import {api,ApiError} from "./lib/api";
import type {BackgroundManualScenarioResultSummary,ProjectedScenarioResult,ManualScenarioRequest,PlayerSummary,ProtectedPlayerInput,RosterChangeInput,SnapshotSummary,TeamLineupResult,TeamScenarioResult} from "./types/api";

export interface DraftTransfer {readonly player_id:number;readonly from_team_id:number;readonly to_team_id:number}
export interface DraftStep {readonly step_id:string;readonly timing?:"earliest"|"selected";readonly selectedWeek?:number;readonly transfers:readonly DraftTransfer[]}
export interface DiscoveryDraft {
  readonly teamId: number;
  readonly counterpartyId: number;
  readonly step: DraftStep;
}
export interface DraftReplay {readonly ownership:ReadonlyMap<number,number>;readonly changes:readonly RosterChangeInput[]}
type Settings={masterSeed:number;paths:number;confidence:number;targetHalfWidth:number;irPolicy:"projection_based"|"strict";waiverBoundary:"unresolved"|"modeled_weekly_v1";baseStddev:number;projectionScale:number};
const defaults:Settings={masterSeed:20261030,paths:100,confidence:.95,targetHalfWidth:.1,irPolicy:"projection_based",waiverBoundary:"modeled_weekly_v1",baseStddev:3,projectionScale:.35};

export function replayDraft(snapshot:SnapshotSummary,steps:readonly DraftStep[]):DraftReplay{
  const players=new Set(snapshot.players.map(item=>item.player_id)),teams=new Set(snapshot.teams.map(item=>item.team_id)),original=new Map<number,number>();for(const assignment of snapshot.roster_assignments){if(!players.has(assignment.player_id))throw new Error(`Roster assignment references unknown player ${assignment.player_id}.`);if(!teams.has(assignment.team_id))throw new Error(`Roster assignment references unknown team ${assignment.team_id}.`);if(original.has(assignment.player_id))throw new Error(`Player ${assignment.player_id} has duplicate roster assignments.`);original.set(assignment.player_id,assignment.team_id)}const current=new Map(original),stepIds=new Set<string>();
  for(const step of steps){if(!step.step_id||stepIds.has(step.step_id))throw new Error(`Draft step identity ${step.step_id||"<empty>"} is invalid or duplicated.`);stepIds.add(step.step_id);if(!step.transfers.length)throw new Error(`Draft step ${step.step_id} has no transfers.`);const moved=new Set<number>();for(const transfer of step.transfers){if(!Number.isInteger(transfer.player_id)||!players.has(transfer.player_id))throw new Error(`Draft step ${step.step_id} references unknown player ${transfer.player_id}.`);if(!Number.isInteger(transfer.from_team_id)||!teams.has(transfer.from_team_id))throw new Error(`Draft step ${step.step_id} has invalid source team ${transfer.from_team_id}.`);if(!Number.isInteger(transfer.to_team_id)||!teams.has(transfer.to_team_id))throw new Error(`Draft step ${step.step_id} has invalid destination team ${transfer.to_team_id}.`);if(moved.has(transfer.player_id))throw new Error(`Player ${transfer.player_id} appears more than once in draft step ${step.step_id}.`);moved.add(transfer.player_id);if(transfer.from_team_id===transfer.to_team_id)throw new Error(`Player ${transfer.player_id} cannot transfer to the same team.`);if(current.get(transfer.player_id)!==transfer.from_team_id)throw new Error(`Player ${transfer.player_id} is not owned by team ${transfer.from_team_id} at step ${step.step_id}.`);current.set(transfer.player_id,transfer.to_team_id)}}
  const changes=[...current].filter(([player,owner])=>original.get(player)!==owner).map(([player_id,to_team_id])=>({player_id,from_team_id:original.get(player_id)??null,to_team_id})).sort((a,b)=>a.player_id-b.player_id);return {ownership:current,changes};
}
export function draftStepsToRosterChanges(snapshot:SnapshotSummary,steps:readonly DraftStep[]){return replayDraft(snapshot,steps).changes}

function seasonUnavailable(snapshot: SnapshotSummary) {
  return snapshot.capabilities.some(c=>c.capability==="season_simulation" && c.status==="unsupported");
}

function supportsUntimedTrade(snapshot: SnapshotSummary): boolean {
  if (seasonUnavailable(snapshot)) return false;
  const live = snapshot.live_scoring;
  return !live || (!live.partial_week_simulation_required &&
    live.supported_simulation_week === snapshot.first_simulation_week);
}

function buildScenarioIntent(snapshot:SnapshotSummary,steps:readonly DraftStep[],protectedPlayers:readonly ProtectedPlayerInput[],scenarioId:string):ManualScenarioRequest["scenario"]{
  const replay=replayDraft(snapshot,steps),changes=replay.changes,knownPlayers=new Set(snapshot.players.map(item=>item.player_id)),knownTeams=new Set(snapshot.teams.map(item=>item.team_id)),pinIds=new Set<number>();const synchronizedPins=protectedPlayers.map(pin=>{if(!Number.isInteger(pin.player_id)||!knownPlayers.has(pin.player_id))throw new Error(`Protected selection references unknown player ${pin.player_id}.`);if(!Number.isInteger(pin.team_id)||!knownTeams.has(pin.team_id))throw new Error(`Protected selection references unknown team ${pin.team_id}.`);if(pinIds.has(pin.player_id))throw new Error(`Player ${pin.player_id} has duplicate protected selections.`);pinIds.add(pin.player_id);const owner=replay.ownership.get(pin.player_id);if(owner===undefined)throw new Error(`Protected player ${pin.player_id} is not rostered in the final draft.`);if(!knownTeams.has(owner))throw new Error(`Protected player ${pin.player_id} has invalid final owner ${owner}.`);return {player_id:pin.player_id,team_id:owner}});
  const timed = steps.some(step => step.timing !== undefined);
  if (timed && !snapshot.live_scoring?.supported_trade_weeks?.length)
    throw new Error("Effective trade timing is unavailable for this snapshot.");
  if (timed && steps.some(step => step.timing === "selected" && step.selectedWeek === undefined))
    throw new Error("Choose a scoring week for every deliberately delayed step.");
  if (!timed && !supportsUntimedTrade(snapshot))
    throw new Error("This snapshot has no supported full-week boundary for an untimed trade.");
  return {scenario_id:scenarioId,changes,...(timed?{effective_trades:steps.map(step=>({transfers:step.transfers,selected_week:step.timing==="selected"?step.selectedWeek??null:null}))}:{}),protected_players:synchronizedPins.sort((a,b)=>a.team_id-b.team_id||a.player_id-b.player_id)};
}

export function buildManualScenarioRequest(snapshot:SnapshotSummary,steps:readonly DraftStep[],protectedPlayers:readonly ProtectedPlayerInput[],settings:Settings,scenarioId:string):ManualScenarioRequest{
  if(scenarioId===`trade-lab-${snapshot.snapshot_id}`)scenarioId=`${scenarioId}-${crypto.randomUUID()}`;
  if(!scenarioId.trim())throw new Error("Scenario identity must not be empty.");if(!steps.length)throw new Error("Add at least one transaction step before evaluation.");const numeric=[settings.masterSeed,settings.paths,settings.confidence,settings.targetHalfWidth,settings.baseStddev,settings.projectionScale];if(numeric.some(value=>!Number.isFinite(value)))throw new Error("Every numerical simulation setting must be finite.");if(!Number.isInteger(settings.masterSeed))throw new Error("Master seed must be an integer.");if(!Number.isInteger(settings.paths)||settings.paths<1||settings.paths>10000)throw new Error("Path count must be an integer between 1 and 10,000.");if(settings.confidence<=0||settings.confidence>=1)throw new Error("Confidence level must be between 0 and 1.");if(settings.targetHalfWidth<=0||settings.targetHalfWidth>=1)throw new Error("Target half-width must be between 0 and 1.");if(!["projection_based","strict"].includes(settings.irPolicy)||!["unresolved","modeled_weekly_v1"].includes(settings.waiverBoundary))throw new Error("Simulation policy enum is unsupported.");if(settings.baseStddev<0||settings.projectionScale<0||(!settings.baseStddev&&!settings.projectionScale))throw new Error("The provisional Normal model requires positive dispersion.");
  const intent=buildScenarioIntent(snapshot,steps,protectedPlayers,scenarioId);
  return {api_schema_version:"1.0",snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},simulation:{master_seed:settings.masterSeed,path_count:settings.paths,first_path_index:0,ir_policy:settings.irPolicy,waiver_boundary:settings.waiverBoundary,reject_incomplete_valuations:true,require_complete:true,use_observed_current_week_lineup:Boolean(intent.effective_trades)||!snapshot.live_scoring},precision:{family_confidence_level:settings.confidence,target_half_width_probability:settings.targetHalfWidth,minimum_paths:settings.paths,maximum_paths:settings.paths,evaluation_interval_paths:settings.paths},outcome_model:{model_type:"provisional_normal",base_stddev_points:settings.baseStddev,projection_scale:settings.projectionScale},scenario:intent};
}

type TradeProps = {
  readonly snapshot: SnapshotSummary;
  readonly reopenVersion?: number;
  readonly retainedOnly?: boolean;
  readonly expectedSavedRun?: BackgroundRunRecord;
  readonly preferredRunId?: string | null;
  readonly embedded?: boolean;
  readonly managerTeamId?: number;
  readonly onValidatedResult?: (result: BackgroundManualScenarioResultSummary) => void;
  readonly discoveryDraft?: DiscoveryDraft;
  readonly clearDiscoveryDraft?: () => void;
};

export function TradeLab(props: TradeProps){
  return <TradeWorkspace key={`${props.snapshot.snapshot_id}:${props.snapshot.canonical_sha256}`} {...props}/>;
}

function TradeWorkspace({snapshot,preferredRunId,reopenVersion,embedded,managerTeamId,discoveryDraft,clearDiscoveryDraft,onValidatedResult,retainedOnly,expectedSavedRun}:TradeProps){
  const teams=[...snapshot.teams].sort((a,b)=>(a.standing??999)-(b.standing??999)||a.team_id-b.team_id),[teamA,setTeamA]=useState(managerTeamId??teams[0]?.team_id??0),[teamB,setTeamB]=useState(teams.find(team=>team.team_id!==(managerTeamId??teams[0]?.team_id))?.team_id??0),[selectedA,setSelectedA]=useState<readonly number[]>([]),[selectedB,setSelectedB]=useState<readonly number[]>([]),[steps,setSteps]=useState<readonly DraftStep[]>([]),[editingId,setEditingId]=useState<string|null>(null),[protectedPlayers,setProtected]=useState<readonly ProtectedPlayerInput[]>([]),[search,setSearch]=useState(""),[position,setPosition]=useState(""),[settings,setSettings]=useState<Settings>(defaults),[configOpen,setConfigOpen]=useState(false),[result,setResult]=useState<BackgroundManualScenarioResultSummary|null>(null),[status,setStatus]=useState("Draft not evaluated"),[error,setError]=useState<string|null>(null),[busy,setBusy]=useState(false),[stale,setStale]=useState(false),[observationNotice,setObservationNotice]=useState<string|null>(null);const revision=useRef(0),retainedRequest=useRef(0),controller=useRef<AbortController|null>(null),stepSequence=useRef(1);
  const [editorCollapsed,setEditorCollapsed]=useState(false);
  const draftSummary=useRef<HTMLHeadingElement>(null);
  const [projected,setProjected]=useState<ProjectedScenarioResult|null>(null);
  const [projecting,setProjecting]=useState(false),[projectionError,setProjectionError]=useState<string|null>(null);
  const projectionController=useRef<AbortController|null>(null);
  useEffect(()=>()=>{controller.current?.abort();projectionController.current?.abort()},[]);
  useEffect(()=>{const request=++retainedRequest.current;if(!preferredRunId)return;const abort=new AbortController();controller.current?.abort();controller.current=abort;setBusy(true);setError(null);setResult(null);setStatus("Loading retained manual-scenario result");api.manualScenarioResult(preferredRunId,abort.signal).then(value=>{if(abort.signal.aborted||request!==retainedRequest.current)return;const issue=validateResult(value,snapshot,preferredRunId,undefined,expectedSavedRun);if(issue)throw new Error(issue);onValidatedResult?.(value);setResult(value);setStale(false);setStatus("Retained evaluation loaded")}).catch(reason=>{if(request===retainedRequest.current&&!aborted(reason)){setError(message(reason));setStatus("Retained evaluation unavailable")}}).finally(()=>{if(!abort.signal.aborted&&request===retainedRequest.current)setBusy(false)});return()=>{abort.abort();if(controller.current===abort)setBusy(false)}},[preferredRunId,reopenVersion,snapshot,expectedSavedRun]);
  const editIndex=editingId===null?-1:steps.findIndex(step=>step.step_id===editingId),displaySteps=editIndex<0?steps:steps.slice(0,editIndex),ownership=useMemo(()=>replayDraft(snapshot,displaySteps).ownership,[snapshot,displaySteps]),players=new Map(snapshot.players.map(item=>[item.player_id,item])),names=new Map(snapshot.teams.map(item=>[item.team_id,item.display_name]));
  const commit=(fn:()=>void)=>{revision.current++;projectionController.current?.abort();setProjected(null);setProjecting(false);setProjectionError(null);if(busy){controller.current?.abort();setObservationNotice("Local observation stopped because the committed scenario changed. The accepted backend job may continue independently.")}setStale(Boolean(result));setError(null);setBusy(false);fn()};
  const applySteps=(next:readonly DraftStep[])=>{try{replayDraft(snapshot,next)}catch(reason){setError(message(reason));return false}commit(()=>{setSteps(next);if(!next.length)setEditorCollapsed(false)});return true};
  const selectTeams=(side:"a"|"b",value:number)=>{setError(null);if(side==="a"){setTeamA(value);if(value===teamB)setTeamB(teams.find(team=>team.team_id!==value)?.team_id??0);setSelectedA([])}else{setTeamB(value);if(value===teamA)setTeamA(teams.find(team=>team.team_id!==value)?.team_id??0);setSelectedB([])}};
  const saveStep=()=>{if(!selectedA.length&&!selectedB.length){setError("Select at least one player for the exchange.");return}const transfers=[...selectedA.map(player_id=>({player_id,from_team_id:teamA,to_team_id:teamB})),...selectedB.map(player_id=>({player_id,from_team_id:teamB,to_team_id:teamA}))],stepId=editingId??`step-${stepSequence.current}`,step:DraftStep={timing:timed?"earliest":undefined,...steps.find(item=>item.step_id===stepId),step_id:stepId,transfers},next=editingId===null?[...steps,step]:steps.map(item=>item.step_id===editingId?step:item);if(applySteps(next)){if(editingId===null)stepSequence.current++;setEditingId(null);setSelectedA([]);setSelectedB([]);draftSummary.current?.focus()}};
  const startEdit=(step:DraftStep)=>{const first=step.transfers[0];setEditorCollapsed(false);setEditingId(step.step_id);setTeamA(first.from_team_id);setTeamB(first.to_team_id);setSelectedA(step.transfers.filter(item=>item.from_team_id===first.from_team_id).map(item=>item.player_id));setSelectedB(step.transfers.filter(item=>item.from_team_id===first.to_team_id).map(item=>item.player_id));setError(null)};
  const cancelEdit=()=>{setEditingId(null);setSelectedA([]);setSelectedB([]);setError(null)};
  const evaluate=async()=>{const currentRevision=revision.current,abort=new AbortController();controller.current?.abort();controller.current=abort;setBusy(true);setError(null);setStatus("Submitting explicit final-state scenario");try{const request=buildManualScenarioRequest(snapshot,steps,protectedPlayers,settings,`trade-lab-${snapshot.snapshot_id}`);
    const submitted=await api.submitManualScenario(request,abort.signal);if(submitted.run_type!=="manual_scenario")throw new Error("Background submission returned the wrong run type.");let run=await api.run(submitted.run_id,abort.signal);while(["queued","running","cancel_requested"].includes(run.status)){if(abort.signal.aborted||currentRevision!==revision.current)return;setStatus(run.status==="queued"?"Queued for local analysis":"Evaluating matched paths");await delay(250,abort.signal);run=await api.run(submitted.run_id,abort.signal)}if(run.status!=="completed"||!run.result_available)throw new Error(run.error_message??`Scenario ended as ${run.status}.`);const value=await api.manualScenarioResult(run.run_id,abort.signal),issue=validateResult(value,snapshot,run.run_id,request.scenario.scenario_id);if(issue)throw new Error(issue);if(abort.signal.aborted||currentRevision!==revision.current)return;onValidatedResult?.(value);setResult(value);setStale(false);setStatus("Evaluation complete")}catch(reason){if(!abort.signal.aborted&&!aborted(reason)&&currentRevision===revision.current){setError(message(reason));setStatus("Evaluation failed")}}finally{if(!abort.signal.aborted&&currentRevision===revision.current)setBusy(false)}};
  const tradeWeeks = snapshot.live_scoring?.supported_trade_weeks ?? [];
  const playerWeeks = new Map(snapshot.live_scoring?.player_earliest_trade_weeks ?? []);
  const canTime = tradeWeeks.length > 0;
  const canScoreTimed = !seasonUnavailable(snapshot) && snapshot.live_scoring?.current_week_execution_available === true;
  const timed = steps.some(step => step.timing !== undefined);
  const untimedSupported = supportsUntimedTrade(snapshot);
  let precedingWeek = snapshot.first_simulation_week;
  const timings = steps.map(step => {
    const involved = step.transfers.map(move => playerWeeks.get(move.player_id));
    const earliest = involved.some(week => week === undefined)
      ? undefined : Math.max(precedingWeek, ...involved.map(week => week!));
    const effective = step.timing === "selected" ? step.selectedWeek : earliest;
    const valid = earliest !== undefined && effective !== undefined &&
      effective >= earliest && tradeWeeks.includes(effective);
    if (valid) precedingWeek = effective;
    return {earliest, effective, valid};
  });
  const changeTiming = (id: string, timing: "earliest" | "selected", selectedWeek?: number) => {
    commit(() => setSteps(steps.map(step =>
      step.step_id === id ? {...step, timing, selectedWeek} : step
    )));
  };
  const canProject = timed ? canTime && timings.every(timing => timing.valid) : untimedSupported;
  const analyzeSeason = async () => {
    const abort = new AbortController();
    projectionController.current?.abort();
    projectionController.current = abort;
    setProjecting(true);
    setProjected(null);
    setProjectionError(null);
    try {
      const intent = buildScenarioIntent(snapshot, steps, protectedPlayers, `trade-projected-${crypto.randomUUID()}`);
      const value = await api.projectedScenario(snapshot, intent, {
        ir_policy: settings.irPolicy, waiver_boundary: settings.waiverBoundary,
      }, abort.signal);
      if (abort.signal.aborted) return;
      if (value.scenario_id !== intent.scenario_id || [value.baseline,value.hypothetical].some(season =>
        season.snapshot_id !== snapshot.snapshot_id || season.canonical_sha256 !== snapshot.canonical_sha256))
        throw new Error("Projected comparison returned a different draft or snapshot.");
      setProjected(value);
    } catch (reason) {
      if (!abort.signal.aborted) setProjectionError(message(reason));
    } finally {
      if (!abort.signal.aborted) setProjecting(false);
    }
  };
  const canEvaluate = timed ? canTime && canScoreTimed && timings.every(timing => timing.valid) : untimedSupported;
  const clear=()=>commit(()=>{setEditorCollapsed(false);setSteps([]);setEditingId(null);setSelectedA([]);setSelectedB([]);setProtected([]);setResult(null);setStale(false);setObservationNotice(null);setStatus("Draft not evaluated")});
  const builderFocus=useRef<HTMLElement>(null);
  useEffect(()=>{
    if (editingId!==null) builderFocus.current?.focus();
  },[editingId]);
  const exchange=(step:DraftStep)=>{
    const sendingTeams=[...new Set(step.transfers.map(move=>move.from_team_id))];
    return <div className="exchange-directions">{sendingTeams.map(from=>{
      const moves=step.transfers.filter(move=>move.from_team_id===from);
      return <p key={from}><strong>{names.get(from)} to {names.get(moves[0].to_team_id)}</strong>
        <span>{moves.map(move=>playerName(players,move.player_id)).join(", ")}</span></p>;
    })}</div>;
  };
  const draftHeading = useRef<HTMLHeadingElement>(null);
  const acceptDiscoveredExchange = (draft: DiscoveryDraft) => {
    if (!applySteps([draft.step])) return;
    retainedRequest.current++;
    controller.current?.abort();
    setTeamA(draft.teamId);
    setTeamB(draft.counterpartyId);
    setSelectedA([]);
    setSelectedB([]);
    setEditingId(null);
    setProtected([]);
    setSettings(defaults);
    setResult(null);
    setStale(false);
    setEditorCollapsed(true);
    setStatus("Discovered exchange loaded. Review or edit it before evaluating.");
    clearDiscoveryDraft?.();
    draftHeading.current?.focus();
  };
  const seenOffer = useRef<DiscoveryDraft | undefined>(undefined);
  const hasDraftWork = steps.length>0 || selectedA.length>0 || selectedB.length>0 ||
    protectedPlayers.length>0 || Boolean(result || projected) || settings!==defaults || busy || projecting;
  useEffect(()=>{
    if (!discoveryDraft || seenOffer.current===discoveryDraft) return;
    seenOffer.current=discoveryDraft;
    if (!hasDraftWork) acceptDiscoveredExchange(discoveryDraft);
  },[discoveryDraft,hasDraftWork]);
  const editor = <div className="decision-editor">
      {steps.length>0 && <button type="button" className="workspace-action" aria-expanded={!editorCollapsed}
        aria-controls="trade-roster-editor" onClick={()=>setEditorCollapsed(value=>!value)}>
        {editorCollapsed?"Open roster editor":"Hide roster editor"}
      </button>}
      <div id="trade-roster-editor" hidden={editorCollapsed}><section className="trade-builder" tabIndex={-1} ref={builderFocus} aria-label="Two-team trade builder"><RosterPanel side="a" teamId={teamA} otherTeamId={teamB} teams={teams} snapshot={snapshot} ownership={ownership} selected={selectedA} setSelected={setSelectedA} protectedPlayers={protectedPlayers} setProtected={value=>commit(()=>setProtected(value))} search={search} setSearch={setSearch} position={position} setPosition={setPosition} onTeam={value=>selectTeams("a",value)}/><div className="exchange-core"><ArrowLeftRight/><div aria-live="polite"><strong>{editingId?`Editing step ${editIndex+1}`:`Drafting step ${steps.length+1}`}</strong>{editingId && <span> / {steps.length} saved steps</span>}</div><div className="trade-staged-sides">
        <div><b>{names.get(teamA)} sends</b><span>{selectedA.length ? namesFor(players,selectedA) : "No players selected"}</span></div>
        <div><b>{names.get(teamB)} sends</b><span>{selectedB.length ? namesFor(players,selectedB) : "No players selected"}</span></div>
      </div><button className="primary-button" onClick={saveStep} disabled={!selectedA.length&&!selectedB.length}>{editingId?"Save transaction step":"Add transaction step"}</button>{editingId&&<button onClick={cancelEdit}>Cancel edit</button>}</div><RosterPanel side="b" teamId={teamB} otherTeamId={teamA} teams={teams} snapshot={snapshot} ownership={ownership} selected={selectedB} setSelected={setSelectedB} protectedPlayers={protectedPlayers} setProtected={value=>commit(()=>setProtected(value))} search={search} setSearch={setSearch} position={position} setPosition={setPosition} onTeam={value=>selectTeams("b",value)}/></section></div>
    </div>;
  if (retainedOnly) return <div className="trade-lab">{result && !stale
    ? <SavedTradeDecision snapshot={snapshot} summary={result}/>
    : <p role={error?"alert":"status"}>{error ?? status}</p>}</div>;
  return <div className="trade-lab">
    {embedded ? <header className="transaction-task"><h2 ref={draftHeading} tabIndex={-1}>Build the exchange</h2>
      <p>Choose players, verify the effective week, and compare with the unchanged season.</p></header> :
      <header className="trade-mast"><div><h1>Build the exchange. See the whole league move.</h1>
        <p>Choose players, verify the effective week, and compare with the unchanged season.</p></div>
        <div className="trade-boundary"><ShieldAlert/><span><strong>What-if only</strong>No ESPN execution or trade acceptance is implied.</span></div>
      </header>}
    {discoveryDraft && <section className="transaction-offer" aria-label="Discovered exchange">
      <h3>Discovered exchange</h3>
      <p>Review the proposed replacement before loading this exchange.</p>
      {exchange(discoveryDraft.step)}
      <p>{discoveryDraft.step.selectedWeek===undefined?"Structural starting-roster edit":`Effective week ${discoveryDraft.step.selectedWeek}`}</p>
      {hasDraftWork &&
        <p>Loading this exchange replaces the current draft, clears its evaluation, and resets its settings.</p>}
      <button type="button" className="primary-button" onClick={()=>acceptDiscoveredExchange(discoveryDraft)}>{hasDraftWork?"Replace draft":"Load exchange"}</button>
      <button type="button" onClick={()=>{clearDiscoveryDraft?.();draftHeading.current?.focus();}}>Keep current draft</button>
    </section>}

    <div className="decision-flow">
    {steps.length===0 && !discoveryDraft && editor}
    <section className="trade-timeline"><header><div><span className="overline">Committed draft</span><h2 ref={draftSummary} tabIndex={-1}>{steps.length?`${steps.length} transaction step${steps.length===1?"":"s"}`:"No transaction steps yet"}</h2></div><p>Timed steps use the verified transaction boundary. Untimed steps evaluate aggregate starting-roster changes.</p></header>{steps.length?<ol>{steps.map((step,index)=><li key={step.step_id} className={editingId===step.step_id?"editing":""}><i>{index+1}</i><div>{exchange(step)}
      {!timed && <small>Structural starting-roster edit</small>}</div><span className="step-controls"><button aria-label={`Move step ${index+1} earlier`} disabled={!index||editingId!==null} onClick={()=>applySteps(move(steps,index,index-1))}><ChevronUp/></button><button aria-label={`Move step ${index+1} later`} disabled={index===steps.length-1||editingId!==null} onClick={()=>applySteps(move(steps,index,index+1))}><ChevronDown/></button><button aria-label={`Edit step ${index+1}`} disabled={editingId!==null&&editingId!==step.step_id} onClick={()=>startEdit(step)}>Edit</button><button aria-label={`Remove step ${index+1}`} disabled={editingId!==null} onClick={()=>applySteps(steps.filter(item=>item.step_id!==step.step_id))}><Trash2/></button></span>{index<steps.length-1&&<ArrowDown/>}</li>)}</ol>:<p className="trade-empty">Select players from either roster and add the exchange as a step.</p>}</section>
    <div className="decision-evaluation">
    {canTime && steps.length > 0 && !timed && <button disabled={editingId !== null}
      onClick={() => commit(() => setSteps(steps.map(step => ({...step, timing:"earliest"}))))}>
      Use effective timing
    </button>}
    {timed && untimedSupported && <button disabled={editingId !== null}
      onClick={() => commit(() => setSteps(steps.map(step => ({...step, timing:undefined, selectedWeek:undefined}))))}>
      Use untimed full-week trade
    </button>}
    {!timed && !untimedSupported && steps.length > 0 && <p>{canTime
      ? "Choose effective timing to simulate a trade on this snapshot."
      : "This snapshot has no supported trade execution boundary."}</p>}
    {timed && steps.map((step, index) => {
      const {earliest, effective, valid} = timings[index];
      const selected = step.timing === "selected";
      return <fieldset key={step.step_id} className="trade-timing">
        <legend>Step {index + 1} timing</legend>
        <div className="trade-timing-options" role="group" aria-label={`Step ${index + 1} effective timing`}>
          <button type="button" aria-pressed={!selected}
            onClick={() => changeTiming(step.step_id, "earliest", step.selectedWeek)}>Earliest eligible</button>
          <button type="button" aria-pressed={selected}
            onClick={() => changeTiming(step.step_id, "selected",
              step.selectedWeek !== undefined && earliest !== undefined && step.selectedWeek >= earliest && tradeWeeks.includes(step.selectedWeek)
                ? step.selectedWeek : earliest)}>Selected week</button>
        </div>
        {selected && <label>Scoring week<select value={step.selectedWeek ?? ""}
          onChange={event => changeTiming(step.step_id, "selected", Number(event.target.value))}>
          {!tradeWeeks.includes(step.selectedWeek ?? -1) && <option value="">Choose a supported week</option>}
          {tradeWeeks.map(week => <option key={week} value={week} disabled={earliest === undefined || week < earliest}>Week {week}</option>)}
        </select></label>}
        <p>{valid ? `Effective week ${effective}` : earliest === undefined
          ? snapshot.live_scoring?.trade_timing_limitation ?? "Trade eligibility is unresolved for at least one player."
          : `Choose a supported week at or after week ${earliest}.`}</p>
      </fieldset>;
    })}
    {timed && steps.length > 0 && <p>Analysis assumes immediate hypothetical approval, including commissioner intervention.</p>}
    {timed && canTime && !canScoreTimed && <p role="status">
      Monte Carlo unavailable. {snapshot.live_scoring?.current_week_limitations?.join(" ")}
    </p>}
    <section className="analytics-panel" aria-labelledby="projected-trade-title">
      <h2 id="projected-trade-title">Projected season comparison</h2>
      <p>Compare two projected seasons with evolving rosters and postseason play.</p>
      <button className="primary-button" disabled={!canProject||!steps.length||editingId!==null||projecting}
        onClick={()=>void analyzeSeason()}>{projecting?"Evaluating trade...":"Evaluate Trade"}</button>
      {projectionError&&<p role="alert">{projectionError}</p>}
      {projected&&<ProjectedTradeResult snapshot={snapshot} result={projected} decisionFirst/>}
    <div className="evaluation-console"><header><div><h3>Probability refinement</h3></div><button onClick={()=>setConfigOpen(value=>!value)}>{configOpen?"Hide":"Inspect"} settings</button></header>{configOpen&&<SettingsForm value={settings} onChange={value=>commit(()=>setSettings(value))}/>} {observationNotice&&<p className="observation-notice">{observationNotice}</p>}<div className="evaluation-actions"><span aria-live="polite" className={error?"evaluation-error":""}>{busy&&<RefreshCw/>}{error??(stale?"Committed scenario or evaluation settings changed · previous result is stale":result&&(selectedA.length||selectedB.length)?"Temporary player selection is not part of the completed analysis.":status)}</span><button onClick={clear}><RotateCcw/>Reset</button><button disabled={busy||!steps.length||editingId!==null||!canEvaluate} onClick={()=>void evaluate()}><FlaskConical/>{busy?"Evaluating...":"Explore probabilities"}</button></div></div>
    {result&&!stale&&<ScenarioAnalysis snapshot={snapshot} summary={result}/>}</section></div>
    {steps.length>0 && editor}
    </div></div>;
}

function RosterPanel({side,teamId,otherTeamId,teams,snapshot,ownership,selected,setSelected,protectedPlayers,setProtected,search,setSearch,position,setPosition,onTeam}:{side:"a"|"b";teamId:number;otherTeamId:number;teams:SnapshotSummary["teams"];snapshot:SnapshotSummary;ownership:ReadonlyMap<number,number>;selected:readonly number[];setSelected:(ids:readonly number[])=>void;protectedPlayers:readonly ProtectedPlayerInput[];setProtected:(pins:readonly ProtectedPlayerInput[])=>void;search:string;setSearch:(value:string)=>void;position:string;setPosition:(value:string)=>void;onTeam:(id:number)=>void}){
  const slotNames=new Map(snapshot.league_structure?.lineup_slot_capacities.map(([id,,name])=>[id,name])??[]),positions=[...new Set(snapshot.players.flatMap(player=>player.eligible_lineup_slot_ids.map(id=>slotNames.get(id))).filter(Boolean))] as string[],roster=snapshot.players.filter(player=>ownership.get(player.player_id)===teamId).filter(player=>(!search||(player.display_name??`Player ${player.player_id}`).toLowerCase().includes(search.toLowerCase()))&&(!position||player.eligible_lineup_slot_ids.some(id=>slotNames.get(id)===position))).sort((a,b)=>(a.display_name??"").localeCompare(b.display_name??"")||a.player_id-b.player_id);
  return <article className="roster-panel"><header><span>Team {side.toUpperCase()}</span><select aria-label={`Team ${side.toUpperCase()}`} value={teamId} onChange={event=>onTeam(Number(event.target.value))}>{teams.filter(team=>team.team_id!==otherTeamId).map(team=><option key={team.team_id} value={team.team_id}>{team.display_name}</option>)}</select></header><div className="roster-tools"><label><Search/><input aria-label={`Search team ${side.toUpperCase()} roster`} placeholder="Find player" value={search} onChange={event=>setSearch(event.target.value)}/></label><select aria-label={`Filter team ${side.toUpperCase()} roster by position`} value={position} onChange={event=>setPosition(event.target.value)}><option value="">All positions</option>{positions.map(item=><option key={item}>{item}</option>)}</select></div><div className="roster-list">{roster.map(player=>{const checked=selected.includes(player.player_id),pin=protectedPlayers.some(item=>item.team_id===teamId&&item.player_id===player.player_id);return <div key={player.player_id} className={checked?"selected":""}><button aria-pressed={checked} onClick={()=>setSelected(checked?selected.filter(id=>id!==player.player_id):[...selected,player.player_id])}><PlayerIdentity name={player.display_name??`Player ${player.player_id}`} position={positionName(player.default_position_id)} nflTeam={player.nfl_team_abbreviation} injuryStatus={player.injury_status}/><span>{checked?"Sending":"Select"}</span></button><button className={pin?"pin active":"pin"} aria-label={`${pin?"Unprotect":"Protect"} ${playerName(new Map([[player.player_id,player]]),player.player_id)}`} aria-pressed={pin} title="Protect from automatic roster completion removal" onClick={()=>setProtected(pin?protectedPlayers.filter(item=>!(item.team_id===teamId&&item.player_id===player.player_id)):[...protectedPlayers,{team_id:teamId,player_id:player.player_id}])}><Lock/></button></div>})}{!roster.length&&<p>No matching rostered players.</p>}</div></article>;
}


function SettingsForm({value,onChange}:{value:Settings;onChange:(value:Settings)=>void}){const number=(key:keyof Settings)=>(event:React.ChangeEvent<HTMLInputElement>)=>onChange({...value,[key]:Number(event.target.value)});return <div className="scenario-settings"><p><strong>Provisional Normal outcome model.</strong> These are explicit runtime settings, not league rules or calibrated certainty.</p><label>Master seed<input type="number" value={value.masterSeed} onChange={number("masterSeed")}/></label><label>Matched paths<input type="number" min="1" max="10000" value={value.paths} onChange={number("paths")}/></label><label>Family confidence<input type="number" step=".01" value={value.confidence} onChange={number("confidence")}/></label><label>Target half-width<input type="number" step=".01" value={value.targetHalfWidth} onChange={number("targetHalfWidth")}/></label><label>IR policy<select value={value.irPolicy} onChange={event=>onChange({...value,irPolicy:event.target.value as Settings["irPolicy"]})}><option value="projection_based">Projection-based assumption</option><option value="strict">Strict evidence</option></select></label><label>Waiver boundary<select value={value.waiverBoundary} onChange={event=>onChange({...value,waiverBoundary:event.target.value as Settings["waiverBoundary"]})}><option value="modeled_weekly_v1">Modeled weekly V1</option><option value="unresolved">Unresolved</option></select></label><label>Base standard deviation<input type="number" step=".1" min="0" value={value.baseStddev} onChange={number("baseStddev")}/></label><label>Projection scale<input type="number" step=".05" min="0" value={value.projectionScale} onChange={number("projectionScale")}/></label></div>}

function SavedTradeDecision({snapshot,summary}:{snapshot:SnapshotSummary;summary:BackgroundManualScenarioResultSummary}) {
  const {result,run,proposed_scenario:proposal}=summary;
  const steps=proposal?.effective_trades?.length?proposal.effective_trades:
    proposal?.changes.length?[{transfers:proposal.changes,selected_week:null}]:[];
  const teams=[...new Set(steps.flatMap(step=>step.transfers.flatMap(move=>
    [move.from_team_id,move.to_team_id].filter(id=>id!==null))))];
  const participants=teams.length?teams:result.affected_team_ids;
  const mixed=result.mixed_plan;
  const name=(id:number)=>snapshot.teams.find(team=>team.team_id===id)?.display_name ?? `Team ${id}`;
  const players=new Map(snapshot.players.map(player=>[player.player_id,player]));
  const coverage=result.matched_path_count===result.provenance.requested_path_count;
  return <>
    <SavedDecisionSummary
      move={mixed?<><p>Week {snapshot.first_simulation_week}. {mixed.failed_claim_index===null?
        "All nominated claims succeed in this branch.":`Claim ${mixed.failed_claim_index+1} fails in this branch. Other claims succeed conditionally.`}</p>
        <ol aria-label="Exact ordered plan">{mixed.plan.actions.map((action,index)=><li key={index}>
        <strong>Action {index+1}: {action.kind}</strong>
        {index===mixed.failed_claim_index && " (claim failed; linked drop skipped)"}
        {action.kind==="trade" ? ` / ${name(action.partner_id!)} / Send ${(action.outgoing??[]).map(id=>playerName(players,id)).join(", ")} / Receive ${(action.incoming??[]).map(id=>playerName(players,id)).join(", ")}` :
          ` / ${playerName(players,action.player_id!)}${action.drop_id!=null?` / Drop ${playerName(players,action.drop_id)}`:""}${action.slot_id!=null?` / Slot ${action.slot_id}`:""}`}
      </li>)}</ol></>:steps.length?<ol aria-label="Manager-selected transfers">{steps.map((step,index)=><li key={index}>
        <strong>{step.selected_week===null?`Step ${index+1}`:`Step ${index+1}, selected week ${step.selected_week}`}</strong>
        <ul>{step.transfers.map(move=><li key={move.player_id}>
          {playerName(players,move.player_id)}: {move.from_team_id===null?"Free-agent pool":name(move.from_team_id)}
          {" to "}{move.to_team_id===null?"Free-agent pool":name(move.to_team_id)}
        </li>)}</ul>
      </li>)}</ol>:<p>The original proposed exchange is unavailable. Affected teams alone do not identify the selected transfers.</p>}
      impact={<>
        <h4>Engine-added roster completion</h4>
        <div className="completion-strip"><Completion title="Forced drops" ids={result.forced_drop_player_ids} players={players}/>
          <Completion title="Automatic additions" ids={result.automatic_addition_player_ids} players={players}/></div>
        {participants.map(id=>{
          const lineup=result.lineup_explanations.find(row=>row.team_id===id);
          return <section key={id} aria-label={`${name(id)} consequences`}>
            <SavedTeamImpact name={name(id)} impact={result.matched_path_count>0?result.teams.find(row=>row.team_id===id):undefined}/>
            {mixed && result.mixed_plan_impacts?.filter(row=>row.team_id===id).map(row=><p key={id}>
              Current-week lineup points {row.current_week_delta?.toFixed(2)??"unavailable"} /
              Remaining-season roster value {row.remaining_season_delta?.toFixed(2)??"unavailable"}.
            </p>)}
            <p>{name(id)} projected lineup: {lineup?lineup.changed_scoring_weeks.length
              ?`Changes in weeks ${lineup.changed_scoring_weeks.join(", ")}. See the weekly breakdown below.`
              :"No changes in the retained lineup comparison.":"Evidence unavailable."}</p>
          </section>;
        })}
      </>}
      interpretation={<p>{mixed && "Projected-optimal full-week lineups. Results apply only to the selected claim outcome. "}Before uses the unchanged roster. After uses the completed hypothetical roster.
        This paired comparison estimates directional impact for this exchange. Comparative ranking was not performed.</p>}
      trust={<>
        <p>Evaluation coverage: {result.matched_path_count.toLocaleString()} of {result.provenance.requested_path_count.toLocaleString()}
          {" "}requested paths matched ({coverage?"complete":"incomplete"}). Candidate search coverage: not applicable.</p>
        <p>Achieved {mixed?"mixed-plan":"manual-trade"} precision: unverified. Paired intervals describe Monte Carlo sampling uncertainty.</p>
        <RetainedTransactionFreshness runId={run.run_id} requestSha={run.request_sha256}
          snapshotId={snapshot.snapshot_id} canonicalSha={snapshot.canonical_sha256}/>
      </>}
      unresolved={<p>The provisional {result.provenance.model_id} outcome model does not establish predictive accuracy or trade acceptance.
        Engine-added moves are hypothetical. FantasyOS did not submit this trade to ESPN.</p>}/>
    <details className="transaction-retained"><summary>{mixed?"Advanced plan and weekly lineup details":"Advanced trade and weekly lineup details"}</summary>
      {mixed && <p>Checked branch {mixed.checked_plan_sha256}. {result.mixed_plan_state_sha256?.length??0} ordered state identities retained.</p>}
      <ScenarioAnalysis snapshot={snapshot} summary={summary}/>
    </details>
  </>;
}

function ScenarioAnalysis({snapshot,summary}:{snapshot:SnapshotSummary;summary:BackgroundManualScenarioResultSummary}){const result=summary.result,players=new Map(snapshot.players.map(item=>[item.player_id,item])),affected=new Set(result.affected_team_ids);return <section className="scenario-analysis"><header><div><span className="overline">Completed final-state evaluation</span><h2>League-wide paired impact</h2><p>{result.matched_path_count.toLocaleString()} matched paths · provisional {result.provenance.model_id} model</p></div><span className="scenario-identity">Scenario {short(result.scenario_sha256)}</span></header>{result.matched_path_count<result.provenance.requested_path_count &&
  <p className="runtime-caveat">Incomplete path coverage: {result.matched_path_count.toLocaleString()} of {result.provenance.requested_path_count.toLocaleString()} requested paths matched.</p>}
  <p>Before uses the unchanged roster. After uses the completed hypothetical roster.</p>
  <p>Changes are in percentage points. Paired intervals describe sampling uncertainty. If an interval includes zero, the direction of that change is inconclusive.</p>
  {affected.size>0 && <h3>Affected teams</h3>}
  <div className="participant-comparisons trade-paired-comparison" aria-label="Affected team impacts">
    {result.teams.filter(team=>affected.has(team.team_id)).map(team=><article key={team.team_id}>
      <h4>{snapshot.teams.find(row=>row.team_id===team.team_id)?.display_name ?? `Team ${team.team_id}`}</h4>
      <dl>{([["Championship probability",team.championship],["Playoff qualification",team.playoff_qualification]] as const).map(([label,metric])=>
        <div key={label}><dt>{label}</dt><dd>{percent(metric.baseline_probability)} to {percent(metric.scenario_probability)}
          <small>{formatPairedProbabilityPoints(metric.difference_probability_points)} pp / Paired interval {formatPairedProbabilityPoints(metric.interval_lower_probability_points)} to {formatPairedProbabilityPoints(metric.interval_upper_probability_points)} pp</small>
          {metric.interval_lower_probability_points<=0 && metric.interval_upper_probability_points>=0 && <small>Direction inconclusive</small>}
        </dd></div>)}</dl>
    </article>)}
  </div>
  <details><summary>All-team probability comparison</summary><ImpactPlot snapshot={snapshot} teams={result.teams} affected={affected}/></details><div className="completion-strip"><Completion title="Forced drops" ids={result.forced_drop_player_ids} players={players}/><Completion title="Automatic additions" ids={result.automatic_addition_player_ids} players={players}/></div>{result.lineup_explanations.length>0?<LineupExplanations snapshot={snapshot} rows={result.lineup_explanations}/>:<p>Weekly lineup comparisons are unavailable for this result.</p>}{result.assumptions.length>0&&<details className="analysis-assumptions" open><summary>Engine assumptions and limitations</summary><ul>{result.assumptions.map(item=><li key={item}>{item}</li>)}</ul><p>Intervals quantify Monte Carlo sampling uncertainty, not outcome-model uncertainty. Automatic completion is engine behavior, not a user-selected or ESPN-submitted action.</p></details>}</section>}
function ImpactPlot({snapshot,teams,affected}:{snapshot:SnapshotSummary;teams:readonly TeamScenarioResult[];affected:ReadonlySet<number>}){const extent=Math.max(1,...teams.flatMap(team=>[Math.abs(team.championship.interval_lower_probability_points),Math.abs(team.championship.interval_upper_probability_points),Math.abs(team.playoff_qualification.interval_lower_probability_points),Math.abs(team.playoff_qualification.interval_upper_probability_points)]));return <div className="scenario-impacts"><h3>Championship probability</h3>{teams.map(team=><ImpactRow key={`c-${team.team_id}`} team={team} metric={team.championship} snapshot={snapshot} extent={extent} affected={affected.has(team.team_id)}/>)}<h3>Playoff qualification</h3>{teams.map(team=><ImpactRow key={`p-${team.team_id}`} team={team} metric={team.playoff_qualification} snapshot={snapshot} extent={extent} affected={affected.has(team.team_id)}/>)}</div>}
function ImpactRow({team,metric,snapshot,extent,affected}:{team:TeamScenarioResult;metric:TeamScenarioResult["championship"];snapshot:SnapshotSummary;extent:number;affected:boolean}){const low=50+metric.interval_lower_probability_points/extent*50,high=50+metric.interval_upper_probability_points/extent*50,point=50+metric.difference_probability_points/extent*50,name=snapshot.teams.find(item=>item.team_id===team.team_id)?.display_name??`Team ${team.team_id}`;return <div className={affected?"impact-row affected":"impact-row"} role="group" aria-label={`${name}: ${percent(metric.baseline_probability)} to ${percent(metric.scenario_probability)}, ${formatPairedProbabilityPoints(metric.difference_probability_points)} probability points, interval ${formatPairedProbabilityPoints(metric.interval_lower_probability_points)} to ${formatPairedProbabilityPoints(metric.interval_upper_probability_points)}`}><b>{name}</b><span>{percent(metric.baseline_probability)} → {percent(metric.scenario_probability)}</span><i aria-hidden="true"><em className="zero"/><em className="interval" style={{left:`${low}%`,width:`${Math.max(0,high-low)}%`}}/><em className="point" style={{left:`${point}%`}}/></i><strong>{formatPairedProbabilityPoints(metric.difference_probability_points)} pp<small>CI {formatPairedProbabilityPoints(metric.interval_lower_probability_points)} to {formatPairedProbabilityPoints(metric.interval_upper_probability_points)} pp</small></strong></div>}
function Completion({title,ids,players}:{title:string;ids:readonly number[];players:ReadonlyMap<number,PlayerSummary>}){return <article><span>{title}</span><strong>{ids.length?ids.map(id=>playerName(players,id)).join(", "):"None"}</strong></article>}
function LineupExplanations({snapshot,rows}:{snapshot:SnapshotSummary;rows:readonly TeamLineupResult[]}){const names=new Map(snapshot.teams.map(item=>[item.team_id,item.display_name])),players=new Map(snapshot.players.map(item=>[item.player_id,item]));return <section className="lineup-explanations"><header><span className="overline">Projected lineup consequences</span><h3>Weekly roster and lineup changes</h3></header>{rows.map(team=><details key={team.team_id} open={team.changed_scoring_weeks.length>0}><summary>{names.get(team.team_id)??`Team ${team.team_id}`}<span>{team.changed_scoring_weeks.length?`Weeks ${team.changed_scoring_weeks.join(", ")}`:"No projected lineup change"}</span></summary><div>{team.weeks.filter(week=>team.changed_scoring_weeks.includes(week.scoring_week)).map(week=><article key={week.scoring_week}><header><strong>Week {week.scoring_week}</strong><b>{signed(week.projected_points_difference)} projected points</b></header><span>{week.baseline_projected_points.toFixed(1)} → {week.hypothetical_projected_points.toFixed(1)}</span><p><b>New starters:</b> {namesFor(players,week.hypothetical_starter_player_ids.filter(id=>!week.baseline_starter_player_ids.includes(id)))}</p><p><b>Out of the starting lineup:</b> {namesFor(players,week.baseline_starter_player_ids.filter(id=>!week.hypothetical_starter_player_ids.includes(id)))}</p><p><b>Starters:</b> {namesFor(players,week.baseline_starter_player_ids)} → {namesFor(players,week.hypothetical_starter_player_ids)}</p><p><b>Bench:</b> {namesFor(players,week.baseline_bench_player_ids)} → {namesFor(players,week.hypothetical_bench_player_ids)}</p><p><b>Reserve:</b> {namesFor(players,week.baseline_reserve_player_ids)} → {namesFor(players,week.hypothetical_reserve_player_ids)}</p><small>Vacancies {week.baseline_vacancy_count} → {week.hypothetical_vacancy_count}</small></article>)}</div></details>)}</section>}

function move<T>(items:readonly T[],from:number,to:number){const next=[...items],[item]=next.splice(from,1);next.splice(to,0,item);return next}
function playerName(players:ReadonlyMap<number,PlayerSummary>,id:number){return players.get(id)?.display_name??`Player ${id}`}
function namesFor(players:ReadonlyMap<number,PlayerSummary>,ids:readonly number[]){return ids.length?ids.map(id=>playerName(players,id)).join(", "):"None"}
function validateResult(value:BackgroundManualScenarioResultSummary,snapshot:SnapshotSummary,runId:string,scenarioId?:string,expected?:BackgroundRunRecord){
  if(expected && (value.run.request_sha256!==expected.request_sha256 || !sameSavedBuild(value.run.build,expected.build)))return "Saved scenario request or build mismatch.";
  if(value.proposed_scenario && value.proposed_scenario.scenario_id!==value.result.scenario_id)return "Proposed exchange identity mismatch.";
if(value.api_schema_version!=="1.0"||value.result.api_schema_version!=="1.0")return "Unsupported manual-scenario schema.";if(value.run.run_id!==runId||value.run.run_type!=="manual_scenario"||scenarioId!==undefined&&value.result.scenario_id!==scenarioId)return "Manual-scenario run identity mismatch.";if(value.run.snapshot_id!==snapshot.snapshot_id||value.result.provenance.snapshot_id!==snapshot.snapshot_id||value.result.provenance.canonical_sha256!==snapshot.canonical_sha256)return "Scenario provenance does not match the active snapshot.";return null}
function delay(ms:number,signal:AbortSignal){return new Promise<void>((resolve,reject)=>{const timer=setTimeout(resolve,ms);signal.addEventListener("abort",()=>{clearTimeout(timer);reject(new DOMException("Aborted","AbortError"))},{once:true})})}
function aborted(reason:unknown){return reason instanceof DOMException&&reason.name==="AbortError"}function message(reason:unknown){return reason instanceof ApiError?reason.message:reason instanceof Error?reason.message:"Scenario evaluation failed."}function short(value:string){return value.length>18?`${value.slice(0,8)}…${value.slice(-6)}`:value}function signed(value:number){return `${value>0?"+":""}${value.toFixed(2)}`}function percent(value:number){return `${(value*100).toFixed(1)}%`}
