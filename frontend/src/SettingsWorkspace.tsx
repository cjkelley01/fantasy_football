import {privateBrowser} from "./privateBrowser";
import type {MouseEvent} from "react";
import type {useManagerPerspective} from "./ManagerPerspective";
import type {Destination,WorkspaceRoute} from "./workspaceRoutes";
import {newestSavedSnapshot,savedLeagueSeason,startupManagerChoice,type StartupDefaults} from "./startupDefaults";
import {useSharedForecast} from "./useSharedForecast";
import type {HealthResponse,LeagueRefreshProfile,SnapshotRefreshRecord,SnapshotSummary} from "./types/api";

const timestamp=(value?:string|null)=>value && Number.isFinite(Date.parse(value))
  ?new Date(value).toLocaleString():null;
const leagueName=(snapshot:SnapshotSummary)=>snapshot.league_name ?? "League "+snapshot.league_id;

export function SettingsWorkspace({snapshot,snapshots,manager,health,profile,lastCheck,lastRefresh,loading,defaults,
  saveDefaults,collapsed,toggleSidebar,openSnapshots,openRefresh,navigate,openForecast,openTool}:{
  snapshot?:SnapshotSummary;snapshots:readonly SnapshotSummary[];
  manager:ReturnType<typeof useManagerPerspective>;health?:HealthResponse;profile?:LeagueRefreshProfile;
  lastCheck?:{leagueId:number;season:number;finishedAt:string};lastRefresh?:SnapshotRefreshRecord;
  loading:boolean;defaults:StartupDefaults;saveDefaults:(value:StartupDefaults)=>void;
  collapsed:boolean;toggleSidebar:()=>void;openSnapshots:(event:MouseEvent<HTMLButtonElement>)=>void;
  openRefresh:()=>void;navigate:(destination:Destination)=>void;openForecast:(run:string)=>void;openTool:(route:WorkspaceRoute)=>void;
}){
  const lookup=useSharedForecast(snapshot);
  const retainedRunId=lookup.forecast?.run.run_id;
  const group=snapshot?savedLeagueSeason(snapshot):undefined;
  const latest=defaults.leagueSeason?newestSavedSnapshot(snapshots,defaults.leagueSeason):undefined;
  const managerTarget=defaults.manager?newestSavedSnapshot(snapshots,defaults.manager.leagueSeason):undefined;
  const managerDefault=defaults.manager;
  const managerChoice=managerDefault && group===managerDefault.leagueSeason
    ?startupManagerChoice(manager.choices,managerDefault):undefined;
  const managerCandidate=manager.perspective && group?{leagueSeason:group,
    managerId:manager.perspective.manager_id,teamId:manager.perspective.team_id}:undefined;
  const selectableManager=startupManagerChoice(manager.choices,managerCandidate);
  const matching=Boolean(snapshot && profile && snapshot.league_id===profile.league_id && snapshot.season===profile.season);
  const verified=profile && lastCheck?.leagueId===profile.league_id && lastCheck.season===profile.season
    ?timestamp(lastCheck.finishedAt):null;
  const failed=profile && lastRefresh?.league_id===profile.league_id && lastRefresh.season===profile.season &&
    (lastRefresh.status==="failed" || lastRefresh.status==="interrupted");
  const newer=snapshot && newestSavedSnapshot(snapshots,group);
  const stale=snapshot && newer && Date.parse(newer.retrieval_finished_at_utc)>Date.parse(snapshot.retrieval_finished_at_utc);
  const rules=snapshot?.league_structure;
  return <div className="surface workspace-page settings-workspace">
    <header className="workspace-page-heading"><div><h1 id="settings-heading" tabIndex={-1}>Settings</h1>
      <p>Manage this browser’s preferences and inspect your saved league evidence.</p></div></header>
    <div className="settings-grid">
      <section className="card"><h2>Browser preferences</h2>
        <p>Defaults apply only in this browser on this device. Changes take effect on the next startup or reload.</p>
        <dl className="settings-facts">
          <div><dt>Startup league and season</dt><dd>{latest?leagueName(latest)+" · "+latest.season:
            defaults.leagueSeason?"Unavailable · falls back to remembered context":"Use remembered league and season"}</dd></div>
          <div><dt>Startup manager</dt><dd>{managerChoice?managerChoice.display_name+" · "+manager.teams.get(managerChoice.team_id)?.display_name:
            managerDefault?managerTarget?group===managerDefault.leagueSeason
              ?manager.loading?"Checking membership…":"Membership unavailable · falls back when unresolved"
              :"Saved for "+leagueName(managerTarget)+" · "+managerTarget.season
              :"Saved league unavailable · falls back when unresolved":"Use remembered manager or verified local default"}</dd></div>
        </dl>
        <div className="matchup-actions">
          <button className="workspace-action" type="button" disabled={!snapshot || loading || group===defaults.leagueSeason}
            onClick={()=>saveDefaults({...defaults,leagueSeason:group})}>Use current league at startup</button>
          {defaults.leagueSeason && <button className="workspace-action" type="button" onClick={()=>saveDefaults({...defaults,leagueSeason:undefined})}>Clear league default</button>}
          <button className="workspace-action" type="button" disabled={!selectableManager || loading ||
            (managerChoice && managerChoice.manager_id===selectableManager?.manager_id && managerChoice.team_id===selectableManager.team_id)}
            onClick={()=>saveDefaults({...defaults,manager:managerCandidate})}>Use current manager at startup</button>
          {managerDefault && <button className="workspace-action" type="button" onClick={()=>saveDefaults({...defaults,manager:undefined})}>Clear manager default</button>}
        </div>
        <p>Choose a league or manager in the shell to make that context available here. Saving or clearing a default leaves the current selection intact.</p>
        <button className="workspace-action" type="button" onClick={toggleSidebar}>{collapsed?"Expand":"Collapse"} desktop sidebar</button>
      </section>
      <section className="card"><h2>Saved workspace</h2>
        {snapshot?<dl className="settings-facts">
          <div><dt>Selected league</dt><dd>{leagueName(snapshot)} · {snapshot.season}</dd></div>
          <div><dt>Selected manager</dt><dd>{manager.perspective && manager.team?manager.perspective.display_name+" · "+manager.team.display_name:
            manager.loading?"Checking verified memberships…":manager.error?"Manager evidence unavailable":"No manager selected"}</dd></div>
          <div><dt>Snapshot retrieved</dt><dd>{timestamp(snapshot.retrieval_finished_at_utc) ?? "Unavailable"}</dd></div>
          <div><dt>Snapshot freshness</dt><dd>{stale?"A newer saved snapshot is available":"No newer saved snapshot is listed"}</dd></div>
        </dl>:<p>{loading?"Loading saved workspace…":"No saved snapshot selected."}</p>}
        <button className="workspace-action" type="button" onClick={openSnapshots}>Browse saved snapshots</button>
        {snapshot?.capabilities.some(c=>c.capability==="season_simulation" && c.status==="unsupported") &&
          <p role="status">{snapshot.capabilities.find(c=>c.capability==="season_simulation" && c.status==="unsupported")?.detail}</p>}
        {snapshot && snapshot.capabilities.length>0 && <details className="settings-evidence">
          <summary>League rules and available analyses</summary>
          <p>Review any rules requiring confirmation with the league manager. A confirmed rule does not establish forecast eligibility.</p>
          <ul>{snapshot.capabilities.map((item,index)=>
            <li key={index}><strong>{item.capability.replaceAll("_"," ")}</strong> ({item.status.replaceAll("_"," ")}) {item.detail}</li>)}</ul>
        </details>}
        {snapshot && <details className="settings-evidence"><summary>Snapshot evidence</summary><p>Snapshot <code>{snapshot.snapshot_id}</code></p>
          <p>Canonical SHA-256 <code>{snapshot.canonical_sha256}</code> · {snapshot.source_count} linked sources</p>
          <p>Published {timestamp(snapshot.published_at_utc) ?? "Unavailable"}</p></details>}
      </section>
      <section className="card"><h2>ESPN source</h2>
        {privateBrowser?<p>Shared saved data. Only the server operator can refresh ESPN.</p>:<>
        {profile?<dl className="settings-facts">
          <div><dt>Configured refresh target</dt><dd>League {profile.league_id} · {profile.season}</dd></div>
          <div><dt>Access configuration</dt><dd>{profile.credential_mode==="public"?"Public league access":"Private credentials configured on this service"}</dd></div>
          <div><dt>Last verified ESPN check</dt><dd>{verified ?? "No successful check recorded for this target"}</dd></div>
        </dl>:<p>{loading?"Checking the refresh profile…":"Configured ESPN profile unavailable. Saved evidence remains available when present."}</p>}
        {profile && snapshot && !matching && <p role="status">The selected saved workspace differs from the ESPN refresh target.</p>}
        {failed && <p role="status">The latest observed refresh failed or was interrupted. Review refresh details before relying on newer data.</p>}
        <button id="settings-refresh" className="workspace-action" type="button" onClick={openRefresh}>Refresh details</button></>}
      </section>
      <section className="card"><h2>Retained forecast</h2>
        {snapshot?<ForecastSettings snapshot={snapshot} lookup={lookup} openForecast={openForecast}/>:<p>No snapshot selected for forecast lookup.</p>}
      </section>
      <section className="card"><h2>Imported league rules</h2>
        {rules && snapshot?<><p>Validated saved snapshot · {leagueName(snapshot)} · {snapshot.season}. These rules are read-only.</p>
          <dl className="settings-facts">
            <div><dt>Ordinary roster capacity</dt><dd>{rules.ordinary_roster_capacity}</dd></div>
            <div><dt>Reserve capacity</dt><dd>{rules.reserve_roster_capacity}</dd></div>
            <div><dt>Championship qualifiers</dt><dd>{rules.championship_qualifier_count ?? "Unavailable"}</dd></div>
            <div><dt>Championship rounds</dt><dd>{rules.championship_round_count}</dd></div>
            <div><dt>Acquisition mode</dt><dd>{rules.acquisition_type.replaceAll("_"," ")}</dd></div>
            <div><dt>Uses acquisition budget</dt><dd>{rules.acquisition_uses_budget?"Yes":"No"}</dd></div>
            <div><dt>Scoring rules</dt><dd>{rules.scoring_rule_count??"Unavailable"}</dd></div>
            <div><dt>Divisions</dt><dd>{rules.division_ids?.length??"Unavailable"}</dd></div>
            <div><dt>Playoff reseeding</dt><dd>{rules.playoff_reseed==null?"Unresolved":rules.playoff_reseed?"Enabled":"Disabled"}</dd></div>
            <div><dt>Season acquisition limit</dt><dd>{rules.season_acquisition_limit===undefined?"Unavailable":rules.season_acquisition_limit??"No finite saved limit"}</dd></div>
            <div><dt>Matchup acquisition limit</dt><dd>{rules.matchup_acquisition_limit===undefined?"Unavailable":rules.matchup_acquisition_limit??"No finite saved limit"}</dd></div>
            <div><dt>First seeding tiebreak</dt><dd>{rules.first_seeding_tiebreak??"Unresolved"}</dd></div>
            <div><dt>Production acquisition execution</dt><dd>{rules.production_market_supported==null?"Unavailable":rules.production_market_supported?"Traditional policy; other eligibility gates apply":"Unsupported under active policy"}</dd></div>
          </dl>
          <details className="settings-evidence"><summary>Saved lineup slots</summary>
            <ul>{rules.lineup_slot_capacities.map(([id,capacity,label])=><li key={id}>{label} · {capacity}</li>)}</ul>
          </details></>:<p>Imported rules are unavailable for this selection.</p>}
      </section>
      <section className="card"><h2>Saved data and history</h2>
        <p>Browse the validated archive or inspect existing retained analyses. Run history is a bounded view.</p>
        <div className="matchup-actions">
          <button className="workspace-action" type="button" onClick={()=>navigate("history")}>Open Season Archive</button>
          <button className="workspace-action" type="button" onClick={()=>navigate("records")}>Open Record Book</button>
          <button className="workspace-action" type="button" onClick={()=>navigate("priorAnalyses")}>Open Saved Analyses</button>
          <button className="workspace-action" type="button" onClick={()=>navigate("baselineEvidence")}>Retained forecast evidence</button>
        </div>
      </section>
    </div>
    <div className="settings-grid">
      {!privateBrowser && <section className="card"><h2>About and local service</h2>
        <p><strong>FantasyOS</strong> · Manage Smarter. Win More.</p>
        <dl className="settings-facts"><div><dt>Local service</dt><dd>{health?"Connected":loading?"Checking…":"Unavailable"}</dd></div>
          <div><dt>Package / API</dt><dd>{health?health.package_version+" / "+health.api_schema_version:"Unavailable"}</dd></div>
          <div><dt>Build revision</dt><dd><code>{health?.build_revision ?? "Unavailable"}</code></dd></div></dl>
        <p>Service reachability does not verify ESPN connectivity or worker health.</p>
      </section>}
      <details className="card settings-tools" id="settings-advanced-tools">
        <summary>Advanced Tools</summary>
        <h3>Analysis and saved results</h3>
        <ul>
          <li><button id="settings-tool-simulation" className="workspace-action" type="button" onClick={()=>navigate("simulation")}>Simulation Center</button>
            <p>Configure and submit a season simulation when you want to evaluate a saved league state.</p></li>
          <li><button id="settings-tool-search" className="workspace-action" type="button" onClick={()=>openTool({destination:"simulation",actionSearch:true})}>Advanced action search</button>
            <p>Choose the teams, candidate moves and analysis budget for a custom search.</p></li>
          <li><button id="settings-tool-command" className="workspace-action" type="button" onClick={()=>openTool({destination:"playoffs",commandCenter:true})}>Playoff Race Command Center</button>
            <p>Inspect deterministic projections and compatible Monte Carlo evidence in Playoff Race.</p></li>
          <li>{retainedRunId?<button id="settings-tool-forecast" className="workspace-action" type="button"
            onClick={()=>openForecast(retainedRunId)}>Open exact retained forecast</button>:
            <button id="settings-tool-forecast" className="workspace-action" type="button" onClick={()=>navigate("baselineEvidence")}>Browse retained forecast evidence</button>}
            <p>{lookup.forecast?"Reopen the same run shown in Retained forecast, with its original snapshot and precision.":
              lookup.loading && snapshot?"Checking for an eligible forecast.":"No eligible exact forecast is available here. Browse saved baseline evidence."}</p></li>
        </ul>
        <h3>Run monitoring and local diagnostics</h3>
        <ul><li><button id="settings-tool-monitor" className="workspace-action" type="button"
          onClick={()=>openTool({destination:"simulation",monitor:true})}>Run monitor</button>
          <p>Check progress, inspect failures or reopen a completed run. Monitoring reads existing work.</p></li></ul>
        <p>See About and local service for build information. The operator guide covers credentials, storage recovery and shutdown.</p>
      </details>
    </div>
  </div>;
}

