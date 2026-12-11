import {useState} from "react";
import {reconciledPeriods,isRemainingPeriod} from "./leagueMatchupEvidence";
import {ManagerSelectionStatus,type useManagerPerspective} from "./ManagerPerspective";
import {MatchupScoreChart} from "./MatchupScoreChart";
import {ObservedTeam,useWeeklyLineup} from "./TeamOverview";
import type {MatchupSummary,RecentLeagueResults,SnapshotSummary} from "./types/api";

type Score=RecentLeagueResults["results"][number];
type Pairing={id:number; away:number|null; home:number|null; status:string; score?:Score};
export type MatchupsView="scoreboard"|"personal"|"schedule"|"rooting";
type Team=SnapshotSummary["teams"][number];
const periodLabel=(weeks:readonly number[])=>weeks.length>1 ? "Weeks "+weeks[0]+"–"+weeks.at(-1) : "Week "+weeks[0];
const involves=(pair:Pairing,id?:number)=>id!==undefined && (pair.home===id || pair.away===id);

function pairings(snapshot:SnapshotSummary,period:number,weeks:readonly number[],results:readonly Score[]):Pairing[]{
  const saved=snapshot.matchups.filter(row=>row.matchup_period_id===period);
  const known=new Set(snapshot.teams.map(team=>team.team_id));
  const matched=new Set<number>();
  const display=(row:MatchupSummary):Pairing=>{
    const actual=results.find(score=>score.matchup_id===row.matchup_id);
    matched.add(row.matchup_id);
    const score=actual && actual.home_team_id===row.home_team_id && actual.away_team_id===row.away_team_id ? actual : undefined;
    const current=snapshot.live_scoring?.current_scoring_period;
    const confirmed=row.entry_status==="scheduled" && row.home_team_id!==null && row.away_team_id!==null &&
      row.home_team_id!==row.away_team_id && known.has(row.home_team_id) && known.has(row.away_team_id);
    const status=row.entry_status==="bye" ? "Bye" : score ? "Final · reconciled" :
      actual || !confirmed ? "Pairing evidence unavailable" :
      isRemainingPeriod(snapshot,weeks) ? "Scheduled" :
      current!==undefined && weeks.includes(current) && (snapshot.live_scoring?.weeks?.some(week=>week.scoring_week===current && week.status==="partial") ||
        snapshot.live_scoring?.partial_week_simulation_required)
        ? "Partial · final score pending" : "Final score unavailable";
    return {id:row.matchup_id,away:row.away_team_id,home:row.home_team_id,status,score};
  };
  return [...saved.map(display),...results.filter(score=>!matched.has(score.matchup_id)).map(score=>({
    id:score.matchup_id,away:score.away_team_id,home:score.home_team_id,status:"Final · reconciled",score,
  }))].sort((a,b)=>a.id-b.id);
}

