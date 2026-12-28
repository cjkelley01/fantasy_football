import {DraftHandoffWorkspace} from "./DraftHandoffWorkspace";
import type {SnapshotSummary} from "./types/api";
import {useRef,useState} from "react";
import {DraftGuidanceWorkspace} from "./DraftGuidanceWorkspace";
import {DraftEvidenceWorkspace} from "./DraftEvidenceWorkspace";
import {livePicks} from "./lib/draftRules";
import {MockDraftTransfer} from "./MockDraftTransfer";
import {MockDraftResearch} from "./MockDraftResearch";
import {MockDraftSetup} from "./MockDraftSetup";
import {draftedPlayers,makeMockPick,mockLedger,restoreMockDraft,setMockShortlist,teamRoster,undoMockPick,type DraftSession} from "./lib/mockDraft";

const storageKey="fantasyos-offline-mock-draft-v1";
const errorMessage=(reason:unknown)=>reason instanceof Error?reason.message:"The mock draft could not be saved.";

function recover() {
  try {
    const saved=localStorage.getItem(storageKey);
    return {session:saved===null?undefined:restoreMockDraft(JSON.parse(saved)),error:""};
  } catch (reason) {
    return {session:undefined,error:`Saved mock draft unavailable. ${errorMessage(reason)}`};
  }
}

