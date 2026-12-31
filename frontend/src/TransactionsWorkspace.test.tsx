import {act, render, screen, waitFor, within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {App} from "./App";
import {SavedTransactionEvidence} from "./SavedTransactionEvidence";
import {AcquisitionWorkspace} from "./AcquisitionWorkspace";
import {discoveryDraft} from "./ProjectedOpportunities";
import {activeRun, health, snapshot} from "./test/fixtures";
import type {ProjectedOpportunityResult, SnapshotSummary} from "./types/api";

const live: SnapshotSummary = {...snapshot, players: [...snapshot.players,
  {...snapshot.players[0], player_id:201, display_name:"Harbor Receiver"},
  {...snapshot.players[0], player_id:401, display_name:"Available Receiver",acquisition_status:"FREEAGENT"}],
  roster_assignments:[...snapshot.roster_assignments,{player_id:201,team_id:2,lineup_slot_id:2}],
  live_scoring:{current_scoring_period:8,last_fully_completed_period:7,earliest_unresolved_period:null,
    next_fully_unplayed_period:9,supported_simulation_week:null,partial_week_simulation_required:true,
    boundary_method:"unresolved",boundary_rationale:"",weeks:[],unresolved_capabilities:[],
    current_week_execution_available:true,supported_trade_weeks:[8,9,10],
    player_earliest_trade_weeks:[[101,8],[201,9]]},
};
const transfers=[{player_id:101,from_team_id:1,to_team_id:2},{player_id:201,from_team_id:2,to_team_id:1}];
const timeline=[{scoring_week:9,transfers}];
const action={action_index:1,action_type:"trade",team_id:1,counterparty_team_id:2,
  outgoing_player_ids:[101],incoming_player_ids:[201],acquired_player_id:null,dropped_player_id:null,
  source_candidate_id:"engine-candidate",conditional:false};
const candidate:ProjectedOpportunityResult["candidates"][number]={
  candidate_id:"trade-1", actions:[action], timeline, explicit_changes:transfers,
  forced_drops:[], automatic_additions:[], caveats:[], evaluation_index:0, limitation:null,
};
const base={snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256,status:"complete",
  teams:live.teams.map((team,index)=>({team_id:team.team_id,final_regular_rank:index+1,
    postseason_seed:index<2?index+1:null,final_placement:index+1,final_regular_standing:team})),
  weeks:[],postseason:[],transactions:[],unresolved_capabilities:[],champion_team_id:1};
const hypothetical={...base,champion_team_id:2,teams:base.teams.map(team=>team.team_id===1?
  {...team,final_regular_rank:2,final_regular_standing:{...team.final_regular_standing,points_for:812.75}}:team)};
const compare={baseline:base,hypothetical,timeline,explicit_changes:transfers,
  baseline_final_roster:[],hypothetical_final_roster:[],forced_drops:[],automatic_additions:[]};
const refreshed={...live,snapshot_id:"new-snapshot",canonical_sha256:"b".repeat(64)};
const reply=(body:unknown)=>Promise.resolve(Response.json(body));
function mockServer(candidates:ProjectedOpportunityResult["candidates"]=[candidate]) {
  const payload={snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256,
    baseline:{season:base,final_roster:[]},evaluations:[{season:hypothetical,final_roster:[]}],
    candidates,generated_candidates:candidates.length,candidate_coverage_complete:false,
    evaluation_coverage_complete:true,truncation_reason:"Configured candidate limit reached."};
  return vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/health"))return reply(health);
    if(path.endsWith("/snapshots"))return reply([live,refreshed]);
    if(path.endsWith("/managers") || path.includes("/refresh/"))return reply(null);
    if(path.endsWith("/"+live.snapshot_id))return reply(live);
    if(path.endsWith("/"+refreshed.snapshot_id))return reply(refreshed);
    if(path.includes("/runs"))return reply([]);
    if(path.endsWith("/analyses/projected-baseline"))return reply({...base,observed_scores:[],assumptions:[]});
    if(path.endsWith("/analyses/projected-opportunities"))return reply(payload);
    if(path.endsWith("/analyses/projected-scenario")){
      const request=JSON.parse(String(init?.body));
      return reply({...compare,scenario_id:request.scenario.scenario_id});
    }
    throw new Error(path);
  });
}

afterEach(()=>{
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
  window.history.replaceState(null,"","/");
});

