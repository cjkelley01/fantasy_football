import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {configureMockDraft,makeMockPick,mockLedger,restoreMockDraft,reviseDraftRules,teamRoster,undoMockPick} from "./lib/mockDraft";
import {assignDraftRoster,inspectDraftCandidate} from "./lib/draftValuation";
import {validatePreseasonDatasets} from "./lib/draftEvidence";
import {MockDraftWorkspace} from "./MockDraftWorkspace";

const evidence={classification:"synthetic",reference:"Fixture",sha256:null,reviewReference:null,asOfUtc:"2027-06-01T00:00:00Z"};
const players=["r1","r2","w1","w2","w3","r3","w4","r4"].map(id=>({id,name:id}));
const teams=[{id:"a",name:"Alpha"},{id:"b",name:"Beta"}];
const slot=(id:string,positions:string[],kind="starter")=>({id,kind,positions,allowedPlayerIds:null});
const rules={schemaVersion:1,leagueId:"test",season:2027,revision:1,previousRevision:null,scoring:"PPR",
  rulesEvidence:evidence,pickEvidence:evidence,keeperEvidence:evidence,trades:"present",keeperStatus:"present",positionLimits:"none",
  slots:[slot("RB",["RB"]),slot("FLEX",["RB","WR"]),slot("BENCH",["RB","WR"],"bench")],
  eligibility:players.map(p=>({playerId:p.id,positions:[p.id.startsWith("r")?"RB":"WR"]})),
  picks:[
    {id:"p1",originalTeamId:"a",ownerTeamId:"b",keeperPlayerId:null},
    {id:"p2",originalTeamId:"b",ownerTeamId:"a",keeperPlayerId:"r1"},
    {id:"p3",originalTeamId:"a",ownerTeamId:"a",keeperPlayerId:null},
    {id:"p4",originalTeamId:"b",ownerTeamId:"b",keeperPlayerId:null},
    {id:"p5",originalTeamId:"a",ownerTeamId:"a",keeperPlayerId:null},
    {id:"p6",originalTeamId:"b",ownerTeamId:"b",keeperPlayerId:null},
  ],
  keepers:[{playerId:"r1",teamId:"a",consumedPickId:"p2"}]};
const config={teams,players,rules};
const values=[100,90,110,80,70,40,60,20];
const projection={id:"source1",kind:"projection",season:2027,scoring:"PPR",horizon:"preseason-season-total",population:"fixture",format:"season total",evidence,
  rows:players.map((p,i)=>({playerId:p.id,value:values[i],positions:null}))};

beforeEach(()=>localStorage.clear());

test("traded picks, consumed keeper identities, capacity, revision and recovery",()=>{
  const session=configureMockDraft(config);
  expect(session.config.pickOrder).toEqual(["b","a","b","a","b"]);
  expect(teamRoster(session,"a")).toEqual(["r1"]);
  expect(()=>makeMockPick(session,"r1")).toThrow("already been drafted");
  const first=makeMockPick(session,"w1");
  expect(mockLedger(first)).toEqual([{pick:1,pickId:"p1",teamId:"b",playerId:"w1"}]);
  const second=makeMockPick(first,"w2");
  expect(mockLedger(second)[1]).toEqual({pick:3,pickId:"p3",teamId:"a",playerId:"w2"});
  expect(restoreMockDraft(JSON.parse(JSON.stringify(second)))).toEqual(second);
  expect(undoMockPick(second)).toEqual(first);
  expect(()=>configureMockDraft({...config,rules:{...rules,picks:[rules.picks[0],...rules.picks]}})).toThrow("Duplicate pick");
  expect(()=>configureMockDraft({...config,rules:{...rules,keeperStatus:"unknown"}})).toThrow("unknown cannot activate");
  expect(()=>configureMockDraft({...config,rules:{...rules,trades:"none"}})).toThrow("ownership conflicts");
  expect(()=>configureMockDraft({...config,rules:{...rules,keepers:[{...rules.keepers[0],teamId:"b"}]}})).toThrow("Keeper consumed pick");
  const revised=reviseDraftRules(second,{...rules,revision:2,previousRevision:1});
  expect(revised.config.rules?.revision).toBe(2);
  expect(revised.ruleRevisions?.map(row=>row.revision)).toEqual([1]);
  expect(restoreMockDraft(JSON.parse(JSON.stringify(revised)))).toEqual(revised);
  expect(()=>configureMockDraft({...config,rules:{...rules,positionLimits:"present"}})).toThrow("Position limits");
  const changed=rules.picks.map(p=>p.id==="p1"?{...p,ownerTeamId:"a"}:p.id==="p5"?{...p,ownerTeamId:"b"}:p);
  expect(()=>reviseDraftRules(second,{...rules,picks:changed,revision:2,previousRevision:1})).toThrow("recorded pick");
});

