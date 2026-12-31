"""Bounded local background execution and durable M6.2 result delivery."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import time
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event, RLock
from typing import Literal
from uuid import uuid4

from pydantic import ValidationError

from fantasy_football.app.decision_performance import annotate, enabled, measure_call, measured, observed, queued
from fantasy_football.app.contracts import (
    ActionSearchRequest,
    BackgroundProgress,
    BackgroundResultSummary,
    BackgroundRunRecord,
    BackgroundRunSubmission,
    BaselineAdmission,
    BaselineAnalysisRequest,
    FocusedAcquisitionSubmissionRequest,
    BaselineAnalysisResult,
    BuildProvenance,
    CandidateActionDetail,
    CandidateDetail,
    CandidateQueryPage,
    CandidateSummary,
    CompletedStateDetail,
    ManualScenarioRequest,
    RetainedActionSearchContext,
    RetainedFocusedMove,
    TeamScenarioResult,
)
from fantasy_football.app.service import (
    ApplicationService,
    ApplicationServiceError,
    _sha256,
)
from fantasy_football.app.weekly_matchup_retained import (
    MAX_WEEKLY_SECONDS,
    WEEKLY_RUN_KIND,
    PrivateWeeklyDelivery,
    SealedWeeklyEvidence,
    WeeklyEvidenceRequest,
    execute_weekly_evidence,
    require_weekly_current,
    verify_weekly_request,
    verify_weekly_result,
)
from fantasy_football.monte_carlo import (
    MonteCarloCancelled,
    TransactionValuationIncomplete,
)
from fantasy_football.monte_carlo_parallel import ParallelExecutionConfiguration
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from fantasy_football.postseason import PostseasonCapabilityError
from fantasy_football.snapshot_store import SnapshotStoreError

_ACTIVE = ("queued", "running", "cancel_requested")
_TERMINAL = ("completed", "cancelled", "failed", "interrupted")
_TERMINAL_METADATA_RESERVE_BYTES = 4_096
LOGGER = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _text(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _parse(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _digest(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class BackgroundRunPolicy:
    maximum_active_runs: int = 1
    maximum_pending_runs: int = 8
    maximum_engine_workers_per_run: int = 2
    maximum_total_engine_workers: int = 2
    maximum_wall_clock_seconds: float = 3_600.0
    maximum_evaluation_states: int = 1_000
    maximum_paths_per_state: int = 10_000
    maximum_baseline_paths: int = 10_000
    maximum_manual_scenario_paths: int = 10_000
    retention_seconds: int = 86_400
    maximum_retained_runs: int = 100
    maximum_result_store_bytes: int = 1_000_000_000

    def __post_init__(self) -> None:
        for name in (
            "maximum_active_runs", "maximum_pending_runs",
            "maximum_engine_workers_per_run", "maximum_total_engine_workers",
            "maximum_evaluation_states",
            "maximum_paths_per_state", "retention_seconds", "maximum_retained_runs",
            "maximum_result_store_bytes", "maximum_baseline_paths",
            "maximum_manual_scenario_paths",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.maximum_wall_clock_seconds <= 0:
            raise ValueError("maximum_wall_clock_seconds must be positive")


class BackgroundRunStore:
    """SQLite metadata/result owner; no analytical decisions live here."""

    def __init__(self, path: str | Path, *, weekly_evidence_only: bool = False):
        self.path = str(Path(path))
        self.weekly_evidence_only = weekly_evidence_only is True
        self.instance_id = str(uuid4())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        self._acquire_lease()
        try:
            self._verify_run_store_scope()
            self.mark_stale_interrupted()
        except Exception:
            self.release_lease()
            raise

    def _verify_run_store_scope(self) -> None:
        with self._connection() as connection:
            marked = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE name='private_weekly_evidence_v1'"
            ).fetchone() is not None
            conflicting = connection.execute(
                "SELECT 1 FROM runs WHERE (run_type = ?) != ? LIMIT 1",
                (WEEKLY_RUN_KIND, self.weekly_evidence_only),
            ).fetchone()
            if conflicting or (marked and not self.weekly_evidence_only):
                raise ValueError("Retained weekly evidence and ordinary runs require separate stores.")
            if self.weekly_evidence_only and not marked:
                connection.execute(
                    "CREATE TABLE private_weekly_evidence_v1 (version INTEGER PRIMARY KEY)"
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript("""
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=FULL;
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY, run_type TEXT NOT NULL, status TEXT NOT NULL,
                    request_json TEXT NOT NULL, request_sha256 TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL, build_json TEXT NOT NULL,
                    created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT,
                    expires_at TEXT NOT NULL, progress_json TEXT NOT NULL,
                    result_json TEXT, stop_reason TEXT, error_code TEXT, error_message TEXT
                );
                CREATE INDEX IF NOT EXISTS runs_by_created ON runs(created_at DESC, run_id);
                CREATE TABLE IF NOT EXISTS candidates (
                    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                    candidate_id TEXT NOT NULL, state_sha256 TEXT NOT NULL,
                    ordering_name TEXT NOT NULL, authorization TEXT NOT NULL,
                    acquisition_status TEXT NOT NULL, evaluated_paths INTEGER NOT NULL,
                    improvement REAL, competitive INTEGER NOT NULL, precision_reached INTEGER NOT NULL,
                    summary_json TEXT NOT NULL, detail_json TEXT NOT NULL,
                    PRIMARY KEY(run_id, candidate_id)
                );
                CREATE INDEX IF NOT EXISTS candidates_by_state
                    ON candidates(run_id, state_sha256, candidate_id);
                CREATE TABLE IF NOT EXISTS application_lease (
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    instance_id TEXT NOT NULL, process_id INTEGER NOT NULL,
                    acquired_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS candidate_teams (
                    run_id TEXT NOT NULL, candidate_id TEXT NOT NULL, team_id INTEGER NOT NULL,
                    PRIMARY KEY(run_id,candidate_id,team_id),
                    FOREIGN KEY(run_id,candidate_id) REFERENCES candidates(run_id,candidate_id)
                        ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS state_evaluations (
                    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                    state_sha256 TEXT NOT NULL, teams_json TEXT NOT NULL,
                    PRIMARY KEY(run_id,state_sha256)
                );
            """)

    @staticmethod
    def _process_alive(process_id: int) -> bool:
        if process_id == os.getpid():
            return True
        if os.name == "nt":
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
            process_query_limited_information = 0x1000
            handle = kernel32.OpenProcess(
                process_query_limited_information, False, process_id
            )
            if handle:
                kernel32.CloseHandle(handle)
                return True
            # Access denied also proves that a process currently owns the PID.
            return ctypes.get_last_error() == 5
        try:
            os.kill(process_id, 0)
        except OSError:
            return False
        return True

    def _acquire_lease(self) -> None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT instance_id,process_id FROM application_lease WHERE singleton=1"
            ).fetchone()
            if row is not None and self._process_alive(row["process_id"]):
                raise ApplicationServiceError(
                    "background_store_in_use", "resource_exhausted",
                    "The background run store is already owned by a live application process.",
                )
            connection.execute("DELETE FROM application_lease WHERE singleton=1")
            connection.execute(
                "INSERT INTO application_lease VALUES (1,?,?,?)",
                (self.instance_id, os.getpid(), _text(_now())),
            )

    def release_lease(self) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM application_lease WHERE singleton=1 AND instance_id=?",
                (self.instance_id,),
            )

    def mark_stale_interrupted(self) -> None:
        finished = _text(_now())
        with self._connection() as connection:
            connection.execute(
                "UPDATE runs SET status='interrupted',finished_at=?,stop_reason='process_restart',"
                "error_code='process_interrupted',error_message='The prior application process ended before this run reached a terminal state.' "
                "WHERE status IN ('queued','running','cancel_requested')",
                (finished,),
            )

    @staticmethod
    def _logical_storage_bytes(connection: sqlite3.Connection) -> int:
        run_bytes = connection.execute(
            "SELECT coalesce(sum(length(request_json)+length(build_json)+length(progress_json)"
            "+coalesce(length(result_json),0)),0) FROM runs"
        ).fetchone()[0]
        candidate_bytes = connection.execute(
            "SELECT coalesce(sum(length(summary_json)+length(detail_json)),0) FROM candidates"
        ).fetchone()[0]
        evaluation_bytes = connection.execute(
            "SELECT coalesce(sum(length(teams_json)),0) FROM state_evaluations"
        ).fetchone()[0]
        return run_bytes + candidate_bytes + evaluation_bytes

    def logical_storage_bytes(self) -> int:
        with self._connection() as connection:
            return self._logical_storage_bytes(connection)

    def create(self, run_id: str, run_type: str, request_json: str, snapshot_id: str,
               build: BuildProvenance, expires: datetime,
               *, maximum_storage_bytes: int | None = None,
               maintenance_intent_id: str | None = None) -> BackgroundRunSubmission:
        if (run_type == WEEKLY_RUN_KIND) != self.weekly_evidence_only:
            raise ValueError("Run type is unavailable in this run store.")
        created = _now()
        progress = BackgroundProgress(run_id=run_id, status="queued", stage="queued")
        with self._connection() as connection:
            if maintenance_intent_id is not None:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS baseline_maintenance_attempts_v1 (
                           intent_id TEXT PRIMARY KEY NOT NULL, run_id TEXT UNIQUE NOT NULL
                       )"""
                )
                connection.execute(
                    "INSERT INTO baseline_maintenance_attempts_v1 VALUES (?, ?)",
                    (maintenance_intent_id, run_id),
                )
            connection.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (run_id, run_type, "queued", request_json, _digest(request_json), snapshot_id,
                 build.model_dump_json(), _text(created), None, None, _text(expires),
                 progress.model_dump_json(), None, None, None, None),
            )
            if (
                maximum_storage_bytes is not None
                and self._logical_storage_bytes(connection) + _TERMINAL_METADATA_RESERVE_BYTES
                > maximum_storage_bytes
            ):
                raise ApplicationServiceError(
                    "background_storage_limit_exceeded", "resource_exhausted",
                    "The background result store reached its configured storage limit.",
                )
        return BackgroundRunSubmission(
            run_id=run_id, run_type=run_type, status="queued", created_at_utc=created
        )

    def maintenance_attempt(self, intent_id: str) -> str | None:
        """Read the permanent admission marker even after normal run expiration."""
        with self._connection() as connection:
            if connection.execute(
                """SELECT 1 FROM sqlite_master WHERE type='table'
                   AND name='baseline_maintenance_attempts_v1'"""
            ).fetchone() is None:
                return None
            row = connection.execute(
                "SELECT run_id FROM baseline_maintenance_attempts_v1 WHERE intent_id=?",
                (intent_id,),
            ).fetchone()
            return row["run_id"] if row is not None else None

    def _row(self, run_id: str) -> sqlite3.Row:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise ApplicationServiceError(
                "run_not_found", "not_found", "The requested analysis run does not exist.",
                run_id=run_id,
            )
        if row["status"] in _TERMINAL and _parse(row["expires_at"]) <= _now():
            # Keep lookup read-only; the retention sweep removes expired rows.
            raise ApplicationServiceError(
                "run_expired", "not_found", "The requested analysis run has expired.",
                run_id=run_id,
            )
        return row

    @staticmethod
    def _record(row: sqlite3.Row) -> BackgroundRunRecord:
        search_context = None
        if (row["run_type"] == "action_search" and row["status"] == "completed"
                and _digest(row["request_json"]) == row["request_sha256"]):
            try:
                request = ActionSearchRequest.model_validate_json(row["request_json"])
            except ValidationError:
                request = None
            if request is not None and request.snapshot.snapshot_id == row["snapshot_id"]:
                candidate_search = request.candidate_search
                search_context = RetainedActionSearchContext(
                    requesting_team_id=candidate_search.requesting_team_id,
                    focused_move=RetainedFocusedMove(
                        acquired_player_id=candidate_search.acquisition_player_ids[0],
                        dropped_player_id=(candidate_search.eligible_drop_player_ids or (None,))[0],
                    ) if (
                        candidate_search.exact_standalone_acquisition
                        and len(candidate_search.acquisition_player_ids) == 1
                        and candidate_search.eligible_drop_player_ids is not None
                        and len(candidate_search.eligible_drop_player_ids) <= 1
                    ) else None,
                    includes_acquisitions=(
                        "acquisition" in candidate_search.action_families
                        and any("acquisition" in order for order in candidate_search.action_orderings)
                    ),
                )
        mixed_plan = None
        plan_team = None
        if (row["run_type"] == "manual_scenario" and '"mixed_plan":' in row["request_json"]
                and _digest(row["request_json"]) == row["request_sha256"]):
            try:
                manual = ManualScenarioRequest.model_validate_json(row["request_json"])
            except ValidationError:
                pass
            else:
                if manual.mixed_plan is not None and manual.snapshot.snapshot_id == row["snapshot_id"]:
                    mixed_plan = True
                    plan_team = manual.mixed_plan.plan.requesting_team_id
        return BackgroundRunRecord(
            run_id=row["run_id"], run_type=row["run_type"], status=row["status"],
            request_sha256=row["request_sha256"], snapshot_id=row["snapshot_id"],
            build=BuildProvenance.model_validate_json(row["build_json"]),
            created_at_utc=_parse(row["created_at"]), started_at_utc=_parse(row["started_at"]),
            finished_at_utc=_parse(row["finished_at"]), expires_at_utc=_parse(row["expires_at"]),
            stop_reason=row["stop_reason"], error_code=row["error_code"],
            error_message=row["error_message"], result_available=row["result_json"] is not None,
            action_search_context=search_context, mixed_plan=mixed_plan, plan_requesting_team_id=plan_team,
        )

    def get(self, run_id: str) -> BackgroundRunRecord:
        return self._record(self._row(run_id))

    def list(self, *, status: str | None = None, limit: int = 50) -> tuple[BackgroundRunRecord, ...]:
        if limit < 1 or limit > 200:
            raise ApplicationServiceError("invalid_run_limit", "invalid_request", "Run list limit must be between 1 and 200.")
        sql, values = "SELECT * FROM runs", []
        if status is not None:
            if status not in (*_ACTIVE, *_TERMINAL):
                raise ApplicationServiceError("invalid_run_status", "invalid_request", "Run status filter is unsupported.")
            sql, values = sql + " WHERE status=?", [status]
        sql += " ORDER BY created_at DESC,run_id LIMIT ?"
        values.append(limit)
        with self._connection() as connection:
            return tuple(self._record(row) for row in connection.execute(sql, values))

    def active_count(self) -> int:
        with self._connection() as connection:
            return connection.execute(
                "SELECT count(*) FROM runs WHERE status IN ('queued','running','cancel_requested')"
            ).fetchone()[0]

    def retained_baselines(self) -> tuple[sqlite3.Row, ...]:
        with self._connection() as connection:
            return tuple(connection.execute(
                "SELECT run_id, snapshot_id, request_json, request_sha256 FROM runs "
                "WHERE run_type='baseline' AND status='completed' "
                "AND result_json IS NOT NULL AND expires_at>? "
                "ORDER BY finished_at DESC, created_at DESC, run_id",
                (_text(_now()),),
            ))

    def current_baseline(self, snapshot_id: str) -> BackgroundRunRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM runs WHERE snapshot_id=? AND run_type='baseline' "
                "AND (status IN ('queued','running','cancel_requested') OR expires_at>?) "
                "ORDER BY CASE status WHEN 'running' THEN 0 WHEN 'queued' THEN 1 "
                "WHEN 'cancel_requested' THEN 2 ELSE 3 END, created_at DESC, run_id LIMIT 1",
                (snapshot_id, _text(_now())),
            ).fetchone()
        return self._record(row) if row is not None else None

    def matching_baselines(self, snapshot_id: str, request_json: str) -> tuple[sqlite3.Row, ...]:
        with self._connection() as connection:
            return tuple(connection.execute(
                "SELECT run_id, status, created_at, result_json, build_json FROM runs "
                "WHERE run_type='baseline' AND snapshot_id=? AND request_sha256=? AND request_json=? "
                "AND (status IN ('queued','running') OR "
                "(status='completed' AND result_json IS NOT NULL AND expires_at>?)) "
                "ORDER BY CASE WHEN status IN ('queued','running') THEN 0 ELSE 1 END, "
                "finished_at DESC, created_at, run_id",
                (snapshot_id, _digest(request_json), request_json, _text(_now())),
            ))

    def active_ids(self) -> tuple[str, ...]:
        with self._connection() as connection:
            return tuple(
                row[0] for row in connection.execute(
                    "SELECT run_id FROM runs WHERE status IN ('queued','running','cancel_requested') "
                    "ORDER BY created_at,run_id"
                )
            )

    def transition_running(self, run_id: str) -> bool:
        progress = BackgroundProgress(run_id=run_id, status="running", stage="preparing")
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE runs SET status='running',started_at=?,progress_json=? WHERE run_id=? AND status='queued'",
                (_text(_now()), progress.model_dump_json(), run_id),
            )
        return cursor.rowcount == 1

    def fail_queued_submission(self, run_id: str) -> bool:
        """Atomically fail work that could not be admitted to the executor."""

        row = self._row(run_id)
        progress = BackgroundProgress.model_validate_json(row["progress_json"]).model_copy(
            update={
                "status": "failed",
                "stage": "failed",
                "stop_reason": "executor_submission_failed",
            }
        )
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE runs SET status='failed',finished_at=?,stop_reason=?,error_code=?,"
                "error_message=?,progress_json=? WHERE run_id=? AND status='queued'",
                (
                    _text(_now()),
                    "executor_submission_failed",
                    "background_submission_failed",
                    "The local background executor rejected the analysis before it started.",
                    progress.model_dump_json(),
                    run_id,
                ),
            )
        return cursor.rowcount == 1

    def progress(self, run_id: str) -> BackgroundProgress:
        return BackgroundProgress.model_validate_json(self._row(run_id)["progress_json"])

    def set_progress(self, run_id: str, progress: BackgroundProgress) -> None:
        with self._connection() as connection:
            connection.execute(
                "UPDATE runs SET progress_json=? WHERE run_id=? AND status IN ('running','cancel_requested')",
                (progress.model_dump_json(), run_id),
            )

    def request_cancel(self, run_id: str, *, reason: str = "user_cancelled") -> BackgroundRunRecord:
        row = self._row(run_id)
        if row["status"] in _TERMINAL:
            return self._record(row)
        with self._connection() as connection:
            if row["status"] == "queued":
                progress = BackgroundProgress.model_validate_json(row["progress_json"]).model_copy(
                    update={"status": "cancelled", "stage": "cancelled", "stop_reason": reason}
                )
                connection.execute(
                    "UPDATE runs SET status='cancelled',finished_at=?,stop_reason=?,progress_json=? WHERE run_id=? AND status='queued'",
                    (_text(_now()), reason, progress.model_dump_json(), run_id),
                )
            connection.execute(
                "UPDATE runs SET status='cancel_requested',stop_reason=? WHERE run_id=? AND status='running'",
                (reason, run_id),
            )
        return self.get(run_id)

    def finish(self, run_id: str, status: str, *, result_json: str | None = None,
               stop_reason: str | None = None, error_code: str | None = None,
               error_message: str | None = None,
               maximum_storage_bytes: int | None = None) -> bool:
        if status not in _TERMINAL:
            raise ValueError("finish requires a terminal status")
        row = self._row(run_id)
        progress = BackgroundProgress.model_validate_json(row["progress_json"]).model_copy(
            update={"status": status, "stage": status, "stop_reason": stop_reason}
        )
        expected_status = {
            "completed": "running",
            "failed": "running",
            "cancelled": "cancel_requested",
            "interrupted": "running",
        }[status]
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE runs SET status=?,finished_at=?,result_json=?,stop_reason=?,error_code=?,error_message=?,progress_json=? "
                "WHERE run_id=? AND status=?",
                (status, _text(_now()), result_json, stop_reason, error_code, error_message,
                 progress.model_dump_json(), run_id, expected_status),
            )
            if (
                cursor.rowcount == 1
                and maximum_storage_bytes is not None
                and self._logical_storage_bytes(connection) > maximum_storage_bytes
            ):
                raise ApplicationServiceError(
                    "background_storage_limit_exceeded", "resource_exhausted",
                    "The background result store reached its configured storage limit.",
                )
        return cursor.rowcount == 1

    def exact_weekly_attempt(self, request_json: str) -> str | None:
        digest = _digest(request_json)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT run_id,request_sha256,request_json FROM runs "
                "WHERE run_type=? AND (request_sha256=? OR request_json=?)",
                (WEEKLY_RUN_KIND, digest, request_json),
            ).fetchall()
        if len(rows) > 1 or any(
            row["request_sha256"] != digest or row["request_json"] != request_json for row in rows
        ):
            raise ValueError("Conflicting retained weekly attempts for the exact request.")
        return rows[0]["run_id"] if rows else None

    def retained_baseline_request(self, run_id: str) -> BaselineAnalysisRequest:
        return self._retained_request(run_id, "baseline", BaselineAnalysisRequest)

    def retained_action_search_request(self, run_id: str) -> ActionSearchRequest:
        return self._retained_request(run_id, "action_search", ActionSearchRequest)

    def retained_manual_scenario_request(self, run_id: str) -> ManualScenarioRequest:
        return self._retained_request(run_id, "manual_scenario", ManualScenarioRequest)

    def _retained_request(self, run_id, run_type, contract):
        """Verify and reopen the exact request behind a retained result."""
        row = self._row(run_id)
        if (
            row["run_type"] != run_type or row["status"] != "completed"
            or row["result_json"] is None or _digest(row["request_json"]) != row["request_sha256"]
        ):
            raise ApplicationServiceError(
                "retained_request_unverified", "invalid_request",
                "The completed analysis request could not be verified.", run_id=run_id,
            )
        request = contract.model_validate_json(row["request_json"])
        if request.snapshot.snapshot_id != row["snapshot_id"]:
            raise ApplicationServiceError(
                "retained_request_unverified", "invalid_request",
                "The analysis source identity disagrees with its retained request.", run_id=run_id,
            )
        return request

    @observed("retained_result", "read_only")
    @measured("result_retrieval")
    def result(self, run_id: str) -> BackgroundResultSummary:
        row = self._row(run_id)
        if row["status"] != "completed" or row["result_json"] is None:
            raise ApplicationServiceError(
                "result_not_available", "invalid_request",
                "A completed result is not available for this run.", run_id=run_id,
            )
        result = json.loads(row["result_json"])
        run = self._record(row)
        source = result.get("provenance") if isinstance(result, dict) else None
        annotate(run_id=run_id, run_type=run.run_type, snapshot_id=run.snapshot_id,
                 canonical_sha256=source.get("canonical_sha256") if isinstance(source, dict) else None,
                 build_revision=run.build.build_revision)
        scenario = None
        if run.run_type == "manual_scenario":
            request = self.retained_manual_scenario_request(run_id)
            provenance = result.get("provenance") if isinstance(result, dict) else None
            if (
                not isinstance(provenance, dict)
                or request.scenario.scenario_id != result.get("scenario_id")
                or provenance.get("snapshot_id") != run.snapshot_id
                or provenance.get("effective_request_sha256") != _sha256(request.model_dump(mode="json"))
            ):
                raise ApplicationServiceError(
                    "retained_request_unverified", "invalid_request",
                    "The saved scenario does not match the retained result.", run_id=run_id,
                )
            if request.mixed_plan is not None and (
                result.get("mixed_plan") != request.mixed_plan.model_dump(mode="json")
                or result.get("scenario_sha256") != request.mixed_plan.checked_plan_sha256
                or result.get("mixed_plan_state_sha256") != list(request.mixed_plan.ordered_state_sha256)
                or provenance.get("canonical_sha256") != request.mixed_plan.plan.canonical_sha256
                or request.mixed_plan.build != run.build
            ):
                raise ApplicationServiceError("retained_request_unverified", "invalid_request",
                                              "The retained mixed plan evidence differs from its exact request.")
            scenario = request.scenario
        return BackgroundResultSummary(run=run, result=result, proposed_scenario=scenario)

    def add_candidate(
        self, run_id: str, item, raw, *, maximum_storage_bytes: int | None = None,
        destination_slot_id: int | None = None,
    ) -> None:
        summary = CandidateSummary(
            candidate_id=item.candidate_id, completed_state_sha256=item.completed_state_sha256,
            ordering=str(item.ordering), transaction_authorization=str(item.execution_status),
            acquisition_condition=str(item.acquisition_status), evaluated_paths=item.evaluated_paths,
            requester_championship_difference_probability_points=item.requester_championship_difference,
            statistically_competitive=item.statistically_competitive,
            precision_reached=item.precision_reached, caveats=item.execution_caveats,
        )
        detail = {
            "actions": [
                {name: getattr(action, name) for name in CandidateActionDetail.model_fields}
                for action in raw.actions
            ],
            "required_assumptions": list(raw.required_assumptions),
            "structural_intermediate_only": raw.structural_intermediate_only,
        }
        if destination_slot_id is not None:
            detail["destination_slot_id"] = destination_slot_id
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO candidates VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (run_id, item.candidate_id, item.completed_state_sha256, str(item.ordering),
                 str(item.execution_status), str(item.acquisition_status), item.evaluated_paths,
                 item.requester_championship_difference, int(item.statistically_competitive),
                 int(item.precision_reached), summary.model_dump_json(),
                 json.dumps(detail, sort_keys=True, separators=(",", ":"))),
            )
            team_ids = sorted({
                team_id for action in raw.actions
                for team_id in (action.team_id, action.counterparty_team_id)
                if team_id is not None
            })
            connection.executemany(
                "INSERT INTO candidate_teams VALUES (?,?,?)",
                ((run_id, item.candidate_id, team_id) for team_id in team_ids),
            )
            if maximum_storage_bytes is not None:
                if (
                    self._logical_storage_bytes(connection) + _TERMINAL_METADATA_RESERVE_BYTES
                    > maximum_storage_bytes
                ):
                    raise ApplicationServiceError(
                        "background_storage_limit_exceeded", "resource_exhausted",
                        "The background result store reached its configured storage limit.",
                    )

    def storage_bytes(self) -> int:
        total = 0
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{self.path}{suffix}")
            try:
                total += candidate.stat().st_size
            except FileNotFoundError:
                # SQLite may delete a transient WAL/SHM file between directory
                # observation and stat, especially on Windows when the final
                # connection closes. A missing sidecar contributes zero bytes.
                continue
        return total

    def query_candidates(self, run_id: str, *, offset: int, limit: int,
                         sort_key: str, direction: str, ordering: str | None = None,
                         authorization: str | None = None, acquisition_status: str | None = None,
                         evaluated: bool | None = None, team_id: int | None = None) -> CandidateQueryPage:
        self.result(run_id)
        if offset < 0 or limit < 1 or limit > 200:
            raise ApplicationServiceError("invalid_page", "invalid_request", "Candidate page bounds are invalid.")
        columns = {
            "candidate_id": "candidate_id", "evaluated_paths": "evaluated_paths",
            "requester_improvement": "improvement",
        }
        if sort_key not in columns or direction not in {"asc", "desc"}:
            raise ApplicationServiceError("invalid_candidate_sort", "invalid_request", "Candidate sort is unsupported.")
        allowed_orderings = {
            "standalone_trade", "standalone_chain", "standalone_acquisition",
            "trade_then_acquisition", "acquisition_then_trade",
            "chain_then_acquisition", "multiple_acquisitions",
        }
        if ordering is not None and ordering not in allowed_orderings:
            raise ApplicationServiceError("invalid_candidate_filter", "invalid_request", "Candidate ordering filter is unsupported.")
        if authorization is not None and authorization not in {"transaction_authorized", "structural_hypothetical"}:
            raise ApplicationServiceError("invalid_candidate_filter", "invalid_request", "Authorization filter is unsupported.")
        if acquisition_status is not None and acquisition_status not in {"not_applicable", "immediate_free_agent", "conditional_waiver"}:
            raise ApplicationServiceError("invalid_candidate_filter", "invalid_request", "Acquisition-status filter is unsupported.")
        if team_id is not None and team_id < 1:
            raise ApplicationServiceError("invalid_candidate_filter", "invalid_request", "Team filter must be positive.")
        clauses, values = ["run_id=?"], [run_id]
        for column, value in (("ordering_name", ordering), ("authorization", authorization),
                              ("acquisition_status", acquisition_status)):
            if value is not None:
                clauses.append(f"{column}=?")
                values.append(value)
        if evaluated is not None:
            clauses.append("evaluated_paths>0" if evaluated else "evaluated_paths=0")
        if team_id is not None:
            clauses.append(
                "EXISTS (SELECT 1 FROM candidate_teams ct WHERE ct.run_id=candidates.run_id "
                "AND ct.candidate_id=candidates.candidate_id AND ct.team_id=?)"
            )
            values.append(team_id)
        where = " AND ".join(clauses)
        null_order = "CASE WHEN improvement IS NULL THEN 1 ELSE 0 END, " if sort_key == "requester_improvement" else ""
        order = f"{null_order}{columns[sort_key]} {direction.upper()},candidate_id ASC"
        with self._connection() as connection:
            total = connection.execute(f"SELECT count(*) FROM candidates WHERE {where}", values).fetchone()[0]
            rows = connection.execute(
                f"SELECT summary_json FROM candidates WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                (*values, limit, offset),
            ).fetchall()
        return CandidateQueryPage(
            run_id=run_id, offset=offset, limit=limit, total=total,
            sort_key=sort_key, sort_direction=direction,
            candidates=tuple(CandidateSummary.model_validate_json(row[0]) for row in rows),
        )

    def candidate_detail(self, run_id: str, candidate_id: str) -> CandidateDetail:
        self.result(run_id)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT summary_json,detail_json FROM candidates WHERE run_id=? AND candidate_id=?",
                (run_id, candidate_id),
            ).fetchone()
        if row is None:
            raise ApplicationServiceError("candidate_not_found", "not_found", "The requested candidate does not exist.")
        detail = json.loads(row[1])
        return CandidateDetail(
            run_id=run_id, candidate=CandidateSummary.model_validate_json(row[0]),
            actions=tuple(CandidateActionDetail.model_validate(item) for item in detail["actions"]),
            required_assumptions=tuple(detail["required_assumptions"]),
            structural_intermediate_only=detail["structural_intermediate_only"],
            destination_slot_id=detail.get("destination_slot_id"),
        )

    def state_detail(self, run_id: str, state_id: str) -> CompletedStateDetail:
        self.result(run_id)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT candidate_id,evaluated_paths,improvement FROM candidates "
                "WHERE run_id=? AND state_sha256=? ORDER BY candidate_id", (run_id, state_id),
            ).fetchall()
            evaluation = connection.execute(
                "SELECT teams_json FROM state_evaluations WHERE run_id=? AND state_sha256=?",
                (run_id, state_id),
            ).fetchone()
        if not rows:
            raise ApplicationServiceError("completed_state_not_found", "not_found", "The requested completed state does not exist.")
        evaluated = max(row[1] for row in rows)
        improvements = {row[2] for row in rows}
        return CompletedStateDetail(
            run_id=run_id, completed_state_sha256=state_id,
            candidate_ids=tuple(row[0] for row in rows), evaluated_paths=evaluated,
            requester_championship_difference_probability_points=(
                next(iter(improvements)) if len(improvements) == 1 else None
            ),
            all_team_impacts=() if evaluation is None else tuple(
                TeamScenarioResult.model_validate(item) for item in json.loads(evaluation[0])
            ),
        )

    def add_state_evaluation(
        self, run_id: str, state_id: str, teams: tuple[TeamScenarioResult, ...],
        *, maximum_storage_bytes: int | None = None,
    ) -> None:
        payload = json.dumps(
            [item.model_dump(mode="json") for item in teams],
            sort_keys=True, separators=(",", ":"),
        )
        with self._connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO state_evaluations VALUES (?,?,?)",
                (run_id, state_id, payload),
            )
            if (
                maximum_storage_bytes is not None
                and self._logical_storage_bytes(connection) + _TERMINAL_METADATA_RESERVE_BYTES
                > maximum_storage_bytes
            ):
                raise ApplicationServiceError(
                    "background_storage_limit_exceeded", "resource_exhausted",
                    "The background result store reached its configured storage limit.",
                )

    def delete(self, run_id: str) -> None:
        row = self._row(run_id)
        if row["status"] not in _TERMINAL:
            raise ApplicationServiceError("run_not_terminal", "invalid_request", "Only terminal runs may be deleted.")
        with self._connection() as connection:
            connection.execute("DELETE FROM runs WHERE run_id=?", (run_id,))

    def discard_candidates(self, run_id: str) -> None:
        with self._connection() as connection:
            connection.execute("DELETE FROM candidates WHERE run_id=?", (run_id,))
            connection.execute("DELETE FROM state_evaluations WHERE run_id=?", (run_id,))

    def purge(self, maximum: int) -> None:
        now = _text(_now())
        with self._connection() as connection:
            connection.execute("DELETE FROM runs WHERE expires_at<? AND status IN ('completed','cancelled','failed','interrupted')", (now,))
            ids = connection.execute(
                "SELECT run_id FROM runs WHERE status IN ('completed','cancelled','failed','interrupted') "
                "ORDER BY finished_at DESC,run_id LIMIT -1 OFFSET ?", (maximum,),
            ).fetchall()
            connection.executemany("DELETE FROM runs WHERE run_id=?", ids)