test("identifies and reopens a completed acquisition search for the selected manager and snapshot", async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const saved={...activeRun,run_id:"manager-acquisition",run_type:"action_search",status:"completed",
    result_available:true,finished_at_utc:"2026-10-20T12:00:00Z",
    action_search_context:{requesting_team_id:2,includes_acquisitions:true}};
  const other={...saved,run_id:"other-manager",action_search_context:{...saved.action_search_context,requesting_team_id:1}};
  const old={...saved,run_id:"different-snapshot",snapshot_id:refreshed.snapshot_id};
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/managers"))return reply({snapshot_id:live.snapshot_id,default_team_id:2,
      choices:[{manager_id:"manager",display_name:"Manager",team_id:2,is_primary:true}]});
    if(path.endsWith("/result"))return reply({api_schema_version:"1.0",run:saved,result:{
      api_schema_version:"1.0",provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256},
      stop_reason:"candidate_limit",coverage:{retained_candidates:0,unique_completed_states:0,
        candidate_coverage_complete:false,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false},
    }});
    if(path.includes("/candidates?"))return reply({run_id:saved.run_id,candidates:[],total:0});
    if(path.endsWith("/runs/"+saved.run_id))return reply(saved);
    if(path.includes("/runs"))return reply([other,old,saved]);
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/transactions/prior-analyses");
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByRole("checkbox",{name:"Only acquisition searches for Sunday Union"}));
  expect(screen.getByText("Requesting team: Sunday Union")).toBeVisible();
  expect(screen.queryByText("Requesting team: North Harbor")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Open acquisition search"}));
  expect(await screen.findByText(/Retained acquisition search for Sunday Union/)).toBeVisible();
  expect(screen.getByText(/saved snapshot's waiver pool/)).toBeVisible();
  expect(screen.getByText("Ranking unresolved",{exact:true})).toBeVisible();
  expect(window.location.pathname).toBe("/transactions/evidence/"+saved.run_id);
  expect(localStorage.getItem("war-room-snapshot")).toBe(live.snapshot_id);
  expect(fetch.mock.calls.some(([url,init])=>String(url).includes("/runs/") && init?.method==="POST")).toBe(false);
});

test("legacy Discover route hands off the exact timed exchange, preserves the draft on Back and evaluates it",async()=>{
  const fetch=mockServer();
  window.history.replaceState(null,"","/players-moves/opportunities");
  const user=userEvent.setup();
  render(<App/>);
  await screen.findByRole("heading",{name:"Transactions"});
  await user.click(screen.getByRole("button",{name:"Find projected trades"}));
  const card=within(await screen.findByRole("article",{name:"Proposed exchange"}));
  expect(card.getByText("Effective week 9")).toBeVisible();
  expect(card.getByRole("heading",{name:"North Harbor sends"})).toBeVisible();
  expect(card.getByRole("heading",{name:"Sunday Union sends"})).toBeVisible();
  expect(card.getByRole("region",{name:"Projected points consequences"})).toBeVisible();
  await user.click(card.getByText("Candidate evidence and projected ranks"));
  const comparison=within(screen.getByRole("region",{name:"Projected trade opportunities"}));
  expect(comparison.getByText(/Champion in each projection/)).toHaveTextContent(/North Harbor.*Sunday Union/);
  const sides=within(comparison.getByRole("region",{name:"Participating team projections"}));
  expect(sides.getByRole("heading",{name:"North Harbor"})).toBeVisible();
  expect(sides.getByRole("heading",{name:"Sunday Union"})).toBeVisible();
  expect(sides.getByText("811.40 \u2192 812.75")).toBeVisible();
  expect(fetch.mock.calls.some(([url])=>String(url).endsWith("/projected-scenario"))).toBe(false);
  await user.click(screen.getByRole("button",{name:"Open in Trade Analyzer"}));
  expect(window.location.pathname).toBe("/transactions/evaluate");
  const nav=within(screen.getByRole("navigation",{name:"Transactions views"}));
  expect(screen.queryByRole("region",{name:"Discovered exchange"})).not.toBeInTheDocument();
  expect(screen.getByRole("heading",{name:"Build the exchange"})).toHaveFocus();
  expect(within(screen.getByRole("group",{name:"Step 1 timing"})).getByText("Effective week 9")).toBeVisible();
  expect(screen.queryByRole("region",{name:"Two-team trade builder"})).not.toBeInTheDocument();
  expect(screen.getByRole("button",{name:"Open roster editor"})).toHaveAttribute("aria-expanded","false");
  await user.click(screen.getByRole("button",{name:"Remove step 1"}));
  expect(screen.getByRole("region",{name:"Two-team trade builder"})).toBeVisible();
  await user.click(nav.getByRole("button",{name:"Trade Finder"}));
  await user.click(screen.getByRole("button",{name:"Open in Trade Analyzer"}));
  await user.click(nav.getByRole("button",{name:"Trade Finder"}));
  expect(screen.getByRole("button",{name:"Open in Trade Analyzer"})).toHaveFocus();
  await act(async()=>window.history.back());
  await user.click(await screen.findByRole("button",{name:"Evaluate Trade"}));
  const evaluation=within(screen.getByRole("region",{name:"Projected season comparison"}));
  expect(await evaluation.findByText(/Champion in each projection/)).toHaveTextContent(/North Harbor.*Sunday Union/);
  const participants=within(evaluation.getByRole("region",{name:"Participating team projections"}));
  expect(participants.getByRole("heading",{name:"North Harbor"})).toBeVisible();
  expect(participants.getByRole("heading",{name:"Sunday Union"})).toBeVisible();
  expect(participants.getByText("811.40 → 812.75")).toBeVisible();
  const request=fetch.mock.calls.find(([url])=>String(url).endsWith("/projected-scenario"));
  expect(JSON.parse(String(request?.[1]?.body))).toMatchObject({
    canonical_sha256:live.canonical_sha256,
    scenario:{changes:transfers,effective_trades:[{selected_week:9,transfers}]},
  });
  await user.click(nav.getByRole("button",{name:"Trade Finder"}));
  await user.click(screen.getByRole("button",{name:"Open in Trade Analyzer"}));
  expect(screen.getByText(/replaces the current draft/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Keep current draft"}));
  expect(evaluation.getByText(/Champion in each projection/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Open league context"}));
  await user.click(screen.getByText("Saved snapshots"));
  await user.selectOptions(screen.getByLabelText("Active snapshot"),refreshed.snapshot_id);
  await user.keyboard("{Escape}");
  expect(await screen.findByText("No transaction steps yet")).toBeVisible();
  expect(screen.queryByText(/Champion in each projection/)).not.toBeInTheDocument();
});

test("keeps exact retained search coverage visible when shell context re-renders",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const run={...activeRun,run_type:"action_search",status:"completed",result_available:true};
  const resultRequest=vi.fn();
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/runs/"+run.run_id))return reply(run);
    if(path.endsWith("/runs/"+run.run_id+"/result")){
      resultRequest(path);
      if(resultRequest.mock.calls.length>1)return new Promise<Response>(()=>{});
      return reply({api_schema_version:"1.0",run,result:{
        api_schema_version:"1.0",provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256},
        stop_reason:"candidate_limit",coverage:{retained_candidates:0,unique_completed_states:0,
          candidate_coverage_complete:false,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false},
      }});
    }
    if(path.includes("/candidates?"))return reply({run_id:run.run_id,candidates:[],total:0});
    return fallback(input,init);
  });
  const {rerender}=render(<SavedTransactionEvidence runId={run.run_id} active={live} back={()=>{}}/>);
  expect(await screen.findByText("Ranking unresolved",{exact:true})).toBeVisible();
  rerender(<SavedTransactionEvidence runId={run.run_id} active={live} back={()=>{}}/>);
  expect(screen.getByText("Ranking unresolved",{exact:true})).toBeVisible();
  expect(resultRequest).toHaveBeenCalledTimes(1);
});

test("advanced discovery opens the existing form with manager context and returns to a retained search",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const run={...activeRun,run_type:"action_search",status:"completed",result_available:true};
  const older={...run,run_id:"older-search",finished_at_utc:"2020-01-01T00:00:00Z"};
  let submitted=false;
  let finished=false;
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/managers"))return reply({snapshot_id:live.snapshot_id,default_team_id:2,
      choices:[{manager_id:"manager",display_name:"Manager",team_id:2,is_primary:true}]});
    if(path.endsWith("/runs/action-search")) {
      submitted=true;
      return reply(run);
    }
    if(path.endsWith("/result"))return reply({api_schema_version:"1.0",run:path.includes(older.run_id)?older:run,result:{
      api_schema_version:"1.0",provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256},
      stop_reason:"candidate_limit",coverage:{retained_candidates:0,unique_completed_states:0,
        candidate_coverage_complete:false,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false},
    }});
    if(path.includes("/candidates?"))return reply({run_id:run.run_id,candidates:[],total:0});
    if(path.endsWith("/progress"))return reply({run_id:run.run_id,stage:"evaluating"});
    if(path.endsWith("/runs/"+run.run_id))return reply(finished?run:{...run,status:"running",result_available:false});
    if(path.includes("/runs"))return reply(submitted?[finished?run:{...run,status:"running",result_available:false},older]:[]);
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByText("Advanced action searches",{selector:"summary"}));
  expect(window.location.pathname).toBe("/transactions/discover");
  expect(screen.queryByRole("heading",{name:"Simulation Center"})).not.toBeInTheDocument();
  expect(within(document.getElementById("configure")!).getByLabelText("Requesting team")).toHaveValue("2");
  expect(submitted).toBe(false);
  await user.click(screen.getByRole("button",{name:"Submit action search"}));
  const request=fetch.mock.calls.find(([url])=>String(url).endsWith("/runs/action-search"));
  expect(JSON.parse(String(request?.[1]?.body))).toMatchObject({
    snapshot:{snapshot_id:live.snapshot_id},candidate_search:{requesting_team_id:2},
  });
  expect(await screen.findByText(/Search running/i)).toBeVisible();
  finished=true;
  await waitFor(()=>expect(window.location.pathname).toBe("/transactions/evidence/"+run.run_id),{timeout:4000});
  expect(await screen.findByText("Ranking unresolved",{exact:true})).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Back to Saved Analyses"}));
  await user.click((await screen.findAllByRole("button",{name:"Open opportunity search"}))[0]);
  expect(window.location.pathname).toBe("/transactions/evidence/"+run.run_id);
  expect(await screen.findByText("Ranking unresolved",{exact:true})).toBeVisible();
});

