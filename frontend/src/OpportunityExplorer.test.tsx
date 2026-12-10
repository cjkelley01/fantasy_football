import {act,render,screen,waitFor,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import {OpportunityExplorer} from "./OpportunityExplorer";
import {snapshot} from "./test/fixtures";
import type {BackgroundActionSearchResultSummary,BackgroundRunRecord,CandidateDetail,CandidateQueryPage,CompletedStateDetail} from "./types/api";

const run:BackgroundRunRecord={api_schema_version:"1.0",run_id:"search-run",run_type:"action_search",status:"completed",request_sha256:"a".repeat(64),snapshot_id:snapshot.snapshot_id,build:{package_version:"0.9.0",build_revision:"test",revision_status:"explicit"},created_at_utc:"2026-10-20T12:00:00Z",started_at_utc:"2026-10-20T12:00:01Z",finished_at_utc:"2026-10-20T12:10:00Z",expires_at_utc:"2027-10-20T12:00:00Z",stop_reason:"maximum_paths_reached",error_code:null,error_message:null,result_available:true};
const candidates=[{candidate_id:"candidate-positive",completed_state_sha256:"state-shared",ordering:"trade_then_acquisition" as const,transaction_authorization:"structural_hypothetical" as const,acquisition_condition:"conditional_waiver" as const,evaluated_paths:1000,requester_championship_difference_probability_points:.0425,statistically_competitive:true,precision_reached:false,caveats:["Counterparty acceptance is not modeled."]},{candidate_id:"candidate-negative",completed_state_sha256:"state-shared",ordering:"standalone_trade" as const,transaction_authorization:"transaction_authorized" as const,acquisition_condition:"not_applicable" as const,evaluated_paths:1000,requester_championship_difference_probability_points:-.015,statistically_competitive:false,precision_reached:true,caveats:[]},{candidate_id:"candidate-unevaluated",completed_state_sha256:"state-other",ordering:"standalone_acquisition" as const,transaction_authorization:"transaction_authorized" as const,acquisition_condition:"immediate_free_agent" as const,evaluated_paths:0,requester_championship_difference_probability_points:null,statistically_competitive:false,precision_reached:false,caveats:[]}];
const summary:BackgroundActionSearchResultSummary={api_schema_version:"1.0",run,result:{api_schema_version:"1.0",provenance:{snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,simulation_config_sha256:"b".repeat(64),engine_run_identity_sha256:"c".repeat(64),model_id:"provisional_normal",model_parameters:[],master_seed:7,first_path_index:0,requested_path_count:1000,effective_request_sha256:"d".repeat(64),application_run:{identity_schema_version:"application-run-identity-v1",analytical_equivalence_sha256:"e".repeat(64),application_execution_sha256:"f".repeat(64),presentation_query_sha256:"1".repeat(64),execution_nonce:"test",build:run.build}},search_run_sha256:"2".repeat(64),candidate_configuration_sha256:"3".repeat(64),stop_reason:"candidate_budget_reached",coverage:{generated_candidates:500,retained_candidates:350,unique_completed_states:220,returned_candidates:100,response_truncated:true,candidate_coverage_complete:false,evaluation_coverage_complete:false,statistical_precision_complete:false,ranking_resolved:false},candidates:[],wall_clock_overrun_seconds:0}};
const page:CandidateQueryPage={api_schema_version:"1.0",run_id:run.run_id,offset:0,limit:25,total:350,sort_key:"requester_improvement",sort_direction:"desc",candidates};
const detail:CandidateDetail={api_schema_version:"1.0",run_id:run.run_id,candidate:candidates[0],actions:[{action_index:0,action_type:"trade",team_id:1,counterparty_team_id:2,outgoing_player_ids:[101],incoming_player_ids:[202],acquired_player_id:null,dropped_player_id:null,source_candidate_id:"trade-1",conditional:false},{action_index:1,action_type:"acquisition",team_id:1,counterparty_team_id:null,outgoing_player_ids:[],incoming_player_ids:[],acquired_player_id:303,dropped_player_id:404,source_candidate_id:"acq-1",conditional:true}],required_assumptions:["Counterparty acceptance is outside the model."],structural_intermediate_only:true};
const metric=(baseline:number,scenario:number)=>({baseline_probability:baseline,scenario_probability:scenario,difference_probability_points:scenario-baseline,improved_paths:400,worsened_paths:200,unchanged_paths:400,interval_lower_probability_points:scenario-baseline-.01,interval_upper_probability_points:scenario-baseline+.01});
const state:CompletedStateDetail={api_schema_version:"1.0",run_id:run.run_id,completed_state_sha256:"state-shared",candidate_ids:["candidate-negative","candidate-positive"],evaluated_paths:1000,requester_championship_difference_probability_points:.0425,all_team_impacts:snapshot.teams.map((team,index)=>({team_id:team.team_id,championship:metric(.2+index*.05,.2425+index*.04),playoff_qualification:metric(.4,.41),final_placements:[]}))};
function json(body:unknown){return Promise.resolve(new Response(JSON.stringify(body),{headers:{"Content-Type":"application/json"}}))}
function mock(){return vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.endsWith("/result"))return json(summary);if(url.includes("/candidates/candidate-positive"))return json(detail);if(url.includes("/states/state-shared"))return json(state);if(url.includes("/candidates?"))return json(page);throw new Error(url)})}
afterEach(()=>vi.restoreAllMocks());
test("changing the comparison while evidence is pending discards the removed option", async()=>{
  const [first,removed,replacement]=["first","removed","replacement"].map(id=>({
    ...candidates[2],candidate_id:id,completed_state_sha256:`${id}-state`,
  }));
  const pending=deferred<Response>();
  let removedSignal:AbortSignal | null | undefined;
  vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{
    const url=String(input);
    if(url.endsWith("/result"))return json(summary);
    if(url.includes("/candidates?"))return json({...page,candidates:[first,removed,replacement]});
    if(url.endsWith("/candidates/removed")){
      removedSignal=init?.signal;
      return pending.promise;
    }
    const candidate=url.endsWith("/candidates/first")?first:replacement;
    return json({...detail,candidate,actions:[{...detail.actions[1],conditional:false,
      acquired_player_id:candidate===first?301:303}]});
  });
  const user=userEvent.setup();
  render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);
  const adds=await screen.findAllByRole("button",{name:"Add to comparison"});
  expect(adds[1]).toHaveAccessibleDescription(/removed/);
  await user.click(adds[0]);
  await user.click(adds[1]);
  await waitFor(()=>expect(removedSignal).toBeDefined());
  await user.click(screen.getByRole("button",{name:"Remove from comparison",description:"Standalone Acquisition / removed"}));
  await user.click(adds[2]);
  const comparison=within(await screen.findByRole("region",{name:"Standalone acquisition comparison"}));
  expect(await comparison.findByText("Add Player 303")).toBeVisible();
  await act(async()=>pending.resolve(await json({...detail,candidate:removed,
    actions:[{...detail.actions[1],acquired_player_id:302}]})));
  expect(removedSignal?.aborted).toBe(true);
  expect(comparison.getByText("Add Player 303")).toBeVisible();
  expect(comparison.queryByText("Add Player 302")).not.toBeInTheDocument();
});

