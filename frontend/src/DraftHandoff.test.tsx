/// <reference types="node" />
import {webcrypto} from "node:crypto";
import {act,fireEvent,render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {api} from "./lib/api";
import {configureMockDraft,makeMockPick,restoreMockDraft} from "./lib/mockDraft";
import {draftIdentity,reconcileDraft,type DraftRosterEvidence} from "./lib/draftHandoff";
import {MockDraftWorkspace} from "./MockDraftWorkspace";
import type {SnapshotSummary} from "./types/api";

beforeEach(()=>{localStorage.clear();vi.stubGlobal("crypto",webcrypto);});
afterEach(()=>vi.unstubAllGlobals());
const hash="a".repeat(64),score="sha256:"+hash;
const evidence={classification:"operator-attested",reference:"Synthetic fixture attestation",sha256:hash,reviewReference:"Synthetic review",asOfUtc:"2027-08-02T02:00:00Z"};
const config={teams:[{id:"a",name:"Alpha"},{id:"b",name:"Beta"}],players:[{id:"r1",name:"R1"},{id:"r2",name:"R2"}],
  rules:{schemaVersion:1,leagueId:"9",season:2027,revision:1,previousRevision:null,scoring:score,rulesEvidence:evidence,pickEvidence:evidence,keeperEvidence:evidence,trades:"present",keeperStatus:"present",positionLimits:"none",
    slots:[{id:"RB",kind:"starter",positions:["RB"],allowedPlayerIds:null}],eligibility:[{playerId:"r1",positions:["RB"]},{playerId:"r2",positions:["RB"]}],
    picks:[{id:"p1",originalTeamId:"b",ownerTeamId:"a",keeperPlayerId:"r1"},{id:"p2",originalTeamId:"a",ownerTeamId:"b",keeperPlayerId:null}],keepers:[{playerId:"r1",teamId:"a",consumedPickId:"p1"}]}};
const official:DraftRosterEvidence={evidence_version:"draft-roster-evidence-v1",snapshot_id:"saved",canonical_sha256:hash,league_id:9,season:2027,
 retrieval_started_at_utc:"2027-08-02T01:00:00Z",retrieval_finished_at_utc:"2027-08-02T01:10:00Z",latest_saved:true,scoring_identity:score,roster_source_ids:["initial","reconciliation"],
 teams:[1,2],players:[[101,[2]],[102,[2]]],slots:[[2,1,"starter"]],finite_position_limits:[],owners:[[101,1,2],[102,2,2]]};
async function fixture(){
 const session=makeMockPick(configureMockDraft(config),"r2");
 const inputs={draftSha256:await draftIdentity(session),snapshotId:"saved",canonicalSha256:hash,teams:[{draftId:"a",officialId:1},{draftId:"b",officialId:2}],
 players:[{draftId:"r1",officialId:101},{draftId:"r2",officialId:102}],slots:[{draftId:"RB",officialId:2}],
 temporal:{completedAtUtc:"2027-08-02T00:00:00Z",checkedThroughUtc:"2027-08-02T01:30:00Z",disposition:"no-intervening-transactions",evidence},preseasonSourceId:null};
 return {session,inputs};
}
test("complete keeper and traded-pick draft reconciles with exact receipt and recovers inputs",async()=>{
 const {session,inputs}=await fixture();
 const receipt=await reconcileDraft(session,official,inputs);
 expect(receipt.eligibleForIndependentAcceptance).toBe(true);
 expect(receipt.teams.every(t=>t.matched)).toBe(true);
 expect(receipt.preseasonStatus).toBe("unavailable");
 const preseason={id:"season",kind:"projection",season:2027,scoring:score,horizon:"preseason-season-total",population:"Synthetic",format:"season total",evidence,
   rows:[{playerId:"r1",value:0,positions:null},{playerId:"r2",value:100,positions:null}]} as const;
 const enriched=restoreMockDraft({...session,preseasonDatasets:[preseason]});
 expect((await reconcileDraft(enriched,official,{...inputs,preseasonSourceId:"season"})).preseasonStatus).toBe("compatible-season-total");
 expect((await reconcileDraft(session,{...official,slots:[[2,2,"starter"]]},inputs)).issues.join(" ")).toContain("slot kinds or capacities");
 const restored=restoreMockDraft(JSON.parse(JSON.stringify({...session,handoffInputs:inputs})));
 expect((await reconcileDraft(restored,official,restored.handoffInputs)).receiptSha256).toBe(receipt.receiptSha256);
});
test("ownership conflicts, stale, wrong season, incomplete draft and unresolved temporal lineage fail closed",async()=>{
 const {session,inputs}=await fixture();
 const conflict=await reconcileDraft(session,{...official,owners:[[101,2,2],[102,1,2]]},inputs);
 expect(conflict.teams[0].conflicts).toEqual(["r1"]);
 expect(conflict.eligibleForIndependentAcceptance).toBe(false);
 for(const [source,expected] of [
  [{...official,latest_saved:false},"superseded"],
  [{...official,season:2026},"season mismatch"],
  [{...official,scoring_identity:"different"},"Scoring identity"],
  [{...official,roster_source_ids:[]},"roster sources"],
  [{...official,finite_position_limits:[[2,1]]},"position limits"],
 ] as const)expect((await reconcileDraft(session,source as DraftRosterEvidence,inputs)).issues.join(" ")).toContain(expected);
 const incomplete=await reconcileDraft(configureMockDraft(config),official,inputs);
 expect(incomplete.issues.join(" ")).toContain("Draft is incomplete");
 expect(incomplete.issues.join(" ")).toContain("identity changed");
 const unknown=await reconcileDraft(session,official,{...inputs,temporal:{completedAtUtc:null,checkedThroughUtc:null,disposition:"unknown",evidence:null}});
 expect(unknown.teams.every(t=>t.matched)).toBe(true);
 expect(unknown.eligibleForIndependentAcceptance).toBe(false);
 expect((await reconcileDraft(session,official,{...inputs,players:inputs.players.slice(0,1)})).teams[1].unresolved).toEqual(["r2"]);
 expect((await reconcileDraft(session,official,{...inputs,temporal:{...inputs.temporal,checkedThroughUtc:"2027-08-02T01:01:00Z"}})).eligibleForIndependentAcceptance).toBe(false);
});
test("explicit saved handoff rechecks before navigation; passive reload submits nothing",async()=>{
 const {session,inputs}=await fixture();
 const user=userEvent.setup(),get=vi.spyOn(api,"draftRosterEvidence").mockResolvedValue(official),navigate=vi.fn();
 const snapshot={snapshot_id:"saved",canonical_sha256:hash,league_id:9,season:2027,retrieval_finished_at_utc:official.retrieval_finished_at_utc,players:[]} as unknown as SnapshotSummary;
 localStorage.setItem("fantasyos-offline-mock-draft-v1",JSON.stringify({...session,handoffInputs:inputs}));
 const view=render(<MockDraftWorkspace snapshot={snapshot} openHandoff={navigate}/>);
 const area=within(screen.getByRole("region",{name:"Draft-to-season handoff"}));
 expect(get).not.toHaveBeenCalled();
 await user.click(area.getByRole("button",{name:"Reconcile saved roster"}));
 await area.findByText("Eligible for independent handoff acceptance");
 expect(get).toHaveBeenCalledTimes(1);
 get.mockResolvedValueOnce({...official,latest_saved:false});
 await user.click(area.getByRole("button",{name:"Open saved season outlook"}));
 await area.findByText("Handoff unresolved");
 expect(navigate).not.toHaveBeenCalled();
 await user.click(area.getByRole("button",{name:"Reconcile saved roster"}));
 await area.findByText("Eligible for independent handoff acceptance");
 await user.click(area.getByRole("button",{name:"Open saved roster analysis"}));
 expect(navigate).toHaveBeenCalledWith("team");
 const count=get.mock.calls.length;
 view.unmount();render(<MockDraftWorkspace snapshot={snapshot} openHandoff={navigate}/>);
 expect(get).toHaveBeenCalledTimes(count);
 expect(JSON.parse(localStorage.getItem("fantasyos-offline-mock-draft-v1")!).picks).toEqual(["r2"]);
 get.mockRestore();
});


test("delayed reconciliation preserves newer session and explicit restore replaces draft inputs",async()=>{
 const {session,inputs}=await fixture();
 const storageKey="fantasyos-offline-mock-draft-v1";
 const user=userEvent.setup();
 let resolve!:(value:DraftRosterEvidence)=>void;
 const get=vi.spyOn(api,"draftRosterEvidence").mockImplementation(()=>new Promise(done=>{resolve=done;}));
 const snapshot={snapshot_id:"saved",canonical_sha256:hash,league_id:9,season:2027,retrieval_finished_at_utc:official.retrieval_finished_at_utc,players:[]} as unknown as SnapshotSummary;
 localStorage.setItem(storageKey,JSON.stringify({...session,shortlist:["r1"],handoffInputs:inputs}));
 render(<MockDraftWorkspace snapshot={snapshot}/>);
 const field=()=>screen.getByRole("textbox",{name:"Handoff evidence JSON"}) as HTMLTextAreaElement;
 await user.click(screen.getByRole("button",{name:"Reconcile saved roster"}));
 await user.click(screen.getByRole("button",{name:"Remove R1 (r1) from shortlist"}));
 await act(async()=>{resolve(official);});
 expect(JSON.parse(localStorage.getItem(storageKey)!).shortlist).toEqual([]);
 expect(screen.queryByRole("region",{name:"Roster reconciliation receipt"})).not.toBeInTheDocument();
 fireEvent.change(field(),{target:{value:"unsaved input"}});
 await user.click(screen.getByText("Back up or restore a mock session"));
 expect(field().value).toBe("unsaved input");
 const replacement={...inputs,preseasonSourceId:null,temporal:{completedAtUtc:null,checkedThroughUtc:null,disposition:"unknown",evidence:null}};
 fireEvent.change(screen.getByLabelText("Saved mock session JSON"),{target:{value:JSON.stringify({...session,handoffInputs:replacement})}});
 await user.click(screen.getByRole("button",{name:"Preview session backup"}));
 await user.click(screen.getByRole("button",{name:"Restore previewed session"}));
 expect(JSON.parse(field().value)).toEqual(replacement);
 expect(get).toHaveBeenCalledTimes(1);
 get.mockRestore();
});
