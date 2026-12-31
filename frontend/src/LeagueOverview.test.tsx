import {SavedChampionshipBracket} from "./SavedChampionshipBracket";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { CommandCenter, LeagueOverview, PlayoffRace, type ForecastRequest } from "./LeagueOverview";
import PostseasonWorkspace from "./PostseasonWorkspace";
import { SavedForecast, SavedForecastEvidence } from "./SavedForecast";
import type {ProjectedSeasonState} from "./useProjectedSeason";
import { api } from "./lib/api";
import { snapshot } from "./test/fixtures";
import type { BackgroundBaselineResultSummary, BackgroundRunRecord, JourneyStandingsPoint, ProbabilityValue } from "./types/api";

beforeEach(()=>{vi.spyOn(api,"recentLeagueResults").mockResolvedValue(null)});

const estimate=(probability:number|null):ProbabilityValue=>({successes:probability===null?0:Math.round(probability*1000),trials:1000,probability,precision_reached:probability!==null,interval:probability===null?null:{method:"wilson_bonferroni",interval_confidence_level:.95,simultaneous_family_confidence_level:.95,lower_probability:Math.max(0,probability-.03),upper_probability:Math.min(1,probability+.03),half_width_probability:.03}});
const run=(id:string,finished:string):BackgroundRunRecord=>({api_schema_version:"1.0",run_id:id,run_type:"baseline",status:"completed",request_sha256:"b".repeat(64),snapshot_id:snapshot.snapshot_id,build:{package_version:"0.9.0",build_revision:"test",revision_status:"explicit"},created_at_utc:finished,started_at_utc:finished,finished_at_utc:finished,expires_at_utc:"2027-01-01T00:00:00Z",stop_reason:"precision_reached",error_code:null,error_message:null,result_available:true});
const result=(record:BackgroundRunRecord,incomplete=false):BackgroundBaselineResultSummary=>({api_schema_version:"1.0",run:record,result:{api_schema_version:"1.0",provenance:{snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,simulation_config_sha256:"c".repeat(64),engine_run_identity_sha256:"d".repeat(64),model_id:"provisional_empirical_residual",model_parameters:[],master_seed:8128,first_path_index:0,requested_path_count:1000,effective_request_sha256:"e".repeat(64),application_run:{identity_schema_version:"application-run-identity-v1",analytical_equivalence_sha256:"1".repeat(64),application_execution_sha256:"2".repeat(64),presentation_query_sha256:"3".repeat(64),execution_nonce:"test-execution",build:record.build}},precision_config_sha256:"f".repeat(64),stopping_reason:incomplete?"maximum_paths_reached":"precision_reached",league_wide_precision_reached:!incomplete,requested_paths:1000,completed_paths:incomplete?900:1000,incomplete_paths:incomplete?100:0,candidate_coverage_complete:null,teams:snapshot.teams.map((team,index)=>({team_id:team.team_id,championship:estimate(index===2?null:[.42,.29,.18,.11][index]),playoff_qualification:estimate([.9,.76,.47,.22][index]),final_placements:snapshot.teams.map((_,place)=>({placement:place+1,estimate:estimate(place===index?.4:.2)}))})),incomplete_capabilities:incomplete?[["postseason",17]]:[],limitations:["Historical projection provenance remains provisional."]}});

afterEach(()=>vi.restoreAllMocks());

test("Playoff Race uses only the verified shared forecast for observed overflow", async () => {
  const overflow = {...snapshot,
    league_structure:{...snapshot.league_structure!,lineup_slot_capacities:[[20,1,"bench"]] as const},
    roster_assignments:[{team_id:1,player_id:1,lineup_slot_id:20},{team_id:1,player_id:2,lineup_slot_id:20}],
  };
  const record = {...run("verified-overflow","2026-10-21T12:00:00Z"), expires_at_utc:"2099-01-01T00:00:00Z"};
  const raw = result(record).result;
  const shared = vi.spyOn(api,"sharedForecast")
    .mockResolvedValueOnce({snapshot:overflow,run:record,
      result:{...raw,league_wide_precision_reached:false,stopping_reason:"maximum_paths_reached"}})
    .mockResolvedValueOnce(null);
  const rawRead = vi.spyOn(api,"runResult");
  const view = render(<CommandCenter layered snapshot={overflow} runs={[record]}/>);
  expect(await screen.findByText(/league-wide precision target was not reached/)).toBeVisible();
  view.rerender(<CommandCenter layered snapshot={overflow} runs={[record,{...record,run_id:"unverified"}]}/>);
  await waitFor(()=>expect(shared).toHaveBeenCalledTimes(2));
  expect(screen.queryByText(/league-wide precision target was not reached/)).not.toBeInTheDocument();
  expect(rawRead).not.toHaveBeenCalled();
});

test.each([false, true])("keeps an earlier saved forecast when the current snapshot lacks an eligible result (completed manual run: %s)", async (completedManual) => {
  const prior = {...snapshot, snapshot_id:"prior-snapshot", canonical_sha256:"1".repeat(64)};
  const record = {...run("prior-run","2026-10-20T12:00:00Z"), snapshot_id:prior.snapshot_id,
    expires_at_utc:"2099-01-01T00:00:00Z"};
  const raw = result(record);
  const payload = {...raw, result:{...raw.result, provenance:{...raw.result.provenance,
    snapshot_id:prior.snapshot_id, canonical_sha256:prior.canonical_sha256}}};
  vi.spyOn(api,"sharedForecast").mockResolvedValue({...payload, snapshot:prior});
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(
    completedManual ? run("ineligible-manual-run","2026-10-21T12:00:00Z") : null,
  );
  vi.spyOn(api,"run").mockResolvedValue(record);
  vi.spyOn(api,"snapshot").mockResolvedValue(prior);
  vi.spyOn(api,"runResult").mockResolvedValue(payload);
  const submit = vi.spyOn(api,"submitBaseline");
  const openRun = vi.fn();
  const view = render(<SavedForecast snapshot={snapshot} team={snapshot.teams[0]} openRun={openRun}/>);
  expect(await screen.findByText(/Earlier snapshot forecast/)).toBeInTheDocument();
  expect(screen.queryByText("Saved forecast ready for this snapshot")).not.toBeInTheDocument();
  expect(screen.queryByText("The latest baseline for this snapshot failed")).not.toBeInTheDocument();
  expect(screen.getByText(/Playoffs 90%.*Championship 42%/)).toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole("button",{name:"View saved forecast in Playoff Race"}));
  expect(openRun).toHaveBeenCalledWith("prior-run");
  view.rerender(<SavedForecastEvidence runId="prior-run"/>);
  await screen.findByRole("heading",{name:"Championship probability"});
  expect(api.snapshot).toHaveBeenCalledWith("prior-snapshot",expect.any(AbortSignal));
  expect(screen.getByRole("combobox",{name:"Completed run"})).toHaveValue("prior-run");
  expect(submit).not.toHaveBeenCalled();
});

