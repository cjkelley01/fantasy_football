import {observedAnalytics,type ObservedPeriod,type ObservedTeamIdentity} from "./leaguePerformanceEvidence";
import {isSettled,type HistoricalGame,type HistoricalSeason} from "./historicalEvidence";

const win = (score:number, against:number) => score>against?1:score===against ? 0.5 : 0;
const average = (values:number[]) => values.length ? values.reduce((a,b)=>a+b,0)/values.length : null;
export function leagueReport(teams:readonly ObservedTeamIdentity[], periods:readonly ObservedPeriod[], stage:HistoricalGame["stage"], length:number) {
 const coverage=observedAnalytics(teams,periods,stage,length);
 const accepted=new Set(coverage.included);
 const complete=periods.filter(p=>accepted.has(p.id)).sort((a,b)=>a.weeks[0]-b.weeks[0]);
 const running=new Map(teams.map(t=>[t.id,{actual:0,neutral:0,points:0,scores:[] as number[],opponentRates:[] as number[]} ]));
 const progression=[];
 for(const period of complete){
  const scores=new Map<number,number>();const opponents=new Map<number,number>();
  for(const g of period.games.filter(isSettled)){
   scores.set(g.home_team_id,g.home_score);scores.set(g.away_team_id,g.away_score);
   opponents.set(g.home_team_id,g.away_team_id);opponents.set(g.away_team_id,g.home_team_id);
  }
  const rates=new Map([...scores].map(([id,score])=>[id,[...scores].filter(([other])=>other!==id).reduce((n,[,v])=>n+win(score,v),0)/(scores.size-1)]));
  const rows=[...scores].map(([id,score])=>{
   const state=running.get(id)!;const opponent=opponents.get(id)!;const against=scores.get(opponent)!;
   state.actual+=win(score,against);state.neutral+=rates.get(id)!;state.points+=score;state.scores.push(score);state.opponentRates.push(rates.get(opponent)!);
   return {id,score,against,opponent,periodRate:rates.get(id)!,actual:state.actual,neutral:state.neutral,points:state.points,rolling:average(state.scores.slice(-4)),opponentStrength:average(state.opponentRates)};
  });
  progression.push({id:period.id,weeks:period.weeks,rows:rows.map(r=>({...r,observedRank:1+rows.filter(o=>o.actual>r.actual).length,allPlayRank:1+rows.filter(o=>o.neutral>r.neutral).length}))});
 }
 return {coverage,progression,complete};
}

/** Reciprocal schedule transposition preserves scores and every original pairing. */
export function swapSchedules(teams:readonly ObservedTeamIdentity[],periods:readonly ObservedPeriod[],stage:HistoricalGame["stage"],length:number,left:number,right:number){
 if(left===right||!teams.some(t=>t.id===left)||!teams.some(t=>t.id===right))return {reason:"Select two distinct saved teams",rows:[]};
 const report=leagueReport(teams,periods,stage,length);
 const selected=periods.filter(p=>p.weeks.length===length);
 if(!selected.length||report.complete.length!==selected.length||report.complete.some(p=>!p.games.some(g=>g.home_team_id===left||g.away_team_id===left)||!p.games.some(g=>g.home_team_id===right||g.away_team_id===right)))return {reason:"Incomplete schedule or selected team absent in a comparable period",rows:[]};
 const tally=new Map(teams.map(t=>[t.id,{id:t.id,actual:0,swapped:0,games:0}]));
 const flip=(id:number)=>id===left?right:id===right?left:id;
 for(const p of report.complete){
  const scores=new Map<number,number>();
  for(const g of p.games.filter(isSettled)){scores.set(g.home_team_id,g.home_score);scores.set(g.away_team_id,g.away_score);}
  for(const g of p.games.filter(isSettled)){
   const h=g.home_team_id,a=g.away_team_id;
   tally.get(h)!.actual+=win(g.home_score,g.away_score);tally.get(a)!.actual+=win(g.away_score,g.home_score);
   const sh=flip(h),sa=flip(a);const hs=scores.get(sh)!,as=scores.get(sa)!;
   tally.get(sh)!.swapped+=win(hs,as);tally.get(sa)!.swapped+=win(as,hs);tally.get(sh)!.games++;tally.get(sa)!.games++;
  }
 }
 return {reason:null,rows:[...tally.values()].filter(r=>r.games).map(r=>({...r,difference:r.swapped-r.actual}))};
}
export function closestGames(period:ObservedPeriod){
 const games=period.games.filter(isSettled);if(!games.length)return [];
 const min=Math.min(...games.map(g=>Math.abs(g.home_score-g.away_score)));
 return games.filter(g=>Math.abs(g.home_score-g.away_score)===min);
}
export function seasonManagerRows(seasons:readonly HistoricalSeason[],managerId:string){
 return seasons.flatMap(season=>{
  const teams=season.teams.filter(t=>t.manager_ids?.includes(managerId));if(teams.length!==1)return [];
  const t=teams[0],r=t.regular_season,n=r.wins+r.losses+r.ties;
  return [{season:season.season,team:t.team_name,teamId:t.team_id,shared:t.manager_ids.length>1,games:n,rate:n?(r.wins+r.ties/2)/n:null,finish:t.final_rank}];
 });
}
