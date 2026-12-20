import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PlayerIdentity } from "./PlayerIdentity";
import { TeamOverview } from "./TeamOverview";
import { api } from "./lib/api";
import { snapshot } from "./test/fixtures";
import type { WeeklyLineupDecision } from "./types/api";

const team = snapshot.teams[0];
const managerState = {
  team, teams: new Map([[team.team_id, team]]), choices: [], selected: "",
  choose: () => {}, perspective: undefined, hasDefault: false, loading: false, error: undefined,
};
const lineup: WeeklyLineupDecision = {
  snapshot_id: snapshot.snapshot_id, canonical_sha256: snapshot.canonical_sha256,
  team_id: team.team_id, scoring_week: snapshot.first_simulation_week,
  retrieval_finished_at_utc: snapshot.retrieval_finished_at_utc,
  matchup_period_id: snapshot.matchup_periods[0].matchup_period_id,
  saved_starters: [{player_id: 101, lineup_slot_id: 2, projected_points: 10}],
  projected_starters: [{player_id: 101, lineup_slot_id: 2, projected_points: 10}],
  saved_projected_points: 10, optimized_projected_points: 10,
};

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

test.each(["error", "mismatch"])("clears an earlier successful lineup before a follow-up %s", async kind => {
  let finish!: () => void;
  const pending = new Promise<WeeklyLineupDecision>((resolve, reject) => {
    finish = () => kind === "error"
      ? reject(new Error("Lock evidence could not be verified."))
      : resolve(lineup);
  });
  vi.spyOn(api, "weeklyLineup").mockResolvedValueOnce(lineup).mockReturnValueOnce(pending);
  const view = render(<TeamOverview snapshot={snapshot} managerState={managerState}/>);
  expect(await screen.findByText(/no points gain/)).toBeVisible();
  expect(screen.getByText("Lineup evidence", {selector:"summary"}).closest("details")).not.toHaveAttribute("open");

  view.rerender(<TeamOverview
    snapshot={{...snapshot, matchup_periods: snapshot.matchup_periods.map(period => ({
      ...period, matchup_period_id: period.matchup_period_id + 1,
    }))}}
    managerState={managerState}/>);
  expect(screen.getByText(/Checking saved lineup/)).toBeVisible();
  expect(screen.queryByRole("table", {name: /Legal projected lineup/})).not.toBeInTheDocument();

  await act(async () => finish());
  expect(await screen.findByText(kind === "error" ? /Lock evidence could not be verified/ : /did not match the selected snapshot/)).toBeVisible();
  expect(screen.queryByRole("table", {name: /Legal projected lineup|Saved starters/})).not.toBeInTheDocument();
});

test("describes a slot reassignment without suggesting a new starter or sit", async () => {
  vi.spyOn(api, "weeklyLineup").mockResolvedValue({
    ...lineup, projected_starters: [{...lineup.projected_starters[0], lineup_slot_id: 23}],
  });
  const detail = {...snapshot, league_structure: {...snapshot.league_structure!,
    lineup_slot_capacities: [...snapshot.league_structure!.lineup_slot_capacities, [23, 1, "FLEX"] as const],
  }};
  render(<TeamOverview snapshot={detail} managerState={managerState}/>);
  expect(await screen.findByText("Sanitized Player moves from RB to FLEX.")).toBeVisible();
  expect(screen.getByText("The projected lineup uses the same starters.")).toBeVisible();
  expect(screen.queryByText(/Projected starts:|Projected sits:/)).not.toBeInTheDocument();
});

test("shows the verified improvement, one recommended lineup and the saved roster",async()=>{
  vi.spyOn(api,"weeklyLineup").mockResolvedValue({
    ...lineup,optimized_projected_points:13,projected_starters:[{player_id:102,lineup_slot_id:2,projected_points:13}],
    bench_alternatives:[{bench_player_id:102,starter_player_id:101,starter_slot_id:2,projected_points:13}],
  });
  render(<TeamOverview snapshot={snapshot} managerState={managerState}/>);
  expect(await screen.findByText("Projected gain: 3.00 points.")).toBeVisible();
  expect(screen.getByText("Projected sits: Sanitized Player.")).toBeVisible();
  await userEvent.click(screen.getByText("Legal lineup comparison and evidence"));
  expect(screen.getByRole("table",{name:/Legal projected lineup/})).toBeVisible();
  expect(screen.getByRole("table",{name:/Saved starters/})).toBeVisible();
  const alternatives=screen.getByRole("table",{name:"Projected points after one legal exchange"});
  expect(within(alternatives).getByText("+3.00")).toBeVisible();
});

