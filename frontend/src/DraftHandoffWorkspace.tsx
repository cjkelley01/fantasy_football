import {useEffect,useRef,useState} from "react";
import {api} from "./lib/api";
import {draftIdentity,reconcileDraft,validateHandoffInputs,type DraftRosterEvidence} from "./lib/draftHandoff";
import type {DraftSession} from "./lib/mockDraft";
import type {SnapshotSummary} from "./types/api";

export function DraftHandoffWorkspace({session,snapshot,isCurrent,commit,open}:{
  session:DraftSession;snapshot?:SnapshotSummary;isCurrent:(expected:DraftSession)=>boolean;commit:(expected:DraftSession,inputs:NonNullable<DraftSession["handoffInputs"]>)=>boolean;open?:(destination:"home"|"team")=>void;
}){
  const [payload,setPayload]=useState(()=>session.handoffInputs?JSON.stringify(session.handoffInputs,null,2):"");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [official,setOfficial]=useState<{key:string;value:DraftRosterEvidence}>();
  const [checked,setChecked]=useState<{key:string;receipt:Awaited<ReturnType<typeof reconcileDraft>>}>();
  const active=useRef<AbortController|null>(null);
  const context=JSON.stringify([session.config,session.picks,session.ruleRevisions,session.preseasonDatasets,snapshot?.snapshot_id,snapshot?.canonical_sha256]);
  const key=JSON.stringify([context,payload]);
  const currentKey=useRef(key);currentKey.current=key;
  useEffect(()=>{active.current?.abort();setBusy(false);setChecked(undefined);setError("");return ()=>active.current?.abort();},[key]);
  const receipt=checked?.key===key?checked.receipt:null;
  const observed=official?.key===context?official.value:null;
  async function inspect(prepare:boolean,destination?:"home"|"team"){
    if(!snapshot||!session.config.rules)return;
    active.current?.abort();
    const controller=new AbortController();active.current=controller;setBusy(true);setError("");
    if(!destination)setChecked(undefined);
    try{
      const value=await api.draftRosterEvidence(snapshot.snapshot_id,controller.signal);
      if(controller.signal.aborted||currentKey.current!==key||!isCurrent(session))return;
      if(value.snapshot_id!==snapshot.snapshot_id||value.canonical_sha256!==snapshot.canonical_sha256)throw new Error("Saved snapshot response identity differs from selected evidence.");
      setOfficial({key:context,value});
      if(prepare){
        const sha=await draftIdentity(session);
        if(controller.signal.aborted||currentKey.current!==key||!isCurrent(session))return;
        setPayload(JSON.stringify({draftSha256:sha,snapshotId:value.snapshot_id,canonicalSha256:value.canonical_sha256,
          teams:session.config.teams.map(t=>({draftId:t.id,officialId:null})),
          players:session.config.players.filter(p=>session.picks.includes(p.id)||session.config.rules!.keepers.some(k=>k.playerId===p.id)).map(p=>({draftId:p.id,officialId:null})),
          slots:session.config.rules.slots.map(s=>({draftId:s.id,officialId:null})),
          temporal:{completedAtUtc:null,checkedThroughUtc:null,disposition:"unknown",evidence:null},
          preseasonSourceId:null},null,2));
        return;
      }
      const inputs=validateHandoffInputs(JSON.parse(payload));
      const next=await reconcileDraft(session,value,inputs);
      if(controller.signal.aborted||currentKey.current!==key||!isCurrent(session))return;
      if(destination){
        if(!receipt||next.receiptSha256!==receipt.receiptSha256||!next.eligibleForIndependentAcceptance){
          setChecked({key,receipt:next});throw new Error("Handoff evidence changed. Review the new reconciliation before navigating.");
        }
        open?.(destination);
      }else if(commit(session,inputs))setChecked({key,receipt:next});
    }catch(reason){if(!controller.signal.aborted&&currentKey.current===key&&isCurrent(session))setError(reason instanceof Error?reason.message:"Handoff evidence unavailable.");}
    finally{if(active.current===controller){active.current=null;setBusy(false);}}
  }
  return <section className="scenario-analysis" aria-label="Draft-to-season handoff">
    <h2>Draft-to-season handoff</h2>
    <p>Compare this confirmed draft against the selected immutable saved roster. Supply explicitly reviewed identity mappings and a source attestation covering draft completion through roster observation without intervening transactions. The temporal evidence may stay null for an unresolved report. For acceptance eligibility, supply completedAtUtc, checkedThroughUtc, no-intervening-transactions disposition and operator-attested evidence with reference, digest, review reference and UTC as-of. This check never publishes a roster or creates a forecast.</p>
    {!snapshot||!session.config.rules?<p>Versioned draft rules and selected saved snapshot are required.</p>:<>
      <p>Saved snapshot {snapshot.snapshot_id} | League {snapshot.league_id} | Season {snapshot.season} | Retrieved {snapshot.retrieval_finished_at_utc}</p>
      <button type="button" disabled={busy} onClick={()=>void inspect(true)}>Prepare handoff evidence template</button>
      {observed&&<details><summary>Verified saved roster identity and scoring</summary>
        <p>Canonical digest {observed.canonical_sha256}. Scoring identity {observed.scoring_identity}. Roster source IDs {observed.roster_source_ids.join(", ")||"Unavailable"}.</p>
        <p>Saved teams: {observed.teams.join(", ")}. Slot IDs, capacity and kind: {observed.slots.map(s=>s.join("/")).join("; ")}.</p>
        <ul>{snapshot.players.filter(p=>observed.owners.some(o=>o[0]===p.player_id)).map(p=><li key={p.player_id}>{p.display_name??"Player"} ({p.player_id})</li>)}</ul>
      </details>}
      <label>Handoff evidence JSON <textarea rows={8} maxLength={220000} value={payload} onChange={event=>setPayload(event.target.value)}/></label>
      <button type="button" disabled={busy||!payload.trim()} onClick={()=>void inspect(false)}>Reconcile saved roster</button>
      {busy&&<p role="status">Checking saved evidence.</p>}
      {error&&<p role="alert">{error}</p>}
      {receipt&&<section aria-label="Roster reconciliation receipt">
        <h3>{receipt.eligibleForIndependentAcceptance?"Eligible for independent handoff acceptance":"Handoff unresolved"}</h3>
        <p>Operator attestation is supplied evidence; independent source and handoff acceptance remains required. Preseason input: {receipt.preseasonStatus}. Season-total inputs never become weekly forecasts.</p>
        <p>Receipt SHA-256: {receipt.receiptSha256}</p>
        {receipt.issues.length>0&&<ul>{receipt.issues.map(issue=><li key={issue}>{issue}</li>)}</ul>}
        <table><thead><tr><th>Team</th><th>Expected</th><th>Disposition</th><th>Missing</th><th>Unexpected official IDs</th><th>Conflicts</th><th>Unresolved IDs</th><th>Eligibility discrepancies</th></tr></thead>
          <tbody>{receipt.teams.map(t=><tr key={t.teamId}><th scope="row">{session.config.teams.find(team=>team.id===t.teamId)?.name} ({t.officialTeamId??"Unmapped"})</th><td>{t.expected}</td><td>{t.matched?"Matched":"Unresolved"}</td><td>{t.missing.join(", ")||"None"}</td><td>{t.unexpected.join(", ")||"None"}</td><td>{t.conflicts.join(", ")||"None"}</td><td>{t.unresolved.join(", ")||"None"}</td><td>{t.eligibility.join(", ")||"None"}</td></tr>)}</tbody></table>
        <a download="fantasyos-draft-handoff.json" href={"data:application/json;charset=utf-8,"+encodeURIComponent(JSON.stringify(receipt))}>Download reconciliation receipt</a>
        {receipt.eligibleForIndependentAcceptance&&open&&<div className="mock-draft-controls">
          <button type="button" disabled={busy} onClick={()=>void inspect(false,"home")}>Open saved season outlook</button>
          <button type="button" disabled={busy} onClick={()=>void inspect(false,"team")}>Open saved roster analysis</button>
        </div>}
      </section>}
    </>}
  </section>;
}
