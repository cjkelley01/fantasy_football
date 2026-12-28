import {observedAnalytics} from "./leaguePerformanceEvidence";
import type {HistoricalGame} from "./historicalEvidence";
const teams=[1,2,3,4].map(id=>({id,name:String(id)}));
const game=(id:number,home:number,away:number,h:number,a:number):HistoricalGame=>({matchup_id:id,scoring_periods:[1],stage:"regular_season",playoff_round:null,home_team_id:home,away_team_id:away,home_score:h,away_score:a,winner:h===a?"TIE":h>a?"HOME":"AWAY"});
test("complete tied period gives exact all-play and schedule luck",()=>{
 const result=observedAnalytics(teams,[{id:"1",weeks:[1],games:[game(1,1,2,100,100),game(2,3,4,80,120)]}],"regular_season",1);
 expect(result.included).toEqual(["1"]);expect(result.rows[0]).toMatchObject({wins:1,losses:1,ties:1,rate:.5,neutral:.5,actual:.5,luck:0,for:100,against:100,sd:0});
 expect(result.rows[3]).toMatchObject({wins:3,neutral:1,actual:1,luck:0});
});
test("missing score, duplicate and unequal length fail closed",()=>{
 const missing={...game(2,3,4,80,120),home_score:null};
 for(const games of [[game(1,1,2,100,100),missing],[game(1,1,2,100,100),game(2,1,4,80,120)],[game(1,1,2,100,100)]]){
 const r=observedAnalytics(teams,[{id:"1",weeks:[1],games}],"regular_season",1);expect(r.included).toEqual([]);expect(r.rows[0].luck).toBeNull();}
 expect(observedAnalytics(teams,[{id:"1",weeks:[1,2],games:[]}],"regular_season",1).excluded).toHaveLength(1);
});
test("postseason bye is shown separately and does not become a head-to-head result",()=>{
 const bye={...game(3,3,4,80,120),stage:"championship_playoffs" as const,playoff_round:1,away_team_id:null,winner:"UNDECIDED" as const};
 const r=observedAnalytics(teams,[{id:"1",weeks:[1],games:[bye]}],"championship_playoffs",1);expect(r.rows[2].byes).toEqual([{period:"1",score:80}]);expect(r.rows[2].luck).toBeNull();
});

test("one actual win can yield positive schedule luck on the identical comparison period",()=>{
 const r=observedAnalytics(teams,[{id:"1",weeks:[1],games:[game(1,1,2,100,90),game(2,3,4,120,110)]}],"regular_season",1);
 expect(r.rows[0]).toMatchObject({wins:1,losses:2,ties:0,actual:1,matched:1});
 expect(r.rows[0].neutral).toBeCloseTo(1/3);expect(r.rows[0].luck).toBeCloseTo(2/3);
 expect(r.rows.reduce((sum,row)=>sum+(row.luck??0),0)).toBeCloseTo(0);
});
