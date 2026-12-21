import {useEffect,useRef,useState} from "react";
import {api} from "./lib/api";

import type {TransactionFreshness} from "./types/api";

export function RetainedTransactionFreshness({runId,requestSha,snapshotId,canonicalSha,candidateId}:{
  runId:string;requestSha:string;snapshotId:string;canonicalSha:string;candidateId?:string;
}) {
  const [result,setResult]=useState<TransactionFreshness>();
  const [status,setStatus]=useState("");
  const request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function check() {
    request.current?.abort();
    const controller=new AbortController();
    request.current=controller;
    setResult(undefined);
    setStatus("Checking saved source evidence.");
    try {
      const value=await api.transactionFreshness(runId,candidateId,controller.signal);
      if(controller.signal.aborted) return;
      if(value.run_id!==runId || value.request_sha256!==requestSha ||
        value.candidate_id!==(candidateId??null) || value.original_source.snapshot_id!==snapshotId ||
        value.original_source.canonical_sha256!==canonicalSha) {
        setStatus("The freshness response does not match this retained evidence.");
        return;
      }
      setResult(value);
      setStatus("");
    } catch {
      if(!controller.signal.aborted) setStatus("Freshness could not be verified. The original saved result remains available.");
    }
  }
  return <section aria-label="Saved result freshness">
    <button type="button" onClick={()=>void check()}>Check saved result freshness</button>
    <p role="status">{status || (!result?"Latest-source freshness has not been checked.":"")}</p>
    {result && <div>
      <p>Original source: {result.original_source.snapshot_id} · {new Date(result.original_source.retrieved_at_utc).toLocaleString()}</p>
      <p>{result.freshness==="current"?"Latest verified source matches the original.":result.freshness==="earlier"?
        "Earlier source. This result remains associated with its original snapshot.":"Latest source could not be verified."}</p>
      {result.latest_verified_source && <p>Latest verified source: {result.latest_verified_source.snapshot_id} · {new Date(result.latest_verified_source.retrieved_at_utc).toLocaleString()}</p>}
      <p>Original result identity: {result.original_assessment.retained_identity_verified?"Verified":"Unverified"}.</p>
      <p>Original matched coverage: {result.original_assessment.retained_coverage_complete===null?"Unverified":result.original_assessment.retained_coverage_complete?"Complete":"Incomplete"}.</p>
      <p>Original achieved precision: {result.original_assessment.retained_precision_reached===null?"Evidence unavailable":result.original_assessment.retained_precision_reached?"Target met":"Target unmet"}.</p>
      {result.latest_assessment && <>
        <p>Exact request on latest source: {result.latest_assessment.exact_request_identity?"Yes":"Unverified or different"}.</p>
        <p>Compatibility assessment: {result.latest_assessment.disposition.replaceAll("_"," ")}.</p>
        {result.latest_assessment.reasons.length>0 && <ul>{result.latest_assessment.reasons.map(reason=><li key={reason}>{reason.replaceAll("_"," ")}</li>)}</ul>}
      </>}
      {result.freshness==="earlier" && <p>Changes may affect analytical results. Compatibility checks do not recompute results or authorize reuse.</p>}
    </div>}
  </section>;
}
