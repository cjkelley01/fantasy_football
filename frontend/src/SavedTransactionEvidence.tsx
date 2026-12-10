import {useEffect,useState} from "react";
import {api} from "./lib/api";
import {OpportunityExplorer} from "./OpportunityExplorer";
import {TradeLab} from "./TradeLab";
import type {BackgroundRunRecord,SnapshotSummary} from "./types/api";

export function SavedTransactionEvidence({runId,active,back}:{
  runId:string; active?:SnapshotSummary; back:()=>void;
}) {
  const [evidence,setEvidence]=useState<{run:BackgroundRunRecord;snapshot:SnapshotSummary}>();
  const [error,setError]=useState<string>();
  useEffect(()=>{
    const controller=new AbortController();
    async function load() {
      try {
        const run=await api.run(runId,controller.signal);
        if (run.run_id!==runId || run.status!=="completed" || !run.result_available ||
          (run.run_type!=="manual_scenario" && run.run_type!=="action_search"))
          throw new Error("This saved transaction result is unavailable.");
        const snapshot=await api.snapshot(run.snapshot_id,controller.signal);
        if (snapshot.snapshot_id!==run.snapshot_id) throw new Error("The saved source snapshot does not match the run.");
        if (!controller.signal.aborted) setEvidence({run,snapshot});
      } catch(reason) {
        if (!controller.signal.aborted) setError(reason instanceof Error?reason.message:"Saved evidence could not be loaded.");
      }
    }
    void load();
    return ()=>controller.abort();
  },[runId]);
  return <article className="transactions-workspace">
    <button type="button" onClick={back}>Back to Saved Analyses</button>
    <h1>Saved transaction analysis</h1>
    {error && <p role="alert">{error}</p>}
    {!error && !evidence && <p role="status">Loading the saved run and its source snapshot.</p>}
    {evidence && <>
      <p>{active?.snapshot_id===evidence.snapshot.snapshot_id &&
          active.canonical_sha256===evidence.snapshot.canonical_sha256
        ? "Active snapshot evidence."
        : "Earlier snapshot evidence. The active roster and player availability may differ."}</p>
      <p>Run {evidence.run.run_id} · {evidence.snapshot.league_name ?? "League"} · season {evidence.snapshot.season}
        {" · "}saved weeks {evidence.snapshot.first_simulation_week}–{evidence.snapshot.final_simulation_week}</p>
      <p>Source snapshot {evidence.snapshot.snapshot_id} · retrieved {new Date(evidence.snapshot.retrieval_finished_at_utc).toLocaleString()}</p>
      {evidence.run.run_type==="action_search"
        ? <OpportunityExplorer snapshot={evidence.snapshot} runs={[evidence.run]} preferredRunId={runId} retainedOnly/>
        : <TradeLab snapshot={evidence.snapshot} preferredRunId={runId} retainedOnly/>}
    </>}
  </article>;
}
