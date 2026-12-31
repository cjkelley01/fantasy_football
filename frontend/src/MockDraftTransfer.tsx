import {useState} from "react";
import {mockLedger,restoreMockDraft,type DraftSession} from "./lib/mockDraft";

function LedgerComparison({current,incoming}:{current:DraftSession;incoming:DraftSession}) {
  const before=mockLedger(current), after=mockLedger(incoming);
  const changed=before.filter((entry,i)=>JSON.stringify(entry)!==JSON.stringify(after[i]));
  const first=changed[0]??after[before.length];
  return <p>{first?`First ledger difference at pick ${first.pick}. ${changed.length} existing picks would change or disappear.`:"Recorded picks match."}
    {JSON.stringify(current.config)!==JSON.stringify(incoming.config)&&" Draft configurations differ."}</p>;
}

export function MockDraftTransfer({session,restore}:{
  session?:DraftSession;restore:(draft:DraftSession)=>boolean;
}) {
  const [payload,setPayload]=useState("");
  const [preview,setPreview]=useState<DraftSession>();
  const [error,setError]=useState("");
  const [status,setStatus]=useState("");
  const download=session?JSON.stringify(session):undefined;
  function inspect() {
    setPreview(undefined);setError("");setStatus("");
    try {
      setPreview(restoreMockDraft(JSON.parse(payload)));
    } catch(reason) {
      setError(reason instanceof Error?reason.message:"The mock backup could not be read.");
    }
  }

  const preparationFields = [
    ["shortlist","shortlist order or membership"],["research","player research"],
    ["researchNotes","personal notes"],["preseasonDatasets","preseason sources"],
    ["ruleRevisions","rule history"],["handoffInputs","season handoff"]
  ] as const;
  const changes=session && preview ? preparationFields
    .filter(([field])=>JSON.stringify(session[field])!==JSON.stringify(preview[field]))
    .map(([,label])=>label) : [];
  const nextTeam=preview?.config.pickOrder[preview.picks.length];
  return <details className="scenario-analysis">
    <summary>Back up or restore a mock session</summary>
    <p>A backup includes the supplied configuration, confirmed picks, shortlist order, versioned rules and any supplied research, sources and notes. Keep it if you need to recover the rehearsal outside this browser.</p>
    {download && <p><a download="fantasyos-mock-draft.json"
      href={`data:application/json;charset=utf-8,${encodeURIComponent(download)}`}>Download mock session</a></p>}
    <label htmlFor="mock-session-backup">Saved mock session JSON</label>
    <textarea id="mock-session-backup" rows={6} maxLength={300000} value={payload} onChange={event=>{
      setPayload(event.target.value);setPreview(undefined);setError("");setStatus("");
    }}/>
    <p><button type="button" disabled={!payload.trim()} onClick={inspect}>Preview session backup</button></p>
    {error && <p role="alert">{error}</p>}
    {preview && <section aria-label="Session restore preview">
      <h2>Session restore preview</h2>
      {session&&<LedgerComparison current={session} incoming={preview}/> }
      <p>{preview.picks.length} of {preview.config.pickOrder.length} picks recorded. {nextTeam
        ?`Next pick: ${preview.config.teams.find(team=>team.id===nextTeam)?.name}.`:"Mock draft complete."}</p>
      {preview.config.rules&&<p>Rules: {preview.config.rules.leagueId} ? {preview.config.rules.season} ? revision {preview.config.rules.revision} ? {preview.config.rules.keepers.length} keepers.</p>}
      {preview.preseasonDatasets&&<p>{preview.preseasonDatasets.length} independent preseason sources.</p>}
      {preview.research&&<p>Research: {preview.research.source} ? {preview.research.season} ? {preview.research.players.length} supplied rows.</p>}
      <p>Shortlist: {preview.shortlist.length?preview.shortlist.map(id=>`${preview.config.players.find(player=>player.id===id)?.name ?? "Player"} (${id})`).join(", "):"Empty"}.</p>
      {changes.length>0 && <p>Restoring will change your saved preparation ({changes.join(", ")}).</p>}
      <p>{session?"Restoring replaces the current browser-local draft. Download it first if you want to keep it.":"Restoring saves the previewed draft to this browser."}</p>
      <button type="button" onClick={()=>{
        if (restore(preview)) {
          setPreview(undefined);setPayload("");setStatus("Mock session restored.");
        }
      }}>Restore previewed session</button>
      <button type="button" onClick={()=>setPreview(undefined)}>Cancel restore</button>
    </section>}
    {status && <p role="status">{status}</p>}
  </details>;
}
