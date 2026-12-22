import {useState} from "react";
import {MockDraftTransfer} from "./MockDraftTransfer";
import {MockDraftSetup} from "./MockDraftSetup";
import {makeMockPick,mockLedger,restoreMockDraft,undoMockPick,type DraftSession} from "./lib/mockDraft";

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

export function MockDraftWorkspace() {
  const [initial]=useState(recover);
  const [session,setSession]=useState(initial.session);
  const [error,setError]=useState(initial.error);
  const [search,setSearch]=useState("");
  const [pick,setPick]=useState("");
  const [resetPending,setResetPending]=useState(false);
  function reset() {
    try {
      localStorage.removeItem(storageKey);
      setSession(undefined);setPick("");setSearch("");setError("");setResetPending(false);
    } catch(reason) {
      setError(errorMessage(reason));
    }
  }
  function commit(build:()=>DraftSession) {
    try {
      const next=build();
      localStorage.setItem(storageKey,JSON.stringify(next));
      setSession(next);setPick("");setError("");
      return true;
    } catch(reason) {
      setError(errorMessage(reason));
      return false;
    }
  }
  const ledger=session?mockLedger(session):[];
  const names=new Map(session?.config.players.map(player=>[player.id,player.name]));
  const teams=new Map(session?.config.teams.map(team=>[team.id,team.name]));
  const available=session?.config.players.filter(player=>!session.picks.includes(player.id))??[];
  const current=session?.config.pickOrder[ledger.length];
  const query=search.trim().toLowerCase();
  const visible=available.filter(player=>player.name.toLowerCase().includes(query)||player.id.toLowerCase().includes(query));
  const selectedPlayer=available.find(player=>player.id===pick.trim());
  return <section className="transactions-workspace">
    <header className="transaction-task"><h1>Offline mock draft</h1>
      <p>Use a supplied pick order and player pool. Picks stay in this browser and do not affect ESPN.</p></header>
    {!session ? <MockDraftSetup start={commit}/> : <>
      <section className="scenario-analysis" aria-label="Selections">
        <h2 aria-live="polite">{current?`Pick ${ledger.length+1} for ${teams.get(current)}`:"Mock draft complete"}</h2>
        {current && <>
          <ol className="mock-draft-next" aria-label="Upcoming picks" start={ledger.length+2}>
            {session.config.pickOrder.slice(ledger.length+1,ledger.length+5)
              .map((id,index)=><li key={index}>{teams.get(id)}</li>)}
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
      <div className="mock-draft-grid">
      <section className="scenario-analysis" aria-label="Available players">
        <h2>Available players ({available.length})</h2>
        <label htmlFor="mock-search">Search available players</label>
        <input id="mock-search" type="search" value={search} onChange={event=>setSearch(event.target.value)}/>
        {visible.length?<ul>{visible.map(player=><li key={player.id}>
          {current?<button type="button" aria-pressed={pick===player.id} onClick={()=>setPick(player.id)}>{player.name} ({player.id})</button>:
            `${player.name} (${player.id})`}
        </li>)}</ul>:<p>{available.length?"No players match this search.":"No players remain."}</p>}
      </section>
      <section className="scenario-analysis" aria-label="Pick ledger">
        <h2>Pick ledger</h2>
        {ledger.length?<ol>{ledger.map(row=><li key={row.pick}>
          {teams.get(row.teamId)} ({row.teamId}) selected {names.get(row.playerId)} ({row.playerId})
        </li>)}</ol>:<p>No picks recorded.</p>}
      </section>
      <section className="scenario-analysis" aria-label="Team rosters">
        <h2>Team rosters</h2>
        {session.config.teams.map(team=><section key={team.id}>
          <h3>{team.name}</h3>
          <ul>{ledger.filter(row=>row.teamId===team.id).map(row=>
            <li key={row.pick}>{names.get(row.playerId)} ({row.playerId})</li>)}</ul>
        </section>)}
      </section>
      </div>
    </>}
    <MockDraftTransfer session={session} restore={draft=>commit(()=>draft)}/>
    {error && <p role="alert">{error}</p>}
    {(session || (initial.error && error)) && (resetPending ?
      <div><p>Remove the saved mock draft from this browser?</p>
        <button type="button" onClick={reset}>Remove saved mock draft</button>
        <button type="button" onClick={()=>setResetPending(false)}>Keep saved mock draft</button>
      </div> : <button type="button" onClick={()=>setResetPending(true)}>Start over</button>)}
  </section>;
}
