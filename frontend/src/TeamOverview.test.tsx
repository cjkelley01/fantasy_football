import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  saved_starters: [{player_id: 101, lineup_slot_id: 2, projected_points: 10}],
  projected_starters: [{player_id: 101, lineup_slot_id: 2, projected_points: 10}],
  saved_projected_points: 10, optimized_projected_points: 10,
};

afterEach(() => vi.restoreAllMocks());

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
  expect(screen.queryByRole("table", {name: /Legal projected lineup/})).not.toBeInTheDocument();

  view.rerender(<TeamOverview
    snapshot={{...snapshot, first_simulation_week: snapshot.first_simulation_week + 1}}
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
  });
  render(<TeamOverview snapshot={snapshot} managerState={managerState}/>);
  expect(await screen.findByText("Projected gain: 3.00 points.")).toBeVisible();
  expect(screen.getByText("Projected sits: Sanitized Player.")).toBeVisible();
  expect(screen.getByRole("table",{name:/Legal projected lineup/})).toBeVisible();
  expect(screen.queryByRole("table",{name:/Saved starters/})).not.toBeInTheDocument();
});

test("keeps observed assignments and a vacant starter in their configured groups",()=>{
  const player=snapshot.players[0];
  const detail={...snapshot,league_structure:{...snapshot.league_structure!,
    lineup_slot_capacities:[[2,1,"starter"],[6,1,"starter"],[20,1,"bench"],[21,1,"reserve"]] as const},
    players:[player,{...player,player_id:102,display_name:"Saved Bench"},{...player,player_id:103,display_name:"Saved Reserve"}],
    roster_assignments:[...snapshot.roster_assignments,{team_id:1,player_id:102,lineup_slot_id:20},{team_id:1,player_id:103,lineup_slot_id:21}],
  };
  render(<TeamOverview snapshot={detail} managerState={managerState}/>);
  expect(screen.getByRole("row",{name:/TE Vacant in saved lineup/})).toBeVisible();
  expect(screen.getByRole("table",{name:"Bench"})).toHaveTextContent("Saved Bench");
  expect(screen.getByRole("table",{name:"IR"})).toHaveTextContent("Saved Reserve");
});

test("performance preserves ties, multiweek totals and partial coverage",async()=>{
  vi.spyOn(api,"weeklyLineup").mockResolvedValue(lineup);
  vi.spyOn(api,"leagueResults").mockResolvedValue([
    {snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:5,scoring_weeks:[5,6],
      results:[{matchup_id:15,home_team_id:1,away_team_id:3,home_score:140,away_score:140,winner:"TIE"}]},
    {snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:7,scoring_weeks:[7],
      results:[{matchup_id:17,home_team_id:2,away_team_id:1,home_score:130,away_score:140,winner:"AWAY"}]},
  ]);
  const user=userEvent.setup();
  render(<TeamOverview snapshot={snapshot} managerState={managerState}/>);
  await user.click(screen.getByRole("button",{name:"Performance"}));
  await screen.findByText(/Partial coverage: 2 reconciled matchups/);
  expect(screen.getByRole("row",{name:"5, 6 T 140.0 140.0"})).toBeVisible();
  expect(screen.getByRole("row",{name:"7 W 140.0 130.0"})).toBeVisible();
  expect(screen.getAllByText("W5/6, W7")).toHaveLength(2);
  expect(screen.getByText("Last 2 reconciled matchups")).toBeVisible();
});