test("updates a queued and running forecast on Home without hiding the earlier result", async () => {
  vi.useFakeTimers();
  const prior = {...snapshot, snapshot_id:"prior-snapshot", canonical_sha256:"1".repeat(64)};
  const current = {...run("current-run","2026-10-21T12:00:00Z"), expires_at_utc:"2099-01-01T00:00:00Z"};
  const older = {...current, run_id:"prior-run", snapshot_id:prior.snapshot_id};
  const olderResult = result(older).result;
  const check = vi.spyOn(api,"snapshotBaselineStatus")
    .mockResolvedValueOnce({...current,status:"queued",result_available:false})
    .mockResolvedValueOnce({...current,status:"running",result_available:false})
    .mockResolvedValue(current);
  const lookup = vi.spyOn(api,"sharedForecast")
    .mockResolvedValueOnce({run:older,snapshot:prior,result:{...olderResult,provenance:{
      ...olderResult.provenance,snapshot_id:prior.snapshot_id,canonical_sha256:prior.canonical_sha256,
    }}})
    .mockResolvedValue({...result(current),snapshot});
  const submit = vi.spyOn(api,"submitBaseline");
  try {
    const view = render(<SavedForecast snapshot={snapshot} team={snapshot.teams[0]} openRun={vi.fn()}/>);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(screen.getByText("Forecast queued for this snapshot")).toBeVisible();
    expect(screen.getByText(/Earlier snapshot forecast/)).toBeVisible();
    await act(async () => { await vi.advanceTimersByTimeAsync(4000); });
    expect(screen.getByText("Forecast running for this snapshot")).toBeVisible();
    expect(screen.getByText(/Earlier snapshot forecast/)).toBeVisible();
    await act(async () => { await vi.advanceTimersByTimeAsync(4000); });
    expect(screen.getByText("Saved forecast ready for this snapshot")).toBeVisible();
    expect(screen.queryByText(/Earlier snapshot forecast/)).not.toBeInTheDocument();
    expect(lookup).toHaveBeenCalledTimes(2);
    expect(submit).not.toHaveBeenCalled();
    view.unmount();
    await vi.advanceTimersByTimeAsync(8000);
    expect(check).toHaveBeenCalledTimes(3);
  } finally {
    vi.useRealTimers();
  }
});
test("selects the newest usable run and presents percentages, intervals, and exact placements",async()=>{const older=run("older","2026-10-20T12:00:00Z"),newer=run("newer","2026-10-21T12:00:00Z");vi.spyOn(globalThis,"fetch").mockImplementation(input=>Promise.resolve(new Response(JSON.stringify(result(String(input).includes("newer")?newer:older)),{headers:{"Content-Type":"application/json"}})));render(<PlayoffRace snapshot={snapshot} runs={[older,newer]}/>);expect(await screen.findByRole("heading",{name:"Championship probability"})).toBeInTheDocument();expect(screen.getByRole("combobox",{name:"Completed run"})).toHaveValue("newer");expect(screen.getAllByText("42%").length).toBeGreaterThan(0);expect(screen.getByText(/39%–45% simultaneous interval/)).toBeInTheDocument();expect(screen.getByText("Accessible exact placement table")).toBeInTheDocument();expect(screen.getAllByText("Unavailable").length).toBeGreaterThan(0)});
test("explicit run selection changes retained evidence without mixing runs",async()=>{const user=userEvent.setup(),older=run("older","2026-10-20T12:00:00Z"),newer=run("newer","2026-10-21T12:00:00Z");vi.spyOn(globalThis,"fetch").mockImplementation(input=>Promise.resolve(new Response(JSON.stringify(result(String(input).includes("newer")?newer:older)),{headers:{"Content-Type":"application/json"}})));render(<PlayoffRace snapshot={snapshot} runs={[older,newer]}/>);const select=await screen.findByRole("combobox",{name:"Completed run"});await user.selectOptions(select,"older");await waitFor(()=>expect(select).toHaveValue("older"));expect(screen.getByText("1,000 / 1,000")).toBeInTheDocument()});
test("reports incomplete coverage and rejects mismatched snapshot provenance",async()=>{const record=run("run-incomplete","2026-10-21T12:00:00Z");const bad={...result(record,true),result:{...result(record,true).result,provenance:{...result(record,true).result.provenance,canonical_sha256:"0".repeat(64)}}};vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response(JSON.stringify(bad),{headers:{"Content-Type":"application/json"}}));render(<PlayoffRace snapshot={snapshot} runs={[record]}/>);expect(await screen.findByRole("heading",{name:"Result unavailable"})).toBeInTheDocument();expect(screen.getByText(/canonical identity does not match/)).toBeInTheDocument();expect(screen.queryByRole("heading",{name:"Championship probability"})).not.toBeInTheDocument()});
test("shows incomplete capability semantics when retained paths are partial",async()=>{const record=run("run-partial","2026-10-21T12:00:00Z");vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response(JSON.stringify(result(record,true)),{headers:{"Content-Type":"application/json"}}));render(<PlayoffRace snapshot={snapshot} runs={[record]}/>);expect(await screen.findByText("Precision or coverage qualification")).toBeInTheDocument();expect(screen.getByText(/simulation paths were incomplete/)).toBeInTheDocument();expect(screen.getByText(/analytical capabilities were incomplete/)).toBeInTheDocument()});
test("reads only observed results when no completed baseline exists",async()=>{vi.mocked(api.recentLeagueResults).mockRestore();const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response("null"));render(<LeagueOverview snapshot={snapshot}/>);expect(screen.queryByRole("heading",{name:"Championship probability"})).not.toBeInTheDocument();await screen.findByText("No completed regular-season results are available for this snapshot.");expect(fetch).toHaveBeenCalledTimes(1);expect(fetch.mock.calls[0][0]).toMatch(/recent-results$/)});
test("renders a fourteen-team league from configuration without a size-specific branch",async()=>{const teams=Array.from({length:14},(_,index)=>({...snapshot.teams[index%snapshot.teams.length],team_id:index+1,display_name:`Configured Team ${index+1}`,standing:index+1,playoff_seed:index<6?index+1:null}));const large={...snapshot,snapshot_id:"snapshot-fourteen",canonical_sha256:"9".repeat(64),team_count:14,teams};const record={...run("run-fourteen","2026-10-22T12:00:00Z"),snapshot_id:large.snapshot_id};const payload={...result(record),result:{...result(record).result,provenance:{...result(record).result.provenance,snapshot_id:large.snapshot_id,canonical_sha256:large.canonical_sha256},teams:teams.map((team,index)=>({team_id:team.team_id,championship:estimate((14-index)/105),playoff_qualification:estimate((14-index)/14),final_placements:teams.map((_,place)=>({placement:place+1,estimate:estimate(place===index?.25:.75/13)}))}))}};vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response(JSON.stringify(payload),{headers:{"Content-Type":"application/json"}}));render(<PlayoffRace snapshot={large} runs={[record]}/>);expect(await screen.findByRole("heading",{name:"Championship probability"})).toBeInTheDocument();expect(screen.getAllByText("Configured Team 14").length).toBeGreaterThan(0);expect(screen.getAllByText("14th")).toHaveLength(2)});

test("qualifies completed execution when league and metric precision are not reached",async()=>{const record=run("precision-limited","2026-10-23T12:00:00Z"),base=result(record),limited={...base,result:{...base.result,league_wide_precision_reached:false,stopping_reason:"maximum_paths_reached",teams:base.result.teams.map((team,index)=>index===0?{...team,playoff_qualification:{...team.playoff_qualification,precision_reached:false,interval:null}}:team)}};vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response(JSON.stringify(limited),{headers:{"Content-Type":"application/json"}}));render(<PlayoffRace snapshot={snapshot} runs={[record]}/>);expect(await screen.findByText("Precision or coverage qualification")).toBeInTheDocument();expect(screen.getByText(/league-wide precision target was not reached/)).toBeInTheDocument();expect(screen.getAllByText("Interval unavailable").length).toBeGreaterThan(0);expect(screen.getAllByText(/Precision target not reached|Precision pending/).length).toBeGreaterThan(0);expect(screen.getByRole("button",{name:/North Harbor: playoff qualification 90%, interval unavailable, precision target not reached/})).toBeInTheDocument()});

test("snapshot change prevents a late result from appearing under another snapshot",async()=>{const first=run("slow-first","2026-10-23T12:00:00Z"),otherSnapshot={...snapshot,snapshot_id:"snapshot-other",canonical_sha256:"8".repeat(64),league_name:"Other League"},second={...run("fast-second","2026-10-24T12:00:00Z"),snapshot_id:otherSnapshot.snapshot_id};let resolveFirst:(response:Response)=>void=()=>{};const firstResponse=new Promise<Response>(resolve=>{resolveFirst=resolve});vi.spyOn(globalThis,"fetch").mockImplementation(input=>String(input).includes("slow-first")?firstResponse:Promise.resolve(new Response(JSON.stringify({...result(second),result:{...result(second).result,provenance:{...result(second).result.provenance,snapshot_id:otherSnapshot.snapshot_id,canonical_sha256:otherSnapshot.canonical_sha256}}}),{headers:{"Content-Type":"application/json"}})));const view=render(<PlayoffRace snapshot={snapshot} runs={[first]}/>);view.rerender(<PlayoffRace snapshot={otherSnapshot} runs={[second]}/>);expect(await screen.findByText("Other League / 2026")).toBeInTheDocument();expect(await screen.findByRole("heading",{name:"Championship probability"})).toBeInTheDocument();resolveFirst(new Response(JSON.stringify(result(first)),{headers:{"Content-Type":"application/json"}}));await waitFor(()=>expect(screen.getByText("Other League / 2026")).toBeInTheDocument());expect(screen.queryByText(/canonical identity does not match/)).not.toBeInTheDocument()});

