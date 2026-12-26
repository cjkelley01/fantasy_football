import {fits,livePicks,record,rosterFits} from "./draftRules";
import {assignDraftRoster,sourceCompatible} from "./draftValuation";
import {draftedPlayers,makeMockPick,teamRoster,type DraftSession} from "./mockDraft";
import type {PreseasonDataset} from "./draftEvidence";

export const guidanceLimits={current:12,scenarios:3,intervening:16,second:6,combinations:216,assignments:384,feasibility:12000,elapsedMs:3000} as const;
type Stop="cancelled"|"elapsed"|"assignment_limit"|"feasibility_limit"|"combination_limit";
class Stopped extends Error {constructor(readonly reason:Stop){super(reason);}}
type Work="assignments"|"feasibility"|"combinations";
class Budget {
  readonly start=performance.now();
  private yielded=this.start;
  counts={assignments:0,feasibility:0,combinations:0};
  constructor(private cancelled:()=>boolean){}
  check(){
    if(this.cancelled())throw new Stopped("cancelled");
    if(performance.now()-this.start>=guidanceLimits.elapsedMs)throw new Stopped("elapsed");
  }
  async step(work?:Work){
    this.check();
    if(performance.now()-this.yielded>=8){
      await new Promise<void>(resolve=>setTimeout(resolve,0));
      this.yielded=performance.now();
      this.check();
    }
    if(work){
      if(this.counts[work]>=guidanceLimits[work])throw new Stopped(work==="assignments"?"assignment_limit":work==="feasibility"?"feasibility_limit":"combination_limit");
      this.counts[work]++;
    }
  }
}
export type CandidateScope={kind:"nominated";playerIds:string[]}|{kind:"ranking";rankingId:string};
export type GuidanceRequest={sourceId:string;current:CandidateScope;second:CandidateScope;scenarios:unknown[]};
export type Objective="current"|"replacement"|"scarcity"|"flexibility"|"future"|"cost";
type Policy={teamId:string;order:string[]};
type Scenario={id:string;fixed:Map<string,string>|null;policies:Policy[];reason:string|null};
type Scan={available:number;screened:number;eligible:string[]};
type ScopeCoverage={available:number;screened:number;eligible:number;ineligible:number;unexamined:number;selected:number;excludedEligible:number;requestedIneligible:string[];requestedUnavailable:string[]};
type Completion={status:"scored";points:number}|{status:"unavailable"|"infeasible";reason:string};
export type Branch={
  scenarioId:string;status:"pending"|"blocked"|"incomplete"|"resolved"|"no-next";
  reason:string|null;path:{pickId:string;teamId:string;playerId:string}[];
  nextPickId:string|null;coverage:ScopeCoverage|null;
  alternatives:{playerId:string;completion:Completion}[];
  best:{playerId:string;points:number}|null;cost:number|null;costKind:"exact"|"upper-bound"|null;
};
export type Candidate={
  playerId:string;status:"pending"|"complete"|"incomplete";reason:string|null;
  current:number|null;replacement:number|null;requiredCompletion:number|null;
  beforeStarters:number|null;afterStarters:number|null;possibleStarters:number|null;
  remainingCapacity:number|null;legalAdditions:number|null;
  supply:{eligibility:string;count:number}[];demand:{eligibility:string;count:number}[];
  branches:Branch[];
};
export type GuidanceResult={
  teamId:string;pickId:string;nextPickId:string|null;sourceId:string;
  coverage:ScopeCoverage;rows:Candidate[];stop:Stop|null;
  work:{assignments:number;feasibility:number;combinations:number;elapsedMs:number;simulationPaths:0};
};

