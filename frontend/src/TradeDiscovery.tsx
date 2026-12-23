import {useEffect, useRef, useState} from "react";
import {api} from "./lib/api";
import {positionName} from "./SimulationCenter";
import {replayDraft, type DiscoveryDraft} from "./TradeLab";
import type {SnapshotSummary, TradeDiscoveryOption, TradeDiscoveryResult, TransactionPlanAction} from "./types/api";

function stageDraft(snapshot: SnapshotSummary, option: TradeDiscoveryOption, team: number) {
  const week = option.effective_week;
  if (option.analysis_compatible!==true || typeof week!=="number" || option.completion.length!==0 ||
      !["verified_eligible","later_eligible"].includes(option.eligibility)) return undefined;
  const partner = option.counterparty_team_id;
  const transfers = [
    ...option.outgoing_player_ids.map(player_id=>({player_id,from_team_id:team,to_team_id:partner})),
    ...option.incoming_player_ids.map(player_id=>({player_id,from_team_id:partner,to_team_id:team})),
  ];
  const live = snapshot.live_scoring;
  if (!live) return undefined;
  const earliest = new Map(live.player_earliest_trade_weeks);
  if (!live.supported_trade_weeks?.includes(week) ||
      transfers.some(move=>(earliest.get(move.player_id) ?? Infinity)>week)) return undefined;
  const step = {
    step_id:`trade-discovery-${option.candidate_id}`, transfers,
    timing:"selected" as const, selectedWeek:week,
  };
  try {
    replayDraft(snapshot,[step]);
    return {teamId:team,counterpartyId:partner,step};
  } catch {
    return undefined;
  }
}

const labels: Record<string,string> = {
  mutual_gain:"Both teams improve", one_sided:"One team improves at the other's expense",
  gain_and_neutral:"One team improves, other unchanged", no_modeled_gain:"No modeled gain",
  unresolved:"Impact unresolved",
};
const eligibilityLabels: Record<TradeDiscoveryOption["eligibility"],string> = {
  verified_eligible:"Verified eligible in saved evidence", later_eligible:"Eligible at a later boundary",
  structural_hypothetical:"Structural hypothetical", blocked:"Blocked", unresolved:"Trade permissions unresolved",
};
const value = (delta:number|null) => delta===null ? "Unavailable" : `${delta>0?"+":""}${delta.toFixed(2)}`;