test.each([
  [{timeline:[]},/effective week cannot be verified/],
  [{limitation:"Evaluation budget exhausted",evaluation_index:null},/completed comparison is needed/],
  [{actions:[action,{...action,action_index:2}]},/ordered intent cannot be reproduced/],
  [{explicit_changes:[{...transfers[0],from_team_id:2},transfers[1]]},/ownership changes disagree/],
] as const)("shows unsupported candidates without offering a handoff",async (change,reason)=>{
  mockServer([{...candidate,...change}]);
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Find projected trades"}));
  await screen.findByRole("article",{name:"Proposed exchange"});
  expect(screen.getByText(reason)).toBeVisible();
  expect(screen.queryByRole("button",{name:"Open in Trade Analyzer"})).not.toBeInTheDocument();
});

test("opens a canonical structural exchange without manufacturing a scoring week",()=>{
  const canonical={...live,live_scoring:undefined};
  const structural={...candidate,timeline:[]};
  expect(discoveryDraft(canonical,structural,1,2)).toEqual({
    teamId:1,counterpartyId:2,step:{step_id:"discovery-trade-1",transfers},
  });
  expect(discoveryDraft({...canonical,roster_assignments:snapshot.roster_assignments},structural,1,2))
    .toMatch(/ownership differs from the active roster/);
});


function checkedMove(snapshot: SnapshotSummary, disposition="authorized_immediate") {
  return {
    snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},
    canonical_sha256:snapshot.canonical_sha256,requesting_team_id:2,acquired_player_id:401,
    request_sha256:activeRun.request_sha256,build:activeRun.build,
    options:[{dropped_player_id:201,destination_slot_id:2,disposition,reason:null,assumptions:[]}],
  };
}

test("submits only the selected acquisition and drop, after explicit manager action", async()=>{
  const waiver={...live.players.at(-1)!,display_name:"Waiver Receiver",acquisition_status:"WAIVERS" as const};
  const eligible={...live,players:[...live.players.slice(0,-1),waiver],live_scoring:undefined};
  const saved={...activeRun,snapshot_id:eligible.snapshot_id,run_type:"action_search",status:"completed",result_available:true,
    action_search_context:{requesting_team_id:2,includes_acquisitions:true}};
  let observations=0;
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{
    if(String(input).endsWith("/acquisition-check")) return reply(checkedMove(eligible,"conditional_waiver"));
    if(init?.method==="POST") return reply(saved);
    return reply(++observations===1?{...saved,status:"running",action_search_context:null}:saved);
  });
  const openResult=vi.fn(),user=userEvent.setup();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={openResult}/>);
  expect(fetch).not.toHaveBeenCalled();
  await user.type(screen.getByRole("searchbox"),"waiver");
  await user.click(screen.getByRole("button",{name:/Waiver Receiver/}));
  await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
  expect(screen.getByText(/Claim success is unknown/)).toBeVisible();
  expect(fetch).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  expect(await screen.findByText(/Legal if claim succeeds/)).toBeVisible();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/runs/focused-acquisition"))).toHaveLength(0);
  await user.click(screen.getByRole("button",{name:"Analyze this move"}));
  const request=fetch.mock.calls.find(([url])=>String(url).endsWith("/runs/focused-acquisition"));
  expect(JSON.parse(String(request?.[1]?.body))).toMatchObject({
    canonical_sha256:eligible.canonical_sha256,request_sha256:activeRun.request_sha256,build:activeRun.build,
    analysis:{
      snapshot:{snapshot_id:eligible.snapshot_id},simulation:{use_observed_current_week_lineup:false},
      candidate_search:{exact_standalone_acquisition:true,requesting_team_id:2,action_families:["acquisition"],
        action_orderings:["standalone_acquisition"],acquisition_player_ids:[401],eligible_drop_player_ids:[201]},
      resources:{worker_count:1,simulation_path_budget:125,wall_clock_seconds:30},
    },
  });
  expect(await screen.findByText("Acquisition analysis running.")).toBeVisible();
  await user.click(await screen.findByRole("button",{name:"View saved acquisition analysis"},{timeout:2500}));
  expect(openResult).toHaveBeenCalledWith(saved);
});

test("does not offer acquisition submission for an unsupported partial week",async()=>{
  const fetch=vi.spyOn(globalThis,"fetch");
  const user=userEvent.setup();
  render(<AcquisitionWorkspace snapshot={live} team={2} openResult={vi.fn()}/>);
  await user.click(screen.getByRole("button",{name:/Available Receiver/}));
  expect(screen.getByText(/requires a supported full-week start/)).toBeVisible();
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  expect(fetch).not.toHaveBeenCalled();
});

test("reopens an accepted job after reload and follows it without another submission",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const run={...activeRun,run_type:"manual_scenario" as const};
  let failed=false;
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/runs/"+run.run_id))return reply(failed?{
      ...run,status:"failed",error_message:"The roster cannot support this trade.",
    }:run);
    if(path.includes("/runs?"))return reply([run]);
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/transactions/prior-analyses");
  const user=userEvent.setup();
  const view=render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Open trade comparison"}));
  expect(await screen.findByText(/Analysis running/)).toBeVisible();
  const exactUrl=window.location.pathname;
  view.unmount();
  window.history.replaceState(null,"",exactUrl);
  render(<App/>);
  expect(await screen.findByText(/Analysis running/)).toBeVisible();
  failed=true;
  expect(await screen.findByText("The roster cannot support this trade.",{},{timeout:4000})).toBeVisible();
  expect(fetch.mock.calls.some(([url,init])=>String(url).includes("/runs") && init?.method==="POST")).toBe(false);
});

test("compares two supported projected exchanges against one unchanged season without another request",async()=>{
  const fetch=mockServer([candidate,{...candidate,candidate_id:"trade-2"}]);
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Find projected trades"}));
  expect(await screen.findAllByRole("article",{name:"Proposed exchange"})).toHaveLength(2);
  for(const box of screen.getAllByRole("checkbox",{name:"Compare this projected exchange"}))await user.click(box);
  const comparison=screen.getByRole("region",{name:"Projected trade comparison"});
  expect(within(comparison).getByText(/share the same evaluated outcome/)).toBeVisible();
  expect(within(comparison).getByRole("row",{name:/Unchanged roster/})).toBeVisible();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/projected-opportunities"))).toHaveLength(1);
  await user.selectOptions(screen.getByLabelText("Counterparty"),"3");
  expect(comparison).not.toBeInTheDocument();
});

