import {useState} from "react";
import {configureMockDraft,makeMockPick,mockLedger,restoreMockDraft,undoMockPick,type DraftSession} from "./lib/mockDraft";

const storageKey="fantasyos-offline-mock-draft-v1";
const sample=JSON.stringify({
  teams:[{id:"north",name:"North"},{id:"south",name:"South"}],
  pickOrder:["north","south","south","north"],
  players:[{id:"p1",name:"Player One"},{id:"p2",name:"Player Two"},{id:"p3",name:"Player Three"},{id:"p4",name:"Player Four"}],
},null,2);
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
  const [configuration,setConfiguration]=useState("");
  const [pick,setPick]=useState("");
  const [resetPending,setResetPending]=useState(false);
  function reset() {
    try {
      localStorage.removeItem(storageKey);
      setSession(undefined);setPick("");setError("");setResetPending(false);
    } catch(reason) {
      setError(errorMessage(reason));
    }
  }
  function commit(build:()=>DraftSession) {
    try {
      const next=build();
      localStorage.setItem(storageKey,JSON.stringify(next));
      setSession(next);setPick("");setError("");
    } catch(reason) {
      setError(errorMessage(reason));
    }
  }
  const ledger=session?mockLedger(session):[];
  const names=new Map(session?.config.players.map(player=>[player.id,player.name]));
  const teams=new Map(session?.config.teams.map(team=>[team.id,team.name]));
  const available=session?.config.players.filter(player=>!session.picks.includes(player.id))??[];
  const current=session?.config.pickOrder[ledger.length];
  return <section className="transactions-workspace">
    <header className="transaction-task"><h1>Offline mock draft</h1>
      <p>Use a supplied pick order and player pool. Picks stay in this browser and do not affect ESPN.</p></header>
    {!session ? <form className="scenario-analysis" onSubmit={event=>{
      event.preventDefault();commit(()=>configureMockDraft(JSON.parse(configuration)));
    }}>
      <h2>Draft configuration</h2>
      <p>Supply JSON with teams and players as ID and name pairs, and pickOrder as an ordered list of team IDs.</p>
      <button type="button" onClick={()=>setConfiguration(sample)}>Load sample configuration</button>
      <p><label htmlFor="mock-config">Configuration JSON</label></p>
      <textarea id="mock-config" rows={12} cols={44} value={configuration} maxLength={250000}
        onChange={event=>setConfiguration(event.target.value)}/>
      <p><button className="primary-button" type="submit">Start mock draft</button></p>
    </form> : <>
      <section className="scenario-analysis" aria-label="Selections">
        <h2>{current?`Pick ${ledger.length+1} ? ${teams.get(current)}`:"Mock draft complete"}</h2>
        {current && <>
          <p>Upcoming: {session.config.pickOrder.slice(ledger.length+1,ledger.length+5)
            .map((id,index)=>`${ledger.length+index+2}. ${teams.get(id)}`).join(", ") || "None"}</p>
          <form onSubmit={event=>{event.preventDefault();commit(()=>makeMockPick(session,pick.trim()));}}>
            <label htmlFor="mock-player">Player ID</label>{" "}
            <input id="mock-player" value={pick} onChange={event=>setPick(event.target.value)} required/>
            {" "}<button className="primary-button" type="submit">Record pick</button>
          </form>
        </>}
        <button type="button" disabled={!ledger.length} onClick={()=>commit(()=>undoMockPick(session))}>Undo last pick</button>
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
      <section className="scenario-analysis" aria-label="Available players">
        <h2>Available players</h2>
        {available.length?<ul>{available.map(player=><li key={player.id}>
          {current?<button type="button" onClick={()=>setPick(player.id)}>{player.name} ({player.id})</button>:
            `${player.name} (${player.id})`}
        </li>)}</ul>:<p>No players remain.</p>}
      </section>
    </>}
    {error && <p role="alert">{error}</p>}
    {(session || (initial.error && error)) && (resetPending ?
      <div><p>Remove the saved mock draft from this browser?</p>
        <button type="button" onClick={reset}>Remove saved mock draft</button>
        <button type="button" onClick={()=>setResetPending(false)}>Keep saved mock draft</button>
      </div> : <button type="button" onClick={()=>setResetPending(true)}>Start over</button>)}
  </section>;
}
