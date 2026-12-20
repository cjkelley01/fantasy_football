"""Opt-in durable bookkeeping for a shared-baseline maintenance intent."""

import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from ..automatic_rosters import AutomaticRosterError
from ..current_week import CurrentWeekEvidenceError
from ..evolving_state import TransactionStateError
from ..monte_carlo import MonteCarloError
from ..monte_carlo_precision import PrecisionError
from ..settlement_lifecycle import _head
from ..snapshot_store import SnapshotStoreError
from .automatic_baseline import automatic_baseline_request
from .background import BackgroundRunCoordinator
from .baseline_admission_assessment import (
    AdmissionDisposition,
    assess_automatic_baseline,
)
from .contracts import BaselineAnalysisRequest, ContractModel
from .service import ApplicationServiceError, _sha256
from .shared_forecast_compatibility import (
    SharedForecastDisposition,
    assess_shared_forecast,
)

_CREATE = """
CREATE TABLE IF NOT EXISTS baseline_maintenance_intents_v1 (
    intent_id TEXT PRIMARY KEY NOT NULL,
    identity_json TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('pending','reconciled','withheld','superseded')),
    reason TEXT NOT NULL,
    observed_run_id TEXT,
    CHECK ((state = 'reconciled') = (observed_run_id IS NOT NULL))
)
"""


