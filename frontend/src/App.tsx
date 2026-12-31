import {privateBrowser} from "./privateBrowser";
import {markOutlookNavigation} from "./outlookPerformance";
import {MockDraftWorkspace} from "./MockDraftWorkspace";
import {SettingsWorkspace} from "./SettingsWorkspace";
import {newestSavedSnapshot,readStartupDefaults,savedLeagueSeason as leagueSeason,writeStartupDefaults,
  type StartupDefaults,type StartupManager} from "./startupDefaults";
import { LeagueDashboard } from "./LeagueDashboard";
import { RecordsLeaderboards } from "./RecordsLeaderboards";
import { SavedForecastEvidence } from "./SavedForecast";
import { managerKeyForTeam, ManagerSelector, useManagerPerspective } from "./ManagerPerspective";
import {useProjectedSeason} from "./useProjectedSeason";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Activity, CalendarDays, Database, FlaskConical, History, Menu, PanelLeftClose, PanelLeftOpen, RefreshCw, Settings, ShieldCheck, Trophy, Users, X } from "lucide-react";
import { api, ApiError } from "./lib/api";
import type { BackgroundRunRecord, HealthResponse, RecentLeagueResults, SnapshotSummary, LeagueRefreshProfile, SnapshotRefreshRecord } from "./types/api";
import { CommandCenter, PlayoffRace, type ForecastMode, type ForecastRequest } from "./LeagueOverview";
import {joinMatchupResults} from "./leagueMatchupEvidence";
import { LeagueMatchups } from "./LeagueMatchups";
import {SavedTransactionEvidence} from "./SavedTransactionEvidence";
import { TransactionsWorkspace } from "./TransactionsWorkspace";
import { SimulationCenter } from "./SimulationCenter";
import { LeagueRefresh } from "./LeagueRefresh";
import { SeasonArchive } from "./SeasonArchive";
import { TeamOverview } from "./TeamOverview";
import { HomeDashboard } from "./HomeDashboard";
import type { SnapshotRefreshResult } from "./types/api";

import { readWorkspaceRoute, workspacePath, type Destination, type WorkspaceRoute } from "./workspaceRoutes";
const PostseasonWorkspace = lazy(() => import("./PostseasonWorkspace"));

const sidebarPreference = "gridironhq-sidebar-collapsed";
const contextPreference = "gridironhq-league-season";
function rememberSnapshot(snapshot:SnapshotSummary) {
  localStorage.setItem("war-room-snapshot",snapshot.snapshot_id);
  localStorage.setItem(contextPreference,leagueSeason(snapshot));
}


