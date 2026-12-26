import {validateDraftNotes,validateDraftResearch,type DraftNotes,type DraftResearch} from "./draftResearch";
type Entry = {id:string;name:string};
export type DraftConfig = {teams:Entry[];players:Entry[];pickOrder:string[]};
export type DraftSession = {version:1;config:DraftConfig;picks:string[];shortlist:string[];research?:DraftResearch;researchNotes?:DraftNotes};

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
  if (!Array.isArray(row.pickOrder) || !row.pickOrder.length || row.pickOrder.length>players.length)
    throw new Error("Supply a pick sequence with at least one pick and enough players to complete it.");
  const pickOrder=row.pickOrder.map(id),teamIds=new Set(teams.map(team=>team.id));
  if (pickOrder.some(team=>!teamIds.has(team))) throw new Error("The pick sequence names an unknown team.");
  return {version:1,config:{teams,players,pickOrder},picks:[],shortlist:[]};
}

export function makeMockPick(session:DraftSession,playerId:string):DraftSession {
  if (session.picks.length>=session.config.pickOrder.length) throw new Error("The mock draft is complete.");
  if (!session.config.players.some(player=>player.id===playerId)) throw new Error("That player is outside the configured pool.");
  if (session.picks.includes(playerId)) throw new Error("That player has already been drafted.");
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
  return restored;
}

export function mockLedger({config,picks}:DraftSession) {
  return picks.map((playerId,index)=>({pick:index+1,teamId:config.pickOrder[index],playerId}));
}