class MaintenanceIntentError(SnapshotStoreError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class IntentState(StrEnum):
    PENDING = "pending"
    RECONCILED = "reconciled"
    WITHHELD = "withheld"
    SUPERSEDED = "superseded"


class IntentIdentity(ContractModel):
    observation_id: int
    publication_sha256: str
    canonical_sha256: str
    authorization_id: str
    request: BaselineAnalysisRequest

    @property
    def intent_id(self) -> str:
        return _sha256(("shared-baseline-maintenance-v1", self.model_dump(mode="json")))


@dataclass(frozen=True, slots=True)
class MaintenanceIntent:
    identity: IntentIdentity
    state: IntentState
    reason: str
    observed_run_id: str | None


def _read(connection, intent_id: str) -> MaintenanceIntent:
    row = connection.execute(
        "SELECT * FROM baseline_maintenance_intents_v1 WHERE intent_id=?", (intent_id,)
    ).fetchone()
    if row is None:
        raise MaintenanceIntentError("intent_missing")
    try:
        identity = IntentIdentity.model_validate_json(row["identity_json"])
        state = IntentState(row["state"])
    except (ValidationError, ValueError) as exc:
        raise MaintenanceIntentError("intent_evidence_invalid") from exc
    if (
        identity.intent_id != intent_id
        or identity.model_dump_json() != row["identity_json"]
        or (state is IntentState.RECONCILED) != bool(row["observed_run_id"])
        or not row["reason"]
    ):
        raise MaintenanceIntentError("intent_evidence_invalid")
    return MaintenanceIntent(identity, state, row["reason"], row["observed_run_id"])


def _publication(connection: sqlite3.Connection, observation_id: int) -> sqlite3.Row:
    """Resolve equivalent receipt aliases to the first link to this publication."""
    row = connection.execute(
        """SELECT first.observation_id, first.league_id, first.season, first.scoring_week,
                  first.previous_snapshot_id, first.published_snapshot_id,
                  first.candidate_sha256, first.observation_sha256, first.payloads_sha256,
                  first.candidate_key, first.observed_week,
                  supplied.previous_snapshot_id AS supplied_previous_snapshot_id,
                  supplied.scoring_week AS supplied_scoring_week,
                  supplied.observed_week AS supplied_observed_week,
                  supplied.candidate_key AS supplied_candidate_key,
                  supplied.candidate_sha256 AS supplied_candidate_sha256,
                  supplied.observation_sha256 AS supplied_observation_sha256,
                  supplied.payloads_sha256 AS supplied_payloads_sha256
           FROM settlement_observations_v1 AS supplied
           JOIN settlement_observations_v1 AS first
             ON first.published_snapshot_id = supplied.published_snapshot_id
            AND first.league_id = supplied.league_id AND first.season = supplied.season
           WHERE supplied.observation_id = ? AND supplied.status = 'eligible_for_publication'
             AND first.status = 'eligible_for_publication'
           ORDER BY first.observation_id LIMIT 1""",
        (observation_id,),
    ).fetchone()
    if row is None or any(
        not isinstance(row[name], str)
        or re.fullmatch(r"[0-9a-f]{64}", row[name]) is None
        for name in (
            "candidate_sha256",
            "observation_sha256",
            "payloads_sha256",
            "candidate_key",
            "supplied_candidate_sha256",
            "supplied_observation_sha256",
            "supplied_payloads_sha256",
        )
    ):
        raise MaintenanceIntentError("publication_receipt_unverified")
    # Settlement can reuse an equivalent current head. An alias may have
    # been staged against the original predecessor or against that head.
    # The observation and candidate digests include retrieval timestamps;
    # the candidate key and observed payload digest bind the source contents.
    if (
        row["supplied_scoring_week"] != row["scoring_week"]
        or row["supplied_observed_week"] != row["observed_week"]
        or row["supplied_previous_snapshot_id"]
        not in (row["previous_snapshot_id"], row["published_snapshot_id"])
        or row["supplied_candidate_key"] != row["candidate_key"]
        or row["supplied_payloads_sha256"] != row["payloads_sha256"]
    ):
        raise MaintenanceIntentError("publication_receipt_alias_conflict")
    return row


def _publication_digest(receipt: sqlite3.Row) -> str:
    fields = (
        "observation_id",
        "league_id",
        "season",
        "scoring_week",
        "previous_snapshot_id",
        "published_snapshot_id",
        "candidate_sha256",
        "observation_sha256",
        "payloads_sha256",
    )
    return _sha256({field: receipt[field] for field in fields})


class BaselineMaintenanceIntents:
    """Store intents in the authoritative snapshot database with no execution hooks."""

    def __init__(self, coordinator: BackgroundRunCoordinator, *, enabled: bool = False):
        self.coordinator = coordinator
        self.store = coordinator.service.dependencies.store
        self.enabled = enabled

    def _require_enabled(self) -> None:
        if self.enabled is not True:
            raise MaintenanceIntentError("intent_bookkeeping_disabled")

    def initialize(self) -> None:
        self._require_enabled()
        with closing(self.store._connect()) as connection, connection:
            self.store._verify_database_schema(connection)
            connection.execute(_CREATE)

    def get(self, intent_id: str) -> MaintenanceIntent:
        with closing(self.store._connect()) as connection:
            self.store._verify_database_schema(connection)
            try:
                return _read(connection, intent_id)
            except sqlite3.Error as exc:
                raise MaintenanceIntentError("intent_store_unavailable") from exc

    def observe(
        self,
        observation_id: int,
        request: BaselineAnalysisRequest,
        *,
        authorization_id: str,
    ) -> MaintenanceIntent:
        """Record an exact authorized publication once, without assessing or submitting work."""
        self._require_enabled()
        if (
            not isinstance(authorization_id, str)
            or re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", authorization_id) is None
        ):
            raise MaintenanceIntentError("maintenance_authorization_required")
        snapshot = self.store.verify(request.snapshot.snapshot_id)
        if request != automatic_baseline_request(snapshot):
            raise MaintenanceIntentError("request_outside_automatic_baseline_policy")
        with closing(self.store._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            receipt = _publication(connection, observation_id)
            if (
                receipt["published_snapshot_id"],
                receipt["league_id"],
                receipt["season"],
            ) != (snapshot.snapshot_id, snapshot.league_id, snapshot.season):
                raise MaintenanceIntentError("publication_source_mismatch")
            identity = IntentIdentity(
                observation_id=receipt["observation_id"],
                publication_sha256=_publication_digest(receipt),
                canonical_sha256=snapshot.canonical_sha256,
                authorization_id=authorization_id,
                request=request,
            )
            if (
                _head(connection, snapshot.league_id, snapshot.season)
                != snapshot.snapshot_id
            ):
                raise MaintenanceIntentError("source_is_not_latest_publication")
            connection.execute(
                """INSERT INTO baseline_maintenance_intents_v1 VALUES (?, ?, ?, ?, NULL)
                   ON CONFLICT(intent_id) DO NOTHING""",
                (
                    identity.intent_id,
                    identity.model_dump_json(),
                    "pending",
                    "intent_observed",
                ),
            )
            return _read(connection, identity.intent_id)

    def reconcile(
        self, intent_id: str, *, authorization_id: str | None
    ) -> MaintenanceIntent:
        """Record a point-in-time disposition, with current authorization supplied by the caller."""
        self._require_enabled()
        original = self.get(intent_id)
        if (
            original.state is IntentState.SUPERSEDED
            or original.reason == "maintenance_authorization_withdrawn"
        ):
            return original
        identity = original.identity
        selector = identity.request.snapshot
        observed_run_id = None
        if authorization_id is None:
            state, reason = IntentState.WITHHELD, "maintenance_authorization_disabled"
        elif authorization_id != identity.authorization_id:
            state, reason = IntentState.WITHHELD, "maintenance_authorization_withdrawn"
        else:
            state, reason, observed_run_id = self._assess(identity)
        with closing(self.store._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if _read(connection, intent_id) != original:
                raise MaintenanceIntentError("intent_changed_during_reconciliation")
            if state in (IntentState.PENDING, IntentState.RECONCILED):
                if (
                    _head(connection, selector.league_id, selector.season)
                    != selector.snapshot_id
                ):
                    state, reason, observed_run_id = (
                        IntentState.WITHHELD,
                        "source_changed_during_reconciliation",
                        None,
                    )
                else:
                    try:
                        receipt = _publication(connection, identity.observation_id)
                        if _publication_digest(receipt) != identity.publication_sha256:
                            raise MaintenanceIntentError(
                                "publication_receipt_unverified"
                            )
                    except MaintenanceIntentError:
                        state, reason, observed_run_id = (
                            IntentState.WITHHELD,
                            "publication_receipt_unverified",
                            None,
                        )
            updated = MaintenanceIntent(identity, state, reason, observed_run_id)
            if updated != original:
                connection.execute(
                    """UPDATE baseline_maintenance_intents_v1 SET state=?, reason=?, observed_run_id=?
                       WHERE intent_id=?""",
                    (state.value, reason, observed_run_id, intent_id),
                )
            return updated

    def earlier_intent_ids(self, identity: IntentIdentity) -> tuple[str, ...]:
        """Find unresolved earlier intents in the exact league/season scope."""
        selector = identity.request.snapshot
        with closing(self.store._connect()) as connection:
            rows = connection.execute(
                """SELECT intent_id FROM baseline_maintenance_intents_v1 AS intents
                   JOIN snapshots AS prior
                     ON prior.snapshot_id = json_extract(intents.identity_json, '$.request.snapshot.snapshot_id')
                   JOIN snapshots AS current ON current.snapshot_id = ?
                   WHERE prior.league_id = current.league_id AND prior.season = current.season
                     AND prior.published_at_utc < current.published_at_utc
                     AND intents.state != 'superseded'
                     AND intents.reason != 'maintenance_authorization_withdrawn'
                   ORDER BY prior.published_at_utc, intents.intent_id""",
                (selector.snapshot_id,),
            )
            return tuple(row["intent_id"] for row in rows)

    @contextmanager
    def admission_fence(self, intent_id: str, *, authorization_id: str | None):
        """Hold the publication head stable through the coordinator's durable admission."""
        self._require_enabled()
        with closing(self.store._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            intent = _read(connection, intent_id)
            identity = intent.identity
            selector = identity.request.snapshot
            if (
                intent.state is not IntentState.PENDING
                or authorization_id != identity.authorization_id
            ):
                raise MaintenanceIntentError("intent_not_authorized_for_admission")
            if (
                _head(connection, selector.league_id, selector.season)
                != selector.snapshot_id
            ):
                raise MaintenanceIntentError("source_changed_before_admission")
            receipt = _publication(connection, identity.observation_id)
            if _publication_digest(receipt) != identity.publication_sha256:
                raise MaintenanceIntentError("publication_receipt_unverified")
            yield identity

    def _assess(self, identity: IntentIdentity) -> tuple[IntentState, str, str | None]:
        selector = identity.request.snapshot
        try:
            with closing(self.store._connect()) as connection:
                receipt = _publication(connection, identity.observation_id)
                if _publication_digest(receipt) != identity.publication_sha256:
                    return IntentState.WITHHELD, "publication_receipt_unverified", None
            original = self.store.verify(selector.snapshot_id)
            if (
                original.canonical_sha256 != identity.canonical_sha256
                or identity.request != automatic_baseline_request(original)
            ):
                return IntentState.WITHHELD, "intent_source_or_request_unverified", None
            latest = self.store.newest_metadata(original.league_id, original.season)
            if latest is None or self.store.verify(latest.snapshot_id) != latest:
                return IntentState.WITHHELD, "latest_source_unverified", None
            if latest.snapshot_id != original.snapshot_id:
                if latest.published_at_utc <= original.published_at_utc:
                    return IntentState.WITHHELD, "latest_source_order_unverified", None
                return IntentState.SUPERSEDED, "newer_verified_publication", None

            decision = assess_automatic_baseline(
                self.coordinator,
                identity.request,
                verified_canonical_sha256=identity.canonical_sha256,
                maintenance_enabled=True,
            )
            if (
                decision.disposition is AdmissionDisposition.REUSE_RETAINED
                and decision.run_id
            ):
                compatibility = assess_shared_forecast(
                    self.coordinator.service,
                    self.coordinator.store,
                    selector,
                    run_id=decision.run_id,
                )
                if (
                    compatibility.disposition
                    is not SharedForecastDisposition.EXACT_CURRENT
                ):
                    return IntentState.WITHHELD, compatibility.reason, None
            if (
                decision.disposition
                in (
                    AdmissionDisposition.REUSE_RETAINED,
                    AdmissionDisposition.ATTACH_ACTIVE,
                    AdmissionDisposition.ATTACH_PENDING,
                )
                and decision.run_id
            ):
                return IntentState.RECONCILED, decision.reason, decision.run_id
            if decision.disposition in (
                AdmissionDisposition.ELIGIBLE_NEW,
                AdmissionDisposition.DEFER_RESOURCES,
            ):
                return IntentState.PENDING, decision.reason, None
            return IntentState.WITHHELD, decision.reason, None
        except (
            SnapshotStoreError,
            sqlite3.Error,
            ApplicationServiceError,
            ValidationError,
            AutomaticRosterError,
            CurrentWeekEvidenceError,
            TransactionStateError,
            MonteCarloError,
            PrecisionError,
        ):
            return IntentState.WITHHELD, "reconciliation_evidence_unverified", None
