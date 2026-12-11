import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {LeagueDashboard} from "./LeagueDashboard";
import {api} from "./lib/api";
import {snapshot} from "./test/fixtures";
import type {RecentLeagueResults} from "./types/api";

function period(week:number,weeks:readonly number[]=[week]):RecentLeagueResults {
  return {snapshot_id:snapshot.snapshot_id,source_id:"fixture",matchup_period_id:week,scoring_weeks:weeks,
    results:[{matchup_id:week,home_team_id:1,away_team_id:2,home_score:20,away_score:10,winner:"HOME"}]};
}
afterEach(()=>vi.restoreAllMocks());

test("keeps official ties, scopes recent scoring to four comparable periods, and supports team comparison",async()=>{
  vi.spyOn(api,"sharedForecast").mockResolvedValue(null);
  vi.spyOn(api,"snapshotBaselineStatus").mockResolvedValue(null);
  const detail={...snapshot,teams:snapshot.teams.map(team=>
    team.team_id===3?{...team,standing:2}:team.team_id===4?{...team,standing:null}:team)};
  const user=userEvent.setup();
  render(<LeagueDashboard snapshot={detail} managerId={1} openArchive={vi.fn()} openForecast={vi.fn()} openPlayoffRace={vi.fn()}
    periods={[period(1),period(2,[2,3]),period(4),period(5),period(6),period(7)]}/>);
  const standings=within(screen.getByRole("region",{name:"Current league standings"}));
  expect(standings.getByText("Championship cutoff unavailable in this ordering.")).toBeVisible();
  expect(standings.getByRole("row",{name:/North Harbor/})).toHaveAttribute("data-manager","true");
  expect(standings.getAllByRole("row").at(-1)).toHaveTextContent("Red Zone Club");
  await user.click(screen.getByRole("button",{name:"Compare recent scoring"}));
  expect(screen.getByText(/4 comparable completed periods: Week 4, Week 5, Week 6, Week 7/)).toBeVisible();
  const rankings=within(screen.getByRole("region",{name:"Scoring ranking table"}));
  expect(rankings.getByRole("row",{name:"North Harbor 80 40 40"})).toBeVisible();
  expect(rankings.getByRole("row",{name:/Fourth & Long/})).toHaveTextContent("Unavailable");
  await user.click(screen.getByRole("button",{name:"Team Comparison"}));
  await user.selectOptions(screen.getByLabelText("Team 2"),"2");
  expect(screen.getByRole("heading",{name:"Sunday Union"})).toBeVisible();
  expect(screen.getAllByText(/Head-to-head coverage:/)).toHaveLength(2);
});