test.each([true,false])("compares two retained acquisitions with shared evidence: %s", async shared=>{
  const first={...candidates[2],candidate_id:"waiver",completed_state_sha256:"waiver-state",
    acquisition_condition:"conditional_waiver" as const,evaluated_paths:1000};
  const second={...first,candidate_id:"alternate",completed_state_sha256:shared?"waiver-state":"alternate-state",
    acquisition_condition:shared?"conditional_waiver" as const:"immediate_free_agent" as const};
  const action={...detail.actions[1],dropped_player_id:101};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const url=String(input);
    if(url.endsWith("/result"))return json(summary);
    if(url.includes("/candidates?"))return json({...page,candidates:[first,second]});
    if(url.endsWith("/candidates/waiver"))return json({...detail,candidate:first,actions:[action]});
    if(url.endsWith("/candidates/alternate"))return json({...detail,candidate:second,
      actions:[shared?action:{...action,team_id:2,acquired_player_id:505,dropped_player_id:null,conditional:false}]});
    if(url.endsWith("/states/waiver-state"))return json({...state,completed_state_sha256:"waiver-state",
      candidate_ids:shared?[first.candidate_id,second.candidate_id]:[first.candidate_id]});
    if(url.endsWith("/states/alternate-state"))return json({...state,run_id:"different-run",
      completed_state_sha256:"alternate-state",candidate_ids:[second.candidate_id]});
    throw new Error(url);
  });
  const user=userEvent.setup();
  render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);
  await screen.findByRole("table",{name:"Modeled season impact for North Harbor"});
  const adds=screen.getAllByRole("button",{name:"Add to comparison"});
  const before=fetch.mock.calls.length;
  await user.click(adds[0]);
  await user.click(adds[1]);
  const comparison=within(await screen.findByRole("region",{name:"Standalone acquisition comparison"}));
  const option1=within(comparison.getByRole("region",{name:"Option 1"}));
  const option2=within(comparison.getByRole("region",{name:"Option 2"}));
  expect(await option1.findByText("Drop Sanitized Player")).toBeVisible();
  expect(option1.getByText(/assumes the claim succeeds/)).toBeVisible();
  expect(option1.getByRole("row",{name:/Championship.*\+4\.25.*\+3\.25 to \+5\.25/})).toBeVisible();
  if(shared){
    expect(comparison.getByText(/same completed state and share its evaluation/)).toBeVisible();
    expect(await option2.findByRole("table",{name:"Modeled season impact for North Harbor"})).toBeVisible();
    expect(fetch.mock.calls.slice(before).filter(([url])=>String(url).endsWith("/states/waiver-state"))).toHaveLength(1);
  }else{
    expect(await option2.findByText("Add Player 505")).toBeVisible();
    expect(option2.getByText("No drop in this path")).toBeVisible();
    expect(option2.getByRole("heading",{name:"Free-agent move for Sunday Union"})).toBeVisible();
    expect(option2.getByText("Completed-state impact evidence is unavailable for this path.")).toBeVisible();
    expect(option2.queryByRole("table")).not.toBeInTheDocument();
  }
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});

