import {useEffect,useState} from "react";
import {useCglHistory} from "./useCglHistory";
import {archiveViews,type ArchiveView} from "./workspaceRoutes";
import type {CglHistory} from "./types/api";

type Season=CglHistory["seasons"][number];
type Game=Season["matchups"][number];
type ArchiveSelection={year:number;view:ArchiveView;matchupId?:number};
type Manager={leagueId:number;id:string;name:string};

const number=new Intl.NumberFormat(undefined,{maximumFractionDigits:15});
const points=(value:number|null)=>value===null?"Unavailable":number.format(value);
const record=(team:Season["teams"][number])=>[team.regular_season.wins,team.regular_season.losses,team.regular_season.ties].join("–");
const period=(game:Game)=>game.scoring_periods.length===1?"Week "+game.scoring_periods[0]:"Weeks "+game.scoring_periods.join(", ");
const periodKey=(game:Game)=>game.scoring_periods.join(",");
const contains=(game:Game,id:number)=>game.home_team_id===id || game.away_team_id===id;
const winner=(game:Game)=>game.winner==="HOME"?game.home_team_id:game.winner==="AWAY"?game.away_team_id:null;
const isBye=(game:Game)=>game.stage==="championship_playoffs" && game.winner==="UNDECIDED" &&
  (game.home_team_id===null)!==(game.away_team_id===null);
const labels:Record<ArchiveView,string>={overview:"Overview",standings:"Standings",playoffs:"Playoffs",results:"Weekly results","my-season":"My Season",replay:"Season replay"};

export function SeasonArchive({selection,focusBracket=false,navigate,manager}:{
  selection?:Partial<ArchiveSelection>;focusBracket?:boolean;navigate?:(next:ArchiveSelection)=>void;manager?:Manager;
}){
  const {history,error}=useCglHistory();
  const [local,setLocal]=useState<Partial<ArchiveSelection>>({});
  const requested=navigate ? selection : local;
  const seasons=[...(history?.seasons ?? [])].sort((a,b)=>b.season-a.season);
  const season=requested?.year===undefined?seasons[0]:seasons.find(row=>row.season===requested.year);
  const view=requested?.view ?? (focusBracket?"playoffs":"overview");
  const choose=navigate ?? setLocal;
  const selectYear=(year:number)=>choose({year,view});
  const next=(nextView:ArchiveView,matchupId?:number)=>{
    if(season)choose({year:season.season,view:nextView,matchupId});
  };
  return <div className="surface workspace-page archive-workspace">
    <header className="hero workspace-page-heading">
      <div><h1 id="season-archive-heading" tabIndex={-1}>Season Archive</h1><p>Completed CGL seasons</p></div>
      {seasons.length>0 && <label className="snapshot-control"><span>Season</span>
        <select aria-label="Season" value={season?.season ?? ""} onChange={event=>selectYear(Number(event.target.value))}>
          {!season && <option value="" disabled>Choose an available season</option>}
          {seasons.map(row=><option key={row.season}>{row.season}</option>)}
        </select></label>}
    </header>
    {error?<p role="alert">CGL history could not be loaded from the local service.</p>
      :history===undefined?<p role="status">Loading season history…</p>
      :history===null?<p>CGL history is not configured.</p>:<>
        {season && <nav aria-label="Season Archive views" className="transaction-views">
          {archiveViews.map(id=><button key={id} id={"archive-tab-"+id} type="button"
            aria-current={view===id?"page":undefined} onClick={()=>next(id)}>{labels[id]}</button>)}
        </nav>}
        {season?<SeasonContent key={season.season+":"+view} season={season} view={view} matchupId={requested?.matchupId}
          manager={manager?.leagueId===history.league_id?manager:undefined} next={next} focusBracket={focusBracket}/>
          :requested?.year!==undefined?<p role="status">Completed results for {requested.year} are unavailable in this archive.</p>
          :<p>The configured archive contains no completed seasons.</p>}
        {seasons.length>0 && (view==="overview" || !season) && <section className="card archive-browser" aria-label="Season browser">
          <h2>Browse seasons</h2>
          <ul>{seasons.map(row=><li key={row.season}><button type="button" onClick={()=>selectYear(row.season)}
            className="workspace-action" aria-current={season?.season===row.season?"true":undefined}>
            <strong>{row.season}</strong><span>{row.teams.length} teams</span>
            <span>Champion · {row.teams.find(team=>team.team_id===row.champion_team_id)?.team_name ?? "Unavailable"}</span>
            <small>Completed-season archive</small>
          </button></li>)}</ul>
        </section>}
        <details className="card archive-source"><summary>Historical source and coverage</summary>
          <p>Completed standings, regular-season results and saved championship rounds from CGL Record Book.</p>
          <p>Archive revision <code>{history.source.revision}</code></p>
          <p>Archive SHA-256 <code>{history.source.sha256}</code></p>
          <p>Historical lineup, award, routing and replay evidence depend on their own source coverage.</p>
        </details>
      </>}
  </div>;
}

