"""Explicit supervised refresh-to-forecast service over saved observations."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..espn_adapter import EspnSourceBundle
from ..settlement import SettlementCycle
from ..settlement_lifecycle import SettlementLifecycle
from ..snapshot_store import SnapshotStoreError
from .automatic_baseline import automatic_baseline_request
from .background import BackgroundRunCoordinator, _digest
from .baseline_admission_assessment import (
    AdmissionDisposition,
    assess_automatic_baseline,
)
from .baseline_maintenance_intent import (
    BaselineMaintenanceIntents,
    IntentState,
    MaintenanceIntent,
    MaintenanceIntentError,
)
from .contracts import BackgroundRunRecord
from .service import ApplicationServiceError
from .settlement_replay import ReplayResult, ReplayStage, SupervisedSettlementReplay
from .shared_forecast import SharedForecast
from .shared_forecast_compatibility import (
    SharedForecastDisposition,
    assess_shared_forecast,
)


@dataclass(frozen=True, slots=True)
class OperationalForecastStatus:
    reason: str
    settlement: ReplayResult | None = None
    intent: MaintenanceIntent | None = None
    run: BackgroundRunRecord | None = None
    forecast: SharedForecast | None = None


class SupervisedForecastMaintenance:
    """One scoped operation per call. No hosted registration, timer or ESPN client."""

    def __init__(
        self,
        coordinator: BackgroundRunCoordinator,
        cycle: SettlementCycle,
        *,
        clock: Callable[[], datetime],
        cutoff: datetime,
        authorize: Callable[[], str | None],
        enabled: bool = False,
    ) -> None:
        if cutoff.utcoffset() is None:
            raise ValueError("Maintenance cutoff requires a UTC offset.")
        self._coordinator = coordinator
        self._intents = BaselineMaintenanceIntents(coordinator, enabled=enabled)
        self._lifecycle = SettlementLifecycle(self._intents.store)
        if (
            enabled is True
            and Path(coordinator.store.path).resolve()
            == self._intents.store.path.resolve()
        ):
            raise ValueError(
                "Supervised maintenance requires separate run and snapshot stores."
            )
        self._authorize = authorize
        self._cycle = cycle
        self._clock = clock
        self._cutoff = cutoff
        self._enabled = enabled is True

    def poll(
        self,
        *,
        scheduled_at: datetime,
        read_observation: Callable[[], tuple[dict, EspnSourceBundle | None]],
        publish: bool = False,
        execute: bool = False,
    ) -> OperationalForecastStatus:
        """Check one due, caller-supplied saved observation, with explicit side-effect flags."""
        authorization = self._authorization()
        if not authorization:
            return OperationalForecastStatus(self._inactive_reason())
        if scheduled_at.utcoffset() is None:
            raise ValueError("Scheduled observation requires a UTC offset.")
        now = self._clock()
        if scheduled_at >= self._cutoff:
            return OperationalForecastStatus("observation_outside_replay_window")
        if now < scheduled_at:
            return OperationalForecastStatus(
                "observation_not_due",
                ReplayResult(
                    ReplayStage.WAITING, "observation_not_due", retry_at=scheduled_at
                ),
            )
        try:
            record, candidate = read_observation()
            if self._authorization() != authorization:
                return OperationalForecastStatus("maintenance_authorization_changed")
            replay = self._replay()
            settled = replay.step(
                record,
                scheduled_at=scheduled_at,
                candidate=candidate,
                publish=publish,
                may_publish=lambda: self._authorization() == authorization,
            )
            return self._process(settled, authorization, execute)
        except (OSError, ValueError, SnapshotStoreError, sqlite3.Error):
            return OperationalForecastStatus(
                "observation_or_maintenance_evidence_unavailable"
            )

    def resume(
        self, observation_id: int, *, execute: bool = False
    ) -> OperationalForecastStatus:
        """Reopen a committed receipt after interruption without rereading or publishing its source."""
        authorization = self._authorization()
        if not authorization:
            return OperationalForecastStatus(self._inactive_reason())
        try:
            return self._process(
                self._replay().reconcile(observation_id), authorization, execute
            )
        except (SnapshotStoreError, sqlite3.Error):
            return OperationalForecastStatus("maintenance_evidence_unavailable")

    def reconcile_intent(self, intent_id: str) -> MaintenanceIntent:
        """Expose supersession, disablement and an observed match without dispatch."""
        intent = self._intents.get(intent_id)
        selector = intent.identity.request.snapshot
        if (selector.league_id, selector.season) != (
            self._cycle.league_id,
            self._cycle.season,
        ):
            raise MaintenanceIntentError("intent_outside_maintenance_scope")
        return self._intents.reconcile(
            intent_id, authorization_id=self._authorization()
        )

    def _inactive_reason(self) -> str:
        if self._enabled:
            now = self._clock()
            if now.utcoffset() is None:
                return "maintenance_clock_unverified"
            if now >= self._cutoff:
                return "maintenance_window_closed"
        return "maintenance_disabled"

    def _authorization(self) -> str | None:
        if not self._enabled:
            return None
        now = self._clock()
        if now.utcoffset() is None or now >= self._cutoff:
            return None
        return self._authorize()

    def _replay(self) -> SupervisedSettlementReplay:
        return SupervisedSettlementReplay(
            self._lifecycle,
            self._cycle,
            clock=self._clock,
            cutoff=self._cutoff,
        )

    def _process(
        self, settled: ReplayResult, authorization: str, execute: bool
    ) -> OperationalForecastStatus:
        if (
            settled.stage is not ReplayStage.PUBLISHED
            or settled.snapshot is None
            or settled.receipt is None
        ):
            return OperationalForecastStatus(settled.reason, settled)
        if self._authorization() != authorization:
            return OperationalForecastStatus(
                "maintenance_authorization_changed", settled
            )

        try:
            self._intents.initialize()
            intent = self._intents.observe(
                settled.receipt.observation_id,
                automatic_baseline_request(settled.snapshot),
                authorization_id=authorization,
            )
            key = intent.identity.intent_id
            for previous in self._intents.earlier_intent_ids(intent.identity):
                current_grant = self._authorization()
                if current_grant != authorization:
                    return OperationalForecastStatus(
                        "maintenance_authorization_changed", settled, intent
                    )
                self._intents.reconcile(previous, authorization_id=current_grant)
            intent = self._intents.reconcile(
                key, authorization_id=self._authorization()
            )
            if intent.state in (IntentState.WITHHELD, IntentState.SUPERSEDED):
                return OperationalForecastStatus(intent.reason, settled, intent)
            attempt = self._coordinator.store.maintenance_attempt(key)
            if intent.observed_run_id:
                return self._describe(
                    settled, intent, intent.observed_run_id, intent.reason
                )
            if attempt:
                return self._describe(
                    settled, intent, attempt, "maintenance_attempt_recorded"
                )
            if execute:
                return self._admit(settled, intent, authorization)
            return OperationalForecastStatus(intent.reason, settled, intent)
        except MaintenanceIntentError as exc:
            return OperationalForecastStatus(exc.code, settled)
        except (SnapshotStoreError, sqlite3.Error):
            return OperationalForecastStatus(
                "maintenance_evidence_unavailable", settled
            )

    def _admit(
        self, settled: ReplayResult, intent: MaintenanceIntent, authorization: str
    ) -> OperationalForecastStatus:
        coordinator = self._coordinator
        key = intent.identity.intent_id
        try:
            with (
                coordinator._lock,
                self._intents.admission_fence(
                    key, authorization_id=self._authorization()
                ) as identity,
            ):
                attempt = coordinator.store.maintenance_attempt(key)
                if attempt:
                    run_id, reason = attempt, "maintenance_attempt_recorded"
                else:
                    decision = assess_automatic_baseline(
                        coordinator,
                        identity.request,
                        verified_canonical_sha256=identity.canonical_sha256,
                        maintenance_enabled=self._authorization() == authorization,
                    )
                    if decision.disposition is not AdmissionDisposition.ELIGIBLE_NEW:
                        return OperationalForecastStatus(
                            decision.reason, settled, intent
                        )
                    # Foreground and already-admitted work keep their existing ownership.
                    # Automatic admission only takes an otherwise idle slot.
                    if coordinator.store.active_ids():
                        return OperationalForecastStatus(
                            "maintenance_yields_to_existing_work", settled, intent
                        )
                    if self._authorization() != authorization:
                        return OperationalForecastStatus(
                            "maintenance_authorization_changed", settled, intent
                        )
                    run = coordinator._enqueue_locked(
                        "baseline",
                        identity.request,
                        automatic=True,
                        maintenance_intent_id=key,
                    )
                    run_id, reason = run.run_id, "maintenance_admitted"
        except MaintenanceIntentError as exc:
            return OperationalForecastStatus(exc.code, settled, intent)
        except ApplicationServiceError as exc:
            failed_run_id = exc.context.get("run_id")
            if exc.code == "background_submission_failed" and isinstance(
                failed_run_id, str
            ):
                try:
                    if coordinator.store.maintenance_attempt(key) == failed_run_id:
                        return self._describe(settled, intent, failed_run_id, exc.code)
                except sqlite3.Error:
                    return OperationalForecastStatus(
                        "maintenance_admission_unverified", settled, intent
                    )
            return OperationalForecastStatus(exc.code, settled, intent)
        except (SnapshotStoreError, sqlite3.Error):
            return OperationalForecastStatus(
                "maintenance_admission_unverified", settled, intent
            )
        return self._describe(settled, intent, run_id, reason)

    def _describe(
        self, settled: ReplayResult, intent: MaintenanceIntent, run_id: str, reason: str
    ) -> OperationalForecastStatus:
        coordinator = self._coordinator
        try:
            run = coordinator.store.get(run_id)
        except ApplicationServiceError as exc:
            return OperationalForecastStatus(exc.code, settled, intent)
        request = intent.identity.request
        if (
            run.run_type != "baseline"
            or run.snapshot_id != request.snapshot.snapshot_id
            or run.request_sha256 != _digest(request.model_dump_json())
        ):
            return OperationalForecastStatus(
                "maintenance_run_identity_unverified", settled, intent
            )
        if run.status == "completed":
            compatibility = assess_shared_forecast(
                coordinator.service,
                coordinator.store,
                intent.identity.request.snapshot,
                run_id=run_id,
            )
            if compatibility.disposition is SharedForecastDisposition.EXACT_CURRENT:
                return OperationalForecastStatus(
                    reason, settled, intent, run, compatibility.forecast
                )
            return OperationalForecastStatus(compatibility.reason, settled, intent, run)
        return OperationalForecastStatus(run.error_code or reason, settled, intent, run)