test("rapid run selection ignores late resolution from cancelled requests",async()=>{const user=userEvent.setup(),oldest=run("oldest","2026-10-20T12:00:00Z"),middle=run("middle","2026-10-21T12:00:00Z"),newest=run("newest","2026-10-22T12:00:00Z");let resolveMiddle:(response:Response)=>void=()=>{};const middleResponse=new Promise<Response>(resolve=>{resolveMiddle=resolve});vi.spyOn(globalThis,"fetch").mockImplementation(input=>{const url=String(input);if(url.includes("middle"))return middleResponse;const record=url.includes("oldest")?oldest:newest;return Promise.resolve(new Response(JSON.stringify(result(record)),{headers:{"Content-Type":"application/json"}}))});render(<PlayoffRace snapshot={snapshot} runs={[oldest,middle,newest]}/>);const selector=await screen.findByRole("combobox",{name:"Completed run"});await user.selectOptions(selector,"middle");await user.selectOptions(selector,"oldest");await waitFor(()=>expect(selector).toHaveValue("oldest"));resolveMiddle(new Response(JSON.stringify(result(middle)),{headers:{"Content-Type":"application/json"}}));await waitFor(()=>expect(selector).toHaveValue("oldest"));expect(screen.queryByRole("heading",{name:"Result unavailable"})).not.toBeInTheDocument()});

test("precision and interval states have no detectable accessibility violations",async()=>{const record=run("accessible-limited","2026-10-25T12:00:00Z"),base=result(record),limited={...base,result:{...base.result,league_wide_precision_reached:false,teams:base.result.teams.map((team,index)=>index===0?{...team,playoff_qualification:{...team.playoff_qualification,interval:null,precision_reached:false}}:team)}};vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response(JSON.stringify(limited),{headers:{"Content-Type":"application/json"}}));const {container}=render(<PlayoffRace snapshot={snapshot} runs={[record]}/>);await screen.findByText("Precision or coverage qualification");expect((await axe.run(container)).violations).toEqual([])});

test("renders the shared projected season and offers optional Monte Carlo", async () => {
  const user = userEvent.setup();
  const openSimulation = vi.fn();
  const fetch = vi.spyOn(globalThis, "fetch");
  render(<LeagueOverview snapshot={snapshot} openSimulation={openSimulation} projection={{
    state: {status: "available", result: {
      snapshot_id: snapshot.snapshot_id, canonical_sha256: snapshot.canonical_sha256,
      status: "complete", champion_team_id: snapshot.teams[0].team_id, teams: [], weeks: [], postseason: [],
      transactions: [], observed_scores: [], assumptions: [], unresolved_capabilities: [], missing_projection_count: 0,
    }}, retry: vi.fn(),
  }}/>);
  expect(screen.getByText(`Champion in this projected season: ${snapshot.teams[0].display_name}`)).toBeInTheDocument();
  await user.click(screen.getByRole("button", {name: "Open Monte Carlo"}));
  expect(openSimulation).toHaveBeenCalledOnce();
  expect(fetch.mock.calls.some(([url]) => String(url).endsWith("/analyses/projected-baseline"))).toBe(false);
});

const projected: ProjectedSeasonState = {state:{status:"available",result:{
  snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,status:"complete",
  champion_team_id:snapshot.teams[0].team_id,teams:snapshot.teams.map((team,index)=>({
    team_id:team.team_id,final_regular_rank:index+1,postseason_seed:index+1,final_placement:index+1,
    final_regular_standing:{wins:team.wins,losses:team.losses,ties:team.ties,points_for:team.points_for},
  })),weeks:[],postseason:[{
    matchup_id:"title",round_number:1,bracket_type:"championship",home_team_id:snapshot.teams[0].team_id,
    away_team_id:snapshot.teams[1].team_id,home_total:110,away_total:100,winner_team_id:snapshot.teams[0].team_id,
  }],transactions:[],observed_scores:[],assumptions:[],unresolved_capabilities:[],missing_projection_count:0,
}},retry:vi.fn()};

const forecastRequest: ForecastRequest = {
  canonical:snapshot.canonical_sha256,
  request:{
    api_schema_version:"1.0", snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},
    simulation:{master_seed:8128,path_count:1000,first_path_index:0,ir_policy:"projection_based",
      waiver_boundary:"modeled_weekly_v1",reject_incomplete_valuations:true,require_complete:true},
    precision:{family_confidence_level:.95,target_half_width_probability:.05,minimum_paths:1000,maximum_paths:1000,evaluation_interval_paths:100},
    outcome_model:{model_type:"provisional_normal",base_stddev_points:4,projection_scale:.2},
  },
};
function commandResult(record: BackgroundRunRecord) {
  const payload=result(record);
  return {...payload,result:{...payload.result,provenance:{...payload.result.provenance,
    model_id:"provisional-independent-normal-v1:missing-projection-zero-v1",
    model_parameters:[["base_stddev",4],["projection_scale",.2],["conditional_independence",true],
      ["missing_projection_outcome","deterministic-zero-v1"]],
  }}};
}

