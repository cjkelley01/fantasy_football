import {HistoricalSeasonComparison,ManagerCareerComparison} from "./LeagueReporting";
import {ArchivedObservedAnalytics} from "./ObservedLeagueAnalytics";
import {useState} from "react";
import type {ReactNode} from "react";
import {useCglHistory} from "./useCglHistory";
import {recordBookViews,type ArchiveView,type RecordBookView} from "./workspaceRoutes";
import {championshipResult,historicalPeriod,historicalPoints,historicalRecord,isSettled,
  type HistoricalGame,type HistoricalSeason} from "./historicalEvidence";
import {gameCorpus,historicalMeetings,recordScopes,scopeLabel,type RecordScope} from "./recordBookEvidence";

const labels:Record<RecordBookView,string>={
  overview:"Overview",leaderboards:"Leaderboards",careers:"Manager Careers",
  championships:"Championships","head-to-head":"Head-to-Head",records:"Records",
};
type OpenSeason=(year:number,view:ArchiveView,game?:number)=>void;
type RecordRow={label:string;value:number;season:number;team:string;view:ArchiveView;game?:number;definition:string};
type ScoreBoardRow={year:number;team:HistoricalSeason["teams"][number];value:number};
const amount=(value:number|null)=>value===null?"Unavailable":historicalPoints.format(value);
const archiveView=(game:HistoricalGame)=>game.stage==="regular_season"?"results":"playoffs";

export function RecordsLeaderboards({openSeason,view="overview",year,navigate,managerContext}:{
  openSeason:OpenSeason;view?:RecordBookView;year?:number;navigate:(view:RecordBookView,year?:number)=>void;
  managerContext?:{leagueId:number;choices:readonly {manager_id:string;display_name:string}[]};
}){
  const {history,error}=useCglHistory();
  const all=[...(history?.seasons ?? [])].sort((a,b)=>b.season-a.season);
  const seasons=all.filter(season=>year===undefined || season.season===year);
  return <div className="surface workspace-page records-workspace">
    <header className="hero workspace-page-heading">
      <div><h1 id="record-book-heading" tabIndex={-1}>Record Book</h1><p>Completed CGL seasons</p></div>
      {all.length>0 && <label className="snapshot-control"><span>Season</span>
        <select aria-label="Season" value={year ?? ""} onChange={event=>navigate(view,event.target.value?Number(event.target.value):undefined)}>
          <option value="">All completed seasons</option>
          {year!==undefined && seasons.length===0 && <option value={year}>{year} · unavailable</option>}
          {all.map(row=><option key={row.season} value={row.season}>{row.season}</option>)}
        </select></label>}
    </header>
    {all.length>0 && <nav className="transaction-views" aria-label="Record Book views">{recordBookViews.map(id=>
      <button key={id} id={"record-book-tab-"+id} type="button" aria-current={view===id?"page":undefined}
        onClick={()=>navigate(id,year)}>{labels[id]}</button>)}</nav>}
    {error ? <p role="alert">CGL history could not be loaded from the local service.</p>
      :history===undefined?<p role="status">Loading season history…</p>
      :history===null?<p>CGL history is not configured.</p>
      :seasons.length===0?<p role="status">{year===undefined?"The configured archive contains no completed seasons.":"This season has no validated completed archive."}</p>
      :<>
        <RecordBookContent key={history.league_id+":"+view} view={view} seasons={seasons} openSeason={openSeason}
          navigate={next=>navigate(next,year)} leagueId={history.league_id}
          managerNames={new Map(managerContext?.leagueId===history.league_id?managerContext.choices.map(choice=>
            [choice.manager_id,choice.display_name]):[])}/>
        {view==="overview"&&seasons.length>1&&<HistoricalSeasonComparison seasons={seasons}/>}
        {view==="careers"&&<ManagerCareerComparison seasons={seasons} managerNames={managerContext?.leagueId===history.league_id?new Map(managerContext.choices.map(c=>[c.manager_id,c.display_name])):new Map()}/>}
        {(view==="overview"||view==="leaderboards"||view==="careers")&&<ArchivedObservedAnalytics key={seasons[0].season} season={seasons[0]} managerNames={managerContext?.leagueId===history.league_id?new Map(managerContext.choices.map(c=>[c.manager_id,c.display_name])):undefined} source={`Season ${seasons[0].season}; archive revision ${history.source.revision}; SHA-256 ${history.source.sha256}`}/>}
        <details className="card archive-source"><summary>Record Book source and coverage</summary>
          <p>CGL Record Book archive revision <code>{history.source.revision}</code></p>
          <p>Archive SHA-256 <code>{history.source.sha256}</code></p>
          <p>Completed seasons in this view: {seasons.map(season=>season.season).join(", ")}.
            Historical team names and manager memberships belong to each season. The public Record Book retains additional categories.</p>
        </details>
      </>}
  </div>;
}