test("filters available players by position independently of the name search",async()=>{
  const eligible={...live,live_scoring:undefined,players:[...live.players,
    {...live.players.at(-1)!,player_id:402,display_name:"Available Quarterback",default_position_id:1}]};
  const user=userEvent.setup();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={vi.fn()}/>);
  await user.type(screen.getByRole("searchbox"),"available");
  await user.selectOptions(screen.getByLabelText("Position"),"QB");
  expect(screen.getByRole("button",{name:/Available Quarterback/})).toBeVisible();
  expect(screen.queryByRole("button",{name:/Available Receiver/})).not.toBeInTheDocument();
});

test("lands on waivers, stages and replaces a filtered acquisition, and clears the draft without submitting",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const player=live.players.at(-1)!;
  const detail={...live,live_scoring:undefined,players:[...live.players,
    {...player,player_id:402,display_name:"River Back",default_position_id:2,acquisition_status:"WAIVERS"}]};
  fetch.mockImplementation((input,init)=>String(input).endsWith("/snapshots/"+detail.snapshot_id)?reply(detail):fallback(input,init));
  window.history.replaceState(null,"","/transactions");
  const user=userEvent.setup();
  render(<App/>);
  const browser=await screen.findByRole("region",{name:"Available players"});
  const builder=screen.getByRole("complementary",{name:"Transaction builder"});
  await user.selectOptions(within(browser).getByLabelText("Availability"),"WAIVERS");
  await user.selectOptions(within(browser).getByLabelText("Position"),"RB");
  expect(within(browser).queryByText("Available Receiver")).not.toBeInTheDocument();
  await user.click(within(browser).getByRole("button",{name:"Stage River Back"}));
  expect(within(builder).getByText("River Back")).toBeVisible();
  await user.selectOptions(within(browser).getByLabelText("Availability"),"");
  await user.selectOptions(within(browser).getByLabelText("Position"),"");
  await user.click(within(browser).getByRole("button",{name:"Stage Available Receiver"}));
  expect(within(builder).getByText("Available Receiver")).toBeVisible();
  await user.click(within(builder).getByRole("button",{name:"Clear draft"}));
  expect(within(builder).getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  await user.click(screen.getByRole("button",{name:/^Overview$/}));
  expect(await screen.findByRole("heading",{name:"Choose a roster decision"})).toBeVisible();
  expect(window.location.pathname).toBe("/transactions/overview");
  expect(fetch.mock.calls.filter(([url,init])=>init?.method==="POST" && /runs\/action-search|analyses\/projected-baseline|refreshes/.test(String(url)))).toEqual([]);
});

test.each(["retry","detach"])("recovers the original accepted acquisition after remount and can %s without another submission",async action=>{
  const eligible={...live,live_scoring:undefined};
  const accepted={...activeRun,run_id:"accepted-acquisition",snapshot_id:eligible.snapshot_id,run_type:"action_search" as const,action_search_context:{requesting_team_id:2,includes_acquisitions:true}};
  const saved={...accepted,status:"completed",result_available:true};
  let recover=false;
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation((url,init)=>String(url).endsWith("/acquisition-check")
    ?reply(checkedMove(eligible)):init?.method==="POST" ? reply(accepted)
    : recover ? reply(saved) : Promise.reject(new Error("Connection interrupted")));
  const openResult=vi.fn(),user=userEvent.setup();
  const view=render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={openResult}/>);
  await user.click(screen.getByRole("button",{name:/Available Receiver/}));
  await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  await screen.findByText(/Legal on saved roster/);
  await user.click(screen.getByRole("button",{name:"Analyze this move"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("Status check interrupted");
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  expect(screen.getByRole("link",{name:"Open accepted acquisition analysis"})).toHaveAttribute("href","/transactions/evidence/accepted-acquisition");
  view.unmount();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={openResult}/>);
  expect(await screen.findByRole("alert")).toHaveTextContent("Status check interrupted");
  expect(screen.getByText("accepted-acquisition")).toBeVisible();
  if(action==="retry"){
    recover=true;
    await user.click(screen.getByRole("button",{name:"Check submitted analysis"}));
    await user.click(await screen.findByRole("button",{name:"View saved acquisition analysis"}));
    expect(openResult).toHaveBeenCalledWith(saved);
  }else{
    await user.click(screen.getByRole("button",{name:"Detach and start a new draft"}));
    expect(screen.getByRole("button",{name:/Available Receiver/})).toBeEnabled();
    expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  }
  expect(fetch.mock.calls.filter(([url,init])=>init?.method==="POST" && String(url).endsWith("/runs/focused-acquisition"))).toHaveLength(1);
});


test("withholds an ineligible draft and discards its evidence when the drop changes",async()=>{
  const eligible={...live,live_scoring:undefined};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(()=>reply(checkedMove(eligible,"prohibited")));
  const user=userEvent.setup();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={vi.fn()}/>);
  await user.click(screen.getByRole("button",{name:/Available Receiver/}));
  await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  expect(await screen.findByText(/Selected add\/drop: Ineligible/)).toBeVisible();
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  await user.selectOptions(screen.getByLabelText("Player to drop"),"");
  expect(screen.queryByText(/Selected add\/drop: Ineligible/)).not.toBeInTheDocument();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/runs/focused-acquisition"))).toHaveLength(0);
});


test.each([[403,"The local service denied this check."],[422,"Select the latest saved snapshot."]])(
  "does not submit when eligibility check fails with status %s",async(status,message)=>{
    const eligible={...live,live_scoring:undefined};
    const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(()=>Promise.resolve(
      new Response(JSON.stringify({error:{code:"fixture_refused",message}}),{status})
    ));
    const user=userEvent.setup();
    render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={vi.fn()}/>);
    await user.click(screen.getByRole("button",{name:/Available Receiver/}));
    await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
    await user.click(screen.getByRole("button",{name:"Check this move"}));
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
    expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/runs/focused-acquisition"))).toHaveLength(0);
  },
);


test.each(["manager","snapshot"])("discarding evidence when the %s changes prevents submission",async context=>{
  const eligible={...live,live_scoring:undefined};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(()=>reply(checkedMove(eligible)));
  const user=userEvent.setup();
  const openResult=vi.fn();
  const view=render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={openResult}/>);
  await user.click(screen.getByRole("button",{name:/Available Receiver/}));
  await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  expect(await screen.findByText(/Legal on saved roster/)).toBeVisible();
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeEnabled();
  view.rerender(<AcquisitionWorkspace snapshot={context==="snapshot"?{
    ...eligible,snapshot_id:"newer-source",canonical_sha256:"f".repeat(64),
  }:eligible} team={context==="manager"?1:2} openResult={openResult}/>);
  expect(screen.queryByText(/Legal on saved roster/)).not.toBeInTheDocument();
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/runs/focused-acquisition"))).toHaveLength(0);
});

