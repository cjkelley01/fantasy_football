import {useEffect,useLayoutEffect, useRef, useState} from "react";
import {ArrowLeftRight, Search} from "lucide-react";
import {SimulationCenter} from "./SimulationCenter";
import {AcquisitionWorkspace} from "./AcquisitionWorkspace";
import type {api} from "./lib/api";
import {TransactionPlan} from "./TransactionPlan";
import {OpportunityExplorer} from "./OpportunityExplorer";
import {TradeLab, type DiscoveryDraft} from "./TradeLab";
import type {BackgroundRunRecord, BackgroundManualScenarioResultSummary, SnapshotSummary, TransactionPlanAction} from "./types/api";

const EMPTY_PLAN:readonly TransactionPlanAction[]=[];

const snapshotTime = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeStyle: "short"});

export type TransactionsView = "overview" | "waivers" | "discover" | "evaluate" | "prior";

export function TransactionsWorkspace({snapshot, view, managerTeamId, runs, runListStatus, navigate, advancedInitially, loadRuns, openResult}: {
  snapshot: SnapshotSummary;
  view: TransactionsView;
  managerTeamId?: number;
  runs: readonly BackgroundRunRecord[];
  runListStatus: "loading" | "loaded" | "unavailable";
  navigate: (view: TransactionsView) => void;
  advancedInitially?: boolean;
  loadRuns: typeof api.runs;
  openResult: (run: BackgroundRunRecord) => void;
}) {
  const [tradeTeams, setTradeTeams] = useState<ReadonlyMap<string, readonly number[]>>(()=>new Map());
  const [snapshotFilter,setSnapshotFilter] = useState("all");
  const [onlyManagerAcquisitions, setOnlyManagerAcquisitions] = useState(false);
  const rememberTrade = ({run,result}: BackgroundManualScenarioResultSummary) =>
    setTradeTeams(current=>new Map(current).set(run.run_id,result.affected_team_ids));
  const [offer, setOffer] = useState<DiscoveryDraft>();
  const planScope=`${snapshot.snapshot_id}:${snapshot.canonical_sha256}:${managerTeamId??snapshot.teams[0]?.team_id}`;
  const planTeam=managerTeamId??snapshot.teams[0]?.team_id;
  const [draftPlan,setDraftPlan]=useState<{scope:string;actions:readonly TransactionPlanAction[]}>();
  const [planNotice,setPlanNotice]=useState<string>();
  const actions=draftPlan?.scope===planScope?draftPlan.actions:EMPTY_PLAN;
  const setActions=(next:readonly TransactionPlanAction[])=>{
    setDraftPlan({scope:planScope,actions:next});
    setPlanNotice(undefined);
  };
  const appendAction=(action:TransactionPlanAction,sourceTeam=planTeam)=>{
    if(sourceTeam!==planTeam){setPlanNotice("Select the same manager before adding this exchange to the plan.");return}
    if(actions.length>=3){setPlanNotice("The plan is full. Remove an action before adding another.");return}
    setActions([...actions,action]);
    navigate("evaluate");
  };
  const advanced = useRef<HTMLDetailsElement>(null);
  const reviewLink = useRef<HTMLButtonElement>(null);
  const discoveryTrigger = useRef<HTMLButtonElement>(null);
  const handoff = (draft: DiscoveryDraft, trigger: HTMLButtonElement) => {
    discoveryTrigger.current = trigger;
    setOffer(draft);
    navigate("evaluate");
  };
  useLayoutEffect(() => {
    if (view === "evaluate" && offer) reviewLink.current?.focus();
    if (view === "discover" && discoveryTrigger.current?.isConnected) {
      discoveryTrigger.current.focus();
      discoveryTrigger.current = null;
    }
  }, [view, offer]);

  useEffect(()=>{
    if (view!=="prior") return;
    const controller = new AbortController();
    void loadRuns(controller.signal).catch(()=>{ /* The shell reports run-list failures. */ });
    return ()=>controller.abort();
  },[view,loadRuns]);
  const manager = snapshot.teams.find(team => team.team_id === managerTeamId);
  const retrieved = new Date(snapshot.retrieval_finished_at_utc);
  const isManagerAcquisition = (run: BackgroundRunRecord) => Boolean(
    manager && run.snapshot_id===snapshot.snapshot_id && run.action_search_context?.includes_acquisitions &&
    run.action_search_context.requesting_team_id === manager.team_id,
  );
  const prior = runs.filter(run=>
    (run.run_type==="manual_scenario" || run.run_type==="action_search"))
    .sort((a,b)=>Number(b.snapshot_id===snapshot.snapshot_id)-Number(a.snapshot_id===snapshot.snapshot_id) || Number(isManagerAcquisition(b))-Number(isManagerAcquisition(a)) ||
      (b.finished_at_utc??b.created_at_utc).localeCompare(a.finished_at_utc??a.created_at_utc));
  const visiblePrior = prior.filter(run=>
    (!manager || !onlyManagerAcquisitions || isManagerAcquisition(run)) &&
    (snapshotFilter==="all" || (snapshotFilter==="active")===(run.snapshot_id===snapshot.snapshot_id)));
  return <article className="transactions-workspace" data-waivers={view==="waivers"}>
    <header className="transactions-mast">
      <div>
        {manager && <p className="eyebrow">{manager.display_name}</p>}
        <h1>Transactions</h1>
        {view!=="waivers" && <p>Find an exchange, inspect its impact, or build your own.</p>}
        <p>Analysis horizon for this snapshot: weeks {snapshot.first_simulation_week}–{snapshot.final_simulation_week}.</p>
        {Number.isFinite(retrieved.getTime()) && <p className={view==="waivers"?"transaction-freshness":undefined}>
          Snapshot retrieved <time dateTime={retrieved.toISOString()}>{snapshotTime.format(retrieved)}</time>
        </p>}
      </div>
      <p className="transaction-readonly">For analysis only. No ESPN roster changes.</p>
    </header>
    <nav className="transaction-views" aria-label="Transactions views">
      <button type="button" aria-current={view==="overview"?"page":undefined} onClick={()=>navigate("overview")}>Overview</button>
      <button type="button" aria-current={view==="waivers"?"page":undefined} onClick={()=>navigate("waivers")}>Waivers &amp; Free Agents</button>
      <button type="button" aria-current={view==="discover"?"page":undefined} onClick={()=>navigate("discover")}>
        <Search aria-hidden="true"/>Trade Finder
      </button>
      <button type="button" ref={reviewLink} aria-current={view==="evaluate"?"page":undefined} onClick={()=>navigate("evaluate")}>
        <ArrowLeftRight aria-hidden="true"/>Trade Analyzer
      </button>
      <button type="button" aria-current={view==="prior"?"page":undefined} onClick={()=>navigate("prior")}>Saved Analyses</button>
    </nav>
    {view==="overview" && <section className="transaction-task">
      <h2>Choose a roster decision</h2>
      <p>Explore a single add/drop, find or build a trade, or reopen evidence from an earlier analysis.</p>
      <button type="button" onClick={()=>navigate("waivers")}>Explore an add/drop</button>
      <button type="button" onClick={()=>navigate("discover")}>Find a trade</button>
      <button type="button" onClick={()=>navigate("evaluate")}>Build a trade</button>
    </section>}
    {planNotice && <p role="status">{planNotice}</p>}
    {view==="waivers" && <AcquisitionWorkspace snapshot={snapshot} team={managerTeamId} openResult={openResult} onPlan={appendAction}/>}
    <div hidden={view!=="discover"}>
      <OpportunityExplorer snapshot={snapshot} runs={runs} runListStatus={runListStatus} embedded
        managerTeamId={managerTeamId} onHandoff={handoff} onPlan={appendAction}
        advancedSearch={<details className="transaction-search-disclosure" ref={advanced} open={advancedInitially || undefined}>
          <summary>Advanced action searches</summary>
          <p>Search selected trades, acquisitions, and supported sequences. A supported full-week start is required.</p>
          <SimulationCenter inDiscover actionSearchInitially initialRequestingTeam={managerTeamId}
            snapshot={snapshot} runs={runs} runListStatus={runListStatus} loadRuns={loadRuns} openResult={run=>{
              if (advanced.current) advanced.current.open=false;
              if (view==="discover") openResult(run);
            }}/>
        </details>}/>
    </div>
    {view==="prior" && <section aria-labelledby="prior-title" className="transaction-prior">
      <h2 id="prior-title">Saved Analyses</h2>
      <p>Check accepted jobs or reopen results from the available run history.</p>
      <label>Snapshot scope<select value={snapshotFilter} onChange={event=>{setSnapshotFilter(event.target.value);if(event.target.value==="earlier")setOnlyManagerAcquisitions(false);}}>
        <option value="all">All snapshots</option><option value="active">Active snapshot</option>
        <option value="earlier">Earlier snapshots</option>
      </select></label>
      {manager && snapshotFilter!=="earlier" && runListStatus==="loaded" && <label>
        <input type="checkbox" checked={onlyManagerAcquisitions}
          onChange={event=>setOnlyManagerAcquisitions(event.target.checked)}/>
        {" "}Only acquisition searches for {manager.display_name}
      </label>}
      {snapshotFilter==="earlier" && <p>Open an earlier run to see its original team context.</p>}
      {runListStatus==="loading" ? <p role="status">Loading prior analyses.</p> :
        runListStatus==="unavailable" ? <p role="status">Prior analyses are unavailable. Use Retry run list to check again.</p> :
        visiblePrior.length===0 ? <p>{manager && onlyManagerAcquisitions
          ? "No acquisition searches for this manager in the available history."
          : "No transaction analyses in the available history."}</p> :
        <ul>{visiblePrior.map(run=>{
          const context=run.action_search_context;
          const title=run.run_type==="manual_scenario"?(run.mixed_plan?"Mixed plan comparison":"Trade comparison"):
            context?.includes_acquisitions?"Acquisition search":"Opportunity search";
          const currentSnapshot=run.snapshot_id===snapshot.snapshot_id;
          const requester=context && currentSnapshot && (snapshot.teams.find(team=>team.team_id===context.requesting_team_id)?.display_name
            ?? `Team ${context.requesting_team_id}`);
          const teams = tradeTeams.get(run.run_id)?.flatMap(id=>{
            const team = snapshot.teams.find(item=>item.team_id===id);
            return team ? [team.display_name] : [];
          });
          return <li key={run.run_id}>
            <div><strong>{title}</strong><p>{run.finished_at_utc?"Finished":"Created"} {snapshotTime.format(new Date(run.finished_at_utc??run.created_at_utc))} / {run.run_id.slice(0,8)}</p>
              {requester && <p>Requesting team: {requester}</p>}
              <p>{currentSnapshot?"Active snapshot evidence":"Earlier snapshot evidence. Current roster and availability may differ."}</p>
              {context?.includes_acquisitions && <p>Open for search coverage and uncertainty.</p>}
              {Boolean(teams?.length) && <p>Affected teams: {teams!.join(", ")}</p>}</div>
            {run.status!=="completed" && <p>Status: {run.status.replaceAll("_"," ")}</p>}
            {run.status!=="completed" || run.result_available ? <button type="button" className="workspace-action"
              onClick={()=>openResult(run)}>Open {title.toLowerCase()}</button> : <span>Result unavailable</span>}
          </li>;
        })}</ul>}
    </section>}
    {view==="evaluate" && planTeam!==undefined && <TransactionPlan key={planScope} snapshot={snapshot}
      team={planTeam} actions={actions} setActions={setActions} openTrade={action=>{
        if(action.partner_id===undefined)return;
        const partner=action.partner_id;
        setOffer({teamId:planTeam,counterpartyId:partner,step:{
          step_id:"checked-plan-trade",timing:"selected",selectedWeek:action.effective_week??snapshot.first_simulation_week,
          transfers:[
            ...(action.outgoing??[]).map(player_id=>({player_id,from_team_id:planTeam,to_team_id:partner})),
            ...(action.incoming??[]).map(player_id=>({player_id,from_team_id:partner,to_team_id:planTeam})),
          ],
        }});
      }}/>}
    <div hidden={view!=="evaluate"}>
      <TradeLab onValidatedResult={rememberTrade} snapshot={snapshot} embedded managerTeamId={managerTeamId}
        discoveryDraft={offer}
        clearDiscoveryDraft={()=>setOffer(undefined)}/>
    </div>
  </article>;
}
