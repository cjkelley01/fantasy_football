import type {ManagerPerspective,SnapshotSummary} from "./types/api";

const key="gridironhq-startup-defaults";
export type StartupManager={leagueSeason:string;managerId:string;teamId:number};
export type StartupDefaults={leagueSeason?:string;manager?:StartupManager};
export const savedLeagueSeason=(snapshot:{league_id:number;season:number})=>snapshot.league_id+":"+snapshot.season;
const validGroup=(value:unknown):value is string=>typeof value==="string" && /^\d+:\d{4}$/.test(value);

export function readStartupDefaults():StartupDefaults {
  try{
    const value=JSON.parse(localStorage.getItem(key) ?? "{}");
    const manager=value?.manager;
    return {
      leagueSeason:validGroup(value?.leagueSeason)?value.leagueSeason:undefined,
      manager:validGroup(manager?.leagueSeason) && typeof manager.managerId==="string" &&
        manager.managerId.length>0 && Number.isSafeInteger(manager.teamId) && manager.teamId>0
        ? {leagueSeason:manager.leagueSeason,managerId:manager.managerId,teamId:manager.teamId}:undefined,
    };
  }catch{return {};}
}

export function writeStartupDefaults(defaults:StartupDefaults){
  if(defaults.leagueSeason || defaults.manager)localStorage.setItem(key,JSON.stringify(defaults));
  else localStorage.removeItem(key);
}

export function newestSavedSnapshot(snapshots:readonly SnapshotSummary[],group?:string){
  return snapshots.filter(row=>group===undefined || savedLeagueSeason(row)===group).sort((a,b)=>
    Date.parse(b.retrieval_finished_at_utc)-Date.parse(a.retrieval_finished_at_utc) ||
    Date.parse(b.published_at_utc)-Date.parse(a.published_at_utc))[0];
}

export function startupManagerChoice(choices:readonly ManagerPerspective[],preference?:StartupManager){
  if(!preference)return undefined;
  const matches=choices.filter(choice=>choice.manager_id===preference.managerId);
  return matches.length===1 && matches[0].team_id===preference.teamId?matches[0]:undefined;
}