function SeasonContent({season,view,matchupId,manager,next,focusBracket}:{
  season:Season;view:ArchiveView;matchupId?:number;manager?:Manager;next:(view:ArchiveView,matchupId?:number)=>void;focusBracket:boolean;
}){
  const names=new Map(season.teams.map(team=>[team.team_id,team.team_name]));
  const name=(id:number|null)=>id===null?"—":names.get(id) ?? "Unavailable";
  const champion=season.teams.find(team=>team.team_id===season.champion_team_id);
  const championship=season.matchups.filter(row=>row.stage==="championship_playoffs");
  const regular=season.matchups.filter(row=>row.stage==="regular_season").sort((a,b)=>a.scoring_periods[0]-b.scoring_periods[0] || a.matchup_id-b.matchup_id);
  const rounds=[...new Set(championship.flatMap(row=>row.playoff_round===null?[]:[row.playoff_round]))].sort((a,b)=>a-b);
  const last=championship.filter(row=>row.playoff_round===rounds.at(-1));
  const final=last.length===1 && winner(last[0])===champion?.team_id?last[0]:undefined;
  const runnerUp=season.teams.find(team=>team.final_rank===2 && final && contains(final,team.team_id));
  const memberships=manager?season.teams.filter(team=>team.manager_ids?.includes(manager.id)):[];
  const managed=memberships.length===1?memberships[0]:undefined;
  const identityNote=!manager?"Select a manager with a verified archive mapping.":memberships.length>1
    ?"This archive lists this manager on multiple teams for this season."
    :"This archive has no team mapping for this manager in this season.";
  const games=managed?regular.filter(row=>contains(row,managed.team_id)):[];
  const gamePoints=(row:Game)=>row.home_team_id===managed?.team_id?row.home_score:row.away_score;
  const single=games.filter(row=>row.scoring_periods.length===1 && gamePoints(row)!==null && row.winner!=="UNDECIDED");
  const best=Math.max(...single.map(row=>gamePoints(row)!));
  const postseason=managed?championship.filter(row=>contains(row,managed.team_id) && !isBye(row))
    .sort((a,b)=>(b.playoff_round ?? 0)-(a.playoff_round ?? 0)): [];
  const managerCard=<section className="card archive-manager">
    <div className="card-head"><h2>{manager?manager.name+" in "+season.season:"My Season"}</h2></div>
    {managed?<><h3>{managed.team_name}</h3><dl className="league-comparison-facts">
      <div><dt>Regular-season record</dt><dd>{record(managed)}</dd></div>
      <div><dt>Playoff seed</dt><dd>{managed.playoff_seed ?? "Unavailable"}</dd></div>
      <div><dt>Final placement</dt><dd>#{managed.final_rank}</dd></div>
      {best!==-Infinity && <div><dt>Best single-week score</dt><dd>{points(best)}</dd>
        <small>{single.filter(row=>gamePoints(row)===best).map(period).join(" · ")}</small></div>}
    </dl>{managed.manager_ids.length>1 && <p>Shared team. These are this team's results for the season.</p>}</>:<p>{identityNote}</p>}
    {view==="overview" && <button className="workspace-action" onClick={()=>next("my-season")}>Explore My Season</button>}
  </section>;
  const [filter,setFilter]=useState("");
  const selectedGames=view==="playoffs"?championship:regular;
  const selected=selectedGames.find(row=>row.matchup_id===matchupId);
  const periods=[...new Map(regular.map(row=>[periodKey(row),period(row)])).entries()];
  const visible=filter?regular.filter(row=>periodKey(row)===filter):regular;
  const outcome=(row:Game)=>isBye(row)?"Bye":row.winner==="TIE"?"Tie":winner(row)!==null?name(winner(row))+" won":"Result unavailable";
  const comparable=visible.filter(row=>(filter || row.scoring_periods.length===1) &&
    row.home_score!==null && row.away_score!==null && row.winner!=="UNDECIDED");
  const high=Math.max(...comparable.flatMap(row=>[row.home_score!,row.away_score!]));
  const close=Math.min(...comparable.map(row=>Math.abs(row.home_score!-row.away_score!)));
  useEffect(()=>{
    const id=matchupId!==undefined?"archive-matchup-heading":focusBracket?"archive-playoffs-heading":null;
    if(id)document.getElementById(id)?.focus();
  },[focusBracket,matchupId]);
  const matchupText=(row:Game,side:"home"|"away")=>{
    const id=side==="home"?row.home_team_id:row.away_team_id;
    const score=side==="home"?row.home_score:row.away_score;
    return id===null?"—":name(id)+" · "+points(score);
  };
  const gameTable=(title:string,rows:Game[],target:"playoffs"|"results")=>rows.length?<div className="table-wrap workspace-table"
    role="region" aria-label={title+" table"} tabIndex={0}><table aria-label={title}>
      <thead><tr><th scope="col">Period</th><th scope="col">Away</th><th scope="col">Home</th><th scope="col">Result</th></tr></thead>
      <tbody>{rows.map(row=><tr key={row.matchup_id}>
        <th scope="row"><button id={"archive-game-"+row.matchup_id} className="workspace-action"
          aria-label={period(row)+" matchup "+row.matchup_id} onClick={()=>next(target,row.matchup_id)}>{period(row)}</button>
          {row.scoring_periods.length>1 && <small className="matchup-period-note">Combined total</small>}</th>
        <td>{matchupText(row,"away")}</td><td>{matchupText(row,"home")}</td><td>{outcome(row)}</td>
      </tr>)}</tbody></table></div>:<p>No verified results are available for this view.</p>;
  if((view==="playoffs" || view==="results") && matchupId!==undefined)return <section className="card archive-matchup-detail">
    <h2 id="archive-matchup-heading" tabIndex={-1}>{selected?period(selected)+" matchup":"Matchup unavailable"}</h2>
    {selected?<><p>{season.season} · {selected.stage==="regular_season"?"Regular season":"Championship round "+selected.playoff_round}
      {selected.scoring_periods.length>1 && " · Combined multiweek total"}</p>
      <dl className="league-comparison-facts"><div><dt>Away</dt><dd>{matchupText(selected,"away")}</dd></div>
        <div><dt>Home</dt><dd>{matchupText(selected,"home")}</dd></div><div><dt>Result</dt><dd>{outcome(selected)}</dd></div></dl>
      <p>Saved matchup {selected.matchup_id}. Historical lineup and pregame evidence are unavailable here.</p></>:
      <p>This matchup is absent from the selected season and competition.</p>}
    <button className="workspace-action" onClick={()=>next(view)}>Back to {labels[view]}</button>
  </section>;
  if(view==="overview"){
    const leaders=season.teams.filter(team=>team.regular_season.points_for===Math.max(...season.teams.map(row=>row.regular_season.points_for)));
    const winLeaders=season.teams.filter(team=>team.regular_season.wins===Math.max(...season.teams.map(row=>row.regular_season.wins)));
    return <>
      <div className="archive-overview-grid"><section className="card archive-champion">
        <div className="card-head"><h2>{season.season} champion</h2></div>
        <h3>{champion?.team_name ?? "Unavailable"}</h3>
        {runnerUp && <p>Runner-up · {runnerUp.team_name}</p>}
        {final && <p>{period(final)} · {matchupText(final,"away")} / {matchupText(final,"home")}</p>}
        <div className="matchup-actions"><button className="workspace-action" onClick={()=>next("playoffs",final?.matchup_id)}>View championship{final?" result":""}</button>
          <button className="workspace-action" onClick={()=>next("standings")}>View final standings</button></div>
      </section>{managerCard}</div>
      <dl className="home-headline-metrics archive-honors" aria-label="Verified season highlights">
        <div><dt>League size</dt><dd>{season.teams.length}</dd><small>Teams in final standings</small></div>
        <div><dt>Most regular-season wins</dt><dd>{winLeaders[0]?.regular_season.wins ?? "Unavailable"}</dd><small>{winLeaders.map(team=>team.team_name).join(" / ")}</small></div>
        <div><dt>Regular-season points leader</dt><dd>{leaders.length?points(leaders[0].regular_season.points_for):"Unavailable"}</dd><small>{leaders.map(team=>team.team_name).join(" / ")}</small></div>
        <div><dt>Historical coverage</dt><dd>{regular.length}</dd><small>Saved regular-season matchups</small></div>
      </dl>
    </>;
  }
  if(view==="standings")return <section className="card">
    <div className="card-head"><h2>{season.season} final standings</h2></div>
    <p>Final placement is the archived season finish. Records and points below cover the regular season.</p>
    <div className="table-wrap workspace-table" role="region" aria-label="Archived standings" tabIndex={0}>
      <table aria-label="Final standings"><thead><tr><th scope="col">Final placement</th><th scope="col">Team</th>
        <th scope="col">Playoff seed</th><th scope="col">Regular W–L–T</th><th scope="col">Points for</th><th scope="col">Points against</th></tr></thead>
        <tbody>{[...season.teams].sort((a,b)=>a.final_rank-b.final_rank || a.team_id-b.team_id).map(team=><tr key={team.team_id} data-manager={managed?.team_id===team.team_id || undefined}>
          <td>#{team.final_rank}</td><th scope="row">{team.team_name}</th><td>{team.playoff_seed ?? "Unavailable"}</td>
          <td>{record(team)}</td><td>{points(team.regular_season.points_for)}</td><td>{points(team.regular_season.points_against)}</td>
        </tr>)}</tbody></table></div>
    </section>;
  if(view==="playoffs")return <section className="card">
    <div className="card-head"><h2 id="archive-playoffs-heading" tabIndex={-1}>Championship bracket</h2></div>
    <p>Saved rounds and pairings. Advancement routes are unavailable in this archive.</p>
    {rounds.length>0 && <div className="bracket-scroll race-saved-scroll" role="region" aria-label="Archived championship rounds" tabIndex={0}>
      <ol className="race-round-grid">{rounds.map(round=><li className="race-round" key={round}><h3>Round {round}</h3>
        <ul className="race-observed-pairings">{championship.filter(row=>row.playoff_round===round).map(row=><li key={row.matchup_id}>
          <strong>{isBye(row)?name(row.home_team_id ?? row.away_team_id):name(row.away_team_id)+" / "+name(row.home_team_id)}</strong>
          <small>{period(row)} · {outcome(row)}</small>
          <button id={"archive-round-"+row.matchup_id} type="button" onClick={()=>next("playoffs",row.matchup_id)}
            aria-label={period(row)+" championship matchup "+row.matchup_id}>View matchup</button>
        </li>)}</ul>
      </li>)}</ol></div>}
    {gameTable("Championship bracket",championship,"playoffs")}
  </section>;
  if(view==="results")return <section className="card"><div className="card-head"><h2>Regular-season results</h2>
    {periods.length>0 && <label className="snapshot-control"><span>Scoring period</span><select value={filter} onChange={event=>setFilter(event.target.value)}>
      <option value="">All saved periods</option>{periods.map(([key,text])=><option key={key} value={key}>{text}</option>)}
    </select></label>}</div>
    {comparable.length>0 && <div className="archive-week-highlights">
      <p>{filter?"Highlights for the selected period.":"Highlights across saved single-week games."}</p>
      <p>High score <strong>{points(high)}</strong>{" · "}
        {comparable.flatMap(row=>[
          row.away_score===high?name(row.away_team_id)+" ("+period(row)+")":null,
          row.home_score===high?name(row.home_team_id)+" ("+period(row)+")":null,
        ].filter(Boolean)).join(" / ")}</p>
      <p>Closest margin <strong>{points(close)}</strong>{" · "}
        {comparable.filter(row=>Math.abs(row.home_score!-row.away_score!)===close)
          .map(row=>name(row.away_team_id)+" / "+name(row.home_team_id)+" ("+period(row)+")").join(" · ")}</p>
    </div>}
    {gameTable("Regular-season results",visible,"results")}</section>;
  if(view==="my-season")return <>{managerCard}{managed && <section className="card">
    <h2>Saved regular-season results</h2>
    <ul className="archive-results-strip" aria-label="Observed manager results">{games.map(row=>{
      const result=row.winner==="TIE"?"Tie":winner(row)===null?"Unavailable":winner(row)===managed.team_id?"Win":"Loss";
      return <li key={row.matchup_id}><button className="workspace-action" onClick={()=>next("results",row.matchup_id)}>
        {period(row)} · {result}</button></li>;
    })}</ul>
    {gameTable("Saved regular-season results",games,"results")}
  </section>}{postseason.length>0 && <section className="card"><h2>Saved championship results</h2>
    {gameTable("Saved championship results",postseason,"playoffs")}</section>}</>;
  return <section className="card"><h2>Season replay</h2>
    <p>Replay requires a retained forecast checkpoint with its original inputs and outcomes. This archive supplies settled results.</p>
    <button className="workspace-action" onClick={()=>next("results")}>Browse observed results</button>
  </section>;
}
