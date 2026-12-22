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
  await user.click(screen.getByRole("button",{name:/Player One/}));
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
  expect(screen.getByRole("button",{name:/Player One/})).toBeVisible();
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
  expect(pool.queryByRole("button",{name:/Player One/})).not.toBeInTheDocument();
  await user.click(pool.getByRole("button",{name:/Player Two/}));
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

  const replacement=makeMockPick(configureMockDraft(config),"y");
  await user.clear(input);
  await user.click(input);
  await user.paste(JSON.stringify(replacement));
  await user.click(screen.getByRole("button",{name:"Preview session backup"}));
  expect(screen.getByRole("region",{name:"Session restore preview"})).toBeVisible();
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(original));
  await user.click(screen.getByRole("button",{name:"Restore previewed session"}));
  expect(screen.getByRole("status")).toHaveTextContent("Mock session restored.");
  expect(localStorage.getItem(key)).toEqual(JSON.stringify(replacement));
  view.unmount();
  render(<MockDraftWorkspace/>);
  const ledger=within(screen.getByRole("region",{name:"Pick ledger"}));
  expect(ledger.getByText(/Beta .* Two/)).toBeVisible();
});
