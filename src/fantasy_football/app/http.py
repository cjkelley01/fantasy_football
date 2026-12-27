"""Minimal versioned FastAPI surface for synchronous M6.1 execution."""

from __future__ import annotations

import logging
import os
import sqlite3
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fantasy_football.app.automatic_baseline import AutomaticBaselineScheduler
from fantasy_football.app.background import (
    BackgroundRunCoordinator,
    BackgroundRunPolicy,
    BackgroundRunStore,
)
from fantasy_football.app.contracts import (
    API_SCHEMA_VERSION,
    ActionSearchRequest,
    ActionSearchResult,
    AcquisitionOutlookRequest,
    AcquisitionOutlookResult,
    FocusedAcquisitionCheck,
    FocusedAcquisitionCheckRequest,
    FocusedAcquisitionSubmissionRequest,
    BackgroundProgress,
    BackgroundResultSummary,
    BackgroundRunRecord,
    BackgroundRunSubmission,
    BaselineAdmission,
    BaselineAnalysisRequest,
    BaselineAnalysisResult,
    CandidateDetail,
    CandidateQueryPage,
    CompletedStateDetail,
    DraftRosterEvidence,
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    LeagueRefreshProfile,
    ManualScenarioRequest,
    ManualScenarioResult,
    ProjectedBaselineRequest,
    ProjectedBaselineResult,
    TradeDiscoveryRequest,
    TransactionPlanRequest,
    TradeDiscoveryResult,
    ProjectedOpportunityRequest,
    ProjectedOpportunityResult,
    ProjectedScenarioRequest,
    ProjectedScenarioResult,
    RecentLeagueResults,
    SnapshotListQuery,
    SnapshotRefreshRecord,
    SnapshotRefreshRequest,
    SnapshotRefreshResult,
    SnapshotRefreshSubmission,
    SnapshotSelector,
    SnapshotSummary,
    WeeklyLineupDecision,
)
from fantasy_football.app.current_results import league_results, recent_league_results
from fantasy_football.app.refresh import SnapshotRefreshCoordinator
from fantasy_football.app.retained_transaction_freshness import (
    RetainedTransactionFreshness,
    assess_retained_transaction,
)
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from fantasy_football.app.settlement_monitoring import (
    SettlementMonitoring,
    SettlementStatusView,
    settlement_status,
)
from fantasy_football.app.shared_forecast import SharedForecast, shared_forecast
from fantasy_football.cgl_history import CglHistory
from fantasy_football.cgl_managers import (
    CglManagerError,
    ManagerCrosswalk,
    ManagerPerspectives,
    resolve_manager_perspectives,
)
from fantasy_football.current_week import CurrentWeekEvidenceError
from fantasy_football.evolving_state import TransactionStateError
from fantasy_football.monte_carlo import MonteCarloError
from fantasy_football.monte_carlo_precision import PrecisionError
from fantasy_football.scenario_evaluator import ScenarioEvaluationError
from fantasy_football.search_orchestration import SearchOrchestrationError
from fantasy_football.settlement_lifecycle import SettlementLifecycle
from fantasy_football.snapshot_store import (
    SnapshotIntegrityError,
    SnapshotStore,
    SnapshotStoreError,
)
from fantasy_football.unified_actions import UnifiedActionError

LOGGER = logging.getLogger(__name__)


def _error(status: int, code: str, category: str, message: str, **context) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(code=code, category=category, message=message, context=context)
    )
    return JSONResponse(status_code=status, content=payload.model_dump(mode="json"))


