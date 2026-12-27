import type {DraftRosterEvidence} from "./draftHandoff";
import type {
  ApiErrorEnvelope,
  BackgroundRunRecord,
  BackgroundRunSubmission, BackgroundManualScenarioResultSummary, ManualScenarioRequest,
  BackgroundBaselineResultSummary,
  BackgroundActionSearchResultSummary, CandidateDetail, CandidateQueryPage, CompletedStateDetail,
  HealthResponse, FocusedAcquisitionCheck, AcquisitionOutlookResult, TradeDiscoveryResult, TransactionPlanAction, TransactionPlanResult,
  ManagerPerspectives,
  RecentLeagueResults,
  CglHistory,
  SnapshotSummary,
  WeeklyLineupDecision,
  SharedForecast,
  LeagueRefreshProfile, SnapshotRefreshRequest, SnapshotRefreshSubmission,
  SnapshotRefreshRecord, SnapshotRefreshResult,
  BackgroundProgress, BaselineAnalysisRequest, ActionSearchRequest,
  ProjectedScenarioResult, ProjectedOpportunityResult,
  ProjectedBaselineResult,
} from "../types/api";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { headers: { Accept: "application/json" }, signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("The local decision engine is not reachable.", 0);
  }
  if (!response.ok) {
    let body: ApiErrorEnvelope | undefined;
    try {
      body = (await response.json()) as ApiErrorEnvelope;
    } catch {
      // The backend contract normally supplies JSON; retain a safe generic fallback.
    }
    throw new ApiError(body?.error.message ?? `Request failed (${response.status}).`, response.status, body?.error.code);
  }
  return (await response.json()) as T;
}

async function postJson<T>(path:string,body:unknown,signal?:AbortSignal):Promise<T>{
  let response:Response;try{response=await fetch(path,{method:"POST",headers:{Accept:"application/json","Content-Type":"application/json"},body:JSON.stringify(body),signal})}catch(error){if(error instanceof DOMException&&error.name==="AbortError")throw error;throw new ApiError("The local decision engine is not reachable.",0)}
  if(!response.ok){let payload:ApiErrorEnvelope|undefined;try{payload=await response.json() as ApiErrorEnvelope}catch{/* typed fallback */}throw new ApiError(payload?.error.message??`Request failed (${response.status}).`,response.status,payload?.error.code)}return await response.json() as T;
}
async function deleteRequest(path:string,signal?:AbortSignal):Promise<void>{const response=await fetch(path,{method:"DELETE",signal});if(!response.ok){let payload:ApiErrorEnvelope|undefined;try{payload=await response.json() as ApiErrorEnvelope}catch{/* typed fallback */}throw new ApiError(payload?.error.message??`Request failed (${response.status}).`,response.status,payload?.error.code)}}

export const projectedBaselinePolicy = {
  ir_policy: "projection_based",
  waiver_boundary: "modeled_weekly_v1",
  reject_incomplete_valuations: true,
  standings_fallback_seed: null,
} as const;