function RecordBookContent({view,seasons,leagueId,openSeason,navigate,managerNames}:{
  view:RecordBookView;seasons:HistoricalSeason[];leagueId:number;openSeason:OpenSeason;
  navigate:(view:RecordBookView)=>void;managerNames:Map<string,string>;
}){
  const [minimum,setMinimum]=useState(0);
  const scopeKey="gridironhq-records-scope:"+leagueId;
  const [scope,setScope]=useState<RecordScope>(()=>recordScopes.find(id=>id===sessionStorage.getItem(scopeKey)) ?? "regular");
  const [query,setQuery]=useState("");
  const [left,setLeft]=useState(()=>localStorage.getItem("gridironhq-records-left:"+leagueId) ?? "");
  const [right,setRight]=useState(()=>localStorage.getItem("gridironhq-records-right:"+leagueId) ?? "");
  const managerOptions=new Map<string,string>();
  for(const season of seasons)for(const team of season.teams)for(const id of team.manager_ids ?? []){
    if(!managerOptions.has(id))managerOptions.set(id,managerNames.get(id) ?? (team.team_name+" · "+id));
  }
  const options=[...managerOptions].sort((a,b)=>a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]));
  const leftId=managerOptions.has(left)?left:options[0]?.[0] ?? "";
  const rightId=right!==leftId && managerOptions.has(right)?right:options.find(([id])=>id!==leftId)?.[0] ?? "";
  const picker=(label:string,id:string,change:(value:string)=>void,exclude?:string)=><label className="snapshot-control">
    <span>{label}</span><select aria-label={label} value={id} onChange={event=>change(event.target.value)}>
      {!id && <option value="">Unavailable</option>}
      {options.filter(([key])=>key!==exclude).map(([key,name])=><option key={key} value={key}>{name}</option>)}
    </select></label>;
  const chooseLeft=(id:string)=>{setLeft(id);localStorage.setItem("gridironhq-records-left:"+leagueId,id);};
  const chooseRight=(id:string)=>{setRight(id);localStorage.setItem("gridironhq-records-right:"+leagueId,id);};
  const overview=view==="overview";
  const boards=overview || view==="leaderboards";
  const regular=boards || view==="records"?seasons.flatMap(season=>season.teams.filter(team=>{
    const {wins,losses,ties}=team.regular_season;
    return wins+losses+ties>0 && wins+losses+ties>=minimum;
  }).map(team=>({year:season.season,team}))):[];
  const seasonRecords:RecordRow[]=regular.flatMap(({year,team})=>[
    {label:"Regular-season wins",value:team.regular_season.wins,season:year,team:team.team_name,view:"standings",
      definition:"Wins in this completed team-season"},
    {label:"Regular-season points",value:team.regular_season.points_for,season:year,team:team.team_name,view:"standings",
      definition:"Raw total for this completed team-season"},
  ]);
  const scoreScope=overview?"regular":scope;
  const corpora=view==="overview" || view==="records"?seasons.map(season=>({season,games:gameCorpus(season,scoreScope)})):[];
  const covered=corpora.every(row=>row.games!==null);
  const gameRecords:RecordRow[]=covered?corpora.flatMap(({season,games})=>(games ?? []).flatMap(game=>{
    const home=season.teams.find(team=>team.team_id===game.home_team_id)!.team_name;
    const away=season.teams.find(team=>team.team_id===game.away_team_id)!.team_name;
    const base={season:season.season,view:archiveView(game) as ArchiveView,game:game.matchup_id};
    const unit=scoreScope==="series"?game.scoring_periods.length+"-week matchup total":"single-week matchup";
    return [
      {...base,label:"Team score",value:game.home_score,team:home,definition:unit},
      {...base,label:"Team score",value:game.away_score,team:away,definition:unit},
      ...(game.home_score===game.away_score?[]:[
        {...base,label:"Winning margin",value:Math.abs(game.home_score-game.away_score),team:away+" / "+home,definition:unit},
      ]),
    ];
  })):[];
  const best=(rows:RecordRow[],label:string)=>topRecord(rows,label);
  const featured=best(gameRecords,"Team score");
  const gameLeaders=[...new Set(gameRecords.map(row=>row.definition))].flatMap(definition=>{
    const comparable=gameRecords.filter(row=>row.definition===definition);
    return [...best(comparable,"Team score"),...best(comparable,"Winning margin")];
  });
  const exact=(row:RecordRow)=><button className="workspace-action" type="button"
    onClick={()=>openSeason(row.season,row.view,row.game)}>{row.game===undefined?"View "+row.season+" standings":
      "View "+row.season+" matchup "+row.game}</button>;

  if(boards)return <>
    {overview?<>
    <dl className="home-headline-metrics archive-honors" aria-label="Historical league summary">
      <div><dt>Seasons</dt><dd>{seasons.length}</dd><small>Validated completed years</small></div>
      <div><dt>Titles</dt><dd>{seasons.filter(season=>championshipResult(season).champion).length}</dd><small>Verified champions by season</small></div>
      <div><dt>Saved settled matchups</dt><dd>{seasons.reduce((sum,season)=>sum+season.matchups.filter(isSettled).length,0)}</dd>
        <small>Available results, not a coverage measure</small></div>
      <div><dt>High score</dt><dd>{featured.length?amount(featured[0].value):"Unavailable"}</dd>
        <small>Regular-season single-week matchup</small></div>
    </dl>
    <div className="archive-overview-grid record-book-overview-grid">
      <section className="card archive-champion"><h2>Championship history</h2>
        <ul className="record-book-timeline">{seasons.map(season=><li key={season.season}><strong>{season.season}</strong>
          <span>{championshipResult(season).champion?.team_name ?? "Champion unavailable"}</span></li>)}</ul>
        <button className="workspace-action" onClick={()=>navigate("championships")}>Explore championships</button>
      </section>
      <section className="card"><h2>Featured scoring record</h2>
        {featured.length?featured.map(row=><p key={row.season+":"+row.game+":"+row.team}>
          <strong>{amount(row.value)}</strong> · {row.team} · {row.season}</p>):<p>Verified comparable scores are unavailable.</p>}
        <p>League-wide regular-season matchup records require complete reconciliation to the saved standings.</p>
        <button className="workspace-action" onClick={()=>navigate("records")}>Explore records</button>
      </section>
    </div></>:<section className="card record-book-filters"><h2>Regular-season leaderboards</h2>
      <label className="snapshot-control"><span>Minimum completed games</span>
        <input type="number" min="0" step="1" value={minimum} onChange={event=>setMinimum(Math.max(0,event.target.valueAsNumber || 0))}/>
      </label>
      <p>Raw team-season totals. Eligibility uses recorded wins, losses and ties. Totals are not adjusted for scoring format or season length.</p>
    </section>}
    <div className="record-book-columns">
      <Leaderboard title="Most regular-season wins" heading="Wins"
        entries={regular.map(row=>({...row,value:row.team.regular_season.wins}))} openSeason={openSeason}/>
      <Leaderboard title="Most regular-season points" heading="Points for"
        entries={regular.map(row=>({...row,value:row.team.regular_season.points_for}))} openSeason={openSeason}/>
    </div>
  </>;

  if(view==="careers")return <section className="card">
    <div className="card-head"><h2>Manager season history</h2>{picker("Archive manager",leftId,chooseLeft)}</div>
    {leftId?<RecordTable title="Manager season memberships" headings={["Season","Historical team","Regular W–L–T","Seed","Final placement","Archive"]}>
      {seasons.map(season=>{
        const teams=season.teams.filter(team=>team.manager_ids?.includes(leftId));
        const team=teams.length===1?teams[0]:undefined;
        return <tr key={season.season}><th scope="row">{season.season}</th>
          <td>{team?team.team_name+(team.manager_ids.length>1?" · Shared team":""):
            teams.length?"Multiple teams mapped":"No verified membership"}</td>
          <td>{team?historicalRecord(team):"—"}</td><td>{team?.playoff_seed ?? "—"}</td><td>{team?.final_rank ?? "—"}</td>
          <td><button className="workspace-action" onClick={()=>openSeason(season.season,"standings")}>View standings</button></td></tr>;
      })}
    </RecordTable>:<p>No verified manager-season memberships are available.</p>}
    <p>Shared-team rows describe the team. Individual career totals and shared achievement credit are unavailable.</p>
  </section>;

  if(view==="championships")return <section className="card"><div className="card-head"><h2>Championship timeline</h2></div>
    <ul className="record-book-timeline">{seasons.map(season=>{
      const {champion,runnerUp,final}=championshipResult(season);
      const score=final && (final.home_team_id===champion?.team_id ? [final.home_score,final.away_score]:[final.away_score,final.home_score]);
      return <li key={season.season}><strong>{season.season}</strong><div>
        <h3>{champion?.team_name ?? "Champion unavailable"}</h3>
        {champion?.playoff_seed!=null && <p>Champion seed #{champion.playoff_seed}</p>}
        <p>{runnerUp?"Runner-up · "+runnerUp.team_name:"Verified runner-up unavailable"}</p>
        <p>{final && score?historicalPeriod(final)+" · "+amount(score[0])+"–"+amount(score[1])+
          (final.scoring_periods.length>1?" combined total":""):"Verified title-game score unavailable"}</p>
      </div><button className="workspace-action" onClick={()=>openSeason(season.season,"playoffs",final?.matchup_id)}>
        {final?"View title game":"View saved rounds"}</button></li>;
    })}</ul>
    <button className="workspace-action" onClick={()=>navigate("records")}>Explore scoring records</button>
  </section>;

  if(view==="head-to-head"){
    const comparison=leftId && rightId?historicalMeetings(seasons,leftId,rightId):[];
    const canTotal=comparison.length>0 && comparison.every(row=>row.complete && !row.shared) &&
      seasons.every(season=>{
        const both=[leftId,rightId].every(id=>season.teams.some(team=>team.manager_ids?.includes(id)));
        return !both || comparison.some(row=>row.season.season===season.season);
      });
    const games=comparison.flatMap(group=>group.rows);
    const regularMeetings=games.filter(row=>row.game.stage==="regular_season");
    const totals=["Win","Loss","Tie"].map(result=>regularMeetings.filter(row=>row.result===result).length).join("–");
    return <section className="card"><div className="card-head"><h2>Shared-season meetings</h2></div>
      <div className="record-book-filters">{picker("Manager 1",leftId,chooseLeft)}{picker("Manager 2",rightId,chooseRight,leftId)}</div>
      {canTotal && regularMeetings.length?<p>Regular-season W–L–T from Manager 1's side <strong>{totals}</strong>. Championship games are listed separately by scope.</p>:
        <p>Manager totals are unavailable for shared teams, ambiguous memberships or incomplete head-to-head coverage.</p>}
      {comparison.length===0?<p>No seasons verify two distinct team memberships for this pair.</p>:comparison.map(({season,a,b,shared,complete,rows})=>
        <section key={season.season} className="record-book-meetings"><h3>{season.season} · {a.team_name} / {b.team_name}</h3>
          {shared && <p>Shared team membership. Meetings describe the teams.</p>}
          {rows.length>0&&<p>Saved meetings: {rows.length}. Regular-season meetings: {rows.filter(r=>r.game.stage==="regular_season").length}. Championship meetings: {rows.filter(r=>r.game.stage==="championship_playoffs").length}. {complete?"Reconciled season coverage.":"Partial evidence."}</p>}
          {!complete && <p>Available settled meetings only. This season's results do not fully reconcile.</p>}
          {rows.length?<RecordTable title={season.season+" settled meetings"} headings={["Period","Competition","Team 1","Team 2","Result for Team 1","Archive"]}>
            {rows.map(({game,result,pointsFor,pointsAgainst})=><tr key={game.matchup_id}>
              <th scope="row">{historicalPeriod(game)}</th><td>{game.stage==="regular_season"?"Regular season":"Championship playoffs"}
                {game.scoring_periods.length>1?" · Combined total":""}</td><td>{amount(pointsFor)}</td><td>{amount(pointsAgainst)}</td>
              <td>{result}</td><td><button id={"record-book-meeting-"+season.season+"-"+game.matchup_id}
                className="workspace-action" onClick={()=>openSeason(season.season,archiveView(game),game.matchup_id)}>View matchup</button></td>
            </tr>)}
          </RecordTable>:<p>No exact settled meeting is available for this season.</p>}
        </section>)}
    </section>;
  }

  const rows=[
    ...(scope==="regular"?[...best(seasonRecords,"Regular-season wins"),...best(seasonRecords,"Regular-season points")]:[]),
    ...gameLeaders,
  ].filter(row=>[row.label,row.team,row.season,row.definition].join(" ").toLowerCase().includes(query.trim().toLowerCase()));
  return <section className="card"><div className="card-head"><h2>Historical records</h2></div>
    <div className="record-book-filters"><label className="snapshot-control"><span>Record scope</span>
      <select aria-label="Record scope" value={scope} onChange={event=>{
        const next=event.target.value as RecordScope;
        setScope(next);
        sessionStorage.setItem(scopeKey,next);
      }}>
        {recordScopes.map(id=><option value={id} key={id}>{scopeLabel[id]}</option>)}
      </select></label><label className="snapshot-control"><span>Search records</span>
      <input type="search" value={query} onChange={event=>setQuery(event.target.value)} aria-label="Search records"/>
    </label></div>
    <p>All tied holders in the selected scope are shown. Matchup scoring uses the stated period total.</p>
    {scope!=="regular" && <p>Championship scoring leaders are among saved, verified championship matchups. The archive cannot establish full bracket coverage.</p>}
    {!covered && <p role="status">Matchup records require complete, consistent evidence for the selected season scope.</p>}
    {rows.length?<RecordTable title="Supported records" headings={["Record","Holder or pairing","Value","Definition","Source"]}>
      {rows.map((row,index)=><tr key={row.label+":"+row.season+":"+row.game+":"+row.team+":"+index}>
        <th scope="row">{row.label}</th><td>{row.team} · {row.season}</td><td>{amount(row.value)}</td>
        <td>{row.definition}</td><td>{exact(row)}</td></tr>)}
    </RecordTable>:<p>No supported record matches this scope and search.</p>}
  </section>;
}

function topRecord(rows:RecordRow[],label:string){
  const matching=rows.filter(row=>row.label===label);
  const highest=Math.max(...matching.map(row=>row.value));
  return matching.filter(row=>row.value===highest);
}

function RecordTable({title,headings,children}:{title:string;headings:string[];children:ReactNode}){
  return <div className="table-wrap workspace-table" role="region" aria-label={title+" table"} tabIndex={0}>
    <table aria-label={title}><thead><tr>{headings.map(name=><th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{children}</tbody></table>
  </div>;
}

function Leaderboard({title,heading,entries,openSeason}:{
  title:string;heading:string;entries:ScoreBoardRow[];openSeason:OpenSeason;
}){
  const sorted=[...entries].sort((a,b)=>b.value-a.value || b.year-a.year || a.team.team_id-b.team.team_id);
  let rank=0;
  const rows=sorted.map((entry,index)=>{
    if(index===0 || entry.value!==sorted[index-1].value)rank=index+1;
    return {...entry,rank};
  }).filter(entry=>entry.rank<=5);
  return <section className="card"><div className="card-head"><h2>{title}</h2><span>Top five ranks, including ties</span></div>
    {rows.length?<RecordTable title={title} headings={["Rank","Team","Season",heading]}>
      {rows.map(({rank,year,team,value})=><tr key={year+":"+team.team_id}><td>{rank}</td><th scope="row">{team.team_name}</th>
        <td><button id={"record-book-"+heading.replace(" ","-")+"-"+year+"-"+team.team_id} className="workspace-action" onClick={()=>openSeason(year,"standings")}
          aria-label={"View "+year+" standings for "+team.team_name}>{year}</button></td><td>{amount(value)}</td></tr>)}
    </RecordTable>:<p>No eligible completed team-seasons.</p>}
  </section>;
}