test("labels a saved comparison after kickoff without suggesting active start or sit changes", async () => {
  vi.spyOn(api,"weeklyLineup").mockResolvedValue({
    ...lineup,optimized_projected_points:13,
    projected_starters:[{player_id:102,lineup_slot_id:2,projected_points:13}],
    player_context:[{player_id:101,nfl_team:null,nfl_opponent:null,kickoff_utc:"2025-01-01T00:00:00Z"}],
  });
  render(<TeamOverview snapshot={snapshot} managerState={managerState}/>);
  expect(await screen.findByText(/historical pregame comparison/)).toBeVisible();
  expect(screen.queryByText(/Projected starts:|Projected sits:/)).not.toBeInTheDocument();
});

test("suppresses lineup prompts when a known kickoff passes on the open page", async () => {
  vi.useFakeTimers();
  const now = new Date("2026-12-13T17:59:59Z");
  vi.setSystemTime(now);
  const request = vi.spyOn(api,"weeklyLineup").mockResolvedValue({
    ...lineup,optimized_projected_points:13,
    projected_starters:[{player_id:102,lineup_slot_id:2,projected_points:13}],
    player_context:[{player_id:101,nfl_team:null,nfl_opponent:null,kickoff_utc:"2026-12-13T18:00:00Z"}],
  });
  await act(async () => { render(<TeamOverview snapshot={snapshot} managerState={managerState}/>); });
  expect(screen.getByText(/Projected sits: Sanitized Player/)).toBeVisible();
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(screen.getByText(/historical pregame comparison/)).toBeVisible();
  expect(screen.queryByText(/Projected starts:|Projected sits:/)).not.toBeInTheDocument();
  expect(request).toHaveBeenCalledTimes(1);
});

test("keeps observed assignments, verified bench projections and a vacant starter in their configured groups",async()=>{
  vi.spyOn(api,"weeklyLineup").mockResolvedValue({...lineup,
    saved_bench:[{player_id:102,lineup_slot_id:20,projected_points:13}],
    player_context:[{player_id:102,nfl_team:"CAR",nfl_opponent:"ATL",nfl_home:true,kickoff_utc:"2026-12-13T18:00:00Z"},
      {player_id:103,nfl_team:"DET",nfl_opponent:"CHI",nfl_home:false,kickoff_utc:"2026-12-13T21:00:00Z",reserve_projected_points:6}],
  });
  const player=snapshot.players[0];
  const detail={...snapshot,league_structure:{...snapshot.league_structure!,
    lineup_slot_capacities:[[2,1,"starter"],[6,1,"starter"],[20,2,"bench"],[21,2,"reserve"]] as const},
    players:[player,{...player,player_id:102,display_name:"Saved Bench"},{...player,player_id:103,display_name:"Saved Reserve"}],
    roster_assignments:[...snapshot.roster_assignments,{team_id:1,player_id:102,lineup_slot_id:20},{team_id:1,player_id:103,lineup_slot_id:21}],
  };
  render(<TeamOverview snapshot={detail} managerState={managerState}/>);
  expect(screen.getByRole("row",{name:/TE Vacant in saved lineup/})).toBeVisible();
  const bench=screen.getByRole("table",{name:"Bench"});
  expect(await within(bench).findByText("13.00")).toBeVisible();
  expect(within(bench).getByText("vs ATL")).toBeVisible();
  expect(within(bench).getByText(/CAR \/ RB/)).toBeVisible();
  const ir=screen.getByRole("table",{name:"IR"});
  expect(ir).toHaveTextContent("Saved Reserve");
  expect(within(ir).getByText("@ CHI")).toBeVisible();
  expect(within(ir).getByText("6.00")).toBeVisible();
  expect(ir.querySelector("time")).toHaveAttribute("datetime","2026-12-13T21:00:00.000Z");
  expect(ir.querySelector("time")).toHaveAttribute("aria-label");
  expect(within(ir).getByText("Vacant in saved lineup")).toBeVisible();
  expect(within(bench).getByText("Vacant in saved lineup")).toBeVisible();
});

