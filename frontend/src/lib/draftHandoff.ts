import {evidence,fits,identifier,record,text,unique,utc,type DraftEvidence} from "./draftRules";
import {teamRoster,type DraftSession} from "./mockDraft";
import {sourceCompatible} from "./draftValuation";

export type DraftRosterEvidence={
  evidence_version:"draft-roster-evidence-v1"; snapshot_id:string; canonical_sha256:string; league_id:number; season:number;
  retrieval_started_at_utc:string; retrieval_finished_at_utc:string; latest_saved:boolean;scoring_identity:string;
  roster_source_ids:string[];teams:number[];players:[number,number[]][];slots:[number,number,string][];
  finite_position_limits:[number,number][];owners:[number,number,number][];
};
type Mapping={draftId:string;officialId:number};
export type HandoffInputs={
  draftSha256:string;snapshotId:string;canonicalSha256:string;
  teams:Mapping[];players:Mapping[];slots:Mapping[];
  temporal:{completedAtUtc:string|null;checkedThroughUtc:string|null;disposition:"no-intervening-transactions"|"unknown";evidence:DraftEvidence|null};
  preseasonSourceId:string|null;
};
function digest(value:unknown){
  const s=text(value,"SHA-256",64);
  if(!/^[0-9a-f]{64}$/.test(s))throw new Error("Invalid SHA-256.");
  return s;
}
function mapping(value:unknown,name:string,max:number,minimum:number,distinctOfficial=true):Mapping[]{
  if(!Array.isArray(value)||value.length>max)throw new Error("Invalid "+name+" mapping.");
  const rows=unique(value.map(item=>{
    const row=record(item);
    if(typeof row.officialId!=="number"||!Number.isSafeInteger(row.officialId)||row.officialId<minimum||(name==="player"&&row.officialId===0))throw new Error("Invalid official "+name+" identity.");
    return {draftId:identifier(row.draftId),officialId:row.officialId};
  }),r=>r.draftId,name+" draft identity");
  if(distinctOfficial)unique(rows,r=>String(r.officialId),name+" official identity");
  return rows.sort((a,b)=>a.draftId<b.draftId?-1:a.draftId>b.draftId?1:0);
}
export function validateHandoffInputs(value:unknown):HandoffInputs {
  const row=record(value),temporal=record(row.temporal);
  if(temporal.disposition!=="unknown"&&temporal.disposition!=="no-intervening-transactions")throw new Error("Explicit temporal disposition required.");
  return {draftSha256:digest(row.draftSha256),snapshotId:text(row.snapshotId,"snapshot identity",120),canonicalSha256:digest(row.canonicalSha256),
    teams:mapping(row.teams,"team",32,1),players:mapping(row.players,"player",1000,-Number.MAX_SAFE_INTEGER),slots:mapping(row.slots,"slot",32,0,false),
    temporal:{completedAtUtc:temporal.completedAtUtc===null?null:utc(temporal.completedAtUtc),checkedThroughUtc:temporal.checkedThroughUtc===null?null:utc(temporal.checkedThroughUtc),disposition:temporal.disposition,evidence:temporal.evidence===null?null:evidence(temporal.evidence)},
    preseasonSourceId:row.preseasonSourceId===null?null:identifier(row.preseasonSourceId)};
}
function sorted(value:unknown):unknown {
  if(Array.isArray(value))return value.map(sorted);
  if(value!==null&&typeof value==="object")return Object.fromEntries(Object.keys(value).sort().map(k=>[k,sorted((value as Record<string,unknown>)[k])]));
  return value;
}
export async function handoffDigest(value:unknown):Promise<string>{
  const bytes=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(JSON.stringify(sorted(value))));
  return [...new Uint8Array(bytes)].map(n=>n.toString(16).padStart(2,"0")).join("");
}
export const draftIdentity=(session:DraftSession)=>handoffDigest({contract:"draft-handoff-draft-v1",config:session.config,picks:session.picks,ruleRevisions:session.ruleRevisions??[]});

