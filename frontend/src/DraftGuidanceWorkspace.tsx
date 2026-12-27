import {useEffect,useRef,useState} from "react";
import {livePicks} from "./lib/draftRules";
import {draftedPlayers,type DraftSession} from "./lib/mockDraft";
import {sourceCompatible} from "./lib/draftValuation";
import {evaluateDraftGuidance,orderGuidance,type CandidateScope,type GuidanceRequest,type GuidanceResult,type Objective} from "./lib/draftGuidance";

const splitIds=(text:string)=>text.split(/[,\s]+/).filter(Boolean);
const fmt=(value:number|null|undefined)=>value==null?"Unavailable":value.toLocaleString("en-US",{maximumFractionDigits:2});
const description=(value:{eligibility:string;count:number}[])=>value.map(row=>row.eligibility+": "+row.count).join("; ")||"None";

export function DraftGuidanceWorkspace({session,pin,stage}:{session:DraftSession;pin:(id:string)=>void;stage:(id:string)=>void}){
  const rules=session.config.rules;
  const [source,setSource]=useState("");
  const [objective,setObjective]=useState<Objective>("current");
  const [currentRanking,setCurrentRanking]=useState("");
  const [secondRanking,setSecondRanking]=useState("");
  const [currentIds,setCurrentIds]=useState("");
  const [secondIds,setSecondIds]=useState("");
  const [scenarioText,setScenarioText]=useState("[]");
  const [scenarioId,setScenarioId]=useState("");
  const [running,setRunning]=useState(false);
  const [error,setError]=useState("");
  const [receipt,setReceipt]=useState<{session:DraftSession;key:string;result:GuidanceResult}>();
  const active=useRef<{cancelled:boolean;stale:boolean}|null>(null);
  const key=JSON.stringify([source,objective,currentRanking,secondRanking,currentIds,secondIds,scenarioText]);
  // On a change invalidate the old result immediately in render; cooperatively stop the old evaluation.
  useEffect(()=>{
    if(active.current){active.current.cancelled=true;active.current.stale=true;}
    setReceipt(undefined);setError("");
    return ()=>{if(active.current){active.current.cancelled=true;active.current.stale=true;}};
  },[session,key]);
  const result=receipt?.session===session&&receipt.key===key?receipt.result:null;
  const players=new Map(session.config.players.map(p=>[p.id,p.name]));
  const teams=new Map(session.config.teams.map(t=>[t.id,t.name]));
  const taken=new Set(draftedPlayers(session));
  const picks=rules?livePicks(rules):[];
  const current=picks[session.picks.length];
  const next=picks.find((p,i)=>i>session.picks.length&&p.ownerTeamId===current?.ownerTeamId);
  const intervening=next?picks.slice(session.picks.length+1,picks.indexOf(next)):[];
  const sources=rules?session.preseasonDatasets?.filter(d=>sourceCompatible(rules,d))??[]:[];
  const rankings=rules?session.preseasonDatasets?.filter(d=>d.kind==="ranking"&&d.season===rules.season&&d.scoring===rules.scoring)??[]:[];
  const label=(id:string)=>players.get(id)+" ("+id+")";
  async function start(){
    const token={cancelled:false,stale:false};active.current=token;setRunning(true);setError("");setReceipt(undefined);
    try{
      const scope=(ranking:string,ids:string):CandidateScope=>ranking?{kind:"ranking",rankingId:ranking}:{kind:"nominated",playerIds:splitIds(ids)};
      const request:GuidanceRequest={sourceId:source,current:scope(currentRanking,currentIds),second:scope(secondRanking,secondIds),scenarios:JSON.parse(scenarioText)};
      // Paint the running/cancel state before starting local CPU work.
      await new Promise<void>(resolve=>setTimeout(resolve,0));
      const value=await evaluateDraftGuidance(session,request,()=>token.cancelled);
      if(!token.stale){setReceipt({session,key,result:value});setScenarioId(value.rows[0]?.branches[0]?.scenarioId??"");}
    }catch(reason){if(!token.stale)setError(reason instanceof Error?reason.message:"Guidance failed.");}
    finally{if(active.current===token){active.current=null;setRunning(false);}}
  }
  if(!rules||!current)return null;
  const ordered=result?orderGuidance(result.rows,objective,scenarioId):[];
  const resolvedBest=new Map<string,number>(),observedBest=new Map<string,number>();
  for(const row of ordered)for(const branch of row.branches)if(branch.best){
    observedBest.set(branch.scenarioId,Math.max(observedBest.get(branch.scenarioId)??-Infinity,branch.best.points));
    if(branch.status==="resolved")resolvedBest.set(branch.scenarioId,Math.max(resolvedBest.get(branch.scenarioId)??-Infinity,branch.best.points));
  }
  const selectedSource=sources.find(d=>d.id===source);
  return <section className="scenario-analysis" aria-label="Next-pick guidance">
    <h2>Next-pick guidance</h2>
    <p>Current pick {current.id} for {teams.get(current.ownerTeamId)}. {next?"Next owned pick "+next.id+" after "+intervening.length+" intervening picks.":"No remaining owned pick after this selection."}</p>
    <p>Compare explicit candidates with supplied season-total projections. No probabilities, forecast of opponent behavior or automatic pick. Rankings use ascending supplied rank, equal ranks use player ID order; explicit opponent orders must cover the initially available pool.</p>
    <div className="mock-draft-controls">
      <label>Guidance projection source <select value={source} onChange={e=>setSource(e.target.value)}><option value="">Structural only (numeric values unavailable)</option>{sources.map(d=><option key={d.id}>{d.id}</option>)}</select></label>
      <label>Guidance objective <select value={objective} onChange={e=>setObjective(e.target.value as Objective)}>
        <option value="current">Current starter contribution</option><option value="replacement">Completed-roster replacement</option><option value="scarcity">Scarcity components</option><option value="flexibility">Flexibility components</option><option value="future">Conditional future value</option><option value="cost">Conditional opportunity cost</option>
      </select></label>
      <label>Current screening <select value={currentRanking} onChange={e=>setCurrentRanking(e.target.value)}><option value="">Nominated player IDs</option>{rankings.map(d=><option key={d.id} value={d.id}>First 12 legal from {d.id}</option>)}</select></label>
      {!currentRanking&&<><label>Current candidate IDs <input value={currentIds} onChange={e=>setCurrentIds(e.target.value)} placeholder="Up to 12 available IDs"/></label><button type="button" onClick={()=>setCurrentIds(session.shortlist.filter(id=>!taken.has(id)).slice(0,12).join(","))}>Use first 12 available shortlist targets</button></>}
      {next&&<><label>Next-pick screening <select value={secondRanking} onChange={e=>setSecondRanking(e.target.value)}><option value="">Nominated player IDs</option>{rankings.map(d=><option key={d.id} value={d.id}>First 6 legal from {d.id}</option>)}</select></label>
      {!secondRanking&&<><label>Next candidate IDs <input value={secondIds} onChange={e=>setSecondIds(e.target.value)} placeholder="Up to 6 initially available IDs"/></label><button type="button" onClick={()=>setSecondIds(session.shortlist.filter(id=>!taken.has(id)).slice(0,6).join(","))}>Use first 6 available shortlist targets for next pick</button></>}</>}
    </div>
    {next&&<details><summary>Conditional opponent scenarios</summary>
      <p>Supply up to three scenarios. Fixed selections name every intervening pick ID in order. Ranked scenarios use one policy per intervening owner: source ranking ID or explicit ordered player IDs. Missing or illegal fixed selections block that branch.</p>
      <p>Intervening: {intervening.map(p=>p.id+" ("+teams.get(p.ownerTeamId)+")").join(", ")||"None"}</p>
      <div className="mock-draft-controls">
        <button type="button" onClick={()=>setScenarioText(JSON.stringify([{id:"Fixed",kind:"fixed",picks:intervening.map(p=>({pickId:p.id,playerId:""}))}],null,2))}>Prepare fixed scenario</button>
        <button type="button" onClick={()=>setScenarioText(JSON.stringify([{id:"Ranked",kind:"ranked",policies:[...new Set(intervening.map(p=>p.ownerTeamId))].map(teamId=>({teamId,kind:"source",rankingId:""}))}],null,2))}>Prepare ranked scenario</button>
      </div>
      <label>Opponent scenarios JSON <textarea rows={6} maxLength={220000} value={scenarioText} onChange={e=>setScenarioText(e.target.value)}/></label>
    </details>}
    <button type="button" disabled={running||(!currentRanking&&!currentIds.trim())} onClick={start}>Evaluate next-pick guidance</button>{" "}
    {running&&<button type="button" onClick={()=>{if(active.current)active.current.cancelled=true;}}>Cancel guidance</button>}
    {running&&<p role="status">Evaluating bounded local comparisons.</p>}
    {error&&<p role="alert">{error}</p>}
    {result&&<>
      <p role="status">{result.stop?"Incomplete: "+result.stop:"Bounded evaluation finished"}. {result.coverage.screened} of {result.coverage.available} current players checked; {result.coverage.eligible} eligible; {result.coverage.ineligible} ineligible; {result.coverage.unexamined} unexamined. {result.coverage.selected} selected, {result.coverage.excludedEligible} eligible outside selected scope. {result.rows.filter(r=>r.status==="complete").length} preliminary comparisons completed, {result.rows.filter(r=>r.status==="incomplete").length} incomplete, {result.rows.filter(r=>r.status==="pending").length} unevaluated.</p>
      {result.coverage.requestedIneligible.length>0&&<p>Ineligible nominees: {result.coverage.requestedIneligible.map(label).join(", ")}.</p>}
      <p>Projection source: {selectedSource?selectedSource.id+" / "+selectedSource.scoring+" / "+selectedSource.evidence.asOfUtc+" (supplied source, external validation and freshness unverified)":"None; structural evidence only"}.</p>
      <p>Work: {result.work.assignments}/384 assignments; {result.work.feasibility}/12000 feasibility checks; {result.work.combinations}/216 next-pick combinations; {fmt(result.work.elapsedMs)} ms; zero simulation paths.</p>
      <p>Scenario branches: {result.rows.flatMap(r=>r.branches).filter(b=>b.status==="resolved").length} resolved; {result.rows.flatMap(r=>r.branches).filter(b=>b.status==="blocked").length} blocked; {result.rows.flatMap(r=>r.branches).filter(b=>b.status==="incomplete").length} incomplete; {result.rows.flatMap(r=>r.branches).filter(b=>b.status==="no-next").length} with no next pick.</p>
      <p>Best observed within evaluated scope only. A smaller completion loss does not necessarily imply greater completed value. Resolved scalar values appear first, then separately labeled bounds, then unavailable values. Equal displayed rank does not imply statistical superiority; exact scalar ties use player ID order. Scarcity and flexibility retain separate components, without scalar ordering. Unresolved ranges are conditional, not statistical intervals.</p>
      {(objective==="future"||objective==="cost")&&<label>Objective scenario <select value={scenarioId} onChange={e=>setScenarioId(e.target.value)}>{result.rows[0]?.branches.map(b=><option key={b.scenarioId}>{b.scenarioId}</option>)}</select></label>}
      <div className="draft-research-table"><table><thead><tr><th>Candidate</th><th>Current contribution</th><th>Replacement</th><th>Scarcity / flexibility</th><th>Conditional outcomes</th><th>Actions</th></tr></thead>
        <tbody>{ordered.map(row=><tr key={row.playerId}><th scope="row">{label(row.playerId)}<p>{row.status}</p></th><td>{fmt(row.current)}</td><td>{fmt(row.replacement)}<p>Required completion {fmt(row.requiredCompletion)}</p>{row.reason&&<p>{row.reason}</p>}</td>
          <td>Starters {fmt(row.beforeStarters)} to {fmt(row.afterStarters)}; jointly fillable {fmt(row.possibleStarters)}. Room {fmt(row.remainingCapacity)}; legal additions {fmt(row.legalAdditions)}.<p>Legal supply: {description(row.supply)}. Unfilled starter sets: {description(row.demand)}.</p></td>
          <td>{!row.branches.length&&"No opponent scenario selected."}{row.branches.map(b=><details key={b.scenarioId}><summary>{b.scenarioId}: {b.status} | {b.best?fmt(b.best.points)+(b.status==="resolved"?" resolved":" observed lower bound"):"Unavailable"}</summary>
            {b.reason&&<p>{b.reason}</p>}
            <p>Current selection: {label(row.playerId)}.</p>
            <ol>{b.path.map(p=><li key={p.pickId}>{p.pickId} | {teams.get(p.teamId)} selected {label(p.playerId)}</li>)}</ol>
            {b.coverage&&<p>{b.coverage.screened}/{b.coverage.available} checked; {b.coverage.eligible} legal, {b.coverage.ineligible} illegal, {b.coverage.unexamined} unexamined; {b.coverage.selected} selected, {b.coverage.excludedEligible} legal outside selected scope; {b.alternatives.length} evaluated, {b.coverage.selected-b.alternatives.length} selected unevaluated. {b.coverage.requestedUnavailable.length} nominated unavailable; {b.coverage.requestedIneligible.length} nominated illegal.</p>}
            <ul>{b.alternatives.map(a=><li key={a.playerId}>{b.nextPickId}: {label(a.playerId)} - {a.completion.status==="scored"?fmt(a.completion.points):a.completion.reason}</li>)}</ul>
            {b.best&&<p>Best observed next pick {label(b.best.playerId)}. Static completion loss {fmt(b.cost)} {b.costKind==="upper-bound"?"(upper bound)":b.costKind==="exact"?"(resolved)":"(unavailable)"}.</p>}
            {b.status==="resolved"&&b.best&&<p>Difference from highest resolved observed completion in this scenario: {fmt(b.best.points-resolvedBest.get(b.scenarioId)!)}.</p>}
            {b.status==="incomplete"&&b.best&&<p>Difference from highest observed completion in this scenario: {fmt(b.best.points-observedBest.get(b.scenarioId)!)} (difference of observed values only; unresolved comparison).</p>}
          </details>)}</td>
          <td><button type="button" disabled={taken.has(row.playerId)||session.shortlist.includes(row.playerId)} onClick={()=>pin(row.playerId)}>Pin {label(row.playerId)}</button><button type="button" disabled={taken.has(row.playerId)} onClick={()=>stage(row.playerId)}>Stage {label(row.playerId)}</button></td></tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}