function MatchupCard({pair,teams,featured=false}:{pair:Pairing;teams:Map<number,Team>;featured?:boolean}){
  return <article className={"card matchup-tile"+(featured?" matchup-featured":"")}>
    <div className="card-head"><h3>{featured?"Your matchup":pair.status==="Bye"?"Bye":"League game"}</h3>
      <span className="matchup-state" data-state={pair.score?"final":pair.status.startsWith("Partial")?"partial":undefined}>{pair.status}</span></div>
    {(["away","home"] as const).map(side=>{
      const id=pair[side], team=id===null?undefined:teams.get(id);
      if(!team && pair.status==="Bye") return null;
      const score=side==="away"?pair.score?.away_score:pair.score?.home_score;
      const winner=pair.score?.winner===side.toUpperCase();
      return <div key={side} className="matchup-side">
        <div><strong>{team?.display_name ?? "Participant unavailable"}</strong>
          <small>{side==="away"?"Away":"Home"}{team && <> · {team.wins}–{team.losses}–{team.ties}{team.standing!=null && <> · #{team.standing}</>}</>}</small></div>
        <div className={winner?"matchup-winner":undefined}>{score===undefined?"—":score.toFixed(2)}{winner && <small>Winner</small>}{pair.score?.winner==="TIE" && <small>Tie</small>}</div>
      </div>;
    })}
  </article>;
}

function SavedMatchupRoster({snapshot,team,pregame}:{snapshot:SnapshotSummary;team:Team;pregame:boolean}){
  const {result,error}=useWeeklyLineup(snapshot,team.team_id,pregame);
  return <div className="matchup-roster">
    <p className="workspace-panel-note">{!pregame?"Verified weekly projections and lineup changes are unavailable for this period.":
      error?"Weekly projections or lineup permissions could not be verified.":!result?"Checking saved weekly evidence…":
      "Pregame player projections and permissions from the selected snapshot."}</p>
    <ObservedTeam snapshot={snapshot} team={team} lineup={result}/>
  </div>;
}

export function LeagueMatchups({snapshot,managerState,view,show,openTransactions,openLeague,
  viewingPeriod,selectViewingPeriod,periods}:{
  snapshot:SnapshotSummary;managerState:ReturnType<typeof useManagerPerspective>;
  view:MatchupsView;show:(view:MatchupsView)=>void;openTransactions:()=>void;openLeague:()=>void;
  viewingPeriod?:number;selectViewingPeriod:(id:number)=>boolean;
  periods?:readonly RecentLeagueResults[]|null;
}){
  const team=managerState.team;
  const [scheduleFilter,setScheduleFilter]=useState<"All"|"Completed"|"Remaining">("All");
  const checked=periods && reconciledPeriods(snapshot,periods);
  const calendar=new Map(snapshot.matchup_periods.map(row=>[row.matchup_period_id,row.scoring_weeks]));
  for(const result of checked ?? []) if(!calendar.has(result.matchup_period_id)) calendar.set(result.matchup_period_id,result.scoring_weeks);
  const ordered=[...calendar].sort(([,a],[,b])=>a[0]-b[0]);
  const live=snapshot.live_scoring;
  const current=ordered.find(([,weeks])=>weeks.includes(live?.current_scoring_period ?? -1));
  const period=ordered.find(([id])=>id===viewingPeriod) ?? current ?? ordered.at(-1);
  const teams=new Map(snapshot.teams.map(row=>[row.team_id,row]));
  const scores=(id:number)=>checked?.find(row=>row.matchup_period_id===id)?.results ?? [];
  const games=period?pairings(snapshot,...period,scores(period[0])):[];
  const own=games.filter(game=>involves(game,team?.team_id));
  const featured=own.length===1?own[0]:undefined;
  const others=games.filter(game=>game!==featured);
  const schedule=team?ordered.flatMap(([id,weeks])=>pairings(snapshot,id,weeks,scores(id))
    .filter(game=>involves(game,team.team_id)).map(game=>({id,weeks,game}))):[];
  const visibleSchedule=schedule.filter(({game})=>scheduleFilter==="All" ||
    (scheduleFilter==="Completed"?Boolean(game.score):game.status==="Scheduled"));
  const history=schedule.flatMap(({id,weeks,game})=>{
    if(!game.score || schedule.filter(row=>row.id===id).length!==1)return [];
    const home=game.home===team?.team_id;
    const opponent=teams.get(home?game.score.away_team_id:game.score.home_team_id);
    if(!opponent)return [];
    const winner=game.score.winner;
    return [{period:id,weeks,opponent:opponent.display_name,
      outcome:winner==="TIE"?"T" as const:winner===(home?"HOME":"AWAY")?"W" as const:"L" as const,
      points:home?game.score.home_score:game.score.away_score,against:home?game.score.away_score:game.score.home_score}];
  });
  const ranked=snapshot.teams.filter(row=>row.standing!=null && row.team_id!==team?.team_id);
  const rank=team?.standing;
  const ranks=rank==null?[]:[...new Set(ranked.map(row=>row.standing!))].sort((a,b)=>a-b);
  const lower=rank==null?undefined:ranks.filter(value=>value<rank).at(-1);
  const higher=rank==null?undefined:ranks.find(value=>value>rank);
  const adjacent=rank==null?[]:ranked.filter(row=>[lower,rank,higher].includes(row.standing!));
  const openPeriod=(id:number)=>{if(selectViewingPeriod(id))show("personal");};
  const currentRoster=Boolean(period && current?.[0]===period[0] && featured &&
    ["Scheduled","Partial · final score pending"].includes(featured.status));
  const pregame=Boolean(currentRoster && period && period[1].length===1 &&
    period[1][0]===snapshot.first_simulation_week && live?.supported_simulation_week===period[1][0] &&
    live.next_fully_unplayed_period===period[1][0] && !live.partial_week_simulation_required && isRemainingPeriod(snapshot,period[1]));
  const rooting=<section className="card matchup-context">
    <div className="card-head"><h2>Standings watch</h2></div>
    <p>Teams tied with or immediately above or below your team in the saved standings.</p>
    {team?.standing==null || !adjacent.length?<p>Nearby standings are unavailable.</p>:<ul>
      {adjacent.sort((a,b)=>a.standing!-b.standing!||a.team_id-b.team_id).map(row=>{
        const relevant=games.filter(game=>involves(game,row.team_id));
        const other=relevant.length===1 && relevant[0].status!=="Pairing evidence unavailable"
          ? teams.get((relevant[0].home===row.team_id?relevant[0].away:relevant[0].home) ?? -1):undefined;
        return <li key={row.team_id}><strong>#{row.standing} {row.display_name}</strong><small>{row.wins}–{row.losses}–{row.ties} · {other?"vs "+other.display_name:relevant[0]?.status==="Bye"?"Bye":"Pairing unavailable"}</small></li>;
      })}
    </ul>}
    <p>These facts describe the standings and schedule. Conditional playoff effects are unavailable.</p>
    <button className="workspace-action" onClick={openLeague}>Open League Overview</button>
  </section>;

  return <div className="surface workspace-page matchup-workspace">
    <section className="hero workspace-page-heading">
      <div><h1>Matchups</h1><p>{snapshot.league_name ?? "Current league"} · {snapshot.season}{team && " · "+team.display_name}</p></div>
      {period && <label className="snapshot-control"><span>Matchup period</span>
        <select aria-label="Matchup period" value={period[0]} onChange={event=>selectViewingPeriod(Number(event.target.value))}>
          {ordered.map(([id,weeks])=><option key={id} value={id}>{periodLabel(weeks)}</option>)}
        </select></label>}
    </section>
    <nav className="transaction-views" aria-label="Matchups views">
      {([["scoreboard","Scoreboard"],["personal","My Matchup"],["schedule","My Schedule"],["rooting","Rooting Guide"]] as const)
        .map(([id,label])=><button key={id} type="button" aria-current={view===id?"page":undefined}
          aria-pressed={view===id} onClick={()=>show(id)}>{label}</button>)}
    </nav>
    <p className="workspace-panel-note">{period?periodLabel(period[1])+" · ":""}Saved {new Date(snapshot.retrieval_finished_at_utc).toLocaleString()}. Records and ranks reflect this snapshot.
      {period && period[1].length>1 && " Final scores cover the entire matchup period."}</p>
    {periods===undefined?<p role="status">Checking reconciled scores…</p>:!checked?<p role="status">Completed scores could not be verified for this snapshot.</p>:null}
    {view!=="scoreboard" && !team?<ManagerSelectionStatus state={managerState}/>:
      view==="scoreboard"?<>
        <div className="matchup-lead">
          <div>{featured?<MatchupCard pair={featured} teams={teams} featured/>:
            <section className="card"><h2>Your matchup</h2><p>{team?"No unique saved pairing for this period.":"Select a manager to feature your matchup."}</p></section>}
            {team && <button className="workspace-action" onClick={()=>show("personal")}>View my matchups</button>}</div>
          {rooting}
        </div>
        <section aria-label="League scoreboard"><h2>{featured?"Other league matchups":"League scoreboard"}</h2>
          {others.length?<div className="matchup-grid">{others.map(game=><MatchupCard key={game.id} pair={game} teams={teams}/>)}</div>:
            <p className="workspace-panel-note">No other pairings are available for this period.</p>}
        </section>
      </>:view==="personal"?<section aria-label="My team matchups">
        <div className="matchup-lead"><div>
          {featured?<MatchupCard pair={featured} teams={teams} featured/>:<div className="card"><h2>My Matchup</h2><p>No unique pairing is available for this team in this period.</p></div>}
          <div className="matchup-actions"><button className="workspace-action" onClick={()=>show("scoreboard")}>View all league matchups</button>
          <button className="workspace-action" onClick={openTransactions}>Explore roster moves</button></div>
        </div><section className="card"><h2>Matchup evidence</h2><p>Final totals require reconciled scores. Live totals and weekly win probabilities are unavailable here.</p>
          <p>Roster assignments describe the saved snapshot. Player projections and permissions require verified pregame evidence.</p></section></div>
        {currentRoster && featured?<div className="matchup-rosters">{[featured.away,featured.home].map(id=>{
          const participant=id===null?undefined:teams.get(id);
          return participant && <SavedMatchupRoster key={id} team={participant} snapshot={snapshot}
            pregame={pregame}/>;
        })}</div>:<p className="workspace-panel-note">Current roster and lock evidence cannot describe a different or unresolved matchup period.</p>}
      </section>:view==="schedule"?<>
        <section className="card"><div className="card-head"><h2>My Schedule</h2></div>
          <nav className="transaction-views" aria-label="Schedule filters">{(["All","Completed","Remaining"] as const).map(filter=>
            <button key={filter} aria-pressed={scheduleFilter===filter} onClick={()=>setScheduleFilter(filter)}>{filter}</button>)}</nav>
          <div className="table-wrap workspace-table" tabIndex={0} role="region" aria-label="Manager schedule">
          <table><thead><tr><th scope="col">Period</th><th scope="col">Opponent</th><th scope="col">Status</th><th scope="col">Score (away–home)</th></tr></thead>
            <tbody>{visibleSchedule.map(({id,weeks,game})=><tr key={id+":"+game.id}><td><button className="workspace-action" onClick={()=>openPeriod(id)}>{periodLabel(weeks)}</button></td>
                <td>{game.status==="Bye"?"—":teams.get((game.home===team?.team_id?game.away:game.home) ?? -1)?.display_name ?? "Unavailable"}</td>
                <td>{game.status}</td><td>{game.score?game.score.away_score.toFixed(2)+"–"+game.score.home_score.toFixed(2):"—"}</td></tr>)}</tbody></table></div>
          {!visibleSchedule.length && <p className="workspace-panel-note">No saved games match this filter.</p>}
          <p>Remaining games require confirmed scheduled pairings. Byes and unsettled games appear under All.</p>
        </section>
        {history.length?<section className="card"><div className="card-head"><h2>Reconciled scoring history</h2></div>
          <p>Saved game totals for {history.length} completed matchup{history.length===1?"":"s"}.</p>
          <MatchupScoreChart scores={history} openMatchup={openPeriod}/></section>:
          <p className="workspace-panel-note">No reconciled scoring history is available for this manager.</p>}
      </>:rooting}
  </div>;
}