test("a stale source at submission invalidates the checked draft and is not retried",async()=>{
  const eligible={...live,live_scoring:undefined};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(url=>String(url).endsWith("/acquisition-check")
    ?reply(checkedMove(eligible))
    :Promise.resolve(new Response(JSON.stringify({error:{
      code:"focused_acquisition_source_stale",message:"Select the latest saved snapshot.",
    }}),{status:422})));
  const user=userEvent.setup(),openResult=vi.fn();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={openResult}/>);
  await user.click(screen.getByRole("button",{name:/Available Receiver/}));
  await user.selectOptions(screen.getByLabelText("Player to drop"),"201");
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  await screen.findByText(/Legal on saved roster/);
  await user.click(screen.getByRole("button",{name:"Analyze this move"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("Select the latest saved snapshot.");
  expect(screen.getByRole("button",{name:"Analyze this move"})).toBeDisabled();
  expect(openResult).not.toHaveBeenCalled();
  expect(fetch).toHaveBeenCalledTimes(2);
});


const savedPaired={baseline_probability:.2,scenario_probability:.25,difference_probability_points:.05,
  interval_lower_probability_points:.01,interval_upper_probability_points:.09};
const savedImpact=[{team_id:1,championship:savedPaired,playoff_qualification:savedPaired,final_placements:[]},
  {team_id:2,championship:{...savedPaired,scenario_probability:.15,difference_probability_points:-.05,
    interval_lower_probability_points:-.09,interval_upper_probability_points:-.01},playoff_qualification:savedPaired,final_placements:[]}];

test.each(["eligible","conditional","unresolved"])("saved acquisition readout preserves the %s decision",async disposition=>{
  const run={...activeRun,snapshot_id:live.snapshot_id,run_type:"action_search",status:"completed",result_available:true,
    action_search_context:{requesting_team_id:2,includes_acquisitions:true,
      focused_move:{acquired_player_id:401,dropped_player_id:201}}};
  const retained={...candidate,ordering:"standalone_acquisition",candidate_id:"selected-slot",completed_state_sha256:"state",
    evaluated_paths:25,precision_reached:false,acquisition_condition:disposition==="conditional"?"conditional_waiver":"immediate_free_agent",
    requester_championship_difference_probability_points:-.05,caveats:[],transaction_authorization:"transaction_authorized"};
  const hasCandidate=disposition!=="unresolved";
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const path=String(input);
    if(path.endsWith("/result"))return reply({api_schema_version:"1.0",run,result:{api_schema_version:"1.0",
      provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256},
      stop_reason:"candidate_limit",coverage:{retained_candidates:hasCandidate?1:0,unique_completed_states:hasCandidate?1:0,
        candidate_coverage_complete:true,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false}}});
    if(path.includes("/candidates?"))return reply({run_id:run.run_id,candidates:hasCandidate?[retained]:[],offset:0,total:hasCandidate?1:0});
    if(path.endsWith("/candidates/selected-slot"))return reply({run_id:run.run_id,candidate:retained,destination_slot_id:2,
      actions:[{...action,action_type:"acquisition",team_id:2,acquired_player_id:401,dropped_player_id:201,
        conditional:disposition==="conditional"}],required_assumptions:["waiver_priority_model"],structural_intermediate_only:false});
    if(path.endsWith("/states/state"))return reply({run_id:run.run_id,completed_state_sha256:"state",
      candidate_ids:["selected-slot"],evaluated_paths:25,all_team_impacts:savedImpact});
    return reply(path.includes("/snapshots/")?live:run);
  });
  render(<SavedTransactionEvidence runId={run.run_id} active={live} back={()=>{}}/>);
  const summary=within(await screen.findByRole("region",{name:"Decision summary"}));
  expect(summary.getByText("Exact checked acquisition")).toBeVisible();
  expect(summary.getByText("Available Receiver")).toBeVisible();
  expect(summary.getByText("Harbor Receiver")).toBeVisible();
  expect(summary.getByText(/does not establish a preferred move/)).toBeVisible();
  if(hasCandidate){
    expect(await summary.findByRole("table",{name:/modeled season impact/i})).toBeVisible();
    expect(summary.getByText(/Selected destination precision: Target unmet/)).toBeVisible();
    expect(summary.getByText(/Latest-source freshness has not been checked/)).toBeVisible();
    if(disposition==="conditional")expect(summary.getByText(/impact assumes a successful claim/)).toBeVisible();
    else expect(summary.queryByText(/impact assumes a successful claim/)).not.toBeInTheDocument();
  }else{
    expect(await summary.findByText(/No retained candidate is available for this selection/)).toBeVisible();
    expect(summary.queryByRole("table")).not.toBeInTheDocument();
  }
  expect(fetch.mock.calls.every(([,init])=>!init?.method || init.method==="GET")).toBe(true);
});

test("saved trade reopens the exact exchange, both effects and separate roster completion",async()=>{
  const run={...activeRun,run_type:"manual_scenario",snapshot_id:live.snapshot_id,status:"completed",result_available:true};
  const result={api_schema_version:"1.0",scenario_id:"trade",scenario_sha256:"trade-digest",
    provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256,model_id:"Normal",requested_path_count:30},
    matched_path_count:25,affected_team_ids:[1,2],forced_drop_player_ids:[102],automatic_addition_player_ids:[401],
    teams:savedImpact,lineup_explanations:[{team_id:1,changed_scoring_weeks:[9],weeks:[]}],assumptions:[]};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const path=String(input);
    if(path.endsWith("/freshness"))return Promise.resolve(new Response("{}",{status:503}));
    if(path.endsWith("/result"))return reply({api_schema_version:"1.0",run,result,proposed_scenario:{
      scenario_id:"trade",changes:[],effective_trades:[{selected_week:9,transfers}],protected_players:[],
    }});
    return reply(path.includes("/snapshots/")?live:run);
  });
  const user=userEvent.setup();
  const view=render(<SavedTransactionEvidence runId={run.run_id} active={refreshed} back={()=>{}}/>);
  let summary=within(await screen.findByRole("region",{name:"Decision summary"}));
  expect(screen.getByText(/Different from the active saved snapshot/)).toBeVisible();
  expect(within(summary.getByRole("list",{name:"Manager-selected transfers"})).getByText(/Harbor Receiver/)).toBeVisible();
  expect(summary.getByText("Forced drops")).toBeVisible();
  expect(summary.getByText("Automatic additions")).toBeVisible();
  expect(summary.getAllByRole("table",{name:/modeled season impact/i})).toHaveLength(2);
  expect(summary.getByText(/Changes in weeks 9/)).toBeVisible();
  expect(summary.getByText(/25 of 30 requested paths matched/)).toBeVisible();
  expect(summary.getByText(/Achieved manual-trade precision: unverified/)).toBeVisible();
  expect(fetch.mock.calls.some(([url])=>String(url).endsWith("/freshness"))).toBe(false);
  await user.click(summary.getByRole("button",{name:"Check saved result freshness"}));
  expect(await summary.findByText(/Freshness could not be verified/)).toBeVisible();
  view.unmount();
  render(<SavedTransactionEvidence runId={run.run_id} active={live} back={()=>{}}/>);
  summary=within(await screen.findByRole("region",{name:"Decision summary"}));
  expect(summary.getAllByRole("table",{name:/modeled season impact/i})).toHaveLength(2);
  expect(fetch.mock.calls.every(([,init])=>!init?.method || init.method==="GET")).toBe(true);
});

