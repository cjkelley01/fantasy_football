export type ResearchPlayer = {playerId:string; position:string; points:number|null; rank:number|null};
export type DraftResearch = {
  source:string; season:number; scoring:string; horizon:"preseason-season-total";
  asOfUtc:string; players:ResearchPlayer[]; replacementRanks:Record<string,number>; replacementBasis:string|null;
};
export type DraftNotes = {playerId:string; note:string}[];

function object(value:unknown):Record<string,unknown> {
  if (!value || typeof value!=="object" || Array.isArray(value)) throw new Error("Expected a research object.");
  return value as Record<string,unknown>;
}
function label(value:unknown, name:string, limit=160):string {
  if (typeof value!=="string" || !value.trim() || value.length>limit) throw new Error(`Supply a valid ${name}.`);
  return value.trim();
}
function position(value:unknown):string {
  const result=label(value,"position",12);
  if (!/^[A-Z0-9/]+$/.test(result)) throw new Error("Use explicit position codes.");
  return result;
}
function positiveInteger(value:unknown, name:string):number {
  if (typeof value!=="number" || !Number.isSafeInteger(value) || value<1 || value>1000) throw new Error(`Invalid ${name}.`);
  return value;
}

export function validateDraftResearch(value:unknown, pool:readonly {id:string}[]):DraftResearch {
  const row=object(value);
  if (row.horizon!=="preseason-season-total") throw new Error("Supply the preseason season-total horizon.");
  if (typeof row.season!=="number" || !Number.isInteger(row.season) || row.season<2000 || row.season>2100)
    throw new Error("Supply an explicit research season.");
  const asOfUtc=label(row.asOfUtc,"UTC source timestamp",30);
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3})?Z$/.test(asOfUtc) || !Number.isFinite(Date.parse(asOfUtc)))
    throw new Error("Supply a UTC source timestamp.");
  if (new Date(asOfUtc).toISOString()!==(asOfUtc.includes(".")?asOfUtc:asOfUtc.replace(/Z$/,".000Z")))
    throw new Error("Supply a valid calendar timestamp.");
  if (!Array.isArray(row.players) || !row.players.length || row.players.length>pool.length)
    throw new Error("Supply research rows from the configured pool.");
  const known=new Set(pool.map(player=>player.id)), seen=new Set<string>();
  const players=row.players.map(item=>{
    const entry=object(item),playerId=label(entry.playerId,"player ID",64);
    if (!known.has(playerId) || seen.has(playerId)) throw new Error("Research contains an unknown or duplicate player ID.");
    seen.add(playerId);
    const points=entry.points;
    if (points!==null && (typeof points!=="number" || !Number.isFinite(points) || Math.abs(points)>1e6))
      throw new Error("Projection must be finite or explicitly null.");
    const rank=entry.rank===null?null:positiveInteger(entry.rank,"supplied rank");
    return {playerId,position:position(entry.position),points,rank};
  });
  const replacementRanks:Record<string,number>={};
  const positions=new Set(players.map(player=>player.position));
  for (const [key,value] of Object.entries(object(row.replacementRanks))) {
    if (!positions.has(key)) throw new Error("Replacement assumption has no matching position.");
    replacementRanks[key]=positiveInteger(value,"replacement rank");
  }
  const replacementBasis=Object.keys(replacementRanks).length?label(row.replacementBasis,"replacement roster assumptions",240):null;
  return {source:label(row.source,"source"),season:row.season,scoring:label(row.scoring,"scoring identity"),
    horizon:row.horizon,asOfUtc,players,replacementRanks,replacementBasis};
}

export function validateDraftNotes(value:unknown,pool:readonly {id:string}[]):DraftNotes {
  if (!Array.isArray(value) || value.length>pool.length) throw new Error("Invalid research notes.");
  const known=new Set(pool.map(player=>player.id)),seen=new Set<string>();
  return value.map(item=>{
    const row=object(item),playerId=label(row.playerId,"player ID",64);
    if (!known.has(playerId) || seen.has(playerId)) throw new Error("Notes contain an unknown or duplicate player ID.");
    seen.add(playerId);
    return {playerId,note:label(row.note,"note",240)};
  });
}

export function positionalReplacement(research:DraftResearch, position:string, poolSize:number) {
  const players=research.players.filter(player=>player.position===position);
  const rank=research.replacementRanks[position];
  // Missing position on any configured player prevents a complete positional denominator.
  if (research.players.length!==poolSize || !rank || players.some(player=>player.points===null)) return null;
  const scores=players.map(player=>player.points!).sort((a,b)=>b-a);
  return scores[rank-1]??null;
}
