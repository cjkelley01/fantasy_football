import * as browserMode from "./privateBrowser";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { App } from "./App";
import { activeRun, health, snapshot } from "./test/fixtures";

function response(body: unknown, status=200) { return Promise.resolve(new Response(JSON.stringify(body), { status, headers:{"Content-Type":"application/json"} })); }
function mockApi(options: { snapshots?: unknown; detail?: unknown; runs?: unknown; history?: unknown; managers?: unknown; recentResults?: unknown; leagueResults?: unknown } = {}) {
  return vi.spyOn(globalThis,"fetch").mockImplementation((input) => {
    const url=String(input);
    if(url.includes("/health")) return response(health);
    if(url.endsWith("/analyses/projected-baseline")) return response(outlook(snapshot));
    if(url.endsWith("/managers")) return response(options.managers ?? null);
    if(url.includes("/shared-forecast?")) return response(null);
    if(url.endsWith("/baseline-status")) return response(null);
    if(url.endsWith("/recent-results")) return response(options.recentResults ?? null);
    if(url.endsWith("/league-results")) return response(options.leagueResults ?? null);
    if(url.includes(`/snapshots/${snapshot.snapshot_id}`)) return response(options.detail ?? snapshot);
    if(url.endsWith("/snapshots")) return response(options.snapshots ?? [snapshot]);
    if(url.includes("/runs")) return response(options.runs ?? [activeRun]);
    if(url.endsWith("/history/cgl")) return response(options.history ?? null);
    throw new Error(`Unexpected URL ${url}`);
  });
}
function outlook(value: typeof snapshot, champion = value.teams[0].team_id) {
  return {snapshot_id: value.snapshot_id, canonical_sha256: value.canonical_sha256,
    champion_team_id: champion, status: "complete", teams: [], weeks: [], postseason: [], transactions: [],
    observed_scores: [], assumptions: [], unresolved_capabilities: [], missing_projection_count: 0};
}
async function openSnapshots(user:ReturnType<typeof userEvent.setup>){await user.click(screen.getByRole("button",{name:"Open league context"}));await user.click(screen.getByText("Saved snapshots"));}

test("Settings saves startup defaults without changing active context and resolves the newest saved membership on reload",async()=>{
  const other={...snapshot,snapshot_id:"other-league",league_id:84,league_name:"Other league"};
  const newer={...snapshot,snapshot_id:"newer-snapshot",retrieval_finished_at_utc:"2026-10-22T12:00:00Z",
    teams:snapshot.teams.map(team=>team.team_id===1?{...team,display_name:"Renamed Harbor"}:team)};
  let rows=[snapshot,other];
  const choices=[
    {manager_id:"primary",display_name:"Avery",team_id:1,is_primary:true},
    {manager_id:"shared",display_name:"Blair",team_id:1,is_primary:false},
    {manager_id:"fallback",display_name:"Casey",team_id:2,is_primary:true},
  ];
  let ambiguous=false;
  mockApi();
  const fetch=vi.mocked(globalThis.fetch), fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>{
    const url=String(input);
    if(url.endsWith("/refresh/profile"))return response({league_id:42,season:2026,
      profile_id:"configured_local_league",credential_mode:"public",manual_rule_configuration_available:false});
    if(url.endsWith("/snapshots"))return response(rows);
    const match=url.match(/snapshots\/([^/?]+)(\/managers)?$/);
    if(match){
      const found=rows.find(row=>row.snapshot_id===match[1]);
      if(found && match[2])return response({snapshot_id:found.snapshot_id,default_team_id:2,unresolved_owner_count:0,
        choices:ambiguous?[...choices,{...choices[1],team_id:3}]:choices});
      if(found)return response(found);
    }
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/settings");
  const user=userEvent.setup();
  let app=render(<App/>);
  const picker=()=>screen.getByRole("combobox",{name:"Manager perspective"});
  const selector=()=>screen.getByRole("combobox",{name:"League and season"});
  await user.selectOptions(await screen.findByRole("combobox",{name:"Manager perspective"}),JSON.stringify(["shared",1]));
  await user.click(screen.getByRole("button",{name:"Use current league at startup"}));
  await user.click(screen.getByRole("button",{name:"Use current manager at startup"}));
  expect(picker()).toHaveValue(JSON.stringify(["shared",1]));
  await user.selectOptions(picker(),JSON.stringify(["fallback",2]));
  await user.selectOptions(selector(),"84:2026");
  await waitFor(()=>expect(selector()).toHaveValue("84:2026"));
  expect(screen.getByText(/differs from the ESPN refresh target/)).toBeVisible();
  rows=[...rows,newer];
  app.unmount();
  app=render(<App/>);
  expect((await screen.findAllByText("Blair · Renamed Harbor",{selector:"dd"}))[0]).toBeVisible();
  expect(selector()).toHaveValue("42:2026");
  expect(picker()).toHaveValue(JSON.stringify(["shared",1]));
  ambiguous=true;
  app.unmount();
  app=render(<App/>);
  await waitFor(()=>expect(picker()).toHaveValue(JSON.stringify(["fallback",2])));
  expect(await screen.findByText(/Membership unavailable/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Clear league default"}));
  await user.click(screen.getByRole("button",{name:"Clear manager default"}));
  expect(selector()).toHaveValue("42:2026");
  expect(picker()).toHaveValue(JSON.stringify(["fallback",2]));
  app.unmount();
  render(<App/>);
  await waitFor(()=>expect(selector()).toHaveValue("84:2026"));
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});

test("unavailable startup league falls back to remembered saved evidence and refresh details are read-only",async()=>{
  mockApi();
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>String(input).endsWith("/refresh/profile")
    ? response({error:{message:"ESPN profile unavailable"}},503)
    : String(input).endsWith("/refreshes/current")?response(null):fallback(input,init));
  localStorage.setItem("gridironhq-startup-defaults",JSON.stringify({leagueSeason:"99:2026"}));
  localStorage.setItem("gridironhq-league-season","42:2026");
  localStorage.setItem("war-room-snapshot",snapshot.snapshot_id);
  window.history.replaceState(null,"","/settings");
  const user=userEvent.setup();
  render(<App/>);
  expect(await screen.findByText(/falls back to remembered context/)).toBeVisible();
  expect(await screen.findByText(/Configured ESPN profile unavailable/)).toBeVisible();
  expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2026");
  const trigger=screen.getByRole("button",{name:"Refresh details"});
  await user.click(trigger);
  expect(await screen.findByRole("dialog",{name:"Refresh ESPN league"})).toBeVisible();
  expect(screen.getByRole("button",{name:"Close refresh"})).toHaveFocus();
  await user.keyboard("{Escape}");
  expect(trigger).toHaveFocus();
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});

test("a manager-only startup preference applies only to its verified league and season",async()=>{
  const other={...snapshot,snapshot_id:"fixture-other",league_id:99,league_name:"Other saved league"};
  const choices=[{manager_id:"shared",display_name:"Avery",team_id:1,is_primary:false},
    {manager_id:"local",display_name:"Blair",team_id:2,is_primary:true}];
  mockApi({snapshots:[snapshot,other]});
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>{
    const url=String(input);
    if(url.endsWith("/"+other.snapshot_id))return response(other);
    if(url.endsWith("/managers"))return response({snapshot_id:url.includes(other.snapshot_id)?other.snapshot_id:snapshot.snapshot_id,
      default_team_id:2,choices,unresolved_owner_count:0});
    return fallback(input,init);
  });
  localStorage.setItem("gridironhq-startup-defaults",JSON.stringify({manager:{leagueSeason:"42:2026",managerId:"shared",teamId:1}}));
  localStorage.setItem("gridironhq-league-season","99:2026");
  window.history.replaceState(null,"","/settings");
  const user=userEvent.setup();
  const app=render(<App/>);
  const picker=()=>screen.getByRole("combobox",{name:"Manager perspective"});
  await waitFor(()=>expect(picker()).toHaveValue(JSON.stringify(["local",2])));
  expect(screen.getByText(/Saved for Sanitized Gridiron League/)).toBeVisible();
  await user.selectOptions(screen.getByRole("combobox",{name:"League and season"}),"42:2026");
  await waitFor(()=>expect(picker()).toHaveValue(JSON.stringify(["local",2])));
  app.unmount();
  render(<App/>);
  await waitFor(()=>expect(picker()).toHaveValue(JSON.stringify(["shared",1])));
});

test("refresh details wrap keyboard focus and restore the Settings trigger",async()=>{
  mockApi();
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>String(input).endsWith("/refresh/profile")
    ? response({profile_id:"configured_local_league",league_id:42,season:2026,credential_mode:"public",manual_rule_configuration_available:false})
    : String(input).endsWith("/refreshes/current")?response(null):fallback(input,init));
  window.history.replaceState(null,"","/settings");
  const user=userEvent.setup();
  render(<App/>);
  const trigger=await screen.findByRole("button",{name:"Refresh details"});
  await user.click(trigger);
  const last=await screen.findByRole("button",{name:"Refresh now"});
  await waitFor(()=>expect(last).toBeEnabled());
  const close=screen.getByRole("button",{name:"Close refresh"});
  expect(close).toHaveFocus();
  await user.tab({shift:true});
  expect(last).toHaveFocus();
  await user.tab();
  expect(close).toHaveFocus();
  await user.keyboard("{Escape}");
  expect(trigger).toHaveFocus();
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});

test("opens the Settings monitor by exact run URL and preserves the selected retained run",async()=>{
  const run={...activeRun,run_id:"fixture-monitor",run_type:"baseline",status:"completed",result_available:true,expires_at_utc:"2099-01-01T00:00:00Z"};
  mockApi({runs:[run]});
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>String(input).endsWith("/runs/"+run.run_id)?response(run):fallback(input,init));
  window.history.replaceState(null,"","/settings");
  const user=userEvent.setup();
  let app=render(<App/>);
  await user.click(await screen.findByText("Advanced Tools",{selector:"summary"}));
  await user.click(screen.getByRole("button",{name:"Run monitor"}));
  expect(window.location.pathname).toBe("/tools/simulation/monitor");
  expect(screen.getByRole("region",{name:"Run monitor"})).toHaveFocus();
  await user.click(screen.getByRole("button",{name:/Completed.*Baseline season simulation/}));
  expect(window.location.pathname).toBe("/tools/simulation/monitor/fixture-monitor");
  app.unmount();
  fetch.mockImplementation((input,init)=>String(input).includes("/runs?")?response([]):String(input).endsWith("/runs/"+run.run_id)?response(run):fallback(input,init));
  app=render(<App/>);
  expect(await screen.findByRole("heading",{name:"Run fixture-monitor"})).toBeVisible();
  await user.click(within(screen.getByRole("region",{name:"Run monitor"})).getByRole("button",{name:"Open results"}));
  expect(window.location.pathname).toBe("/league/baseline-evidence/fixture-monitor");
  window.history.back();
  await screen.findByRole("heading",{name:"Run fixture-monitor"});
  expect(fetch.mock.calls.some(([,init])=>init?.method==="POST" || init?.method==="DELETE")).toBe(false);
});