const stable=(a:string,b:string)=>a<b?-1:a>b?1:0;
const available=(session:DraftSession)=>{
  const taken=new Set(draftedPlayers(session));
  return session.config.players.map(p=>p.id).filter(id=>!taken.has(id)).sort(stable);
};
function stringIds(value:unknown,name:string,limit:number):string[]{
  if(!Array.isArray(value)||value.length>limit||value.some(x=>typeof x!=="string"||!x.trim())||new Set(value).size!==value.length)throw new Error("Invalid "+name+".");
  return value;
}
function rankOrder(session:DraftSession,sourceId:string,pool:string[]) {
  const rules=session.config.rules!;
  const source=session.preseasonDatasets?.find(d=>d.id===sourceId&&d.kind==="ranking"&&d.season===rules.season&&d.scoring===rules.scoring);
  if(!source)throw new Error("Compatible supplied ranking unavailable.");
  const rank=new Map(source.rows.map(row=>[row.playerId,row.value]));
  if(pool.some(id=>rank.get(id)==null))throw new Error("Ranking is missing one or more initially available players.");
  return [...pool].sort((a,b)=>rank.get(a)!-rank.get(b)!||stable(a,b));
}
function scopeOrder(session:DraftSession,scope:CandidateScope,pool:string[],limit:number){
  if(scope.kind==="ranking")return rankOrder(session,scope.rankingId,pool);
  if(scope.kind!=="nominated")throw new Error("Unsupported candidate scope.");
  const ids=stringIds(scope.playerIds,"nominated players",limit);
  if(ids.some(id=>!pool.includes(id)))throw new Error("Nominated player is unavailable or unknown in the confirmed board.");
  return ids;
}
function parseScenarios(session:DraftSession,raw:unknown[],pool:string[],intervening:{id:string;ownerTeamId:string}[]):Scenario[]{
  if(!Array.isArray(raw)||raw.length>guidanceLimits.scenarios)throw new Error("Supply at most three scenarios.");
  const seen=new Set<string>();
  return raw.map(value=>{
    const row=record(value);
    if(typeof row.id!=="string"||!row.id.trim()||row.id.length>80||seen.has(row.id))throw new Error("Scenario IDs must be distinct nonempty labels.");
    seen.add(row.id);
    const scenario:Scenario={id:row.id,fixed:null,policies:[],reason:null};
    try{
      if(row.kind==="fixed"){
        if(!Array.isArray(row.picks)||row.picks.length!==intervening.length)throw new Error("Fixed selections must name every intervening pick exactly once in order.");
        scenario.fixed=new Map();
        row.picks.forEach((item,index)=>{
          const pick=record(item);
          if(pick.pickId!==intervening[index].id||typeof pick.playerId!=="string"||!pool.includes(pick.playerId))throw new Error("Fixed pick identity or initial player pool mismatch.");
          scenario.fixed!.set(pick.pickId as string,pick.playerId);
        });
      }else if(row.kind==="ranked"){
        if(!Array.isArray(row.policies)||row.policies.length>32)throw new Error("Supply explicit opponent policies.");
        const required=new Set(intervening.map(p=>p.ownerTeamId)),used=new Set<string>();
        for(const item of row.policies){
          const policy=record(item);
          if(typeof policy.teamId!=="string"||!required.has(policy.teamId)||used.has(policy.teamId))throw new Error("Opponent policy is missing, duplicated or outside the intervening teams.");
          used.add(policy.teamId);
          let order:string[];
          if(policy.kind==="source"&&typeof policy.rankingId==="string")order=rankOrder(session,policy.rankingId,pool);
          else if(policy.kind==="ordered"){
            order=stringIds(policy.playerIds,"opponent ranking order",1000);
            if(order.length!==pool.length||order.some(id=>!pool.includes(id)))throw new Error("Explicit opponent order must cover the full initially available pool.");
          }else throw new Error("Unknown opponent ranking policy.");
          scenario.policies.push({teamId:policy.teamId,order});
        }
        if(used.size!==required.size)throw new Error("Every intervening team needs an explicit ranking policy.");
      }else throw new Error("Unknown scenario type.");
    }catch(reason){scenario.reason=reason instanceof Error?reason.message:"Invalid scenario.";}
    return scenario;
  });
}
const newScan=(session:DraftSession):Scan=>({available:available(session).length,screened:0,eligible:[]});
function coverage(scan:Scan,selected:string[],requested:string[],scope:CandidateScope,unavailable:string[]=[]):ScopeCoverage{
  const eligible=new Set(scan.eligible);
  return {available:scan.available,screened:scan.screened,eligible:eligible.size,ineligible:scan.screened-eligible.size,
    unexamined:scan.available-scan.screened,selected:selected.length,excludedEligible:eligible.size-selected.length,
    requestedIneligible:scope.kind==="nominated"&&scan.screened===scan.available?requested.filter(id=>!eligible.has(id)):[],requestedUnavailable:scope.kind==="nominated"?unavailable:[]};
}
async function scanLegal(session:DraftSession,team:string,scan:Scan,budget:Budget){
  const rules=session.config.rules!,owned=teamRoster(session,team),positions=new Map(rules.eligibility.map(r=>[r.playerId,r.positions]));
  for(const pid of available(session)){
    await budget.step("feasibility");
    const legal=rosterFits(rules,[...owned,pid],positions);
    scan.screened++;
    if(legal)scan.eligible.push(pid);
  }
  budget.check();
}
function selectScope(scan:Scan,order:string[],limit:number){
  const legal=new Set(scan.eligible);
  return order.filter(id=>legal.has(id)).slice(0,limit);
}
type Assignment=ReturnType<typeof assignDraftRoster>;
async function assignment(session:DraftSession,required:string[],optional:string[],points:ReadonlyMap<string,number>|null,complete:boolean,budget:Budget):Promise<Assignment>{
  await budget.step("assignments");
  const result=assignDraftRoster(session.config.rules!,required,optional,points,complete);
  budget.check();
  return result;
}
async function completion(session:DraftSession,team:string,points:ReadonlyMap<string,number>,budget:Budget,exclude?:string):Promise<Completion>{
  const rules=session.config.rules!,owned=teamRoster(session,team),positions=new Map(rules.eligibility.map(row=>[row.playerId,row.positions]));
  const pool=available(session).filter(id=>id!==exclude&&rules.slots.some(slot=>fits(slot,id,positions.get(id)!)));
  if([...owned,...pool].some(id=>!points.has(id)))return {status:"unavailable",reason:"Missing compatible projection in completion population."};
  const value=await assignment(session,owned,pool,points,true,budget);
  return value?{status:"scored",points:value.points}:{status:"infeasible",reason:"No complete legal roster under this branch."};
}
async function pick(session:DraftSession,playerId:string,budget:Budget){
  // Caller has checked pool/ownership. The accepted pick path independently checks roster feasibility.
  await budget.step("feasibility");
  return makeMockPick(session,playerId);
}
async function playIntervening(state:DraftSession,scenario:Scenario,intervening:{id:string;ownerTeamId:string}[],branch:Branch,budget:Budget){
  for(const next of intervening){
    const pool=new Set(available(state)),owned=teamRoster(state,next.ownerTeamId);
    let playerId:string|undefined;
    if(scenario.fixed){
      const nominated=scenario.fixed.get(next.id)!;
      if(!pool.has(nominated)){branch.reason="Fixed selection unavailable at "+next.id;return null;}
      await budget.step("feasibility");
      if(!rosterFits(state.config.rules!,[...owned,nominated])){branch.reason="Fixed selection illegal at "+next.id;return null;}
      playerId=nominated;
    }else{
      const order=scenario.policies.find(p=>p.teamId===next.ownerTeamId)!.order;
      for(const id of order){
        await budget.step();
        if(!pool.has(id))continue;
        await budget.step("feasibility");
        if(rosterFits(state.config.rules!,[...owned,id])){playerId=id;break;}
      }
      if(!playerId){branch.reason="No legal ranked selection at "+next.id;return null;}
    }
    state=await pick(state,playerId,budget);
    branch.path.push({pickId:next.id,teamId:next.ownerTeamId,playerId});
  }
  return state;
}
function summarizeBranch(branch:Branch,row:Candidate){
  const scored=branch.alternatives.filter((x):x is {playerId:string;completion:{status:"scored";points:number}}=>x.completion.status==="scored");
  scored.sort((a,b)=>b.completion.points-a.completion.points||stable(a.playerId,b.playerId));
  branch.best=scored.length?{playerId:scored[0].playerId,points:scored[0].completion.points}:null;
  if(branch.coverage&&branch.coverage.unexamined===0&&branch.coverage.excludedEligible===0&&branch.alternatives.length===branch.coverage.eligible&&branch.alternatives.every(a=>a.completion.status!=="unavailable")){
    branch.status=branch.best?"resolved":"blocked";
    if(!branch.best)branch.reason="No legal next-pick choice permits a complete roster.";
  }else if(branch.status!=="blocked"&&branch.status!=="no-next"){
    branch.status="incomplete";
    branch.reason??="Second-pick universe or projection evidence is incomplete.";
  }
  if(branch.best&&row.requiredCompletion!==null){
    branch.cost=row.requiredCompletion-branch.best.points;
    branch.costKind=branch.status==="resolved"?"exact":"upper-bound";
  }
}

