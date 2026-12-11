import {comparableRecentWindow,isRemainingPeriod,reconciledPeriods} from "./leagueMatchupEvidence";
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