test.each([
  ["missing", null, "missing or no longer retained"],
  ["expired", {expires_at_utc:"2000-01-01T00:00:00Z"}, "has expired"],
  ["foreign", {snapshot_id:"other-snapshot"}, "belongs to a different snapshot"],
  ["incompatible", {run_type:"future_type"}, "type is incompatible"],
  ["mismatch", {run_id:"another-run"}, "identity does not match"],
])("rejects a %s exact monitor run without substituting history",async(id,override,reason)=>{
  mockApi({runs:[{...activeRun,run_id:"distractor",status:"completed",result_available:true}]});
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>String(input).endsWith("/runs/"+id)
    ? override===null?response({error:{code:"run_not_found",message:"No such run."}},404):response({...activeRun,status:"completed",run_id:id,expires_at_utc:"2099-01-01T00:00:00Z",...override})
    :fallback(input,init));
  window.history.replaceState(null,"","/tools/simulation/monitor/"+id);
  render(<App/>);
  const monitor=await screen.findByRole("region",{name:"Run monitor"});
  expect(await within(monitor).findByText(new RegExp(reason))).toBeVisible();
  expect(within(monitor).queryByRole("button",{name:"Open results"})).not.toBeInTheDocument();
  expect(fetch.mock.calls.every(([,init])=>!init?.method || init.method==="GET")).toBe(true);
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

test.each([true, false])("Playoff Race uses a separate on-demand observed projection (supported: %s)", async supported => {
  window.history.replaceState(null, "", "/league/playoff-race");
  mockApi();
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  const path = "/api/v1/analyses/observed-lineup-projection";
  fetch.mockImplementation((input, init) => String(input) === path
    ? supported ? response(outlook(snapshot)) : response({
      error: {code:"current_week_evidence_unresolved", message:"Verified lineup evidence unavailable."},
    }, 422)
    : fallback(input, init));
  render(<App/>);
  await userEvent.click(await screen.findByText("Projected season details",{selector:"summary"}));
  const button = await screen.findByRole("button",{name:"Project from saved lineup"});
  expect(fetch.mock.calls.some(([url])=>String(url)===path)).toBe(false);
  await userEvent.click(button);
  const panel = within(screen.getByRole("region",{name:"Observed-lineup season projection"}));
  expect(panel.getByText(/official shared forecast has separate eligibility/)).toBeVisible();
  if (supported) expect(await panel.findByText(/Champion in this projected season/)).toBeVisible();
  else {
    expect(await panel.findByText(/Verified lineup evidence unavailable/)).toBeVisible();
    expect(panel.queryByText(/Champion in this projected season/)).not.toBeInTheDocument();
  }
});

test.each([true, false])("My Team compares saved and legal projected starters when permitted: %s", async supported => {
  window.history.replaceState(null, "", "/my-team/overview");
  localStorage.removeItem(`war-room-manager:${snapshot.league_id}:${snapshot.season}`);
  mockApi({managers: {snapshot_id: snapshot.snapshot_id, default_team_id: 1, unresolved_owner_count: 0,
    choices: [{manager_id: "manager", display_name: "Manager", team_id: 1, is_primary: true}]}});
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  const path = `/api/v1/snapshots/${snapshot.snapshot_id}/teams/1/weekly-lineup`;
  fetch.mockImplementation((input, init) => {
    if (String(input) !== path) return fallback(input, init);
    if (!supported) return response({error: {message: "Lineup lock evidence is unavailable."}}, 422);
    return response({
      snapshot_id: snapshot.snapshot_id, canonical_sha256: snapshot.canonical_sha256,
      team_id: 1, scoring_week: snapshot.first_simulation_week,
      matchup_period_id: snapshot.matchup_periods[0].matchup_period_id,
      retrieval_finished_at_utc: snapshot.retrieval_finished_at_utc,
      saved_starters: [{player_id: 101, lineup_slot_id: 2, projected_points: 10}],
      projected_starters: [{player_id: 202, lineup_slot_id: 2, projected_points: 14}],
      saved_projected_points: 10, optimized_projected_points: 14,
    });
  });
  render(<App/>);
  const lineup = within(await screen.findByRole("region", {name: "Weekly lineup decision"}));
  expect(within(screen.getByRole("heading",{name:"My Team",level:1}).closest("header")!).getByText(/Snapshot retrieved/)).toBeVisible();
  if (supported) {
    expect(await lineup.findByText("Projected starts: Player 202.")).toBeVisible();
    expect(lineup.getByText("Projected sits: Sanitized Player.")).toBeVisible();
    await userEvent.click(lineup.getByText("Legal lineup comparison and evidence"));
    expect(lineup.getByRole("table", {name: /Legal projected lineup.*14.00/})).toBeVisible();
  } else {
    expect(await lineup.findByText(/Lineup guidance unavailable.*Lineup lock evidence/)).toBeVisible();
    expect(lineup.queryByRole("table")).not.toBeInTheDocument();
  }
  expect(fetch.mock.calls.find(([url]) => String(url) === path)?.[1]?.method).not.toBe("POST");
});

test("opens a bookmarked archive year and restores it with browser Back", async () => {
  const team = { team_id: 1, team_name: "Archived Harbor", final_rank: 1,
    regular_season: { wins: 1, losses: 0, ties: 0, points_for: 12, points_against: 0 } };
  mockApi({ snapshots: [], runs: [], history: {
    league_id: 42, source: { revision: "a".repeat(40), sha256: "b".repeat(64) },
    seasons: [2024, 2025].map(season => ({ season, champion_team_id: 1, teams: [team], matchups: [] })),
  } });
  window.history.replaceState(null, "", "/history/seasons/2024");
  const user = userEvent.setup();
  const app = render(<App />);
  expect(await screen.findByRole("heading", { name: "2024 champion" })).toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", { name: "Season" }), "2025");
  expect(window.location.pathname).toBe("/history/seasons/2025");
  window.history.back();
  expect(await screen.findByRole("heading", { name: "2024 champion" })).toBeInTheDocument();
  window.history.forward();
  expect(await screen.findByRole("heading", { name: "2025 champion" })).toBeInTheDocument();
  app.unmount();
  render(<App />);
  expect(await screen.findByRole("heading", { name: "2025 champion" })).toBeInTheDocument();
});

test("moves keyboard focus to the destination after mobile navigation", async () => {
  mockApi();
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole("heading", {name:snapshot.league_name! });
  await user.click(screen.getByRole("button", { name: "Open navigation" }));
  const navigation = screen.getByLabelText("Mobile primary navigation");
  await user.click(within(navigation).getByRole("button", { name: "Transactions" }));
  expect(await screen.findByRole("heading", { name: "Transactions" })).toBeInTheDocument();
  expect(screen.getByRole("main")).toHaveFocus();
});

test("resolves archive seasons by the selected manager identity, including co-owners", async () => {
  const team = { team_id: 14, team_name: "Archived Harbor", final_rank: 1,
    regular_season: { wins: 3, losses: 0, ties: 0, points_for: 12, points_against: 0 } };
  const key = `war-room-manager:${snapshot.league_id}:${snapshot.season}`;
  localStorage.removeItem(key);
  mockApi({
    managers: { snapshot_id: snapshot.snapshot_id, default_team_id: 1, unresolved_owner_count: 0,
      choices: [
        { manager_id: "manager-a", display_name: "Avery", team_id: 1, is_primary: true },
        { manager_id: "manager-b", display_name: "Blair", team_id: 1, is_primary: false },
      ] },
    history: { league_id: snapshot.league_id, source: { revision: "a".repeat(40) },
      seasons: [
        { season: 2024, champion_team_id: 14, teams: [{ ...team, manager_ids: ["manager-a"] }], matchups: [] },
        { season: 2025, champion_team_id: 14, teams: [{ ...team, manager_ids: ["manager-a", "manager-b"] }], matchups: [] },
        { season: 2026, champion_team_id: 14, teams: [
          { ...team, manager_ids: ["manager-a", "manager-b"] },
          { ...team, team_id: 15, team_name: "Archived Union", final_rank: 2, manager_ids: ["manager-b"] },
        ], matchups: [] },
      ] },
  });
  window.history.replaceState(null, "", "/history/seasons/2025");
  const user = userEvent.setup();
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Avery in 2025" })).toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", { name: "Manager perspective" }), JSON.stringify(["manager-b", 1]));
  expect(screen.getByRole("heading", { name: "Blair in 2025" })).toBeInTheDocument();
  expect(screen.getByText("Shared team. These are this team's results for the season.")).toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", { name: "Season" }), "2024");
  expect(screen.getByText(/no team mapping/)).toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", { name: "Season" }), "2026");
  expect(screen.getByText(/lists this manager on multiple teams/)).toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Standings"}));
  expect(within(screen.getByRole("table", { name: "Final standings" })).getByText("Archived Union")).toBeInTheDocument();
  expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id);
  localStorage.removeItem(key);
});

function withSavedWeekSeven(...games:readonly (readonly [number,number,number])[]) {
  return {...snapshot,live_scoring:{current_scoring_period:8},
    matchup_periods:[...snapshot.matchup_periods,{matchup_period_id:7,scoring_weeks:[7],phase:"regular_season"}],
    matchups:[...snapshot.matchups,...games.map(([matchup_id,home_team_id,away_team_id])=>({
      matchup_id,home_team_id,away_team_id,matchup_period_id:7,entry_status:"scheduled",bracket_type:null,
    }))],
  };
}

test("browses verified results and scheduled pairings without mixing their scores", async () => {
  mockApi({
    detail: withSavedWeekSeven([17,1,2]),
    leagueResults: [{
      snapshot_id: snapshot.snapshot_id, source_id: "fixture", matchup_period_id: 7, scoring_weeks: [7],
      results: [{ matchup_id: 17, home_team_id: 1, away_team_id: 2, home_score: 0, away_score: 20.25, winner: "AWAY" }],
    }],
  });
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole("heading", {name:snapshot.league_name! });
  await user.click(screen.getByRole("button",{name:"League Overview"}));
  await user.click(screen.getByRole("button", { name: "All matchups" }));
  const picker = await screen.findByRole("combobox", { name: "Matchup period" });
  expect(picker).toHaveValue("8");
  expect(screen.getByRole("region", { name: "League scoreboard" })).toBeInTheDocument();
  await user.selectOptions(picker, await within(picker).findByRole("option", { name: "Week 7" }));
  expect(screen.getByText("0.00")).toBeInTheDocument();
  await user.selectOptions(picker, "8");
  expect(screen.queryByText("Sunday Union · 20.25")).not.toBeInTheDocument();
});

