import {leagueReport,swapSchedules,closestGames} from "./leagueReportingEvidence";
import type {HistoricalGame} from "./historicalEvidence";
const teams=[1,2,3,4].map(id=>({id,name:`Team ${id}`}));
const game=(id:number,week:number,h:number,a:number,hs:number,as:number):HistoricalGame=>({matchup_id:id,scoring_periods:[week],stage:"regular_season",playoff_round:null,home_team_id:h,away_team_id:a,home_score:hs,away_score:as,winner:hs===as?"TIE":hs>as?"HOME":"AWAY"});
const periods=[{id:"1",weeks:[1],games:[game(1,1,1,2,100,90),game(2,1,3,4,120,110)]},{id:"2",weeks:[2],games:[game(3,2,1,3,80,80),game(4,2,2,4,100,120)]}];
test("reciprocal swap preserves direct meeting and score assignments",()=>{
 const r=swapSchedules(teams,periods,"regular_season",1,1,2);expect(r.reason).toBeNull();
 expect(r.rows.find(r=>r.id===1)).toMatchObject({games:2,actual:1.5,swapped:1,difference:-.5});
 expect(r.rows.find(r=>r.id===2)).toMatchObject({games:2,actual:0,swapped:1,difference:1});
 expect(r.rows.reduce((sum,r)=>sum+r.difference,0)).toBeCloseTo(0);
});
test("withhold incomplete schedules and preserve stage separation",()=>{
 expect(swapSchedules(teams,[{...periods[0],games:periods[0].games.slice(0,1)}],"regular_season",1,1,2).rows).toEqual([]);
 expect(swapSchedules(teams,periods,"championship_playoffs",1,1,2).rows).toEqual([]);
});
test("progression, rolling and opponent strength use settled comparable periods",()=>{
 const report=leagueReport(teams,periods,"regular_season",1);
 expect(report.progression[1].rows.find(r=>r.id===1)).toMatchObject({actual:1.5,rolling:90,observedRank:1});
 expect(closestGames(periods[0])).toHaveLength(2);
});
