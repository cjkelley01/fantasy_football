import {evidence,identifier,record,text,unique,type DraftEvidence,type DraftPool} from "./draftRules";

export type PreseasonDataset = {
  id:string;kind:"projection"|"ranking"|"adp"|"eligibility";season:number;scoring:string;horizon:string;
  population:string;format:string;evidence:DraftEvidence;rows:{playerId:string;value:number|null;positions:string[]|null}[];
};

export function validatePreseasonDatasets(value:unknown,pool:DraftPool):PreseasonDataset[] {
  if(!Array.isArray(value)||value.length>8)throw new Error("Supply at most eight preseason sources.");
  const known=new Set(pool.players.map(p=>p.id));
  return unique(value.map((entry):PreseasonDataset=>{
    const row=record(entry),kind=row.kind;
    if(kind!=="projection"&&kind!=="ranking"&&kind!=="adp"&&kind!=="eligibility")throw new Error("Unsupported preseason dataset kind.");
    if(typeof row.season!=="number"||!Number.isInteger(row.season)||row.season<2000||row.season>2100)throw new Error("Invalid preseason season.");
    const horizon=text(row.horizon,"horizon",60);
    const supported=kind==="projection"?"preseason-season-total":kind==="ranking"?"preseason-ranking":kind==="adp"?"preseason-draft-market":"preseason-eligibility";
    if(horizon!==supported)throw new Error("Unsupported forecast horizon for dataset kind.");
    if(!Array.isArray(row.rows)||!row.rows.length||row.rows.length>known.size)throw new Error("Invalid preseason source population.");
    const rows=unique(row.rows.map(item=>{
      const datum=record(item),playerId=identifier(datum.playerId),value=datum.value;
      if(!known.has(playerId))throw new Error("Unknown preseason player ID.");
      if(kind==="eligibility"){
        if(value!==null||!(datum.positions===null||Array.isArray(datum.positions)))throw new Error("Eligibility requires positions or null, without a numeric value.");
        const positions=datum.positions===null?null:unique(datum.positions.map(p=>{
          const code=text(p,"position",12);if(!/^[A-Z0-9/]+$/.test(code))throw new Error("Invalid position.");return code;
        }),p=>p,"position").sort();
        if(positions!==null&&(!positions.length||positions.length>16))throw new Error("Invalid position evidence.");
        return {playerId,value:null,positions};
      }
      if(datum.positions!==null)throw new Error("Numeric source rows must not supply eligibility.");
      if(value!==null&&(typeof value!=="number"||!Number.isFinite(value)||Math.abs(value)>1e6||
        (kind!=="projection"&&(value<=0||(kind==="ranking"&&!Number.isSafeInteger(value))))))throw new Error("Invalid numeric preseason evidence.");
      return {playerId,value,positions:null};
    }),x=>x.playerId,"source player");
    return {id:identifier(row.id),kind,season:row.season,scoring:text(row.scoring,"scoring identity"),horizon,
      population:text(row.population,"population",240),format:text(row.format,"format or ranking scope",240),evidence:evidence(row.evidence),rows};
  }),x=>x.id,"dataset identity");
}