test("one League canvas promotes a completed baseline and retains focus across mode switches",async()=>{
  const user=userEvent.setup();
  const finished=run("finished","2026-10-24T12:00:00Z");
  const active={...finished,status:"running",result_available:false} as const;
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json(commandResult(finished)));
  const forecastRequests=new Map([[finished.run_id,forecastRequest]]);
  const view=render(<LeagueOverview snapshot={snapshot} projection={projected} runs={[active]} forecastRequests={forecastRequests}/>);
  const command=within(screen.getByRole("region",{name:"League Command Center"}));
  expect(command.getByRole("button",{name:"Projected season"})).toHaveAttribute("aria-pressed","true");
  expect(command.getByText(/baseline simulation is active/)).toBeInTheDocument();
  const race=within(command.getByRole("region",{name:"Playoff Race"}));
  const journey=within(command.getByRole("region",{name:"Season Journey"}));
  const postseason=within(command.getByRole("region",{name:"Postseason Outlook"}));
  expect(race.getAllByRole("button")).toHaveLength(snapshot.teams.length);
  await user.click(postseason.getByRole("button",{name:/North Harbor/}));
  expect(race.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  expect(journey.getByText(/North Harbor.*Observed rank/)).toBeInTheDocument();
  expect(command.getByRole("complementary",{name:"Team Focus"})).toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();

  view.rerender(<LeagueOverview snapshot={snapshot} projection={projected} runs={[finished]} forecastRequests={forecastRequests}/>);
  await waitFor(()=>expect(command.getByRole("button",{name:"Monte Carlo"})).toHaveAttribute("aria-pressed","true"));
  expect(race.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  expect(postseason.getByRole("button",{name:/North Harbor: championship/})).toHaveAttribute("aria-pressed","true");
  await user.click(race.getByRole("button",{name:/North Harbor/}));
  expect(command.queryByRole("complementary",{name:"Team Focus"})).not.toBeInTheDocument();
  await user.click(postseason.getByRole("button",{name:/North Harbor: championship/}));
  await user.click(command.getByRole("button",{name:"Projected season"}));
  expect(race.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  expect(postseason.getByRole("button",{name:/North Harbor.*Winner/})).toBeInTheDocument();
  await user.click(command.getByRole("button",{name:"Dismiss Team Focus"}));
  expect(command.queryByRole("complementary",{name:"Team Focus"})).not.toBeInTheDocument();
  expect(fetch).toHaveBeenCalledOnce();
});

test("automatic promotion honors an explicit projected choice and rejects a changed request identity",async()=>{
  const user=userEvent.setup();
  const record=run("selected","2026-10-24T12:00:00Z");
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json(commandResult(record)));
  const forecastRequests=new Map([[record.run_id,forecastRequest]]);
  const view=render(<LeagueOverview snapshot={snapshot} projection={projected} runs={[]} forecastRequests={forecastRequests}/>);
  const mode=screen.getByRole("button",{name:"Projected season"});
  await user.click(mode);
  view.rerender(<LeagueOverview snapshot={snapshot} projection={projected} runs={[record]} forecastRequests={forecastRequests}/>);
  await waitFor(()=>expect(fetch).toHaveBeenCalledOnce());
  expect(mode).toHaveAttribute("aria-pressed","true");
  await user.click(screen.getByRole("button",{name:"Monte Carlo"}));
  expect(await screen.findByRole("heading",{name:"Championship probability"})).toBeInTheDocument();
  view.rerender(<LeagueOverview snapshot={snapshot} projection={projected} runs={[{...record,request_sha256:"0".repeat(64)}]} forecastRequests={forecastRequests}/>);
  expect(screen.queryByRole("heading",{name:"Championship probability"})).not.toBeInTheDocument();
  expect(await screen.findByText(/Monte Carlo forecast unavailable.*identity does not match/)).toBeInTheDocument();
  expect(mode).toHaveAttribute("aria-pressed","false");
  expect(screen.getByRole("button",{name:"Monte Carlo"})).toHaveAttribute("aria-pressed","true");
  expect(screen.getByText("Showing the projected season.")).toBeInTheDocument();
});

test("an active or incompatible baseline cannot displace a compatible completed forecast", async()=>{
  const older=run("older","2026-10-20T12:00:00Z");
  const newer=run("newer","2026-10-21T12:00:00Z");
  const wrongPolicy=run("wrong-policy","2026-10-22T12:00:00Z");
  const wrongModel=run("wrong-model","2026-10-23T12:00:00Z");
  const unknown=run("unknown","2026-10-24T12:00:00Z");
  const forecastRequests=new Map([[older.run_id,forecastRequest],[newer.run_id,forecastRequest],
    [wrongModel.run_id,forecastRequest],[wrongPolicy.run_id,{...forecastRequest,request:{...forecastRequest.request,
      simulation:{...forecastRequest.request.simulation,ir_policy:"strict" as const}}}]]);
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(async input=>{
    const url=String(input);
    return Response.json(url.includes("wrong-model")?result(wrongModel):
      commandResult(url.includes("newer")?newer:older));
  });
  const renderRuns=(runs:BackgroundRunRecord[])=> <LeagueOverview snapshot={snapshot}
    projection={projected} runs={runs} forecastRequests={forecastRequests}/>;
  const view=render(renderRuns([older]));
  await screen.findByText(/Run older .* Configuration/);
  view.rerender(renderRuns([older,{...newer,status:"running",result_available:false},wrongPolicy,unknown]));
  expect(screen.getByText(/baseline simulation is active/)).toBeInTheDocument();
  expect(screen.getByText(/Run older .* Configuration/)).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledOnce();
  view.rerender(renderRuns([older,newer,wrongPolicy,unknown]));
  await screen.findByText(/Run newer .* Configuration/);
  view.rerender(renderRuns([older,newer,wrongPolicy,wrongModel,unknown]));
  await screen.findByText(/retained model or sampling configuration does not match/);
  expect(screen.getByText(/Run newer .* Configuration/)).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledTimes(3);
});

test("projected Playoff Race orders all teams and distinguishes the field reference from actual seed assignments",()=>{
  if(projected.state.status!=="available") throw Error("Projection fixture unavailable");
  const teams=projected.state.result.teams.map((team,index)=>({...team,
    final_regular_rank:[4,1,2,3][index],
    postseason_seed:[2,1,null,null][index],
    championship_qualifier:[true,true,false,null][index],
  }));
  render(<LeagueOverview snapshot={snapshot} projection={{...projected,state:{status:"available",
    result:{...projected.state.result,teams}}}}/>);
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  const rows=race.getAllByRole("button");
  expect(rows).toHaveLength(4);
  expect(rows.map(row=>row.textContent)).toEqual([
    expect.stringContaining(snapshot.teams[1].display_name),
    expect.stringContaining("Outside championship field"),
    expect.stringContaining("Qualification unavailable"),
    expect.stringContaining("Seed 2 / Qualified"),
  ]);
  expect(race.getByText("2 of 4 teams qualify for the championship bracket")).toBeInTheDocument();
  expect(within(rows[1].closest("li")!).getByText(/2 championship slots/)).toBeInTheDocument();
  expect(race.queryByText("100%")).not.toBeInTheDocument();
});

test("probability race uses 0?100% fills, keeps unavailable teams, and adds precision on focus",async()=>{
  const user=userEvent.setup(), record=run("qualification","2026-10-23T12:00:00Z");
  const payload=commandResult(record);
  const teams=payload.result.teams.map((team,index)=>({...team,
    playoff_qualification: estimate([0,.123456,null,1][index]),
  }));
  vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({...payload,result:{...payload.result,teams}}));
  render(<LeagueOverview snapshot={snapshot} projection={projected} runs={[record]}
    forecastRequests={new Map([[record.run_id,forecastRequest]])}/>);
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  await race.findByText("Ranked by qualification probability. Field size is a reference.");
  const rows=race.getAllByRole("button");
  expect(rows.map(row=>row.querySelector(".race-value")?.textContent)).toEqual(["100%","12.3456%","0%","Unavailable"]);
  expect(rows.map(row=>row.querySelector<HTMLElement>(".race-fill")?.style.width)).toEqual(["100%","12.3456%","0%",undefined]);
  expect(race.queryByText(/qualifying paths/)).not.toBeInTheDocument();
  await user.click(rows[1]);
  expect(within(rows[1]).getByText(/9.3456% to 15.3456% sampling interval/)).toBeInTheDocument();
  expect(rows[1].querySelector(".race-interval")).toBeInTheDocument();
  expect(race.getAllByRole("button")).toHaveLength(4);
  expect(screen.getByRole("complementary",{name:"Team Focus"})).toHaveTextContent(snapshot.teams[1].display_name);
});

const journeySeries: readonly JourneyStandingsPoint[] = [
  {basis:"snapshot_start",scoring_week:8,matchup_period_id:40,status:"complete",
    teams:snapshot.teams.map((team,index)=>({team_id:team.team_id,rank:index+1,unresolved_tie:false}))},
  {basis:"projected",scoring_week:8,matchup_period_id:40,status:"unresolved",
    teams:snapshot.teams.map((team,index)=>({team_id:team.team_id,rank:index<2?2:index===2?1:4,unresolved_tie:index<2}))},
  {basis:"projected",scoring_week:9,matchup_period_id:41,status:"unavailable",
    teams:snapshot.teams.map(team=>({team_id:team.team_id,rank:null,unresolved_tie:false}))},
  {basis:"projected",scoring_week:10,matchup_period_id:42,status:"complete",
    teams:snapshot.teams.map((team,index)=>({team_id:team.team_id,rank:4-index,unresolved_tie:false}))},
];

function withJourney(): ProjectedSeasonState {
  if(projected.state.status!=="available")throw Error("Projection fixture unavailable");
  return {...projected,state:{status:"available",result:{...projected.state.result,standings_series:journeySeries}}};
}