export const api = {
  cglHistory: (signal?: AbortSignal) => getJson<CglHistory | null>("/api/v1/history/cgl", signal),
  projectedOpportunities: (snapshot: SnapshotSummary, team: number, counterparty: number, signal?: AbortSignal) =>
    postJson<ProjectedOpportunityResult>("/api/v1/analyses/projected-opportunities", {
      snapshot: {snapshot_id: snapshot.snapshot_id, league_id: snapshot.league_id, season: snapshot.season},
      canonical_sha256: snapshot.canonical_sha256,
      requesting_team_id: team, counterparty_team_id: counterparty,
    }, signal),
  projectedScenario: (snapshot: SnapshotSummary, scenario: ManualScenarioRequest["scenario"],
      policy: Pick<ManualScenarioRequest["simulation"], "ir_policy" | "waiver_boundary">, signal?: AbortSignal) =>
    postJson<ProjectedScenarioResult>("/api/v1/analyses/projected-scenario", {
      snapshot: {snapshot_id: snapshot.snapshot_id, league_id: snapshot.league_id, season: snapshot.season},
      canonical_sha256: snapshot.canonical_sha256,
      scenario, ...policy,
    }, signal),
  projectedBaseline: (snapshot: SnapshotSummary, signal?: AbortSignal, observedLineup = false) =>
    postJson<ProjectedBaselineResult>(observedLineup ? "/api/v1/analyses/observed-lineup-projection" : "/api/v1/analyses/projected-baseline", {
      snapshot: {snapshot_id: snapshot.snapshot_id, league_id: snapshot.league_id, season: snapshot.season},
      canonical_sha256: snapshot.canonical_sha256,
      ...projectedBaselinePolicy,
    }, signal),
  health: (signal?: AbortSignal) => getJson<HealthResponse>("/api/v1/health", signal),
  snapshots: (signal?: AbortSignal) => getJson<readonly SnapshotSummary[]>("/api/v1/snapshots", signal),
  weeklyLineup: (snapshotId: string, teamId: number, signal?: AbortSignal) =>
    getJson<WeeklyLineupDecision>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}/teams/${teamId}/weekly-lineup`, signal),
  draftRosterEvidence: (snapshotId:string,signal?:AbortSignal)=>getJson<DraftRosterEvidence>("/api/v1/snapshots/"+encodeURIComponent(snapshotId)+"/draft-roster-evidence",signal),
  snapshot: (snapshotId: string, signal?: AbortSignal) =>
    getJson<SnapshotSummary>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}`, signal),
  sharedForecast: (snapshot: SnapshotSummary, signal?: AbortSignal) =>
    getJson<SharedForecast | null>(
      `/api/v1/snapshots/${encodeURIComponent(snapshot.snapshot_id)}/shared-forecast?league_id=${snapshot.league_id}&season=${snapshot.season}`,
      signal,
    ),
  snapshotManagers: (snapshotId: string, signal?: AbortSignal) =>
    getJson<ManagerPerspectives | null>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}/managers`, signal),
  snapshotBaselineStatus: (snapshotId: string, signal?: AbortSignal) =>
    getJson<BackgroundRunRecord | null>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}/baseline-status`, signal),
  recentLeagueResults: (snapshotId: string, signal?: AbortSignal) =>
    getJson<RecentLeagueResults | null>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}/recent-results`, signal),
  leagueResults: (snapshotId: string, signal?: AbortSignal) =>
    getJson<readonly RecentLeagueResults[] | null>(`/api/v1/snapshots/${encodeURIComponent(snapshotId)}/league-results`, signal),
  refreshProfile:(signal?:AbortSignal)=>getJson<LeagueRefreshProfile>("/api/v1/refresh/profile",signal),
  submitRefresh:(request:SnapshotRefreshRequest,signal?:AbortSignal)=>postJson<SnapshotRefreshSubmission>("/api/v1/refreshes",request,signal),
  currentRefresh:(signal?:AbortSignal)=>getJson<SnapshotRefreshRecord|null>("/api/v1/refreshes/current",signal),
  refresh:(refreshId:string,signal?:AbortSignal)=>getJson<SnapshotRefreshRecord>(`/api/v1/refreshes/${encodeURIComponent(refreshId)}`,signal),
  cancelRefresh:(refreshId:string,signal?:AbortSignal)=>postJson<SnapshotRefreshRecord>(`/api/v1/refreshes/${encodeURIComponent(refreshId)}/cancel`,{},signal),
  refreshResult:(refreshId:string,signal?:AbortSignal)=>getJson<SnapshotRefreshResult>(`/api/v1/refreshes/${encodeURIComponent(refreshId)}/result`,signal),
  runs: (signal?: AbortSignal) => getJson<readonly BackgroundRunRecord[]>("/api/v1/runs?limit=50", signal),
  submitBaseline:(request:BaselineAnalysisRequest,signal?:AbortSignal)=>postJson<BackgroundRunSubmission>("/api/v1/runs/baseline",request,signal),
  checkFocusedAcquisition: (snapshot: SnapshotSummary, analysis: ActionSearchRequest, signal?: AbortSignal) =>
    postJson<FocusedAcquisitionCheck>("/api/v1/analyses/acquisition-check", {
      canonical_sha256: snapshot.canonical_sha256, analysis,
    }, signal),
  transactionPlan:(snapshot:SnapshotSummary,team:number,actions:readonly TransactionPlanAction[],discover:boolean,signal?:AbortSignal)=>
    postJson<TransactionPlanResult>("/api/v1/analyses/transaction-plan",{
      snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},
      canonical_sha256:snapshot.canonical_sha256,requesting_team_id:team,actions,discover,
    },signal),
  tradeDiscovery:(snapshot:SnapshotSummary,filters:{
    requesting_team_id:number; counterparty_team_id:number|null; target_player_id:number|null;
    position_id:number|null; include_multi_player:boolean;
  },signal?:AbortSignal)=>postJson<TradeDiscoveryResult>("/api/v1/analyses/trade-discovery",{
    snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},
    canonical_sha256:snapshot.canonical_sha256,...filters,
  },signal),
  acquisitionOutlook:(snapshot:SnapshotSummary,team:number,positionId:number|null,signal?:AbortSignal)=>
    postJson<AcquisitionOutlookResult>("/api/v1/analyses/acquisition-outlook",{
      snapshot:{snapshot_id:snapshot.snapshot_id,league_id:snapshot.league_id,season:snapshot.season},
      canonical_sha256:snapshot.canonical_sha256,requesting_team_id:team,position_id:positionId,
    },signal),
  submitFocusedAcquisition:(analysis:ActionSearchRequest,evidence:FocusedAcquisitionCheck,signal?:AbortSignal)=>
    postJson<BackgroundRunSubmission>("/api/v1/runs/focused-acquisition",{
      analysis,canonical_sha256:evidence.canonical_sha256,request_sha256:evidence.request_sha256,build:evidence.build,
    },signal),
  submitActionSearch:(request:ActionSearchRequest,signal?:AbortSignal)=>postJson<BackgroundRunSubmission>("/api/v1/runs/action-search",request,signal),
  progress:(runId:string,signal?:AbortSignal)=>getJson<BackgroundProgress>(`/api/v1/runs/${encodeURIComponent(runId)}/progress`,signal),
  cancelRun:(runId:string,signal?:AbortSignal)=>postJson<BackgroundRunRecord>(`/api/v1/runs/${encodeURIComponent(runId)}/cancel`,{},signal),
  deleteRun:(runId:string,signal?:AbortSignal)=>deleteRequest(`/api/v1/runs/${encodeURIComponent(runId)}`,signal),
  runResult: (runId: string, signal?: AbortSignal) =>
    getJson<BackgroundBaselineResultSummary>(`/api/v1/runs/${encodeURIComponent(runId)}/result`, signal),
  actionResult: (runId:string,signal?:AbortSignal)=>getJson<BackgroundActionSearchResultSummary>(`/api/v1/runs/${encodeURIComponent(runId)}/result`,signal),
  candidates: (runId:string,query:string,signal?:AbortSignal)=>getJson<CandidateQueryPage>(`/api/v1/runs/${encodeURIComponent(runId)}/candidates?${query}`,signal),
  candidate: (runId:string,candidateId:string,signal?:AbortSignal)=>getJson<CandidateDetail>(`/api/v1/runs/${encodeURIComponent(runId)}/candidates/${encodeURIComponent(candidateId)}`,signal),
  completedState: (runId:string,stateId:string,signal?:AbortSignal)=>getJson<CompletedStateDetail>(`/api/v1/runs/${encodeURIComponent(runId)}/states/${encodeURIComponent(stateId)}`,signal),
  submitManualScenario:(request:ManualScenarioRequest,signal?:AbortSignal)=>postJson<BackgroundRunSubmission>("/api/v1/runs/manual-scenario",request,signal),
  transactionFreshness:(runId:string,candidateId?:string,signal?:AbortSignal)=>
    getJson<import("../types/api").TransactionFreshness>(
      `/api/v1/runs/${encodeURIComponent(runId)}/freshness${candidateId?`?candidate_id=${encodeURIComponent(candidateId)}`:""}`,signal),
  run:(runId:string,signal?:AbortSignal)=>getJson<BackgroundRunRecord>(`/api/v1/runs/${encodeURIComponent(runId)}`,signal),
  manualScenarioResult:(runId:string,signal?:AbortSignal)=>getJson<BackgroundManualScenarioResultSummary>(`/api/v1/runs/${encodeURIComponent(runId)}/result`,signal),
};
