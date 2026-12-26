import {fits,rosterFits,type DraftRules} from "./draftRules";
import type {PreseasonDataset} from "./draftEvidence";
import {draftedPlayers,teamRoster,type DraftSession} from "./mockDraft";

type Cost=[number,number,number];
const zero=():Cost=>[0,0,0];
const add=(a:Cost,b:Cost):Cost=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const subtract=(a:Cost,b:Cost):Cost=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const less=(a:Cost,b:Cost)=>a[0]!==b[0]?a[0]<b[0]:a[1]!==b[1]?a[1]<b[1]:a[2]<b[2];

type Assignment={slots:{slotId:string;playerId:string|null}[];starterCount:number;points:number};

// Rectangular Hungarian assignment over a lexicographic additive cost.
// Required players outrank starter occupancy, which outranks starter points.
// Separate coordinates avoid a large numeric penalty obscuring small score differences.
export function assignDraftRoster(rules:DraftRules,required:readonly string[],optional:readonly string[],
  points:ReadonlyMap<string,number>|null,complete:boolean):Assignment|null {
  const positions=new Map(rules.eligibility.map(row=>[row.playerId,row.positions]));
  const requiredSet=new Set(required),players=[...required,...optional].sort();
  if(new Set(players).size!==players.length||required.length>rules.slots.length||players.some(id=>!positions.has(id)))return null;
  if(points!==null&&players.some(id=>!points.has(id)))return null;
  const n=rules.slots.length,m=players.length+(complete?0:n);
  if(m<n)return null;
  const costs=rules.slots.map(slot=>Array.from({length:m},(_,j):Cost|null=>{
    if(j>=players.length)return zero();
    const pid=players[j];
    if(!fits(slot,pid,positions.get(pid)!))return null;
    const starter=slot.kind==="starter";
    return [requiredSet.has(pid)?-1:0,starter?-1:0,starter&&points!==null?-points.get(pid)!:0];
  }));
  const u=Array.from({length:n+1},zero),v=Array.from({length:m+1},zero);
  const p=Array<number>(m+1).fill(0),way=Array<number>(m+1).fill(0);
  for(let i=1;i<=n;i++){
    p[0]=i;
    let j0=0;
    const minv=Array<Cost|null>(m+1).fill(null),used=Array<boolean>(m+1).fill(false);
    do {
      used[j0]=true;
      const i0=p[j0];
      let delta:Cost|null=null,j1=0;
      for(let j=1;j<=m;j++){
        if(used[j])continue;
        const edge=costs[i0-1][j-1];
        if(edge!==null){
          const cur=subtract(subtract(edge,u[i0]),v[j]);
          if(minv[j]===null||less(cur,minv[j]!)){minv[j]=cur;way[j]=j0;}
        }
        if(minv[j]!==null&&(delta===null||less(minv[j]!,delta))){delta=minv[j];j1=j;}
      }
      if(delta===null)return null;
      for(let j=0;j<=m;j++){
        if(used[j]){u[p[j]]=add(u[p[j]],delta);v[j]=subtract(v[j],delta);}
        else if(minv[j]!==null)minv[j]=subtract(minv[j]!,delta);
      }
      j0=j1;
    }while(p[j0]!==0);
    do {const j1=way[j0];p[j0]=p[j1];j0=j1;}while(j0!==0);
  }
  const assigned=Array<string|null>(n).fill(null);
  for(let j=1;j<=m;j++)if(p[j]&&j<=players.length)assigned[p[j]-1]=players[j-1];
  if(required.some(id=>!assigned.includes(id)))return null;
  const starters=assigned.filter((id,i)=>id!==null&&rules.slots[i].kind==="starter") as string[];
  return {slots:rules.slots.map((slot,i)=>({slotId:slot.id,playerId:assigned[i]})),
    starterCount:starters.length,points:points===null?0:starters.reduce((sum,id)=>sum+points.get(id)!,0)};
}

export function sourceCompatible(rules:DraftRules,source:PreseasonDataset) {
  return source.season===rules.season&&source.scoring===rules.scoring&&source.kind==="projection"&&source.horizon==="preseason-season-total";
}

export function inspectDraftCandidate(session:DraftSession,teamId:string,candidate:string,source:PreseasonDataset|undefined) {
  const rules=session.config.rules;
  if(!rules||!session.config.teams.some(t=>t.id===teamId))throw new Error("Versioned draft rules and team are required.");
  const owned=teamRoster(session,teamId),taken=new Set(draftedPlayers(session));
  const available=session.config.players.map(p=>p.id).filter(id=>!taken.has(id));
  if(!available.includes(candidate))throw new Error("Candidate must be available on the board.");
  const positions=new Map(rules.eligibility.map(row=>[row.playerId,row.positions]));
  // Structural matching has no player-score input. A numeric comparison requires every admitted score.
  const empty=null;
  const structural=assignDraftRoster(rules,owned,[],empty,false);
  const possible=assignDraftRoster(rules,owned,available,empty,false);
  const legal=assignDraftRoster(rules,[...owned,candidate],[],empty,false);
  if(!structural||!possible)throw new Error("Current roster is inconsistent with the slot contract.");
  const supply=new Map<string,number>(),demand=new Map<string,number>(),legalSupply=new Map<string,number>();
  for(const pid of available){
    const group=positions.get(pid)!.join("/");
    supply.set(group,(supply.get(group)??0)+1);
    if(rosterFits(rules,[...owned,pid],positions))legalSupply.set(group,(legalSupply.get(group)??0)+1);
  }
  for(const [index,slot] of rules.slots.entries()){
    if(slot.kind==="starter"&&structural.slots[index].playerId===null){
      const group=slot.positions.join("/");
      demand.set(group,(demand.get(group)??0)+1);
    }
  }
  const structuralResult={owned:owned.length,remainingCapacity:rules.slots.length-owned.length,
    currentStarters:structural.starterCount,possibleStarters:possible.starterCount,
    requiredStarters:rules.slots.filter(s=>s.kind==="starter").length,
    supply:[...supply.entries()].sort(),legalSupply:[...legalSupply.entries()].sort(),demand:[...demand.entries()].sort(),legal:Boolean(legal)};
  const unavailable=(reason:string)=>({...structuralResult,reason,current:null,withCandidate:null,completed:null});
  if(!legal)return unavailable("Candidate cannot fit with current roster.");
  if(!source||!sourceCompatible(rules,source))return unavailable("Compatible season-total projection evidence is unavailable.");
  const points=new Map<string,number>();
  for(const row of source.rows)if(row.value!==null)points.set(row.playerId,row.value);
  if([...owned,candidate].some(id=>!points.has(id)))return unavailable("Current roster or candidate projection is missing.");
  const current=assignDraftRoster(rules,owned,[],points,false)!;
  const withCandidate=assignDraftRoster(rules,[...owned,candidate],[],points,false)!;
  const candidates=available.filter(id=>id!==candidate&&rules.slots.some(slot=>fits(slot,id,positions.get(id)!)));
  if(candidates.some(id=>!points.has(id)))return {...structuralResult,current,withCandidate,completed:null,reason:"Completed comparison withheld: eligible available projections are missing."};
  const withComplete=assignDraftRoster(rules,[...owned,candidate],candidates,points,true);
  const withoutComplete=assignDraftRoster(rules,owned,candidates,points,true);
  return {...structuralResult,current,withCandidate,completed:withComplete&&withoutComplete?{withCandidate:withComplete,withoutCandidate:withoutComplete,delta:withComplete.points-withoutComplete.points}:null,
    reason:withComplete&&withoutComplete?null:"A complete branch cannot fill all legal roster slots."};
}
