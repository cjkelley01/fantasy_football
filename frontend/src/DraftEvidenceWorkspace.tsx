import {useState} from "react";
import {validatePreseasonDatasets,type PreseasonDataset} from "./lib/draftEvidence";
import {rulesLabel} from "./lib/draftRules";
import {draftedPlayers,reviseDraftRules,type DraftSession} from "./lib/mockDraft";
import {inspectDraftCandidate,sourceCompatible} from "./lib/draftValuation";

export function DraftEvidenceWorkspace({session,commit,pin}:{
  session:DraftSession;commit:(build:()=>DraftSession)=>boolean;pin:(id:string)=>void;
}) {
  const [payload,setPayload]=useState("");
  const [revision,setRevision]=useState("");
  const [error,setError]=useState("");
  const [filter,setFilter]=useState("");
  const [position,setPosition]=useState("");
  const [team,setTeam]=useState("");
  const [candidate,setCandidate]=useState("");
  const [source,setSource]=useState("");
  const [checked,setChecked]=useState<{session:DraftSession;team:string;candidate:string;source:string;result:ReturnType<typeof inspectDraftCandidate>;elapsed:number}>();
  const rules=session.config.rules,datasets=session.preseasonDatasets??[];
  const taken=new Set(draftedPlayers(session));
  const names=new Map(session.config.players.map(p=>[p.id,p.name]));
  const teams=new Map(session.config.teams.map(t=>[t.id,t.name]));
  const positions=new Map(rules?.eligibility.map(row=>[row.playerId,row.positions]));
  const codes=[...new Set(rules?.eligibility.flatMap(row=>row.positions))].sort();
  const compatible=rules?datasets.filter(d=>sourceCompatible(rules,d)):[];
  const index=new Map(datasets.map(d=>[d.id,new Map(d.rows.map(row=>[row.playerId,row]))]));
  const selected=datasets.find(d=>d.id===source);
  const available=session.config.players.filter(p=>!taken.has(p.id));
  const result=checked?.session===session&&checked.team===team&&checked.candidate===candidate&&checked.source===source?checked:null;
  const fmt=(n:number|null|undefined)=>n==null?"Unavailable":String(n);
  function dataLabel(d:PreseasonDataset,id:string){
    const value=index.get(d.id)?.get(id);
    return d.kind==="eligibility"?value?.positions?.join(", ")??"Unavailable":fmt(value?.value);
  }
  function applyData(){
    try{
      const next=validatePreseasonDatasets(JSON.parse(payload),session.config);
      if(commit(()=>({...session,preseasonDatasets:next}))){setPayload("");setError("");setSource("");setChecked(undefined);}
    }catch(reason){setError(reason instanceof Error?reason.message:"Invalid preseason sources.");}
  }
  function inspect(){
    setChecked(undefined);setError("");
    try{
      const started=performance.now();
      const value=inspectDraftCandidate(session,team,candidate,selected);
      setChecked({session,team,candidate,source,result:value,elapsed:performance.now()-started});
    }catch(reason){setError(reason instanceof Error?reason.message:"Unable to compare draft candidate.");}
  }
  return <section className="scenario-analysis" aria-label="Rules and source research">
    <h2>Rules and source research</h2>
    {rules?<><p>{rulesLabel(rules)}</p>
      <p>League {rules.leagueId} · {rules.season} · Revision {rules.revision} · Scoring {rules.scoring}</p>
      <p>Pick transfers: {rules.trades}. Keepers: {rules.keeperStatus}. {rules.slots.length} roster slots; {rules.slots.filter(s=>s.kind==="starter").length} starters.</p>
      <details><summary>Configuration evidence and full pick sequence</summary>
        <p>Retained local revisions: {session.ruleRevisions?.map(row=>row.revision).join(", ")||"None"}.</p>
        <ul>{[rules.rulesEvidence,rules.pickEvidence,rules.keeperEvidence].map((e,i)=>
          <li key={i}>{["Rules","Picks","Keepers"][i]}: {e.classification} · {e.reference} · {e.asOfUtc} · {e.sha256??"No digest"} · {e.reviewReference??"No review reference"}</li>)}</ul>
        <ul>{rules.slots.map(slot=><li key={slot.id}>{slot.id} ({slot.kind}): {slot.positions.join("/")}</li>)}</ul>
        <ol>{rules.picks.map(p=><li key={p.id}>{p.id}: {teams.get(p.originalTeamId)} → {teams.get(p.ownerTeamId)} {p.keeperPlayerId&&<>· Keeper {names.get(p.keeperPlayerId)} ({p.keeperPlayerId})</>}</li>)}</ol>
        <label>Revised rules JSON <textarea rows={5} maxLength={220000} value={revision} onChange={event=>setRevision(event.target.value)}/></label>
        <button type="button" disabled={!revision.trim()} onClick={()=>{if(commit(()=>reviseDraftRules(session,JSON.parse(revision))))setRevision("");}}>Apply next configuration revision</button>
      </details></>:<p>Versioned rules unavailable. Use explicit configuration JSON to establish league, complete pick ownership, keeper disposition and roster eligibility. This board remains a generic rehearsal.</p>}
    <details><summary>Import independent preseason sources</summary>
      <p>Supply an array of datasets with ID, kind (projection, ranking, adp, eligibility), season, scoring, horizon, population, format, evidence classification/reference/SHA-256/review reference/UTC timestamp and rows (playerId, value, positions). Use null for missing values. Import replaces the source set only.</p>
      <button type="button" onClick={()=>setPayload(JSON.stringify([{id:"",kind:"projection",season:rules?.season??null,scoring:rules?.scoring??"",horizon:"preseason-season-total",population:"",format:"",evidence:{classification:"supplied",reference:"",sha256:null,reviewReference:null,asOfUtc:""},rows:session.config.players.map(p=>({playerId:p.id,value:null,positions:null}))}],null,2))}>Prepare source template</button>
      <label>Preseason sources JSON <textarea rows={6} maxLength={220000} value={payload} onChange={event=>setPayload(event.target.value)}/></label>
      <button type="button" disabled={!payload.trim()} onClick={applyData}>Apply preseason sources</button>
    </details>
    {error&&<p role="alert">{error}</p>}
    {datasets.length?<><ul>{datasets.map(d=><li key={d.id}><strong>{d.id}</strong> · {d.kind} · {d.season} · {d.scoring} · {d.horizon} · {d.population} · {d.format} · {d.evidence.reference} · {d.evidence.classification} · {d.evidence.asOfUtc} (supplied vintage, freshness unverified){rules&&d.kind==="projection"?(sourceCompatible(rules,d)?" · compatible context":" · incompatible with rules"):""} · {d.rows.length} supplied rows</li>)}</ul>
      <div className="mock-draft-controls"><label>Source player search <input type="search" value={filter} onChange={event=>setFilter(event.target.value)}/></label>
      <label>Source position <select value={position} onChange={event=>setPosition(event.target.value)}><option value="">All positions</option>{codes.map(code=><option key={code}>{code}</option>)}</select></label></div>
      <div className="draft-research-table"><table><thead><tr><th>Player</th><th>Rules eligibility</th>{datasets.map(d=><th key={d.id}>{d.id} ({d.kind})</th>)}<th>Target</th></tr></thead>
        <tbody>{session.config.players.filter(p=>(!position||positions.get(p.id)?.includes(position))&&((p.name+" "+p.id).toLowerCase().includes(filter.toLowerCase()))).map(p=><tr key={p.id}><th scope="row">{p.name} ({p.id})</th><td>{positions.get(p.id)?.join("/")??"Unavailable"}</td>{datasets.map(d=><td key={d.id}>{dataLabel(d,p.id)}</td>)}<td><button type="button" disabled={taken.has(p.id)||session.shortlist.includes(p.id)} onClick={()=>pin(p.id)} aria-label={"Pin source target "+p.name+" ("+p.id+")"}>{taken.has(p.id)?"Drafted":session.shortlist.includes(p.id)?"Pinned":"Pin"}</button></td></tr>)}</tbody>
      </table></div></>:<p>No independent preseason sources supplied.</p>}
    {rules&&<section aria-label="Roster-aware comparison">
      <h3>Roster-aware comparison</h3>
      <p>Choose one candidate and one compatible season-total source. Comparison uses the available pool without predicting opponents' picks. It is a static roster comparison, not a recommendation or weekly forecast.</p>
      <div className="mock-draft-controls">
        <label>Valuation team <select value={team} onChange={event=>setTeam(event.target.value)}><option value="">Select team</option>{session.config.teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        <label>Valuation candidate <select value={candidate} onChange={event=>setCandidate(event.target.value)}><option value="">Select available player</option>{available.map(p=><option key={p.id} value={p.id}>{p.name} ({p.id})</option>)}</select></label>
        <label>Valuation source <select value={source} onChange={event=>setSource(event.target.value)}><option value="">Structural comparison only</option>{compatible.map(d=><option key={d.id}>{d.id}</option>)}</select></label>
        <button type="button" disabled={!team||!available.some(p=>p.id===candidate)} onClick={inspect}>Compare candidate</button>
      </div>
      {result?<><p>{result.result.legal?"Fits current roster":"Blocked by roster eligibility"}. {result.result.remainingCapacity} roster places remain. {result.result.currentStarters} of {result.result.requiredStarters} starters currently fillable; {result.result.possibleStarters} jointly fillable from available pool.</p>
        <p>Available supply by exclusive eligibility set: {result.result.supply.map(([key,count])=>key+": "+count).join("; ")||"None"}. Legal additions by exclusive eligibility set: {result.result.legalSupply.map(([key,count])=>key+": "+count).join("; ")||"None"}. Unfilled starting slot sets in structural assignment: {result.result.demand.map(([key,count])=>key+": "+count).join("; ")||"None"}.</p>
        <p>Current projected starter points: {fmt(result.result.current?.points)} · With candidate: {fmt(result.result.withCandidate?.points)} · Marginal current contribution: {result.result.current&&result.result.withCandidate?fmt(result.result.withCandidate.points-result.result.current.points):"Unavailable"}</p>
        <p>Completed roster with candidate: {fmt(result.result.completed?.withCandidate.points)} · Best completed roster excluding candidate: {fmt(result.result.completed?.withoutCandidate.points)} · Replacement comparison: {fmt(result.result.completed?.delta)}</p>
        {result.result.reason&&<p>{result.result.reason}</p>}
        <p>Local comparison elapsed: {result.elapsed.toFixed(1)} ms.</p>
      </>:<p>Comparison unavailable. Select and check an exact current roster and candidate.</p>}
    </section>}
  </section>;
}