test.each(["expired","failed","mismatched"] as const)("saved result withholds details for %s evidence",async status=>{
  const run={...activeRun,run_type:"manual_scenario",snapshot_id:live.snapshot_id,status:"completed",result_available:true};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const path=String(input);
    if(path.endsWith("/result"))return reply({api_schema_version:"1.0",run:{...run,request_sha256:"different"},result:{api_schema_version:"1.0"}});
    if(path.includes("/snapshots/"))return reply(live);
    if(status==="expired")return Promise.resolve(new Response(JSON.stringify({error:{code:"run_expired",message:"Saved evidence expired."}}),{status:410}));
    return reply(status==="failed"?{...run,status:"failed",result_available:false,error_message:"Saved analysis failed."}:run);
  });
  render(<SavedTransactionEvidence runId={run.run_id} back={()=>{}}/>);
  const expected={expired:/Saved evidence expired/,failed:/Saved analysis failed/,mismatched:/Saved scenario request or build mismatch/};
  expect(await screen.findByText(expected[status])).toBeVisible();
  expect(screen.queryByRole("region",{name:"Decision summary"})).not.toBeInTheDocument();
  expect(fetch.mock.calls.every(([,init])=>!init?.method || init.method==="GET")).toBe(true);
});

test.each(["trade-only","mixed","legacy"])("reopens an exact %s search without promoting its first candidate",async scope=>{
  const run={...activeRun,run_id:"saved-"+scope,snapshot_id:live.snapshot_id,run_type:"action_search",
    status:"completed",result_available:true,action_search_context:scope==="legacy"?null:{
      requesting_team_id:1,includes_acquisitions:scope==="mixed",
    }};
  const first={candidate_id:"first-sorted",ordering:scope==="mixed"?"standalone_acquisition":"standalone_trade",
    completed_state_sha256:"saved-state",evaluated_paths:12,precision_reached:false,
    acquisition_condition:scope==="mixed"?"conditional_waiver":"not_applicable",
    requester_championship_difference_probability_points:.03,caveats:[],transaction_authorization:"transaction_authorized"};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const path=String(input);
    if(path.endsWith("/runs/"+run.run_id))return reply(run);
    if(path.endsWith("/runs/"+run.run_id+"/result"))return reply({api_schema_version:"1.0",run,result:{
      api_schema_version:"1.0",provenance:{snapshot_id:live.snapshot_id,canonical_sha256:live.canonical_sha256},
      stop_reason:"candidate_limit",coverage:{retained_candidates:1,unique_completed_states:1,
        candidate_coverage_complete:false,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false},
    }});
    if(path.includes("/runs/"+run.run_id+"/candidates?"))return reply({run_id:run.run_id,candidates:[first],offset:0,total:1});
    if(path.endsWith("/runs/"+run.run_id+"/candidates/"+first.candidate_id))return reply({
      run_id:run.run_id,candidate:first,actions:scope==="mixed"?
        [{...action,action_type:"acquisition",acquired_player_id:401,dropped_player_id:201,conditional:true}]:[action],
      required_assumptions:[],structural_intermediate_only:false,
    });
    if(path.endsWith("/runs/"+run.run_id+"/states/saved-state"))return reply({
      run_id:run.run_id,completed_state_sha256:"saved-state",candidate_ids:[first.candidate_id],
      evaluated_paths:12,all_team_impacts:[],
    });
    if(path.endsWith("/snapshots/"+live.snapshot_id))return reply(live);
    throw new Error("Unexpected saved-analysis request: "+path);
  });
  const props={runId:run.run_id,active:live,back:()=>{}},user=userEvent.setup();
  const view=render(<SavedTransactionEvidence {...props}/>);
  const summary=within(await screen.findByRole("region",{name:"Saved search summary"}));
  expect(summary.getByText("Ranking unresolved",{exact:true})).toBeVisible();
  expect(summary.getByText(/do not establish a best action/)).toBeVisible();
  expect(screen.queryByRole("region",{name:"Decision summary"})).not.toBeInTheDocument();
  await user.click(screen.getByText("Advanced search and candidate details"));
  const entry=await screen.findByRole("button",{name:/requester championship probability points/});
  expect(fetch.mock.calls.some(([url])=>String(url).endsWith("/candidates/"+first.candidate_id))).toBe(false);
  await user.click(entry);
  expect(await screen.findByText("Selected path",{exact:true})).toBeVisible();
  const detailRoute="/runs/"+run.run_id+"/candidates/"+first.candidate_id;
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith(detailRoute))).toHaveLength(1);
  view.unmount();
  render(<SavedTransactionEvidence {...props}/>);
  expect(await screen.findByRole("region",{name:"Saved search summary"})).toBeVisible();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/runs/"+run.run_id+"/result"))).toHaveLength(2);
  expect(fetch.mock.calls.every(([,init])=>!init?.method || init.method==="GET")).toBe(true);
});