export async function reconcileDraft(session:DraftSession,official:DraftRosterEvidence,rawInputs:unknown){
  const inputs=validateHandoffInputs(rawInputs),rules=session.config.rules,actualDraftSha=await draftIdentity(session);
  const issues:string[]=[];
  if(!rules)issues.push("Versioned draft configuration unavailable.");
  if(session.picks.length!==session.config.pickOrder.length)issues.push("Draft is incomplete.");
  if(actualDraftSha!==inputs.draftSha256)issues.push("Draft configuration or confirmed ledger identity changed.");
  if(official.evidence_version!=="draft-roster-evidence-v1"||official.snapshot_id!==inputs.snapshotId||official.canonical_sha256!==inputs.canonicalSha256)issues.push("Saved snapshot identity mismatch.");
  if(!official.latest_saved)issues.push("Saved source is superseded by another snapshot.");
  if(rules&&(String(official.league_id)!==rules.leagueId||official.season!==rules.season))issues.push("League or season mismatch.");
  if(rules&&rules.scoring!==official.scoring_identity)issues.push("Scoring identity differs from the saved rules.");
  if(official.finite_position_limits.length)issues.push("Official position limits are unsupported by this draft configuration.");
  if(official.roster_source_ids.length!==2)issues.push("Verified initial and reconciliation roster sources are unavailable.");
  if(rules&&[rules.rulesEvidence,rules.pickEvidence,rules.keeperEvidence].some(e=>e.classification!=="operator-attested"))issues.push("Draft rules, ownership and keeper evidence are not operator-attested.");
  const temporal=inputs.temporal;
  if(temporal.disposition!=="no-intervening-transactions"||temporal.evidence?.classification!=="operator-attested"||!temporal.completedAtUtc||!temporal.checkedThroughUtc||
    Date.parse(temporal.completedAtUtc)>Date.parse(official.retrieval_started_at_utc)||
    Date.parse(temporal.checkedThroughUtc)<Date.parse(official.retrieval_finished_at_utc)||
    Date.parse(temporal.evidence.asOfUtc)<Date.parse(temporal.checkedThroughUtc))issues.push("Immediate post-draft lineage is unresolved; intervening transactions are not ruled out by the supplied attestation.");
  const teams=new Map(inputs.teams.map(r=>[r.draftId,r.officialId]));
  const players=new Map(inputs.players.map(r=>[r.draftId,r.officialId]));
  const slots=new Map(inputs.slots.map(r=>[r.draftId,r.officialId]));
  const officialTeams=new Set(official.teams),draftTeams=new Set(session.config.teams.map(t=>t.id));
  if(teams.size!==draftTeams.size||teams.size!==officialTeams.size||inputs.teams.some(t=>!draftTeams.has(t.draftId)||!officialTeams.has(t.officialId)))issues.push("Team identity mapping is incomplete or conflicting.");
  const officialPlayers=new Map(official.players),draftPlayers=new Set(session.config.players.map(p=>p.id));
  if(inputs.players.some(p=>!draftPlayers.has(p.draftId)||!officialPlayers.has(p.officialId)))issues.push("Player mapping contains unknown identities.");
  const officialSlots=new Map(official.slots.map(([id,cap,kind])=>[id,{cap,kind}]));
  const slotCounts=new Map<number,number>();
  let slotConflict=false;
  if(rules){
    for(const slot of rules.slots){
      const mapped=slots.get(slot.id),target=mapped===undefined?undefined:officialSlots.get(mapped);
      if(!target||target.kind!==slot.kind){slotConflict=true;continue;}
      slotCounts.set(mapped!, (slotCounts.get(mapped!)??0)+1);
    }
    if(slots.size!==rules.slots.length||official.slots.some(([id,cap])=>(slotCounts.get(id)??0)!==cap))slotConflict=true;
  }
  if(slotConflict)issues.push("Roster slot kinds or capacities are incompatible.");
  const actual=new Map<number,number[]>(),expectedOwners=new Map<number,string>();
  for(const [pid,team] of official.owners)actual.set(pid,[...(actual.get(pid)??[]),team]);
  const reports=session.config.teams.map(team=>{
    const officialId=teams.get(team.id),owned=teamRoster(session,team.id),unresolved:string[]=[],missing:string[]=[],conflicts:string[]=[],eligibility:string[]=[];
    const expected=new Set<number>();
    for(const id of owned){
      const mapped=players.get(id);
      if(mapped===undefined||!officialPlayers.has(mapped)){unresolved.push(id);continue;}
      expected.add(mapped);expectedOwners.set(mapped,team.id);
      const owners=actual.get(mapped)??[];
      if(!owners.length)missing.push(id);
      else if(owners.length!==1||owners[0]!==officialId)conflicts.push(id);
      if(rules&&!slotConflict){
        const pos=rules.eligibility.find(p=>p.playerId===id)?.positions??[];
        const allowed=officialPlayers.get(mapped)!;
        if(rules.slots.some(slot=>fits(slot,id,pos)!==allowed.includes(slots.get(slot.id)!)))eligibility.push(id);
      }
    }
    const unexpected=official.owners.filter(([pid,tid])=>tid===officialId&&!expected.has(pid)).map(([pid])=>pid);
    return {teamId:team.id,officialTeamId:officialId??null,expected:owned.length,missing,unexpected,conflicts,unresolved,eligibility,
      matched:officialId!==undefined&&!missing.length&&!unexpected.length&&!conflicts.length&&!unresolved.length&&!eligibility.length};
  });
  const unmappedOfficialOwners=official.owners.filter(([pid,tid])=>!officialPlayers.has(pid)||!officialTeams.has(tid)||!expectedOwners.has(pid));
  if(reports.some(r=>!r.matched)||unmappedOfficialOwners.length||[...actual.values()].some(owners=>owners.length!==1))issues.push("Final roster identities, ownership or eligibility do not fully reconcile.");
  const source=session.preseasonDatasets?.find(d=>d.id===inputs.preseasonSourceId);
  const ownedIds=session.config.teams.flatMap(t=>teamRoster(session,t.id));
  const sourceStatus=!source?"unavailable":!rules||!sourceCompatible(rules,source)?"incompatible":
    ownedIds.every(id=>source.rows.some(r=>r.playerId===id&&r.value!==null))?"compatible-season-total":"incomplete";
  const core={version:"draft-roster-handoff-v1" as const,draftSha256:actualDraftSha,leagueId:official.league_id,season:official.season,
    draftRevision:rules?.revision??null, snapshotId:official.snapshot_id,canonicalSha256:official.canonical_sha256,
    officialEvidence:official,inputs,teams:reports,unmappedOfficialOwners,issues,eligibleForIndependentAcceptance:issues.length===0,
    preseasonStatus:sourceStatus,preseasonSourceSha256:source?await handoffDigest(source):null};
  return {...core,receiptSha256:await handoffDigest(core)};
}
