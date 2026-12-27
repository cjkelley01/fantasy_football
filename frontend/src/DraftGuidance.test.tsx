import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {configureMockDraft,makeMockPick,restoreMockDraft} from "./lib/mockDraft";
import {validatePreseasonDatasets} from "./lib/draftEvidence";
import {evaluateDraftGuidance,orderGuidance,guidanceLimits,type GuidanceRequest} from "./lib/draftGuidance";
import {MockDraftWorkspace} from "./MockDraftWorkspace";

const evidence={classification:"synthetic",reference:"Fixture",sha256:null,reviewReference:null,asOfUtc:"2027-06-01T00:00:00Z"};
const slot=(id:string,positions:string[],kind="starter")=>({id,kind,positions,allowedPlayerIds:null});
const teams=["a","b","c"].map(id=>({id,name:id.toUpperCase()}));
const ids=["R1","R2","R3","W1","W2","W3"];
const players=ids.map(id=>({id,name:id}));
const scores=[90,80,75,100,70,50];
const projection={id:"projection",kind:"projection",season:2027,scoring:"PPR",horizon:"preseason-season-total",population:"fixture",format:"season total",evidence,
  rows:players.map((p,i)=>({playerId:p.id,value:scores[i],positions:null}))};
const ranking={...projection,id:"rank",kind:"ranking",horizon:"preseason-ranking",rows:players.map((p,i)=>({playerId:p.id,value:i+1,positions:null}))};
const ownerOrder=["a","b","a","c","b","c"];
const rules={schemaVersion:1,leagueId:"fixture",season:2027,revision:1,previousRevision:null,scoring:"PPR",
  rulesEvidence:evidence,pickEvidence:evidence,keeperEvidence:evidence,trades:"none",keeperStatus:"none",positionLimits:"none",
  slots:[slot("RB",["RB"]),slot("WR",["WR"])],
  eligibility:players.map(p=>({playerId:p.id,positions:[p.id[0]==="R"?"RB":"WR"]})),
  picks:ownerOrder.map((id,i)=>({id:"p"+(i+1),originalTeamId:id,ownerTeamId:id,keeperPlayerId:null})),keepers:[]};
function setup(traded=false){
  const session=configureMockDraft({teams,players,rules:traded?{...rules,trades:"present",picks:rules.picks.map(p=>p.id==="p3"?{...p,ownerTeamId:"c"}:p.id==="p4"?{...p,ownerTeamId:"a"}:p)}:rules});
  return {...session,preseasonDatasets:validatePreseasonDatasets([projection,ranking],session.config)};
}
const policyB={teamId:"b",kind:"ordered",playerIds:["R1","W3","W1","W2","R2","R3"]};
const policyC={teamId:"c",kind:"ordered",playerIds:["W1","W2","R2","W3","R1","R3"]};
function request(traded=false):GuidanceRequest{
  return {sourceId:"projection",current:{kind:"nominated",playerIds:["R1","W1"]},second:{kind:"nominated",playerIds:ids},scenarios:[{id:"Conditional",kind:"ranked",policies:traded?[policyB,policyC]:[policyB]}]};
}
function row(result:Awaited<ReturnType<typeof evaluateDraftGuidance>>,id:string){return result.rows.find(r=>r.playerId===id)!;}

