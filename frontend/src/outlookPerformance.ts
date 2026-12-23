import {useEffect,useRef} from "react";
import type {SnapshotSummary} from "./types/api";

type View = "home"|"league_overview";
function enabled() {
  try { return sessionStorage.getItem("fantasyos-decision-performance")==="1" }
  catch { return false }
}
let navigation:{view:View;started:number;mode:string}|undefined;

export function markOutlookNavigation(destination:string,mode="client_navigation"){
  if(!enabled()||(destination!=="home"&&destination!=="league"))return;
  navigation={view:destination==="home"?"home":"league_overview",started:performance.now(),mode};
}

export function useOutlookPerformance(view:View,snapshot:SnapshotSummary,readiness:"loading"|"ready"|"unavailable",build?:string|null){
  const context=useRef<{key:string;started:number;reported:boolean;mode:string}|undefined>(undefined);
  const identity=`${snapshot.snapshot_id}:${snapshot.canonical_sha256}`;
  useEffect(()=>{
    if(!enabled())return;
    if(context.current?.key!==identity){
      const routed=navigation?.view===view ? navigation : undefined;
      if(routed)navigation=undefined;
      context.current={key:identity,started:routed?.started??performance.now(),reported:false,
        mode:routed?.mode??"view_mount"};
    }
    const sample=context.current;
    if(readiness==="loading"||sample.reported)return;
    sample.reported=true;
    const resources=performance.getEntriesByType("resource").filter(entry=>
      entry.startTime>=sample.started && new URL(entry.name).origin===window.location.origin &&
      new URL(entry.name).pathname.startsWith("/api/v1/"));
    console.info(JSON.stringify({
      contract:"fantasyos.decision-performance.v1",workflow:view,mode:sample.mode,
      status:readiness,metadata:{snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,
        build_revision:build??null},
      total_wall_ns:Math.round((performance.now()-sample.started)*1e6),
      phases:{browser_api_resource_windows:{inclusive_wall_ns:Math.round(resources.reduce((sum,row)=>sum+row.duration,0)*1e6),
        calls:resources.length,returned:resources.length}},
      phase_clock_scope:"browser_resource_windows_may_overlap",
      unobserved_phases:["render_cpu","source_verification","retention","simulation_baseline","simulation_hypothetical"],
      calling_thread_cpu_ns:null,process_peak_bytes:null,child_process_peak_bytes:null,
    }));
  },[view,identity,readiness,build,snapshot.snapshot_id,snapshot.canonical_sha256]);
}