test("outlook is explicit, preserves separate horizons, and stages the exact add/drop",async()=>{
  const eligible={...live,live_scoring:undefined};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation((input)=>{
    const path=String(input);
    if(path.endsWith("/acquisition-outlook"))return reply({
      snapshot_id:eligible.snapshot_id,canonical_sha256:eligible.canonical_sha256,requesting_team_id:2,
      matchup_id:4,opponent_team_id:1,final_scoring_week:12,pool_players:4,
      lineup:{snapshot_id:eligible.snapshot_id,canonical_sha256:eligible.canonical_sha256,team_id:2,
        scoring_week:eligible.first_simulation_week,saved_projected_points:30,optimized_projected_points:35,
        projected_starters:[{player_id:201,lineup_slot_id:2,projected_points:35}]},
      scope_destinations:13,attempted:12,evaluated:2,evaluated_rest_of_season:1,rejected:9,stop_reason:"attempt_limit",
      unevaluated_current_week:1,unevaluated_rest_of_season:2,
      unresolved_current_week:0,unresolved_rest_of_season:1,current_week:[],blocked:[],unranked:[],
      rest_of_season:[{candidate_id:"future",acquired_player_id:401,dropped_player_id:201,destination_slot_id:2,
        disposition:"conditional_waiver",reason:null,assumptions:[],current_week_delta:0,rest_of_season_delta:4}],
    });
    if(path.endsWith("/acquisition-check"))return reply(checkedMove(eligible,"conditional_waiver"));
    throw new Error("Unexpected request "+path);
  });
  const user=userEvent.setup();
  const onPlan=vi.fn();
  render(<AcquisitionWorkspace snapshot={eligible} team={2} openResult={vi.fn()} onPlan={onPlan}/>);
  expect(fetch).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button",{name:"Find acquisition options"}));
  expect(await screen.findByText(/A global ranking is unresolved/)).toBeVisible();
  expect(screen.getByText(/Optimal legal lineup: 35.00/)).toBeVisible();
  await user.click(screen.getByText("Remaining-season roster value",{selector:"summary"}));
  expect(screen.getByText(/Conditional on winning the waiver claim/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Add acquisition to plan"}));
  expect(onPlan).toHaveBeenCalledWith({kind:"waiver",player_id:401,drop_id:201,slot_id:2});
  await user.click(screen.getByRole("button",{name:"Stage Available Receiver and drop Harbor Receiver"}));
  expect(screen.getByLabelText("Player to drop")).toHaveValue("201");
  expect(fetch).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button",{name:"Check this move"}));
  expect(await screen.findByText(/Legal if claim succeeds/)).toBeVisible();
  const payload=JSON.parse(String(fetch.mock.calls[1][1]?.body));
  expect(payload.analysis.candidate_search).toMatchObject({
    requesting_team_id:2,exact_standalone_acquisition:true,acquisition_player_ids:[401],eligible_drop_player_ids:[201],
  });
  expect(fetch.mock.calls.filter(([url])=>String(url).includes("/runs/"))).toHaveLength(0);
});

test("discovers both-team trade impacts, stages exact transfers and reopens one explicitly submitted run",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const detail={...live,first_simulation_week:9};
  const run={...activeRun,run_id:"discovered-trade",run_type:"manual_scenario",snapshot_id:detail.snapshot_id,
    status:"completed",result_available:true};
  const option={candidate_id:"bounded-1",counterparty_team_id:2,outgoing_player_ids:[101],incoming_player_ids:[201],
    eligibility:"later_eligible",effective_week:10,analysis_compatible:true,eligibility_detail:"Verified placement.",
    completion:[],assumptions:["counterparty_acceptance_not_modeled"],
    impacts:[{team_id:1,current_week_delta:6,rest_of_season_delta:9},{team_id:2,current_week_delta:2,rest_of_season_delta:-3}],
    current_week_outlook:"mutual_gain",rest_of_season_outlook:"one_sided",conflicting_horizons:true};
  let intent:{scenario_id:string}|undefined;
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/"+detail.snapshot_id))return reply(detail);
    if(path.endsWith("/analyses/trade-discovery"))return reply({
      snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,requesting_team_id:1,
      scoring_week:9,combinations:20,attempted:6,structurally_rejected:2,current_week_scored:4,
      rest_of_season_assessed:1,rest_of_season_scored:1,stop_reason:"time_limit",
      current_week:[{...option,eligibility:"verified_eligible",effective_week:9}],rest_of_season:[option],
      unresolved:[{...option,eligibility:"structural_hypothetical",analysis_compatible:false,
        completion:[{team_id:2,player_id:401,action:"add"}]}],rejection_examples:[],
    });
    if(path.endsWith("/runs/manual-scenario")){
      intent=JSON.parse(String(init?.body)).scenario;
      return reply(run);
    }
    if(path.endsWith("/runs/"+run.run_id))return reply(run);
    if(path.endsWith("/runs/"+run.run_id+"/result"))return reply({
      api_schema_version:"1.0",run,proposed_scenario:intent,
      result:{api_schema_version:"1.0",scenario_id:intent?.scenario_id,scenario_sha256:"exact-discovered-trade",
        provenance:{snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,model_id:"Normal",requested_path_count:100},
        matched_path_count:100,affected_team_ids:[1,2],forced_drop_player_ids:[],automatic_addition_player_ids:[],
        teams:savedImpact,lineup_explanations:[],assumptions:[]},
    });
    return fallback(input,init);
  });
  const writes=()=>fetch.mock.calls.filter(([url,init])=>String(url).includes("/runs") && init?.method==="POST");
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup();
  const app=render(<App/>);
  const discover=within(await screen.findByRole("region",{name:"Trade discovery"}));
  expect(fetch.mock.calls.some(([url])=>String(url).endsWith("/trade-discovery"))).toBe(false);
  await user.selectOptions(discover.getByLabelText("Trade partner"),"2");
  await user.selectOptions(discover.getByLabelText("Target player"),"201");
  await user.click(discover.getByRole("checkbox",{name:/Include two-player/}));
  await user.click(discover.getByRole("button",{name:"Discover exchanges"}));
  await discover.findByText(/Both teams improve/);
  await user.selectOptions(discover.getByLabelText("Sort by"),"unresolved");
  expect(discover.getByText(/Modeled roster completion/)).toHaveTextContent(/adds Available Receiver/);
  expect(discover.queryByRole("button",{name:"Stage exchange in Trade Lab"})).not.toBeInTheDocument();
  await user.selectOptions(discover.getByLabelText("Sort by"),"rest_of_season");
  expect(discover.getByText(/Both teams improve/)).toHaveTextContent(/One team improves at the other's expense/);
  expect(discover.getByText(/Rankings cover the scored subset/)).toBeVisible();
  expect(discover.getByText(/Eligible at a later boundary/)).toHaveTextContent(/Week 10/);
  expect(JSON.parse(String(fetch.mock.calls.find(([url])=>String(url).endsWith("/trade-discovery"))?.[1]?.body)))
    .toMatchObject({counterparty_team_id:2,target_player_id:201,include_multi_player:true,canonical_sha256:detail.canonical_sha256});
  await user.click(discover.getByRole("button",{name:"Stage exchange in Trade Lab"}));
  expect(writes()).toHaveLength(0);
  await user.click(screen.getByRole("button",{name:"Explore probabilities"}));
  await waitFor(()=>expect(writes()).toHaveLength(1));
  expect(intent).toMatchObject({effective_trades:[{selected_week:10,transfers}]});
  app.unmount();
  window.history.replaceState(null,"","/transactions/evidence/"+run.run_id);
  render(<App/>);
  expect(await screen.findByRole("region",{name:"Decision summary"})).toBeVisible();
  expect(writes()).toHaveLength(1);
});

test("stages a discovery trade in the editable plan and sends only the explicit reordered check",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const detail={...live,first_simulation_week:9};
  const option={candidate_id:"plan-trade",counterparty_team_id:2,outgoing_player_ids:[101],incoming_player_ids:[201],
    eligibility:"verified_eligible",effective_week:9,analysis_compatible:true,eligibility_detail:"Verified placement.",
    completion:[],assumptions:[],impacts:[],current_week_outlook:"mutual_gain",
    rest_of_season_outlook:"one_sided",conflicting_horizons:true};
  let checked:unknown;
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/"+detail.snapshot_id))return reply(detail);
    if(path.endsWith("/trade-discovery"))return reply({
      snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,requesting_team_id:1,
      scoring_week:9,combinations:1,attempted:1,structurally_rejected:0,current_week_scored:1,
      rest_of_season_assessed:1,rest_of_season_scored:1,stop_reason:"complete",
      current_week:[option],rest_of_season:[option],unresolved:[],rejection_examples:[],
    });
    if(path.endsWith("/transaction-plan")){
      checked=JSON.parse(String(init?.body));
      return reply({snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,
        requesting_team_id:1,week:9,ordinary_capacity:4,reserve_slot_ids:[],complete:false,initial_roster:[],
        steps:[{index:0,status:"blocked",reason:"The first drop is not owned.",roster:[]}],
        impacts:[],claim_failure_cases:[],recommendations:null});
    }
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Discover exchanges"}));
  await user.click(await screen.findByRole("button",{name:"Add exchange to plan"}));
  const plan=within(await screen.findByRole("region",{name:"Ordered transaction plan"}));
  expect(plan.getByText("Staged for week 9.")).toBeVisible();
  expect(checked).toBeUndefined();
  await user.click(plan.getByRole("button",{name:"Add plan action"}));
  const second=within(plan.getByRole("group",{name:"Action 2"}));
  await user.selectOptions(second.getByLabelText("Action type"),"drop");
  await user.selectOptions(second.getByLabelText("Player"),"201");
  await user.click(second.getByRole("button",{name:"Move action 2 earlier"}));
  await user.click(plan.getByRole("button",{name:"Check ordered plan"}));
  expect(await plan.findByText("The first drop is not owned.")).toBeVisible();
  expect(checked).toMatchObject({actions:[
    {kind:"drop",player_id:201},
    {kind:"trade",partner_id:2,outgoing:[101],incoming:[201],effective_week:9},
  ]});
  await user.click(plan.getByRole("button",{name:"Remove action 1"}));
  expect(plan.queryByText("The first drop is not owned.")).not.toBeInTheDocument();
  expect(fetch.mock.calls.filter(([url,init])=>String(url).includes("/runs") && init?.method==="POST")).toEqual([]);
});