test("joint flex allocation, partially filled and completed comparisons",()=>{
  const session=configureMockDraft(config);
  const source=validatePreseasonDatasets([projection],session.config)[0];
  const report=inspectDraftCandidate(session,"a","w1",source);
  expect(report.current?.points).toBe(100);
  expect(report.withCandidate?.points).toBe(210);
  expect(report.completed?.withCandidate.points).toBe(210);
  expect(report.completed?.withoutCandidate.points).toBe(190);
  expect(report.completed?.delta).toBe(20);
  expect(report.remainingCapacity).toBe(2);
  expect(report.possibleStarters).toBe(2);
  const empty=inspectDraftCandidate(session,"b","w1",source);
  expect(empty.current?.points).toBe(0);
  expect(empty.withCandidate?.points).toBe(110);
  expect(empty.completed?.delta).toBe(30);
  expect(assignDraftRoster(session.config.rules!,["w1","w2","w3"],[],null,false)).toBeNull();
  const incomplete=validatePreseasonDatasets([{...projection,rows:projection.rows.map(r=>r.playerId==="r3"?{...r,value:null}:r)}],session.config)[0];
  expect(inspectDraftCandidate(session,"a","w1",incomplete).completed).toBeNull();
  const zero=validatePreseasonDatasets([{...projection,rows:projection.rows.map(r=>r.playerId==="w1"?{...r,value:0}:r)}],session.config)[0];
  expect(inspectDraftCandidate(session,"a","w1",zero).withCandidate?.points).toBe(100);
  expect(inspectDraftCandidate(session,"a","w1",{...source,scoring:"Other"}).current).toBeNull();
  expect(inspectDraftCandidate(session,"a","w1",{...source,horizon:"weekly"}).current).toBeNull();
});

test("assignment agrees with exhaustive small-roster oracle for signed and flex scores",()=>{
  const rule=configureMockDraft(config).config.rules!;
  const pts=new Map(players.map((p,i)=>[p.id,i%2? -i:i+0.01]));
  const required=["r1"],optional=["w1","w2","r2","r3"];
  let best=-Infinity;
  for(const a of [...required,...optional])for(const b of [...required,...optional])for(const c of [...required,...optional]){
    if(new Set([a,b,c]).size!==3||![a,b,c].includes("r1")||!a.startsWith("r"))continue;
    best=Math.max(best,pts.get(a)!+pts.get(b)!);
  }
  expect(assignDraftRoster(rule,required,optional,pts,true)?.points).toBe(best);
  expect(assignDraftRoster(rule,required,optional,new Map(),true)).toBeNull();
  // Multiple hand-enumerable signed/zero configurations, with one shared flex slot.
  for(let seed=0;seed<20;seed++){
    const scores=new Map(players.map((p,i)=>[p.id,((i+2)*(seed+3))%13-6]));
    let oracle=-Infinity;
    for(const a of [...required,...optional])for(const b of [...required,...optional])for(const c of [...required,...optional]){
      if(new Set([a,b,c]).size!==3||![a,b,c].includes("r1")||!a.startsWith("r"))continue;
      oracle=Math.max(oracle,scores.get(a)!+scores.get(b)!);
    }
    expect(assignDraftRoster(rule,required,optional,scores,true)?.points).toBe(oracle);
  }
});

test("source kinds maintain independent identities and reject incompatible horizon and unknown player",()=>{
  const session=configureMockDraft(config);
  const ranking={...projection,id:"rank1",kind:"ranking",horizon:"preseason-ranking",rows:players.map((p,i)=>({playerId:p.id,value:i+1,positions:null}))};
  const adp={...ranking,id:"market",kind:"adp",horizon:"preseason-draft-market"};
  const eligibility={...ranking,id:"positions",kind:"eligibility",horizon:"preseason-eligibility",rows:players.map(p=>({playerId:p.id,value:null,positions:["RB"]}))};
  const datasets=validatePreseasonDatasets([projection,ranking,adp,eligibility],session.config);
  expect(restoreMockDraft({...session,preseasonDatasets:datasets}).preseasonDatasets).toEqual(datasets);
  expect(()=>validatePreseasonDatasets([projection,{...ranking,id:projection.id}],session.config)).toThrow("Duplicate dataset");
  expect(()=>validatePreseasonDatasets([{...projection,horizon:"weekly"}],session.config)).toThrow("horizon");
});

