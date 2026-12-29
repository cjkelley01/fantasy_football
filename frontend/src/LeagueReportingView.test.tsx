import type {HistoricalGame} from "./historicalEvidence";
const teams=[1,2,3,4].map(id=>({id,name:`Team ${id}`}));
const game=(id:number,week:number,h:number,a:number,hs:number,as:number):HistoricalGame=>({matchup_id:id,scoring_periods:[week],stage:"regular_season",playoff_round:null,home_team_id:h,away_team_id:a,home_score:hs,away_score:as,winner:hs===as?"TIE":hs>as?"HOME":"AWAY"});
const periods=[{id:"1",weeks:[1],games:[game(1,1,1,2,100,90),game(2,1,3,4,120,110)]},{id:"2",weeks:[2],games:[game(3,2,1,3,80,80),game(4,2,2,4,100,120)]}];

import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {LeagueReporting} from "./LeagueReporting";

test("report season, window, export and explicit reciprocal selection",async()=>{
 render(<LeagueReporting teams={teams} periods={periods} stage="regular_season" length={1} source="verified sample" season={2023} scheduleVerified={true}/>);
 expect(screen.getByRole("heading",{name:"2023 regular season report"})).toBeVisible();
 await userEvent.selectOptions(screen.getByLabelText("Report window"),"1");
 expect(within(screen.getByRole("table",{name:"Period performance progression"})).getAllByRole("row")).toHaveLength(5);
 await userEvent.click(screen.getByText("Schedule swap comparison"));await userEvent.selectOptions(screen.getByLabelText("First team"),"1");await userEvent.selectOptions(screen.getByLabelText("Second team"),"2");
 expect(screen.getByRole("table",{name:"Swapped schedule results"})).toBeVisible();
 const href=screen.getByRole("link",{name:"Export source-bound report (JSON)"}).getAttribute("href")!;
 const data=JSON.parse(decodeURIComponent(href.split(",")[1]));expect(data.season).toBe(2023);expect(data.source).toBe("verified sample");expect(data.progression).toHaveLength(1);
});