test("Matchups separates partial multiweek games, explicit byes and remaining pairings without submitting analysis",async()=>{
  window.history.replaceState(null,"","/league/matchups");
  mockApi({detail:{...snapshot,first_simulation_week:3,
    live_scoring:{current_scoring_period:8,last_fully_completed_period:7,partial_week_simulation_required:true},
    matchup_periods:[{matchup_period_id:8,scoring_weeks:[7,8],phase:"regular_season"},
      {matchup_period_id:9,scoring_weeks:[9],phase:"regular_season"}],
    matchups:[snapshot.matchups[0],{...snapshot.matchups[1],entry_status:"bye",away_team_id:null},
      {...snapshot.matchups[0],matchup_id:3,matchup_period_id:9}]},
  });
  const user=userEvent.setup();
  render(<App/>);
  expect(await screen.findByText("Partial · final score pending")).toBeVisible();
  expect(screen.getAllByText("Bye",{exact:true}).length).toBeGreaterThan(0);
  expect(screen.getByText(/Final scores cover the entire matchup period/)).toBeVisible();
  const picker=screen.getByRole("combobox",{name:"Matchup period"});
  await user.selectOptions(picker,"9");
  expect(await screen.findByText("Scheduled",{exact:true})).toBeVisible();
  expect(screen.queryByText("Partial · final score pending")).not.toBeInTheDocument();
  expect(vi.mocked(fetch).mock.calls.some(([,options])=>options?.method && options.method!=="GET")).toBe(false);
});

test.each(["compatible", "season-blocked", "wrong-week", "wrong-period", "omitted-period", "null-period"])(
  "My Matchup requires compatible saved lineup evidence (%s)", async evidence => {
  window.history.replaceState(null,"","/league/matchups/my-team");
  const week=snapshot.first_simulation_week;
  const weekly=evidence==="season-blocked" ? {
    capabilities:[{capability:"season_simulation",status:"unsupported",source_id:null,detail:"Advancement unknown"}],
    matchup_periods:snapshot.matchup_periods.map(p=>({...p,phase:"postseason"})),
    matchups:snapshot.matchups.map(m=>({...m,bracket_type:"championship"})),
  } : {};
  mockApi({detail:{...snapshot,...weekly,live_scoring:{current_scoring_period:week,supported_simulation_week:week,
    next_fully_unplayed_period:week,weeks:[{scoring_week:week,status:"unplayed"}]}},
    managers:{snapshot_id:snapshot.snapshot_id,default_team_id:1,choices:[
      {manager_id:"manager",display_name:"Manager",team_id:1,is_primary:true},
    ]}});
  const fetch=vi.mocked(globalThis.fetch), fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>{
    const match=String(input).match(/teams\/(\d+)\/weekly-lineup$/);
    if(!match)return fallback(input,init);
    const team_id=Number(match[1]);
    const periodId=snapshot.matchup_periods[0].matchup_period_id;
    const otherTeam=team_id!==1;
    const periodEvidence=otherTeam && evidence==="omitted-period" ? {} : {
      matchup_period_id:otherTeam && evidence==="wrong-period" ? periodId+1 :
        otherTeam && evidence==="null-period" ? null : periodId,
    };
    return response({snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,
      ...periodEvidence,team_id,scoring_week:otherTeam && evidence==="wrong-week"?week-1:week,
      retrieval_finished_at_utc:snapshot.retrieval_finished_at_utc,
      saved_projected_points:team_id===1?121.25:109.5,optimized_projected_points:team_id===1?124:110,
      saved_starters:[],projected_starters:[]});
  });
  render(<App/>);
  if (evidence==="compatible" || evidence==="season-blocked") {
    const totals=await screen.findByRole("table",{name:"Verified pregame lineup totals by team"});
    expect(within(totals).getByText("124.00")).toBeVisible();
    expect(within(totals).getByText("110.00")).toBeVisible();
  } else {
    expect(await screen.findByText("A compatible projection for both teams is unavailable.")).toBeVisible();
    expect(screen.queryByRole("table",{name:"Verified pregame lineup totals by team"})).not.toBeInTheDocument();
    expect(screen.queryByText("Saved lineup projection")).not.toBeInTheDocument();
  }
});

test("My Schedule reports a multiweek tie with points for and against from the manager's seat",async()=>{
  window.history.replaceState(null,"","/league/matchups/schedule");
  const detail=withSavedWeekSeven([17,2,1]);
  mockApi({detail:{...detail,matchup_periods:detail.matchup_periods.map(period=>period.matchup_period_id===7
    ? {...period,scoring_weeks:[6,7]}:period)},
    managers:{snapshot_id:snapshot.snapshot_id,default_team_id:1,choices:[
      {manager_id:"manager",display_name:"Manager",team_id:1,is_primary:true},
    ]},
    leagueResults:[{snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:7,scoring_weeks:[6,7],
      results:[{matchup_id:17,home_team_id:2,away_team_id:1,home_score:90,away_score:100,winner:"TIE"}]}]});
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByRole("button",{name:"Completed"}));
  const schedule=within(screen.getByRole("region",{name:"Manager schedule"}));
  const row=schedule.getByRole("row",{name:/Multiweek total/});
  expect(within(row).getAllByRole("cell").map(cell=>cell.textContent)).
    toEqual(["@ Sunday Union","Final · reconciled","Tie","100.00","90.00"]);
  const strip=within(screen.getByRole("list",{name:"Observed results by period"}));
  await user.click(strip.getByRole("button",{name:/Tie, Sunday Union/}));
  expect(screen.getByRole("region",{name:"My team matchups"})).toBeVisible();
});

test("remembers a manager perspective without changing the active snapshot", async () => {
  const key = `war-room-manager:${snapshot.league_id}:${snapshot.season}`;
  localStorage.removeItem(key);
  mockApi({ detail: { ...snapshot, live_scoring: { current_scoring_period: 8 } },
    managers: { snapshot_id: snapshot.snapshot_id, unresolved_owner_count: 1, default_team_id: 2,
    choices: [
      { manager_id: "manager-a", display_name: "Avery", team_id: 1, is_primary: true },
      { manager_id: "manager-b", display_name: "Blair", team_id: 2, is_primary: true },
    ] } });
  const user = userEvent.setup();
  const app = render(<App />);
  await screen.findByRole("heading", {name:snapshot.league_name! });
  const selector = await screen.findByRole("combobox", { name: "Manager perspective" });
  const value = JSON.stringify(["manager-a", 1]);
  expect(within(screen.getByRole("banner",{name:"FantasyOS"})).getByRole("combobox",{ name: "Manager perspective" })).toBe(selector);
  expect(selector).toHaveValue(JSON.stringify(["manager-b", 2]));
  await user.selectOptions(selector, value);
  expect(screen.getByRole("region",{name:"Manager action center"})).toBeVisible();
  expect(screen.getByRole("heading", { name: "North Harbor" })).toBeInTheDocument();
  expect(within(screen.getByRole("region",{name:"Headline metrics"})).getByText("Title odds")).toBeVisible();
  expect(within(screen.getByRole("region",{name:"Current matchup"})).getByText("Red Zone Club")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "View team roster" }));
  expect(await screen.findByText("Sanitized Player")).toBeInTheDocument();
  expect(await screen.findByRole("combobox", { name: "Manager perspective" })).toHaveValue(value);
  await user.click(screen.getByRole("button", { name: "Home" }));
  expect(await screen.findByRole("combobox", { name: "Manager perspective" })).toHaveValue(value);
  await user.click(screen.getByRole("button", { name: "View my matchups" }));
  expect(screen.getByRole("heading", { name: "Matchups" })).toBeInTheDocument();
  expect(window.location.pathname).toBe("/league/matchups/my-team");
  const matches = screen.getByRole("region", { name: "My team matchups" });
  expect(within(matches).getByText("Red Zone Club")).toBeVisible();
  expect(within(matches).queryByText("Sunday Union")).not.toBeInTheDocument();
  await user.click(within(matches).getByRole("button", { name: "View all league matchups" }));
  expect(screen.getByRole("region", { name: "League scoreboard" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Explore roster moves" })).not.toBeInTheDocument();
  expect(window.location.pathname).toBe("/league/matchups");
  window.history.back();
  expect(await screen.findByRole("region", { name: "My team matchups" })).toBeVisible();
  expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id);
  app.unmount();
  render(<App />);
  expect(await screen.findByRole("combobox", { name: "Manager perspective" })).toHaveValue(value);
  localStorage.removeItem(key);
});

test("a reopened personal matchup view filters verified scores as the manager changes", async () => {
  window.history.replaceState(null, "", "/league/matchups/my-team");
  const key = `war-room-manager:${snapshot.league_id}:${snapshot.season}`;
  localStorage.removeItem(key);
  mockApi({
    detail: withSavedWeekSeven([17,1,3],[18,2,4]),
    managers: { snapshot_id: snapshot.snapshot_id, unresolved_owner_count: 0, default_team_id: 1,
      choices: [
        { manager_id: "manager-a", display_name: "Avery", team_id: 1, is_primary: true },
        { manager_id: "manager-b", display_name: "Blair", team_id: 2, is_primary: true },
      ] },
    leagueResults: [{
      snapshot_id: snapshot.snapshot_id, source_id: "fixture", matchup_period_id: 7, scoring_weeks: [7],
      results: [
        { matchup_id: 17, home_team_id: 1, away_team_id: 3, home_score: 0, away_score: 20.25, winner: "AWAY" },
        { matchup_id: 18, home_team_id: 2, away_team_id: 4, home_score: 30, away_score: 10, winner: "HOME" },
      ],
    }],
  });
  const user = userEvent.setup();
  render(<App />);
  const picker = await screen.findByRole("combobox", { name: "Matchup period" });
  await user.selectOptions(picker, await within(picker).findByRole("option", { name: "Week 7" }));
  const region = screen.getByRole("region", {name: "My team matchups"});
  expect(await within(region).findByText("0.00")).toBeVisible();
  expect(within(region).queryByText("Sunday Union")).not.toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", {name: "Manager perspective"}), JSON.stringify(["manager-b", 2]));
  expect(within(region).getByText("Sunday Union")).toBeVisible();
  expect(within(region).queryByText("0.00")).not.toBeInTheDocument();
  expect(window.location.pathname).toBe("/league/matchups/my-team");
  const beforeNavigation = vi.mocked(fetch).mock.calls.length;
  await user.click(within(region).getByRole("button", { name: "Explore roster moves" }));
  expect(await screen.findByRole("heading", { name: "Transactions" })).toBeVisible();
  expect(window.location.pathname).toBe("/transactions");
  expect(within(screen.getByRole("article").querySelector("header")!).getByText("Sunday Union")).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Manager perspective" })).toHaveValue(JSON.stringify(["manager-b", 2]));
  expect(screen.getByText(`Analysis horizon for this snapshot: weeks ${snapshot.first_simulation_week}–${snapshot.final_simulation_week}.`)).toBeVisible();
  expect(screen.getByText(/Snapshot retrieved/).querySelector("time")).toHaveAttribute(
    "datetime", new Date(snapshot.retrieval_finished_at_utc).toISOString(),
  );
  expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id);
  expect(vi.mocked(fetch).mock.calls.slice(beforeNavigation).some(([url, init]) =>
    String(url).includes("/runs/") && init?.method === "POST",
  )).toBe(false);
  window.history.back();
  expect(await screen.findByRole("region", { name: "My team matchups" })).toBeVisible();
  localStorage.removeItem(key);
});

