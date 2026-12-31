import type {TransactionPlanAction} from "./types/api";
import {AcquisitionOutlook} from "./AcquisitionOutlook";
import {useEffect, useRef, useState} from "react";
import {PlayerIdentity} from "./PlayerIdentity";
import {workspacePath} from "./workspaceRoutes";
import {api} from "./lib/api";
import {focusedAcquisitionRequest, positionName} from "./SimulationCenter";
import {CANONICAL_PLAYER_ACQUISITION_STATUSES as statuses} from "./types/api";
import type {ActionSearchRequest, BackgroundRunRecord, FocusedAcquisitionCheck, PlayerSummary, SnapshotSummary} from "./types/api";

const name = (player:PlayerSummary) => player.display_name ?? `Player ${player.player_id}`;
const status = (player:PlayerSummary) => player.acquisition_status===statuses.waivers ? "Waivers" : "Free agent";
function AcquisitionPlayer({player}:{player:PlayerSummary}) {
  return <PlayerIdentity name={name(player)} position={positionName(player.default_position_id)}
    nflTeam={player.nfl_team_abbreviation} injuryStatus={player.injury_status}/>;
}
const dispositionLabels = {
  authorized_immediate: "Legal on saved roster", conditional_waiver: "Legal if claim succeeds",
  unresolved: "Eligibility unresolved", prohibited: "Ineligible", structurally_infeasible: "Ineligible",
};

type AcceptedIdentity = {runId: string; requestSha?: string; build?: BackgroundRunRecord["build"]};
function recovery(key: string): AcceptedIdentity | undefined {
  const stored = sessionStorage.getItem(key);
  if (!stored) return undefined;
  if (!stored.startsWith("{")) return {runId: stored};
  try {
    const value = JSON.parse(stored) as AcceptedIdentity;
    return typeof value.runId === "string" ? value : undefined;
  } catch {
    return undefined;
  }
}

const finished = new Set(["completed","failed","cancelled","interrupted"]);

type AcquisitionProps = {
  snapshot:SnapshotSummary; team?:number; openResult:(record:BackgroundRunRecord)=>void; onPlan?:(action:TransactionPlanAction)=>void;
};

export function AcquisitionWorkspace(props:AcquisitionProps) {
  const {snapshot,team}=props;
  return <AcquisitionDraft key={JSON.stringify([
    snapshot.league_id,snapshot.season,snapshot.snapshot_id,snapshot.canonical_sha256,team,
  ])} {...props}/>;
}