export function MockDraftWorkspace({snapshot,openHandoff}:{snapshot?:SnapshotSummary;openHandoff?:(destination:"home"|"team")=>void}={}) {
  const [initial]=useState(recover);
  const [session,setSession]=useState(initial.session);
  const currentSession=useRef(session);
  const [restoreVersion,setRestoreVersion]=useState(0);
  const [error,setError]=useState(initial.error);
  const [search,setSearch]=useState("");
  const [pick,setPick]=useState("");
  const [resetPending,setResetPending]=useState(false);
  function reset() {
    try {
      localStorage.removeItem(storageKey);
      currentSession.current=undefined;setSession(undefined);setPick("");setSearch("");setError("");setResetPending(false);
    } catch(reason) {
      setError(errorMessage(reason));
    }
  }
  function commit(build:()=>DraftSession,clearSelection=true) {
    try {
      const next=build();
      const serialized=JSON.stringify(next);
      if(serialized.length>300000) throw new Error("Mock session exceeds the transferable backup size limit.");
      localStorage.setItem(storageKey,serialized);
      currentSession.current=next;setSession(next);if (clearSelection) setPick("");setError("");
      return true;
    } catch(reason) {
      setError(errorMessage(reason));
      return false;
    }
  }
  const ledger=session?mockLedger(session):[];
  const names=new Map(session?.config.players.map(player=>[player.id,player.name]));
  const teams=new Map(session?.config.teams.map(team=>[team.id,team.name]));
  const drafted=new Set(session?draftedPlayers(session):[]);
  const available=session?.config.players.filter(player=>!drafted.has(player.id))??[];
  const current=session?.config.pickOrder[ledger.length];
  const rules=session?.config.rules;
  const upcoming=rules?livePicks(rules).slice(ledger.length):null;
  const nextOrdinal=upcoming?.length?rules!.picks.findIndex(p=>p.id===upcoming[0].id)+1:ledger.length+1;
  function updateShortlist(order:string[]) {
    if (session) commit(()=>setMockShortlist(session,order),false);
  }
  function moveTarget(from:number,to:number) {
    if (!session) return;
    const order=[...session.shortlist];
    const [target]=order.splice(from,1);
    order.splice(to,0,target);
    updateShortlist(order);
  }
  const query=search.trim().toLowerCase();
  const visible=available.filter(player=>player.name.toLowerCase().includes(query)||player.id.toLowerCase().includes(query));
  const selectedPlayer=available.find(player=>player.id===pick.trim());
  return <section className="transactions-workspace">
    <header className="transaction-task"><h1>Offline mock draft</h1>
      <p>Use a supplied pick order and player pool. Picks stay in this browser and do not affect ESPN.</p></header>
    {!session ? <MockDraftSetup start={commit}/> : <>
      <section className="scenario-analysis" aria-label="Selections">
        <h2 aria-live="polite">{current?`Pick ${nextOrdinal} for ${teams.get(current)}`:"Mock draft complete"}</h2>
        {current && <>
          {upcoming&&<p>Pick identity: {upcoming[0].id}; original owner {teams.get(upcoming[0].originalTeamId)}.</p>}
          <ol className="mock-draft-next" aria-label="Upcoming picks" start={ledger.length+2}>
            {session.config.pickOrder.slice(ledger.length+1,ledger.length+5)
              .map((id,index)=><li key={index} value={upcoming?rules!.picks.findIndex(p=>p.id===upcoming[index+1].id)+1:undefined}>{upcoming&&upcoming[index+1].id+": "}{teams.get(id)}</li>)}
          </ol>
          <form onSubmit={event=>{event.preventDefault();commit(()=>makeMockPick(session,pick.trim()));}}>
            <label htmlFor="mock-player">Player ID</label>{" "}
            <input id="mock-player" value={pick} onChange={event=>setPick(event.target.value)} required/>
            {selectedPlayer && <span> Selected: {selectedPlayer.name}. </span>}
            {" "}<button className="primary-button" type="submit">Record pick</button>
          </form>
        </>}
        <button type="button" disabled={!ledger.length} onClick={()=>commit(()=>undoMockPick(session))}>Undo last pick</button>
      </section>
      <section className="scenario-analysis" aria-label="Shortlist">
        <h2>My shortlist</h2>
        {session.shortlist.length ? <ol>{session.shortlist.map((id,index)=>{
          const name=`${names.get(id) ?? "Player"} (${id})`;
          const taken=drafted.has(id);
          return <li key={id}>
            <strong>{name}</strong> <span>{taken?"Drafted":"Available"}</span>
            <div className="mock-draft-controls">
              <button type="button" disabled={!current || taken} onClick={()=>setPick(id)}
                aria-label={`Stage ${name}`}>Stage player</button>
              <button type="button" disabled={index===0} onClick={()=>moveTarget(index,index-1)}
                aria-label={`Move ${name} up`}>Move up</button>
              <button type="button" disabled={index===session.shortlist.length-1} onClick={()=>moveTarget(index,index+1)}
                aria-label={`Move ${name} down`}>Move down</button>
              <button type="button" onClick={()=>updateShortlist(session.shortlist.filter(target=>target!==id))}
                aria-label={`Remove ${name} from shortlist`}>Remove</button>
            </div>
          </li>;
        })}</ol>:<p>Pin players from the available pool to set your own target order.</p>}
      </section>
      <MockDraftResearch key={"research-"+JSON.stringify(session.config.players)} session={session} commit={next=>commit(()=>next,false)} pin={id=>updateShortlist([...session.shortlist,id])}/>
      <DraftHandoffWorkspace key={restoreVersion} session={session} snapshot={snapshot} isCurrent={expected=>currentSession.current===expected} commit={(expected,inputs)=>currentSession.current===expected&&commit(()=>({...expected,handoffInputs:inputs}),false)} open={openHandoff}/>
      <DraftGuidanceWorkspace session={session} pin={id=>updateShortlist([...session.shortlist,id])} stage={setPick}/>
      <DraftEvidenceWorkspace key={"evidence-"+JSON.stringify(session.config.players)} session={session} commit={build=>commit(build)} pin={id=>updateShortlist([...session.shortlist,id])}/>
      <div className="mock-draft-grid">
      <section className="scenario-analysis" aria-label="Available players">
        <h2>Available players ({available.length})</h2>
        <label htmlFor="mock-search">Search available players</label>
        <input id="mock-search" type="search" value={search} onChange={event=>setSearch(event.target.value)}/>
        {visible.length?<ul>{visible.map(player=><li key={player.id}>
          {current?<button type="button" aria-pressed={pick===player.id} onClick={()=>setPick(player.id)}>{player.name} ({player.id})</button>:
            `${player.name} (${player.id})`}
          {" "}<button type="button" disabled={session.shortlist.includes(player.id)}
            aria-label={`Pin ${player.name} (${player.id}) to shortlist`}
            onClick={()=>updateShortlist([...session.shortlist,player.id])}>
            {session.shortlist.includes(player.id)?"Pinned":"Pin"}
          </button>
        </li>)}</ul>:<p>{available.length?"No players match this search.":"No players remain."}</p>}
      </section>
      <section className="scenario-analysis" aria-label="Pick ledger">
        <h2>Pick ledger</h2>
        {ledger.length?<ol>{ledger.map(row=><li key={row.pick} value={row.pick}>
          {"pickId" in row&&row.pickId&&row.pickId+": "}{teams.get(row.teamId)} ({row.teamId}) selected {names.get(row.playerId)} ({row.playerId})
        </li>)}</ol>:<p>No picks recorded.</p>}
      </section>
      <section className="scenario-analysis" aria-label="Team rosters">
        <h2>Team rosters</h2>
        {session.config.teams.map(team=><section key={team.id}>
          <h3>{team.name}</h3>
          <ul>{teamRoster(session,team.id).map(id=>
            <li key={id}>{names.get(id)} ({id}){rules?.keepers.some(k=>k.playerId===id)?" ? Keeper":""}</li>)}</ul>
        </section>)}
      </section>
      </div>
    </>}
    <MockDraftTransfer session={session} restore={draft=>{const saved=commit(()=>draft);if(saved)setRestoreVersion(version=>version+1);return saved;}}/>
    {error && <p role="alert">{error}</p>}
    {(session || (initial.error && error)) && (resetPending ?
      <div><p>Remove the saved mock draft from this browser?</p>
        <button type="button" onClick={reset}>Remove saved mock draft</button>
        <button type="button" onClick={()=>setResetPending(false)}>Keep saved mock draft</button>
      </div> : <button type="button" onClick={()=>setResetPending(true)}>Start over</button>)}
  </section>;
}
