import {useState} from "react";
import {positionalReplacement,validateDraftNotes,validateDraftResearch} from "./lib/draftResearch";
import {draftedPlayers,type DraftSession} from "./lib/mockDraft";

export function MockDraftResearch({session,commit,pin}:{
  session:DraftSession; commit:(next:DraftSession)=>boolean;pin:(id:string)=>void;
}) {
  const [payload,setPayload]=useState("");
  const [error,setError]=useState("");
  const [query,setQuery]=useState("");
  const [position,setPosition]=useState("");
  const [order,setOrder]=useState("name");
  const [selected,setSelected]=useState<string[]>([]);
  const [noteId,setNoteId]=useState("");
  const [note,setNote]=useState("");
  const research=session.research;
  const byId=new Map(research?.players.map(player=>[player.playerId,player]));
  const notes=new Map(session.researchNotes?.map(row=>[row.playerId,row.note]));
  const positions=[...new Set(research?.players.map(player=>player.position))].sort();
  const drafted=new Set(draftedPlayers(session));
  const pool=session.config.players;
  const filter=query.trim().toLowerCase();
  const rows=pool.filter(player=>(!position||byId.get(player.id)?.position===position)&&
    (player.name.toLowerCase().includes(filter)||player.id.toLowerCase().includes(filter)));
  rows.sort((a,b)=>{
    const x=byId.get(a.id),y=byId.get(b.id);
    const difference=order==="points"?(y?.points??-Infinity)-(x?.points??-Infinity):
      order==="rank"?(x?.rank??Infinity)-(y?.rank??Infinity):0;
    return difference||a.name.localeCompare(b.name)||a.id.localeCompare(b.id);
  });
  const format=(value:number|null|undefined)=>value==null?"Unavailable":String(value);
  const comparison=(id:string)=>{
    const row=byId.get(id);
    if (!research||!row||row.points===null) return null;
    const baseline=positionalReplacement(research,row.position,pool.length);
    return baseline===null?null:row.points-baseline;
  };
  function load() {
    setError("");
    try {
      const supplied=validateDraftResearch(JSON.parse(payload),pool);
      if(commit({...session,research:supplied})) {setPayload("");setPosition("");setSelected([]);}
    } catch(reason) {setError(reason instanceof Error?reason.message:"Invalid research data.");}
  }
  function saveNote() {
    try {
      const rows=(session.researchNotes??[]).filter(row=>row.playerId!==noteId);
      if(note.trim()) rows.push({playerId:noteId,note});
      if(commit({...session,researchNotes:validateDraftNotes(rows,pool)})) {setNoteId("");setNote("");setError("");}
    } catch(reason) {setError(reason instanceof Error?reason.message:"Invalid note.");}
  }
  return <section className="scenario-analysis" aria-label="Draft research">
    <h2>Draft research</h2>
    <p>Compare supplied preseason evidence and manage your own targets. Availability refers to this mock board.</p>
    <details>
      <summary>Load preseason research</summary>
      <p>Supply JSON with source, season, scoring, horizon (preseason-season-total), asOfUtc, players (playerId, position, points, rank; use null for missing values), and replacementRanks by position with replacementBasis describing explicit roster assumptions (use an empty object for no replacement comparison). IDs must match this pool. Source identity is supplied by you.</p>
      <button type="button" onClick={()=>setPayload(JSON.stringify({
        source:"",season:null,scoring:"",horizon:"preseason-season-total",asOfUtc:"",
        players:pool.map(player=>({playerId:player.id,position:"",points:null,rank:null})),
        replacementRanks:{},replacementBasis:null,
      },null,2))}>Prepare research template</button>
      <label htmlFor="draft-research-input">Preseason research JSON</label>
      <textarea id="draft-research-input" rows={6} maxLength={220000} value={payload} onChange={event=>setPayload(event.target.value)}/>
      <button type="button" disabled={!payload.trim()} onClick={load}>Apply supplied research</button>
    </details>
    {error&&<p role="alert">{error}</p>}
    {research?<p><strong>{research.source}</strong> ? {research.season} ? {research.scoring} ? Preseason season total ? As of {research.asOfUtc} (supplied; current freshness unverified)</p>:
      <p>No preseason projection or ranking evidence supplied.</p>}
    <div className="mock-draft-controls">
      <label>Search research players <input type="search" value={query} onChange={event=>setQuery(event.target.value)}/></label>
      <label>Research position <select value={position} onChange={event=>setPosition(event.target.value)}>
        <option value="">All positions</option>{positions.map(item=><option key={item}>{item}</option>)}</select></label>
      <label>Research order <select value={order} onChange={event=>setOrder(event.target.value)}>
        <option value="name">Name</option><option value="points">Projected points</option><option value="rank">Supplied rank</option>
      </select></label>
    </div>
    {research&&positions.map(pos=>{
      const candidates=research.players.filter(row=>row.position===pos);
      const baseline=positionalReplacement(research,pos,pool.length);
      return <p key={pos}><strong>{pos}</strong> ? {candidates.filter(row=>!drafted.has(row.playerId)).length} available of {candidates.length} supplied ? {candidates.filter(row=>row.points!==null).length} projected ? Replacement rank {research.replacementRanks[pos]??"not supplied"}: {format(baseline)}{baseline===null?" (requires complete position and projection evidence)":" points"}</p>;
    })}
    {research?.replacementBasis&&<p>Roster assumptions: {research.replacementBasis}</p>}
    <p>Replacement comparison is projected points above the explicitly supplied positional rank in the configured preseason pool. It is not a roster-value model or pick recommendation.</p>
    {selected.length>0&&<section aria-label="Selected player comparison">
      <h3>Compare selected players</h3>
      <ul>{selected.map(id=><li key={id}>{pool.find(player=>player.id===id)?.name} ({id}) ? {byId.get(id)?.position??"Unknown position"} ? Points {format(byId.get(id)?.points)} ? Rank {format(byId.get(id)?.rank)} ? Above replacement {format(comparison(id))}</li>)}</ul>
      <button type="button" onClick={()=>setSelected([])}>Clear comparison</button>
    </section>}
    <div className="draft-research-table"><table>
      <thead><tr><th>Player</th><th>Position</th><th>Points</th><th>Rank</th><th>Above replacement</th><th>Board</th><th>Targets and notes</th></tr></thead>
      <tbody>{rows.map(player=>{
        const row=byId.get(player.id),name=`${player.name} (${player.id})`;
        return <tr key={player.id}><th scope="row">{name}</th><td>{row?.position??"Unavailable"}</td><td>{format(row?.points)}</td><td>{format(row?.rank)}</td><td>{format(comparison(player.id))}</td><td>{drafted.has(player.id)?"Drafted":"Available"}</td><td>
          <button type="button" disabled={session.shortlist.includes(player.id)||drafted.has(player.id)} aria-label={`Pin research target ${name}`} onClick={()=>pin(player.id)}>{session.shortlist.includes(player.id)?"Pinned":"Pin target"}</button>{" "}
          <label><input type="checkbox" aria-label={`Compare ${name}`} checked={selected.includes(player.id)} disabled={!selected.includes(player.id)&&selected.length>=4} onChange={event=>setSelected(prior=>event.target.checked?[...prior,player.id]:prior.filter(id=>id!==player.id))}/>Compare</label>{" "}
          <button type="button" aria-label={`Edit note for ${name}`} onClick={()=>{setNoteId(player.id);setNote(notes.get(player.id)??"");}}>Note</button>
          {notes.has(player.id)&&<p>{notes.get(player.id)}</p>}
        </td></tr>;
      })}</tbody>
    </table></div>
    {!rows.length&&<p>No matching research players.</p>}
    {noteId&&<div><label>Manager note for {pool.find(player=>player.id===noteId)?.name} ({noteId}) <textarea maxLength={240} value={note} onChange={event=>setNote(event.target.value)}/></label>
      <button type="button" onClick={saveNote}>Save note</button><button type="button" onClick={()=>setNoteId("")}>Cancel note</button></div>}
  </section>;
}
