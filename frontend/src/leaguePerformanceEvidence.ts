import type {HistoricalGame,HistoricalSeason} from "./historicalEvidence";
import {isSettled,observedResult} from "./historicalEvidence";

export type ObservedTeamIdentity={id:number;name:string;managerIds?:readonly string[]};
export type ObservedPeriod={id:string;weeks:readonly number[];games:readonly HistoricalGame[]};
export function archivePeriods(season:HistoricalSeason,stage:HistoricalGame["stage"]):ObservedPeriod[]{
 const groups=new Map<string,HistoricalGame[]>();
 for(const game of season.matchups.filter(g=>g.stage===stage)){
  const id=game.scoring_periods.join(",");
  groups.set(id,[...(groups.get(id)??[]),game]);
 }
 return [...groups].map(([id,games])=>({id,weeks:games[0].scoring_periods,games}));
}
const mean=(a:number[])=>a.reduce((s,x)=>s+x,0)/a.length;
export function observedAnalytics(teams:readonly ObservedTeamIdentity[],periods:readonly ObservedPeriod[],stage:HistoricalGame["stage"],length:number){
 const known=new Set(teams.map(t=>t.id));
 const records=new Map(teams.map(t=>[t.id,{...t,wins:0,losses:0,ties:0,neutral:0,actual:0,matchedNeutral:0,matched:0,scored:[] as number[],for:0,against:0,byes:[] as {period:string;score:number|null}[]} ]));
 const excluded:{id:string;reason:string}[]=[];const included:string[]=[];
 const scoresByWeek=new Map<number,number>();
 const matchupCounts=new Map<number,number>();
 for(const period of periods)for(const game of period.games)matchupCounts.set(game.matchup_id,(matchupCounts.get(game.matchup_id)??0)+1);
 for(const period of periods)for(const week of new Set(period.weeks))scoresByWeek.set(week,(scoresByWeek.get(week)??0)+1);
 for(const period of periods){
  const scores=new Map<number,number>();const opponents=new Map<number,number>();const seen=new Set<number>();const ids=new Set<number>();
  let issue="";
  if(period.weeks.length!==length){excluded.push({id:period.id,reason:"Different scoring-period length"});continue;}
  if(!length||period.weeks.some((w,i)=>!Number.isInteger(w)||w<1||(i>0&&w<=period.weeks[i-1])||scoresByWeek.get(w)!==1))issue="Invalid or overlapping scoring periods";
  for(const game of period.games){
   if(game.stage!==stage||game.scoring_periods.join()!==period.weeks.join()||ids.has(game.matchup_id)||matchupCounts.get(game.matchup_id)!==1||(stage==="championship_playoffs"&&game.playoff_round!==period.games[0].playoff_round)){issue="Conflicting period or matchup identity";break;}ids.add(game.matchup_id);
   for(const team of [game.home_team_id,game.away_team_id])if(team!==null){if(!known.has(team)||seen.has(team))issue="Duplicate or unknown team";seen.add(team);}
   if(observedResult(game)==="bye"){
    const team=game.home_team_id??game.away_team_id;
    const score=game.home_team_id!==null?game.home_score:game.away_score;
    if(team!==null&&known.has(team))records.get(team)!.byes.push({period:period.id,score:Number.isFinite(score)?score:null});
    issue="Bye lacks verified comparable settled score";
   }else if(!isSettled(game))issue="Unsettled or missing score";
   else {scores.set(game.home_team_id,game.home_score);scores.set(game.away_team_id,game.away_score);opponents.set(game.home_team_id,game.away_team_id);opponents.set(game.away_team_id,game.home_team_id);}
  }
  if(stage==="regular_season"&&scores.size!==known.size)issue="Incomplete league score population";
  if(scores.size<2)issue="Fewer than two comparable teams";
  if(issue){excluded.push({id:period.id,reason:issue});continue;}
  included.push(period.id);
  for(const [id,score] of scores){
   const row=records.get(id)!;let wins=0,losses=0,ties=0;
   for(const [other,value] of scores)if(other!==id){if(score>value)wins++;else if(score<value)losses++;else ties++;}
   const fraction=(wins+ties/2)/(scores.size-1);row.wins+=wins;row.losses+=losses;row.ties+=ties;row.neutral+=fraction;row.scored.push(score);
   const opponent=opponents.get(id);
   if(opponent!==undefined){const against=scores.get(opponent)!;row.matched++;row.actual+=score>against?1:score===against ? 0.5 : 0;row.matchedNeutral+=fraction;row.for+=score;row.against+=against;}
  }
 }
 return {included,excluded,rows:[...records.values()].map(row=>({...row,rate:row.wins+row.losses+row.ties?(row.wins+row.ties/2)/(row.wins+row.losses+row.ties):null,luck:row.matched?row.actual-row.matchedNeutral:null,mean:row.scored.length?mean(row.scored):null,sd:row.scored.length?Math.sqrt(mean(row.scored.map(x=>(x-mean(row.scored))**2))):null}))};
}
