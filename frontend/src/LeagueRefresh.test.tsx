import {fireEvent,render,screen,waitFor} from "@testing-library/react";
import {LeagueRefresh} from "./LeagueRefresh";
import {api} from "./lib/api";
import {snapshot} from "./test/fixtures";
import type {SnapshotRefreshRecord} from "./types/api";

const profile={profile_id:"configured_local_league" as const,league_id:42,season:2026,credential_mode:"public" as const,manual_rule_configuration_available:false,automatic_refresh_enabled:true};
afterEach(()=>vi.restoreAllMocks());
test("startup refresh requires persistent profile opt-in",async()=>{
 const discover=vi.spyOn(api,"refreshProfile").mockResolvedValue({...profile,automatic_refresh_enabled:false});
 vi.spyOn(api,"currentRefresh").mockResolvedValue(null);
 const submit=vi.spyOn(api,"submitRefresh");
 render(<LeagueRefresh open={false} automaticStart onClose={()=>{}} onPublished={()=>{}}/>);
 await waitFor(()=>expect(discover).toHaveBeenCalledOnce());
 await new Promise(resolve=>setTimeout(resolve,0));
 expect(submit).not.toHaveBeenCalled();
});
test("authorized startup sends no week override and submits once across view changes",async()=>{
 vi.spyOn(api,"refreshProfile").mockResolvedValue(profile);
 vi.spyOn(api,"currentRefresh").mockResolvedValue(null);
 const submit=vi.spyOn(api,"submitRefresh").mockResolvedValue({api_schema_version:"1.0",refresh_id:"auto",status:"queued",created_at_utc:"2026-11-20T12:00:00Z"});
 vi.spyOn(api,"refresh").mockImplementation(()=>new Promise(()=>{}));
 const props={automaticStart:true,onClose:()=>{},onPublished:()=>{}};
 const {rerender}=render(<LeagueRefresh {...props} open={false}/>);
 await waitFor(()=>expect(submit).toHaveBeenCalledOnce());
 expect(submit.mock.calls[0][0]).toMatchObject({startup_refresh:true,first_simulation_week:null});
 rerender(<LeagueRefresh {...props} open/>);
 await new Promise(resolve=>setTimeout(resolve,0));
 expect(submit).toHaveBeenCalledOnce();
});

test.each(["completed", "failed"] as const)("reopening with startup observation discovers a newer refresh that ends %s",async(status)=>{
 vi.spyOn(api,"refreshProfile").mockResolvedValue(profile);
 const original:SnapshotRefreshRecord={
  api_schema_version:"1.0",refresh_id:"original",league_id:42,season:2026,status:"running",
  stage:"retrieving_and_validating",created_at_utc:"2026-11-20T12:00:00Z",started_at_utc:null,
  finished_at_utc:null,first_simulation_week:null,snapshot_id:null,publication_committed:false,error_code:null,error_message:null,
 };
 const newer={...original,refresh_id:"newer",created_at_utc:"2026-11-20T12:05:00Z"};
 const finished={...newer,status,stage:status,publication_committed:status==="completed",
  snapshot_id:status==="completed"?snapshot.snapshot_id:null,error_message:status==="failed"?"New refresh failed.":null};
 const previous={...original,status:"failed",stage:"failed",error_message:"Original refresh failed."} as const;
 const discover=vi.spyOn(api,"currentRefresh").mockResolvedValue(original);
 const submit=vi.spyOn(api,"submitRefresh");
 const cancel=vi.spyOn(api,"cancelRefresh");
 const poll=vi.spyOn(api,"refresh").mockImplementation(async id=>id===original.refresh_id?previous:finished);
 vi.spyOn(api,"refreshResult").mockResolvedValue({api_schema_version:"1.0",refresh:finished,snapshot,
  unresolved_capabilities:[],validation_findings:[]});
 const onPublished=vi.fn();
 const props={automaticStart:true,onClose:()=>{},onPublished};
 const {rerender}=render(<LeagueRefresh {...props} open/>);
 await screen.findByText("Original refresh failed.");
 rerender(<LeagueRefresh {...props} open={false}/>);
 discover.mockResolvedValue(newer);
 rerender(<LeagueRefresh {...props} open/>);
 await waitFor(()=>expect(poll).toHaveBeenCalledWith(newer.refresh_id,expect.any(AbortSignal)));
 if(status==="completed"){
  await waitFor(()=>expect(onPublished).toHaveBeenCalledWith(expect.objectContaining({refresh:finished})));
 }else{
  expect(await screen.findByText("New refresh failed.")).toBeInTheDocument();
  expect(onPublished).not.toHaveBeenCalled();
 }
 expect(screen.queryByText("Original refresh failed.")).not.toBeInTheDocument();
 expect(submit).not.toHaveBeenCalled();
 expect(cancel).not.toHaveBeenCalled();
});