def create_app(
    service: ApplicationService | None = None,
    *,
    database_path: str | Path = "outputs/fantasy_football.sqlite3",
    background_coordinator: BackgroundRunCoordinator | None = None,
    refresh_coordinator: SnapshotRefreshCoordinator | None = None,
    frontend_directory: str | Path | None = None,
    launcher_run_id: str | None = None,
    history: CglHistory | None = None,
    manager_crosswalk: ManagerCrosswalk | None = None,
    settlement_monitoring: SettlementMonitoring | None = None,
) -> FastAPI:
    """Construct the credential-free local API with injectable storage/services."""

    frontend_root: Path | None = None
    if frontend_directory is not None:
        frontend_root = Path(frontend_directory).resolve()
        index_path = (frontend_root / "index.html").resolve()
        assets_path = (frontend_root / "assets").resolve()
        if (
            not index_path.is_relative_to(frontend_root)
            or not index_path.is_file()
            or not assets_path.is_relative_to(frontend_root)
            or not assets_path.is_dir()
        ):
            raise ValueError(
                f"Production frontend build is incomplete at {frontend_root}; "
                "run scripts/setup-local.ps1 to rebuild it."
            )

    application_service = service or ApplicationService(
        ApplicationDependencies(SnapshotStore(database_path))
    )
    snapshot_store = application_service.dependencies.store
    if background_coordinator is not None and background_coordinator.store.weekly_evidence_only:
        raise ValueError("Private weekly evidence cannot be exposed through application HTTP.")
    owned_refresh_coordinator = None
    automatic_baselines = None
    temporary_run_store = None
    if background_coordinator is None:
        if service is None:
            run_store_path = str(Path(database_path).with_suffix(".runs.sqlite3"))
        else:
            descriptor, run_store_path = tempfile.mkstemp(
                prefix="fantasy-football-m6-2-", suffix=".sqlite3"
            )
            os.close(descriptor)
            temporary_run_store = run_store_path
        background_coordinator = BackgroundRunCoordinator(
            application_service, BackgroundRunStore(run_store_path), BackgroundRunPolicy()
        )
    if refresh_coordinator is None and service is None:
        automatic_baselines = AutomaticBaselineScheduler(background_coordinator)
        refresh_coordinator = SnapshotRefreshCoordinator.production(
            snapshot_store, application_service, automatic_baselines.offer,
        )
        owned_refresh_coordinator = refresh_coordinator

    settlement_lifecycle = SettlementLifecycle(snapshot_store) if settlement_monitoring else None

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settlement_lifecycle is not None and settlement_monitoring is not None:
            try:
                settlement_lifecycle.initialize()
            except (SnapshotStoreError, sqlite3.Error):
                LOGGER.warning("Settlement startup could not initialize the observation journal")
            startup = settlement_status(settlement_lifecycle, settlement_monitoring)
            LOGGER.info(
                "Settlement startup state=%s unfinished=%s recovery=%s",
                startup.state, startup.unfinished, startup.recovery_status,
            )
        yield
        LOGGER.info("Application shutdown stage=coordinator_stop_requested")
        if automatic_baselines is not None:
            automatic_baselines.close()
        refresh_finished = True
        if owned_refresh_coordinator is not None:
            refresh_finished = owned_refresh_coordinator.close()
            LOGGER.info(
                "Application shutdown stage=refresh_close_complete finished=%s",
                refresh_finished,
            )
        background_finished = background_coordinator.close()
        LOGGER.info(
            "Application shutdown stage=background_close_complete finished=%s",
            background_finished,
        )
        if temporary_run_store is not None and background_finished:
            for suffix in ("", "-wal", "-shm"):
                try:
                    Path(f"{temporary_run_store}{suffix}").unlink()
                except FileNotFoundError:
                    pass
        elif temporary_run_store is not None:
            LOGGER.warning(
                "Application shutdown stage=temporary_store_retained "
                "code=background_shutdown_pending"
            )
        LOGGER.info(
            "Application shutdown stage=%s "
            "background_finished=%s refresh_finished=%s",
            "lifespan_complete" if background_finished and refresh_finished else "lifespan_pending",
            background_finished,
            refresh_finished,
        )

    app = FastAPI(
        title="Fantasy Football Application Service",
        version=API_SCHEMA_VERSION,
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.application_service = application_service
    app.state.background_coordinator = background_coordinator
    app.state.refresh_coordinator = refresh_coordinator
    app.state.temporary_run_store = temporary_run_store
    app.state.frontend_root = frontend_root
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver", "[::1]"],
    )

    @app.middleware("http")
    async def reject_untrusted_browser_origins(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin is not None and request.method not in {"GET", "HEAD", "OPTIONS"}:
            parsed = urlsplit(origin)
            if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
                "localhost", "127.0.0.1", "::1",
            }:
                return _error(
                    403, "untrusted_browser_origin", "invalid_request",
                    "State-changing requests are accepted only from a local application origin.",
                )
        return await call_next(request)

    def dependency(request: Request) -> ApplicationService:
        return request.app.state.application_service

    def runs(request: Request) -> BackgroundRunCoordinator:
        return request.app.state.background_coordinator

    def refreshes(request: Request) -> SnapshotRefreshCoordinator:
        coordinator = request.app.state.refresh_coordinator
        if coordinator is None:
            raise ApplicationServiceError(
                "snapshot_refresh_unavailable", "unsupported_configuration",
                "Snapshot refresh is unavailable in this application configuration.",
            )
        return coordinator

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(_request: Request, exc: RequestValidationError):
        fields = tuple(".".join(str(part) for part in item["loc"]) for item in exc.errors())
        return _error(422, "invalid_request_schema", "invalid_request",
                      "The request does not match API schema 1.0.", fields=",".join(fields))

    @app.exception_handler(ApplicationServiceError)
    async def service_error_handler(_request: Request, exc: ApplicationServiceError):
        status = 404 if exc.category == "not_found" else 422
        safe_context = {
            str(key): value for key, value in exc.context.items()
            if isinstance(value, (str, int, float, bool)) or value is None
        }
        return _error(status, exc.code, exc.category, str(exc), **safe_context)

    invalid_errors = (
        MonteCarloError, PrecisionError, ScenarioEvaluationError, SearchOrchestrationError,
        UnifiedActionError, TransactionStateError,
    )

    @app.exception_handler(ValueError)
    async def domain_error_handler(_request: Request, exc: ValueError):
        if isinstance(exc, invalid_errors):
            category = "invalid_scenario" if isinstance(exc, ScenarioEvaluationError) else "unsupported_configuration"
            return _error(422, "engine_request_rejected", category, str(exc))
        LOGGER.exception("Unexpected ValueError escaped the application service", exc_info=exc)
        return _error(500, "internal_engine_failure", "internal_error",
                      "The analytical engine failed unexpectedly.")

    @app.exception_handler(SnapshotStoreError)
    async def storage_error_handler(_request: Request, exc: SnapshotStoreError):
        if isinstance(exc, SnapshotIntegrityError):
            LOGGER.exception("Snapshot integrity failure", exc_info=exc)
            return _error(500, "snapshot_integrity_failure", "engine_invariant",
                          "Stored snapshot integrity validation failed.")
        return _error(422, "snapshot_store_unavailable", "invalid_request",
                      "The configured snapshot store is unavailable.")

    @app.exception_handler(Exception)
    async def unexpected_error_handler(_request: Request, exc: Exception):
        LOGGER.exception("Unexpected application failure", exc_info=exc)
        return _error(500, "internal_failure", "internal_error",
                      "An unexpected internal failure occurred.")

    @app.get("/api/v1/health", response_model=HealthResponse)
    def health(current: ApplicationService = Depends(dependency)) -> HealthResponse:
        return HealthResponse(
            package_version=current.build.package_version,
            build_revision=current.build.build_revision,
            revision_status=current.build.revision_status,
            process_id=os.getpid(),
            launcher_run_id=launcher_run_id,
        )

    @app.get("/api/v1/history/cgl", response_model=CglHistory | None)
    def cgl_history(response: Response) -> CglHistory | None:
        response.headers["Cache-Control"] = "no-store"
        return history

    @app.get("/api/v1/snapshots", response_model=tuple[SnapshotSummary, ...])
    def snapshots(
        league_id: int | None = Query(default=None, gt=0),
        season: int | None = Query(default=None, ge=2000),
        current: ApplicationService = Depends(dependency),
    ) -> tuple[SnapshotSummary, ...]:
        return current.list_snapshots(SnapshotListQuery(league_id=league_id, season=season))

    @app.get("/api/v1/snapshots/{snapshot_id}", response_model=SnapshotSummary)
    def snapshot_detail(
        snapshot_id: str,
        league_id: int | None = Query(default=None, gt=0),
        season: int | None = Query(default=None, ge=2000),
        current: ApplicationService = Depends(dependency),
    ) -> SnapshotSummary:
        return current.inspect_snapshot(
            SnapshotSelector(snapshot_id=snapshot_id, league_id=league_id, season=season)
        )

    @app.get("/api/v1/snapshots/{snapshot_id}/draft-roster-evidence", response_model=DraftRosterEvidence)
    def draft_roster_evidence(
        snapshot_id: str, current: ApplicationService = Depends(dependency),
    ) -> DraftRosterEvidence:
        return current.draft_roster_evidence(SnapshotSelector(snapshot_id=snapshot_id))

    @app.get("/api/v1/snapshots/{snapshot_id}/teams/{team_id}/weekly-lineup", response_model=WeeklyLineupDecision)
    def weekly_lineup(snapshot_id: str, team_id: int, response: Response,
                      current: ApplicationService = Depends(dependency)) -> WeeklyLineupDecision:
        response.headers["Cache-Control"] = "no-store"
        return current.weekly_lineup(SnapshotSelector(snapshot_id=snapshot_id), team_id)

    @app.get("/api/v1/snapshots/{snapshot_id}/league-results", response_model=tuple[RecentLeagueResults, ...] | None)
    def snapshot_league_results(snapshot_id: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        try:
            return league_results(snapshot_store.load(snapshot_id))
        except CurrentWeekEvidenceError as error:
            return _error(422, "league_results_unverified", "invalid_request", str(error))

    @app.get("/api/v1/snapshots/{snapshot_id}/recent-results", response_model=RecentLeagueResults | None)
    def snapshot_recent_results(snapshot_id: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        try:
            return recent_league_results(snapshot_store.load(snapshot_id))
        except CurrentWeekEvidenceError as error:
            return _error(422, "recent_results_unverified", "invalid_request", str(error))

    @app.get("/api/v1/snapshots/{snapshot_id}/shared-forecast", response_model=SharedForecast | None)
    def snapshot_shared_forecast(
        snapshot_id: str, league_id: int, season: int, response: Response,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ):
        response.headers["Cache-Control"] = "no-store"
        return shared_forecast(coordinator.service, coordinator.store, SnapshotSelector(
            snapshot_id=snapshot_id, league_id=league_id, season=season,
        ))

    @app.get("/api/v1/snapshots/{snapshot_id}/baseline-status", response_model=BackgroundRunRecord | None)
    def snapshot_baseline_status(
        snapshot_id: str, response: Response,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ):
        response.headers["Cache-Control"] = "no-store"
        return coordinator.store.current_baseline(snapshot_id)

    @app.get("/api/v1/snapshots/{snapshot_id}/managers", response_model=ManagerPerspectives | None)
    def snapshot_managers(snapshot_id: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        if manager_crosswalk is None:
            return None
        try:
            return resolve_manager_perspectives(snapshot_store.load(snapshot_id), manager_crosswalk)
        except CglManagerError as error:
            return _error(422, "manager_evidence_invalid", "invalid_request", str(error))

    @app.get("/api/v1/refresh/profile", response_model=LeagueRefreshProfile)
    def refresh_profile(
        response: Response,
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> LeagueRefreshProfile:
        response.headers["Cache-Control"] = "no-store"
        return coordinator.profile()

    @app.get("/api/v1/refresh/settlement", response_model=SettlementStatusView)
    def monitor_settlement(response: Response) -> SettlementStatusView:
        response.headers["Cache-Control"] = "no-store"
        if settlement_lifecycle is None or settlement_monitoring is None:
            return SettlementStatusView()
        return settlement_status(settlement_lifecycle, settlement_monitoring)

    @app.post(
        "/api/v1/refreshes", response_model=SnapshotRefreshSubmission,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def submit_refresh(
        body: SnapshotRefreshRequest,
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> SnapshotRefreshSubmission:
        return coordinator.submit(body)

    @app.get(
        "/api/v1/refreshes/current", response_model=SnapshotRefreshRecord | None
    )
    def current_refresh(
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> SnapshotRefreshRecord | None:
        return coordinator.current()

    @app.get("/api/v1/refreshes/{refresh_id}", response_model=SnapshotRefreshRecord)
    def get_refresh(
        refresh_id: str,
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> SnapshotRefreshRecord:
        return coordinator.get(refresh_id)

    @app.post("/api/v1/refreshes/{refresh_id}/cancel", response_model=SnapshotRefreshRecord)
    def cancel_refresh(
        refresh_id: str,
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> SnapshotRefreshRecord:
        return coordinator.cancel(refresh_id)

    @app.get("/api/v1/refreshes/{refresh_id}/result", response_model=SnapshotRefreshResult)
    def get_refresh_result(
        refresh_id: str,
        coordinator: SnapshotRefreshCoordinator = Depends(refreshes),
    ) -> SnapshotRefreshResult:
        return coordinator.result(refresh_id)

    @app.post("/api/v1/analyses/projected-baseline", response_model=ProjectedBaselineResult)
    def projected_baseline(
        body: ProjectedBaselineRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ProjectedBaselineResult:
        return current.run_projected_baseline(body)

    @app.post("/api/v1/analyses/observed-lineup-projection", response_model=ProjectedBaselineResult)
    def observed_lineup_projection(
        body: ProjectedBaselineRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ProjectedBaselineResult:
        return current.run_projected_baseline(body, observed_lineup=True)

    @app.post("/api/v1/analyses/projected-scenario", response_model=ProjectedScenarioResult)
    def projected_scenario(
        body: ProjectedScenarioRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ProjectedScenarioResult:
        return current.run_projected_scenario(body)

    @app.post("/api/v1/analyses/baseline", response_model=BaselineAnalysisResult)
    def baseline(
        body: BaselineAnalysisRequest,
        current: ApplicationService = Depends(dependency),
    ) -> BaselineAnalysisResult:
        return current.run_baseline(body)

    @app.post("/api/v1/analyses/manual-scenario", response_model=ManualScenarioResult)
    def manual_scenario(
        body: ManualScenarioRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ManualScenarioResult:
        return current.run_manual_scenario(body)

    @app.post("/api/v1/analyses/projected-opportunities", response_model=ProjectedOpportunityResult)
    def projected_opportunities(
        body: ProjectedOpportunityRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ProjectedOpportunityResult:
        return current.run_projected_opportunities(body)

    @app.post("/api/v1/analyses/transaction-plan")
    def transaction_plan(body: TransactionPlanRequest, current: ApplicationService = Depends(dependency)):
        from .transaction_plan import inspect_plan

        return inspect_plan(current, body)

    @app.post("/api/v1/analyses/trade-discovery", response_model=TradeDiscoveryResult)
    def trade_discovery(
        body: TradeDiscoveryRequest,
        current: ApplicationService = Depends(dependency),
    ) -> TradeDiscoveryResult:
        from .trade_discovery import discover_trades

        return discover_trades(current, body)

    @app.post("/api/v1/analyses/acquisition-outlook", response_model=AcquisitionOutlookResult)
    def acquisition_outlook(
        body: AcquisitionOutlookRequest,
        current: ApplicationService = Depends(dependency),
    ) -> AcquisitionOutlookResult:
        from .acquisition_outlook import discover_acquisitions

        return discover_acquisitions(current, body)

    @app.post("/api/v1/analyses/acquisition-check", response_model=FocusedAcquisitionCheck)
    def focused_acquisition_check(
        body: FocusedAcquisitionCheckRequest,
        current: ApplicationService = Depends(dependency),
    ) -> FocusedAcquisitionCheck:
        return current.check_focused_acquisition(body)

    @app.post(
        "/api/v1/runs/focused-acquisition", response_model=BackgroundRunSubmission,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def submit_focused_acquisition(
        body: FocusedAcquisitionSubmissionRequest,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> BackgroundRunSubmission:
        return coordinator.submit_checked_acquisition(body)

    @app.post("/api/v1/analyses/action-search", response_model=ActionSearchResult)
    def action_search(
        body: ActionSearchRequest,
        current: ApplicationService = Depends(dependency),
    ) -> ActionSearchResult:
        if body.candidate_search.exact_standalone_acquisition:
            raise ApplicationServiceError(
                "focused_acquisition_check_required", "invalid_request",
                "Submit the exact focused acquisition with its checked evidence.",
            )
        return current.run_action_search(body)

    @app.post(
        "/api/v1/runs/baseline", response_model=BackgroundRunSubmission,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def submit_baseline(
        body: BaselineAnalysisRequest,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> BackgroundRunSubmission:
        return coordinator.submit("baseline", body)

    @app.post("/api/v1/runs/baseline/ensure", response_model=BaselineAdmission)
    def ensure_baseline(
        body: BaselineAnalysisRequest,
        response: Response,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> BaselineAdmission:
        admission = coordinator.ensure_baseline(body)
        response.status_code = status.HTTP_200_OK if admission.reused else status.HTTP_202_ACCEPTED
        return admission

    @app.post(
        "/api/v1/runs/manual-scenario", response_model=BackgroundRunSubmission,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def submit_manual(
        body: ManualScenarioRequest,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> BackgroundRunSubmission:
        return coordinator.submit("manual_scenario", body)

    @app.post(
        "/api/v1/runs/action-search", response_model=BackgroundRunSubmission,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def submit_search(
        body: ActionSearchRequest,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> BackgroundRunSubmission:
        return coordinator.submit("action_search", body)

    @app.get("/api/v1/runs", response_model=tuple[BackgroundRunRecord, ...])
    def list_runs(
        run_status: str | None = Query(default=None, alias="status"),
        limit: int = Query(default=50, ge=1, le=200),
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> tuple[BackgroundRunRecord, ...]:
        return coordinator.store.list(status=run_status, limit=limit)

    @app.get("/api/v1/runs/{run_id}", response_model=BackgroundRunRecord)
    def get_run(
        run_id: str, coordinator: BackgroundRunCoordinator = Depends(runs)
    ) -> BackgroundRunRecord:
        return coordinator.store.get(run_id)

    @app.get("/api/v1/runs/{run_id}/progress", response_model=BackgroundProgress)
    def get_progress(
        run_id: str, coordinator: BackgroundRunCoordinator = Depends(runs)
    ) -> BackgroundProgress:
        return coordinator.store.progress(run_id)

    @app.post("/api/v1/runs/{run_id}/cancel", response_model=BackgroundRunRecord)
    def cancel_run(
        run_id: str, coordinator: BackgroundRunCoordinator = Depends(runs)
    ) -> BackgroundRunRecord:
        return coordinator.cancel(run_id)

    @app.get("/api/v1/runs/{run_id}/result", response_model=BackgroundResultSummary)
    def get_result(
        run_id: str, coordinator: BackgroundRunCoordinator = Depends(runs)
    ) -> BackgroundResultSummary:
        return coordinator.store.result(run_id)

    @app.get("/api/v1/runs/{run_id}/freshness", response_model=RetainedTransactionFreshness)
    def get_transaction_freshness(
        run_id: str,
        response: Response,
        candidate_id: str | None = Query(default=None, min_length=1),
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> RetainedTransactionFreshness:
        response.headers["Cache-Control"] = "no-store"
        return assess_retained_transaction(coordinator, run_id, candidate_id)

    @app.get("/api/v1/runs/{run_id}/candidates", response_model=CandidateQueryPage)
    def query_candidates(
        run_id: str,
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
        sort_key: str = Query(default="candidate_id"),
        direction: str = Query(default="asc"),
        ordering: str | None = None,
        authorization: str | None = None,
        acquisition_status: str | None = None,
        evaluated: bool | None = None,
        team_id: int | None = Query(default=None, gt=0),
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> CandidateQueryPage:
        return coordinator.store.query_candidates(
            run_id, offset=offset, limit=limit, sort_key=sort_key, direction=direction,
            ordering=ordering, authorization=authorization,
            acquisition_status=acquisition_status, evaluated=evaluated, team_id=team_id,
        )

    @app.get(
        "/api/v1/runs/{run_id}/candidates/{candidate_id}", response_model=CandidateDetail
    )
    def candidate_detail(
        run_id: str, candidate_id: str,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> CandidateDetail:
        return coordinator.store.candidate_detail(run_id, candidate_id)

    @app.get(
        "/api/v1/runs/{run_id}/states/{state_id}", response_model=CompletedStateDetail
    )
    def state_detail(
        run_id: str, state_id: str,
        coordinator: BackgroundRunCoordinator = Depends(runs),
    ) -> CompletedStateDetail:
        return coordinator.store.state_detail(run_id, state_id)

    @app.delete("/api/v1/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_run(
        run_id: str, coordinator: BackgroundRunCoordinator = Depends(runs)
    ) -> Response:
        coordinator.store.delete(run_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    if frontend_root is not None:

        @app.get("/assets/{asset_path:path}", include_in_schema=False)
        def frontend_asset(asset_path: str) -> FileResponse:
            assets_root = (frontend_root / "assets").resolve()
            requested = (assets_root / asset_path).resolve()
            if not requested.is_relative_to(assets_root) or not requested.is_file():
                raise ApplicationServiceError(
                    "frontend_asset_not_found", "not_found",
                    "The requested frontend asset does not exist.",
                )
            return FileResponse(requested)

        @app.get("/{frontend_path:path}", include_in_schema=False)
        def frontend_navigation(frontend_path: str) -> FileResponse:
            # Vite emits all files beneath /assets. Other extension-bearing paths are
            # missing resources, not client-side routes, and must not receive the SPA.
            if frontend_path == "api" or frontend_path.startswith("api/"):
                raise ApplicationServiceError(
                    "api_route_not_found", "not_found",
                    "The requested API route does not exist.",
                )
            path_parts = Path(frontend_path).parts
            if (
                frontend_path
                and (Path(frontend_path).suffix or any(part.startswith(".") for part in path_parts))
            ):
                raise ApplicationServiceError(
                    "frontend_resource_not_found", "not_found",
                    "The requested frontend resource does not exist.",
                )
            return FileResponse(frontend_root / "index.html")

    return app