test.each([
  {condition:"conditional_waiver", evaluated:true, missing:false, drop:101},
  {condition:"immediate_free_agent", evaluated:false, missing:false, drop:null},
  {condition:"conditional_waiver", evaluated:true, missing:true, drop:101},
] as const)("shows the action and supported impact for $condition (missing evidence: $missing)", async ({condition,evaluated,missing,drop})=>{
  const candidate={...candidates[2],acquisition_condition:condition,evaluated_paths:evaluated?1000:0};
  const action={...detail.actions[1],team_id:2,dropped_player_id:drop,conditional:condition==="conditional_waiver"};
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const url=String(input);
    if(url.endsWith("/result"))return json(summary);
    if(url.includes("/candidates?"))return json({...page,candidates:[candidate]});
    if(url.endsWith(`/candidates/${candidate.candidate_id}`))return json({...detail,candidate,actions:[action]});
    if(url.endsWith("/states/state-other"))return json({...state,completed_state_sha256:"state-other",
      candidate_ids:[candidate.candidate_id],evaluated_paths:candidate.evaluated_paths,
      all_team_impacts:evaluated&&!missing?state.all_team_impacts:[]});
    throw new Error(url);
  });
  render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);
  const evidence=within(await screen.findByRole("region",{name:"Add/drop evidence"}));
  expect(evidence.getByText("Add Player 303")).toBeVisible();
  if(missing){
    expect(await evidence.findByText("Completed-state impact evidence is unavailable for this path.")).toBeVisible();
  }else if(evaluated){
    expect(evidence.getByRole("heading",{name:"Waiver claim for Sunday Union"})).toBeVisible();
    expect(evidence.getByText("Drop Sanitized Player")).toBeVisible();
    expect(evidence.getByText(/assumes the claim succeeds/)).toBeVisible();
    const table=within(await evidence.findByRole("table",{name:"Modeled season impact for Sunday Union"}));
    expect(table.getByRole("row",{name:/Championship.*25\.00%.*28\.25%.*\+3\.25.*\+2\.25 to \+4\.25/})).toBeVisible();
    expect(table.getByRole("row",{name:/Playoffs.*40\.00%.*41\.00%.*\+1\.00/})).toBeVisible();
  }else{
    expect(evidence.getByRole("heading",{name:"Free-agent move for Sunday Union"})).toBeVisible();
    expect(evidence.getByText("No drop in this path")).toBeVisible();
    expect(evidence.getByText("Season impact was not evaluated for this path.")).toBeVisible();
    expect(evidence.queryByRole("table")).not.toBeInTheDocument();
  }
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});
test.each(["partial_week_action_search_unsupported", "transaction_valuation_unresolved"])(
  "shows the actionable %s error without loading a ranking", errorCode=>{
  const fetch=vi.spyOn(globalThis,"fetch");
  const blocked={...run,status:"failed" as const,result_available:false,error_code:errorCode,error_message:"Saved evidence could not resolve this analysis."};
  render(<OpportunityExplorer snapshot={snapshot} runs={[blocked]}/>);
  expect(screen.getByRole("heading",{name:"Action search unsupported for this snapshot"})).toBeInTheDocument();
  expect(screen.getByText(blocked.error_message)).toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();
});
test("keeps precision and competitiveness separate from an unevaluated candidate",async()=>{
  mock();
  render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);
  const row=await screen.findByRole("button",{name:/Standalone Acquisition, requester impact unavailable/});
  expect(row).toHaveTextContent("Unevaluated");
  expect(row).toHaveTextContent("Precision not assessed");
  expect(row).not.toHaveTextContent("Excluded by the current rule");
});
test("discovers a retained search and pages server-ranked positive, negative, and unavailable impacts",async()=>{const fetch=mock();render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);expect(await screen.findByText("+4.25")).toBeInTheDocument();expect(screen.getByText("-1.50")).toBeInTheDocument();expect(screen.getAllByText("Unavailable").length).toBeGreaterThan(0);expect(screen.getByText("1–3 of 350")).toBeInTheDocument();expect(fetch.mock.calls.some(([url])=>String(url).includes("limit=25")&&String(url).includes("sort_key=requester_improvement"))).toBe(true)});
test("uses supported server filters and never labels a partial search resolved",async()=>{const user=userEvent.setup(),fetch=mock();render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);expect(await screen.findByText("Ranking unresolved")).toBeInTheDocument();await user.selectOptions(screen.getByLabelText("Action"),"standalone_trade");await waitFor(()=>expect(fetch.mock.calls.some(([url])=>String(url).includes("ordering=standalone_trade"))).toBe(true));expect(screen.getAllByText("Incomplete",{selector:"b"})).toHaveLength(4)});
test("keeps one evaluated state inspectable without claiming a comparative ranking",async()=>{const oneSummary={...summary,result:{...summary.result,coverage:{...summary.result.coverage,generated_candidates:1,retained_candidates:1,unique_completed_states:1,returned_candidates:1}}},onePage={...page,total:1,candidates:[candidates[0]]},oneState={...state,candidate_ids:[candidates[0].candidate_id]};vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.endsWith("/result"))return response(oneSummary);if(url.includes("/candidates?"))return response(onePage);if(url.includes("/candidates/"))return response(detail);if(url.includes("/states/"))return response(oneState);throw new Error(url)});render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);expect(await screen.findByText("Ranking unresolved")).toBeInTheDocument();expect(screen.getByText(/fewer than two unique states/)).toBeInTheDocument();expect(await screen.findByText("+4.25")).toBeInTheDocument();expect(await screen.findByLabelText("League-wide playoff probability change")).toBeInTheDocument()});
test("renders ordered actions, caveats, assumptions, and one shared-state evaluation",async()=>{mock();render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);expect(await screen.findByRole("heading",{name:"Trade Then Acquisition"})).toBeInTheDocument();const steps=screen.getAllByText(/Trade|Acquisition/,{selector:"strong"});expect(steps[0]).toHaveTextContent("Trade");expect(steps[1]).toHaveTextContent("Acquisition");expect(screen.getByText(/Structural intermediate/i)).toBeInTheDocument();expect(screen.getByText("Conditional")).toBeInTheDocument();expect(screen.getByText("Candidate caveats")).toBeInTheDocument();expect(screen.getByText("Counterparty acceptance is not modeled.")).toBeInTheDocument();expect(screen.getByText("Required assumptions")).toBeInTheDocument();expect(await screen.findByText(/2 ordered paths produce this state/)).toBeInTheDocument();expect(screen.getByLabelText("League-wide championship probability change")).toBeInTheDocument();expect(screen.getByLabelText("League-wide playoff probability change")).toBeInTheDocument()});
test("comparison preserves shared-state identity and probability-point units",async()=>{const user=userEvent.setup();mock();render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);await screen.findByText("+4.25");const buttons=screen.getAllByRole("button",{name:"Add to comparison"});await user.click(buttons[0]);await user.click(buttons[1]);expect(screen.getByText("2 paths · 1 unique completed states")).toBeInTheDocument();expect(screen.getByText(/Duplicate paths do not increase statistical confidence/)).toBeInTheDocument();expect(screen.getAllByText("+4.25 pp").length).toBeGreaterThan(0);expect(screen.getByRole("button",{name:/\+4.25 requester championship probability points/}).querySelector(".positive")).toHaveStyle({width:"2.125%"});expect(await screen.findByRole("group",{name:/North Harbor: 20.0% to 24.3%, \+4.25 probability points, interval \+3.25 to \+5.25/})).toBeVisible()});
test("active and empty search states remain read-only",()=>{const active={...run,status:"running" as const,result_available:false,finished_at_utc:null};const fetch=vi.spyOn(globalThis,"fetch");render(<OpportunityExplorer snapshot={snapshot} runs={[active]}/>);expect(screen.getByRole("heading",{name:"Action search in progress"})).toBeInTheDocument();expect(screen.getByText(/will not submit work/)).toBeInTheDocument();expect(fetch).not.toHaveBeenCalled()});
test("fourteen-team and substantial retained counts remain accessible",async()=>{mock();const large={...snapshot,teams:Array.from({length:14},(_,index)=>({...snapshot.teams[index%4],team_id:index+1,display_name:`Configured Team ${index+1}`}))};const {container}=render(<OpportunityExplorer snapshot={large} runs={[run]}/>);await screen.findByText("+4.25");expect(screen.getByText((_,node)=>node?.tagName==="SPAN"&&node.textContent?.includes("350 retained paths")===true)).toBeInTheDocument();expect((await axe.run(container)).violations).toEqual([])});

