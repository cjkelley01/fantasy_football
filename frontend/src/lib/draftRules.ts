export type DraftPool = {teams:{id:string;name:string}[];players:{id:string;name:string}[]};
export type DraftSlot = {id:string;kind:"starter"|"bench"|"reserve";positions:string[];allowedPlayerIds:string[]|null};
export type DraftPick = {id:string;originalTeamId:string;ownerTeamId:string;keeperPlayerId:string|null};
export type DraftEvidence = {classification:"synthetic"|"historical"|"supplied"|"operator-attested";reference:string;sha256:string|null;reviewReference:string|null;asOfUtc:string};
export type DraftRules = {
  schemaVersion:1;leagueId:string;season:number;revision:number;previousRevision:number|null;
  scoring:string;rulesEvidence:DraftEvidence;pickEvidence:DraftEvidence;keeperEvidence:DraftEvidence;
  trades:"none"|"present";keeperStatus:"none"|"present";positionLimits:"none";
  slots:DraftSlot[];eligibility:{playerId:string;positions:string[]}[];
  picks:DraftPick[];keepers:{playerId:string;teamId:string;consumedPickId:string|null}[];
};

export function record(value:unknown):Record<string,unknown> {
  if (!value || typeof value!=="object" || Array.isArray(value)) throw new Error("Expected an object.");
  return value as Record<string,unknown>;
}
export function text(value:unknown,name:string,limit=160):string {
  if(typeof value!=="string"||!value.trim()||value.length>limit) throw new Error(`Supply valid ${name}.`);
  return value.trim();
}
export function identifier(value:unknown):string {
  if(typeof value!=="string"||!/^[A-Za-z0-9_-]{1,64}$/.test(value)) throw new Error("Invalid draft identity.");
  return value;
}
export function utc(value:unknown):string {
  const result=text(value,"UTC timestamp",30);
  if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3})?Z$/.test(result)||!Number.isFinite(Date.parse(result))||
    new Date(result).toISOString()!==(result.includes(".")?result:result.replace(/Z$/,".000Z"))) throw new Error("Invalid UTC timestamp.");
  return result;
}
export function unique<T>(rows:T[],key:(row:T)=>string,label:string):T[] {
  if(new Set(rows.map(key)).size!==rows.length) throw new Error(`Duplicate ${label}.`);
  return rows;
}
function array(value:unknown,limit:number,name:string):unknown[] {
  if(!Array.isArray(value)||value.length>limit) throw new Error(`Invalid ${name}.`);
  return value;
}
function codes(value:unknown):string[] {
  const result=unique(array(value,16,"position eligibility").map(item=>{
    const code=text(item,"position",12);
    if(!/^[A-Z0-9/]+$/.test(code)) throw new Error("Invalid position code.");
    return code;
  }),x=>x,"position");
  if(!result.length)throw new Error("Explicit position eligibility is required.");
  return result.sort();
}
export function evidence(value:unknown):DraftEvidence {
  const row=record(value),classification=row.classification;
  if(classification!=="synthetic"&&classification!=="historical"&&classification!=="supplied"&&classification!=="operator-attested")
    throw new Error("Supply an explicit evidence classification.");
  const sha=row.sha256===null?null:text(row.sha256,"evidence SHA-256",64);
  if(sha!==null&&!/^[a-f0-9]{64}$/.test(sha))throw new Error("Invalid evidence SHA-256.");
  const reviewReference=row.reviewReference===null?null:text(row.reviewReference,"review reference",240);
  if(classification==="operator-attested"&&(!sha||!reviewReference))throw new Error("Attested evidence requires digest and review reference.");
  return {classification,reference:text(row.reference,"source reference",240),sha256:sha,reviewReference,asOfUtc:utc(row.asOfUtc)};
}

export function fits(slot:DraftSlot,playerId:string,positions:readonly string[]) {
  return slot.positions.some(pos=>positions.includes(pos))&&(slot.allowedPlayerIds===null||slot.allowedPlayerIds.includes(playerId));
}

// Cardinality matching is sufficient for admission: every owned player must fit somewhere.
export function rosterFits(rules:DraftRules,playerIds:readonly string[],positions:ReadonlyMap<string,readonly string[]>=new Map(rules.eligibility.map(row=>[row.playerId,row.positions]))) {
  if(playerIds.length>rules.slots.length)return false;
  const owners=Array<string|undefined>(rules.slots.length).fill(undefined);
  function place(pid:string,seen:Set<number>):boolean {
    for(let i=0;i<rules.slots.length;i++){
      if(seen.has(i)||!fits(rules.slots[i],pid,positions.get(pid)??[]))continue;
      seen.add(i);
      if(owners[i]===undefined||place(owners[i]!,seen)){owners[i]=pid;return true;}
    }
    return false;
  }
  return playerIds.every(pid=>place(pid,new Set()));
}

