import {render,screen,within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {MockDraftWorkspace} from "./MockDraftWorkspace";
import {configureMockDraft,makeMockPick,mockLedger,restoreMockDraft,undoMockPick} from "./lib/mockDraft";

beforeEach(()=>localStorage.clear());

const config={teams:[{id:"a",name:"Alpha"},{id:"b",name:"Beta"}],
  players:[{id:"x",name:"One"},{id:"y",name:"Two"}],pickOrder:["b","a"]};

test("validates explicit configuration and never assigns unknown picks",()=>{
  expect(()=>configureMockDraft({...config,pickOrder:["a","unknown"]})).toThrow("unknown team");
  expect(()=>configureMockDraft({...config,players:[config.players[0],config.players[0]]})).toThrow("Duplicate");
  expect(()=>makeMockPick(configureMockDraft(config),"unknown")).toThrow("outside");
});

test("reconstructs the ordered ledger exactly and refuses corrupted history",()=>{
  const first=makeMockPick(configureMockDraft(config),"x");
  expect(()=>makeMockPick(first,"x")).toThrow("already been drafted");
  expect(()=>restoreMockDraft({...first,picks:["x","x"]})).toThrow("already been drafted");
  const complete=makeMockPick(restoreMockDraft(JSON.parse(JSON.stringify(first))),"y");
  expect(mockLedger(complete)).toEqual([
    {pick:1,teamId:"b",playerId:"x"},{pick:2,teamId:"a",playerId:"y"},
  ]);
  expect(()=>makeMockPick(complete,"x")).toThrow("complete");
  expect(undoMockPick(complete)).toEqual(first);
});

test("configures, recovers and undoes a draft without network calls",async()=>{
  const user=userEvent.setup(),fetch=vi.spyOn(globalThis,"fetch");
  const view=render(<MockDraftWorkspace/>);
  await user.click(screen.getByRole("button",{name:"Load sample configuration"}));
  await user.click(screen.getByRole("button",{name:"Start mock draft"}));
  await user.click(screen.getByRole("button",{name:"Player One (p1)"}));
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  const field=screen.getByLabelText("Player ID");
  await user.type(field,"p1");
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  expect(screen.getByRole("alert")).toHaveTextContent("already been drafted");
  view.unmount();
  render(<MockDraftWorkspace/>);
  const ledger=within(screen.getByRole("region",{name:"Pick ledger"}));
  expect(ledger.getByText(/North .* Player One/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Undo last pick"}));
  expect(ledger.getByText("No picks recorded.")).toBeVisible();
  expect(screen.getByRole("button",{name:"Player One (p1)"})).toBeVisible();
  expect(fetch).not.toHaveBeenCalled();
});

test("reports corrupt recovery without overwriting its stored bytes",()=>{
  const key="fantasyos-offline-mock-draft-v1";
  localStorage.setItem(key,"{");
  render(<MockDraftWorkspace/>);
  expect(screen.getByRole("alert")).toHaveTextContent("Saved mock draft unavailable");
  expect(localStorage.getItem(key)).toBe("{");
});

test("guided setup keeps the supplied pick order and filters only the available pool",async()=>{
  const user=userEvent.setup();
  render(<MockDraftWorkspace/>);
  await user.click(screen.getByRole("button",{name:"Load sample configuration"}));
  const order=screen.getByLabelText("Pick order");
  await user.clear(order);
  await user.type(order,"unknown");
  await user.click(screen.getByRole("button",{name:"Start mock draft"}));
  expect(screen.getByRole("alert")).toHaveTextContent("unknown team");
  await user.clear(order);
  await user.selectOptions(screen.getByLabelText("Team for next pick"),"south");
  await user.click(screen.getByRole("button",{name:"Append pick"}));
  await user.selectOptions(screen.getByLabelText("Team for next pick"),"north");
  await user.click(screen.getByRole("button",{name:"Append pick"}));
  await user.click(screen.getByRole("button",{name:"Start mock draft"}));
  expect(screen.getByRole("heading",{name:"Pick 1 for South"})).toBeVisible();
  const pool=within(screen.getByRole("region",{name:"Available players"}));
  await user.type(pool.getByRole("searchbox"),"player two");
  expect(pool.queryByRole("button",{name:"Player One (p1)"})).not.toBeInTheDocument();
  await user.click(pool.getByRole("button",{name:"Player Two (p2)"}));
  expect(screen.getByText(/Selected: Player Two/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  expect(screen.getByRole("heading",{name:"Pick 2 for North"})).toBeVisible();
  expect(pool.getByText("No players match this search.")).toBeVisible();
  const ledger=within(screen.getByRole("region",{name:"Pick ledger"}));
  expect(ledger.getByText(/South .* Player Two/)).toBeVisible();
});

test("exports a confirmed ledger and only restores a validated, explicitly confirmed preview",async()=>{
  const user=userEvent.setup();
  const key="fantasyos-offline-mock-draft-v1";
  const original=makeMockPick(configureMockDraft(config),"x");
  localStorage.setItem(key,JSON.stringify(original));
  const view=render(<MockDraftWorkspace/>);
  await user.click(screen.getByText("Back up or restore a mock session"));
  const href=screen.getByRole("link",{name:"Download mock session"}).getAttribute("href")!;
  expect(restoreMockDraft(JSON.parse(decodeURIComponent(href.split(",")[1])))).toEqual(original);
  const input=screen.getByLabelText("Saved mock session JSON");
  await user.type(input,"invalid");
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(screen.getByRole("alert")).toBeVisible();
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(original));

  const replacement={...makeMockPick(configureMockDraft(config),"y"),shortlist:["x"]};
  await user.clear(input);
  await user.click(input);
  await user.paste(JSON.stringify(replacement));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(screen.getByRole("region",{name:"Session restore preview"})).toBeVisible();
  expect(screen.getByText(/saved preparation .*shortlist order or membership/)).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Cancel restore"}));
  expect(screen.queryByText(/saved preparation/)).toBeNull();
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(original));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(original));
  await user.click(screen.getByRole("button",{name:"Restore previewed session"}));
  expect(screen.getByRole("status")).toHaveTextContent("Mock session restored.");
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(replacement));
  view.unmount();
  render(<MockDraftWorkspace/>);
  const ledger=within(screen.getByRole("region",{name:"Pick ledger"}));
  expect(ledger.getByText(/Beta .* Two/)).toBeVisible();
});

test("preserves manager shortlist order across reload, picks, undo and backup restore",async()=>{
  const user=userEvent.setup(),fetch=vi.spyOn(globalThis,"fetch");
  const view=render(<MockDraftWorkspace/>);
  await user.click(screen.getByRole("button",{name:"Load sample configuration"}));
  await user.click(screen.getByRole("button",{name:"Start mock draft"}));
  await user.click(screen.getByRole("button",{name:"Pin Player One (p1) to shortlist"}));
  await user.click(screen.getByRole("button",{name:"Pin Player Two (p2) to shortlist"}));
  await user.click(screen.getByRole("button",{name:"Pin Player Three (p3) to shortlist"}));
  await user.click(screen.getByRole("button",{name:"Move Player Two (p2) up"}));
  await user.click(screen.getByRole("button",{name:"Remove Player Three (p3) from shortlist"}));
  view.unmount();
  render(<MockDraftWorkspace/>);
  const shortlist=within(screen.getByRole("region",{name:"Shortlist"}));
  expect(shortlist.getAllByRole("listitem").map(row=>row.querySelector("strong")?.textContent))
    .toEqual(["Player Two (p2)","Player One (p1)"]);
  const ledger=within(screen.getByRole("region",{name:"Pick ledger"}));
  await user.click(shortlist.getByRole("button",{name:"Stage Player Two (p2)"}));
  expect(ledger.getByText("No picks recorded.")).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  expect(shortlist.getByRole("button",{name:"Stage Player Two (p2)"})).toBeDisabled();
  expect(shortlist.getByText("Drafted",{exact:true})).toBeVisible();
  await user.click(screen.getByRole("button",{name:"Undo last pick"}));
  expect(shortlist.getByRole("button",{name:"Stage Player Two (p2)"})).toBeEnabled();
  await user.click(shortlist.getByRole("button",{name:"Stage Player One (p1)"}));
  await user.click(screen.getByRole("button",{name:"Record pick"}));
  await user.click(screen.getByText("Back up or restore a mock session"));
  const href=screen.getByRole("link",{name:"Download mock session"}).getAttribute("href")!;
  const backup=JSON.parse(decodeURIComponent(href.split(",")[1]));
  expect(backup.shortlist).toEqual(["p2","p1"]);
  expect(backup.picks).toEqual(["p1"]);
  const key="fantasyos-offline-mock-draft-v1";
  const prior=localStorage.getItem(key);
  const input=screen.getByLabelText("Saved mock session JSON");
  await user.click(input);
  await user.paste(JSON.stringify({...backup,shortlist:["p1","p1"]}));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(screen.getByRole("alert")).toHaveTextContent("distinct players");
  expect(localStorage.getItem(key)).toBe(prior);
  await user.clear(input);
  await user.paste(JSON.stringify({...backup,picks:["p2"],shortlist:["p1","p2"]}));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(screen.getByText(/First ledger difference at pick 1/)).toBeVisible();
  expect(localStorage.getItem(key)).toBe(prior);
  await user.click(screen.getByRole("button",{name:"Restore previewed session"}));
  expect(shortlist.getAllByRole("listitem").map(row=>row.querySelector("strong")?.textContent))
    .toEqual(["Player One (p1)","Player Two (p2)"]);
  expect(shortlist.getByRole("button",{name:"Stage Player Two (p2)"})).toBeDisabled();
  expect(ledger.getByText(/North .* Player Two/)).toBeVisible();
  expect(fetch).not.toHaveBeenCalled();
});

test("restores old version-1 backups with an empty shortlist and rejects unknown targets",()=>{
  const configured=configureMockDraft(config);
  const legacy={version:1,config:configured.config,picks:["x"]};
  expect(restoreMockDraft(legacy)).toEqual(makeMockPick(configured,"x"));
  expect(()=>restoreMockDraft({...legacy,shortlist:["absent"]})).toThrow("configured pool");
  expect(()=>restoreMockDraft({...legacy,shortlist:null})).toThrow("Invalid mock draft shortlist");
});

test("disambiguates same-name shortlist entries and restore previews by player ID",async()=>{
  const user=userEvent.setup();
  const key="fantasyos-offline-mock-draft-v1";
  const configured=configureMockDraft({...config,players:[{id:"x",name:"Alex Smith"},{id:"y",name:"Alex Smith"}]});
  const saved={...configured,shortlist:["x","y"]};
  localStorage.setItem(key,JSON.stringify(saved));
  render(<MockDraftWorkspace/>);
  const shortlist=within(screen.getByRole("region",{name:"Shortlist"}));
  expect(shortlist.getByText("Alex Smith (x)",{exact:true})).toBeVisible();
  expect(shortlist.getByText("Alex Smith (y)",{exact:true})).toBeVisible();
  await user.click(shortlist.getByRole("button",{name:"Move Alex Smith (y) up"}));
  expect(JSON.parse(localStorage.getItem(key)!).shortlist).toEqual(["y","x"]);
  await user.click(shortlist.getByRole("button",{name:"Stage Alex Smith (x)"}));
  expect(screen.getByLabelText("Player ID")).toHaveValue("x");
  expect(JSON.parse(localStorage.getItem(key)!).picks).toEqual([]);
  await user.click(screen.getByText("Back up or restore a mock session"));
  await user.click(screen.getByLabelText("Saved mock session JSON"));
  await user.paste(JSON.stringify(saved));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(within(screen.getByRole("region",{name:"Session restore preview"}))
    .getByText("Shortlist: Alex Smith (x), Alex Smith (y).")).toBeVisible();
});


test("supplied research compares positions, pins a target and preserves notes without work",async()=>{
  const user=userEvent.setup(),fetch=vi.spyOn(globalThis,"fetch");
  const key="fantasyos-offline-mock-draft-v1";
  const session=configureMockDraft({...config,players:[...config.players,{id:"z",name:"Three"}]});
  localStorage.setItem(key,JSON.stringify(session));
  const view=render(<MockDraftWorkspace/>);
  const research=within(screen.getByRole("region",{name:"Draft research"}));
  expect(research.getByText("No preseason projection or ranking evidence supplied.")).toBeVisible();
  await user.click(research.getByText("Load preseason research"));
  await user.click(research.getByRole("button",{name:"Prepare research template"}));
  const template=JSON.parse((research.getByLabelText("Preseason research JSON") as HTMLTextAreaElement).value);
  expect(template.players).toEqual(session.config.players.map(player=>({playerId:player.id,position:"",points:null,rank:null})));
  expect(template.source).toBe("");
  await user.clear(research.getByLabelText("Preseason research JSON"));
  const supplied={source:"Test preseason table",season:2027,scoring:"Test PPR",horizon:"preseason-season-total",asOfUtc:"2027-06-01T12:00:00Z",
    players:[{playerId:"x",position:"RB",points:120,rank:1},{playerId:"y",position:"RB",points:100,rank:2},{playerId:"z",position:"WR",points:null,rank:null}],
    replacementRanks:{RB:2},replacementBasis:"Two RB places in this explicit pool"};
  await user.click(research.getByLabelText("Preseason research JSON"));
  await user.paste(JSON.stringify({...supplied,players:[...supplied.players,{playerId:"bad",position:"RB",points:1,rank:3}]}));
  await user.click(research.getByRole("button",{name:"Apply supplied research"}));
  expect(research.getByRole("alert")).toBeVisible();
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(session));
  await user.clear(research.getByLabelText("Preseason research JSON"));
  await user.paste(JSON.stringify(supplied));
  await user.click(research.getByRole("button",{name:"Apply supplied research"}));
  expect(research.getByText(/Test preseason table/)).toBeVisible();
  expect(research.getByText(/Replacement rank 2: 100 points/)).toBeVisible();
  await user.selectOptions(research.getByLabelText("Research position"),"RB");
  expect(research.queryByRole("rowheader",{name:"Three (z)"})).not.toBeInTheDocument();
  await user.click(research.getByRole("checkbox",{name:"Compare One (x)"}));
  await user.click(research.getByRole("checkbox",{name:"Compare Two (y)"}));
  expect(within(research.getByRole("region",{name:"Selected player comparison"})).getByText(/One .* Above replacement 20/)).toBeVisible();
  await user.click(research.getByRole("button",{name:"Pin research target One (x)"}));
  expect(within(screen.getByRole("region",{name:"Shortlist"})).getByText("One (x)")).toBeVisible();
  await user.click(research.getByRole("button",{name:"Edit note for One (x)"}));
  await user.type(research.getByLabelText("Manager note for One (x)"),"My target");
  await user.click(research.getByRole("button",{name:"Save note"}));
  expect(screen.getByText("No picks recorded.")).toBeVisible();
  view.unmount();
  render(<MockDraftWorkspace/>);
  expect(screen.getByText("My target")).toBeVisible();
  expect(JSON.parse(localStorage.getItem(key)!).picks).toEqual([]);
  await user.click(screen.getByText("Back up or restore a mock session"));
  const href=screen.getByRole("link",{name:"Download mock session"}).getAttribute("href")!;
  const backup=restoreMockDraft(JSON.parse(decodeURIComponent(href.split(",")[1])));
  expect(backup.research).toEqual(supplied);
  expect(backup.researchNotes).toEqual([{playerId:"x",note:"My target"}]);
  expect(backup.shortlist).toEqual(["x"]);
  expect(fetch).not.toHaveBeenCalled();
});

test("research restore rejects invalid identities or assumptions and withholds incomplete replacement",async()=>{
  const {validateDraftResearch,positionalReplacement}=await import("./lib/draftResearch");
  const metadata={source:"Source",season:2027,scoring:"PPR",horizon:"preseason-season-total",asOfUtc:"2027-06-01T00:00:00Z",
    replacementRanks:{RB:1},replacementBasis:"One RB place"};
  const partial={...metadata,players:[{playerId:"x",position:"RB",points:0,rank:null}]};
  const data=validateDraftResearch(partial,config.players);
  expect(data.players[0].points).toBe(0);
  expect(positionalReplacement(data,"RB",config.players.length)).toBeNull();
  expect(()=>validateDraftResearch({...partial,replacementBasis:null},config.players)).toThrow("roster assumptions");
  expect(()=>validateDraftResearch({...partial,asOfUtc:"2027-02-30T00:00:00Z"},config.players)).toThrow("calendar timestamp");
  expect(()=>restoreMockDraft({...configureMockDraft(config),research:{...partial,players:[{playerId:"invalid",position:"RB",points:0,rank:null}]}})).toThrow("unknown");
});
