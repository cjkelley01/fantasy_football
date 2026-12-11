import {championshipResult,comparableScores,observedResult,type HistoricalGame,type HistoricalSeason} from "./historicalEvidence";
import {gameCorpus,historicalMeetings} from "./recordBookEvidence";

const single:HistoricalGame={matchup_id:1,scoring_periods:[1],stage:"regular_season",playoff_round:null,
  home_team_id:1,away_team_id:2,home_score:103,away_score:80,winner:"HOME"};
const multi={...single,matchup_id:2,scoring_periods:[2,3],home_score:999,away_score:998} as const;
const bye:HistoricalGame={...single,matchup_id:3,stage:"championship_playoffs",playoff_round:1,
  away_team_id:null,home_score:null,away_score:null,winner:"UNDECIDED"};
const winner={...single,matchup_id:4,stage:"championship_playoffs",playoff_round:2} as const;
const season:HistoricalSeason={season:2025,champion_team_id:1,
  teams:[
    {team_id:1,team_name:"Harbor",manager_ids:["a","co"],final_rank:1,playoff_seed:2,
      regular_season:{wins:1,losses:0,ties:0,points_for:103,points_against:80}},
    {team_id:2,team_name:"Union",manager_ids:["b"],final_rank:2,playoff_seed:1,
      regular_season:{wins:0,losses:1,ties:0,points_for:80,points_against:103}},
  ],
  matchups:[single,bye,winner],
};

test("fails closed for conflicting winners, ties and championship finals",()=>{
  expect(observedResult({...single,winner:"AWAY"})).toBe("inconsistent");
  expect(observedResult({...single,away_score:103,winner:"HOME"})).toBe("inconsistent");
  expect(observedResult({...single,away_score:103,winner:"TIE"})).toBe("TIE");
  expect(championshipResult(season).final).toBe(winner);
  const disputed={...season,matchups:[single,bye,{...winner,home_score:79}]};
  expect(championshipResult(disputed).final).toBeUndefined();
  expect(championshipResult(disputed).runnerUp).toBeUndefined();
  expect(gameCorpus(disputed,"playoffs")).toBeNull();
});

test("weekly extrema exclude byes, unresolved scores, mismatches and incompatible totals",()=>{
  const all=[single,{...multi,scoring_periods:[2,3]},{...bye,home_score:10000},
    {...single,matchup_id:5,home_score:12000,winner:"UNDECIDED"} as HistoricalGame,
    {...single,matchup_id:6,home_score:13000,winner:"AWAY"} as HistoricalGame];
  expect(comparableScores(all).map(row=>row.matchup_id)).toEqual([1]);
  expect(comparableScores(all,"2,3").map(row=>row.matchup_id)).toEqual([2]);
  expect(gameCorpus({...season,matchups:[bye,winner]},"regular")).toBeNull();
});

test("keys meetings by scoped manager identity, not renamed teams, and keeps shared attribution explicit",()=>{
  const previous={...season,season:2024,teams:season.teams.map(team=>team.team_id===1?
    {...team,team_name:"Old Harbor"}:team)};
  const results=historicalMeetings([previous,season],"co","b");
  expect(results.map(row=>[row.a.team_name,row.shared,row.complete])).toEqual([["Old Harbor",true,true],["Harbor",true,true]]);
  expect(historicalMeetings([season],"a","co")).toEqual([]);
  const ambiguous={...season,teams:[...season.teams,{...season.teams[1],team_id:3,manager_ids:["a"]}]};
  expect(historicalMeetings([ambiguous],"a","b")).toEqual([]);
  const duplicate={...season,matchups:[...season.matchups,single]};
  const [invalid]=historicalMeetings([duplicate],"a","b");
  expect(invalid.complete).toBe(false);
  expect(invalid.rows.map(row=>row.game.matchup_id)).toEqual([4]);
});

test("preserves exact meeting identity and reverses wins and losses without reversing ties",()=>{
  const tie={...single,matchup_id:8,scoring_periods:[2],home_score:90,away_score:90,winner:"TIE"} as const;
  const fixture={...season,teams:season.teams.map((team,index)=>({...team,manager_ids:[index===0?"a":"b"],
    regular_season:{...team.regular_season,ties:1}})),matchups:[single,{...tie,scoring_periods:[2]},winner]};
  const [forward]=historicalMeetings([fixture],"a","b");
  const [reverse]=historicalMeetings([fixture],"b","a");
  expect(forward.complete && reverse.complete).toBe(true);
  expect(forward.rows.map(row=>[row.game.matchup_id,row.result,row.pointsFor])).toEqual([[1,"Win",103],[8,"Tie",90],[4,"Win",103]]);
  expect(reverse.rows.map(row=>[row.game.matchup_id,row.result,row.pointsAgainst])).toEqual([[1,"Loss",103],[8,"Tie",90],[4,"Loss",103]]);
});

test("keeps verified meetings inspectable while rejecting totals for absent or contradictory results",()=>{
  const tie:HistoricalGame={...single,matchup_id:8,scoring_periods:[2],home_score:90,away_score:90,winner:"TIE"};
  const fixture={...season,teams:season.teams.map((team,index)=>({...team,manager_ids:[index===0?"a":"b"],
    regular_season:{...team.regular_season,ties:1}}))};
  for(const matchups of [[single,winner],[single,winner,{...tie,winner:"AWAY"} as HistoricalGame]]){
    const [partial]=historicalMeetings([{...fixture,matchups}],"a","b");
    expect(partial.complete).toBe(false);
    expect(partial.rows.map(row=>row.game.matchup_id)).toEqual([1,4]);
  }
});