class BackgroundRunCoordinator:
    """Bounded thread coordinator; engine-owned process pools remain separately capped."""

    def __init__(self, service: ApplicationService, store: BackgroundRunStore,
                 policy: BackgroundRunPolicy = BackgroundRunPolicy()):
        self.service, self.store, self.policy = service, store, policy
        self._executor = ThreadPoolExecutor(
            max_workers=policy.maximum_active_runs, thread_name_prefix="fantasy-football-run"
        )
        self._lock = RLock()
        self._events: dict[str, Event] = {}
        self._futures: dict[str, Future] = {}
        self._closing = False
        self._lease_released = False

    def _validate(self, run_type: str, request):
        loaded = self.service._load(request.snapshot)
        if run_type in {"baseline", "manual_scenario", "action_search"}:
            self.service._require_season(loaded.snapshot)
        if run_type == "action_search":
            resources = request.resources
            if resources.wall_clock_seconds is None or resources.evaluation_state_limit is None:
                raise ApplicationServiceError(
                    "background_resource_budget_required", "unsupported_configuration",
                    "Background action search requires wall-clock and evaluation-state budgets.",
                )
            if resources.wall_clock_seconds > self.policy.maximum_wall_clock_seconds:
                raise ApplicationServiceError("background_wall_clock_exceeds_policy", "resource_exhausted", "Requested wall-clock budget exceeds background policy.")
            if resources.evaluation_state_limit > self.policy.maximum_evaluation_states:
                raise ApplicationServiceError("background_evaluation_limit_exceeds_policy", "resource_exhausted", "Requested evaluation budget exceeds background policy.")
            if resources.worker_count > self.policy.maximum_engine_workers_per_run:
                raise ApplicationServiceError("background_worker_limit_exceeds_policy", "resource_exhausted", "Requested engine workers exceed background policy.")
            if resources.worker_count * self.policy.maximum_active_runs > self.policy.maximum_total_engine_workers:
                raise ApplicationServiceError("background_global_worker_budget_exceeded", "resource_exhausted", "Requested engine workers exceed the global nested-worker budget.")
            if request.sampling.maximum_paths_per_state > self.policy.maximum_paths_per_state:
                raise ApplicationServiceError("background_path_limit_exceeds_policy", "resource_exhausted", "Requested per-state paths exceed background policy.")
        else:
            self.service._validate_precision_paths(request.simulation, request.precision)
            maximum = (
                self.policy.maximum_baseline_paths
                if run_type == "baseline"
                else self.policy.maximum_manual_scenario_paths
            )
            if request.simulation.path_count > maximum:
                raise ApplicationServiceError(
                    f"background_{run_type}_path_limit_exceeded", "resource_exhausted",
                    "Requested simulation paths exceed the background admission policy.",
                    requested_paths=request.simulation.path_count, maximum_paths=maximum,
                )
        return loaded

    def submit(self, run_type: Literal["baseline", "manual_scenario", "action_search"], request) -> BackgroundRunSubmission:
        submission, _ = self._submit(run_type, request, reuse_baseline=False)
        return submission

    def submit_checked_acquisition(
        self, checked: FocusedAcquisitionSubmissionRequest,
    ) -> BackgroundRunSubmission:
        submission, _ = self._submit(
            "action_search", checked.analysis, reuse_baseline=False, checked_acquisition=checked,
        )
        return submission

    def ensure_baseline(self, request: BaselineAnalysisRequest, *, automatic: bool = False) -> BaselineAdmission:
        submission, reused = self._submit("baseline", request, reuse_baseline=True, automatic=automatic)
        return BaselineAdmission(**submission.model_dump(), reused=reused)

    def ensure_weekly_evidence(
        self, request: WeeklyEvidenceRequest, *, authorized: bool = False
    ) -> BackgroundRunRecord:
        """Operator-only admission for one bounded, fixed-budget weekly result."""
        if not self.store.weekly_evidence_only or authorized is not True:
            raise ApplicationServiceError(
                "weekly_admission_disabled", "unsupported_configuration",
                "Weekly evidence requires an authorized private verification store.",
            )
        if (
            request.build != self.service.build
            or request.build.revision_status != "explicit"
            or request.path_count > self.policy.maximum_baseline_paths
            or self.policy.maximum_active_runs > self.policy.maximum_total_engine_workers
        ):
            raise ApplicationServiceError(
                "weekly_admission_outside_policy", "unsupported_configuration",
                "Weekly evidence must match the build and fit the existing resource policy.",
            )
        if Path(self.store.path).resolve() == self.service.dependencies.store.path.resolve():
            raise ValueError("Weekly source and run stores must be separate.")
        with self._lock:
            if self._closing:
                raise ApplicationServiceError(
                    "background_coordinator_closing", "resource_exhausted", "The coordinator is closing."
                )
            prior = self.store.exact_weekly_attempt(request.model_dump_json())
            if prior is not None:
                return self.store.get(prior)
            if self.store.active_count():
                raise ApplicationServiceError(
                    "weekly_admission_deferred", "resource_exhausted", "The private weekly worker is busy."
                )
            verify_weekly_request(self.service, request)
            snapshot_store = self.service.dependencies.store
            with closing(snapshot_store._connect()) as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                require_weekly_current(self.service, request, _now())
                submission = self._enqueue_locked(WEEKLY_RUN_KIND, request, automatic=False)
            return self.store.get(submission.run_id)

    def reopen_weekly_evidence(self, run_id: str, *, authorized: bool = False):
        """Open the exact artifact without work and report current eligibility separately."""
        if not self.store.weekly_evidence_only or authorized is not True:
            raise ApplicationServiceError(
                "weekly_admission_disabled", "unsupported_configuration",
                "Weekly evidence requires an authorized private verification store.",
            )
        request = self.store._retained_request(run_id, WEEKLY_RUN_KIND, WeeklyEvidenceRequest)
        retained = self.store.result(run_id)
        if retained.run.build != request.build:
            raise ValueError("Retained weekly run build does not match its request.")
        source = self.service.dependencies.store.verify(request.snapshot.snapshot_id)
        if source.canonical_sha256 != request.matchup.canonical_sha256:
            raise ValueError("Retained weekly canonical source does not match its request.")
        result = verify_weekly_result(
            self.service, request, SealedWeeklyEvidence.model_validate(retained.result)
        )
        try:
            require_weekly_current(self.service, request, _now())
        except ApplicationServiceError as exc:
            freshness = exc.code
        else:
            freshness = "current_pregame"
        return retained.run, request, result, freshness

    def query_private_weekly_delivery(
        self, request: WeeklyEvidenceRequest, *, authorized: bool = False,
    ) -> PrivateWeeklyDelivery:
        """Read metadata for exactly one frozen request without scheduling work."""
        if not self.store.weekly_evidence_only or authorized is not True:
            raise ApplicationServiceError(
                "weekly_admission_disabled", "unsupported_configuration",
                "Weekly evidence requires an authorized private verification store.",
            )
        request_json = request.model_dump_json()
        identity = {"request_sha256": _digest(request_json)}
        try:
            run_id = self.store.exact_weekly_attempt(request_json)
            if run_id is None:
                try:
                    verify_weekly_request(self.service, request)
                except ApplicationServiceError as exc:
                    return PrivateWeeklyDelivery(
                        **identity, state="unsupported", reason=exc.code,
                    )
                # Verify the frozen request first. The current check gives the
                # pregame window precedence over source supersession.
                try:
                    require_weekly_current(self.service, request, _now())
                except ApplicationServiceError as exc:
                    state = "superseded" if exc.code == "weekly_source_superseded" else "stale"
                    return PrivateWeeklyDelivery(**identity, state=state, reason=exc.code)
                return PrivateWeeklyDelivery(**identity, state="unavailable", reason="no_exact_run")
            identity["run_id"] = run_id
            record = self.store.get(run_id)
            if record.status != "completed":
                state = "pending" if record.status in _ACTIVE else "unavailable"
                return PrivateWeeklyDelivery(
                    **identity, state=state, reason=record.status,
                    expires_at_utc=record.expires_at_utc,
                )
            run, retained_request, result, freshness = self.reopen_weekly_evidence(
                run_id, authorized=True,
            )
            if retained_request != request or run.request_sha256 != identity["request_sha256"]:
                raise ValueError("Retained weekly result changed during lookup.")
        except ApplicationServiceError as exc:
            state = {"run_expired": "expired", "run_not_found": "unavailable"}.get(
                exc.code, "unverified",
            )
            return PrivateWeeklyDelivery(**identity, state=state, reason=exc.code)
        except (ValueError, SnapshotStoreError):
            return PrivateWeeklyDelivery(
                **identity, state="unverified", reason="weekly_result_unverified",
            )
        if freshness == "weekly_source_superseded":
            state = "superseded"
        elif freshness == "current_pregame" and request.build == self.service.build:
            state = "current"
        else:
            state = "stale"
            if freshness == "current_pregame":
                freshness = "weekly_build_incompatible"
        return PrivateWeeklyDelivery(
            **identity, state=state, reason=freshness, expires_at_utc=run.expires_at_utc,
            completed_paths=result.denominator, precision_status=result.precision_status,
        )

    @measured("source_verification")
    def _compatible_completed_baseline(
        self, row, request: BaselineAnalysisRequest, canonical_sha256: str,
        overflow_identity: tuple[str, str, str] | None,
        *, expected_build: BuildProvenance | None = None,
    ) -> bool:
        try:
            result = BaselineAnalysisResult.model_validate_json(row["result_json"])
        except ValidationError:
            return False
        provenance = result.provenance
        model = self.service._model(request.outcome_model)
        precision = self.service._precision(request.precision)
        return (
            (expected_build is None or provenance.application_run.build == expected_build)
            and result.league_wide_precision_reached
            and result.stopping_reason == "precision_reached"
            and result.incomplete_paths == 0
            and result.precision_config_sha256 == precision_configuration_fingerprint(precision)
            and request.precision.minimum_paths <= result.completed_paths == result.requested_paths <= request.precision.maximum_paths
            and provenance.snapshot_id == request.snapshot.snapshot_id
            and provenance.canonical_sha256 == canonical_sha256
            and provenance.effective_request_sha256 == _sha256(request.model_dump(mode="json"))
            and provenance.model_id == model.model_id
            and provenance.model_parameters == model.parameters
            and provenance.master_seed == request.simulation.master_seed
            and provenance.first_path_index == request.simulation.first_path_index
            and provenance.requested_path_count == result.requested_paths
            and (
                overflow_identity is None or overflow_identity == (
                    provenance.simulation_config_sha256,
                    provenance.engine_run_identity_sha256,
                    result.precision_config_sha256,
                )
            )
        )

    @observed("coordinator_admission", "configured_policy")
    @measured("admission")
    def _submit(
        self, run_type: Literal["baseline", "manual_scenario", "action_search"],
        request, *, reuse_baseline: bool, automatic: bool = False,
        checked_acquisition: FocusedAcquisitionSubmissionRequest | None = None,
    ) -> tuple[BackgroundRunSubmission, bool]:
        if run_type == "action_search" and request.candidate_search.exact_standalone_acquisition:
            if checked_acquisition is None:
                raise ApplicationServiceError(
                    "focused_acquisition_check_required", "invalid_request",
                    "Submit the exact focused acquisition with its checked evidence.",
                )
        annotate(run_type=run_type, automatic=automatic, reuse_requested=reuse_baseline)
        loaded = self._validate(run_type, request)
        overflow_identity = None
        if run_type == "baseline":
            self.service.validate_baseline_scoring_boundary(request, loaded.snapshot)
            state = self.service.baseline_overflow_initial_state(loaded, request)
            if reuse_baseline:
                overflow_identity = self.service.baseline_overflow_identity(loaded, request, state)
        payload = request.model_dump_json()
        with self._lock:
            if self._closing:
                raise ApplicationServiceError(
                    "background_coordinator_closing", "resource_exhausted",
                    "The application is shutting down and cannot accept new analyses.",
                )
            if reuse_baseline:
                for row in self.store.matching_baselines(request.snapshot.snapshot_id, payload):
                    if row["status"] != "completed" or self._compatible_completed_baseline(
                        row, request, loaded.metadata.canonical_sha256, overflow_identity,
                    ):
                        annotate(run_id=row["run_id"], reuse="compatible_completed" if row["status"]=="completed" else "active")
                        return BackgroundRunSubmission(
                            run_id=row["run_id"], run_type="baseline",
                            status=row["status"], created_at_utc=_parse(row["created_at"]),
                        ), True
            active = self.store.active_count()
            annotate(active_or_pending=active)
            if active >= self.policy.maximum_active_runs + self.policy.maximum_pending_runs:
                raise ApplicationServiceError("background_queue_full", "resource_exhausted", "The bounded background run queue is full.")
            if run_type == "manual_scenario" and getattr(request, "mixed_plan", None) is not None:
                from .mixed_plan_analysis import prepare_exact_plan

                snapshot_store = self.service.dependencies.store
                if Path(self.store.path).resolve() == snapshot_store.path.resolve():
                    raise ApplicationServiceError("mixed_plan_store_unsupported", "unsupported_configuration",
                                                  "Mixed plan admission requires separate source and run stores.")
                with closing(snapshot_store._connect()) as connection, connection:
                    connection.execute("BEGIN IMMEDIATE")
                    prepare_exact_plan(self.service, request, loaded)
                    return self._enqueue_locked(run_type, request, automatic=automatic), False
            if checked_acquisition is not None:
                snapshot_store = self.service.dependencies.store
                if Path(self.store.path).resolve() == snapshot_store.path.resolve():
                    raise ApplicationServiceError(
                        "focused_acquisition_store_unsupported", "unsupported_configuration",
                        "Focused acquisition admission requires separate source and run stores.",
                    )
                if (
                    checked_acquisition.request_sha256 != _digest(payload)
                    or checked_acquisition.build != self.service.build
                ):
                    raise ApplicationServiceError(
                        "focused_acquisition_check_mismatch", "invalid_request",
                        "The analysis request or build changed after the eligibility check.",
                    )
                with closing(snapshot_store._connect()) as connection, connection:
                    # Hold the same source write fence used for weekly admission
                    # through the durable run insert.
                    connection.execute("BEGIN IMMEDIATE")
                    verified = self.service.check_focused_acquisition(checked_acquisition)
                    if not any(option.disposition in ("authorized_immediate", "conditional_waiver")
                               for option in verified.options):
                        raise ApplicationServiceError(
                            "focused_acquisition_ineligible", "unsupported_configuration",
                            "The checked move has no legal or conditionally legal destination.",
                        )
                    return self._enqueue_locked(run_type, request, automatic=automatic), False
            return self._enqueue_locked(run_type, request, automatic=automatic), False

    def _enqueue_locked(
        self, run_type, request, *, automatic: bool,
        maintenance_intent_id: str | None = None,
    ) -> BackgroundRunSubmission:
        """Use the existing worker and retention path under the coordinator lock."""
        run_id, event = str(uuid4()), Event()
        annotate(run_id=run_id, reuse="new_run")
        submission = measure_call("retention", self.store.create,
            run_id, run_type, request.model_dump_json(), request.snapshot.snapshot_id,
            self.service.build, _now() + timedelta(seconds=self.policy.retention_seconds),
            maximum_storage_bytes=self.policy.maximum_result_store_bytes,
            maintenance_intent_id=maintenance_intent_id,
        )
        self._events[run_id] = event
        try:
            if enabled():
                future = self._executor.submit(queued(self._execute, run_id, run_type, request, event, automatic))
            else:
                future = self._executor.submit(self._execute, run_id, run_type, request, event, automatic)
        except Exception as exc:
            self._events.pop(run_id, None)
            self.store.fail_queued_submission(run_id)
            raise ApplicationServiceError(
                "background_submission_failed", "resource_exhausted",
                "The local background executor rejected the analysis before it started.",
                run_id=run_id,
            ) from exc
        self._futures[run_id] = future
        future.add_done_callback(lambda completed, identity=run_id: self._release(identity, completed))
        return submission

    def _execute(self, run_id: str, run_type: str, request, event: Event, automatic: bool = False) -> None:
        annotate(run_id=run_id, run_type=run_type, snapshot_id=request.snapshot.snapshot_id,
                 build_revision=self.service.build.build_revision)
        if not self.store.transition_running(run_id):
            annotate(outcome="not_started")
            return
        try:
            if run_type == "action_search":
                retained_state_ids: set[str] = set()
                def progress(item):
                    current = self.store.get(run_id)
                    status = "cancel_requested" if current.status == "cancel_requested" else "running"
                    self.store.set_progress(run_id, BackgroundProgress(
                        run_id=run_id, status=status, stage=str(item.stage),
                        candidates_explored=item.candidates_explored,
                        candidates_retained=item.candidates_retained,
                        unique_completed_states=item.unique_completed_states,
                        state_evaluations_completed=item.state_evaluations_completed,
                        simulation_paths_completed=item.simulation_paths_completed,
                        candidate_coverage_complete=item.candidate_coverage_complete,
                        evaluation_coverage_complete=(item.state_evaluations_completed >= item.unique_completed_states and item.candidate_coverage_complete),
                        statistical_precision_complete=item.statistical_precision_complete,
                        ranking_resolved=item.ranking_resolved, elapsed_seconds=item.elapsed_seconds,
                        stop_reason=None if item.stop_reason is None else str(item.stop_reason),
                    ))
                result = self.service.run_action_search(
                    request, enforce_synchronous_policy=False, progress_observer=progress,
                    stop_requested=event.is_set,
                    candidate_observer=lambda item, raw, result: self._retain_candidate(
                        run_id, item, raw, result, retained_state_ids
                    ),
                )
            elif run_type == "baseline":
                workers = min(
                    2,
                    self.policy.maximum_engine_workers_per_run,
                    self.policy.maximum_total_engine_workers // self.policy.maximum_active_runs,
                )
                paths_per_task = 10
                precision = request.precision
                largest_checkpoint_batch = max(
                    precision.minimum_paths,
                    min(precision.evaluation_interval_paths,
                        precision.maximum_paths - precision.minimum_paths),
                )
                cancellation = {"stop_requested": event.is_set} if automatic else {}
                if largest_checkpoint_batch <= paths_per_task:
                    workers = min(workers, 1)
                annotate(configured_engine_workers=workers or 1)
                if workers:
                    result = measure_call(
                        "simulation_baseline", self.service.run_baseline, request,
                        parallel_execution=ParallelExecutionConfiguration(
                            workers, paths_per_task, max_in_flight_tasks=workers
                        ),
                        **cancellation,
                    )
                else:
                    result = measure_call("simulation_baseline", self.service.run_baseline, request, **cancellation)
                annotate(completed_paths=result.completed_paths)
            elif run_type == WEEKLY_RUN_KIND:
                result = execute_weekly_evidence(
                    self.service, request, now=_now, stop_requested=event.is_set,
                    time_budget=min(MAX_WEEKLY_SECONDS, self.policy.maximum_wall_clock_seconds),
                )
            elif run_type == "manual_scenario" and getattr(request, "mixed_plan", None) is not None:
                annotate(engine_workers=1, analytical_scope="exact_mixed_plan")
                from .mixed_plan_analysis import execute_exact_plan

                result = execute_exact_plan(
                    self.service, request, stop_requested=event.is_set,
                    time_budget=self.policy.maximum_wall_clock_seconds,
                )
            else:
                result = self.service.run_manual_scenario(request)
            if event.is_set() or self.store.get(run_id).status == "cancel_requested":
                annotate(outcome="cancelled")
                self.store.discard_candidates(run_id)
                self._finish_cancelled(run_id)
            else:
                stop = getattr(result, "stop_reason", None)
                committed = measure_call("retention", lambda: self.store.finish(
                    run_id, "completed", result_json=result.model_dump_json(),
                    stop_reason=stop,
                    maximum_storage_bytes=self.policy.maximum_result_store_bytes,
                ))
                annotate(outcome="completed" if committed else "not_retained")
                if not committed and self.store.get(run_id).status == "cancel_requested":
                    self.store.discard_candidates(run_id)
                    self._finish_cancelled(run_id)
        except MonteCarloCancelled:
            annotate(outcome="cancelled")
            self._finish_cancelled(run_id)
        except Exception as exc:  # worker boundary intentionally converts to safe terminal metadata
            annotate(outcome="cancelled" if event.is_set() else "failed")
            LOGGER.exception("Background analytical run %s failed", run_id, exc_info=exc)
            if event.is_set():
                self.store.discard_candidates(run_id)
                self._finish_cancelled(run_id)
            else:
                self.store.discard_candidates(run_id)
                error_code = "background_execution_failed"
                error_message = "The analytical worker failed. Inspect local application logs."
                if (
                    isinstance(exc, ApplicationServiceError)
                    and exc.code in {
                        "mixed_plan_time_budget", "mixed_plan_boundary_unsupported",
                        "mixed_plan_check_mismatch", "transaction_plan_stale",
                        "partial_week_trade_timing_unresolved",
                        "partial_week_action_search_unsupported",
                        "action_search_observed_overflow_unsupported",
                        "baseline_observed_overflow_unverified",
                        "weekly_pregame_window_unavailable",
                        "weekly_source_superseded",
                        "weekly_budget_exhausted",
                        "weekly_request_unverified",
                    }
                ):
                    error_code = exc.code
                    error_message = str(exc)
                if isinstance(exc, PostseasonCapabilityError):
                    error_code = exc.code
                    error_message = exc.safe_message
                if isinstance(exc, TransactionValuationIncomplete):
                    error_code = "transaction_valuation_unresolved"
                    error_message = str(exc)
                committed = self.store.finish(
                    run_id, "failed", stop_reason="engine_error",
                    error_code=error_code,
                    error_message=error_message,
                    maximum_storage_bytes=self.policy.maximum_result_store_bytes,
                )
                if not committed and self.store.get(run_id).status == "cancel_requested":
                    self._finish_cancelled(run_id)
        finally:
            self.store.purge(self.policy.maximum_retained_runs)

    def _finish_cancelled(self, run_id: str) -> None:
        self.store.finish(
            run_id, "cancelled",
            stop_reason=self.store.get(run_id).stop_reason or "user_cancelled",
            maximum_storage_bytes=self.policy.maximum_result_store_bytes,
        )

    def cancel(self, run_id: str, *, reason: str = "user_cancelled") -> BackgroundRunRecord:
        record = self.store.request_cancel(run_id, reason=reason)
        with self._lock:
            event = self._events.get(run_id)
            future = self._futures.get(run_id)
        if event is not None:
            event.set()
        if future is not None and record.status == "cancelled":
            future.cancel()
        return self.store.get(run_id)

    def _release(self, run_id: str, future: Future) -> None:
        release_lease = False
        with self._lock:
            if self._futures.get(run_id) is future:
                self._futures.pop(run_id, None)
                self._events.pop(run_id, None)
            if self._closing and not self._futures and not self._lease_released:
                self._lease_released = True
                release_lease = True
        if release_lease:
            self.store.release_lease()
            LOGGER.info("Background shutdown stage=lease_released reason=all_runs_terminal")

    def transient_reference_count(self) -> int:
        with self._lock:
            return len(self._events) + len(self._futures)

    def _retain_candidate(
        self, run_id: str, item, raw, result, retained_state_ids: set[str] | None = None
    ) -> None:
        destination_slot_id = None
        if str(item.ordering) == "standalone_acquisition" and len(raw.actions) == 1:
            action = raw.actions[0]
            destination_slot_id = next((
                row.lineup_slot_id for row in raw.completed_scenario.state.roster_entries
                if row.team_id == action.team_id and row.player_id == action.acquired_player_id
            ), None)
        self.store.add_candidate(
            run_id, item, raw, destination_slot_id=destination_slot_id,
            maximum_storage_bytes=self.policy.maximum_result_store_bytes,
        )
        if self.store.storage_bytes() > self.policy.maximum_result_store_bytes:
            raise ApplicationServiceError(
                "background_storage_limit_exceeded", "resource_exhausted",
                "The background result store reached its configured storage limit.",
            )
        if retained_state_ids is not None and item.completed_state_sha256 in retained_state_ids:
            return
        evaluations = ()
        if result.fixed_evaluation is not None:
            evaluations = result.fixed_evaluation.evaluations
        elif result.progressive_evaluation is not None:
            evaluations = result.progressive_evaluation.state_evaluations
        evaluation = next(
            (
                value for value in evaluations
                if value.completed_state_sha256 == item.completed_state_sha256
            ),
            None,
        )
        if evaluation is not None and evaluation.comparison is not None:
            teams = tuple(
                TeamScenarioResult(
                    team_id=team.team_id,
                    championship=self.service._paired(team.championship),
                    playoff_qualification=self.service._paired(team.playoff_qualification),
                    final_placements=tuple(
                        (placement.placement, self.service._paired(placement))
                        for placement in team.final_placements
                    ),
                )
                for team in evaluation.comparison.teams
            )
            self.store.add_state_evaluation(
                run_id, item.completed_state_sha256, teams,
                maximum_storage_bytes=self.policy.maximum_result_store_bytes,
            )
            if retained_state_ids is not None:
                retained_state_ids.add(item.completed_state_sha256)

    def close(self, *, wait_seconds: float = 2.0) -> bool:
        """Request cancellation and wait only a bounded time for safe quiescence.

        A timed-out analytical thread retains the process and store lease until
        it actually terminates. The launcher may then recover the authenticated
        process as an interruption; this method never releases a lease while a
        worker can still write to the run database.
        """

        if wait_seconds < 0:
            raise ValueError("wait_seconds must be nonnegative")
        with self._lock:
            self._closing = True
        active_ids = self.store.active_ids()
        LOGGER.info(
            "Background shutdown stage=cancellation_requested active_runs=%d",
            len(active_ids),
        )
        for run_id in active_ids:
            self.cancel(run_id)
        self._executor.shutdown(wait=False, cancel_futures=True)
        with self._lock:
            futures = tuple(self._futures.values())
        deadline = time.monotonic() + wait_seconds
        finished = True
        for future in futures:
            try:
                future.result(timeout=max(0.0, deadline - time.monotonic()))
            except FutureTimeoutError:
                finished = False
                break
            except CancelledError:
                # Queued work cancelled by executor shutdown is durably cancelled.
                continue

        release_lease = False
        with self._lock:
            pending = sum(not future.done() for future in self._futures.values())
            if pending:
                finished = False
            elif not self._lease_released:
                self._lease_released = True
                release_lease = True
        if release_lease:
            self.store.release_lease()
        if finished:
            LOGGER.info("Background shutdown stage=complete pending_runs=0")
        else:
            LOGGER.warning(
                "Background shutdown stage=pending pending_runs=%d "
                "code=background_shutdown_pending",
                pending,
            )
        return finished

