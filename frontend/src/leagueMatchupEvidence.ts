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
      if(!match || !Number.isInteger(match.matchup_id) || matches.has(match.matchup_id) || match.home_team_id===match.away_team_id ||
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

type Score = RecentLeagueResults["results"][number];

export function joinMatchupResults(snapshot:SnapshotSummary, periods:readonly RecentLeagueResults[]) {
  const validated=reconciledPeriods(snapshot,periods);
  const savedById=new Map<number,SnapshotSummary["matchups"][number]>();
  const invalidPeriods=new Set<number>();
  const calendar=new Set(snapshot.matchup_periods.map(period=>period.matchup_period_id));
  const firstConfiguredWeek=Math.min(...snapshot.matchup_periods.flatMap(period=>period.scoring_weeks));
  const currentWeek=snapshot.live_scoring?.current_scoring_period;
  const currentPeriodStart=snapshot.matchup_periods.find(period=>
    currentWeek!==undefined && period.scoring_weeks.includes(currentWeek))?.scoring_weeks[0] ?? currentWeek;
  const historyCutoff=currentWeek===undefined || !Number.isFinite(firstConfiguredWeek)
    ? 0 : Math.min(firstConfiguredWeek,currentWeek);
  const teams=new Set(snapshot.teams.map(team=>team.team_id));
  const savedPeriods=new Set(snapshot.matchups.map(row=>row.matchup_period_id));
  const expected=new Map<number,Set<number>>();
  const occupied=new Map<number,Set<number>>();
  for(const row of snapshot.matchups){
    const period=row.matchup_period_id;
    const previous=savedById.get(row.matchup_id);
    if(previous){
      invalidPeriods.add(previous.matchup_period_id);
      invalidPeriods.add(period);
    }
    savedById.set(row.matchup_id,row);
    if(row.entry_status!=="scheduled" && row.entry_status!=="bye")continue;
    const participants=[row.home_team_id,row.away_team_id].filter(id=>id!==null);
    const seen=occupied.get(period) ?? new Set<number>();
    if(participants.length!==(row.entry_status==="bye"?1:2) ||
      new Set(participants).size!==participants.length ||
      participants.some(id=>!teams.has(id) || seen.has(id)))invalidPeriods.add(period);
    participants.forEach(id=>seen.add(id));
    occupied.set(period,seen);
    if(row.entry_status==="scheduled"){
      const ids=expected.get(period) ?? new Set<number>();
      ids.add(row.matchup_id);
      expected.set(period,ids);
    }
  }
  const scoresByPeriod=new Map<number,readonly Score[]>();
  const historicalPeriods=new Map<number,readonly number[]>();
  for(const period of periods){
    const id=period.matchup_period_id;
    // The results endpoint independently reconciles the regular-season prefix.
    // Older periods can precede the snapshot's forward calendar entirely.
    const historical=validated && !calendar.has(id) && !savedPeriods.has(id) &&
      (period.scoring_weeks.at(-1) ?? Infinity)<historyCutoff &&
      snapshot.source_ids.includes(period.source_id) && period.results.length*2===teams.size &&
      period.results.every(score=>!savedById.has(score.matchup_id));
    if(historical){
      historicalPeriods.set(id,period.scoring_weeks);
      scoresByPeriod.set(id,period.results);
      continue;
    }
    if(!validated || !calendar.has(id) || period.results.length!==(expected.get(id)?.size ?? 0) ||
      (currentPeriodStart!==undefined && period.scoring_weeks.some(week=>week>=currentPeriodStart))){
      invalidPeriods.add(id);
    }
    for(const score of period.results){
      if(!score)continue;
      const saved=savedById.get(score.matchup_id);
      if(!saved || saved.matchup_period_id!==id || saved.entry_status!=="scheduled" ||
        saved.home_team_id!==score.home_team_id || saved.away_team_id!==score.away_team_id){
        invalidPeriods.add(id);
        if(saved)invalidPeriods.add(saved.matchup_period_id);
      }
    }
    scoresByPeriod.set(id,period.results);
  }
  for(const id of invalidPeriods){
    scoresByPeriod.delete(id);
    historicalPeriods.delete(id);
  }
  return {scoresByPeriod,invalidPeriods,historicalPeriods};
}
