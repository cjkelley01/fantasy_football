"""Opt-in forecasting triggered by verified snapshot publication."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

from fantasy_football.app.background import BackgroundRunCoordinator
from fantasy_football.app.contracts import (
    BaselineAnalysisRequest,
    NormalOutcomeModelConfiguration,
    PrecisionSettings,
    ProjectedBaselineRequest,
    SimulationConfiguration,
    SnapshotSelector,
    SnapshotSummary,
)
from fantasy_football.app.service import ApplicationServiceError
from fantasy_football.snapshot_store import SnapshotMetadata

LOGGER = logging.getLogger(__name__)


def automatic_baseline_request(snapshot: SnapshotSummary | SnapshotMetadata) -> BaselineAnalysisRequest:
    selector = SnapshotSelector(
        snapshot_id=snapshot.snapshot_id, league_id=snapshot.league_id, season=snapshot.season,
    )
    policy = ProjectedBaselineRequest(snapshot=selector, canonical_sha256=snapshot.canonical_sha256)
    return BaselineAnalysisRequest(
        snapshot=selector,
        simulation=SimulationConfiguration(
            master_seed=20261030, path_count=1000, ir_policy=policy.ir_policy,
            waiver_boundary=policy.waiver_boundary,
            reject_incomplete_valuations=policy.reject_incomplete_valuations,
            standings_fallback_seed=policy.standings_fallback_seed,
        ),
        precision=PrecisionSettings(
            family_confidence_level=0.95, target_half_width_probability=0.005,
            minimum_paths=100, maximum_paths=1000, evaluation_interval_paths=50,
        ),
        outcome_model=NormalOutcomeModelConfiguration(base_stddev_points=4.0, projection_scale=0.2),
    )


class AutomaticBaselineScheduler:
    """Keep one pending publication for the configured local profile."""

    def __init__(self, coordinator: BackgroundRunCoordinator):
        self._coordinator = coordinator
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="automatic-baseline")
        self._lock = Lock()
        self._closed = Event()
        self._draining = False
        self._latest: SnapshotSummary | None = None
        self._pending: SnapshotSummary | None = None
        self._owned_run: str | None = None

    def offer(self, snapshot: SnapshotSummary) -> None:
        with self._lock:
            if self._closed.is_set():
                return
            if self._latest is not None and (
                snapshot.snapshot_id == self._latest.snapshot_id
                or snapshot.published_at_utc < self._latest.published_at_utc
            ):
                return
            self._latest = self._pending = snapshot
            if not self._draining:
                self._draining = True
                self._executor.submit(self._drain)

    def _drain(self) -> None:
        try:
            while not self._closed.is_set():
                with self._lock:
                    if self._pending is None:
                        return
                if self._owned_run:
                    if not self._cancel_superseded(self._owned_run):
                        with self._lock:
                            self._pending = None
                        return
                    self._owned_run = None
                with self._lock:
                    if self._closed.is_set():
                        return
                    snapshot, self._pending = self._pending, None
                if snapshot is None:
                    continue
                try:
                    admission = self._coordinator.ensure_baseline(
                        automatic_baseline_request(snapshot), automatic=True,
                    )
                except ApplicationServiceError as error:
                    if error.code == "background_queue_full":
                        with self._lock:
                            if self._pending is None and not self._closed.is_set():
                                self._pending = snapshot
                        self._closed.wait(2)
                    else:
                        LOGGER.warning("Automatic baseline could not be admitted code=%s", error.code)
                else:
                    if not admission.reused:
                        self._owned_run = admission.run_id
        finally:
            with self._lock:
                self._draining = False
                if self._pending is not None and not self._closed.is_set():
                    self._draining = True
                    self._executor.submit(self._drain)

    def _cancel_superseded(self, run_id: str) -> bool:
        try:
            record = self._coordinator.cancel(run_id, reason="superseded_snapshot")
            while record.status == "cancel_requested":
                if self._closed.wait(0.2):
                    return False
                record = self._coordinator.store.get(run_id)
        except ApplicationServiceError as error:
            if error.code not in {"run_not_found", "run_expired"}:
                LOGGER.warning("Automatic baseline cancellation could not be confirmed code=%s", error.code)
                return False
        return True

    def close(self) -> None:
        with self._lock:
            self._closed.set()
            self._pending = None
            self._executor.shutdown(wait=False, cancel_futures=True)