export function TradeDiscovery({snapshot, managerTeamId, onHandoff, onPlan}: {
  snapshot:SnapshotSummary;
  managerTeamId?:number;
  onPlan?:(action:TransactionPlanAction,team:number)=>void;
  onHandoff?:(draft:DiscoveryDraft,trigger:HTMLButtonElement)=>void;
}) {
  const [team,setTeam]=useState(managerTeamId ?? snapshot.teams[0]?.team_id ?? 0);
  const [partner,setPartner]=useState<number|null>(null);
  const [target,setTarget]=useState<number|null>(null);
  const [position,setPosition]=useState<number|null>(null);
  const [multi,setMulti]=useState(false);
  const [objective,setObjective]=useState<"current_week"|"rest_of_season"|"unresolved">("current_week");
  const [result,setResult]=useState<TradeDiscoveryResult>();
  const [error,setError]=useState<string>();
  const [loading,setLoading]=useState(false);
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  const reset=()=>{
    active.current?.abort();
    setResult(undefined);
    setError(undefined);
    setLoading(false);
  };
  const owned=new Set(snapshot.roster_assignments.filter(row=>partner===null ||
    row.team_id===team || row.team_id===partner).map(row=>row.player_id));
  const players=snapshot.players.filter(row=>owned.has(row.player_id));
  const teamName=(id:number)=>snapshot.teams.find(row=>row.team_id===id)?.display_name ?? `Team ${id}`;
  const playerName=(id:number)=>snapshot.players.find(row=>row.player_id===id)?.display_name ?? `Player ${id}`;
  const depth=(id:number)=>{
    const positions=new Map<number,number>();
    for (const row of snapshot.roster_assignments.filter(row=>row.team_id===id)){
      const player=snapshot.players.find(item=>item.player_id===row.player_id);
      if(player) positions.set(player.default_position_id,(positions.get(player.default_position_id)??0)+1);
    }
    return [...positions].sort(([a],[b])=>a-b).map(([pos,count])=>`${positionName(pos)} ${count}`).join(" / ");
  };
  async function discover(){
    reset();
    const request=new AbortController();
    active.current=request;
    setLoading(true);
    try{
      const response=await api.tradeDiscovery(snapshot,{
        requesting_team_id:team,counterparty_team_id:partner,target_player_id:target,
        position_id:position,include_multi_player:multi,
      },request.signal);
      if(request.signal.aborted)return;
      if(response.snapshot_id!==snapshot.snapshot_id || response.canonical_sha256!==snapshot.canonical_sha256 ||
          response.requesting_team_id!==team || response.scoring_week!==snapshot.first_simulation_week)
        throw new Error("Discovery evidence belongs to a different saved roster or week.");
      setResult(response);
    }catch(reason){
      if(!request.signal.aborted)setError(reason instanceof Error?reason.message:"Trade discovery is unavailable.");
    }finally{
      if(!request.signal.aborted)setLoading(false);
    }
  }
  return <section className="card trade-finder" aria-label="Trade discovery">
    <h2>Find trades for both rosters</h2>
    <div className="transaction-search">
      <label>My team <select value={team} onChange={event=>{
        reset();setTeam(Number(event.target.value));setPartner(null);setTarget(null);
      }}>{snapshot.teams.map(row=><option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}</select></label>
      <label>Trade partner <select value={partner??""} onChange={event=>{
        reset();setPartner(event.target.value?Number(event.target.value):null);setTarget(null);
      }}><option value="">Entire league</option>{snapshot.teams.filter(row=>row.team_id!==team).map(row=>
        <option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}</select></label>
      <label>Target player <select value={target??""} onChange={event=>{
        reset();setTarget(event.target.value?Number(event.target.value):null);
      }}><option value="">Any player</option>{players.map(row=>
        <option key={row.player_id} value={row.player_id}>{row.display_name} ({row.player_id})</option>)}</select></label>
      <label>Target position <select value={position??""} onChange={event=>{
        reset();setPosition(event.target.value?Number(event.target.value):null);
      }}><option value="">Any position</option>{[...new Set(players.map(row=>row.default_position_id))].sort((a,b)=>a-b).map(id=>
        <option key={id} value={id}>{positionName(id)}</option>)}</select></label>
      <label><input type="checkbox" checked={multi} onChange={event=>{reset();setMulti(event.target.checked)}}/> Include two-player packages</label>
      <button type="button" className="primary-button" disabled={loading || snapshot.teams.length<2}
        onClick={()=>void discover()}>Discover exchanges</button>
    </div>
    <p>{teamName(team)} roster: {depth(team) || "Unavailable"}{partner!==null && ` / ${teamName(partner)} roster: ${depth(partner) || "Unavailable"}`}</p>
    <p>Modeled roster benefit is independent of whether a partner would accept. Championship impact requires explicit analysis.</p>
    {loading && <p role="status">Evaluating saved rosters.</p>}
    {error && <p role="alert">{error}</p>}
    {result && <>
      <p role="status">Checked {result.attempted} of {result.combinations} exchanges; {result.structurally_rejected} could not be completed.
        {" "}Current week scored both teams for {result.current_week_scored}. Remaining season assessed {result.rest_of_season_assessed} and scored both teams for {result.rest_of_season_scored}.
        {(result.stop_reason!=="complete" || result.current_week_scored<result.attempted-result.structurally_rejected ||
          result.rest_of_season_scored<result.attempted-result.structurally_rejected) && " Rankings cover the scored subset only."}
      </p>
      <label>Sort by <select value={objective} onChange={event=>setObjective(event.target.value as typeof objective)}>
        <option value="current_week">Current week</option><option value="rest_of_season">Remaining season</option>
        <option value="unresolved">Incomplete evidence</option>
      </select></label>
      {result.rejection_examples.length>0 && <details><summary>Examples of blocked exchanges</summary>
        <ul>{result.rejection_examples.map(reason=><li key={reason}>{reason}</li>)}</ul></details>}
      {result[objective].length===0 && <p>No exchanges with this evidence in the checked scope.</p>}
      {result[objective].map(option=>{
        const draft=stageDraft(snapshot,option,team);
        return <article className="transaction-candidate trade-exchange-card" key={option.candidate_id}>
          <h3>{teamName(team)} and {teamName(option.counterparty_team_id)}</h3>
          <p>{teamName(team)} sends {option.outgoing_player_ids.map(playerName).join(", ")}.
            {" "}{teamName(option.counterparty_team_id)} sends {option.incoming_player_ids.map(playerName).join(", ")}.</p>
          <p>{eligibilityLabels[option.eligibility]}{option.effective_week!==null && ` / Week ${option.effective_week}`}. {option.eligibility_detail}</p>
          {option.effective_week!==null && <p>Remaining-season comparison begins in week {Math.max(result.scoring_week+1,option.effective_week)}.</p>}
          <p>{teamName(option.counterparty_team_id)} roster: {depth(option.counterparty_team_id) || "Unavailable"}</p>
          <div className="table-wrap"><table>
            <caption>Changes versus each unchanged roster</caption>
            <thead><tr><th>Team</th><th>Week {result.scoring_week} lineup points</th><th>Remaining-season roster value</th></tr></thead>
            <tbody>{option.impacts.map(impact=><tr key={impact.team_id}><th scope="row">{teamName(impact.team_id)}</th>
              <td>{value(impact.current_week_delta)}</td><td>{value(impact.rest_of_season_delta)}</td></tr>)}</tbody>
          </table></div>
          <p>Week: {labels[option.current_week_outlook]}. Remaining season: {labels[option.rest_of_season_outlook]}.
            {option.conflicting_horizons && " At least one team trades off current-week and remaining-season value."}</p>
          <p>Modeled roster completion: {option.completion.length===0 ? "No additional moves." :
            option.completion.map(move=>`${teamName(move.team_id)} ${move.action==="add"?"adds":"drops"} ${playerName(move.player_id)}`).join("; ")+ "."}</p>
          <details><summary>Transaction assumptions</summary><ul>{[...new Set(option.assumptions)].map(assumption=>
            <li key={assumption}>{assumption.replaceAll("_"," ")}</li>)}</ul></details>
          {draft && onPlan && <button type="button" onClick={()=>onPlan({
            kind:"trade",partner_id:option.counterparty_team_id,outgoing:option.outgoing_player_ids,
            incoming:option.incoming_player_ids,effective_week:option.effective_week??undefined,
          },team)}>Add exchange to plan</button>}
          {onHandoff && (draft ? <button type="button" onClick={event=>onHandoff(draft,event.currentTarget)}>Stage exchange in Trade Lab</button> :
            <p>Exact timed Trade Lab analysis is unavailable for this exchange.</p>)}
        </article>;
      })}
    </>}
  </section>;
}