function deferred<T>(){let resolve!:(value:T)=>void,reject!:(reason:unknown)=>void;const promise=new Promise<T>((yes,no)=>{resolve=yes;reject=no});return {promise,resolve,reject}}
const secondRun:BackgroundRunRecord={...run,run_id:"search-run-2",created_at_utc:"2026-10-19T12:00:00Z",finished_at_utc:"2026-10-19T12:10:00Z"};
function context(runValue:BackgroundRunRecord,candidateId:string,impact:number){const candidate={...candidates[1],candidate_id:candidateId,completed_state_sha256:`state-${candidateId}`,requester_championship_difference_probability_points:impact};const summaryValue={...summary,run:runValue,result:{...summary.result,provenance:{...summary.result.provenance,snapshot_id:runValue.snapshot_id}}};const pageValue={...page,run_id:runValue.run_id,total:1,candidates:[candidate]};const detailValue={...detail,run_id:runValue.run_id,candidate,actions:[{...detail.actions[0],source_candidate_id:candidateId}]};const stateValue={...state,run_id:runValue.run_id,completed_state_sha256:candidate.completed_state_sha256,candidate_ids:[candidateId]};return {summaryValue,pageValue,detailValue,stateValue}}
function response(body:unknown){return Promise.resolve(new Response(JSON.stringify(body),{headers:{"Content-Type":"application/json"}}))}

