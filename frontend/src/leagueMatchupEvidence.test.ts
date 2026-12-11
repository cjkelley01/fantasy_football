import {comparableRecentWindow,isRemainingPeriod,joinMatchupResults,reconciledPeriods} from "./leagueMatchupEvidence";
import {snapshot} from "./test/fixtures";
import type {LiveScoringSummary,RecentLeagueResults} from "./types/api";

const periods=Array.from({length:5},(_,index):RecentLeagueResults=>({
  snapshot_id:snapshot.snapshot_id,source_id:"test",matchup_period_id:index+1,scoring_weeks:[index+1],
  results:[{matchup_id:index+1,home_team_id:1,away_team_id:2,home_score:10,away_score:8,winner:"HOME"}],
}));
const live:LiveScoringSummary={
  current_scoring_period:6,last_fully_completed_period:5,earliest_unresolved_period:6,next_fully_unplayed_period:7,
  supported_simulation_week:1,partial_week_simulation_required:true,boundary_method:"unresolved",boundary_rationale:"",
  weeks:[{scoring_week:6,status:"partial",rationale:""}],unresolved_capabilities:[],
};
const saved={...snapshot,live_scoring:live,matchup_periods:periods.map(row=>({
  matchup_period_id:row.matchup_period_id,scoring_weeks:row.scoring_weeks,phase:"regular_season",
}))};

test("uses the latest four comparable periods and withholds averages when a period is missing",()=>{
  expect(comparableRecentWindow(saved,reconciledPeriods(saved,[...periods].reverse())!).
    map(row=>row.matchup_period_id)).toEqual([2,3,4,5]);
  expect(comparableRecentWindow(saved,periods.filter(row=>row.matchup_period_id!==3))).toEqual([]);
  expect(comparableRecentWindow(saved,periods.slice(0,-1))).toEqual([]);
});

test("rejects repeated period, inconsistent week identity, or a repeated team result",()=>{
  const [first,...rest]=periods;
  expect(reconciledPeriods(saved,[first,...periods])).toBeNull();
  expect(reconciledPeriods(saved,[{...first,scoring_weeks:[2]},...rest])).toBeNull();
  expect(reconciledPeriods(saved,[{...first,results:[...first.results,{...first.results[0],matchup_id:99}]},...rest])).toBeNull();
});

test("uses saved scoring status for upcoming pairings independently of the simulation start",()=>{
  expect(isRemainingPeriod(saved,[1])).toBe(false);
  expect(isRemainingPeriod(saved,[5,6])).toBe(false);
  expect(isRemainingPeriod(saved,[6,7])).toBe(false);
  expect(isRemainingPeriod(saved,[7])).toBe(true);
  expect(isRemainingPeriod({...saved,live_scoring:{...live,weeks:[{scoring_week:6,status:"unplayed",rationale:""}]}},[6])).toBe(true);
  expect(isRemainingPeriod({...saved,live_scoring:null},[7])).toBe(false);
});

const savedSchedule={
  ...saved,
  matchups:[
    {matchup_id:1,matchup_period_id:1,home_team_id:1,away_team_id:2,entry_status:"scheduled",bracket_type:null},
    {matchup_id:6,matchup_period_id:1,home_team_id:3,away_team_id:4,entry_status:"scheduled",bracket_type:null},
    {matchup_id:2,matchup_period_id:2,home_team_id:1,away_team_id:2,entry_status:"scheduled",bracket_type:null},
  ],
};
const final={...periods[0],results:[periods[0].results[0],
  {...periods[0].results[0],matchup_id:6,home_team_id:3,away_team_id:4}]};

test("requires a complete one-to-one schedule join for each reconciled period",()=>{
  expect(joinMatchupResults(savedSchedule,[final]).scoresByPeriod.get(1)).toEqual(final.results);
  for(const results of [
    [final.results[0]],
    [final.results[0],{...final.results[1],matchup_id:99}],
    [final.results[0],{...final.results[1],home_team_id:4,away_team_id:3}],
    [final.results[0],{...final.results[1],matchup_id:2}],
    [final.results[0],final.results[0]],
  ]){
    const checked=joinMatchupResults(savedSchedule,[{...final,results}]);
    expect(checked.invalidPeriods.has(1)).toBe(true);
    expect(checked.scoresByPeriod.has(1)).toBe(false);
  }
  expect(joinMatchupResults(savedSchedule,[{...final,scoring_weeks:[2]}]).scoresByPeriod.size).toBe(0);
  expect(joinMatchupResults(savedSchedule,[final,final]).scoresByPeriod.size).toBe(0);
});

test("withholds results when a saved entry is missing or duplicated and marks both implicated periods",()=>{
  const [first,second,third]=savedSchedule.matchups;
  expect(joinMatchupResults({...savedSchedule,matchups:[first,third]},[final]).invalidPeriods.has(1)).toBe(true);
  const duplicate=joinMatchupResults({...savedSchedule,matchups:[first,second,third,
    {...first,matchup_period_id:2}]},[final,periods[1]]);
  expect([...duplicate.invalidPeriods]).toEqual([1,2]);
  expect(duplicate.scoresByPeriod.size).toBe(0);
  expect(joinMatchupResults(savedSchedule,[]).scoresByPeriod.size).toBe(0);
});

test("keeps independently reconciled history separate from missing entries in the saved schedule",()=>{
  const historic={...final,source_id:snapshot.source_ids[0]};
  const forwardOnly={...savedSchedule,matchup_periods:savedSchedule.matchup_periods.slice(1),
    matchups:savedSchedule.matchups.filter(row=>row.matchup_period_id!==1)};
  expect(joinMatchupResults(forwardOnly,[historic]).historicalPeriods.get(1)).toEqual([1]);
  expect(joinMatchupResults(forwardOnly,[{...historic,source_id:"other"}]).scoresByPeriod.size).toBe(0);
  expect(joinMatchupResults(forwardOnly,[{...historic,results:historic.results.slice(0,1)}]).scoresByPeriod.size).toBe(0);
  expect(joinMatchupResults({...forwardOnly,matchup_periods:savedSchedule.matchup_periods},[historic]).
    historicalPeriods.has(1)).toBe(false);
});

test("does not treat a result attached to the open scoring period as a final",()=>{
  const open={...savedSchedule,live_scoring:{...live,current_scoring_period:1,last_fully_completed_period:null}};
  const joined=joinMatchupResults(open,[final]);
  expect(joined.invalidPeriods.has(1)).toBe(true);
  expect(joined.scoresByPeriod.size).toBe(0);
});
