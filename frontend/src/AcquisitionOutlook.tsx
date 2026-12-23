import {positionName} from "./SimulationCenter";
import {useEffect,useRef,useState} from "react";
import {api} from "./lib/api";
import type {AcquisitionOutlookMove,AcquisitionOutlookResult,SnapshotSummary} from "./types/api";

const points=(value:number|null)=>value===null?"Unavailable":`${value>0?"+":""}${value.toFixed(2)} pts`;

export function AcquisitionOutlook({snapshot,team,disabled,stage,onPlan}:{
  snapshot:SnapshotSummary;team?:number;disabled:boolean;stage:(move:AcquisitionOutlookMove)=>void;onPlan?:(move:AcquisitionOutlookMove)=>void;
}) {
  const [scope,setScope]=useState("");
  const [result,setResult]=useState<AcquisitionOutlookResult>();
  const [error,setError]=useState("");
  const [loading,setLoading]=useState(false);
  const running=useRef<AbortController|undefined>(undefined);
  useEffect(()=>()=>running.current?.abort(),[]);
  const names=new Map(snapshot.players.map(player=>[player.player_id,player.display_name ?? `Player ${player.player_id}`]));
  const player=(id:number)=>names.get(id)??`Player ${id}`;
  const positions=[...new Set(snapshot.players.map(player=>player.default_position_id))].sort((a,b)=>a-b);

  async function read() {
    if (team===undefined || running.current) return;
    const controller=new AbortController();
    running.current=controller;setLoading(true);setResult(undefined);setError("");
    try {
      const value=await api.acquisitionOutlook(snapshot,team,scope===""?null:Number(scope),
        AbortSignal.any([controller.signal,AbortSignal.timeout(15000)]));
      if (controller.signal.aborted) return;
      if (value.snapshot_id!==snapshot.snapshot_id || value.canonical_sha256!==snapshot.canonical_sha256 ||
          value.requesting_team_id!==team || value.lineup.team_id!==team ||
          value.lineup.snapshot_id!==snapshot.snapshot_id || value.lineup.canonical_sha256!==snapshot.canonical_sha256 ||
          value.lineup.scoring_week!==snapshot.first_simulation_week) throw new Error("The outlook does not match the selected roster.");
      setResult(value);
    } catch(reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error?reason.message:"Saved outlook unavailable.");
    } finally {
      if (running.current===controller) running.current=undefined;
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  function moves(rows:readonly AcquisitionOutlookMove[],allowStage:boolean) {
    return rows.length?<ol>{rows.map(move=><li key={move.candidate_id}>
      <p><strong>Add {player(move.acquired_player_id)}</strong>
        {move.dropped_player_id===null?" / Add only":` / Drop ${player(move.dropped_player_id)}`}
        {` / Destination slot ${move.destination_slot_id}`}</p>
      {move.disposition==="conditional_waiver" && <p>Conditional on winning the waiver claim. Claim success is unknown.</p>}
      <p>Current week: {points(move.current_week_delta)}. Remaining weeks: {points(move.rest_of_season_delta)}.</p>
      {move.reason && <p>{move.reason}</p>}
      {move.assumptions.length>0 && <details><summary>Assumptions</summary>
        <ul>{move.assumptions.map((item,index)=><li key={index}>{item.replaceAll("_"," ")}</li>)}</ul>
      </details>}
      {allowStage && <button type="button" disabled={disabled} onClick={()=>stage(move)}
        aria-label={`Stage ${player(move.acquired_player_id)} ${move.dropped_player_id===null?"add only":`and drop ${player(move.dropped_player_id)}`}`}>
        Stage this move
      </button>}
      {allowStage && onPlan && <button type="button" disabled={disabled} onClick={()=>onPlan(move)}>Add acquisition to plan</button>}
    </li>)}</ol>:<p>No evaluated options with evidence for this view.</p>;
  }

  return <section className="card acquisition-evidence" aria-label="Weekly acquisition outlook">
    <h2>Weekly outlook and acquisition options</h2>
    <label>Discovery position <select value={scope} disabled={loading} onChange={event=>{
      setScope(event.target.value);setResult(undefined);setError("");
    }}>
      <option value="">All positions</option>
      {positions.map(id=><option key={id} value={id}>{positionName(id)}</option>)}
    </select></label>{" "}
    <button type="button" disabled={disabled || loading || team===undefined} onClick={()=>void read()}>Find acquisition options</button>
    {loading && <p role="status">Checking saved lineup and evaluating legal moves.</p>}
    {error && <p role="alert">{error}</p>}
    {result && <>
      <h3>Week {result.lineup.scoring_week} matchup outlook</h3>
      <p>Opponent: {snapshot.teams.find(row=>row.team_id===result.opponent_team_id)?.display_name ?? `Team ${result.opponent_team_id}`}.</p>
      <p>Saved lineup: {result.lineup.saved_projected_points.toFixed(2)} projected points.
        {" "}Optimal legal lineup: {result.lineup.optimized_projected_points.toFixed(2)} projected points.</p>
      <details><summary>Optimal starters</summary><ul>{result.lineup.projected_starters.map(row=>
        <li key={row.player_id}>{player(row.player_id)} / Slot {row.lineup_slot_id} / {row.projected_points.toFixed(2)} pts</li>)}</ul></details>
      <p>{result.pool_players} players in scope. Checked {result.attempted} of {result.scope_destinations} destinations.
        {" "}{result.rejected} checked destinations were blocked or lacked transaction evidence.</p>
      {result.stop_reason!=="complete" && <p role="status">Coverage is incomplete ({result.stop_reason.replaceAll("_"," ")}). A global ranking is unresolved.</p>}
      <p>Current week: {result.evaluated} assessed, {result.unresolved_current_week} unresolved, {result.unevaluated_current_week} legal destinations unevaluated.</p>
      <p>Remaining season: {result.evaluated_rest_of_season} assessed, {result.unresolved_rest_of_season} unresolved, {result.unevaluated_rest_of_season} legal destinations unevaluated.</p>
      {(result.unevaluated_current_week>0 || result.unresolved_current_week>0) && <p>Current-week ranking is unresolved beyond the scored subset.</p>}
      {(result.unevaluated_rest_of_season>0 || result.unresolved_rest_of_season>0) && <p>Remaining-season ranking is unresolved beyond the scored subset.</p>}
      <p>Each list shows up to 20 destinations with available evidence for its objective. Remaining-season value begins after the selected week.
        Championship impact and simulation precision are unavailable from discovery.</p>
      <h3>Current-week projected lineup change</h3>{moves(result.current_week,true)}
      <details><summary>Remaining-season roster value</summary>{moves(result.rest_of_season,true)}</details>
      {result.unranked.length>0 && <details><summary>Options with unresolved values</summary>{moves(result.unranked,true)}</details>}
      {result.blocked.length>0 && <details><summary>Blocked or unresolved destinations (sample)</summary>{moves(result.blocked,false)}</details>}
    </>}
  </section>;
}
