import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {LeagueWeeklyOutlook} from "./LeagueWeeklyOutlook";
import {ManagerSavedDecision} from "./ManagerSavedDecision";
import {activeRun,snapshot} from "./test/fixtures";
import type {SnapshotSummary} from "./types/api";

const week=snapshot.first_simulation_week;
const pregame:SnapshotSummary={...snapshot,live_scoring:{
  current_scoring_period:week,last_fully_completed_period:week-1,earliest_unresolved_period:null,
  next_fully_unplayed_period:week,supported_simulation_week:week,partial_week_simulation_required:false,
  boundary_method:"unresolved",boundary_rationale:"",unresolved_capabilities:[],
  weeks:[{scoring_week:week,status:"unplayed",rationale:"Synthetic supported boundary"}],
}};

afterEach(()=>vi.restoreAllMocks());

test("weekly pairings check only an explicitly selected pairing and verify each team's projection",async()=>{
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(input=>{
    const team=String(input).includes("/4/")?4:1;
    return Promise.resolve(Response.json({
      snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,team_id:team,
      scoring_week:week,matchup_period_id:team===1?week:99,
      retrieval_finished_at_utc:snapshot.retrieval_finished_at_utc,
      saved_starters:[],projected_starters:[],saved_projected_points:84,optimized_projected_points:90,
    }));
  });
  const user=userEvent.setup();
  render(<LeagueWeeklyOutlook snapshot={pregame} results={[]} earlier={false}/>);
  expect(fetch).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button",{name:"Check lineups for Red Zone Club at North Harbor"}));
  expect(await screen.findByText(/Projected gain: 6.00 points/)).toBeVisible();
  expect(await screen.findByText(/Lineup guidance did not match/)).toBeVisible();
  expect(fetch.mock.calls).toHaveLength(2);
  expect(fetch.mock.calls.every(([,init])=>!init?.method||init.method==="GET")).toBe(true);
});

test("postseason and bye evidence stay visible during a partial week without lineup requests",()=>{
  const fetch=vi.spyOn(globalThis,"fetch");
  const detail:SnapshotSummary={...pregame,
    matchup_periods:[{matchup_period_id:week,scoring_weeks:[week],phase:"postseason"}],
    matchups:[pregame.matchups[0],{...pregame.matchups[1],away_team_id:null,entry_status:"bye"}],
    live_scoring:{...pregame.live_scoring!,partial_week_simulation_required:true},
  };
  render(<LeagueWeeklyOutlook snapshot={detail} results={[]} earlier={false}/>);
  const table=within(screen.getByRole("table",{name:"Saved weekly pairings"}));
  expect(table.getByText("Bye")).toBeVisible();
  expect(table.getByText(/Partial/)).toBeVisible();
  expect(screen.getByText(/Postseason/)).toBeVisible();
  expect(screen.queryByRole("button",{name:/Check lineups/})).not.toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();
});

test("saved plan links require exact retained identity and disappear on source invalidation",async()=>{
  const run={...activeRun,run_type:"manual_scenario" as const,mixed_plan:true as const,plan_requesting_team_id:1,
    status:"completed" as const,result_available:true,expires_at_utc:"2099-01-01T00:00:00Z"};
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValue(Response.json({run,result:{provenance:{
    snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,
  }}}));
  const user=userEvent.setup(),openTransaction=vi.fn();
  const props={snapshot,teamId:1,runs:[run],runListStatus:"loaded",openTransaction,openSavedAnalyses:vi.fn(),earlierSource:false};
  const page=render(<ManagerSavedDecision {...props}/>);
  await user.click(await screen.findByRole("button",{name:/Open mixed plan analysis/}));
  expect(openTransaction).toHaveBeenCalledWith(run.run_id);
  page.rerender(<ManagerSavedDecision {...props} earlierSource/>);
  expect(screen.queryByRole("button",{name:/Open mixed plan analysis/})).not.toBeInTheDocument();
  expect(screen.getByText(/earlier saved source/)).toBeVisible();
  expect(fetch.mock.calls).toHaveLength(1);
});
