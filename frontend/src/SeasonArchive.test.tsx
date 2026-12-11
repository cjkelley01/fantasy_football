import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { api } from "./lib/api";
import { SeasonArchive } from "./SeasonArchive";
import type { CglHistory } from "./types/api";

const season = (year: number, name: string): CglHistory["seasons"][number] => ({
  season: year, champion_team_id: 1,
  teams: [{ team_id: 1, team_name: name, manager_ids: [], final_rank: 1,
    regular_season: { wins: 1, losses: 0, ties: 0, points_for: 12, points_against: 0 } }],
  matchups: [{ matchup_id: 1, scoring_periods: [15], stage: "championship_playoffs",
    playoff_round: 1, home_team_id: 1, away_team_id: null, home_score: null,
    away_score: null, winner: "UNDECIDED" }],
});

afterEach(() => vi.restoreAllMocks());

test("loads backed history and switches completed years without fabricating bye scores", async () => {
  vi.spyOn(api, "cglHistory").mockResolvedValue({
    league_id: 7, source: { revision: "a".repeat(40), sha256: "b".repeat(64) },
    seasons: [season(2024, "Harbor"), season(2025, "Coast")],
  });
  render(<SeasonArchive />);
  expect(await screen.findByRole("heading",{name:"Coast"})).toBeVisible();
  await userEvent.click(screen.getByRole("button",{name:"Playoffs"}));
  const bracket = within(screen.getByRole("table", { name: "Championship bracket" }));
  expect(bracket.getByText("Bye")).toBeInTheDocument();
  expect(bracket.getByText("Coast · Unavailable")).toBeInTheDocument();
  await userEvent.setup().selectOptions(screen.getByRole("combobox", { name: "Season" }), "2024");
  await userEvent.click(screen.getByRole("button",{name:"Overview"}));
  expect(screen.getByRole("heading",{name:"Harbor"})).toBeVisible();
});

test("distinguishes no archive configuration", async () => {
  vi.spyOn(api, "cglHistory").mockResolvedValue(null);
  render(<SeasonArchive />);
  expect(await screen.findByText("CGL history is not configured.")).toBeInTheDocument();
});

test("shows source seed separately from placement and opens exact multiweek or tie evidence",async()=>{
  const detail=season(2025,"Coast");
  detail.teams[0].playoff_seed=2;
  detail.teams[0].manager_ids=["owner","co-owner"];
  detail.teams.push({...detail.teams[0],team_id:2,team_name:"Harbor",manager_ids:[],playoff_seed:1,final_rank:2});
  detail.matchups.push({matchup_id:2,stage:"regular_season",playoff_round:null,
    scoring_periods:[4,5],home_team_id:2,away_team_id:1,home_score:20,away_score:20,winner:"TIE"});
  vi.spyOn(api,"cglHistory").mockResolvedValue({league_id:7,source:{revision:"a".repeat(40),sha256:"b".repeat(64)},seasons:[detail]});
  const user=userEvent.setup();
  render(<SeasonArchive manager={{leagueId:7,id:"co-owner",name:"Blair"}}/>);
  expect(await screen.findByText(/Shared team/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Standings"}));
  const standings=screen.getByRole("table",{name:"Final standings"});
  const cells=within(within(standings).getByRole("row",{name:/Coast/})).getAllByRole("cell");
  expect(cells.slice(0,2).map(cell=>cell.textContent)).toEqual(["#1","2"]);
  await user.click(screen.getByRole("button",{name:"Weekly results"}));
  await user.selectOptions(screen.getByLabelText("Scoring period"),"4,5");
  expect(screen.getByText("Combined total")).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Weeks 4, 5 matchup 2"}));
  expect(screen.getByRole("heading",{name:"Weeks 4, 5 matchup"})).toHaveFocus();
  expect(screen.getByText("Tie",{exact:true})).toBeVisible();
});

test("partial or unavailable years do not inherit another season's champion",async()=>{
  vi.spyOn(api,"cglHistory").mockResolvedValue({league_id:7,source:{revision:"a".repeat(40),sha256:"b".repeat(64)},seasons:[season(2025,"Coast")]});
  render(<SeasonArchive selection={{year:2026}} navigate={vi.fn()}/>);
  expect(await screen.findByText(/Completed results for 2026 are unavailable/)).toBeVisible();
  expect(screen.queryByRole("heading",{name:/champion/})).not.toBeInTheDocument();
});

test("withholds a conflicting final and excludes its scores and an unresolved score from weekly highlights",async()=>{
  const detail=season(2025,"Coast");
  detail.teams.push({...detail.teams[0],team_id:2,team_name:"Harbor",final_rank:2});
  detail.matchups.push(
    {...detail.matchups[0],matchup_id:2,playoff_round:2,away_team_id:2,home_score:10,away_score:900,winner:"HOME"},
    {...detail.matchups[0],matchup_id:3,stage:"regular_season",playoff_round:null,scoring_periods:[1],
      away_team_id:2,home_score:25,away_score:12,winner:"HOME"},
    {...detail.matchups[0],matchup_id:4,stage:"regular_season",playoff_round:null,scoring_periods:[2],
      away_team_id:2,home_score:10000,away_score:12,winner:"UNDECIDED"},
  );
  vi.spyOn(api,"cglHistory").mockResolvedValue({league_id:7,source:{revision:"a".repeat(40),sha256:"b".repeat(64)},seasons:[detail]});
  const user=userEvent.setup();
  render(<SeasonArchive/>);
  expect(await screen.findByRole("heading",{name:"Coast"})).toBeVisible();
  expect(screen.queryByText(/Runner-up/)).not.toBeInTheDocument();
  expect(screen.queryByText(/900/)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Playoffs"}));
  expect(screen.getAllByText("Conflicting result evidence").length).toBeGreaterThan(0);
  expect(screen.queryByText(/900/)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button",{name:"Weekly results"}));
  expect(screen.getByText(/High score/)).toHaveTextContent("25");
  expect(screen.queryByText(/10,000/)).not.toBeInTheDocument();
});