test("Journey plots real weekly positions, leaves gaps, and shares keyboard and chart focus",async()=>{
  const user=userEvent.setup();
  const {container}=render(<LeagueOverview snapshot={snapshot} projection={withJourney()}/>);
  const journey=within(screen.getByRole("region",{name:"Season Journey"}));
  expect(journey.getByText(/Historical weekly ranks are unavailable/)).toBeInTheDocument();
  expect(journey.getByText(/shared ranks with unresolved tiebreakers/)).toBeInTheDocument();
  const id=snapshot.teams[0].team_id;
  const trajectory=container.querySelector(`.journey-team[data-team-id="${id}"]`)!;
  expect(container.querySelectorAll(".journey-team")).toHaveLength(snapshot.teams.length);
  expect(trajectory.querySelectorAll(".journey-line")).toHaveLength(1);
  expect(trajectory.querySelector(".journey-line")).toHaveClass("from-observed");
  expect(trajectory.querySelectorAll(".journey-point")).toHaveLength(3);
  const tied = container.querySelectorAll(".journey-point.tied");
  expect(tied).toHaveLength(2);
  expect(tied[0]).toHaveAttribute("cy",tied[1].getAttribute("cy"));
  expect(trajectory.querySelector("circle.tied")).toBeInTheDocument();
  await user.click(trajectory.querySelector(".journey-hit")!);
  expect(trajectory).toHaveClass("focused");
  expect(container.querySelectorAll(".journey-team.muted")).toHaveLength(snapshot.teams.length-1);
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  expect(race.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  const focus=within(journey.getByRole("complementary",{name:"Team Focus"}));
  await user.click(focus.getByText("Weekly standings"));
  expect(focus.getByText("Rank 2 (unresolved tie)")).toBeVisible();
  expect(focus.getByText("Unavailable")).toBeVisible();

  const next=journey.getByRole("button",{name:snapshot.teams[1].display_name});
  next.focus();
  await user.keyboard("{Enter}");
  expect(next).toHaveAttribute("aria-pressed","true");
  expect(journey.getByRole("complementary",{name:"Team Focus"})).toHaveTextContent(snapshot.teams[1].display_name);
  expect((await axe.run(container)).violations).toEqual([]);
});

test.each(["reconciled","ranks_unverified"] as const)("full Journey leaves gaps and honors a %s snapshot boundary",async boundary=>{
  const projection=withJourney();
  if(projection.state.status!=="available")throw Error("Projection fixture unavailable");
  const result=projection.state.result;
  const history: JourneyStandingsPoint[]=[4,5,6,7].map(week=>({
    ...journeySeries[0],scoring_week:week,matchup_period_id:week,
    basis:"historical_replay",status:week===6?"unavailable":"complete",
    period_end_scoring_week:week===6?7:week,
  }));
  const full: ProjectedSeasonState={...projection,state:{status:"available",result:{...result,
    standings_series:[...history,{...journeySeries[0],historical_boundary:boundary},...journeySeries.slice(1)]}}};
  const user=userEvent.setup();
  const {container,rerender}=render(<LeagueOverview snapshot={{...snapshot,
    retrieval_finished_at_utc:"2020-11-03T12:00:00Z"}} projection={full}/>);
  expect(screen.getByText("Nov 3, 2020",{exact:false})).toBeVisible();
  expect(screen.queryByText("Today")).not.toBeInTheDocument();
  const trajectory=container.querySelector(".journey-team")!;
  expect(trajectory.querySelectorAll(".journey-line.historical")).toHaveLength(boundary==="reconciled"?2:1);
  expect(trajectory.querySelectorAll(".journey-point")).toHaveLength(6);
  const journey=within(screen.getByRole("region",{name:"Season Journey"}));
  await user.click(journey.getByRole("button",{name:snapshot.teams[0].display_name}));
  const focus=within(journey.getByRole("complementary",{name:"Team Focus"}));
  await user.click(focus.getByText("Weekly standings"));
  expect(focus.getByText(/Week 4 \/ Historical replay/)).toBeVisible();
  expect(focus.getByText(/Week 6 \/ Period ends Week 7/)).toHaveTextContent("Unavailable");
  expect(focus.getByText(/Week 8 \/ Projected/)).toHaveTextContent("unresolved tie");
  rerender(<LeagueOverview snapshot={{...snapshot,retrieval_finished_at_utc:new Date().toISOString()}} projection={full}/>);
  expect(journey.getByText("Today",{selector:"strong"})).toBeVisible();
});

test("Journey keeps deterministic ranks and focus in Monte Carlo and clears them on a snapshot change",async()=>{
  const user=userEvent.setup(), record=run("journey-forecast","2026-10-23T12:00:00Z");
  vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json(commandResult(record)));
  const projection=withJourney();
  const {rerender}=render(<LeagueOverview snapshot={snapshot} projection={projection} runs={[record]}
    forecastRequests={new Map([[record.run_id,forecastRequest]])}/>);
  const journey=within(screen.getByRole("region",{name:"Season Journey"}));
  await journey.findByText("Deterministic reference for the Monte Carlo forecast");
  const team=journey.getByRole("button",{name:snapshot.teams[0].display_name});
  await user.click(team);
  await user.click(screen.getByRole("button",{name:"Projected season"}));
  expect(journey.getByText("Observed starting rank and projected weekly finishes")).toBeInTheDocument();
  expect(team).toHaveAttribute("aria-pressed","true");

  rerender(<LeagueOverview snapshot={{...snapshot,canonical_sha256:"f".repeat(64)}}
    projection={projection} runs={[record]}/>);
  expect(screen.getByText("Weekly standings trajectories are unavailable.")).toBeInTheDocument();
  expect(screen.queryByRole("complementary",{name:"Team Focus"})).not.toBeInTheDocument();
});

function withBracket(pending=false): ProjectedSeasonState {
  const projection=withJourney();
  if(projection.state.status!=="available")throw Error("Projection fixture unavailable");
  const [first,second]=snapshot.teams;
  const bye={matchup_id:"opening",round_number:1,bracket_type:"championship",purpose:"node-a",status:"bye" as const,
    home_team_id:first.team_id,away_team_id:null,winner_team_id:first.team_id,home_total:null,away_total:null};
  const final={matchup_id:"title",round_number:2,bracket_type:"championship",purpose:"node-b",
    status:"complete" as const,home_team_id:first.team_id,away_team_id:second.team_id,winner_team_id:second.team_id,
    home_total:200,away_total:202.25,scoring_weeks:[16,17],weekly_scores:[
      {scoring_week:16,team_id:second.team_id,points:105.5},{scoring_week:17,team_id:second.team_id,points:96.75},
    ]};
  return {...projection,state:{status:"available",result:{...projection.state.result,
    teams:projection.state.result.teams.map((row,i)=>({...row,championship_qualifier:i<2})),
    postseason:pending?[bye]:[bye,final],
    championship_rounds:[
      {round_number:1,matchup_period_id:14,scoring_weeks:[15],
        nodes:[{node_id:"node-a",position:0,sources:[{seed:1,matchup_id:null,outcome:null}]}]},
      {round_number:2,matchup_period_id:15,scoring_weeks:[16,17],
        nodes:[{node_id:"node-b",position:0,sources:[{seed:null,matchup_id:"node-a",outcome:"winner"},
          {seed:2,matchup_id:null,outcome:null}]}]},
    ],
  }}};
}