export function App() {
  const [collapsed,setCollapsed]=useState(()=>localStorage.getItem(sidebarPreference)==="true");
  const [viewingPeriods,setViewingPeriods]=useState<Record<string,number>>({});
  const [route, setRoute] = useState(() => readWorkspaceRoute(window.location.pathname));
  const [focusArchiveBracket, setFocusArchiveBracket] = useState(false);
  const { destination } = route;
  const actionSearch = route.destination==="simulation" && route.actionSearch===true;
  const [health, setHealth] = useState<HealthResponse>();
  const [snapshots, setSnapshots] = useState<readonly SnapshotSummary[]>([]);
  const [selected, setSelected] = useState<SnapshotSummary>();
  const [defaults,setDefaults]=useState(readStartupDefaults);
  const [startupManager,setStartupManager]=useState<{snapshot:SnapshotSummary;manager:StartupManager}>();
  const managerState = useManagerPerspective(selected,startupManager && startupManager.snapshot===selected?startupManager.manager:undefined);
  function saveDefaults(value:StartupDefaults) {
    writeStartupDefaults(value);
    setDefaults(value);
  }
  const [runListStatus, setRunListStatus] = useState<"loading" | "loaded" | "unavailable">("loading");
  const [runs, setRuns] = useState<readonly BackgroundRunRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError>();
  const [contextOpen, setContextOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [refreshOpen,setRefreshOpen]=useState(false);
  const [automaticRefresh,setAutomaticRefresh]=useState(false);
  const [profile,setProfile]=useState<LeagueRefreshProfile>();
  const [lastRefresh,setLastRefresh]=useState<SnapshotRefreshRecord>();
  const [profileUnavailable,setProfileUnavailable]=useState(false);
  const [lastCheck, setLastCheck] = useState<{leagueId: number; season: number; finishedAt: string}>();
  const requestVersion=useRef(0);
  const runRequestVersion=useRef(0);
  const runController=useRef<AbortController | undefined>(undefined);
  const activeController=useRef<AbortController|undefined>(undefined);
  const contextTrigger=useRef<HTMLButtonElement>(null);
  function openContext(trigger:HTMLButtonElement) {
    contextTrigger.current=trigger;
    setContextOpen(true);
  }
  const contextClose=useRef<HTMLButtonElement>(null);
  const menuTrigger=useRef<HTMLButtonElement>(null);
  const menuClose=useRef<HTMLButtonElement>(null);
  const contextPanel=useRef<HTMLElement>(null);
  const menuPanel=useRef<HTMLElement>(null);
  const focusAfterMenuNavigation = useRef(false);

  const readRuns = useCallback(async (signal?: AbortSignal) => {
    const version = ++runRequestVersion.current;
    try {
      const value = await api.runs(signal);
      if (!signal?.aborted && version === runRequestVersion.current) {
        setRuns(value);
        setRunListStatus("loaded");
      }
      return value;
    } catch (cause) {
      if (!signal?.aborted && version === runRequestVersion.current) setRunListStatus("unavailable");
      throw cause;
    }
  }, []);
  const retryRuns = useCallback(() => {
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    setRunListStatus("loading");
    void readRuns(controller.signal).catch(() => {
      // readRuns reports failures through run-list status.
    });
  }, [readRuns]);

  useEffect(() => {
    retryRuns();
    return () => {
      runRequestVersion.current++;
      runController.current?.abort();
    };
  }, [retryRuns]);

  const load = async (signal?: AbortSignal,startup=false) => {
    const version=++requestVersion.current;
    setLoading(true); setError(undefined);
    try {
      const [nextHealth, nextSnapshots, profile] = await Promise.all([privateBrowser ? undefined : api.health(signal).then(value=>{if(!signal?.aborted&&version===requestVersion.current)setHealth(value);return value}), api.snapshots(signal), privateBrowser ? undefined : api.refreshProfile(signal).catch(()=>undefined)]);
      if(signal?.aborted||version!==requestVersion.current)return;
      setHealth(nextHealth); setSnapshots(nextSnapshots); setProfile(profile);
      setAutomaticRefresh(profile?.automatic_refresh_enabled===true);
      setProfileUnavailable(!privateBrowser && profile===undefined);
      setLastCheck(profile?.last_successful_check_at_utc ? {leagueId:profile.league_id, season:profile.season, finishedAt:profile.last_successful_check_at_utc} : undefined);
      const startupDefaults=startup?readStartupDefaults():{};
      const savedContext = localStorage.getItem(contextPreference);
      const rememberedGroup = savedContext ? nextSnapshots.filter(item=>leagueSeason(item)===savedContext) : [];
      const remembered = rememberedGroup.find(item=>item.snapshot_id===localStorage.getItem("war-room-snapshot")) ??
        rememberedGroup.sort((a,b)=>b.retrieval_finished_at_utc.localeCompare(a.retrieval_finished_at_utc))[0];
      const preferred=startupDefaults.leagueSeason?newestSavedSnapshot(nextSnapshots,startupDefaults.leagueSeason):undefined;
      const fallback=newestSavedSnapshot(nextSnapshots,profile?leagueSeason(profile):undefined);
      let chosen=preferred ?? remembered ?? fallback;
      if (chosen) {
        let detail:SnapshotSummary;
        try {
          detail=await api.snapshot(chosen.snapshot_id,signal);
        } catch(cause) {
          const alternative=[remembered,fallback].find(row=>row && row.snapshot_id!==chosen?.snapshot_id);
          if(chosen!==preferred || !(cause instanceof ApiError) || cause.status!==404 || !alternative)throw cause;
          chosen=alternative;
          detail=await api.snapshot(chosen.snapshot_id,signal);
        }
        if(signal?.aborted||version!==requestVersion.current)return;
        if(detail.snapshot_id!==chosen.snapshot_id || leagueSeason(detail)!==leagueSeason(chosen))
          throw new ApiError("The saved snapshot does not match the requested workspace.",-1);
        const initialManager=startupDefaults.manager;
        setStartupManager(initialManager && leagueSeason(detail)===initialManager.leagueSeason?{snapshot:detail,manager:initialManager}:undefined);
        setSelected(detail);
        if(chosen!==preferred)localStorage.setItem("war-room-snapshot",detail.snapshot_id);
      } else setSelected(undefined);
    } catch (cause) {
      if (!(cause instanceof DOMException&&cause.name==="AbortError")&&version===requestVersion.current) {
        setError(cause instanceof ApiError?cause:new ApiError("Unexpected application error.",-1));
      }
    } finally { if(!signal?.aborted&&version===requestVersion.current)setLoading(false); }
  };

  useEffect(()=>{markOutlookNavigation(destination,"initial_load");const controller=new AbortController();activeController.current=controller;void load(controller.signal,true);return()=>{requestVersion.current++;controller.abort();};},[]);
  useEffect(()=>{localStorage.setItem(sidebarPreference,String(collapsed));},[collapsed]);
  useEffect(()=>drawerFocus(contextOpen,contextPanel,contextClose,contextTrigger,setContextOpen),[contextOpen]);
  useEffect(()=>drawerFocus(menuOpen,menuPanel,menuClose,menuTrigger,setMenuOpen),[menuOpen]);
  useEffect(() => {
    if (!menuOpen && focusAfterMenuNavigation.current) {
      focusAfterMenuNavigation.current = false;
      document.getElementById("main-content")?.focus();
    }
  }, [menuOpen, route]);

  const chooseSnapshot=async(id:string)=>{
    activeController.current?.abort();const controller=new AbortController();activeController.current=controller;const version=++requestVersion.current;
    setLoading(true);setError(undefined);
    try{const detail=await api.snapshot(id,controller.signal);if(controller.signal.aborted||version!==requestVersion.current)return;setSelected(detail);rememberSnapshot(detail);}
    catch(cause){if(!(cause instanceof DOMException&&cause.name==="AbortError")&&version===requestVersion.current)setError(cause instanceof ApiError?cause:new ApiError("Snapshot could not be loaded.",-1));}
    finally{if(!controller.signal.aborted&&version===requestVersion.current)setLoading(false);}
  };
  const returnFocus = useRef<string | undefined>(undefined);
  const focusedRoute = useRef<WorkspaceRoute | null>(null);
  useEffect(() => {
    function onPopState() {
      returnFocus.current = window.history.state?.warRoomFocus;
      setRoute(readWorkspaceRoute(window.location.pathname));
      setFocusArchiveBracket(false);
      setMenuOpen(false);
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    if (focusedRoute.current === route || (!selected && loading && destination !== "history")) return;
    const previous = focusedRoute.current;
    focusedRoute.current = route;
    const restored = returnFocus.current;
    const target = restored ?? (route.destination==="playoffs" && route.commandCenter?"advanced-forecast-tools":
      (destination === "league" ? "league-overview-heading" : destination === "playoffs" ? "playoff-race-heading" : destination === "matchups" ? "matchups-heading" : destination === "history" ? "season-archive-heading" : destination === "records" ? "record-book-heading" : destination === "settings" ? "settings-heading" :
        route.destination==="simulation" && route.monitor?"monitor":undefined));
    returnFocus.current = undefined;
    const transactionRoutes = ["transactions", "waivers", "transactionOverview", "opportunities", "trades", "priorAnalyses", ...(actionSearch ? ["simulation"] : [])];
    if (!target && !previous && destination==="home") return;
    if (!target && previous && transactionRoutes.includes(previous.destination) && transactionRoutes.includes(destination)) return;
    const element = target ? document.getElementById(target) : null;
    const disclosure = element?.parentElement?.closest("details");
    if (disclosure) disclosure.open = true;
    const main=document.getElementById("main-content");
    (element ?? main)?.focus();
    if (!element && main && restored &&
      (restored.startsWith("record-book-") || restored.startsWith("archive-") ||
        restored==="home-previous-championship" || restored==="playoff-season-archive" ||
        restored.startsWith("settings-tool-") || restored.startsWith("monitor-result-"))) {
      // Archive-backed rows can arrive after the destination mounts.
      const observer=new MutationObserver(()=>{
        const trigger=document.getElementById(restored);
        if(!trigger)return;
        stop();
        if(document.activeElement===main)trigger.focus();
      });
      const timeout=window.setTimeout(()=>observer.disconnect(),5000);
      const stop=()=>{observer.disconnect();window.clearTimeout(timeout);};
      observer.observe(main,{childList:true,subtree:true});
      return stop;
    }
  }, [route, destination, loading, selected?.snapshot_id]);

  function go(next: WorkspaceRoute, focusBracket = false) {
    const path = workspacePath(next);
    if (window.location.pathname !== path) {
      markOutlookNavigation(next.destination);
      const trigger = menuOpen ? "open-workspace-menu" : document.activeElement?.id;
      window.history.replaceState({...window.history.state, warRoomFocus: trigger || undefined}, "", window.location.href);
      window.history.pushState(null, "", path);
    }
    setRoute(next);
    setFocusArchiveBracket(focusBracket);
    if (menuOpen) focusAfterMenuNavigation.current = true;
    setMenuOpen(false);
  }
  const [matchProjectionInitially,setMatchProjectionInitially]=useState(false);
  const navigate=(id:Destination)=>{if(id==="transactionEvidence")return;setMatchProjectionInitially(false);go({destination:id});};
  const openRun=(run:BackgroundRunRecord)=>{if(run.run_type==="baseline"){if(run.snapshot_id===selected?.snapshot_id){go({destination:"baselineEvidence",runId:run.run_id});}return;}go({destination:"transactionEvidence",runId:run.run_id});};
  const retry=()=>{retryRuns();activeController.current?.abort();const controller=new AbortController();activeController.current=controller;void load(controller.signal);};
  const [forecastRequests,setForecastRequests] = useState<ReadonlyMap<string,ForecastRequest>>(()=>new Map());
  const submitForecastBaseline: typeof api.submitBaseline = async (request, signal) => {
    const snapshot = selected;
    const submission = await api.submitBaseline(request, signal);
    if (!signal?.aborted && snapshot?.snapshot_id===request.snapshot.snapshot_id &&
        submission.run_type==="baseline") {
      const canonical = snapshot.canonical_sha256;
      setForecastRequests(previous=>new Map(previous).set(submission.run_id,{canonical,request}));
    }
    return submission;
  };
  const [projectionRequest,setProjectionRequest]=useState<{route:WorkspaceRoute;snapshotId:string}>();
  const viewUsesProjection=destination==="home" || destination==="team";
  const projectionOpened=projectionRequest?.route===route && projectionRequest.snapshotId===selected?.snapshot_id;
  const projection=useProjectedSeason(viewUsesProjection || destination==="playoffs" ? selected : undefined,
    false,projectionOpened);
  const [forecastMode,setForecastMode] = useState<{snapshotKey:string;mode:ForecastMode}>();
  const newestInContext=selected?newestSavedSnapshot(snapshots,leagueSeason(selected)):undefined;
  const earlierSource=Boolean(newestInContext && newestInContext.snapshot_id!==selected?.snapshot_id);
  const forecastSnapshotKey = selected ? JSON.stringify([selected.snapshot_id,selected.canonical_sha256]) : "";
  const homeRoute = destination === "home";
  const viewingKey = selected ? `gridironhq-week:${leagueSeason(selected)}` : "";
  const [resultPeriods,setResultPeriods]=useState<{id:string;rows:readonly RecentLeagueResults[]|null}>();
  const selectedId=selected?.snapshot_id;
  useEffect(()=>{
    if(!selectedId) return;
    const controller=new AbortController();
    void api.leagueResults(selectedId,controller.signal).then(value=>{
      if(!controller.signal.aborted)setResultPeriods({id:selectedId,rows:value===null?[]:Array.isArray(value)&&value.every(row=>
        row?.snapshot_id===selectedId && Array.isArray(row.scoring_weeks) && row.scoring_weeks.length>0 && Array.isArray(row.results))?value:null});
    },()=>{if(!controller.signal.aborted)setResultPeriods({id:selectedId,rows:null});});
    return ()=>controller.abort();
  },[selectedId]);
  const savedResults=resultPeriods && resultPeriods.id===selectedId ? resultPeriods.rows : undefined;
  const matchupEvidence=useMemo(()=>selected && savedResults
    ? joinMatchupResults(selected,savedResults) : savedResults===null ? null : undefined,[selected,savedResults]);
  const verifiedResults=matchupEvidence && savedResults
    ? savedResults.filter(period=>matchupEvidence.scoresByPeriod.has(period.matchup_period_id))
    : matchupEvidence===null ? null : undefined;
  const reconciled=verifiedResults ?? [];
  const availablePeriods=new Map((selected?.matchup_periods ?? []).map(row=>[row.matchup_period_id,row]));
  for(const row of reconciled) {
    if(!availablePeriods.has(row.matchup_period_id))availablePeriods.set(row.matchup_period_id,{...row,phase:"regular_season"});
  }
  const periods=[...availablePeriods.values()].sort((a,b)=>a.scoring_weeks[0]-b.scoring_weeks[0]);
  const rememberedPeriod = viewingKey ? viewingPeriods[viewingKey] ?? Number(localStorage.getItem(viewingKey)) : undefined;
  const pendingPeriod = rememberedPeriod && resultPeriods?.id!==selectedId ? rememberedPeriod : undefined;
  const viewingPeriod = periods.some(p=>p.matchup_period_id===rememberedPeriod) ? rememberedPeriod : pendingPeriod;
  function selectViewingPeriod(id:number) {
    if (!viewingKey || !periods.some(p=>p.matchup_period_id===id)) return false;
    setViewingPeriods(previous=>({...previous,[viewingKey]:id}));
    localStorage.setItem(viewingKey,String(id));
    return true;
  }
  const defaultPeriod=periods.find(p=>p.scoring_weeks.includes(selected?.live_scoring?.current_scoring_period ?? -1));
  const contextOptions=new Map<string,SnapshotSummary>();
  for (const snapshot of snapshots) {
    const key=leagueSeason(snapshot);
    const current=contextOptions.get(key);
    if (!current || current.retrieval_finished_at_utc<snapshot.retrieval_finished_at_utc) contextOptions.set(key,snapshot);
  }
  const matchingCheck=selected && lastCheck?.leagueId===selected.league_id && lastCheck.season===selected.season ? lastCheck.finishedAt : undefined;
  const contextChooser=<label className="shell-context">
    <span className="shell-context-selection" aria-hidden="true">
      <strong>{selected?.league_name ?? (selected ? `League ${selected.league_id}` : "Choose league / season")}</strong>
      {selected && <small>Season {selected.season}</small>}
    </span>
    <select aria-label="League and season" value={selected?leagueSeason(selected):""} disabled={!contextOptions.size||loading}
      onChange={event=>{const snapshot=contextOptions.get(event.target.value);if(snapshot)void chooseSnapshot(snapshot.snapshot_id);}}>
      {!selected && <option value="">No league selected</option>}
      {[...contextOptions].map(([key,snapshot])=><option key={key} value={key}>{snapshot.league_name ?? `League ${snapshot.league_id}`} / {snapshot.season}</option>)}
    </select>
  </label>;

  const activeRuns=runs.filter(run=>["queued","running","cancel_requested"].includes(run.status));
  const acceptPublication=useCallback((publication:SnapshotRefreshResult)=>{const snapshot=publication.snapshot;
    const finishedAt=publication.refresh.finished_at_utc;
    if (finishedAt) setLastCheck({leagueId:snapshot.league_id, season:snapshot.season, finishedAt});
    requestVersion.current++;activeController.current?.abort();setLoading(false);setSnapshots(current=>[snapshot,...current.filter(item=>item.snapshot_id!==snapshot.snapshot_id)]);setSelected(snapshot);setError(undefined);rememberSnapshot(snapshot);},[]);

  return <div className={`app-shell gridironhq ${homeRoute?"home-route":""} ${collapsed?"sidebar-collapsed":""}`}>
    <a className="skip-link" href="#main-content">Skip to analytical content</a>
    <header className="app-header" aria-label="FantasyOS">
      <div className="shell-mobile-brand"><Wordmark/></div>
      <span className="shell-breadcrumb">{navigationLabel(destination,actionSearch)}</span>
      <div className="header-tools">
        {periods.length>0 && <label className="header-week"><span>Viewing week</span>
          <select aria-label="Viewing week" value={viewingPeriod ?? defaultPeriod?.matchup_period_id ?? ""}
            onChange={event=>selectViewingPeriod(Number(event.target.value))}>
            {pendingPeriod!==undefined && !availablePeriods.has(pendingPeriod) &&
              <option value={pendingPeriod}>Checking saved period...</option>}
            {!defaultPeriod && viewingPeriod===undefined && <option value="">Choose a week</option>}
            {periods.map(p=><option key={p.matchup_period_id} value={p.matchup_period_id}>
              {p.scoring_weeks.length===1?"Week":"Weeks"} {p.scoring_weeks.join("–")}</option>)}
          </select></label>}
        <div className="snapshot-control header-snapshot-stamp"><strong>{selected?.league_name??"Current league"}</strong>{selected&&<small>Retrieved {formatDate(selected.retrieval_finished_at_utc)}</small>}
          <small>{profileUnavailable?"ESPN source status unavailable":matchingCheck
            ? `ESPN verified ${formatDate(matchingCheck)}`
            : "No verified ESPN check for this league / season"}</small></div>
        {!privateBrowser && <button className="icon-button" aria-label="Refresh ESPN league" onClick={()=>setRefreshOpen(true)}><RefreshCw/></button>}
        <button id="run-operations" type="button" className="run-indicator" aria-label="Open run operations" onClick={()=>navigate("simulation")}><Activity aria-hidden="true"/><span aria-live="polite"><span>{runListStatus==="loading"?"Loading run list":runListStatus==="unavailable"?"Run list unavailable":activeRuns.length?`${activeRuns.length} active`:"No active runs"}</span></span></button>
        <button className="icon-button" aria-label="Open league context" onClick={event=>openContext(event.currentTarget)}><Settings/></button>
        <button id="open-workspace-menu" ref={menuTrigger} className="icon-button menu-trigger" aria-label="Open navigation" aria-expanded={menuOpen} onClick={()=>setMenuOpen(true)}><Menu/></button>
      </div>
      <ManagerSelector state={managerState}/>
    </header>
    <div className="workspace-layout">
      <aside className="workspace-sidebar">
        <div className="sidebar-brand"><Wordmark/><button type="button" className="icon-button sidebar-toggle" aria-expanded={!collapsed}
          aria-label={collapsed?"Expand sidebar":"Collapse sidebar"} onClick={()=>setCollapsed(value=>!value)}>
          {collapsed?<PanelLeftOpen aria-hidden="true"/>:<PanelLeftClose aria-hidden="true"/>}</button></div>
        {!collapsed ? contextChooser : <button type="button" className="sidebar-context-toggle" title="Choose league and season"
          aria-label="Choose league and season" onClick={event=>openContext(event.currentTarget)}><Users aria-hidden="true"/></button>}
        <NavButtons destination={actionSearch?"opportunities":destination} navigate={navigate}/>
        <p className="sidebar-footer"><span>{privateBrowser?"Private league website":health?"Local service connected":loading?"Connecting to local service":"Local service unavailable"}</span><br/>Private beta</p>
      </aside>
      <div className="workspace-content">
    {!privateBrowser && <LeagueRefresh onObserved={setLastRefresh} open={refreshOpen} onClose={()=>setRefreshOpen(false)} onPublished={acceptPublication} automaticStart={automaticRefresh} leagueName={selected?.league_name} onOpen={()=>setRefreshOpen(true)}/>}
    {profileUnavailable&&(!homeRoute||!selected)&&<p role="status" className="runtime-caveat">Configured ESPN connection is unavailable. Displayed saved data has not been verified as the current configured league; open Refresh details to check configuration.</p>}<main id="main-content" tabIndex={-1}>{runListStatus==="unavailable"&&<p role="status" className="runtime-caveat">The run list could not be loaded. <button onClick={retryRuns}>Retry run list</button></p>}{error&&selected&&<p role="alert" className="runtime-caveat">{error.message} <button onClick={retry}>Try again</button></p>}{destination==="mockDraft"?<MockDraftWorkspace snapshot={selected} openHandoff={navigate}/>:destination==="records"?<RecordsLeaderboards
      view={route.destination==="records"?route.view:undefined} year={route.destination==="records"?route.year:undefined}
      managerContext={selected?{leagueId:selected.league_id,choices:managerState.choices}:undefined}
      navigate={(view,year)=>go({destination:"records",view,year})}
      openSeason={(year,view,matchupId)=>go({destination:"history",year,view,matchupId})}/>:destination==="history"?<SeasonArchive manager={selected && managerState.perspective ? { leagueId: selected.league_id, id: managerState.perspective.manager_id, name: managerState.perspective.display_name } : undefined} selection={route.destination==="history"?route:undefined} focusBracket={focusArchiveBracket} navigate={selection=>go({destination:"history",...selection})}/>:route.destination==="baselineEvidence"&&route.runId?<SavedForecastEvidence key={route.runId} runId={route.runId}/>:route.destination==="transactionEvidence"?<SavedTransactionEvidence key={route.runId} runId={route.runId} active={selected} back={()=>go({destination:"priorAnalyses"})}/>:destination==="settings"?<SettingsWorkspace
      snapshot={selected} snapshots={snapshots} manager={managerState} health={health} profile={profile}
      lastCheck={lastCheck} lastRefresh={lastRefresh} loading={loading} defaults={defaults} saveDefaults={saveDefaults}
      collapsed={collapsed} toggleSidebar={()=>setCollapsed(value=>!value)} openSnapshots={event=>openContext(event.currentTarget)}
      openRefresh={()=>setRefreshOpen(true)} navigate={navigate}
      openTool={go}
      openForecast={runId=>go({destination:"baselineEvidence",runId})}/>
    :loading&&!selected?<LoadingState connected={Boolean(health)}/>:error&&!selected?<FailureState error={error} retry={retry} refresh={()=>setRefreshOpen(true)}/>:!selected?<EmptyState refresh={()=>setRefreshOpen(true)} openArchive={()=>navigate("history")}/>:homeRoute?<HomeDashboard key={forecastSnapshotKey} diagnosticBuild={health?.build_revision} snapshot={selected} earlierSource={earlierSource} openDecision={navigate} profileUnavailable={profileUnavailable} managerState={managerState} viewingPeriod={viewingPeriod} reconciled={reconciled}
      projected={projection.state.status==="available"?projection.state.result:undefined}
      runs={runs} runListStatus={runListStatus} openTransaction={runId=>go({destination:"transactionEvidence",runId})}
      openSavedAnalyses={()=>navigate("priorAnalyses")}
      openTeam={()=>navigate("team")} openMatchups={()=>go({destination:"matchups",myTeam:true})}
      openLeague={()=>navigate("league")}
      openArchive={()=>navigate("history")}
      lastSuccessfulCheck={lastCheck?.leagueId===selected.league_id && lastCheck.season===selected.season ? lastCheck.finishedAt : undefined}
      openSavedForecast={runId=>go({destination:"baselineEvidence",runId})}/>
    :destination==="league"?<div className="surface workspace-page">
      <header className="hero workspace-page-heading"><h1 id="league-overview-heading" tabIndex={-1}>League Overview</h1></header>
      <LeagueDashboard key={forecastSnapshotKey} diagnosticBuild={health?.build_revision} snapshot={selected} managerId={managerState.team?.team_id}
        periods={verifiedResults} invalidPeriods={matchupEvidence?.invalidPeriods} earlierSource={earlierSource}
        managerTeams={new Set(selected.teams.filter(team=>managerKeyForTeam(managerState.choices,team.team_id)).map(team=>team.team_id))}
        openManager={id=>{
          const key=managerKeyForTeam(managerState.choices,id);
          if(key){
            managerState.choose(key);
            if(defaultPeriod)selectViewingPeriod(defaultPeriod.matchup_period_id);
            navigate("home");
          }
        }}
        openArchive={year=>go({destination:"history",year,view:"playoffs"},true)} openPlayoffRace={()=>navigate("playoffs")}
        openForecast={runId=>go({destination:"baselineEvidence",runId})}/>
      <div className="home-detail-links">
        <button id="home-all-matchups" className="workspace-action" type="button" onClick={()=>navigate("matchups")}>All matchups</button>
        <button id="home-past-seasons" className="workspace-action" type="button" onClick={()=>navigate("history")}>Past seasons</button>
      </div>
    </div>:destination==="playoffs"?<div className="surface workspace-page">
      <header className="hero workspace-page-heading"><h1 id="playoff-race-heading" tabIndex={-1}>Playoff Race</h1></header>
      <Suspense fallback={<p role="status">Opening Playoff Race...</p>}><PostseasonWorkspace key={forecastSnapshotKey+":"+(route.destination==="playoffs"&&route.commandCenter===true)}
      commandCenter={route.destination==="playoffs" && route.commandCenter===true}
      snapshot={selected} teamId={managerState.team?.team_id} projection={projection}
      prepareProjection={()=>setProjectionRequest({route,snapshotId:selected.snapshot_id})}
      openEvidence={runId=>go({destination:"baselineEvidence",runId})}
      openSimulation={()=>navigate("simulation")}
      openArchive={()=>navigate("history")}
      advanced={<CommandCenter key={forecastSnapshotKey} snapshot={selected} projection={projection} runs={runs}
        runListStatus={runListStatus} loadRuns={readRuns} forecastRequests={forecastRequests} layered
        modePreference={{choice:forecastMode?.snapshotKey===forecastSnapshotKey?forecastMode.mode:undefined,select:mode=>setForecastMode({snapshotKey:forecastSnapshotKey,mode})}}
        openCompatibleSimulation={()=>{navigate("simulation");setMatchProjectionInitially(true)}}
        openBaselineEvidence={runId=>runId ? go({destination:"baselineEvidence",runId}) : navigate("baselineEvidence")}/>}/></Suspense></div>
:(["transactions","transactionOverview","waivers","opportunities","trades","priorAnalyses"].includes(destination)||actionSearch)?managerState.loading?
      <p role="status" className="runtime-caveat">Loading Transactions context...</p>:<TransactionsWorkspace
      key={`${forecastSnapshotKey}:${managerState.selected}`} snapshot={selected}
      managerTeamId={managerState.team?.team_id} view={destination==="trades"?"evaluate":destination==="priorAnalyses"?"prior":destination==="transactionOverview"?"overview":(destination==="waivers" || destination==="transactions")?"waivers":"discover"} advancedInitially={actionSearch}
      runs={runs} runListStatus={runListStatus}
      navigate={view=>go({destination:view==="evaluate"?"trades":view==="prior"?"priorAnalyses":view==="waivers"?"waivers":view==="discover"?"opportunities":"transactionOverview"})}
      loadRuns={readRuns} openResult={openRun}/>:destination==="matchups"?<LeagueMatchups evidence={matchupEvidence} openLeague={()=>navigate("league")} openPlayoffs={()=>navigate("playoffs")} key={selected.snapshot_id} snapshot={selected} managerState={managerState} viewingPeriod={viewingPeriod} selectViewingPeriod={selectViewingPeriod} view={route.destination==="matchups" ? route.view ?? (route.myTeam?"personal":"scoreboard") : "scoreboard"} show={view=>go({destination:"matchups",myTeam:view==="personal"?true:undefined,view:view==="schedule" || view==="rooting"?view:undefined})} openTransactions={()=>navigate("transactions")}/>:destination==="team"?<TeamOverview managerState={managerState} key={selected.snapshot_id} snapshot={selected}
      projected={projection.state.status==="available"?projection.state.result:undefined}
      projectionStatus={projection.state} viewingPeriod={viewingPeriod} periods={verifiedResults}
      openPlayoffRace={()=>navigate("playoffs")}
      openMatchup={period=>{if(selectViewingPeriod(period))go({destination:"matchups",myTeam:true});}}
      openTransactions={()=>navigate("transactions")}/>:destination==="baselineEvidence"?<PlayoffRace contextual key={selected.snapshot_id} snapshot={selected} runs={runs} runListStatus={runListStatus} />:destination==="simulation"?<SimulationCenter monitorRunId={route.destination==="simulation" && route.monitor?route.runId ?? null:undefined}
      onMonitorSelect={runId=>go({destination:"simulation",monitor:true,runId:runId ?? undefined})} matchProjectionInitially={matchProjectionInitially} snapshot={selected} runs={runs} runListStatus={runListStatus} loadRuns={readRuns} submitBaseline={submitForecastBaseline} openResult={openRun}/>:null}</main>
      </div>
    </div>
    {(menuOpen||contextOpen)&&<div className="scrim" aria-hidden="true" onClick={()=>{setMenuOpen(false);setContextOpen(false);}}/>}
    {menuOpen&&<aside ref={menuPanel} className="mobile-menu open" role="dialog" aria-modal="true" aria-label="Mobile primary navigation">
      <div className="drawer-head"><Wordmark/><button ref={menuClose} disabled={!menuOpen} className="icon-button" aria-label="Close navigation" onClick={()=>{setMenuOpen(false);restoreDrawerTrigger(menuTrigger.current);}}><X/></button></div>
      {contextChooser}
      <NavButtons destination={actionSearch?"opportunities":destination} navigate={navigate}/>
    </aside>}
    <aside ref={contextPanel} className={`context-panel ${contextOpen?"context-open":""}`} role="dialog" aria-modal={contextOpen||undefined} aria-label="League context" aria-hidden={!contextOpen}>
      <div className="context-head"><div><span className="eyebrow">Decision context</span><h2>Source & build</h2></div><button ref={contextClose} disabled={!contextOpen} className="icon-button" aria-label="Close league context" onClick={()=>{setContextOpen(false);restoreDrawerTrigger(contextTrigger.current);}}><X/></button></div>
      {collapsed && contextOpen && contextChooser}
      {snapshots.length > 0 && <details><summary>Saved snapshots</summary><label className="snapshot-control"><span>League</span><select aria-label="Active snapshot" aria-busy={loading} value={selected?.snapshot_id??""} disabled={!snapshots.length} onChange={event=>void chooseSnapshot(event.target.value)}>{!selected && <option value="" disabled>Choose a saved snapshot</option>}{snapshots.map(item=><option key={item.snapshot_id} value={item.snapshot_id}>{item.league_name??`League ${item.league_id}`} · {item.season}</option>)}</select></label></details>}
      {selected?<><Info label="Snapshot" value={selected.snapshot_id}/><Info label="Published" value={formatDate(selected.published_at_utc)}/><Info label="Canonical model" value={`Schema v${selected.canonical_schema_version}`}/><Info label="Evidence sources" value={`${selected.source_count} linked`}/><Info label="Simulation horizon" value={`Weeks ${selected.first_simulation_week}–${selected.final_simulation_week}`}/></>:<p>No snapshot selected.</p>}
      {health&&<div className="build-card"><ShieldCheck/><div><strong>API contract {health.api_schema_version}</strong><span>{health.package_version} · {health.build_revision??"revision unavailable"}</span></div></div>}
    </aside>
  </div>;
}

const navigationGroups = [
  {label:"Manage",items:[["home","Home",Users],["team","My Team",Users],["transactions","Transactions",FlaskConical],["mockDraft","Mock Draft",CalendarDays]]},
  {label:"League",items:[["league","League Overview",Users],["matchups","Matchups",CalendarDays],["playoffs","Playoff Race",Trophy]]},
  {label:"History",items:[["history","Season Archive",History],["records","Record Book",Trophy]]},
] as const;

function primaryDestination(destination:Destination):Destination {
  if (["trades","opportunities","priorAnalyses","waivers","transactionOverview","transactionEvidence"].includes(destination)) return "transactions";
  return destination==="baselineEvidence" ? "playoffs" : destination;
}

function navigationLabel(destination:Destination,actionSearch:boolean) {
  if (actionSearch) return "Transactions";
  if (destination==="simulation") return "Simulation Center";
  if (destination==="settings") return "Settings";
  return navigationGroups.flatMap(group=>group.items.map(([id,label])=>({id,label})))
    .find(item=>item.id===primaryDestination(destination))?.label;
}

function Wordmark() {
  return <div className="shell-wordmark"><strong>Fantasy<span>OS</span></strong><small>Manage Smarter. Win More.</small></div>;
}

function NavButtons({destination,navigate}:{destination:Destination;navigate:(id:Destination)=>void}) {
  const section=primaryDestination(destination);
  function button(id:Destination,label:string,Icon:typeof Users) {
    return <button key={id} type="button" title={label} aria-label={label} className={section===id?"active":""}
      aria-current={section===id?(destination===id?"page":"location"):undefined} onClick={()=>navigate(id)}>
      <Icon aria-hidden="true"/><span>{label}</span></button>;
  }
  return <nav className="product-primary" aria-label="Primary navigation">
    {navigationGroups.map(group=><div key={group.label} className="product-nav-group" role="group" aria-label={group.label}>
      <span aria-hidden="true">{group.label}</span>
      {group.items.map(([id,label,Icon])=>button(id,label,Icon))}
    </div>)}
    <div className="sidebar-settings">{button("settings","Settings",Settings)}</div>
  </nav>;
}

function restoreDrawerTrigger(trigger: HTMLButtonElement | null) {
  // The drawer cleanup runs after dismissal. Release the trigger before focusing it.
  trigger?.closest(".app-header")?.removeAttribute("inert");
  trigger?.focus();
}

function drawerFocus(open:boolean,panel:React.RefObject<HTMLElement|null>,close:React.RefObject<HTMLButtonElement|null>,trigger:React.RefObject<HTMLButtonElement|null>,setOpen:(value:boolean)=>void) {
  if(!open)return;
  const background=document.querySelectorAll<HTMLElement>(".app-header, .workspace-sidebar, #main-content");
  background.forEach(item=>item.inert=true);
  close.current?.focus();
  const handler=(event:KeyboardEvent)=>{
    if(event.key==="Escape"){event.preventDefault();setOpen(false);restoreDrawerTrigger(trigger.current);return;}
    if(event.key!=="Tab"||!panel.current)return;
    const focusable=[...panel.current.querySelectorAll<HTMLElement>('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')];
    if(!focusable.length){event.preventDefault();return;}
    const first=focusable[0],last=focusable.at(-1)!;
    if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
    else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
  };
  document.addEventListener("keydown",handler);
  return()=>{background.forEach(item=>item.inert=false);document.removeEventListener("keydown",handler);if(panel.current?.contains(document.activeElement))trigger.current?.focus();};
}

function FailureState({error,retry,refresh}:{error:ApiError;retry:()=>void;refresh:()=>void}) { const disconnected=error.status===0;const storage=error.code==="snapshot_store_unavailable"||error.code==="snapshot_integrity_failure";return <div className="state-card" role="alert"><div className="state-icon">{disconnected?<Database/>:<ShieldCheck/>}</div><span className="eyebrow">{disconnected?"Local service disconnected":"Request failed"}</span><h1>{disconnected?"Reconnect FantasyOS":"FantasyOS could not load"}</h1><p>{error.message}</p>{storage&&<p>Check that the configured snapshot database is accessible. Restore access to that file, then try again. If its location changed, restart FantasyOS with the correct database path.</p>}<button className="primary-button" onClick={retry}><RefreshCw/>Try again</button>{!privateBrowser&&storage&&<button onClick={refresh}>Open refresh</button>}</div>; }
function EmptyState({refresh,openArchive}:{refresh:()=>void;openArchive:()=>void}){return <div className="state-card"><div className="state-icon"><Database/></div><span className="eyebrow">Your league</span><h1>No league data yet</h1>{privateBrowser?<p>Ask the server operator to publish a league snapshot.</p>:<><p>Refresh your configured ESPN league to get started with FantasyOS.</p><button className="primary-button" onClick={refresh}><RefreshCw/>Refresh ESPN league</button></>}<button id="empty-past-seasons" className="workspace-action" type="button" onClick={openArchive}>Past seasons</button></div>;}
function LoadingState({connected}:{connected:boolean}){return <div className="surface" aria-busy="true" aria-label="Loading FantasyOS"><p role="status">{connected?"Loading saved league snapshot...":"Connecting to the local analytical service..."}</p><div className="skeleton hero-skeleton"/><div className="league-grid"><div className="skeleton card"/><div className="skeleton card"/></div></div>;}
function Info({label,value}:{label:string;value:string}){return <div className="info-row"><span>{label}</span><strong>{value}</strong></div>;}
function formatDate(value:string){return new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(new Date(value));}