function ForecastSettings({snapshot,lookup,openForecast}:{
  snapshot:SnapshotSummary;lookup:ReturnType<typeof useSharedForecast>;openForecast:(id:string)=>void;
}){
  const {forecast,status,loading,failed,incompatible}=lookup;
  const preliminary=forecast && (!forecast.result.league_wide_precision_reached ||
    forecast.result.teams.some(team=>[team.championship,team.playoff_qualification,
      ...team.final_placements.map(row=>row.estimate)].some(estimate=>!estimate.precision_reached)));
  return <>
    {status && <p role="status">{status}</p>}
    {failed && <p role="status">{incompatible?"Incompatible forecast evidence was withheld.":"The retained forecast lookup failed."}</p>}
    {forecast?<><dl className="settings-facts">
      <div><dt>Evidence</dt><dd>{forecast.snapshot.snapshot_id===snapshot.snapshot_id?"Eligible for selected snapshot":"Eligible earlier snapshot"}</dd></div>
      <div><dt>Forecast snapshot retrieved</dt><dd>{timestamp(forecast.snapshot.retrieval_finished_at_utc) ?? "Unavailable"}</dd></div>
      <div><dt>Run completed</dt><dd>{timestamp(forecast.run.finished_at_utc) ?? "Unavailable"}</dd></div>
      <div><dt>Completed paths</dt><dd>{forecast.result.completed_paths.toLocaleString()}</dd></div>
      <div><dt>Precision</dt><dd>{preliminary?"Preliminary · precision target unmet":"Precision target reached"}</dd></div>
    </dl>{(forecast.result.incomplete_paths>0 || forecast.result.incomplete_capabilities.length>0) && <p>Some paths or analytical capabilities are incomplete.</p>}
    <button className="workspace-action" type="button" onClick={()=>openForecast(forecast.run.run_id)}>Open exact retained forecast</button></>:
      !failed && <p role="status">{loading?"Checking retained evidence…":"No eligible retained forecast is available."}</p>}
  </>;
}