test("submits only the selected exact mixed branch and passively reopens its retained evidence",async()=>{
  const fetch=mockServer(),fallback=fetch.getMockImplementation()!;
  const detail={...live,first_simulation_week:9};
  const option={candidate_id:"mixed-plan-trade",counterparty_team_id:2,outgoing_player_ids:[101],incoming_player_ids:[201],
    eligibility:"verified_eligible",effective_week:9,analysis_compatible:true,eligibility_detail:"Verified placement.",
    completion:[],assumptions:[],impacts:[],current_week_outlook:"mutual_gain",
    rest_of_season_outlook:"one_sided",conflicting_horizons:true};
  const run={...activeRun,run_id:"mixed-plan-run",run_type:"manual_scenario",snapshot_id:detail.snapshot_id,
    status:"completed",result_available:true};
  const failedHash="f".repeat(64), successHash="a".repeat(64), stateHash="1".repeat(64);
  let intent:import("./types/api").ManualScenarioRequest|undefined;
  fetch.mockImplementation((input,init)=>{
    const path=String(input);
    if(path.endsWith("/"+detail.snapshot_id))return reply(detail);
    if(path.endsWith("/trade-discovery"))return reply({
      snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,requesting_team_id:1,
      scoring_week:9,combinations:1,attempted:1,structurally_rejected:0,current_week_scored:1,
      rest_of_season_assessed:1,rest_of_season_scored:1,stop_reason:"complete",
      current_week:[option],rest_of_season:[option],unresolved:[],rejection_examples:[],
    });
    if(path.endsWith("/transaction-plan")){
      const steps=[{index:0,status:"applied",reason:null,roster:[],state_sha256:stateHash},
        {index:1,status:"conditional",reason:null,roster:[],state_sha256:stateHash}];
      return reply({snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,
        requesting_team_id:1,week:9,ordinary_capacity:4,reserve_slot_ids:[],complete:true,initial_roster:[],
        steps,impacts:[],analysis_sha256:successHash,analysis_build:run.build,
        claim_failure_cases:[{index:1,steps,analysis_sha256:failedHash}],recommendations:null});
    }
    if(path.endsWith("/runs/manual-scenario")){intent=JSON.parse(String(init?.body));return reply(run)}
    if(path.endsWith("/runs/"+run.run_id))return reply(run);
    if(path.endsWith("/runs/"+run.run_id+"/result"))return reply({api_schema_version:"1.0",run,
      result:{api_schema_version:"1.0",scenario_id:failedHash,scenario_sha256:failedHash,
        provenance:{snapshot_id:detail.snapshot_id,canonical_sha256:detail.canonical_sha256,model_id:"Normal",requested_path_count:32},
        matched_path_count:32,affected_team_ids:[1,2],forced_drop_player_ids:[],automatic_addition_player_ids:[],
        teams:savedImpact,lineup_explanations:[],assumptions:[],mixed_plan:intent?.mixed_plan,
        mixed_plan_state_sha256:[stateHash,stateHash],mixed_plan_impacts:[{team_id:1,current_week_delta:1.25,remaining_season_delta:2.5}]}});
    return fallback(input,init);
  });
  const writes=()=>fetch.mock.calls.filter(([url,init])=>String(url).includes("/runs/")&&init?.method==="POST");
  window.history.replaceState(null,"","/transactions/discover");
  const user=userEvent.setup(),view=render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Discover exchanges"}));
  await user.click(await screen.findByRole("button",{name:"Add exchange to plan"}));
  const plan=within(await screen.findByRole("region",{name:"Ordered transaction plan"}));
  await user.click(plan.getByRole("button",{name:"Add plan action"}));
  const waiver=within(plan.getByRole("group",{name:"Action 2"}));
  await user.selectOptions(waiver.getByLabelText("Action type"),"waiver");
  await user.selectOptions(waiver.getByLabelText("Player"),"401");
  await user.click(plan.getByRole("button",{name:"Check ordered plan"}));
  await user.selectOptions(await plan.findByLabelText("Claim outcome"),"1");
  expect(plan.getByRole("button",{name:"Submit checked plan analysis"})).toBeDisabled();
  await user.click(plan.getByRole("button",{name:"Check ordered plan"}));
  await waitFor(()=>expect(plan.getByRole("button",{name:"Submit checked plan analysis"})).toBeEnabled());
  expect(writes()).toHaveLength(0);
  await user.click(plan.getByRole("button",{name:"Submit checked plan analysis"}));
  expect(await plan.findByRole("link",{name:"Open saved plan analysis"})).toHaveAttribute("href","/transactions/evidence/"+run.run_id);
  expect(intent?.mixed_plan).toMatchObject({checked_plan_sha256:failedHash,failed_claim_index:1,
    ordered_state_sha256:[stateHash,stateHash],plan:{actions:[{kind:"trade",effective_week:9},{kind:"waiver",player_id:401}]}});
  view.unmount();
  window.history.replaceState(null,"","/transactions/evidence/"+run.run_id);
  render(<App/>);
  expect(await screen.findByRole("list",{name:"Exact ordered plan"})).toHaveTextContent(/claim failed; linked drop skipped/);
  expect(screen.getByText(/Achieved mixed-plan precision: unverified/)).toBeVisible();
  expect(writes()).toHaveLength(1);
});

test("a postseason continuation block retains its own acquisition explanation",()=>{
  const detail="Prior playoff advancement has not been verified.";
  render(<AcquisitionWorkspace snapshot={{...snapshot,capabilities:[
    {capability:"season_simulation",status:"unsupported",source_id:null,detail},
  ]}} team={2} openResult={vi.fn()}/>);
  expect(screen.getByText(detail)).toBeVisible();
  expect(screen.queryByText(/requires a supported full-week start/)).not.toBeInTheDocument();
});
