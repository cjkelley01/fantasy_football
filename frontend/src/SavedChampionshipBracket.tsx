import {useId,useState} from "react";
import type {SnapshotSummary} from "./types/api";

export function SavedChampionshipBracket({snapshot,teamId}:{snapshot:SnapshotSummary;teamId?:number}) {
  const [focus,setFocus]=useState(teamId);
  const [period,setPeriod]=useState<number>();
  const structure=snapshot.championship_structure;
  const rounds=structure?.rounds.length ? structure.rounds : snapshot.matchup_periods
    .filter(row=>row.phase==="postseason").sort((a,b)=>a.scoring_weeks[0]-b.scoring_weeks[0])
    .map((row,index)=>({...row,round_number:index+1,nodes:[]}));
  const teams=new Map(snapshot.teams.map(team=>[team.team_id,team]));
  const nodeLabels=new Map(rounds.flatMap(round=>round.nodes.map(node=>
    [node.node_id,`Round ${round.round_number}, match ${node.position+1}`] as const)));
  const names=snapshot.league_structure;
  const leader=focus===undefined ? undefined : teams.get(focus);
  const field=names?.championship_qualifier_count;
  const focusHint=useId();
  const roundLabel=(index:number)=>{
    const round=rounds[index];
    if (structure?.rounds.length===rounds.length && index===rounds.length-1) return "Championship";
    if (structure?.routing==="fixed" && index===rounds.length-2 && round.nodes.length===2 &&
        round.nodes.every(node=>node.sources.length===2)) {
      const final=rounds[index+1].nodes;
      const inputs=final[0]?.sources ?? [];
      if (final.length===1 && inputs.length===2 && round.nodes.every(node=>
          inputs.some(source=>source.outcome==="winner" && source.matchup_id===node.node_id))) return "Semifinals";
    }
    return `Round ${round.round_number}`;
  };
  return <section aria-label="Saved championship pairings">
    <h3>Saved championship structure</h3>
    <p className="race-bracket-context">Imported league settings{field!=null && ` / ${field} championship qualifiers`}
      {names && ` / ${names.championship_round_count} championship rounds`}</p>
    {structure?.routing==="fixed"
      ? <p>Fixed routing from imported rules. Saved pairings are shown separately within each round because the snapshot does not identify their routing slots.</p>
      : <p className="race-preliminary" role="status">Bracket routing unavailable. Only saved periods and matchups are shown.</p>}
    <p>Confirmed scores and winners are unavailable from this saved bracket source.</p>
    <p id={focusHint} className="race-bracket-context">Focus a team to highlight its saved appearances and read its snapshot context. Team focus leaves the bracket unchanged.</p>
    {leader && <p aria-live="polite"><strong>Focused team: {leader.display_name}</strong>{leader.standing===null ? "" : ` / Observed standing #${leader.standing}`}
      {leader.playoff_seed==null ? "" : ` / Saved seed #${leader.playoff_seed}`}</p>}
    {rounds.length ? <>
      <label className="race-round-picker">Bracket period <select value={period ?? ""} onChange={e=>setPeriod(e.target.value?Number(e.target.value):undefined)}>
        <option value="">All rounds</option>
        {rounds.map((row,index)=><option key={row.matchup_period_id} value={row.matchup_period_id}>
          {row.scoring_weeks.length ? `Week ${row.scoring_weeks.join("/")}` : roundLabel(index)}
        </option>)}
      </select></label>
      <div className="bracket-scroll race-saved-scroll" role="region" aria-label="Saved championship rounds" tabIndex={0}>
        <ol className="race-round-grid">
          {rounds.map((round,index)=>{
            if(period!==undefined && period!==round.matchup_period_id)return null;
            const fixtures=snapshot.matchups.filter(row=>row.bracket_type==="championship" && row.matchup_period_id===round.matchup_period_id);
            return <li key={round.matchup_period_id} className="race-round">
              <h4>{roundLabel(index)}</h4>
              <p>{round.scoring_weeks.length ? `Week ${round.scoring_weeks.join("/")}` : "Scoring period unavailable"}</p>
              {round.nodes.length>0 && <ol className="race-slot-list" aria-label="Fixed routing slots">
                {round.nodes.map(node=><li key={node.node_id}>
                  <strong>Match {node.position+1}</strong>
                  <ul>{node.sources.map((source,i)=><li key={i}>{source.seed!==null?`Seed ${source.seed}`
                    : source.outcome==="winner" && nodeLabels.has(source.matchup_id ?? "")
                      ? `Winner of ${nodeLabels.get(source.matchup_id ?? "")}` : "Routing source unresolved"}</li>)}</ul>
                  <small>{node.sources.length===1 && node.sources[0].seed!==null ? "Configured bye slot" : "Entrants unresolved in routing slot"}</small>
                </li>)}
              </ol>}
              <h5>Saved matchups</h5>
              {fixtures.length ? <ul className="race-observed-pairings">{fixtures.map(row=>{
                const ids=[row.home_team_id,row.away_team_id];
                const known=ids.filter(id=>id!==null && teams.has(id));
                const bye=row.entry_status==="bye" && known.length===1 && ids.includes(null);
                return <li key={row.matchup_id}>
                  {ids.map((id,i)=>id!==null && teams.has(id) ?
                    <button type="button" key={i} aria-label={`Focus team: ${teams.get(id)?.display_name}`} aria-describedby={focusHint} aria-pressed={focus===id} onClick={()=>setFocus(id)}>{teams.get(id)?.display_name}</button>
                    : !bye && <span key={i}>Participant unresolved</span>)}
                  <small>{bye?"Saved bye":"Result unavailable"}</small>
                </li>;
              })}</ul> : <p>No confirmed championship pairings are available in this snapshot for this round.</p>}
            </li>;
          })}
        </ol>
      </div>
    </> : <p>No confirmed championship pairings are available in this snapshot.</p>}
  </section>;
}
