import {validateHandoffInputs,type HandoffInputs} from "./draftHandoff";
import {validatePreseasonDatasets,type PreseasonDataset} from "./draftEvidence";
import {livePicks,rosterFits,validateDraftRules,type DraftRules} from "./draftRules";
import {validateDraftNotes,validateDraftResearch,type DraftNotes,type DraftResearch} from "./draftResearch";
type Entry = {id:string;name:string};
export type DraftConfig = {teams:Entry[];players:Entry[];pickOrder:string[];rules?:DraftRules};
export type DraftSession = {version:1;config:DraftConfig;picks:string[];shortlist:string[];research?:DraftResearch;researchNotes?:DraftNotes;preseasonDatasets?:PreseasonDataset[];ruleRevisions?:DraftRules[];handoffInputs?:HandoffInputs};

function record(value:unknown):Record<string,unknown> {
  if (!value || typeof value!=="object" || Array.isArray(value)) throw new Error("Expected an object.");
  return value as Record<string,unknown>;
}

function id(value:unknown):string {
  if (typeof value!=="string" || !/^[A-Za-z0-9_\-]{1,64}$/.test(value)) throw new Error("IDs must contain 1 to 64 letters, digits, underscores or hyphens.");
  return value;
}

function entries(value:unknown,label:string,limit:number):Entry[] {
  if (!Array.isArray(value) || value.length<1 || value.length>limit) throw new Error(`Supply 1 to ${limit} ${label}.`);
  const rows=value.map(item=>{
    const row=record(item);
    if (typeof row.name!=="string" || !row.name.trim() || row.name.length>100) throw new Error(`Supply a name for each of the ${label}.`);
    return {id:id(row.id),name:row.name.trim()};
  });
  if (new Set(rows.map(row=>row.id)).size!==rows.length) throw new Error(`Duplicate identifiers in ${label}.`);
  return rows;
}

export function configureMockDraft(value:unknown):DraftSession {
  const row=record(value),teams=entries(row.teams,"teams",32),players=entries(row.players,"players",1000);
  if (Object.prototype.hasOwnProperty.call(row,"rules")) {
    const rules=validateDraftRules(row.rules,{teams,players});
    const pickOrder=livePicks(rules).map(p=>p.ownerTeamId);
    if(row.pickOrder!==undefined&&JSON.stringify(row.pickOrder)!==JSON.stringify(pickOrder))throw new Error("Pick order conflicts with versioned rules.");
    return {version:1,config:{teams,players,pickOrder,rules},picks:[],shortlist:[]};
  }
  if (!Array.isArray(row.pickOrder) || !row.pickOrder.length || row.pickOrder.length>players.length)
    throw new Error("Supply a pick sequence with at least one pick and enough players to complete it.");
  const pickOrder=row.pickOrder.map(id),teamIds=new Set(teams.map(team=>team.id));
  if (pickOrder.some(team=>!teamIds.has(team))) throw new Error("The pick sequence names an unknown team.");
  return {version:1,config:{teams,players,pickOrder},picks:[],shortlist:[]};
}

export function makeMockPick(session:DraftSession,playerId:string):DraftSession {
  if (session.picks.length>=session.config.pickOrder.length) throw new Error("The mock draft is complete.");
  if (!session.config.players.some(player=>player.id===playerId)) throw new Error("That player is outside the configured pool.");
  if (draftedPlayers(session).includes(playerId)) throw new Error("That player has already been drafted.");
  if(session.config.rules&&!rosterFits(session.config.rules,[...teamRoster(session,session.config.pickOrder[session.picks.length]),playerId]))
    throw new Error("Selected player cannot fit the team's legal roster slots.");
  return {...session,picks:[...session.picks,playerId]};
}

export function undoMockPick(session:DraftSession):DraftSession {
  return {...session,picks:session.picks.slice(0,-1)};
}

export function setMockShortlist(session:DraftSession, value:unknown):DraftSession {
  if (!Array.isArray(value) || value.length>session.config.players.length)
    throw new Error("Invalid mock draft shortlist.");
  const shortlist=value.map(id);
  const pool=new Set(session.config.players.map(player=>player.id));
  if (new Set(shortlist).size!==shortlist.length || shortlist.some(playerId=>!pool.has(playerId)))
    throw new Error("The shortlist must contain distinct players from the configured pool.");
  return {...session,shortlist};
}