export function validateDraftRules(value:unknown,pool:DraftPool):DraftRules {
  const row=record(value);
  if(row.schemaVersion!==1||typeof row.season!=="number"||!Number.isInteger(row.season)||row.season<2000||row.season>2100||
    typeof row.revision!=="number"||!Number.isSafeInteger(row.revision)||row.revision<1||
    row.previousRevision!==(row.revision===1?null:row.revision-1))throw new Error("Invalid draft rules version, season or revision.");
  if(row.positionLimits!=="none")throw new Error("Position limits must be explicitly absent; additional limits are unsupported.");
  if(row.trades!=="none"&&row.trades!=="present")throw new Error("Pick transfers must be explicitly absent or present; unknown cannot activate rules.");
  if(row.keeperStatus!=="none"&&row.keeperStatus!=="present")throw new Error("Keepers must be explicitly absent or present; unknown cannot activate rules.");
  const teams=new Set(pool.teams.map(x=>x.id)),players=new Set(pool.players.map(x=>x.id));
  const team=(v:unknown)=>{const id=identifier(v);if(!teams.has(id))throw new Error("Unknown draft team.");return id;};
  const player=(v:unknown)=>{const id=identifier(v);if(!players.has(id))throw new Error("Unknown draft player.");return id;};
  const slots=unique(array(row.slots,32,"roster slots").map((value):DraftSlot=>{
    const slot=record(value),kind=slot.kind;
    if(kind!=="starter"&&kind!=="bench"&&kind!=="reserve")throw new Error("Unknown roster slot kind.");
    const allowedPlayerIds=slot.allowedPlayerIds===null?null:unique(array(slot.allowedPlayerIds,1000,"slot player eligibility").map(player),x=>x,"slot eligible player");
    if(kind==="reserve"&&allowedPlayerIds===null)throw new Error("Reserve requires explicit player eligibility.");
    return {id:identifier(slot.id),kind,positions:codes(slot.positions),allowedPlayerIds};
  }),x=>x.id,"roster slot");
  if(!slots.some(slot=>slot.kind==="starter"))throw new Error("At least one starting slot is required.");
  const eligibility=unique(array(row.eligibility,pool.players.length,"player eligibility").map(value=>{
    const entry=record(value);return {playerId:player(entry.playerId),positions:codes(entry.positions)};
  }),x=>x.playerId,"player eligibility");
  if(eligibility.length!==pool.players.length)throw new Error("Every configured player needs explicit eligibility.");
  const picks=unique(array(row.picks,1000,"pick sequence").map(value=>{
    const pick=record(value);
    return {id:identifier(pick.id),originalTeamId:team(pick.originalTeamId),ownerTeamId:team(pick.ownerTeamId),keeperPlayerId:pick.keeperPlayerId===null?null:player(pick.keeperPlayerId)};
  }),x=>x.id,"pick identity");
  if(!picks.length)throw new Error("Complete pick sequence is required.");
  if((row.trades==="present")!==picks.some(p=>p.originalTeamId!==p.ownerTeamId))throw new Error("Pick ownership conflicts with transfer disposition.");
  const keepers=unique(array(row.keepers,pool.players.length,"keepers").map(value=>{
    const keeper=record(value);
    return {playerId:player(keeper.playerId),teamId:team(keeper.teamId),consumedPickId:keeper.consumedPickId===null?null:identifier(keeper.consumedPickId)};
  }),x=>x.playerId,"keeper player");
  if((row.keeperStatus==="present")!==Boolean(keepers.length))throw new Error("Keeper disposition conflicts with assignments.");
  const pickById=new Map(picks.map(p=>[p.id,p]));
  for(const keeper of keepers){
    if(keeper.consumedPickId!==null){
      const pick=pickById.get(keeper.consumedPickId);
      if(!pick||pick.ownerTeamId!==keeper.teamId||pick.keeperPlayerId!==keeper.playerId)throw new Error("Keeper consumed pick conflicts with ownership or player.");
    }
  }
  for(const pick of picks)if(pick.keeperPlayerId!==null&&!keepers.some(k=>k.playerId===pick.keeperPlayerId&&k.consumedPickId===pick.id))throw new Error("Consumed pick lacks matching keeper.");
  const result:DraftRules={schemaVersion:1,leagueId:identifier(row.leagueId),season:row.season,revision:row.revision,previousRevision:row.previousRevision as number|null,
    scoring:text(row.scoring,"scoring identity"),rulesEvidence:evidence(row.rulesEvidence),pickEvidence:evidence(row.pickEvidence),keeperEvidence:evidence(row.keeperEvidence),
    trades:row.trades,keeperStatus:row.keeperStatus,positionLimits:row.positionLimits,slots,eligibility,picks,keepers};
  for(const id of teams){
    const owned=keepers.filter(k=>k.teamId===id).map(k=>k.playerId);
    if(!rosterFits(result,owned)||owned.length+picks.filter(p=>p.ownerTeamId===id&&p.keeperPlayerId===null).length!==slots.length)
      throw new Error("Pick allocation and keeper occupancy must fill each team's legal roster capacity.");
  }
  if(picks.filter(p=>p.keeperPlayerId===null).length+keepers.length>players.size)throw new Error("Insufficient configured player pool.");
  return result;
}

export function livePicks(rules:DraftRules){return rules.picks.filter(p=>p.keeperPlayerId===null);}
export function rulesLabel(rules:DraftRules) {
  return [rules.rulesEvidence,rules.pickEvidence,rules.keeperEvidence].every(e=>e.classification==="operator-attested")
    ?"Operator-attested configuration; external authority has not been authenticated by this browser."
    :"Supplied, rehearsal or historical configuration; not authoritative for the current CGL draft.";
}