test("performance preserves ties, multiweek totals and partial coverage",async()=>{
  vi.spyOn(api,"weeklyLineup").mockResolvedValue(lineup);
  const periods:import("./types/api").RecentLeagueResults[]=[
    {snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:5,scoring_weeks:[5,6],
      results:[{matchup_id:15,home_team_id:1,away_team_id:3,home_score:140,away_score:140,winner:"TIE"},
        {matchup_id:16,home_team_id:2,away_team_id:4,home_score:100,away_score:100,winner:"TIE"}]},
    {snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:7,scoring_weeks:[7],
      results:[{matchup_id:17,home_team_id:2,away_team_id:1,home_score:130,away_score:140,winner:"AWAY"}]},
  ];
  const user=userEvent.setup();
  render(<TeamOverview snapshot={snapshot} managerState={managerState} periods={periods}/>);
  await user.click(screen.getByRole("button",{name:"Performance"}));
  await screen.findByText(/Partial coverage: 2 reconciled matchups/);
  expect(screen.getByText("View all results").closest("details")).not.toHaveAttribute("open");
  expect(screen.queryByRole("region",{name:"Lineup metrics"})).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Scoring margin"}));
  expect(screen.getByRole("img",{name:"Scoring margin across reconciled matchups"})).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Scoring trend"}));
  expect(screen.getByRole("checkbox",{name:"Manager season average (unavailable)"})).toBeDisabled();
  expect(screen.getByRole("checkbox",{name:"Weekly league average"})).toBeChecked();
  const opponent=screen.getByRole("checkbox",{name:"Opponent scoring"});
  expect(opponent).not.toBeChecked();
  await user.click(opponent);
  expect(opponent).toBeChecked();
  expect(screen.getByText(/League average unavailable/)).toBeVisible();
  await user.tab();
  expect(screen.getByRole("button",{name:/W5\/6 Tie/})).toHaveFocus();
  expect(screen.getByText(/140.0 PF \/ 140.0 PA \/ 0.0 margin \/ 120.0 league average/)).toBeVisible();
  await user.click(screen.getByText("View all results"));
  expect(screen.getByRole("row",{name:"5, 6 T 140.0 140.0"})).toBeVisible();
  expect(screen.getByRole("row",{name:"7 W 140.0 130.0"})).toBeVisible();
  expect(screen.getAllByText("W5/6, W7")).toHaveLength(2);
  expect(screen.getByText("Last 2 reconciled matchups")).toBeVisible();
});


test("player identity falls back after an unusable image and discloses abbreviated injury status",()=>{
  const {container,rerender}=render(<PlayerIdentity name="Example Player" position="WR" nflTeam="CAR"
    injuryStatus="QUESTIONABLE" imageUrl="/fixture-headshot.png"/>);
  expect(screen.getByRole("img",{name:"Questionable"})).toHaveTextContent("Q");
  fireEvent.error(container.querySelector("img")!);
  expect(container.querySelector("img")).toBeNull();
  expect(screen.getByText("CAR / WR")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  rerender(<PlayerIdentity name="Example Player" injuryStatus="ACTIVE"/>);
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  rerender(<PlayerIdentity name="Example Player" injuryStatus={null}/>);
  expect(screen.getByRole("img",{name:"Injury status unavailable"})).toBeVisible();
});

test("rest of season keeps confirmed schedules and saved composition available without projection",async()=>{
  vi.spyOn(api,"weeklyLineup").mockResolvedValue(lineup);
  const detail={...snapshot,matchup_periods:[
    {matchup_period_id:10,scoring_weeks:[10],phase:"postseason"},
    {matchup_period_id:11,scoring_weeks:[11],phase:"postseason"},
  ],matchups:[
    {matchup_id:10,matchup_period_id:10,home_team_id:1,away_team_id:null,entry_status:"bye",bracket_type:null},
    {matchup_id:11,matchup_period_id:11,home_team_id:1,away_team_id:null,entry_status:"placeholder",bracket_type:null},
  ]};
  render(<TeamOverview snapshot={detail} managerState={managerState} projectionStatus={{status:"unsupported",message:"Strict capacity"}}/>);
  await userEvent.click(screen.getByRole("button",{name:"Rest of Season"}));
  expect(screen.getByText("Saved bye: 10.")).toBeVisible();
  expect(screen.getByText(/Unconfirmed opponents depend on bracket results/)).toBeVisible();
  expect(screen.getByLabelText("Roster composition")).toHaveTextContent("RB 1");
  expect(screen.queryByRole("table",{name:"Remaining saved schedule"})).not.toBeInTheDocument();
  expect(screen.queryByRole("region",{name:"Lineup metrics"})).not.toBeInTheDocument();
});