export function restoreMockDraft(value:unknown):DraftSession {
  const row=record(value);
  if (row.version!==1 || !Array.isArray(row.picks)) throw new Error("Unsupported saved mock draft.");
  const session=configureMockDraft(row.config);
  if(row.picks.length>session.config.pickOrder.length) throw new Error("Saved mock draft has too many picks.");
  const replayed=row.picks.reduce<DraftSession>((current,pick)=>makeMockPick(current,id(pick)),session);
  const restored=Object.prototype.hasOwnProperty.call(row,"shortlist")?setMockShortlist(replayed,row.shortlist):replayed;
  if (Object.prototype.hasOwnProperty.call(row,"research")) restored.research=validateDraftResearch(row.research,restored.config.players);
  if (Object.prototype.hasOwnProperty.call(row,"researchNotes")) restored.researchNotes=validateDraftNotes(row.researchNotes,restored.config.players);
  if(Object.prototype.hasOwnProperty.call(row,"preseasonDatasets")) restored.preseasonDatasets=validatePreseasonDatasets(row.preseasonDatasets,restored.config);
  if(Object.prototype.hasOwnProperty.call(row,"ruleRevisions")){
    if(!restored.config.rules||!Array.isArray(row.ruleRevisions)||row.ruleRevisions.length>10)throw new Error("Invalid retained rules revisions.");
    const current=restored.config.rules;
    const history=row.ruleRevisions.map(item=>validateDraftRules(item,restored.config));
    for(const [index,prior] of history.entries()){
      const next=history[index+1]??current;
      if(prior.leagueId!==current.leagueId||prior.season!==current.season||next.previousRevision!==prior.revision)throw new Error("Broken retained rules revision lineage.");
    }
    restored.ruleRevisions=history;
  }
  if(Object.prototype.hasOwnProperty.call(row,"handoffInputs"))restored.handoffInputs=validateHandoffInputs(row.handoffInputs);
  return restored;
}

export function draftedPlayers(session:DraftSession) {
  return [...(session.config.rules?.keepers.map(k=>k.playerId)??[]),...session.picks];
}
export function teamRoster(session:DraftSession,teamId:string) {
  return [...(session.config.rules?.keepers.filter(k=>k.teamId===teamId).map(k=>k.playerId)??[]),
    ...session.picks.filter((_,i)=>session.config.pickOrder[i]===teamId)];
}
export function mockLedger({config,picks}:DraftSession) {
  const live=config.rules?livePicks(config.rules):null;
  const ordinals=new Map(config.rules?.picks.map((p,i)=>[p.id,i+1]));
  return picks.map((playerId,index)=>({pick:live?ordinals.get(live[index].id)!:index+1,teamId:config.pickOrder[index],playerId,
    ...(live?{pickId:live[index].id}:{})}));
}

export function reviseDraftRules(session:DraftSession,value:unknown):DraftSession {
  const previous=session.config.rules;
  if(!previous)throw new Error("Start a versioned rules session before revising rules.");
  const rules=validateDraftRules(value,session.config);
  if(rules.leagueId!==previous.leagueId||rules.season!==previous.season||rules.previousRevision!==previous.revision)
    throw new Error("Revision must supersede the same league, season and revision.");
  // Never reinterpret confirmed picks or keeper assignments.
  const oldPrefix=livePicks(previous).slice(0,session.picks.length);
  const newPrefix=livePicks(rules).slice(0,session.picks.length);
  if(JSON.stringify(previous.picks.map(p=>[p.id,p.originalTeamId]))!==JSON.stringify(rules.picks.map(p=>[p.id,p.originalTeamId]))||
    JSON.stringify(oldPrefix)!==JSON.stringify(newPrefix)||
    JSON.stringify(previous.keepers)!==JSON.stringify(rules.keepers))throw new Error("Revision changes recorded pick or keeper identity.");
  const next={...session,ruleRevisions:[...(session.ruleRevisions??[]),previous],config:{...session.config,rules,pickOrder:livePicks(rules).map(p=>p.ownerTeamId)}};
  return restoreMockDraft(next);
}
