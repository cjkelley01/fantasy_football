import type {RecentLeagueResults,SnapshotSummary} from "./types/api";

export function reconciledPeriods(snapshot:SnapshotSummary, periods:readonly RecentLeagueResults[]) {
  const calendar=new Map(snapshot.matchup_periods.map(period=>[period.matchup_period_id,period]));
  const teams=new Set(snapshot.teams.map(team=>team.team_id));
  const ids=new Set<number>(), weeks=new Set<number>(), matches=new Set<number>();
  for(const period of periods){
    const configured=calendar.get(period.matchup_period_id);
    const seen=new Set<number>();
    if(period.snapshot_id!==snapshot.snapshot_id || ids.has(period.matchup_period_id) ||
      !period.scoring_weeks.length || period.scoring_weeks.some((week,i)=>
        !Number.isInteger(week) || week<1 || weeks.has(week) || (i>0 && week!==period.scoring_weeks[i-1]+1)) ||
      configured && (configured.phase==="postseason" || configured.scoring_weeks.join(",")!==period.scoring_weeks.join(",")))return null;
    ids.add(period.matchup_period_id);
    period.scoring_weeks.forEach(week=>weeks.add(week));
    for(const match of period.results){
      if(matches.has(match.matchup_id) || match.home_team_id===match.away_team_id ||
        !["HOME","AWAY","TIE"].includes(match.winner) ||
        !Number.isFinite(match.home_score) || !Number.isFinite(match.away_score))return null;
      for(const team of [match.home_team_id,match.away_team_id]){
        if(!teams.has(team) || seen.has(team))return null;
        seen.add(team);
      }
      matches.add(match.matchup_id);
    }
  }
  return [...periods].sort((a,b)=>a.scoring_weeks[0]-b.scoring_weeks[0]);
}

export function comparableRecentWindow(snapshot:SnapshotSummary, ordered:readonly RecentLeagueResults[]) {
  const latest=ordered.at(-1);
  if(!latest)return [];
  const selected=ordered.filter(period=>period.scoring_weeks.length===latest.scoring_weeks.length).slice(-4);
  const first=selected[0].scoring_weeks[0];
  const last=latest.scoring_weeks.at(-1)!;
  const weeks=new Set(ordered.flatMap(period=>period.scoring_weeks));
  for(let week=first;week<=last;week++)if(!weeks.has(week))return [];
  const completed=snapshot.live_scoring?.last_fully_completed_period;
  const expectedEnd=Math.max(last,completed ?? last);
  const coveredIds=new Set(ordered.map(period=>period.matchup_period_id));
  if(snapshot.matchup_periods.some(period=>period.phase!=="postseason" &&
    (period.scoring_weeks.at(-1) ?? Infinity)<=expectedEnd &&
    (period.scoring_weeks[0]>=first || selected.length<4) && !coveredIds.has(period.matchup_period_id)))return [];
  return selected;
}

export function isRemainingPeriod(snapshot:SnapshotSummary,weeks:readonly number[]) {
  const live=snapshot.live_scoring;
  const first=weeks[0];
  if(!live || first===undefined || (live.last_fully_completed_period ?? 0)>=first)return false;
  return first>live.current_scoring_period || (first===live.current_scoring_period &&
    live.weeks?.some(week=>week.scoring_week===first && week.status==="unplayed")===true);
}