test("opens the matching historical bracket without changing the active snapshot", async () => {
  const records = {
    league_id: snapshot.league_id,
    source: { revision: "a".repeat(40), sha256: "b".repeat(64) },
    seasons: [2025, 2026].map(season => ({
      season, champion_team_id: 1, matchups: [],
      teams: [{ team_id: 1, team_name: "Archived Harbor", final_rank: 1,
        regular_season: { wins: 1, losses: 0, ties: 0, points_for: 12, points_against: 0 } }],
    })),
  };
  mockApi({
    history: records, detail: withSavedWeekSeven([17,1,2]),
    leagueResults: [{
      snapshot_id: snapshot.snapshot_id, source_id: "fixture", matchup_period_id: 7, scoring_weeks: [7],
      results: [{ matchup_id: 17, home_team_id: 1, away_team_id: 2, home_score: 0, away_score: 20.25, winner: "AWAY" }],
    }],
  });
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole("heading", {name:snapshot.league_name!});
  await user.click(screen.getByRole("button",{name:"League Overview"}));
  await user.click(screen.getByRole("button",{name:"League Activity"}));
  expect(await screen.findByText("Red Zone Club at North Harbor")).toBeInTheDocument();
  const resultsTable = within(await screen.findByRole("table", { name: "Week 7 results" }));
  expect(resultsTable.getByText("North Harbor · 0")).toBeInTheDocument();
  expect(resultsTable.getByText("Sunday Union · 20.25")).toBeInTheDocument();
  await user.click(await screen.findByRole("button", { name: "View 2025 championship bracket" }));
  expect(await screen.findByRole("heading", { name: "Championship bracket" })).toHaveFocus();
  expect(screen.getByRole("combobox", { name: "Season" })).toHaveValue("2025");
  expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id);
});