test("projected bracket uses supplied seeds, bye, advancement and multiweek scores",async()=>{
  const user=userEvent.setup();
  const fetch=vi.spyOn(globalThis,"fetch");
  const {container}=render(<LeagueOverview snapshot={snapshot} projection={withBracket()}/>);
  const outlook=within(screen.getByRole("region",{name:"Postseason Outlook"}));
  const first=within(outlook.getByRole("region",{name:"Round 1"}));
  expect(first.getByText("Bye / Advances")).toBeInTheDocument();
  const links=container.querySelectorAll(".bracket-links path");
  expect(links).toHaveLength(1);
  expect(links[0]).toHaveAttribute("data-from","node-a");
  expect(links[0]).toHaveAttribute("data-to","node-b");
  expect(links[0]).not.toHaveClass("focused");
  expect(first.getByText("Seed 1")).toBeInTheDocument();
  const final=within(outlook.getByRole("region",{name:"Championship / Round 2"}));
  expect(final.getByText("Weeks 16, 17")).toBeInTheDocument();
  expect(final.getByText("Winner of round 1, match 1")).toBeInTheDocument();
  expect(final.getByText("202.25")).toBeInTheDocument();
  await user.click(final.getByText("Weekly scoring"));
  expect(final.getByText(/Week 17.*96.75/)).toBeVisible();

  const entrant=final.getByRole("button",{name:/North Harbor/});
  entrant.focus();
  await user.keyboard("{Enter}");
  expect(first.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  expect(links[0]).toHaveClass("focused");
  expect(final.getByText("Loss")).toBeInTheDocument();
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  expect(race.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  const journey=within(screen.getByRole("region",{name:"Season Journey"}));
  expect(journey.getByRole("button",{name:/North Harbor/})).toHaveAttribute("aria-pressed","true");
  const details=within(screen.getByRole("complementary",{name:"Team Focus"}));
  expect(details.getByText("Qualified / Seed 1")).toBeVisible();
  await user.click(details.getByText("Projected championship path"));
  expect(details.getByText("Bye")).toBeVisible();
  expect(details.getByText("Loss")).toBeVisible();
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("complementary",{name:"Team Focus"})).not.toBeInTheDocument();
  expect(entrant).toHaveFocus();
  expect(fetch).not.toHaveBeenCalled();
  expect((await axe.run(container)).violations).toEqual([]);
});

test("Home presents supplied consolation routes, final places and shared keyboard focus",async()=>{
  const user=userEvent.setup();
  const projection=withBracket();
  if(projection.state.status!=="available")throw Error("Projection fixture unavailable");
  const result=projection.state.result;
  const [,,winner,loser]=snapshot.teams;
  const opening={matchup_id:"c1",purpose:"c-open",round_number:1,bracket_type:"consolation",
    status:"complete" as const,home_team_id:winner.team_id,away_team_id:loser.team_id,
    winner_team_id:winner.team_id,loser_team_id:loser.team_id,home_total:102,away_total:93};
  const final={...opening,matchup_id:"c2",purpose:"c-place",round_number:2,
    scoring_weeks:[16,17],home_total:204,away_total:183,weekly_scores:[
      {scoring_week:16,team_id:winner.team_id,points:102},
      {scoring_week:17,team_id:winner.team_id,points:102},
    ]};
  const consolation_rounds=[
    {round_number:1,matchup_period_id:14,scoring_weeks:[15],
      nodes:[{node_id:"c-open",position:0,sources:[3,4].map(seed=>({seed,matchup_id:null,outcome:null}))}]},
    {round_number:2,matchup_period_id:15,scoring_weeks:[16,17],
      nodes:[{node_id:"c-place",position:0,sources:["winner","loser"].map(outcome=>({seed:null,matchup_id:"c-open",outcome}))}]},
  ];
  const {container}=render(<CommandCenter layered snapshot={snapshot} projection={{...projection,
    state:{status:"available",result:{...result,consolation_rounds,postseason:[...result.postseason,opening,final]}}}}/>);
  const bracket=screen.getByRole("region",{name:"Projected consolation bracket"});
  const rounds=within(bracket);
  expect(screen.getByRole("region",{name:"Championship rounds"})).toBeVisible();
  expect(rounds.getByText("Winner of round 1, match 1")).toBeVisible();
  expect(rounds.getByText("Loser of round 1, match 1")).toBeVisible();
  expect(rounds.getByText("Weeks 16, 17")).toBeVisible();
  expect(rounds.getByText("Place 4")).toBeVisible();
  await user.click(rounds.getByText("Weekly scoring"));
  expect(rounds.getByText(/Week 17.*102.00/)).toBeVisible();
  const button=within(rounds.getByRole("region",{name:"Consolation round 1"})).getByRole("button",{name:new RegExp(loser.display_name)});
  button.focus();
  await user.keyboard("{Enter}");
  expect(bracket.querySelector('path[data-outcome="loser"]')).toHaveClass("focused");
  expect(bracket.querySelector('path[data-outcome="winner"]')).not.toHaveClass("focused");
  expect(within(screen.getByRole("region",{name:"Playoff Race"}))
    .getByRole("button",{name:new RegExp(loser.display_name)})).toHaveAttribute("aria-pressed","true");
  expect(screen.getByText("Projected consolation rounds")).toBeVisible();
  const selector=within(screen.getByRole("group",{name:"Postseason bracket"}));
  await user.click(selector.getByRole("button",{name:"Consolation"}));
  expect(selector.getByRole("button",{name:"Consolation"})).toHaveAttribute("aria-pressed","true");
  expect(bracket).not.toHaveAttribute("data-inactive");
  expect(button).toHaveAttribute("aria-pressed","true");
  expect(rounds.getByText(/Week 17.*102.00/)).toBeVisible();
  await user.keyboard("{Escape}");
  expect(button).toHaveFocus();
  expect((await axe.run(container)).violations).toEqual([]);
});

test("consolation matchups remain visible without supplied routes, including byes",()=>{
  const projection=withBracket();
  if(projection.state.status!=="available")throw Error("Projection fixture unavailable");
  const result=projection.state.result;
  const [, , first, second]=snapshot.teams;
  const bye={matchup_id:"c-bye",round_number:1,bracket_type:"consolation",status:"bye" as const,
    home_team_id:first.team_id,away_team_id:null,winner_team_id:first.team_id,home_total:null,away_total:null};
  const pending={...bye,matchup_id:"c-later",round_number:2,status:"scheduled" as const,
    away_team_id:second.team_id,winner_team_id:null};
  render(<LeagueOverview snapshot={snapshot} projection={{...projection,state:{status:"available",
    result:{...result,postseason:[...result.postseason,bye,pending]}}}}/>);
  const bracket=screen.getByRole("region",{name:"Projected consolation bracket"});
  expect(within(bracket).getByText("Bye")).toBeVisible();
  expect(within(bracket).getByText("Outcome unresolved")).toBeVisible();
  expect(within(bracket).getAllByText("Routing unresolved")).toHaveLength(2);
  expect(bracket.querySelector(".bracket-links")).toBeNull();
});

test("configured pending rounds display source slots without inventing participants or winners",()=>{
  const {container}=render(<LeagueOverview snapshot={snapshot} projection={withBracket(true)}/>);
  const final=within(screen.getByRole("region",{name:"Championship / Round 2"}));
  expect(final.getByText("Weeks 16, 17")).toBeInTheDocument();
  expect(final.getByText("Participants unresolved")).toBeInTheDocument();
  expect(final.getByText("Winner of round 1, match 1")).toBeInTheDocument();
  expect(final.queryByRole("button")).not.toBeInTheDocument();
  expect(final.queryByText("Winner",{exact:true})).not.toBeInTheDocument();
  expect(container.querySelector("[data-to='node-b']")).not.toHaveClass("focused");
});

test("rendered matchups without a supplied graph never acquire advancement links",()=>{
  render(<LeagueOverview snapshot={snapshot} projection={withJourney()}/>);
  const outlook=screen.getByRole("region",{name:"Postseason Outlook"});
  expect(within(outlook).getByRole("button",{name:/North Harbor.*Winner/})).toBeInTheDocument();
  expect(outlook.querySelector(".bracket-links")).toBeNull();
});

test("Monte Carlo postseason uses supplied estimates and keeps a separate deterministic reference",async()=>{
  const user=userEvent.setup(),record=run("postseason-forecast","2026-10-23T12:00:00Z");
  const payload=commandResult(record);
  const teams=payload.result.teams.map((team,i)=>i===0?{...team,
    championship:{...estimate(.123456),precision_reached:false},final_placements:[{placement:1,estimate:estimate(.123456)}],
  }:i===1?{...team,final_placements:[{placement:1,estimate:estimate(null)},{placement:2,estimate:estimate(0)}]}:team);
  vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({...payload,result:{...payload.result,teams}}));
  render(<LeagueOverview snapshot={snapshot} projection={withBracket()} runs={[record]}
    forecastRequests={new Map([[record.run_id,forecastRequest]])}/>);
  const outlook=within(screen.getByRole("region",{name:"Postseason Outlook"}));
  const titleRace=within(await outlook.findByRole("region",{name:"Championship probability"}));
  expect(titleRace.getAllByRole("button")).toHaveLength(snapshot.teams.length);
  const leader=titleRace.getByRole("button",{name:/North Harbor.*12.3456%/});
  expect(within(leader).getByText("12.3%")).toBeVisible();
  await user.click(leader);
  const matrix=outlook.getByRole("region",{name:"Placement probabilities by team"});
  expect(within(matrix).getByLabelText("North Harbor, 1st: 12.3456%")).toHaveClass("focused");
  const second=snapshot.teams[1].display_name;
  expect(within(matrix).getByLabelText(`${second}, 1st: Unavailable`)).toHaveClass("unavailable");
  expect(within(matrix).getByLabelText(`${second}, 2nd: 0%`)).not.toHaveClass("unavailable");
  await user.click(outlook.getByText("Accessible exact placement table"));
  expect(within(outlook.getByRole("table")).getByText("12.3456%")).toBeVisible();
  const focus=within(screen.getByRole("complementary",{name:"Team Focus"}));
  const championship=within(focus.getByText("Championship",{exact:true}).parentElement!);
  expect(championship.getByText("12.3%")).toBeVisible();
  expect(championship.getByText("Sampling interval: 9.3456% to 15.3456%")).toBeVisible();
  expect(championship.getByText("Precision target not reached")).toBeVisible();
  expect(focus.getByText("Intervals describe Monte Carlo sampling uncertainty.")).toBeVisible();
  const exact=championship.getByText("12.3456% (probability 0.123456)");
  expect(exact).not.toBeVisible();
  await user.click(focus.getByText("Exact championship values"));
  expect(exact).toBeVisible();
  await user.click(focus.getByText("Final placement probabilities"));
  expect(focus.getByText("1st")).toBeVisible();
  expect(outlook.getByRole("region",{name:"Championship / Round 2"})).not.toBeVisible();
  await user.click(outlook.getByText("Deterministic projected bracket reference"));
  expect(outlook.getByRole("region",{name:"Championship / Round 2"})).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Projected season"}));
  expect(screen.getByRole("complementary",{name:"Team Focus"})).toHaveTextContent(/North Harbor/);
});

