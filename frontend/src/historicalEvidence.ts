import type {CglHistory} from "./types/api";

export type HistoricalSeason=CglHistory["seasons"][number];
export type HistoricalTeam=HistoricalSeason["teams"][number];
export type HistoricalGame=HistoricalSeason["matchups"][number];

export const historicalPoints=new Intl.NumberFormat(undefined,{maximumFractionDigits:15});
export const historicalRecord=(team:HistoricalTeam)=>
  [team.regular_season.wins,team.regular_season.losses,team.regular_season.ties].join("–");
export const historicalPeriod=(game:HistoricalGame)=>
  game.scoring_periods.length===1?"Week "+game.scoring_periods[0]:"Weeks "+game.scoring_periods.join(", ");
export const periodKey=(game:HistoricalGame)=>game.scoring_periods.join(",");
export const involvesTeam=(game:HistoricalGame,id:number)=>game.home_team_id===id || game.away_team_id===id;

export function observedResult(game:HistoricalGame){
  const {home_team_id:home,away_team_id:away,home_score,away_score,winner,scoring_periods:periods}=game;
  if(!periods.length || periods.some((week,i)=>!Number.isInteger(week) || week<1 || (i>0 && week<=periods[i-1])))
    return "inconsistent";
  if((home===null)!==(away===null) && game.stage==="championship_playoffs" && winner==="UNDECIDED")
    return "bye";
  if(home===null || away===null || home===away)return "inconsistent";
  if(winner==="UNDECIDED")return "unavailable";
  if(home_score===null || away_score===null || !Number.isFinite(home_score) || !Number.isFinite(away_score))
    return "inconsistent";
  const scored=home_score===away_score?"TIE":home_score>away_score?"HOME":"AWAY";
  return scored===winner ? winner : "inconsistent";
}

export function verifiedWinner(game:HistoricalGame){
  const result=observedResult(game);
  return result==="HOME"?game.home_team_id:result==="AWAY"?game.away_team_id:null;
}

export function isSettled(game:HistoricalGame):game is HistoricalGame & {
  home_team_id:number;away_team_id:number;home_score:number;away_score:number;
}{
  const result=observedResult(game);
  return result==="HOME" || result==="AWAY" || result==="TIE";
}

export function comparableScores(games:readonly HistoricalGame[],key=""){
  return games.filter(game=>isSettled(game) && (key?periodKey(game)===key:game.scoring_periods.length===1));
}

export function championshipResult(season:HistoricalSeason){
  const champion=season.teams.find(team=>team.team_id===season.champion_team_id && team.final_rank===1);
  const bracket=season.matchups.filter(game=>game.stage==="championship_playoffs" && game.playoff_round!==null);
  const lastRound=Math.max(...bracket.map(game=>game.playoff_round!));
  const finals=bracket.filter(game=>game.playoff_round===lastRound);
  const final=finals.length===1 && champion && verifiedWinner(finals[0])===champion.team_id?finals[0]:undefined;
  const runnerUp=final && season.teams.find(team=>team.final_rank===2 && involvesTeam(final,team.team_id));
  return {champion,final,runnerUp};
}

export function uniqueMembership(season:HistoricalSeason,manager:string){
  const teams=season.teams.filter(team=>team.manager_ids?.includes(manager));
  return teams.length===1?teams[0]:undefined;
}

export function teamResult(game:HistoricalGame,id:number){
  const result=observedResult(game);
  return result==="TIE"?"Tie":result!=="HOME" && result!=="AWAY"?"Unavailable":
    verifiedWinner(game)===id?"Win":"Loss";
}