test("keeps history for a different league out of the current league overview", async () => {
  mockApi({ history: { league_id: 99, seasons: [] } });
  render(<App />);
  await screen.findByRole("heading", {name:snapshot.league_name!});
  await userEvent.setup().click(screen.getByRole("button",{name:"League Overview"}));
  await userEvent.setup().click(screen.getByRole("button",{name:"League Activity"}));
  expect(await screen.findByText("No earlier completed season is available for this league.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /championship bracket/i })).not.toBeInTheDocument();
});

test("groups existing workspaces and keeps the archive reachable without snapshots", async () => {
  mockApi({ snapshots: [], runs: [] });
  render(<App />);
  await screen.findByRole("heading", { name: "No league data yet" });
  const nav = within(screen.getByRole("navigation",{name:"Primary navigation"}));
  expect(nav.getAllByRole("button").map(button=>button.textContent)).toEqual(["Home","My Team","Transactions","Mock Draft","League Overview","Matchups","Playoff Race","Season Archive","Record Book","Settings"]);
  expect(screen.queryByRole("navigation",{name:"Supporting views"})).not.toBeInTheDocument();
  await userEvent.setup().click(nav.getByRole("button",{name:"Mock Draft"}));
  expect(await screen.findByRole("heading",{name:"Offline mock draft"})).toBeVisible();
  await userEvent.setup().click(nav.getByRole("button",{name:"Season Archive"}));
  expect(await screen.findByText("CGL history is not configured.")).toBeInTheDocument();
});

test("ranks completed season records with ties and links to the filtered year", async () => {
  const team = (team_id: number, wins: number, points_for: number) => ({
    team_id, team_name:`Team ${team_id}`, final_rank:team_id, manager_ids:[],
    regular_season:{wins, losses:14-wins, ties:0, points_for, points_against:120},
  });
  mockApi({ snapshots:[], runs:[], history:{
    league_id:42, source:{revision:"a".repeat(40),sha256:"b".repeat(64)},
    seasons:[
      { season:2024, champion_team_id:1, teams:[team(1,9,100),team(2,9,110),team(3,8,130)], matchups:[] },
      { season:2025, champion_team_id:4, teams:[team(4,10,125),team(5,7,115),team(6,7,95),team(7,1,250)], matchups:[] },
    ],
  }});
  const user = userEvent.setup();
  render(<App/>);
  await user.click(screen.getByRole("button",{name:"Record Book"}));
  expect(window.location.pathname).toBe("/history/records");
  const wins = await screen.findByRole("table",{name:"Most regular-season wins"});
  expect(within(wins).getAllByRole("row").slice(1).map(row=>within(row).getAllByRole("cell")[0].textContent))
    .toEqual(["1","2","2","4","5","5"]);
  const scores = screen.getByRole("table",{name:"Most regular-season points"});
  expect(within(scores).getAllByRole("rowheader")[0]).toHaveTextContent("Team 7");
  await user.selectOptions(screen.getByRole("combobox",{name:"Season"}),"2024");
  expect(within(wins).queryByRole("rowheader",{name:"Team 4"})).not.toBeInTheDocument();
  expect(within(wins).getAllByRole("row").slice(1).map(row=>within(row).getAllByRole("cell")[0].textContent))
    .toEqual(["1","1","3"]);
  await user.click(within(wins).getByRole("button",{name:"View 2024 standings for Team 1"}));
  expect(await screen.findByRole("heading",{name:"2024 final standings"})).toBeInTheDocument();
  expect(window.location.pathname).toBe("/history/seasons/2024/standings");
});

test("loads the source-backed overview without fabricating analytics", async()=>{ mockApi(); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); await userEvent.setup().click(screen.getByRole("button",{name:"League Overview"})); expect(await screen.findByRole("heading",{name:"League Overview"})).toBeInTheDocument(); expect(screen.queryByRole("region",{name:"Playoff Race"})).not.toBeInTheDocument(); expect(screen.getByRole("heading",{name:"Current league standings"})).toBeInTheDocument(); expect(screen.queryByText("Championship probability")).not.toBeInTheDocument(); expect(screen.getByText("1 active")).toBeInTheDocument(); });
test("selects and persists another snapshot detail", async()=>{ const user=userEvent.setup(); const second={...snapshot,snapshot_id:"snapshot-beta",league_name:"Second Sanitized League",teams:[]}; vi.spyOn(globalThis,"fetch").mockImplementation((input)=>{ const url=String(input); if(url.includes("/health"))return response(health); if(url.endsWith("/snapshots"))return response([snapshot,second]); if(url.includes("snapshot-beta"))return response(second); if(url.includes("snapshot-alpha"))return response(snapshot); if(url.includes("/runs"))return response([]); throw new Error(url); }); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); await openSnapshots(user);await user.selectOptions(screen.getByRole("combobox",{name:"Active snapshot"}),"snapshot-beta");await user.keyboard("{Escape}"); expect(await screen.findByText("Second Sanitized League", {selector: "header strong"})).toBeInTheDocument(); expect(localStorage.getItem("war-room-snapshot")).toBe("snapshot-beta"); });
test("latest snapshot response wins a rapid selection race", async()=>{ const beta={...snapshot,snapshot_id:"snapshot-beta",league_name:"Slow Beta"}; const gamma={...snapshot,snapshot_id:"snapshot-gamma",league_name:"Fast Gamma"}; let resolveBeta:(value:Response)=>void=()=>{}; const betaResponse=new Promise<Response>(resolve=>{resolveBeta=resolve;}); vi.spyOn(globalThis,"fetch").mockImplementation((input)=>{ const url=String(input); if(url.includes("/health"))return response(health); if(url.endsWith("/snapshots"))return response([snapshot,beta,gamma]); if(url.includes("snapshot-alpha"))return response(snapshot); if(url.includes("snapshot-beta"))return betaResponse; if(url.includes("snapshot-gamma"))return response(gamma); if(url.includes("/runs"))return response([]); throw new Error(url); }); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); await openSnapshots(userEvent.setup());const selector=screen.getByRole("combobox",{name:"Active snapshot"}); fireEvent.change(selector,{target:{value:"snapshot-beta"}}); fireEvent.change(selector,{target:{value:"snapshot-gamma"}}); expect(await screen.findByText("Fast Gamma", {selector: "header strong"})).toBeInTheDocument(); resolveBeta(new Response(JSON.stringify(beta),{headers:{"Content-Type":"application/json"}})); await waitFor(()=>expect(screen.queryByRole("heading",{name:"Slow Beta"})).not.toBeInTheDocument()); expect(localStorage.getItem("war-room-snapshot")).toBe("snapshot-gamma"); });
test("unmount aborts effect-owned requests", ()=>{ const signals:AbortSignal[]=[]; vi.spyOn(globalThis,"fetch").mockImplementation((_input,init)=>{ if(init?.signal)signals.push(init.signal); return new Promise(()=>{}); }); const {unmount}=render(<App/>); unmount(); expect(signals.length).toBeGreaterThan(0); expect(signals.every(signal=>signal.aborted)).toBe(true); });
test("navigates by keyboard to the final-state Trade Lab", async()=>{ mockApi(); const user=userEvent.setup(); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); await user.click(screen.getByRole("button",{name:"Transactions"})); const trade=screen.getByRole("button",{name:"Trade Analyzer"}); trade.focus(); await user.keyboard("{Enter}"); expect(screen.getByRole("heading",{name:/Build the exchange/})).toBeInTheDocument(); expect(screen.getByText(/No ESPN roster changes/)).toBeInTheDocument(); });
test("navigates to the functional Simulation Center",async()=>{mockApi({runs:[]});const user=userEvent.setup();render(<App/>);await screen.findByRole("heading", {name:snapshot.league_name!});await user.click(screen.getByRole("button",{name:"Open run operations"}));expect(screen.getByRole("heading",{name:"Simulation Center"})).toBeInTheDocument();expect(screen.getByRole("button",{name:"Submit baseline"})).toBeInTheDocument();expect(screen.queryByText(/intentionally non-operational/)).not.toBeInTheDocument()});
test("keeps one theme and persists accessible sidebar collapse",async()=>{
  mockApi();
  const user=userEvent.setup();
  localStorage.setItem("war-room-theme","light");
  const app=render(<App/>);
  await screen.findByRole("heading",{name:snapshot.league_name!});
  expect(screen.queryByRole("button",{name:/Use .* theme/})).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Collapse sidebar"}));
  expect(screen.getByRole("button",{name:"Expand sidebar"})).toHaveAttribute("aria-expanded","false");
  app.unmount();
  render(<App/>);
  expect(screen.getByRole("button",{name:"Expand sidebar"})).toHaveAttribute("aria-expanded","false");
  await user.click(screen.getByRole("button",{name:"Settings"}));
  await user.click(screen.getByRole("button",{name:"Simulation Center"}));
  expect(window.location.pathname).toBe("/tools/simulation");
});
test("renders empty snapshot state",async()=>{ mockApi({snapshots:[]}); render(<App/>); expect(await screen.findByRole("heading",{name:"No league data yet"})).toBeInTheDocument(); });
test("publishes a configured ESPN profile without exposing credentials",async()=>{const user=userEvent.setup();let statusCalls=0;vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{const url=String(input);if(url.includes("/health"))return response(health);if(url.endsWith("/snapshots"))return response([]);if(url.includes("/runs"))return response([]);if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",league_id:42,season:2026,credential_mode:"private_credentials_configured",manual_rule_configuration_available:false});if(url.endsWith("/refreshes/current"))return response(null);if(url.endsWith("/refreshes")&&init?.method==="POST")return response({api_schema_version:"1.0",refresh_id:"refresh-1",status:"queued",created_at_utc:"2026-10-31T12:00:00Z"},202);if(url.endsWith("/refreshes/refresh-1")){statusCalls++;return response({api_schema_version:"1.0",refresh_id:"refresh-1",status:"completed",stage:"completed",league_id:42,season:2026,first_simulation_week:8,created_at_utc:"2026-10-31T12:00:00Z",started_at_utc:"2026-10-31T12:00:01Z",finished_at_utc:"2026-10-31T12:00:02Z",snapshot_id:snapshot.snapshot_id,publication_committed:true,error_code:null,error_message:null})}if(url.endsWith("/refreshes/refresh-1/result"))return response({api_schema_version:"1.0",refresh:{api_schema_version:"1.0",refresh_id:"refresh-1",status:"completed",stage:"completed",league_id:42,season:2026,first_simulation_week:8,created_at_utc:"2026-10-31T12:00:00Z",started_at_utc:"2026-10-31T12:00:01Z",finished_at_utc:"2026-10-31T12:00:02Z",snapshot_id:snapshot.snapshot_id,publication_committed:true,error_code:null,error_message:null},snapshot,validation_findings:["Teams reconciled: 8"],unresolved_capabilities:[]});throw new Error(url)});render(<App/>);await screen.findByRole("heading",{name:"No league data yet"});await user.click(screen.getAllByRole("button",{name:"Refresh ESPN league"})[0]);expect(await screen.findByText("FantasyOS checks the current league state and which analyses it supports.")).toBeInTheDocument();expect(screen.queryByText(/cookie|token/i)).not.toBeInTheDocument();await user.click(screen.getByRole("button",{name:"Refresh now"}));expect(await screen.findByRole("heading", {name:snapshot.league_name!},{timeout:2500})).toBeInTheDocument();expect(statusCalls).toBeGreaterThan(0);expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id)});
test("requests automatic boundary detection without a manual override",async()=>{const user=userEvent.setup();let submitted:unknown;vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{const url=String(input);if(url.includes("/health"))return response(health);if(url.endsWith("/snapshots"))return response([]);if(url.includes("/runs"))return response([]);if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",league_id:42,season:2026,credential_mode:"public",manual_rule_configuration_available:false});if(url.endsWith("/refreshes/current"))return response(null);if(url.endsWith("/refreshes")&&init?.method==="POST"){submitted=JSON.parse(String(init.body));return response({api_schema_version:"1.0",refresh_id:"refresh-auto",status:"queued",created_at_utc:"2026-10-31T12:00:00Z"},202)}if(url.endsWith("/refreshes/refresh-auto"))return new Promise(()=>{});throw new Error(url)});render(<App/>);await screen.findByRole("heading",{name:"No league data yet"});await user.click(screen.getAllByRole("button",{name:"Refresh ESPN league"})[0]);await screen.findByText("FantasyOS checks the current league state and which analyses it supports.");expect(screen.queryByRole("spinbutton",{name:"Manual first unstarted scoring week"})).not.toBeInTheDocument();await user.click(screen.getByRole("button",{name:"Refresh now"}));await waitFor(()=>expect(submitted).toMatchObject({first_simulation_week:null}));});
test("closes and rediscovers an active server refresh without cancelling it",async()=>{const user=userEvent.setup();const active={api_schema_version:"1.0",refresh_id:"active-refresh",status:"running",stage:"retrieving_and_validating",league_id:42,season:2026,first_simulation_week:8,created_at_utc:"2026-10-31T12:00:00Z",started_at_utc:"2026-10-31T12:00:01Z",finished_at_utc:null,snapshot_id:null,publication_committed:false,error_code:null,error_message:null};let discovery=0,cancelled=false;vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{const url=String(input);if(url.includes("/health"))return response(health);if(url.endsWith("/snapshots"))return response([]);if(url.includes("/runs"))return response([]);if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",league_id:42,season:2026,credential_mode:"public",manual_rule_configuration_available:false});if(url.endsWith("/refreshes/current")){discovery++;return response(active)}if(url.endsWith("/refreshes/active-refresh/cancel")&&init?.method==="POST"){cancelled=true;return response({...active,status:"cancel_requested"})}if(url.endsWith("/refreshes/active-refresh"))return new Promise(()=>{});throw new Error(url)});render(<App/>);await screen.findByRole("heading",{name:"No league data yet"});await user.click(screen.getAllByRole("button",{name:"Refresh ESPN league"})[0]);expect(await screen.findByText("running")).toBeInTheDocument();await user.click(screen.getByRole("button",{name:"Close refresh"}));expect(screen.queryByRole("dialog",{name:"Refresh ESPN league"})).not.toBeInTheDocument();expect(cancelled).toBe(false);await user.click(screen.getAllByRole("button",{name:"Refresh ESPN league"})[0]);expect(await screen.findByText("running")).toBeInTheDocument();expect(discovery).toBeGreaterThanOrEqual(2)});
test("renders a disconnected state and retries",async()=>{ vi.spyOn(globalThis,"fetch").mockRejectedValue(new TypeError("offline")); render(<App/>); expect(await screen.findByRole("heading",{name:"Reconnect FantasyOS"})).toBeInTheDocument(); expect(screen.getByRole("button",{name:/try again/i})).toBeInTheDocument(); });
test("renders typed API errors without fabricated data",async()=>{ vi.spyOn(globalThis,"fetch").mockImplementation((input)=>String(input).includes("health") ? response(health) : response({api_schema_version:"1.0",error:{code:"snapshot_store_error",message:"Snapshot store unavailable.",category:"storage",context:{}}},503)); render(<App/>); expect(await screen.findByText("Snapshot store unavailable.")).toBeInTheDocument(); expect(screen.queryByText("North Harbor")).not.toBeInTheDocument(); });
test("falls back from a deleted persisted snapshot",async()=>{ localStorage.setItem("war-room-snapshot","deleted"); mockApi(); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id); });
test("core shell has no detectable accessibility violations",async()=>{ mockApi(); const {container}=render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); const result=await axe.run(container); expect(result.violations).toEqual([]); });
test("context drawer receives focus and restores it on escape",async()=>{ mockApi(); const user=userEvent.setup(); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); const trigger=screen.getByRole("button",{name:"Open league context"}); await user.click(trigger); expect(screen.getByRole("button",{name:"Close league context"})).toHaveFocus(); await user.keyboard("{Escape}"); expect(trigger).toHaveFocus(); });
test("context drawer traps focus, makes the background inert, and restores focus",async()=>{mockApi();const user=userEvent.setup();const{container}=render(<App/>);await screen.findByRole("heading", {name:snapshot.league_name!});const trigger=screen.getByRole("button",{name:"Open league context"});await user.click(trigger);const close=screen.getByRole("button",{name:"Close league context"});expect(document.querySelector("#main-content")).toHaveProperty("inert",true);await user.tab();expect(screen.getByText("Saved snapshots")).toHaveFocus();await user.keyboard("{Shift>}{Tab}{/Shift}");expect(close).toHaveFocus();fireEvent.click(container.querySelector(".scrim")!);expect(document.querySelector("#main-content")).toHaveProperty("inert",false);expect(trigger).toHaveFocus()});
test("responsive menu exposes reconciled navigation and restores focus",async()=>{ mockApi(); const user=userEvent.setup(); render(<App/>); await screen.findByRole("heading", {name:snapshot.league_name!}); const trigger=screen.getByRole("button",{name:"Open navigation"}); await user.click(trigger); expect(screen.getByLabelText("Mobile primary navigation")).toBeInTheDocument(); const links = within(screen.getByRole("dialog",{name:"Mobile primary navigation"})); expect(links.getByRole("button",{name:"Transactions"})).toBeInTheDocument(); expect(within(links.getByRole("group",{name:"History"})).getByRole("button",{name:"Season Archive"})).toBeInTheDocument(); expect(within(links.getByRole("group",{name:"League"})).getByRole("button",{name:"Matchups"})).toBeInTheDocument(); expect(screen.getByRole("button",{name:"Close navigation"})).toHaveFocus(); await user.keyboard("{Escape}"); expect(trigger).toHaveFocus(); });
test("snapshot changes isolate observed league records",async()=>{ const user=userEvent.setup(); const other={...snapshot,snapshot_id:"snapshot-other",league_id:99,league_name:"Other League",teams:[{...snapshot.teams[2],team_id:3,display_name:"Other Default",standing:1},{...snapshot.teams[1],team_id:2,display_name:"Unrelated Two",standing:2}]}; vi.spyOn(globalThis,"fetch").mockImplementation((input)=>{const url=String(input);if(url.includes("/health"))return response(health);if(url.endsWith("/snapshots"))return response([snapshot,other]);if(url.includes("snapshot-other"))return response(other);if(url.includes("snapshot-alpha"))return response(snapshot);if(url.includes("/runs"))return response([]);throw new Error(url);});render(<App/>);await screen.findByRole("heading", {name:snapshot.league_name!});await openSnapshots(user);await user.selectOptions(screen.getByRole("combobox",{name:"Active snapshot"}),"snapshot-other");await user.keyboard("{Escape}");expect(await screen.findByText("Other League", {selector: "header strong"})).toBeInTheDocument();await user.click(screen.getByRole("button",{name:"League Overview"}));const observed=within(await screen.findByRole("region",{name:"Current league standings"}));expect(observed.getByText("Other Default")).toBeInTheDocument();expect(screen.queryByText("North Harbor")).not.toBeInTheDocument();});


test("startup prefers latest configured-league evidence over saved selection and publication order",async()=>{
 const latest={...snapshot,snapshot_id:"latest",retrieval_finished_at_utc:"2026-11-20T12:00:00Z",published_at_utc:"2026-11-20T12:01:00Z",league_name:"Latest configured league"};
 const old={...snapshot,published_at_utc:"2026-11-20T13:00:00Z"};
 localStorage.setItem("war-room-snapshot",old.snapshot_id);
 vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
  const url=String(input);
  if(url.includes("/health"))return response(health);
  if(url.endsWith("/snapshots"))return response([old,latest]);
  if(url.endsWith("/snapshots/latest"))return response(latest);
  if(url.includes("/runs"))return response([]);
  if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",league_id:snapshot.league_id,season:snapshot.season,credential_mode:"public",manual_rule_configuration_available:false,automatic_refresh_enabled:false});
  throw new Error(url);
 });
 render(<App/>);
 expect(await screen.findByText("Latest configured league", {selector: "header strong"})).toBeInTheDocument();
 expect(localStorage.getItem("war-room-snapshot")).toBe("latest");
});

test("saved snapshots remain selectable when the configured season has no match", async () => {
  const user = userEvent.setup();
  vi.spyOn(globalThis, "fetch").mockImplementation(input => {
    const url = String(input);
    if (url.endsWith("/health")) return response(health);
    if (url.endsWith("/snapshots")) return response([snapshot]);
    if (url.endsWith("/snapshots/" + snapshot.snapshot_id)) return response(snapshot);
    if (url.includes("/runs?")) return response([]);
    if (url.endsWith("/refresh/profile")) return response({
      profile_id: "configured_local_league",
      league_id: snapshot.league_id,
      season: snapshot.season + 1,
      credential_mode: "public",
      manual_rule_configuration_available: false,
      automatic_refresh_enabled: false,
    });
    throw new Error(url);
  });
  render(<App/>);
  await screen.findByRole("heading", {name: "No league data yet"});
  await openSnapshots(user);
  const selector = screen.getByRole("combobox", {name: "Active snapshot"});
  expect(selector).toHaveValue("");
  await user.selectOptions(selector, snapshot.snapshot_id);
  await user.keyboard("{Escape}");
  expect(await screen.findByText(snapshot.league_name!, {selector: "header strong"})).toBeInTheDocument();
});

test("startup storage failure offers refresh and retry against the same store", async () => {
  const user = userEvent.setup();
  let restored = false;
  vi.spyOn(globalThis, "fetch").mockImplementation(input => {
    const url = String(input);
    if (url.endsWith("/health")) return response(health);
    if (url.endsWith("/snapshots")) return restored ? response([snapshot]) : response({
      api_schema_version: "1.0",
      error: {code: "snapshot_store_unavailable", message: "The configured snapshot store is unavailable.",
        category: "invalid_request", context: {}},
    }, 422);
    if (url.endsWith("/snapshots/" + snapshot.snapshot_id)) return response(snapshot);
    if (url.includes("/runs?")) return response([]);
    if (url.endsWith("/refresh/profile")) return response({
      profile_id: "configured_local_league", league_id: snapshot.league_id, season: snapshot.season,
      credential_mode: "public", manual_rule_configuration_available: false,
    });
    if (url.endsWith("/refreshes/current")) return response(null);
    throw new Error(url);
  });
  render(<App/>);
  await screen.findByText("The configured snapshot store is unavailable.");
  expect(screen.getByText("Local service connected")).toBeInTheDocument();
  await user.click(screen.getByRole("button", {name: "Open refresh"}));
  expect(await screen.findByRole("dialog", {name: "Refresh ESPN league"})).toBeInTheDocument();
  await user.click(screen.getByRole("button", {name: "Close refresh"}));
  restored = true;
  await user.click(screen.getByRole("button", {name: "Try again"}));
  expect(await screen.findByText(snapshot.league_name!, {selector: "header strong"})).toBeInTheDocument();
});

test("passive manager navigation is read-only and explicit projection is reused", async () => {
  const user = userEvent.setup();
  mockApi({runs: []});
  const fetch = vi.mocked(globalThis.fetch);
  render(<App/>);
  expect(await screen.findByRole("heading", {name:snapshot.league_name!})).toBeInTheDocument();
  expect(await screen.findByRole("region",{name:"Saved forecast"})).toBeInTheDocument();
  expect(screen.getByRole("button", {name:"Home"})).toHaveAttribute("aria-current", "page");
  for(const name of ["My Team","League Overview","Matchups","Transactions","Playoff Race"]){
    await user.click(screen.getByRole("button",{name}));
  }
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  expect(fetch.mock.calls.filter(([,init])=>init?.method==="POST")).toEqual([]);
  await user.click(screen.getByRole("button",{name:"Prepare deterministic projection"}));
  expect(await screen.findByText(/Champion in this projected season/)).toBeInTheDocument();
  await user.click(screen.getByRole("button", {name:"Home"}));
  expect(screen.getByRole("region",{name:"Saved forecast"})).toBeInTheDocument();
  const submissions = fetch.mock.calls.filter(([,init]) => init?.method === "POST");
  expect(submissions.map(([url])=>String(url))).toEqual(["/api/v1/analyses/projected-baseline"]);
});

test("an interrupted explicit projection does not leave Playoff Race stuck preparing",async()=>{
  window.history.replaceState(null,"","/league/playoff-race");
  mockApi({runs:[]});
  const fetch=vi.mocked(globalThis.fetch), fallback=fetch.getMockImplementation()!;
  let cancelledSignal:AbortSignal|null|undefined;
  fetch.mockImplementation((input,init)=>{
    if(!String(input).endsWith("/analyses/projected-baseline"))return fallback(input,init);
    cancelledSignal=init?.signal;
    return new Promise(()=>{});
  });
  const user=userEvent.setup();
  render(<App/>);
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  await user.click(await screen.findByRole("button",{name:"Prepare deterministic projection"}));
  await waitFor(()=>expect(cancelledSignal).toBeDefined());
  await user.click(screen.getByRole("button",{name:"Home"}));
  expect(cancelledSignal?.aborted).toBe(true);
  await user.click(screen.getByRole("button",{name:"Playoff Race"}));
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  expect(await screen.findByRole("button",{name:"Prepare deterministic projection"})).toBeVisible();
});

test("a disagreement with the saved pairing withholds scores across Home and Matchups",async()=>{
  const detail=withSavedWeekSeven([17,1,2]);
  mockApi({detail,managers:{snapshot_id:snapshot.snapshot_id,default_team_id:1,choices:[
    {manager_id:"manager",display_name:"Manager",team_id:1,is_primary:true},
  ]},leagueResults:[{snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:7,scoring_weeks:[7],
    results:[{matchup_id:17,home_team_id:1,away_team_id:3,home_score:140,away_score:130,winner:"HOME"}]}]});
  const user=userEvent.setup();
  render(<App/>);
  const selector=await screen.findByRole("combobox",{name:"Viewing week"});
  await user.selectOptions(selector,"7");
  const matchup=await screen.findByRole("region",{name:"Past matchup"});
  expect(within(matchup).getByText(/Verified matchup score or projection unavailable/)).toBeVisible();
  await user.click(within(matchup).getByRole("button",{name:"View my matchups"}));
  expect(await screen.findByText("Pairing evidence unavailable")).toBeVisible();
  expect(screen.queryByText("Final · reconciled")).not.toBeInTheDocument();
});

test.each(["completed", "failed"] as const)("startup observes existing ESPN refresh and preserves saved results until publication (%s)", async (status) => {
  const previousCheck = "2026-10-19T12:00:00Z";
  const finishedCheck = "2026-10-20T12:00:00Z";
  const published = {...snapshot, snapshot_id:"published-beta", canonical_sha256:"b".repeat(64), league_name:"Published league"};
  const record = {refresh_id:"startup-existing", league_id:snapshot.league_id, season:snapshot.season,
    status:"running", stage:"retrieving_and_validating", publication_committed:false};
  let finish!: (value:Response)=>void;
  const pending = new Promise<Response>(resolve=>finish=resolve);
  const fetch = vi.spyOn(globalThis,"fetch").mockImplementation((input,init)=>{
    const url=String(input);
    if(url.endsWith("/health"))return response(health);
    if(url.endsWith("/snapshots"))return response([snapshot]);
    if(url.endsWith("/snapshots/"+snapshot.snapshot_id))return response(snapshot);
    if(url.endsWith("/managers"))return response(null);
    if(url.endsWith("/runs"))return response([]);
    if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",
      league_id:snapshot.league_id,season:snapshot.season,automatic_refresh_enabled:true,last_successful_check_at_utc:previousCheck});
    if(url.endsWith("/refreshes/current"))return response(record);
    if(url.endsWith("/refreshes/startup-existing"))return pending;
    if(url.endsWith("/refreshes/startup-existing/result"))return response({
      refresh:{...record,status:"completed",snapshot_id:published.snapshot_id,publication_committed:true,finished_at_utc:finishedCheck},
      snapshot:published,validation_findings:[],unresolved_capabilities:[],
    });
    if(url.endsWith("/analyses/projected-baseline")) {
      const request = JSON.parse(String(init?.body));
      return response(outlook(request.snapshot.snapshot_id===published.snapshot_id?published:snapshot));
    }
    throw new Error(url);
  });
  render(<App/>);
  expect(await screen.findByText("Sanitized Gridiron League", {selector: "header strong"})).toBeInTheDocument();
  expect(await screen.findByRole("region",{name:"Saved forecast"})).toBeInTheDocument();
  expect(await screen.findByText(/Retrieving and validating ESPN league data/)).toBeInTheDocument();
  await waitFor(()=>expect(fetch.mock.calls.some(([url])=>String(url).endsWith("/refreshes/startup-existing"))).toBe(true));
  finish(await response({...record,status,stage:status,publication_committed:status==="completed",
    snapshot_id:status==="completed"?published.snapshot_id:null,
    error_message:status==="failed"?"ESPN retrieval failed.":null}));
  if(status==="completed"){
    expect(await screen.findByText("Published league", {selector: "header strong"})).toBeInTheDocument();
    expect(await screen.findByText(/New league snapshot published/)).toBeInTheDocument();
    expect(localStorage.getItem("war-room-snapshot")).toBe(published.snapshot_id);
  }else{
    expect(await screen.findByText(/ESPN retrieval failed/)).toBeInTheDocument();
    expect(screen.getByText("Sanitized Gridiron League", {selector: "header strong"})).toBeInTheDocument();
    expect(screen.getByRole("region",{name:"Saved forecast"})).toBeInTheDocument();
  }
  const freshness = within(screen.getByRole("region",{name:"League season"})).getByText(/Last successful ESPN check/);
  expect(freshness.querySelector("time")).toHaveAttribute("datetime", new Date(status==="completed"?finishedCheck:previousCheck).toISOString());
  expect(fetch.mock.calls.filter(([url,init])=>String(url).endsWith("/refreshes")&&init?.method==="POST")).toHaveLength(0);
});

test("unsupported projected scoring leaves saved Home information available", async () => {
  mockApi({runs: []});
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  fetch.mockImplementation((input, init) => {
    if (String(input).endsWith("/analyses/projected-baseline")) return response({
      error: {code:"current_week_evidence_unresolved", message:"Current scoring evidence is unresolved."},
    }, 422);
    return fallback(input, init);
  });
  window.history.replaceState(null, "", "/league/playoff-race");
  render(<App/>);
  await userEvent.click(await screen.findByText("Projected season details",{selector:"summary"}));
  expect(fetch.mock.calls.some(([url,init])=>String(url).endsWith("/projected-baseline") && init?.method==="POST")).toBe(false);
  await userEvent.click(screen.getByRole("button",{name:"Prepare deterministic projection"}));
  expect(await screen.findByText(/Projected season unsupported.*Current scoring evidence is unresolved/)).toBeInTheDocument();
  expect(screen.getByRole("heading", {name:"Playoff Race",level:1})).toBeInTheDocument();
  expect(screen.getByText(snapshot.league_name!, {selector:"header strong"})).toBeInTheDocument();
  expect(screen.getByRole("button", {name:"Refresh ESPN league"})).toBeEnabled();
});

test("run list failure and retry are independent of the saved snapshot and projected season", async () => {
  const user = userEvent.setup();
  mockApi();
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  let nextList = () => response({error:{message:"Run store unavailable."}}, 503);
  fetch.mockImplementation((input, init) =>
    String(input).includes("/runs?") ? nextList() : fallback(input, init));

  render(<App/>);
  await screen.findByText("Run list unavailable");
  expect(screen.queryByText("No active runs")).not.toBeInTheDocument();
  expect(await screen.findByRole("region",{name:"Saved forecast"})).toBeInTheDocument();
  await user.click(screen.getByRole("button", {name:"Playoff Race"}));
  expect(await screen.findByText(/No compatible saved forecast is available/)).toBeInTheDocument();
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  expect(screen.getByRole("button",{name:"Prepare deterministic projection"})).toBeVisible();
  await user.click(await screen.findByText("Advanced forecast tools",{selector:"summary"}));
  await user.click(await screen.findByText("Forecast details",{selector:"summary"}));
  await user.click(screen.getByRole("button", {name:"Retained forecast evidence"}));
  expect(window.location.pathname).toBe("/league/baseline-evidence");
  expect(screen.getByRole("heading", {name:"Retained forecast evidence"})).toBeInTheDocument();
  expect(screen.getByText("Retained baseline results unavailable")).toBeInTheDocument();
  expect(screen.queryByText("No completed baseline analysis")).not.toBeInTheDocument();
  let complete!: (value:Response)=>void;
  nextList = () => new Promise(resolve=>{complete=resolve;});
  await user.click(screen.getByRole("button", {name:"Retry run list"}));
  expect(screen.getByText("Loading run list")).toBeInTheDocument();
  complete(await response([]));
  expect(await screen.findByText("No completed baseline analysis")).toBeInTheDocument();
  expect(screen.getByText("No active runs")).toBeInTheDocument();
  expect(fetch.mock.calls.filter(([url])=>String(url).endsWith("/analyses/projected-baseline"))).toHaveLength(0);
});

test("a failed run-history reload withdraws previously loaded run information", async () => {
  const user = userEvent.setup();
  mockApi({runs:[]});
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  let fail = false;
  const completed = {...activeRun,run_type:"baseline",status:"completed",result_available:true};
  fetch.mockImplementation((input,init) =>
    String(input).includes("/runs?") ? (fail ? response({error:{message:"Run store unavailable."}},503) :
      response([completed])) : fallback(input,init));
  window.history.replaceState(null, "", "/league/playoff-race");
  render(<App/>);
  await user.click(await screen.findByText("Advanced forecast tools",{selector:"summary"}));
  expect(await screen.findByText(/retained runs have different or unverified forecast policies/)).toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Open run operations"}));
  fail=true;
  await user.click(screen.getByRole("button",{name:"Refresh"}));
  await screen.findByText("Run list unavailable");
  await user.click(screen.getByRole("button",{name:"Playoff Race"}));
  expect(screen.queryByText(/retained runs have different or unverified forecast policies/)).not.toBeInTheDocument();
  expect(await screen.findByText(/No compatible saved forecast is available/)).toBeInTheDocument();
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  await user.click(screen.getByRole("button",{name:"Prepare deterministic projection"}));
  expect(await screen.findByText(/Champion in this projected season/)).toBeInTheDocument();
});

test("a late startup run list cannot replace a newer run-history response", async () => {
  const user = userEvent.setup();
  mockApi();
  const fetch = vi.mocked(globalThis.fetch);
  const fallback = fetch.getMockImplementation()!;
  let finishStartup!: (value:Response)=>void;
  const startup = new Promise<Response>(resolve=>{finishStartup=resolve;});
  let requests = 0;
  fetch.mockImplementation((input,init) =>
    String(input).includes("/runs?") ? (++requests === 1 ? startup : response([])) :
      fallback(input,init));

  render(<App/>);
  await screen.findByRole("region",{name:"Saved forecast"});
  await user.click(screen.getByRole("button",{name:"Open run operations"}));
  await user.click(screen.getByRole("button",{name:"Refresh"}));
  await screen.findByText("No active runs");
  await act(async()=>finishStartup(await response([activeRun])));
  expect(screen.getByText("No active runs")).toBeInTheDocument();
});

test("League opens existing baseline setup with matching policies and waits for explicit submission",async()=>{
  const user=userEvent.setup();
  mockApi({runs:[]});
  const fetch=vi.mocked(globalThis.fetch);
  const fallback=fetch.getMockImplementation()!;
  let submitted: unknown;
  fetch.mockImplementation((input,init)=>{
    if(String(input).endsWith("/runs/baseline")){
      submitted=JSON.parse(String(init?.body));
      return response({api_schema_version:"1.0",run_id:"matching",run_type:"baseline",status:"queued"},202);
    }
    return fallback(input,init);
  });
  render(<App/>);
  await screen.findByRole("heading", {name:snapshot.league_name!});
  await user.click(screen.getByRole("button",{name:"Playoff Race"}));
  await user.click(await screen.findByText("Projected season details",{selector:"summary"}));
  await user.click(await screen.findByRole("button",{name:"Prepare deterministic projection"}));
  await screen.findByText(/Champion in this projected season/);
  await user.click(await screen.findByText("Advanced forecast tools",{selector:"summary"}));
  await user.click(await screen.findByRole("button",{name:"Monte Carlo"}));
  expect(screen.getByRole("button",{name:"Monte Carlo"})).toHaveAttribute("aria-pressed","true");
  expect(screen.getByText("Showing the projected season.")).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Configure matching Monte Carlo"}));
  expect(screen.getByRole("checkbox",{name:"Match projected season policies"})).toBeChecked();
  expect(screen.getByLabelText("Waiver boundary")).toHaveValue("modeled_weekly_v1");
  expect(submitted).toBeUndefined();
  await user.click(screen.getByRole("button",{name:"Submit baseline"}));
  await waitFor(()=>expect(submitted).toMatchObject({snapshot:{snapshot_id:snapshot.snapshot_id},simulation:{
    ir_policy:"projection_based",waiver_boundary:"modeled_weekly_v1",reject_incomplete_valuations:true,
    require_complete:true,standings_fallback_seed:null,use_observed_current_week_lineup:false,
  }}));
});


test.each([
  ["/league/overview", "league-overview-heading", "League Overview"],
  ["/league/matchups/schedule", "matchups-heading", "Matchups"],
  ["/league/playoff-race", "playoff-race-heading", "Playoff Race"],
])("opens the dedicated league workspace from %s", async (path, target, heading) => {
  window.history.replaceState(null, "", path);
  mockApi({runs: []});
  render(<App/>);
  await screen.findByRole("heading",{name:heading,level:1});
  expect(document.getElementById(target)).toHaveFocus();
  if (heading === "League Overview") {
    expect(screen.getByRole("region",{name:"Current league standings"})).toBeVisible();
    expect(screen.queryByRole("region",{name:"League Command Center"})).not.toBeInTheDocument();
  } else if (heading === "Playoff Race") {
    expect(await screen.findByRole("region",{name:"Shared postseason forecast"})).toBeVisible();
    expect(screen.queryByRole("region",{name:"League Command Center"})).not.toBeInTheDocument();
  } else {
    expect(screen.getByRole("button",{name:"My Schedule"})).toHaveAttribute("aria-current","page");
  }
  expect(vi.mocked(globalThis.fetch).mock.calls.some(([,init])=>init?.method==="POST")).toBe(false);
});

test("Back restores the contextual matchup trigger and active snapshot", async () => {
  const user = userEvent.setup();
  mockApi({runs: []});
  render(<App/>);
  await screen.findByRole("heading", {name:snapshot.league_name!});
  await user.click(screen.getByRole("button",{name:"League Overview"}));
  await user.click(screen.getByRole("button",{name:"All matchups"}));
  expect(await screen.findByRole("heading",{name:"Matchups"})).toBeInTheDocument();
  window.history.back();
  await waitFor(()=>expect(screen.getByRole("button",{name:"All matchups"})).toHaveFocus());
  expect(localStorage.getItem("war-room-snapshot")).toBe(snapshot.snapshot_id);
});


test("opens the briefing with source freshness and explains a missing manager", async () => {
  mockApi({runs:[]});
  render(<App/>);
  const lead = within(await screen.findByRole("region",{name:"League season"}));
  expect(lead.getByRole("heading",{name:snapshot.league_name!,level:1})).toBeVisible();
  expect(lead.getByText(/ESPN connection unavailable|Last successful ESPN check/)).toBeVisible();
  expect(screen.getByText(/Select a manager to see/)).toBeVisible();
  expect(screen.queryByRole("button",{name:"Configure matching Monte Carlo"})).not.toBeInTheDocument();
});

test.each(["/home", "/league/overview", "/league/playoff-race"])(
  "supports changing perspective without a default at %s", async path => {
    window.history.replaceState(null, "", path);
    mockApi({managers:{snapshot_id:snapshot.snapshot_id, default_team_id:null, unresolved_owner_count:0,
      choices:[
        {manager_id:"avery",display_name:"Avery",team_id:1,is_primary:true},
        {manager_id:"blair",display_name:"Blair",team_id:2,is_primary:true},
      ]}});
    const user = userEvent.setup();
    render(<App/>);
    const header = screen.getByRole("banner",{name:"FantasyOS"});
    const selector = await within(header).findByRole("combobox",{name:"Manager perspective"});
    expect(selector).toHaveValue("");
    await user.selectOptions(selector, JSON.stringify(["avery",1]));
    if (path === "/home") expect(screen.getByRole("heading",{name:"North Harbor",level:1})).toBeVisible();
    await user.selectOptions(selector, JSON.stringify(["blair",2]));
    expect(selector).toHaveValue(JSON.stringify(["blair",2]));
    expect(screen.queryByRole("heading",{name:"North Harbor",level:1})).not.toBeInTheDocument();
  },
);


test("a valid viewing week survives reload and personal navigation without submitting analysis",async()=>{
  window.history.replaceState(null,"","/league/matchups/my-team");
  const detail={...snapshot,live_scoring:{current_scoring_period:8},matchup_periods:[
    ...snapshot.matchup_periods,{matchup_period_id:7,scoring_weeks:[7],phase:"regular_season"},
  ]};
  mockApi({detail});
  const user=userEvent.setup();
  const original=render(<App/>);
  await user.selectOptions(await screen.findByRole("combobox",{name:"Viewing week"}),"7");
  expect(screen.getByRole("combobox",{name:"Matchup period"})).toHaveValue("7");
  original.unmount();
  render(<App/>);
  expect(await screen.findByRole("combobox",{name:"Viewing week"})).toHaveValue("7");
  expect(screen.getByRole("combobox",{name:"Matchup period"})).toHaveValue("7");
  expect(vi.mocked(fetch).mock.calls.some(([url,init])=>init?.method==="POST" &&
    /runs|refresh/.test(String(url)))).toBe(false);
  localStorage.removeItem(`gridironhq-week:${snapshot.league_id}:${snapshot.season}`);
});

test("restores a deliberately selected saved league season without changing archive URLs",async()=>{
  const earlier={...snapshot,snapshot_id:"saved-earlier-season",season:2025};
  mockApi({snapshots:[snapshot,earlier]});
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>String(input).endsWith("/"+earlier.snapshot_id)?response(earlier):fallback(input,init));
  const user=userEvent.setup();
  const original=render(<App/>);
  await user.selectOptions(await screen.findByRole("combobox",{name:"League and season"}),"42:2025");
  await waitFor(()=>expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2025"));
  original.unmount();
  window.history.replaceState(null,"","/history/seasons/2024");
  render(<App/>);
  await waitFor(()=>expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2025"));
  expect(window.location.pathname).toBe("/history/seasons/2024");
  localStorage.removeItem("gridironhq-league-season");
});

test("a successful publication replaces the remembered league and season on reload",async()=>{
  const earlier={...snapshot,snapshot_id:"previous-season",season:2025};
  const published={...snapshot,snapshot_id:"fresh-publication",canonical_sha256:"f".repeat(64),
    retrieval_finished_at_utc:"2026-10-22T12:00:00Z"};
  const record={refresh_id:"context-refresh",league_id:snapshot.league_id,season:snapshot.season,
    status:"completed",stage:"completed",publication_committed:true,snapshot_id:published.snapshot_id,
    finished_at_utc:published.retrieval_finished_at_utc};
  let completed=false;
  const submissions:string[]=[];
  mockApi();
  const fetch=vi.mocked(globalThis.fetch),fallback=fetch.getMockImplementation()!;
  fetch.mockImplementation((input,init)=>{
    const url=String(input);
    if(init?.method==="POST")submissions.push(url);
    if(url.endsWith("/snapshots"))return response(completed?[published,snapshot,earlier]:[snapshot,earlier]);
    if(url.endsWith("/"+earlier.snapshot_id))return response(earlier);
    if(url.endsWith("/"+published.snapshot_id))return response(published);
    if(url.endsWith("/refresh/profile"))return response({profile_id:"configured_local_league",league_id:42,
      season:2026,credential_mode:"public",manual_rule_configuration_available:false});
    if(url.endsWith("/refreshes/current"))return response(null);
    if(url.endsWith("/refreshes")&&init?.method==="POST")return response({
      api_schema_version:"1.0",refresh_id:record.refresh_id,status:"queued",created_at_utc:record.finished_at_utc},202);
    if(url.endsWith("/refreshes/"+record.refresh_id))return response(record);
    if(url.endsWith("/refreshes/"+record.refresh_id+"/result")){
      completed=true;
      return response({api_schema_version:"1.0",refresh:record,snapshot:published,
        validation_findings:[],unresolved_capabilities:[]});
    }
    return fallback(input,init);
  });
  window.history.replaceState(null,"","/league/playoff-race");
  const user=userEvent.setup();
  const view=render(<App/>);
  await user.selectOptions(await screen.findByRole("combobox",{name:"League and season"}),"42:2025");
  await waitFor(()=>expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2025"));
  await user.click(screen.getByRole("button",{name:"Refresh ESPN league"}));
  await user.click(await screen.findByRole("button",{name:"Refresh now"}));
  await waitFor(()=>expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2026"));
  expect(localStorage.getItem("war-room-snapshot")).toBe(published.snapshot_id);
  view.unmount();
  render(<App/>);
  await waitFor(()=>expect(screen.getByRole("combobox",{name:"League and season"})).toHaveValue("42:2026"));
  expect(localStorage.getItem("war-room-snapshot")).toBe(published.snapshot_id);
  expect(submissions).toEqual(["/api/v1/refreshes"]);
  localStorage.removeItem("gridironhq-league-season");
});

test("Home distinguishes saved-snapshot metrics from past and upcoming matchups",async()=>{
  const historical=withSavedWeekSeven([7,1,4]);
  const detail={...historical,matchup_periods:[
    ...historical.matchup_periods,
    {matchup_period_id:9,scoring_weeks:[9],phase:"regular_season"},
  ]};
  mockApi({detail,leagueResults:[{snapshot_id:snapshot.snapshot_id,source_id:"fixture",
    matchup_period_id:7,scoring_weeks:[7],results:[
      {matchup_id:7,home_team_id:1,away_team_id:4,home_score:100,away_score:90,winner:"HOME"},
    ]}],managers:{snapshot_id:snapshot.snapshot_id,default_team_id:1,choices:[
    {manager_id:"manager",display_name:"Manager",team_id:1,is_primary:true},
  ]}});
  const user=userEvent.setup();
  render(<App/>);
  const picker=await screen.findByRole("combobox",{name:"Viewing week"});
  await user.selectOptions(picker,await within(picker).findByRole("option",{name:"Week 7"}));
  expect(within(await screen.findByRole("region",{name:"Past matchup"})).getByText("Reconciled score")).toBeVisible();
  expect(screen.getByText(/not requested for this viewing period/)).toBeVisible();
  expect(screen.getByText(/Matchup shows Week 7\. Standings and points reflect the saved Week 8 snapshot\. Championship outlook uses eligible saved forecast evidence/)).toBeVisible();
  const checks=vi.mocked(fetch).mock.calls.length;
  await user.selectOptions(picker,"9");
  expect(await screen.findByRole("region",{name:"Upcoming matchup"})).toBeVisible();
  expect(screen.getByText(/Matchup shows Week 9\. Standings and points reflect the saved Week 8 snapshot\. Championship outlook uses eligible saved forecast evidence/)).toBeVisible();
  expect(screen.getByText(/not requested for this viewing period/)).toBeVisible();
  expect(vi.mocked(fetch).mock.calls.slice(checks).some(([url,init])=>
    String(url).includes("weekly-lineup") || init?.method==="POST")).toBe(false);
  localStorage.removeItem(`gridironhq-week:${snapshot.league_id}:${snapshot.season}`);
});

test("league outlook opens a manager perspective and preserves it on reload without analytical writes",async()=>{
  window.history.replaceState(null,"","/league/overview");
  const detail={...snapshot,live_scoring:{...snapshot.live_scoring,current_scoring_period:8}};
  const fetch=mockApi({detail,managers:{snapshot_id:detail.snapshot_id,default_team_id:1,choices:[
    {manager_id:"first",display_name:"Avery",team_id:1,is_primary:true},
    {manager_id:"third",display_name:"Casey",team_id:3,is_primary:true},
  ]}});
  const user=userEvent.setup();
  const app=render(<App/>);
  const weekly=within(await screen.findByRole("region",{name:"Weekly league outlook"}));
  await user.click(await weekly.findByRole("button",{name:"Fourth & Long outlook"}));
  expect(await screen.findByRole("heading",{name:"Fourth & Long"})).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Build a transaction plan"}));
  expect(await screen.findByRole("heading",{name:"Ordered transaction plan"})).toBeVisible();
  const current=window.location.pathname;
  app.unmount();
  window.history.replaceState(null,"",current);
  render(<App/>);
  expect(await screen.findByRole("combobox",{name:"Manager perspective"})).toHaveValue(JSON.stringify(["third",3]));
  expect(fetch.mock.calls.filter(([url,init])=>init?.method==="POST" && /analyses|\/runs/.test(String(url)))).toEqual([]);
});

test("private website loads shared snapshots without launcher or refresh requests",async()=>{
  const mode=vi.spyOn(browserMode,"privateBrowser","get").mockReturnValue(true);
  try {
    const calls=mockApi();
    render(<App/>);
    await screen.findByRole("heading",{name:snapshot.league_name!});
    expect(screen.getByText("Private league website")).toBeVisible();
    expect(screen.queryByRole("button",{name:"Refresh ESPN league"})).not.toBeInTheDocument();
    expect(calls.mock.calls.some(([url])=>/\/(health|refresh)/.test(String(url)))).toBe(false);
  } finally {mode.mockRestore()}
});