test("switching completed searches resets filters, selection, detail, and comparison",async()=>{const user=userEvent.setup(),first=context(run,"first-path",.0425),second=context(secondRun,"second-path",.09);vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input),current=url.includes(secondRun.run_id)?second:first;if(url.endsWith("/result"))return response(current.summaryValue);if(url.includes("/candidates?"))return response(current.pageValue);if(url.includes("/candidates/"))return response(current.detailValue);if(url.includes("/states/"))return response(current.stateValue);throw new Error(url)});render(<OpportunityExplorer snapshot={snapshot} runs={[run,secondRun]}/>);await screen.findByText("+4.25");await user.selectOptions(screen.getByLabelText("Action"),"standalone_trade");await user.click(screen.getByRole("button",{name:"Add to comparison"}));expect(screen.getByText(/Local ordered-path comparison/)).toBeInTheDocument();await user.selectOptions(screen.getByLabelText("Completed action search"),secondRun.run_id);expect(await screen.findByText("+9.00")).toBeInTheDocument();expect(screen.getByLabelText("Action")).toHaveValue("");expect(screen.queryByText(/Local ordered-path comparison/)).not.toBeInTheDocument();expect(await screen.findByText("state-second-path")).toBeInTheDocument()});

test("snapshot changes isolate overlapping candidate identifiers and late summaries",async()=>{const oldSummary=deferred<Response>(),newSnapshot={...snapshot,snapshot_id:"snapshot-two",canonical_sha256:"9".repeat(64)},newRun={...run,run_id:"snapshot-two-run",snapshot_id:newSnapshot.snapshot_id},newContext=context(newRun,"candidate-positive",.07);newContext.summaryValue={...newContext.summaryValue,result:{...newContext.summaryValue.result,provenance:{...newContext.summaryValue.result.provenance,snapshot_id:newSnapshot.snapshot_id,canonical_sha256:newSnapshot.canonical_sha256}}};vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url===`/api/v1/runs/${run.run_id}/result`)return oldSummary.promise;if(url.endsWith(`/${newRun.run_id}/result`))return response(newContext.summaryValue);if(url.includes("/candidates?"))return response(newContext.pageValue);if(url.includes("/candidates/"))return response(newContext.detailValue);if(url.includes("/states/"))return response(newContext.stateValue);throw new Error(url)});const view=render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);view.rerender(<OpportunityExplorer snapshot={newSnapshot} runs={[newRun]}/>);expect(await screen.findByText("+7.00")).toBeInTheDocument();await act(async()=>oldSummary.resolve(new Response(JSON.stringify(summary),{headers:{"Content-Type":"application/json"}})));expect(screen.getByText("+7.00")).toBeInTheDocument();expect(screen.queryByText("+4.25")).not.toBeInTheDocument()});

