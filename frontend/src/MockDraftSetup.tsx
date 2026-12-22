import {useState} from "react";
import {configureMockDraft,type DraftSession} from "./lib/mockDraft";

const sampleTeams="north, North\nsouth, South";
const samplePlayers="p1, Player One\np2, Player Two\np3, Player Three\np4, Player Four";
const sampleOrder=["north","south","south","north"];
const lines=(text:string)=>text.split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
function entries(text:string) {
  return lines(text).map(line=>{
    const separator=line.indexOf(",");
    return separator<0?{id:line,name:""}:{id:line.slice(0,separator).trim(),name:line.slice(separator+1).trim()};
  });
}

export function MockDraftSetup({start}:{start:(parse:()=>DraftSession)=>void}) {
  const [teams,setTeams]=useState("");
  const [players,setPlayers]=useState("");
  const [order,setOrder]=useState("");
  const [teamToAdd,setTeamToAdd]=useState("");
  const [configuration,setConfiguration]=useState("");
  const teamChoices=entries(teams).filter(team=>team.id && team.name);
  const pickOrder=lines(order);
  const names=new Map(teamChoices.map(team=>[team.id,team.name]));
  const selectedTeam=names.has(teamToAdd)?teamToAdd:"";
  function sample() {
    setTeams(sampleTeams);setPlayers(samplePlayers);setOrder(sampleOrder.join("\n"));setTeamToAdd("");
  }
  return <section className="scenario-analysis mock-draft-setup">
    <h2>Set up your mock draft</h2>
    <button type="button" onClick={sample}>Load sample configuration</button>
    <form onSubmit={event=>{
      event.preventDefault();start(()=>configureMockDraft({teams:entries(teams),players:entries(players),pickOrder}));
    }}>
      <div className="mock-draft-grid">
        <div>
          <label htmlFor="mock-teams">Teams</label>
          <p id="mock-teams-help">One team per line as ID, name.</p>
          <textarea id="mock-teams" aria-describedby="mock-teams-help" rows={6} maxLength={10000}
            value={teams} onChange={event=>setTeams(event.target.value)}/>
        </div>
        <div>
          <label htmlFor="mock-pool">Player pool</label>
          <p id="mock-pool-help">One player per line as ID, name.</p>
          <textarea id="mock-pool" aria-describedby="mock-pool-help" rows={6} maxLength={250000}
            value={players} onChange={event=>setPlayers(event.target.value)}/>
        </div>
      </div>
      <label htmlFor="mock-order">Pick order</label>
      <p id="mock-order-help">Enter one team ID per pick, from first to last, or append picks below.</p>
      <textarea id="mock-order" aria-describedby="mock-order-help" rows={5} maxLength={66000}
        value={order} onChange={event=>setOrder(event.target.value)}/>
      <p className="mock-draft-controls">
        <label htmlFor="mock-append-team">Team for next pick</label>
        <select id="mock-append-team" value={selectedTeam} onChange={event=>setTeamToAdd(event.target.value)}>
          <option value="">Choose a team</option>
          {[...names].map(([id,name])=><option key={id} value={id}>{name} ({id})</option>)}
        </select>
        <button type="button" disabled={!selectedTeam} onClick={()=>setOrder([...pickOrder,selectedTeam].join("\n"))}>Append pick</button>
      </p>
      {pickOrder.length>0 && <details><summary>Preview exact order ({pickOrder.length} picks)</summary>
        <ol>{pickOrder.map((id,index)=><li key={index}>{names.get(id)??`Unknown team ${id}`}</li>)}</ol>
      </details>}
      <p><button className="primary-button" type="submit">Start mock draft</button></p>
    </form>
    <details>
      <summary>Import explicit configuration JSON</summary>
      <form onSubmit={event=>{event.preventDefault();start(()=>configureMockDraft(JSON.parse(configuration)));}}>
        <label htmlFor="mock-config">Configuration JSON</label>
        <textarea id="mock-config" rows={8} maxLength={250000} value={configuration}
          onChange={event=>setConfiguration(event.target.value)}/>
        <button type="submit">Start from JSON</button>
      </form>
    </details>
  </section>;
}