test("traded pick reverses preferred conditional sequence; independent small exhaustive oracle",async()=>{
  const earlier=setup(),later=setup(true);
  const a=await evaluateDraftGuidance(earlier,request());
  const b=await evaluateDraftGuidance(later,request(true));
  expect(a.nextPickId).toBe("p3");expect(b.nextPickId).toBe("p4");
  expect(row(a,"R1").branches[0].best).toEqual({playerId:"W1",points:190});
  expect(row(a,"W1").branches[0].best).toEqual({playerId:"R2",points:180});
  expect(row(b,"R1").branches[0].best).toEqual({playerId:"W2",points:160});
  expect(row(b,"W1").branches[0].best).toEqual({playerId:"R2",points:180});
  expect(orderGuidance(a.rows,"future","Conditional")[0].playerId).toBe("R1");
  expect(orderGuidance(b.rows,"future","Conditional")[0].playerId).toBe("W1");
  expect(orderGuidance(a.rows,"current","Conditional")[0].playerId).toBe("W1");
  // Independent enumeration for this two-slot fixture: one RB and one WR.
  for(const result of [a,b])for(const candidate of result.rows){
    const branch=candidate.branches[0],removed=new Set([candidate.playerId,...branch.path.map(p=>p.playerId)]);
    const valid=ids.filter(id=>!removed.has(id)&&id[0]!==candidate.playerId[0]);
    const best=Math.max(...valid.map(id=>scores[ids.indexOf(id)]+scores[ids.indexOf(candidate.playerId)]));
    expect(branch.best?.points).toBe(best);expect(branch.status).toBe("resolved");
    expect(branch.costKind).toBe("exact");expect(branch.cost).toBe(candidate.requiredCompletion!-best);
    expect(branch.coverage?.eligible).toBe(valid.length);
  }
  expect(earlier.picks).toEqual([]);expect(later.picks).toEqual([]);
  expect(restoreMockDraft(JSON.parse(JSON.stringify(earlier)))).toEqual(earlier);
});

test("bounded second scope reports lower bound and upper-bound completion loss without ranking as resolved",async()=>{
  const req=request();req.second={kind:"nominated",playerIds:["W2","R3"]};
  const result=await evaluateDraftGuidance(setup(),req);
  const branch=row(result,"R1").branches[0];
  expect(branch.best?.points).toBe(160);expect(branch.status).toBe("incomplete");
  expect(branch.cost).toBe(30);expect(branch.costKind).toBe("upper-bound");
  expect(branch.coverage?.excludedEligible).toBeGreaterThan(0);
  expect(branch.alternatives).toHaveLength(1);
  const resolved={...row(result,"W1"),branches:[{...row(result,"W1").branches[0],status:"resolved" as const,best:{playerId:"R3",points:100},cost:90,costKind:"exact" as const}]};
  expect(orderGuidance([row(result,"R1"),resolved],"future","Conditional")[0].playerId).toBe("W1");

});

test("fixed unavailable/illegal selections block, missing ranking blocks, ties use stable ID",async()=>{
  const session=setup();
  const req=request();req.scenarios=[{id:"fixed",kind:"fixed",picks:[{pickId:"p2",playerId:"R1"}]},{id:"bad",kind:"ranked",policies:[{teamId:"b",kind:"ordered",playerIds:["W1"]}]}];
  const result=await evaluateDraftGuidance(session,req);
  expect(row(result,"R1").branches[0].status).toBe("blocked");
  expect(row(result,"R1").branches[0].reason).toMatch(/unavailable/);
  expect(row(result,"R1").branches[1].reason).toMatch(/full initially available/);
  const tied={...session,preseasonDatasets:validatePreseasonDatasets([projection,{...ranking,rows:ranking.rows.map(r=>({...r,value:1}))}],session.config)};
  req.scenarios=[{id:"ranked",kind:"ranked",policies:[{teamId:"b",kind:"source",rankingId:"rank"}]}];
  const ties=await evaluateDraftGuidance(tied,req);
  expect(row(ties,"R1").branches[0].path[0].playerId).toBe("R2");
  const missing={...session,preseasonDatasets:validatePreseasonDatasets([projection,{...ranking,rows:ranking.rows.map(r=>r.playerId==="R3"?{...r,value:null}:r)}],session.config)};
  expect(row(await evaluateDraftGuidance(missing,req),"R1").branches[0].reason).toMatch(/missing/);
  // Opponent B already has an RB keeper and an open WR slot.
  const keeperRules={...rules,keeperStatus:"present",keepers:[{playerId:"R3",teamId:"b",consumedPickId:"p5"}],picks:rules.picks.map(p=>p.id==="p5"?{...p,keeperPlayerId:"R3"}:p)};
  const base=configureMockDraft({teams,players,rules:keeperRules});
  const keeperSession={...base,preseasonDatasets:validatePreseasonDatasets([projection],base.config)};
  const illegal=await evaluateDraftGuidance(keeperSession,{...req,second:{kind:"nominated",playerIds:ids.filter(id=>id!=="R3")},scenarios:[{id:"fixed",kind:"fixed",picks:[{pickId:"p2",playerId:"R2"}]}]});
  expect(row(illegal,"R1").branches[0].reason).toMatch(/illegal/);
});