export async function evaluateDraftGuidance(session:DraftSession,request:GuidanceRequest,cancelled:()=>boolean=()=>false):Promise<GuidanceResult>{
  const budget=new Budget(cancelled),rules=session.config.rules;
  if(!rules)throw new Error("Versioned draft rules are required.");
  const picks=livePicks(rules),current=picks[session.picks.length];
  if(!current)throw new Error("No live pick remains.");
  const team=current.ownerTeamId,nextIndex=picks.findIndex((p,i)=>i>session.picks.length&&p.ownerTeamId===team);
  const next=nextIndex===-1?null:picks[nextIndex];
  const intervening=next?picks.slice(session.picks.length+1,nextIndex):[];
  const pool=available(session),source=session.preseasonDatasets?.find(d=>d.id===request.sourceId);
  if(request.sourceId&&(!source||!sourceCompatible(rules,source)))throw new Error("Compatible season-total projection source required.");
  const points=new Map(source?.rows.flatMap(r=>r.value===null?[]:[[r.playerId,r.value] as const])??[]);
  const currentOrder=scopeOrder(session,request.current,pool,guidanceLimits.current);
  const secondOrder=next?scopeOrder(session,request.second,pool,guidanceLimits.second):[];
  const scenarios=parseScenarios(session,request.scenarios,pool,intervening);
  const initialScan=newScan(session);
  const rows:Candidate[]=[];
  let chosen:string[]=[],stop:Stop|null=null;
  try{
    await scanLegal(session,team,initialScan,budget);
    chosen=selectScope(initialScan,currentOrder,guidanceLimits.current);
    for(const id of chosen)rows.push({playerId:id,status:"pending",reason:null,current:null,replacement:null,requiredCompletion:null,beforeStarters:null,afterStarters:null,possibleStarters:null,remainingCapacity:null,legalAdditions:null,supply:[],demand:[],branches:scenarios.map(s=>({scenarioId:s.id,status:"pending",reason:null,path:[],nextPickId:next?.id??null,coverage:null,alternatives:[],best:null,cost:null,costKind:null}))});
    const owned=teamRoster(session,team);
    const before=await assignment(session,owned,[],null,false,budget);
    const beforeNumeric=owned.every(id=>points.has(id))?await assignment(session,owned,[],points,false,budget):null;
    const positions=new Map(rules.eligibility.map(r=>[r.playerId,r.positions]));
    const states=new Map<string,DraftSession>();
    // Complete all feasible preliminary candidate comparisons before lookahead.
    for(const row of rows){
      row.status="incomplete";
      const state=await pick(session,row.playerId,budget);states.set(row.playerId,state);
      const afterOwned=teamRoster(state,team);
      const after=await assignment(state,afterOwned,[],null,false,budget);
      const possible=await assignment(state,afterOwned,available(state),null,false,budget);
      row.beforeStarters=before?.starterCount??null;row.afterStarters=after?.starterCount??null;
      row.possibleStarters=possible?.starterCount??null;row.remainingCapacity=rules.slots.length-afterOwned.length;
      const supply=new Map<string,number>(),demand=new Map<string,number>();
      let legalAdditions=0;
      for(const pid of available(state)){
        await budget.step("feasibility");
        if(rosterFits(rules,[...afterOwned,pid],positions)){
          legalAdditions++;const key=positions.get(pid)!.join("/");supply.set(key,(supply.get(key)??0)+1);
        }
      }
      for(const [i,slot] of rules.slots.entries())if(slot.kind==="starter"&&after?.slots[i].playerId===null){const key=slot.positions.join("/");demand.set(key,(demand.get(key)??0)+1);}
      row.legalAdditions=legalAdditions;row.supply=[...supply].sort(([a],[b])=>stable(a,b)).map(([eligibility,count])=>({eligibility,count}));
      row.demand=[...demand].sort(([a],[b])=>stable(a,b)).map(([eligibility,count])=>({eligibility,count}));
      if(beforeNumeric&&points.has(row.playerId)){
        const afterNumeric=await assignment(state,afterOwned,[],points,false,budget);
        if(afterNumeric)row.current=afterNumeric.points-beforeNumeric.points;
      }
      const yes=await completion(state,team,points,budget);
      const no=await completion(session,team,points,budget,row.playerId);
      if(yes.status==="scored")row.requiredCompletion=yes.points;
      if(yes.status==="scored"&&no.status==="scored")row.replacement=yes.points-no.points;
      if(yes.status!=="scored"||no.status!=="scored")row.reason=yes.status!=="scored"?yes.reason:no.status!=="scored"?no.reason:null;
      row.status="complete";
    }
    for(const scenario of scenarios)for(const row of rows){
      const branch=row.branches.find(b=>b.scenarioId===scenario.id)!;
      if(!next){branch.status="no-next";branch.reason="No remaining owned pick.";continue;}
      if(intervening.length>guidanceLimits.intervening){branch.status="incomplete";branch.reason="Intervening pick limit exceeded.";continue;}
      if(scenario.reason){branch.status="blocked";branch.reason=scenario.reason;continue;}
      branch.status="incomplete";
      const state=await playIntervening(states.get(row.playerId)!,scenario,intervening,branch,budget);
      if(!state){branch.status="blocked";continue;}
      const scan=newScan(state);
      let selected:string[]=[];
      const nextPool=new Set(available(state));
      const onBoard=secondOrder.filter(id=>nextPool.has(id)),offBoard=secondOrder.filter(id=>!nextPool.has(id));
      try{
        await scanLegal(state,team,scan,budget);
        selected=selectScope(scan,secondOrder,guidanceLimits.second);
        branch.coverage=coverage(scan,selected,onBoard,request.second,offBoard);
        for(const id of selected){
          await budget.step("combinations");
          const endpoint=await pick(state,id,budget);
          branch.alternatives.push({playerId:id,completion:await completion(endpoint,team,points,budget)});
        }
      }finally{
        branch.coverage=coverage(scan,selected,onBoard,request.second,offBoard);
        summarizeBranch(branch,row);
      }
    }
    budget.check();
  }catch(reason){
    if(!(reason instanceof Stopped))throw reason;
    stop=reason.reason;
  }
  for(const row of rows){
    if(row.status!=="complete")row.reason??=stop?"Stopped: "+stop:"Not evaluated.";
    for(const branch of row.branches)if(branch.status==="pending"||branch.status==="incomplete"){
      branch.status="incomplete";branch.reason??=stop?"Stopped: "+stop:"Not evaluated.";
    }
  }
  return {teamId:team,pickId:current.id,nextPickId:next?.id??null,sourceId:source?.id??"",coverage:coverage(initialScan,chosen,currentOrder,request.current),rows,stop,
    work:{...budget.counts,elapsedMs:performance.now()-budget.start,simulationPaths:0}};
}

export function orderGuidance(rows:Candidate[],objective:Objective,scenarioId:string){
  function score(row:Candidate):{tier:number;value:number}{
    if(row.status!=="complete")return {tier:2,value:0};
    const scalar=objective==="current"?row.current:row.replacement;
    if(objective==="current"||objective==="replacement")return scalar===null?{tier:2,value:0}:{tier:0,value:scalar};
    const branch=row.branches.find(b=>b.scenarioId===scenarioId);
    const value=objective==="future"?branch?.best?.points:branch?.cost;
    if(value==null)return {tier:2,value:0};
    if(branch?.status==="resolved")return {tier:0,value};
    if(branch?.status==="incomplete")return {tier:1,value};
    return {tier:2,value:0};
  }
  if(objective==="scarcity"||objective==="flexibility")return [...rows];
  return [...rows].sort((a,b)=>{
    const x=score(a),y=score(b);
    return x.tier-y.tier||(objective==="cost"?x.value-y.value:y.value-x.value)||stable(a.playerId,b.playerId);
  });
}