test("rapid candidate selection ignores late detail and completed-state responses",async()=>{const user=userEvent.setup(),oldDetail=deferred<Response>(),oldState=deferred<Response>(),negativeDetail={...detail,candidate:candidates[1],actions:[{...detail.actions[0],source_candidate_id:"negative"}]},negativeState={...state,completed_state_sha256:candidates[1].completed_state_sha256};vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.endsWith("/result"))return response(summary);if(url.includes("/candidates?"))return response(page);if(url.includes("candidate-positive"))return oldDetail.promise;if(url.includes("candidate-negative"))return response(negativeDetail);if(url.includes("/states/")&&url.includes("state-shared")){return oldState.promise}throw new Error(url)});render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);await screen.findByText("+4.25");await user.click(screen.getByRole("button",{name:/Standalone Trade, -1.50/}));await screen.findByRole("heading",{name:"Standalone Trade"});await act(async()=>oldDetail.resolve(new Response(JSON.stringify(detail),{headers:{"Content-Type":"application/json"}})));await act(async()=>oldState.resolve(new Response(JSON.stringify(negativeState),{headers:{"Content-Type":"application/json"}})));expect(screen.getByRole("heading",{name:"Standalone Trade"})).toBeInTheDocument();expect(screen.queryByText("Counterparty acceptance is not modeled.")).not.toBeInTheDocument()});