test("consecutive picks and no next owned pick, signed zero, flex/keeper needs and projection gaps",async()=>{
  const consecutiveRules={...rules,picks:["a","a","b","b","c","c"].map((id,i)=>({id:"p"+(i+1),originalTeamId:id,ownerTeamId:id,keeperPlayerId:null}))};
  const base=configureMockDraft({teams,players,rules:consecutiveRules});
  const session={...base,preseasonDatasets:validatePreseasonDatasets([projection],base.config)};
  const req={...request(),scenarios:[{id:"Consecutive",kind:"fixed",picks:[]}]};
  const result=await evaluateDraftGuidance(session,req);
  expect(row(result,"R1").branches[0].best?.points).toBe(190);
  const after=makeMockPick(session,"R1");
  const last=await evaluateDraftGuidance(after,{...req,current:{kind:"nominated",playerIds:["W1"]}});
  expect(last.nextPickId).toBeNull();expect(last.rows[0].branches[0].status).toBe("no-next");
  // Owned high-scoring WR, RB requirement and flex competition.
  const oneTeam=[{id:"a",name:"A"}];
  const flexRules={...rules,slots:[slot("RB",["RB"]),slot("FLEX",["RB","WR"]),slot("B",["RB","WR"],"bench")],
    keeperStatus:"present",keepers:[{playerId:"W1",teamId:"a",consumedPickId:"p1"}],
    picks:[1,2,3].map(i=>({id:"p"+i,originalTeamId:"a",ownerTeamId:"a",keeperPlayerId:i===1?"W1":null}))};
  const flex=configureMockDraft({teams:oneTeam,players,rules:flexRules});
  const altered={...projection,rows:projection.rows.map(r=>({...r,value:r.playerId==="W1"?120:r.playerId==="W2"?110:r.playerId==="R1"?70:r.playerId==="R2"?0:r.playerId==="R3"?-2:r.value}))};
  const fs={...flex,preseasonDatasets:validatePreseasonDatasets([altered],flex.config)};
  const flexRequest:GuidanceRequest={sourceId:"projection",current:{kind:"nominated",playerIds:["W2","R1","R2","R3"]},second:{kind:"nominated",playerIds:[]},scenarios:[]};
  const out=await evaluateDraftGuidance(fs,flexRequest);
  expect(row(out,"W2").current).toBe(0);expect(row(out,"R1").current).toBe(70);
  expect(row(out,"R2").current).toBe(0);expect(row(out,"R3").current).toBe(-2);
  expect(orderGuidance(out.rows,"current","")[0].playerId).toBe("R1");
  const gaps={...fs,preseasonDatasets:validatePreseasonDatasets([{...altered,rows:altered.rows.map(r=>r.playerId==="R3"?{...r,value:null}:r)}],flex.config)};
  expect(row(await evaluateDraftGuidance(gaps,flexRequest),"R1").replacement).toBeNull();
});

test("cancellation retains exact attempted work and confirmed ledger; no unauthorized scoring",async()=>{
  const session=setup();
  let calls=0;
  const result=await evaluateDraftGuidance(session,request(),()=>++calls>75);
  expect(result.stop).toBe("cancelled");
  expect(result.work.simulationPaths).toBe(0);
  expect(result.work.feasibility).toBeLessThanOrEqual(guidanceLimits.feasibility);
  expect(session.picks).toEqual([]);
  expect(result.rows.some(r=>r.status==="complete")).toBe(true);
  expect(result.rows.some(r=>r.status!=="complete"||r.branches.some(b=>b.status==="incomplete"))||result.coverage.unexamined>0).toBe(true);
});

