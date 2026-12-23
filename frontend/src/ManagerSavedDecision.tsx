import {useEffect,useState} from "react";
import {api} from "./lib/api";
import {sameSavedBuild} from "./lib/savedResultIdentity";
import type {BackgroundRunRecord,SnapshotSummary} from "./types/api";

export function ManagerSavedDecision({snapshot,teamId,runs,runListStatus,openTransaction,openSavedAnalyses,earlierSource}:{
  snapshot:SnapshotSummary;teamId:number;runs:readonly BackgroundRunRecord[];runListStatus:string;
  openTransaction:(id:string)=>void;openSavedAnalyses:()=>void;earlierSource:boolean;
}){
  const related=runs.filter(run=>
    (run.run_type==="action_search" && run.action_search_context?.requesting_team_id===teamId) ||
    (run.run_type==="manual_scenario" && run.mixed_plan && run.plan_requesting_team_id===teamId));
  const matching=related.filter(run=>run.snapshot_id===snapshot.snapshot_id).sort((a,b)=>
    b.created_at_utc.localeCompare(a.created_at_utc));
  const latest=matching[0];
  const usable=matching.find(run=>run.status==="completed"&&run.result_available&&
    Date.parse(run.expires_at_utc)>Date.now());
  const key=JSON.stringify([snapshot.snapshot_id,snapshot.canonical_sha256,teamId,usable?.run_id,usable?.request_sha256]);
  const [proof,setProof]=useState<{key:string;valid:boolean}>();
  useEffect(()=>{
    if(earlierSource||!usable)return;
    const controller=new AbortController();
    const read=usable.run_type==="action_search"?api.actionResult:api.manualScenarioResult;
    void read(usable.run_id,controller.signal).then(value=>{
      if(controller.signal.aborted)return;
      const provenance=value.result?.provenance;
      const valid=value.run.run_id===usable.run_id&&value.run.snapshot_id===snapshot.snapshot_id&&
        value.run.run_type===usable.run_type&&value.run.status==="completed"&&value.run.result_available&&
        value.run.request_sha256===usable.request_sha256&&sameSavedBuild(value.run.build,usable.build)&&
        provenance?.canonical_sha256===snapshot.canonical_sha256&&provenance?.snapshot_id===snapshot.snapshot_id;
      setProof({key,valid});
    },()=>{if(!controller.signal.aborted)setProof({key,valid:false})});
    return ()=>controller.abort();
  },[key,usable,earlierSource,snapshot.snapshot_id,snapshot.canonical_sha256]);
  const verified=proof?.key===key?proof.valid:undefined;
  return <section aria-label="Saved transaction evidence">
    <h3>Saved transaction evidence</h3>
    {runListStatus!=="loaded"?<p>{runListStatus==="loading"?"Checking saved analyses...":"Saved analyses are unavailable."}</p>:
      earlierSource?<p>This is an earlier saved source. Review historical analyses separately.</p>:<>
        {latest && latest.run_id!==usable?.run_id&&<p>Latest matching run: {Date.parse(latest.expires_at_utc)<=Date.now()?
          "expired":latest.status.replaceAll("_"," ")}.</p>}
        {usable && verified===true?<button type="button" className="workspace-action" onClick={()=>openTransaction(usable.run_id)}>
          Open {usable.mixed_plan?"mixed plan":usable.action_search_context?.includes_acquisitions?"acquisition":"transaction search"} analysis {usable.run_id.slice(0,8)}
        </button>:usable?<p>{verified===false?"Saved transaction identity could not be verified.":"Verifying saved analysis..."}</p>:
          <p>No available saved transaction analysis for this team and source.</p>}
      </>}
    <button type="button" className="workspace-action" onClick={openSavedAnalyses}>Browse saved analyses</button>
  </section>;
}