test("shared team accents and endpoint labels survive forecast sorting changes",async()=>{
  const user=userEvent.setup(),record=run("canvas-forecast","2026-10-23T12:00:00Z");
  vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json(commandResult(record)));
  const projection=withJourney();
  const {container}=render(<LeagueOverview snapshot={snapshot} projection={projection} runs={[record]}
    forecastRequests={new Map([[record.run_id,forecastRequest]])}/>);
  const journey=within(screen.getByRole("region",{name:"Season Journey"}));
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  await journey.findByText("Deterministic reference for the Monte Carlo forecast");
  const team=snapshot.teams[0];
  const entry=()=>race.getByRole("button",{name:new RegExp(team.display_name)});
  const color=entry().style.getPropertyValue("--command-team-color");
  expect(color).not.toBe("");
  const legend=journey.getByRole("button",{name:team.display_name});
  await user.click(legend);
  expect(entry()).toHaveAttribute("aria-pressed","true");
  const path=container.querySelector<SVGElement>(`[data-team-id="${team.team_id}"]`)!;
  expect(path.style.color).toBe(legend.querySelector<HTMLElement>(".journey-swatch")!.style.backgroundColor);
  expect(path.querySelector(".journey-endpoint")).toHaveTextContent(team.display_name);
  expect(container.querySelector(".journey-ranks")?.closest(".journey-scroll")).toBeNull();
  await user.click(screen.getByRole("button",{name:"Projected season"}));
  expect(entry().style.getPropertyValue("--command-team-color")).toBe(color);
  expect(entry()).toHaveAttribute("aria-pressed","true");
  expect(journey.getByText("2-team field reference")).toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Dismiss Team Focus"}));
  expect(legend).toHaveFocus();
});

const projectedWarning = "Projected season available with analytical limitations.";

function limitedProjection(capability: string): ProjectedSeasonState {
  const projection=withBracket();
  if(projection.state.status!=="available") throw new Error("Expected an available projection fixture");
  return {...projection,state:{status:"available",result:{
    ...projection.state.result, unresolved_capabilities:[capability],
  }}};
}

test("Home shows active projection limitations and clears obsolete snapshot evidence",async()=>{
  const user=userEvent.setup();
  const limited=limitedProjection("postseason_seeding_unresolved");
  const {rerender}=render(<CommandCenter layered snapshot={snapshot} projection={limited}/>);
  expect(screen.getByText(projectedWarning)).toBeVisible();
  const capability=screen.getByText("Postseason Seeding Unresolved");
  expect(capability).not.toBeVisible();
  await user.click(screen.getByText("Unresolved projected-season capabilities"));
  expect(capability).toBeVisible();
  expect(screen.queryByText("Precision or coverage qualification")).not.toBeInTheDocument();

  rerender(<CommandCenter layered snapshot={snapshot} projection={withBracket()}/>);
  expect(screen.queryByText(projectedWarning)).not.toBeInTheDocument();

  const changedDigest={...snapshot,canonical_sha256:"e".repeat(64)};
  rerender(<CommandCenter layered snapshot={changedDigest} projection={limited}/>);
  expect(screen.queryByText(projectedWarning)).not.toBeInTheDocument();

  const refreshed={...changedDigest,snapshot_id:"new-home-snapshot"};
  rerender(<CommandCenter layered snapshot={refreshed} projection={limited}/>);
  expect(screen.queryByText(projectedWarning)).not.toBeInTheDocument();
  const next=limitedProjection("postseason_not_in_simulation_horizon");
  if(next.state.status!=="available") throw new Error("Expected an available projection fixture");
  rerender(<CommandCenter layered snapshot={refreshed} projection={{...next,state:{status:"available",result:{
    ...next.state.result,snapshot_id:refreshed.snapshot_id,canonical_sha256:refreshed.canonical_sha256,
  }}}}/>);
  expect(screen.getByText(projectedWarning)).toBeVisible();
  expect(screen.queryByText("Postseason Seeding Unresolved")).not.toBeInTheDocument();
  expect(screen.getByText("Postseason Not In Simulation Horizon")).toBeInTheDocument();
});

test("Home layers compatible probabilities without changing projected ordering, weeks, or bracket",async()=>{
  const user=userEvent.setup(),record=run("home-enrichment","2026-10-23T12:00:00Z");
  const payload=commandResult(record);
  vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({...payload,result:{...payload.result,
    league_wide_precision_reached:false,
    teams:payload.result.teams.map((row,i)=>({...row,playoff_qualification:estimate(i*.3)})),
  }}));
  const request=new Map([[record.run_id,forecastRequest]]);
  const projection=limitedProjection("postseason_seeding_unresolved");
  const {rerender}=render(<CommandCenter layered snapshot={snapshot} projection={projection} runs={[]} forecastRequests={request}/>);
  expect(screen.getByText(projectedWarning)).toBeVisible();
  const race=within(screen.getByRole("region",{name:"Playoff Race"}));
  const order=()=>race.getAllByRole("button").map(row=>row.querySelector(".race-identity")?.textContent);
  const initial=order();
  const final=screen.getByRole("region",{name:"Championship / Round 2"});
  await user.click(race.getByRole("button",{name:/North Harbor/}));
  rerender(<CommandCenter layered snapshot={snapshot} projection={projection} runs={[record]} forecastRequests={request}/>);
  expect(await screen.findByText("Showing the projected season with Monte Carlo evidence.")).toBeInTheDocument();
  expect(screen.getByText(projectedWarning)).toBeVisible();
  expect(screen.getByText("Precision or coverage qualification")).toBeVisible();
  expect(order()).toEqual(initial);
  expect(final).toBeVisible();
  expect(race.getByText("MC qualification: 0%")).toBeVisible();
  expect(screen.getByText("Deterministic reference for the Monte Carlo forecast")).toBeVisible();
  const focus=within(screen.getByRole("complementary",{name:"Team Focus"}));
  expect(focus.getByText("Projected season",{exact:true})).toBeVisible();
  expect(focus.getByText("Monte Carlo estimates")).toBeVisible();
  expect(screen.queryByRole("group",{name:"Forecast mode"})).not.toBeInTheDocument();
  rerender(<CommandCenter layered snapshot={snapshot} projection={projection} runs={[record]} forecastRequests={new Map()}/>);
  expect(race.queryByText(/MC qualification/)).not.toBeInTheDocument();
  expect(order()).toEqual(initial);
  expect(final).toBeVisible();
});


test("keeps Journey week controls available without inventing a snapshot boundary", () => {
  const projected = withJourney();
  if (projected.state.status!=="available") throw Error("Journey fixture unavailable");
  render(<CommandCenter layered snapshot={snapshot} projection={{...projected,state:{status:"available",
    result:{...projected.state.result,standings_series:journeySeries.filter(point=>point.basis!=="snapshot_start")}}}}/>);
  const shortcuts=within(screen.getByRole("group",{name:"Journey week shortcuts"}));
  expect(shortcuts.queryByRole("button",{name:"Snapshot boundary"})).not.toBeInTheDocument();
  expect(shortcuts.getAllByRole("button")).toHaveLength(2);
});

test("the ordinary postseason page leads with the manager and uses only shared result evidence",async()=>{
  const record={...run("shared-postseason","2026-10-23T00:00:00Z"),expires_at_utc:"2099-01-01T00:00:00Z"};
  const raw=result(record,true);
  vi.spyOn(api,"sharedForecast").mockResolvedValue({...raw,snapshot:{...snapshot,teams:[]}});
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  const submit=vi.spyOn(api,"submitBaseline"),prepare=vi.fn();
  const user=userEvent.setup();
  const {container}=render(<PostseasonWorkspace snapshot={snapshot} teamId={2}
    projection={{state:{status:"not_requested"},retry:vi.fn()}} prepareProjection={prepare}
    openEvidence={vi.fn()} openSimulation={vi.fn()} advanced={<p>Advanced run configuration</p>}/>);
  await screen.findByText("Preliminary forecast",{exact:true});
  const outlook=within(screen.getByRole("region",{name:"Your postseason outlook"}));
  expect(screen.getByRole("heading",{name:"Sunday Union"})).toBeVisible();
  expect(outlook.getByText("76%")).toBeVisible();
  expect(outlook.getByText("29%")).toBeVisible();
  expect(outlook.getByText(/73% to 79% sampling interval/)).toBeVisible();
  expect(outlook.getByText("First-round bye")).toBeVisible();
  expect(outlook.getByText("No. 1 seed")).toBeVisible();
  expect(outlook.getAllByText("No saved probability")).toHaveLength(2);
  expect(screen.getByText("Preliminary forecast",{exact:true})).toBeVisible();
  await user.click(screen.getByText("Source and exact retained run"));
  expect(screen.getByText(/league-wide precision target was not reached/)).toBeVisible();
  expect(screen.getByRole("region",{name:"Placement probabilities by team"})).toHaveAttribute("tabindex","0");
  await user.click(screen.getByText("Accessible exact placement table"));
  expect(within(screen.getByRole("region",{name:"Exact placement values by team"})).getByRole("row",{name:/Sunday Union.*40%/})).toBeVisible();
  expect((await axe.run(container)).violations).toEqual([]);
  expect(prepare).not.toHaveBeenCalled();
  expect(submit).not.toHaveBeenCalled();
});

