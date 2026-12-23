import {useEffect,useRef,useState} from "react";
import {api} from "./lib/api";
import type {SnapshotSummary,TransactionPlanAction,TransactionPlanResult} from "./types/api";

const signed=(points:number|null)=>points===null?"Unavailable":points.toFixed(2);
const actionNames={add:"Free-agent add",waiver:"Conditional waiver",drop:"Drop",trade:"Trade"};

export function TransactionPlan({snapshot,team,actions,setActions,openTrade}:{
  snapshot:SnapshotSummary;team:number;actions:readonly TransactionPlanAction[];
  setActions:(actions:readonly TransactionPlanAction[])=>void;
  openTrade:(action:TransactionPlanAction)=>void;
}){
  const [result,setResult]=useState<TransactionPlanResult>();
  const [error,setError]=useState<string>();
  const [pending,setPending]=useState(false);
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  useEffect(()=>{
    active.current?.abort();setPending(false);setResult(undefined);setError(undefined);
  },[actions,snapshot.canonical_sha256,team]);
  const edit=(index:number,action:TransactionPlanAction)=>setActions(actions.map((row,i)=>i===index?action:row));
  const move=(index:number,direction:number)=>{
    const ordered=[...actions];
    [ordered[index],ordered[index+direction]]=[ordered[index+direction],ordered[index]];
    setActions(ordered);
  };
  const player=(id:number)=>snapshot.players.find(row=>row.player_id===id)?.display_name??`Player ${id}`;
  const name=(id:number)=>snapshot.teams.find(row=>row.team_id===id)?.display_name??`Team ${id}`;
  const ids=(value:string)=>value ? Number(value) : undefined;
  const describe=(action:TransactionPlanAction)=>action.kind==="trade"?
    `Trade ${action.outgoing?.map(player).join(", ")} for ${action.incoming?.map(player).join(", ")}`:
    `${actionNames[action.kind]} ${action.player_id===undefined?"":player(action.player_id)}`;
  const read=async(discover:boolean)=>{
    active.current?.abort();
    const request=new AbortController();
    active.current=request;
    setResult(undefined);setPending(true);setError(undefined);
    try{
      const response=await api.transactionPlan(snapshot,team,actions,discover,request.signal);
      if(request.signal.aborted)return;
      if(response.snapshot_id!==snapshot.snapshot_id || response.canonical_sha256!==snapshot.canonical_sha256 ||
        response.requesting_team_id!==team || response.week!==snapshot.first_simulation_week)
        throw new Error("The plan check belongs to another snapshot, team or week.");
      setResult(response);
    }catch(reason){
      if(!request.signal.aborted)setError(reason instanceof Error?reason.message:"Plan check unavailable.");
    }finally{
      if(!request.signal.aborted)setPending(false);
    }
  };
  const allPlayers=snapshot.players.map(row=><option key={row.player_id} value={row.player_id}>{row.display_name} ({row.player_id})</option>);
  const roster=(rows:NonNullable<typeof result>["initial_roster"])=><ul>{[...new Set(rows.map(row=>row.team_id))].map(id=>
    <li key={id}><strong>{name(id)}</strong> ({rows.filter(row=>row.team_id===id && !result?.reserve_slot_ids.includes(row.slot_id)).length}/{result?.ordinary_capacity} ordinary slots) {rows.filter(row=>row.team_id===id).map(row=>`${player(row.player_id)} (slot ${row.slot_id})`).join(", ")}</li>)}</ul>;
  const impacts=(rows:NonNullable<typeof result>["impacts"])=><table>
    <thead><tr><th>Team</th><th>Current-week lineup points</th><th>Remaining-season roster value</th></tr></thead>
    <tbody>{rows.map(row=><tr key={row.team_id}><th scope="row">{name(row.team_id)}</th>
      <td>{signed(row.current_week_delta)}</td><td>{signed(row.remaining_season_delta)}</td></tr>)}</tbody>
  </table>;
  return <section className="card" aria-labelledby="transaction-plan-heading">
    <h2 id="transaction-plan-heading">Ordered transaction plan</h2>
    <p>{name(team)} / Week {snapshot.first_simulation_week}. Check up to three actions together against the saved roster.</p>
    {actions.map((action,index)=><fieldset key={index} className="transaction-search">
      <legend>Action {index+1}</legend>
      <label>Action type <select value={action.kind} onChange={event=>edit(index,{kind:event.target.value as TransactionPlanAction["kind"]})}>
        {Object.entries(actionNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      {action.kind==="trade"?<>
        <label>Partner <select value={action.partner_id??""} onChange={event=>edit(index,{...action,partner_id:ids(event.target.value)})}>
          <option value="">Select partner</option>{snapshot.teams.filter(row=>row.team_id!==team).map(row=><option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}
        </select></label>
        <label>Send up to two <select multiple value={(action.outgoing??[]).map(String)} onChange={event=>
          edit(index,{...action,outgoing:Array.from(event.target.selectedOptions,o=>Number(o.value)).slice(0,2)})}>{allPlayers}</select></label>
        <label>Receive up to two <select multiple value={(action.incoming??[]).map(String)} onChange={event=>
          edit(index,{...action,incoming:Array.from(event.target.selectedOptions,o=>Number(o.value)).slice(0,2)})}>{allPlayers}</select></label>
        {action.effective_week!==undefined && <p>Staged for week {action.effective_week}.</p>}
      </>:<>
        <label>Player <select value={action.player_id??""} onChange={event=>edit(index,{...action,player_id:ids(event.target.value),slot_id:undefined})}>
          <option value="">Select player</option>{allPlayers}
        </select></label>
        {action.kind!=="drop" && <>
          <label>Linked drop <select value={action.drop_id??""} onChange={event=>edit(index,{...action,drop_id:ids(event.target.value)})}>
            <option value="">None</option>{allPlayers}
          </select></label>
          <label>Destination <select value={action.slot_id??""} onChange={event=>edit(index,{...action,slot_id:ids(event.target.value)})}>
            <option value="">Select slot</option>{snapshot.players.find(row=>row.player_id===action.player_id)?.eligible_lineup_slot_ids?.map(id=>
              <option key={id} value={id}>Slot {id}</option>)}
          </select></label>
        </>}
      </>}
      <button type="button" disabled={index===0} onClick={()=>move(index,-1)}>Move action {index+1} earlier</button>
      <button type="button" disabled={index===actions.length-1} onClick={()=>move(index,1)}>Move action {index+1} later</button>
      <button type="button" onClick={()=>setActions(actions.filter((_,i)=>i!==index))}>Remove action {index+1}</button>
    </fieldset>)}
    <button type="button" disabled={actions.length>=3} onClick={()=>setActions([...actions,{kind:"add"}])}>Add plan action</button>
    <button type="button" disabled={!actions.length||pending} onClick={()=>void read(false)}>Check ordered plan</button>
    <button type="button" disabled={actions.length<2||pending} onClick={()=>void read(true)}>Explore nominated combinations</button>
    {pending && <p role="status">Checking saved roster and action order.</p>}
    {error && <p role="alert">{error}</p>}
    {result && <>
      <details><summary>Unchanged roster</summary>{roster(result.initial_roster)}</details>
      {result.steps.map(step=><details key={step.index} open={step.status==="blocked"}>
        <summary>Action {step.index+1}: {step.status}</summary>
        {step.reason && <p>{step.reason}</p>}{roster(step.roster)}
      </details>)}
      {!result.complete && <p>Plan blocked at the listed action. Combined impact is unavailable.</p>}
      {result.complete && <><h3>Combined impact versus unchanged roster</h3>{impacts(result.impacts)}</>}
      {result.claim_failure_cases.map(branch=><details key={branch.index}>
        <summary>If claim {branch.index+1} fails</summary>
        <p>Each other claim is still conditional. Checking the remaining sequence stops at its first blocked action.</p>
        {branch.steps.map(step=><section key={step.index}><h4>Action {step.index+1}: {step.status}</h4>
          {step.reason&&<p>{step.reason}</p>}{roster(step.roster)}</section>)}
      </details>)}
      <p>Only listed actions change ownership in this preview. Trade approval and waiver outcomes are conditional. Remaining-season values hold the completed roster fixed at the checked boundary. Existing timed analysis cannot reproduce a mixed sequence.
        Championship impact is unavailable here. Saved Analyses preserves exact evidence from supported explicit runs.</p>
      {result.complete && actions.length===1 && actions[0].kind==="trade" &&
        <button type="button" onClick={()=>openTrade(actions[0])}>Open checked trade in Trade Lab</button>}
      {result.recommendations && <>
        <h3>Editable combinations</h3>
        <p>{result.recommendations.generated??0} M5 candidates generated. {result.recommendations.complete?
          "The nominated search completed.":"Coverage is incomplete."} The listed plans passed strict replay. Ranking remains unresolved.</p>
        <p>{result.recommendations.examined??0} candidates inspected.
          {" "}{result.recommendations.withheld_completion??0} required unsupported intermediate or completion moves.
          {" "}{result.recommendations.blocked_replay??0} failed ordered replay.</p>
        {result.recommendations.detail && <p>{result.recommendations.detail}</p>}
        {result.recommendations.options.map((option,index)=><section key={index}>
          <ol>{option.actions.map((action,i)=><li key={i}>{describe(action)}</li>)}</ol>
          {impacts(option.impacts)}
          <button type="button" onClick={()=>setActions(option.actions)}>Edit combination {index+1}</button>
        </section>)}
      </>}
    </>}
  </section>;
}