test("rules-aware board imports sources, compares, pins, records and reloads without network writes",async()=>{
  const user=userEvent.setup(),fetch=vi.spyOn(globalThis,"fetch");
  render(<MockDraftWorkspace/>);
  await user.click(screen.getByText("Import explicit configuration JSON"));
  await user.click(screen.getByLabelText("Configuration JSON"));
  await user.paste(JSON.stringify(config));
  await user.click(screen.getByRole("button",{name:"Start from JSON"}));
  expect(screen.getByText(/Pick identity: p1/)).toBeVisible();
  const area=within(screen.getByRole("region",{name:"Rules and source research"}));
  await user.click(area.getByText("Import independent preseason sources"));
  await user.click(area.getByLabelText("Preseason sources JSON"));
  await user.paste(JSON.stringify([projection,{...projection,id:"other",scoring:"Other"}]));
  await user.click(area.getByRole("button",{name:"Apply preseason sources"}));
  const comparison=within(area.getByRole("region",{name:"Roster-aware comparison"}));
  await user.selectOptions(comparison.getByLabelText("Valuation team"),"a");
  await user.selectOptions(comparison.getByLabelText("Valuation candidate"),"w1");
  await user.selectOptions(comparison.getByLabelText("Valuation source"),"source1");
  await user.click(comparison.getByRole("button",{name:"Compare candidate"}));
  expect(comparison.getByText(/Replacement comparison: 20/)).toBeVisible();
  await user.click(area.getByRole("button",{name:"Pin source target w1 (w1)"}));
  const shortlist=within(screen.getByRole("region",{name:"Shortlist"}));
  await user.click(shortlist.getByRole("button",{name:"Stage w1 (w1)"}));
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  expect(screen.getByText(/p1: Beta .* w1/)).toBeVisible();
  expect(comparison.getByText(/Comparison unavailable/)).toBeVisible();
  const stored=restoreMockDraft(JSON.parse(localStorage.getItem("fantasyos-offline-mock-draft-v1")!));
  expect(teamRoster(stored,"b")).toEqual(["w1"]);
  expect(stored.preseasonDatasets).toHaveLength(2);
  expect(fetch).not.toHaveBeenCalled();
});

test("realistic synthetic pool comparison preserves bounded work and exact finite values",()=>{
  const rosterSlots=[slot("QB",["QB"]),slot("RB",["RB"]),slot("WR",["WR"]),slot("TE",["TE"]),slot("FLEX",["RB","WR","TE"]),...Array.from({length:10},(_,i)=>slot("B"+i,["QB","RB","WR","TE"],"bench"))];
  const pool=Array.from({length:300},(_,i)=>({id:"x"+i,name:"Synthetic "+i}));
  const teamList=Array.from({length:12},(_,i)=>({id:"t"+i,name:"Team "+i}));
  const types=["QB","RB","WR","TE"];
  const large={...rules,slots:rosterSlots,trades:"none",keeperStatus:"none",keepers:[],
    eligibility:pool.map((p,i)=>({playerId:p.id,positions:[types[i%4]]})),
    picks:Array.from({length:180},(_,i)=>({id:"pick"+i,ownerTeamId:"t"+(i%12),originalTeamId:"t"+(i%12),keeperPlayerId:null}))};
  const session=configureMockDraft({teams:teamList,players:pool,rules:large});
  const source=validatePreseasonDatasets([{...projection,rows:pool.map((p,i)=>({playerId:p.id,value:300-i,positions:null}))}],session.config)[0];
  const start=performance.now();
  const result=inspectDraftCandidate(session,"t0","x0",source);
  console.log("DRAFT_RESEARCH_SYNTHETIC_MS",performance.now()-start);
  expect(result.completed?.delta).toBe(4);
  expect(result.possibleStarters).toBe(5);
});
