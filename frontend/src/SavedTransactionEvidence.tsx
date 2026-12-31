import {privateBrowser} from "./privateBrowser";
import {useEffect,useMemo,useState} from "react";
import {api} from "./lib/api";
import {OpportunityExplorer} from "./OpportunityExplorer";
import {sameSavedBuild} from "./lib/savedResultIdentity";
import {TradeLab} from "./TradeLab";
import type {BackgroundRunRecord,SnapshotSummary} from "./types/api";

export function SavedTransactionEvidence({runId,active,back}:{
  runId:string; active?:SnapshotSummary; back:()=>void;
}) {
  const [evidence,setEvidence]=useState<{run:BackgroundRunRecord;snapshot:SnapshotSummary}>();
  const run=evidence?.run;
  const runs=useMemo(()=>run?[run]:[],[run]);
  const [error,setError]=useState<string>();
  const [attempt,retry]=useState(0);
  const [cancelling,setCancelling]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    let previous: {run:BackgroundRunRecord;snapshot:SnapshotSummary}|undefined;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const run=await api.run(runId,controller.signal);
        if (controller.signal.aborted) return;
        if (run.run_id!==runId || (run.run_type!=="manual_scenario" && run.run_type!=="action_search"))
          throw new Error("The server returned a different transaction analysis.");
        if (previous && (run.snapshot_id!==previous.run.snapshot_id || run.run_type!==previous.run.run_type ||
          run.request_sha256!==previous.run.request_sha256 || !sameSavedBuild(run.build,previous.run.build))) throw new Error("The accepted analysis identity changed.");
        const snapshot=previous?.snapshot ?? await api.snapshot(run.snapshot_id,controller.signal);
        if (controller.signal.aborted) return;
        if (snapshot.snapshot_id!==run.snapshot_id) throw new Error("The saved source snapshot does not match the run.");
        previous={run,snapshot};
        setEvidence(previous);
        if (isPending(run)) timer=setTimeout(()=>void load(),1500);
      } catch(reason) {
        if (!controller.signal.aborted) {
          setEvidence(undefined);
          setError(reason instanceof Error?reason.message:"Saved evidence could not be loaded.");
        }
      }
    }
    void load();
    return ()=>{controller.abort(); clearTimeout(timer);};
  },[runId,attempt]);
  async function cancel() {
    if(!run||cancelling)return;
    setCancelling(true);
    try {await api.cancelRun(run.run_id);retry(n=>n+1)}
    catch(reason){setError(reason instanceof Error?reason.message:"Cancellation could not be requested.")}
    finally{setCancelling(false)}
  }
  return <article className="transactions-workspace">
    <button type="button" onClick={back}>Back to Saved Analyses</button>
    <h1>Saved transaction analysis</h1>
    {error && <p role="alert">{error} <button type="button" onClick={()=>{setError(undefined);retry(n=>n+1);}}>Check saved analysis again</button></p>}
    {!error && !evidence && <p role="status">Loading the saved run and its source snapshot.</p>}
    {evidence && <>
      <p>{active?.snapshot_id===evidence.snapshot.snapshot_id &&
          active.canonical_sha256===evidence.snapshot.canonical_sha256
        ? "Matches the active saved snapshot. Latest-source freshness is a separate check."
        : active?"Different from the active saved snapshot. Roster and availability may differ.":"No active snapshot is available for comparison."}</p>
      <p>Run {evidence.run.run_id} · {evidence.snapshot.league_name ?? "League"} · season {evidence.snapshot.season}
        {" · "}saved weeks {evidence.snapshot.first_simulation_week}–{evidence.snapshot.final_simulation_week}</p>
      <p>Source snapshot {evidence.snapshot.snapshot_id} · retrieved {new Date(evidence.snapshot.retrieval_finished_at_utc).toLocaleString()}</p>
      <details className="saved-result-identity"><summary>Saved request and source identity</summary><dl>
        <dt>Request SHA-256</dt><dd>{evidence.run.request_sha256}</dd>
        <dt>Canonical source SHA-256</dt><dd>{evidence.snapshot.canonical_sha256}</dd>
        <dt>Execution build</dt><dd>{evidence.run.build.build_revision ?? "Revision unavailable"} / {evidence.run.build.package_version}</dd>
      </dl></details>
      {isPending(evidence.run) ? <><p role="status">Analysis {evidence.run.status.replaceAll("_"," ")}. You can leave and reopen this link.</p>
        {!privateBrowser && evidence.run.mixed_plan && <button type="button" disabled={cancelling||evidence.run.status==="cancel_requested"} onClick={()=>void cancel()}>Cancel saved analysis</button>}</> :
        evidence.run.status!=="completed" || !evidence.run.result_available ?
          <p role="status">{evidence.run.error_message ?? `Analysis ${evidence.run.status}. No saved result is available.`}</p> :
        evidence.run.run_type==="action_search"
        ? <OpportunityExplorer snapshot={evidence.snapshot} runs={runs} preferredRunId={runId} retainedOnly/>
        : <TradeLab snapshot={evidence.snapshot} preferredRunId={runId} expectedSavedRun={evidence.run} retainedOnly/>}
    </>}
  </article>;
}


function isPending(run:BackgroundRunRecord) {
  return run.status==="queued" || run.status==="running" || run.status==="cancel_requested";
}
