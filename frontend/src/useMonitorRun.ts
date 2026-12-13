import {useEffect,useState} from "react";
import {api,ApiError} from "./lib/api";
import type {BackgroundRunRecord,SnapshotSummary} from "./types/api";

type MonitorResult={run?:BackgroundRunRecord; unavailable?:string};
const active=new Set(["queued","running","cancel_requested"]);

export function useMonitorRun(snapshot:SnapshotSummary,runId?:string|null){
  const key=runId?JSON.stringify([snapshot.snapshot_id,snapshot.canonical_sha256,runId]):null;
  const [current,setCurrent]=useState<{key:string;result:MonitorResult}>();
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    if(!key || !runId)return;
    const controller=new AbortController();
    let timer:number|undefined;
    const publish=(result:MonitorResult)=>setCurrent({key,result});
    const poll=async()=>{
      try{
        const run=await api.run(runId,controller.signal);
        if(controller.signal.aborted)return;
        if(!run || run.run_id!==runId){
          publish({unavailable:"The returned run identity does not match this URL."});
          return;
        }
        if(run.snapshot_id!==snapshot.snapshot_id){
          publish({unavailable:"This run belongs to a different snapshot."});
          return;
        }
        if(!["baseline","action_search","manual_scenario"].includes(run.run_type)){
          publish({unavailable:"This run type is incompatible with the monitor."});
          return;
        }
        const remaining=Date.parse(run.expires_at_utc)-Date.now();
        if(!active.has(run.status) && !(remaining>0)){
          publish({unavailable:"This retained run has expired or its retention time is unavailable."});
          return;
        }
        publish({run});
        if(active.has(run.status))timer=window.setTimeout(()=>void poll(),1500);
        else timer=window.setTimeout(()=>void poll(),Math.min(remaining,2_147_483_647));
      }catch(cause){
        if(controller.signal.aborted)return;
        publish({unavailable:cause instanceof ApiError && cause.status===404
          ?"This run is missing or no longer retained.":"Run status could not be verified."});
      }
    };
    void poll();
    return()=>{controller.abort();window.clearTimeout(timer);};
  },[key,runId,revision,snapshot.snapshot_id]);
  const result=key && current?.key===key?current.result:undefined;
  return {result,loading:Boolean(key && !result),retry:()=>setRevision(value=>value+1)};
}