function AcquisitionDraft({snapshot,team,openResult,onPlan}:AcquisitionProps) {
  const [query,setQuery] = useState("");
  const [position,setPosition] = useState("");
  const [limit,setLimit] = useState(20);
  const [availability,setAvailability] = useState("");
  const [picked,setPicked] = useState<number>();
  const [drop,setDrop] = useState("");
  const recoveryKey=`gridironhq-acquisition:${JSON.stringify([snapshot.snapshot_id,snapshot.canonical_sha256,team])}`;
  const [initialRun] = useState(()=>recovery(recoveryKey));
  const acceptedIdentity = useRef(initialRun);
  const [runId,setRunId] = useState(initialRun?.runId);
  const [checking,setChecking] = useState(false);
  const [check,setCheck] = useState<{request: ActionSearchRequest; evidence: FocusedAcquisitionCheck}>();
  const [run,setRun] = useState<BackgroundRunRecord>();
  const [pollAttempt, retryPoll] = useState(0);
  const [busy,setBusy] = useState(false);
  const [lookupError,setLookupError] = useState<string>();
  const [error,setError] = useState<string>();
  const submission = useRef<AbortController|null>(null);
  useEffect(()=>()=>submission.current?.abort(),[]);
  const owners = new Map(snapshot.roster_assignments.map(row=>[row.player_id,row.team_id]));
  const pool = snapshot.players.filter(player=>!owners.has(player.player_id) &&
    (player.acquisition_status===statuses.freeAgent || player.acquisition_status===statuses.waivers));
  const shown = pool.filter(player=>(!availability || player.acquisition_status===availability) && (!position || positionName(player.default_position_id)===position) &&
    `${name(player)} ${positionName(player.default_position_id)} ${player.nfl_team_abbreviation ?? ""}`.toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b)=>name(a).localeCompare(name(b)) || a.player_id-b.player_id);
  const add = pool.find(player=>player.player_id===picked);
  const roster = snapshot.players.filter(player=>owners.get(player.player_id)===team &&
    team!==undefined && player.is_undroppable!==true).sort((a,b)=>name(a).localeCompare(name(b)));
  const seasonBlock = snapshot.capabilities.find(c=>c.capability==="season_simulation" && c.status==="unsupported");
  const blocked = Boolean(seasonBlock) || snapshot.live_scoring && (snapshot.live_scoring.partial_week_simulation_required ||
    snapshot.live_scoring.supported_simulation_week!==snapshot.first_simulation_week);
  const reserveSlots = new Set(snapshot.league_structure?.lineup_slot_capacities.filter(([, ,kind])=>kind==="reserve").map(([id])=>id));
  const ordinaryCount=team===undefined?0:snapshot.roster_assignments.filter(row=>row.team_id===team && !reserveSlots.has(row.lineup_slot_id)).length;
  const capacity=snapshot.league_structure?.ordinary_roster_capacity;
  const selectedDrop=roster.find(player=>String(player.player_id)===drop);
  const blocker = team===undefined ? "Select a manager to analyze an acquisition."
    : seasonBlock ? seasonBlock.detail ?? "Season simulation is unavailable for this snapshot."
    : blocked ? "Acquisition analysis requires a supported full-week start for this snapshot."
    : add && drop && !selectedDrop ? "Choose an available player from this roster to drop."
    : add && drop==="" && capacity!==undefined && ordinaryCount>=capacity ? "Choose a drop. The ordinary roster has no open capacity." : undefined;
  const pending = busy || Boolean(runId && (!run || !finished.has(run.status)));
  const draftBusy = pending || checking;
  const selectedOptions = check?.evidence.options.filter(option=>option.dropped_player_id===(selectedDrop?.player_id ?? null)) ?? [];
  const eligible = selectedOptions.some(option=>option.disposition==="authorized_immediate" || option.disposition==="conditional_waiver");

  useEffect(()=>{
    if (!runId) return;
    const controller = new AbortController();
    let timer:ReturnType<typeof setTimeout>|undefined;
    const poll = async () => {
      try {
        const record = await api.run(runId,AbortSignal.any([controller.signal,AbortSignal.timeout(10_000)]));
        if (controller.signal.aborted) return;
        if (record.run_id!==runId || record.snapshot_id!==snapshot.snapshot_id || record.run_type!=="action_search")
          throw new Error("The result does not match this acquisition request.");
        const expected = acceptedIdentity.current;
        if (expected?.requestSha && (record.request_sha256!==expected.requestSha ||
            record.build.build_revision!==expected.build?.build_revision ||
            record.build.package_version!==expected.build?.package_version ||
            record.build.revision_status!==expected.build?.revision_status ||
            (record.status==="completed" && record.result_available &&
              (record.action_search_context?.requesting_team_id!==team ||
              record.action_search_context?.includes_acquisitions!==true)))) {
          throw new Error("The retained run does not match the checked manager, request or build.");
        }
        setRun(record);
        if (!finished.has(record.status)) timer=setTimeout(()=>void poll(),1000);
        else if(recovery(recoveryKey)?.runId===runId)sessionStorage.removeItem(recoveryKey);
      } catch (reason) {
        if (!controller.signal.aborted) setLookupError(reason instanceof Error?reason.message:"The submitted run could not be checked.");
      }
    };
    void poll();
    return ()=>{controller.abort();clearTimeout(timer);};
  },[runId,snapshot.snapshot_id,pollAttempt,recoveryKey,team]);

  async function checkMove() {
    if (!add || team===undefined || draftBusy || blocker || submission.current) return;
    const controller = new AbortController();
    submission.current=controller;
    setChecking(true);setCheck(undefined);setError(undefined);
    try {
      const request=focusedAcquisitionRequest(snapshot,team,add.player_id,selectedDrop?.player_id ?? null);
      const evidence=await api.checkFocusedAcquisition(snapshot,request,
        AbortSignal.any([controller.signal,AbortSignal.timeout(10_000)]));
      if (controller.signal.aborted) return;
      if (evidence.snapshot.snapshot_id!==snapshot.snapshot_id || evidence.snapshot.league_id!==snapshot.league_id ||
          evidence.snapshot.season!==snapshot.season || evidence.canonical_sha256!==snapshot.canonical_sha256 ||
          evidence.requesting_team_id!==team || evidence.acquired_player_id!==add.player_id ||
          !/^[a-f0-9]{64}$/.test(evidence.request_sha256) ||
          evidence.options.some(option=>option.dropped_player_id!==(selectedDrop?.player_id ?? null))) {
        throw new Error("The eligibility evidence does not match this draft.");
      }
      setCheck({request,evidence});
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error?reason.message:"The saved move could not be checked.");
    } finally {
      if (!controller.signal.aborted) setChecking(false);
      if (submission.current===controller) submission.current=null;
    }
  }

  async function analyze() {
    if (!check || !eligible || draftBusy || blocker || submission.current) return;
    const controller = new AbortController();
    submission.current=controller;
    setBusy(true);setError(undefined);setRun(undefined);setRunId(undefined);
    try {
      const accepted=await api.submitFocusedAcquisition(check.request,check.evidence,controller.signal);
      if (controller.signal.aborted) return;
      if (accepted.run_type!=="action_search") throw new Error("The submitted run has an unexpected analysis type.");
      const identity={runId:accepted.run_id,requestSha:check.evidence.request_sha256,build:check.evidence.build};
      acceptedIdentity.current=identity;
      sessionStorage.setItem(recoveryKey,JSON.stringify(identity));
      setRunId(accepted.run_id);
    } catch (reason) {
      if (!controller.signal.aborted) {
        setCheck(undefined);
        setError(reason instanceof Error?reason.message:"Submission could not be confirmed. Check Saved Analyses before repeating it.");
      }
    } finally {
      if (!controller.signal.aborted) setBusy(false);
      if (submission.current===controller) submission.current=null;
    }
  }

  function clearResult() {
    setRunId(undefined);setRun(undefined);setError(undefined);setLookupError(undefined);setCheck(undefined);
  }

  return <>
    <AcquisitionOutlook onPlan={onPlan && (move=>onPlan({
      kind:move.disposition==="conditional_waiver"?"waiver":"add",player_id:move.acquired_player_id,
      drop_id:move.dropped_player_id??undefined,slot_id:move.destination_slot_id,
    }))} snapshot={snapshot} team={team} disabled={draftBusy || Boolean(blocked)}
      stage={move=>{setPicked(move.acquired_player_id);setDrop(move.dropped_player_id===null?"":String(move.dropped_player_id));clearResult();}}/>
    <div className="acquisition-layout">
    <section className="card acquisition-browser" aria-labelledby="available-player-heading">
      <h2 id="available-player-heading">Available players</h2>
      <div className="transaction-search acquisition-filters">
        <label>Find an available player<input type="search" value={query} placeholder="Name, position or NFL team"
          onChange={event=>{setQuery(event.target.value);setLimit(20);}}/></label>
        <label>Position<select value={position} onChange={event=>{setPosition(event.target.value);setLimit(20);}}>
          <option value="">All positions</option>
          {[...new Set(pool.map(player=>positionName(player.default_position_id)))].sort().map(label=><option key={label}>{label}</option>)}
        </select></label>
        <label>Availability<select value={availability} onChange={event=>{setAvailability(event.target.value);setLimit(20);}}>
          <option value="">Free agents and waivers</option><option value={statuses.freeAgent}>Free agents</option>
          <option value={statuses.waivers}>Waivers</option>
        </select></label>
      </div>
      <p className="acquisition-muted" role="status">{shown.length ? `Showing ${Math.min(limit,shown.length)} of ${shown.length} players`
        : "No available players match this search."}</p>
      {shown.length>0 && <div className="table-wrap workspace-table"><table className="acquisition-table" aria-label="Available players">
        <thead><tr><th scope="col">Player</th><th scope="col">Availability</th><th scope="col">Add to draft</th></tr></thead>
        <tbody>{shown.slice(0,limit).map(player=><tr key={player.player_id} data-staged={picked===player.player_id}>
          <th scope="row"><AcquisitionPlayer player={player}/></th>
          <td><span className="acquisition-status" data-waivers={player.acquisition_status===statuses.waivers}>{status(player)}</span></td>
          <td><button type="button" aria-label={`Stage ${name(player)}`} aria-pressed={picked===player.player_id} disabled={draftBusy}
            onClick={()=>{setPicked(player.player_id);clearResult();}}>
            {picked===player.player_id?"Staged":picked===undefined?"Stage":"Replace"}
          </button></td>
        </tr>)}</tbody>
      </table></div>}
      {shown.length>limit && <button type="button" onClick={()=>setLimit(n=>n+20)}>Show 20 more players</button>}
      <details className="acquisition-evidence"><summary>Player pool evidence</summary>
        <p>Availability and injury status come from this saved snapshot. Verified candidate projections are unavailable in this browser. Evaluate an eligible move to inspect supported impact.</p>
      </details>
    </section>
    <aside className="card acquisition-builder" aria-labelledby="acquisition-builder-heading">
      <header><h2 id="acquisition-builder-heading">Transaction builder</h2>
        <button type="button" disabled={draftBusy || !add} onClick={()=>{setPicked(undefined);setDrop("");clearResult();}}>Clear draft</button>
      </header>
      <div className="acquisition-draft-slot"><h3>Acquire</h3>
        {add?<><AcquisitionPlayer player={add}/><p className="acquisition-muted">{status(add)}</p></>:<p>Stage a player from the available pool.</p>}
      </div>
      <div className="acquisition-draft-slot"><h3>Drop</h3>
        <label>Player to drop<select disabled={draftBusy || !add} value={drop}
          onChange={event=>{setDrop(event.target.value);clearResult();}}>
          <option value="">No drop selected</option>{roster.map(player=><option key={player.player_id} value={player.player_id}>
            {name(player)} / {positionName(player.default_position_id)}
          </option>)}
        </select></label>
        {selectedDrop && <AcquisitionPlayer player={selectedDrop}/>}
      </div>
      <p className="acquisition-muted">FantasyOS checks and analyzes hypothetical moves. Make any actual roster move in ESPN.</p>
      {blocker && <p className="acquisition-blocked" role="status"><strong>Blocked</strong> {blocker}</p>}
      <button type="button" disabled={!add || draftBusy || Boolean(blocker)}
        onClick={()=>void checkMove()}>Check this move</button>
      {checking && <p role="status">Checking eligibility on the saved roster.</p>}
      {check && <section aria-label="Saved roster eligibility">
        <h3>Saved roster eligibility</h3>
        {selectedOptions.length===0 && <p role="status">No supported option for the selected move.</p>}
        <ul>{check.evidence.options.map((option,index)=><li key={index}>
          <strong>{option.dropped_player_id===null?"Add only":"Selected add/drop"}: {dispositionLabels[option.disposition]}</strong>
          {option.destination_slot_id!==null && <> ? Slot {option.destination_slot_id}</>}
          {option.reason && <p>{option.reason}</p>}
        </li>)}</ul>
        <p role="status">{eligible
          ? "The selected move can be evaluated. Ranking and impact are unresolved until analysis completes."
          : "The selected move cannot be analyzed with this saved evidence."}</p>
        <details className="acquisition-evidence"><summary>Source and assumptions</summary>
          <p>Snapshot {check.evidence.snapshot.snapshot_id}, build {check.evidence.build.build_revision ?? "unknown"}.</p>
          {[...new Set(check.evidence.options.flatMap(option=>option.assumptions))].map(item=>
            <p key={item}>{item.replaceAll("_"," ")}</p>)}
        </details>
      </section>}
      <button type="button" className="primary-button" disabled={!eligible || draftBusy || Boolean(blocker)}
        onClick={()=>void analyze()}>Analyze this move</button>
      {add?.acquisition_status===statuses.waivers && <p className="acquisition-muted">Waiver impact is conditional on winning the claim. Claim success is unknown.</p>}
      {drop!=="" && <details className="acquisition-evidence"><summary>Analysis scope</summary>
        <p>Focused analysis compares legal destinations for this exact add/drop.</p>
      </details>}
    {pending && !lookupError && <p role="status">Acquisition analysis {run?.status==="running"?"running":"pending"}.</p>}
    {runId && (!run || !finished.has(run.status)) && <a className="workspace-action"
      href={workspacePath({destination:"transactionEvidence",runId})}>Open accepted acquisition analysis</a>}
    {error && <p role="alert">{error}</p>}
    {lookupError && runId && <div className="acquisition-recovery">
      <p role="alert"><strong>Analysis accepted. Status check interrupted.</strong> {lookupError}</p>
      <p>Accepted run <code>{runId}</code>. It may still be running.</p>
      <button type="button" onClick={()=>{setLookupError(undefined);retryPoll(attempt=>attempt+1);}}>Check submitted analysis</button>
      <button type="button" onClick={()=>{
        if(recovery(recoveryKey)?.runId===runId)sessionStorage.removeItem(recoveryKey);
        setPicked(undefined);setDrop("");clearResult();
      }}>Detach and start a new draft</button>
      <p className="acquisition-muted">Detaching leaves the accepted run in Saved Analyses.</p>
    </div>}
    {run && finished.has(run.status) && (run.status==="completed" && run.result_available
      ? <button type="button" onClick={()=>openResult(run)}>View saved acquisition analysis</button>
      : <p role="status">{run.error_message ?? `Analysis ${run.status}. No result is available.`}</p>)}
    </aside>
  </div></>;
}