test("UI guidance is explicit and stale after objective or draft state changes",async()=>{
  localStorage.clear();
  const original=setup();
  localStorage.setItem("fantasyos-offline-mock-draft-v1",JSON.stringify(original));
  const user=userEvent.setup(),fetch=vi.spyOn(globalThis,"fetch");
  render(<MockDraftWorkspace/>);
  const area=within(screen.getByRole("region",{name:"Next-pick guidance"}));
  await user.selectOptions(area.getByLabelText("Guidance projection source"),"projection");
  await user.type(area.getByLabelText("Current candidate IDs"),"R1,W1");
  await user.type(area.getByLabelText("Next candidate IDs"),ids.join(","));
  await user.click(area.getByText("Conditional opponent scenarios"));
  await user.clear(area.getByLabelText("Opponent scenarios JSON"));
  await user.paste(JSON.stringify(request().scenarios));
  await user.click(area.getByRole("button",{name:"Evaluate next-pick guidance"}));
  await area.findByText(/Bounded evaluation finished/);
  await user.click(area.getByRole("button",{name:"Stage R1 (R1)"}));
  expect(JSON.parse(localStorage.getItem("fantasyos-offline-mock-draft-v1")!).picks).toEqual([]);
  await user.selectOptions(area.getByLabelText("Guidance objective"),"future");
  expect(area.queryByText(/Bounded evaluation finished/)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  expect(JSON.parse(localStorage.getItem("fantasyos-offline-mock-draft-v1")!).picks).toEqual(["R1"]);
  expect(fetch).not.toHaveBeenCalled();
});


test("representative bounded synthetic pool accounts repeated work and retains completed comparisons",async()=>{
  const league=Array.from({length:12},(_,i)=>({id:"t"+i,name:"Team "+i}));
  const pool=Array.from({length:300},(_,i)=>({id:"x"+i,name:"Player "+i}));
  const types=["QB","RB","WR","TE"];
  const largeRules={...rules,slots:[slot("QB",["QB"]),slot("RB",["RB"]),slot("WR",["WR"]),slot("TE",["TE"]),slot("FLEX",["RB","WR","TE"]),...Array.from({length:10},(_,i)=>slot("B"+i,types,"bench"))],
    eligibility:pool.map((p,i)=>({playerId:p.id,positions:[types[i%4]]})),
    picks:Array.from({length:180},(_,i)=>({id:"pick"+i,ownerTeamId:"t"+i%12,originalTeamId:"t"+i%12,keeperPlayerId:null}))};
  let session=configureMockDraft({teams:league,players:pool,rules:largeRules});
  for(let i=0;i<36;i++)session=makeMockPick(session,"x"+i);
  session={...session,preseasonDatasets:validatePreseasonDatasets([
    {...projection,rows:pool.map((p,i)=>({playerId:p.id,value:300-i,positions:null}))},
    {...ranking,rows:pool.map((p,i)=>({playerId:p.id,value:i+1,positions:null}))}
  ],session.config)};
  const policies=league.slice(1).map(t=>({teamId:t.id,kind:"source",rankingId:"rank"}));
  const req:GuidanceRequest={sourceId:"projection",current:{kind:"ranking",rankingId:"rank"},second:{kind:"ranking",rankingId:"rank"},
    scenarios:Array.from({length:3},(_,i)=>({id:"Scenario "+i,kind:"ranked",policies}))};
  const observations=[];
  for(let run=0;run<3;run++){
    const result=await evaluateDraftGuidance(session,req);
    const completed=result.rows.filter(r=>r.status==="complete").length;
    const branches=result.rows.flatMap(r=>r.branches);
    observations.push({run:run+1,...result.work,stop:result.stop,preliminary:completed,branchesComplete:branches.filter(b=>b.status==="resolved").length,branchesWithObservedValue:branches.filter(b=>b.best!==null).length,currentEligible:result.coverage.eligible,currentSelected:result.coverage.selected});
    expect(result.work.assignments).toBeLessThanOrEqual(384);
    expect(result.work.feasibility).toBeLessThanOrEqual(12000);
    expect(result.work.combinations).toBeLessThanOrEqual(216);
    expect(completed).toBeGreaterThan(0);
    expect(result.work.simulationPaths).toBe(0);
    expect(session.picks).toHaveLength(36);
    expect(result.stop).not.toBeNull();
    expect(branches.some(b=>b.status==="incomplete")).toBe(true);
  }
  console.log("DRAFT_GUIDANCE_SYNTHETIC",JSON.stringify(observations));
},20000);
