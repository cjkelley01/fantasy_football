import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {CurrentObservedAnalytics} from "./ObservedLeagueAnalytics";
import {api} from "./lib/api";
import type {SnapshotSummary,RecentLeagueResults} from "./types/api";
const snapshot={snapshot_id:"a",canonical_sha256:"verified",season:2023,teams:[1,2,3,4].map(team_id=>({team_id,display_name:`Team ${team_id}`})),matchup_periods:[{matchup_period_id:1,scoring_weeks:[1],phase:"regular_season"}]} as unknown as SnapshotSummary;
const results:RecentLeagueResults[]=[{snapshot_id:"a",source_id:"source",matchup_period_id:1,scoring_weeks:[1],results:[{matchup_id:1,home_team_id:1,away_team_id:2,home_score:100,away_score:90,winner:"HOME"},{matchup_id:2,home_team_id:3,away_team_id:4,home_score:120,away_score:110,winner:"HOME"}]}];
test("explicit read of exact saved scores, comparison, and source disclosure",async()=>{
 const read=vi.spyOn(api,"leagueResults").mockResolvedValue(results);
 render(<CurrentObservedAnalytics snapshot={snapshot}/>);expect(read).not.toHaveBeenCalled();
 await userEvent.click(screen.getByRole("button",{name:"Open observed performance"}));
 const table=await screen.findByRole("table",{name:"Observed performance metrics"});expect(read).toHaveBeenCalledTimes(1);expect(read.mock.calls[0][0]).toBe("a");
 expect(within(table).getByRole("row",{name:/Team 1/})).toHaveTextContent("1-2-0");
 await userEvent.selectOptions(screen.getByLabelText("Team comparison"),"1");await userEvent.selectOptions(screen.getByLabelText("Compare with"),"3");
 expect(within(table).queryByRole("row",{name:/Team 2/})).not.toBeInTheDocument();expect(within(table).getByRole("row",{name:/Team 3/})).toBeInTheDocument();
 expect(read).toHaveBeenCalledTimes(1);read.mockRestore();
});
test("wrong snapshot is not displayed",async()=>{
 const read=vi.spyOn(api,"leagueResults").mockResolvedValue([{...results[0],snapshot_id:"old"}]);
 render(<CurrentObservedAnalytics snapshot={snapshot}/>);await userEvent.click(screen.getByRole("button",{name:"Open observed performance"}));
 expect(await screen.findByText("No verified comparable results")).toBeVisible();expect(screen.queryByRole("table")).not.toBeInTheDocument();read.mockRestore();
});