test("a completed refresh cannot select a different snapshot from the same league",async()=>{
 const active:SnapshotRefreshRecord={
  api_schema_version:"1.0",refresh_id:"refresh-identity",league_id:snapshot.league_id,season:snapshot.season,
  status:"running",stage:"retrieving_and_validating",created_at_utc:"2026-11-20T12:00:00Z",
  first_simulation_week:null,started_at_utc:null,finished_at_utc:null,snapshot_id:null,
  publication_committed:false,error_code:null,error_message:null,
 };
 const completed:SnapshotRefreshRecord={...active,status:"completed",stage:"completed",
  publication_committed:true,snapshot_id:snapshot.snapshot_id,finished_at_utc:"2026-11-20T12:01:00Z"};
 const otherSnapshot={...snapshot,snapshot_id:"different-publication"};
 const correct={api_schema_version:"1.0" as const,refresh:completed,snapshot,validation_findings:[],unresolved_capabilities:[]};
 vi.spyOn(api,"refreshProfile").mockResolvedValue(profile);
 vi.spyOn(api,"currentRefresh").mockResolvedValue(active);
 vi.spyOn(api,"refresh").mockResolvedValue(completed);
 const retrieve=vi.spyOn(api,"refreshResult").mockResolvedValueOnce({
  ...correct,refresh:{...completed,snapshot_id:otherSnapshot.snapshot_id},snapshot:otherSnapshot,
 }).mockResolvedValue(correct);
 const submit=vi.spyOn(api,"submitRefresh");
 const onPublished=vi.fn();
 render(<LeagueRefresh open onClose={()=>{}} onPublished={onPublished}/>);
 expect(await screen.findByRole("alert")).toHaveTextContent("The published snapshot does not match this ESPN refresh.");
 expect(onPublished).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Retry refresh status"}));
 await waitFor(()=>expect(onPublished).toHaveBeenCalledWith(correct));
 expect(retrieve).toHaveBeenCalledTimes(2);
 expect(onPublished).toHaveBeenCalledTimes(1);
 expect(submit).not.toHaveBeenCalled();
});
test("a reused completed startup acknowledgement is verified against its status before opening the result",async()=>{
 const completed:SnapshotRefreshRecord={
  api_schema_version:"1.0",refresh_id:"reused",league_id:profile.league_id,season:profile.season,
  status:"completed",stage:"completed",created_at_utc:"2026-11-20T12:00:00Z",first_simulation_week:null,
  started_at_utc:null,finished_at_utc:"2026-11-20T12:01:00Z",
  snapshot_id:snapshot.snapshot_id,publication_committed:true,error_code:null,error_message:null,
 };
 vi.spyOn(api,"refreshProfile").mockResolvedValue(profile);
 vi.spyOn(api,"currentRefresh").mockResolvedValue(null);
 const submit=vi.spyOn(api,"submitRefresh").mockResolvedValue({
  api_schema_version:"1.0",refresh_id:completed.refresh_id,status:"completed",created_at_utc:completed.created_at_utc,
 });
 const poll=vi.spyOn(api,"refresh").mockResolvedValue(completed);
 const result={api_schema_version:"1.0" as const,refresh:completed,snapshot,validation_findings:[],unresolved_capabilities:[]};
 const retrieve=vi.spyOn(api,"refreshResult").mockResolvedValue(result);
 const onPublished=vi.fn();
 render(<LeagueRefresh open={false} automaticStart onClose={()=>{}} onPublished={onPublished}/>);
 await waitFor(()=>expect(onPublished).toHaveBeenCalledWith(result));
 expect(submit).toHaveBeenCalledTimes(1);
 expect(poll).toHaveBeenCalledWith(completed.refresh_id,expect.any(AbortSignal));
 expect(poll.mock.invocationCallOrder[0]).toBeLessThan(retrieve.mock.invocationCallOrder[0]);
});