test.each([
  ["page","Candidate discovery failed"],
  ["detail","Candidate detail failed"],
  ["state","Shared-state evaluation failed"],
] as const)("reports %s retrieval failure independently without perpetual loading",async(kind,title)=>{vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.endsWith("/result"))return response(summary);if(url.includes("/candidates?")&&kind==="page")return Promise.reject(new Error("page"));if(url.includes("/candidates?"))return response(page);if(url.includes("/candidates/")&&kind==="detail")return Promise.reject(new Error("detail"));if(url.includes("/candidates/"))return response(detail);if(url.includes("/states/")&&kind==="state")return Promise.reject(new Error("state"));if(url.includes("/states/"))return response(state);throw new Error(url)});render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);expect(await screen.findByText(title)).toBeInTheDocument();expect(screen.queryByText(/Loading (bounded candidate page|selected path|shared-state evaluation)/)).not.toBeInTheDocument()});

test("candidate page changes during detail loading cannot restore the prior selection",async()=>{const user=userEvent.setup(),pending=deferred<Response>(),nextCandidate={...candidates[1],candidate_id:"next-page-path",completed_state_sha256:"next-state"},nextPage={...page,offset:25,total:50,candidates:[nextCandidate]},nextDetail={...detail,candidate:nextCandidate},nextState={...state,completed_state_sha256:"next-state",candidate_ids:[nextCandidate.candidate_id]};vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.endsWith("/result"))return response(summary);if(url.includes("offset=25"))return response(nextPage);if(url.includes("/candidates?"))return response(page);if(url.includes("candidate-positive"))return pending.promise;if(url.includes(nextCandidate.candidate_id))return response(nextDetail);if(url.includes("next-state"))return response(nextState);throw new Error(url)});render(<OpportunityExplorer snapshot={snapshot} runs={[run]}/>);await screen.findByText("+4.25");await user.click(screen.getByRole("button",{name:"Next"}));expect(await screen.findByText((_,node)=>node?.tagName==="SMALL"&&node.textContent?.includes("next-page-path")===true)).toBeInTheDocument();await act(async()=>pending.resolve(new Response(JSON.stringify(detail),{headers:{"Content-Type":"application/json"}})));expect(await screen.findByRole("heading",{name:"Standalone Trade"})).toBeInTheDocument();expect(screen.queryByRole("heading",{name:"Trade Then Acquisition"})).not.toBeInTheDocument()});

test("finds bounded projected trades without starting a probability search", async () => {
  const user = userEvent.setup();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(await json({
    snapshot_id: snapshot.snapshot_id, canonical_sha256: snapshot.canonical_sha256,
    generated_candidates: 7, candidate_coverage_complete: false, evaluation_coverage_complete: false,
    truncation_reason: "Configured candidate limit reached.", baseline: null, evaluations: [],
    candidates: [{candidate_id: "locked", evaluation_index: null, timeline: [],
      explicit_changes: [{player_id: 101, from_team_id: 1, to_team_id: 2}],
      limitation: "No supported trade boundary.", caveats: []}],
  }));
  render(<OpportunityExplorer snapshot={snapshot} runs={[]}/>);
  await user.click(screen.getByRole("button", {name:"Find projected trades"}));
  expect(await screen.findByText(/Candidate coverage incomplete/)).toBeInTheDocument();
  await user.click(screen.getByText(snapshot.players.find(player=>player.player_id===101)?.display_name ?? "101", {selector:"summary"}));
  expect(screen.getByText("No supported trade boundary.")).toBeVisible();
  expect(fetch).toHaveBeenCalledTimes(1);
  const [route, request] = fetch.mock.calls[0];
  expect(String(route)).toBe("/api/v1/analyses/projected-opportunities");
  expect(JSON.parse(String(request?.body))).toMatchObject({
    canonical_sha256: snapshot.canonical_sha256, requesting_team_id: 1, counterparty_team_id: 2,
  });
});