test.each(["earlier","wrong digest","wrong run"] as const)("shared fallback is labeled and incompatible evidence is withheld: %s",async kind=>{
  const prior={...snapshot,snapshot_id:"prior",canonical_sha256:"9".repeat(64),teams:
    snapshot.teams.map(team=>team.team_id===1?{...team,display_name:"Earlier Harbor"}:team)};
  const source=kind==="earlier"?prior:snapshot;
  const record={...run("candidate","2026-10-23T00:00:00Z"),snapshot_id:source.snapshot_id,
    expires_at_utc:"2099-01-01T00:00:00Z",run_type:kind==="wrong run"?"manual_scenario" as const:"baseline" as const};
  const raw=result(record);
  vi.spyOn(api,"snapshot").mockResolvedValue(source);
  vi.spyOn(api,"sharedForecast").mockResolvedValue({snapshot:{...source,teams:[]},run:record,result:{...raw.result,provenance:{
    ...raw.result.provenance,snapshot_id:source.snapshot_id,
    canonical_sha256:kind==="wrong digest"?prior.canonical_sha256:source.canonical_sha256,
  }}});
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  render(<PostseasonWorkspace snapshot={snapshot} teamId={1} projection={{state:{status:"not_requested"},retry:vi.fn()}}
    prepareProjection={vi.fn()} openEvidence={vi.fn()} openSimulation={vi.fn()} advanced={null}/>);
  if(kind==="earlier") {
    expect(await screen.findByText(/Earlier snapshot forecast/)).toBeVisible();
    expect(await screen.findByRole("heading",{name:"North Harbor"})).toBeVisible();
    expect(await screen.findByRole("button",{name:/Earlier Harbor: championship/})).toBeVisible();
  }
  else {
    expect(await screen.findByText(/Saved forecasts could not be checked/)).toBeVisible();
    expect(screen.queryByRole("region",{name:"Title race"})).not.toBeInTheDocument();
  }
});


test("saved bracket supports period and keyboard team focus without requesting a projection",async()=>{
  const detail={...snapshot,matchup_periods:[
    {matchup_period_id:15,scoring_weeks:[15],phase:"postseason"},
    {matchup_period_id:16,scoring_weeks:[16,17],phase:"postseason"},
  ],matchups:[
    {matchup_id:15,matchup_period_id:15,home_team_id:1,away_team_id:null,entry_status:"bye",bracket_type:"championship"},
    {matchup_id:16,matchup_period_id:16,home_team_id:1,away_team_id:2,entry_status:"scheduled",bracket_type:"championship"},
  ]};
  vi.spyOn(api,"sharedForecast").mockResolvedValue(null);
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  const prepare=vi.fn();
  const user=userEvent.setup();
  render(<PostseasonWorkspace snapshot={detail} teamId={1} projection={{state:{status:"not_requested"},retry:vi.fn()}}
    prepareProjection={prepare} openEvidence={vi.fn()} openSimulation={vi.fn()} advanced={null}/>);
  const pairings=within(screen.getByRole("region",{name:"Saved championship pairings"}));
  expect(pairings.getByText("Saved bye")).toBeVisible();
  expect(pairings.getByText(/Bracket routing unavailable/)).toBeVisible();
  expect(pairings.getByText("Week 16/17",{selector:"p"})).toBeVisible();
  await user.selectOptions(pairings.getByLabelText("Bracket period"),"16");
  pairings.getByRole("button",{name:"Focus team: Sunday Union"}).focus();
  await user.keyboard("{Enter}");
  expect(pairings.getByRole("button",{name:"Focus team: Sunday Union"})).toHaveAttribute("aria-pressed","true");
  expect(pairings.getByText("Focused team: Sunday Union")).toBeVisible();
  expect(pairings.getByText(/Team focus leaves the bracket unchanged/)).toBeVisible();
  await user.click(screen.getByText("Projected season details",{selector:"summary"}));
  expect(screen.getByText("Projected postseason matchups are unavailable.")).toBeVisible();
  expect(prepare).not.toHaveBeenCalled();
});

test("Week 18 retains all configured rounds and the entire final",()=>{
  const detail={...snapshot,matchup_periods:[{matchup_period_id:17,phase:"postseason",scoring_weeks:[18]}],
    championship_structure:{routing:"fixed" as const,rounds:[[15],[16],[17,18]].map((scoring_weeks,i)=>({
      scoring_weeks,matchup_period_id:i+15,round_number:i+1,nodes:[],
    }))}};
  render(<SavedChampionshipBracket snapshot={detail} teamId={1}/>);
  const rounds=within(screen.getByRole("region",{name:"Saved championship rounds"}));
  for(const label of ["Week 15","Week 16","Week 17/18"])
    expect(rounds.getByText(label,{selector:"p"})).toBeVisible();
  expect(rounds.getByRole("heading",{name:"Championship"})).toBeVisible();
});

test.each([3,4])("a %i-qualifier bracket labels semifinals only when two contests route to the final",async qualifierCount=>{
  vi.spyOn(api,"sharedForecast").mockResolvedValue(null);
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  const prepare=vi.fn();
  const detail={...snapshot,league_structure:{...snapshot.league_structure!,championship_qualifier_count:qualifierCount},championship_structure:{routing:"fixed" as const,rounds:[
    {round_number:1,matchup_period_id:15,scoring_weeks:[15],nodes:[
      {node_id:"first",position:0,sources:[{seed:1,matchup_id:null,outcome:null},
        ...(qualifierCount===4?[{seed:4,matchup_id:null,outcome:null}]:[])]},
      {node_id:"second",position:1,sources:[{seed:2,matchup_id:null,outcome:null},{seed:3,matchup_id:null,outcome:null}]},
    ]},
    {round_number:2,matchup_period_id:16,scoring_weeks:[16,17],nodes:[
      {node_id:"final",position:0,sources:[{seed:null,matchup_id:"first",outcome:"winner"},{seed:null,matchup_id:"second",outcome:"winner"}]},
    ]},
  ]}};
  render(<PostseasonWorkspace snapshot={detail} teamId={1} projection={{state:{status:"not_requested"},retry:vi.fn()}}
    prepareProjection={prepare} openEvidence={vi.fn()} openSimulation={vi.fn()} advanced={null}/>);
  const rounds=within(screen.getByRole("region",{name:"Saved championship rounds"}));
  expect(rounds.getByRole("heading",{name:qualifierCount===4?"Semifinals":"Round 1"})).toBeVisible();
  if(qualifierCount===3)expect(rounds.queryByRole("heading",{name:"Semifinals"})).not.toBeInTheDocument();
  expect(rounds.getByRole("heading",{name:"Championship"})).toBeVisible();
  if(qualifierCount===3)expect(rounds.getByText("Configured bye slot")).toBeVisible();
  expect(rounds.getByText("Winner of Round 1, match 1")).toBeVisible();
  expect(rounds.getAllByText("Entrants unresolved in routing slot").length).toBeGreaterThan(0);
  expect(screen.getByRole("link",{name:"Forecast History"})).toHaveAttribute("href","#postseason-history");
  expect(prepare).not.toHaveBeenCalled();
});


test("a failed forecast lookup offers retry without producing estimates",async()=>{
  vi.spyOn(api,"sharedForecast").mockRejectedValueOnce(new Error("Offline")).mockResolvedValueOnce(null);
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  const prepare=vi.fn(), user=userEvent.setup();
  render(<PostseasonWorkspace snapshot={snapshot} teamId={1} projection={{state:{status:"not_requested"},retry:vi.fn()}}
    prepareProjection={prepare} openEvidence={vi.fn()} openSimulation={vi.fn()} advanced={null}/>);
  await user.click(await screen.findByRole("button",{name:"Retry forecast lookup"}));
  expect(await screen.findByText("No compatible saved forecast is available.")).toBeVisible();
  expect(screen.queryByRole("region",{name:"Title race"})).not.toBeInTheDocument();
  expect(prepare).not.toHaveBeenCalled();
});
