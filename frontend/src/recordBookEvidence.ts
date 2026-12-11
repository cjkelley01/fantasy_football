import {championshipResult,involvesTeam,isSettled,observedResult,teamResult,uniqueMembership,
  type HistoricalSeason,type HistoricalTeam} from "./historicalEvidence";

export const recordScopes=["regular","playoffs","series"] as const;
export type RecordScope=typeof recordScopes[number];
export const scopeLabel:Record<RecordScope,string>={
  regular:"Regular season",playoffs:"Championship playoffs · single week",series:"Championship playoffs · multiweek series",
};

export function hasCompleteRegularResults(season:HistoricalSeason,team:HistoricalTeam){
  const rows=season.matchups.filter(row=>row.stage==="regular_season" && involvesTeam(row,team.team_id));
  const {wins,losses,ties}=team.regular_season;
  const ids=new Set(season.teams.map(row=>row.team_id));
  return rows.length>0 && new Set(rows.map(row=>row.matchup_id)).size===rows.length &&
    rows.every(row=>isSettled(row) && ids.has(row.home_team_id) && ids.has(row.away_team_id)) &&
    rows.filter(row=>teamResult(row,team.team_id)==="Win").length===wins &&
    rows.filter(row=>teamResult(row,team.team_id)==="Loss").length===losses &&
    rows.filter(row=>teamResult(row,team.team_id)==="Tie").length===ties;
}

export function gameCorpus(season:HistoricalSeason,scope:RecordScope){
  const group=season.matchups.filter(row=>scope==="regular"?row.stage==="regular_season":row.stage==="championship_playoffs");
  const complete=scope==="regular"
    ? season.teams.length>0 && season.teams.every(team=>hasCompleteRegularResults(season,team))
    : Boolean(championshipResult(season).final) && group.every(row=>isSettled(row) || observedResult(row)==="bye");
  const teamIds=new Set(season.teams.map(team=>team.team_id));
  if(!complete || new Set(group.map(row=>row.matchup_id)).size!==group.length ||
    group.some(row=>row.home_team_id!==null && !teamIds.has(row.home_team_id) ||
      row.away_team_id!==null && !teamIds.has(row.away_team_id)))return null;
  return group.filter(isSettled).filter(row=>scope==="series"?row.scoring_periods.length>1:row.scoring_periods.length===1);
}

export function historicalMeetings(seasons:readonly HistoricalSeason[],left:string,right:string){
  return seasons.flatMap(season=>{
    const a=uniqueMembership(season,left),b=uniqueMembership(season,right);
    if(!a || !b || a.team_id===b.team_id)return [];
    const shared=a.manager_ids.length!==1 || b.manager_ids.length!==1;
    const complete=hasCompleteRegularResults(season,a) && hasCompleteRegularResults(season,b);
    const meetings=season.matchups.filter(row=>involvesTeam(row,a.team_id) && involvesTeam(row,b.team_id));
    const duplicateIds=new Set(meetings.filter((row,index)=>meetings.findIndex(item=>item.matchup_id===row.matchup_id)!==index)
      .map(row=>row.matchup_id));
    const rows=meetings.filter(isSettled).filter(game=>!duplicateIds.has(game.matchup_id)).map(game=>({game,result:teamResult(game,a.team_id),
      pointsFor:game.home_team_id===a.team_id?game.home_score:game.away_score,
      pointsAgainst:game.home_team_id===a.team_id?game.away_score:game.home_score}));
    return [{season,a,b,shared,complete:complete && rows.length===meetings.length,rows}];
  });
}
