import {useEffect, useRef, useState} from "react";
import {api} from "./lib/api";
import {focusedAcquisitionRequest, positionName} from "./SimulationCenter";
import {CANONICAL_PLAYER_ACQUISITION_STATUSES as statuses} from "./types/api";
import type {BackgroundRunRecord, PlayerSummary, SnapshotSummary} from "./types/api";

const name = (player:PlayerSummary) => player.display_name ?? `Player ${player.player_id}`;
const finished = new Set(["completed","failed","cancelled","interrupted"]);

export function AcquisitionWorkspace({snapshot, team, openResult}:{
  snapshot:SnapshotSummary; team?:number; openResult:(record:BackgroundRunRecord)=>void;
}) {
  const [query,setQuery] = useState("");
  const [position,setPosition] = useState("");
  const [limit,setLimit] = useState(20);
  const [availability,setAvailability] = useState("");
  const [picked,setPicked] = useState<number>();
  const [drop,setDrop] = useState("");
  const [runId,setRunId] = useState<string>();
  const [run,setRun] = useState<BackgroundRunRecord>();
  const [pollAttempt, retryPoll] = useState(0);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState<string>();
  const submission = useRef<AbortController|null>(null);
  useEffect(()=>()=>submission.current?.abort(),[]);
  const owners = new Map(snapshot.roster_assignments.map(row=>[row.player_id,row.team_id]));
  const pool = snapshot.players.filter(player=>!owners.has(player.player_id) &&
    (player.acquisition_status===statuses.freeAgent || player.acquisition_status===statuses.waivers));
  const shown = pool.filter(player=>(!availability || player.acquisition_status===availability) && (!position || positionName(player.default_position_id)===position) &&
    `${name(player)} ${positionName(player.default_position_id)}`.toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b)=>name(a).localeCompare(name(b)) || a.player_id-b.player_id);
  const add = pool.find(player=>player.player_id===picked);
  const roster = snapshot.players.filter(player=>owners.get(player.player_id)===team &&
    team!==undefined && player.is_undroppable!==true).sort((a,b)=>name(a).localeCompare(name(b)));
  const blocked = snapshot.live_scoring && (snapshot.live_scoring.partial_week_simulation_required ||
    snapshot.live_scoring.supported_simulation_week!==snapshot.first_simulation_week);
  const pending = busy || Boolean(runId && (!run || !finished.has(run.status)));

  useEffect(()=>{
    if (!runId) return;
    const controller = new AbortController();
    let timer:ReturnType<typeof setTimeout>|undefined;
    const poll = async () => {
      try {
        const record = await api.run(runId,controller.signal);
        if (controller.signal.aborted) return;
        if (record.run_id!==runId || record.snapshot_id!==snapshot.snapshot_id || record.run_type!=="action_search")
          throw new Error("The result does not match this acquisition request.");
        setRun(record);
        if (!finished.has(record.status)) timer=setTimeout(()=>void poll(),1000);
      } catch (reason) {
        if (!controller.signal.aborted) setError(reason instanceof Error?reason.message:"The submitted run could not be checked.");
      }
    };
    void poll();
    return ()=>{controller.abort();clearTimeout(timer);};
  },[runId,snapshot.snapshot_id,pollAttempt]);

  async function analyze() {
    if (!add || team===undefined || busy || pending || blocked || submission.current) return;
    const controller = new AbortController();
    submission.current=controller;
    setBusy(true);setError(undefined);setRun(undefined);setRunId(undefined);
    try {
      const request=focusedAcquisitionRequest(snapshot,team,add.player_id,drop===""?null:Number(drop));
      const accepted=await api.submitActionSearch(request,controller.signal);
      if (controller.signal.aborted) return;
      if (accepted.run_type!=="action_search") throw new Error("The submitted run has an unexpected analysis type.");
      setRunId(accepted.run_id);
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error?reason.message:"Submission could not be confirmed. Check Saved Analyses before repeating it.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
      if (submission.current===controller) submission.current=null;
    }
  }

  return <section className="transaction-task">
    <h2>Explore an add or add/drop</h2>
    <p>Availability comes from the saved snapshot. The backend checks each move for legality.</p>
    {team===undefined && <p role="status">Select a manager to analyze an acquisition.</p>}
    {blocked && <p role="status">Acquisition analysis requires a supported full-week start for this snapshot.</p>}
    <div className="transaction-search"><label>Find an available player<input type="search" value={query} placeholder="Player name or position"
      onChange={event=>{setQuery(event.target.value);setLimit(20);}}/></label>
    <label>Availability<select value={availability} onChange={event=>{setAvailability(event.target.value);setLimit(20);}}>
      <option value="">Free agents and waivers</option><option value={statuses.freeAgent}>Free agents</option>
      <option value={statuses.waivers}>Waivers</option>
    </select></label>
    <label>Position<select value={position} onChange={event=>{setPosition(event.target.value);setLimit(20);}}>
      <option value="">All positions</option>
      {[...new Set(pool.map(player=>positionName(player.default_position_id)))].sort().map(label=>
        <option key={label}>{label}</option>)}
    </select></label></div>
    <p>{shown.length ? `Showing ${Math.min(limit,shown.length)} of ${shown.length}. Refine your search to narrow the list.` : "No available players match this search."}</p>
    <ul className="transaction-player-options">{shown.slice(0,limit).map(player=><li key={player.player_id}>
      <button type="button" aria-pressed={picked===player.player_id} disabled={pending}
        onClick={()=>{setPicked(player.player_id);setError(undefined);setRunId(undefined);setRun(undefined);}}>
        {name(player)} · {positionName(player.default_position_id)} · {player.acquisition_status===statuses.waivers?"Waivers":"Free agent"}
      </button>
    </li>)}</ul>
    {shown.length>limit && <button type="button" onClick={()=>setLimit(n=>n+20)}>Show 20 more players</button>}
    {add && <fieldset disabled={pending}><legend>Analyze adding {name(add)}</legend>
      <label>Player to drop<select value={drop} onChange={event=>{setDrop(event.target.value);setRunId(undefined);setRun(undefined);setError(undefined);}}>
        <option value="">No drop</option>{roster.map(player=><option key={player.player_id} value={player.player_id}>{name(player)} · {positionName(player.default_position_id)}</option>)}
      </select></label>
      {drop!=="" && <p>The search can also return a legal add-only path.</p>}
      {add.acquisition_status===statuses.waivers && <p>Waiver impact is conditional on winning the claim. Claim success is unknown.</p>}
      <button type="button" className="primary-button" disabled={team===undefined||Boolean(blocked)} onClick={()=>void analyze()}>Analyze this move</button>
    </fieldset>}
    {pending && <p role="status">Acquisition analysis {run?.status==="running"?"running":"pending"}.</p>}
    {run && !finished.has(run.status) &&
      <button type="button" onClick={()=>openResult(run)}>Open accepted acquisition analysis</button>}
    {error && <p role="alert">{error}</p>}
    {error && runId && <button type="button" onClick={()=>{setError(undefined);retryPoll(attempt=>attempt+1);}}>Check submitted analysis</button>}
    {run && finished.has(run.status) && (run.status==="completed" && run.result_available
      ? <button type="button" onClick={()=>openResult(run)}>View saved acquisition analysis</button>
      : <p role="status">{run.error_message ?? `Analysis ${run.status}. No result is available.`}</p>)}
  </section>;
}
