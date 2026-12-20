"""Explicit, bounded settlement service replay using saved observations only."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from ..espn_adapter import EspnAdapterError, EspnSourceBundle
from ..settlement import SettlementCycle, SettlementStatus
from ..settlement_lifecycle import (
    SettlementLifecycle,
    SettlementPublicationError,
    SettlementReceipt,
)
from ..snapshot_store import SnapshotMetadata, SnapshotStoreError


class ReplayStage(StrEnum):
    WAITING = "waiting"
    CLOSED = "window_closed"
    CLASSIFIED = "classified"
    VALIDATED = "candidate_validated"
    PUBLISHED = "publication_verified"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ReplayResult:
    stage: ReplayStage
    reason: str
    retry_at: datetime | None = None
    receipt: SettlementReceipt | None = None
    snapshot: SnapshotMetadata | None = None


class SupervisedSettlementReplay:
    """Process at most one explicit observation per call, with no queue or polling."""

    def __init__(
        self,
        lifecycle: SettlementLifecycle,
        cycle: SettlementCycle,
        *,
        clock: Callable[[], datetime],
        cutoff: datetime,
    ) -> None:
        if cutoff.utcoffset() is None:
            raise ValueError("Replay cutoff must include a UTC offset.")
        lifecycle.initialize()
        self.lifecycle = lifecycle
        self.cycle = cycle
        self.clock = clock
        self.cutoff = cutoff

    def step(
        self,
        record: dict,
        *,
        scheduled_at: datetime,
        candidate: EspnSourceBundle | None = None,
        publish: bool = False,
        may_publish: Callable[[], bool] | None = None,
    ) -> ReplayResult:
        """Report the next eligible time or process the supplied input exactly once."""
        now = self.clock()
        if now.utcoffset() is None or scheduled_at.utcoffset() is None:
            raise ValueError("Replay clock and schedule must include UTC offsets.")
        if now >= self.cutoff:
            return ReplayResult(ReplayStage.CLOSED, "replay_cutoff_reached")

        ready_at = scheduled_at
        try:
            observed_at = datetime.fromisoformat(record["retrieval_finished_at_utc"])
            if observed_at.utcoffset() is not None:
                ready_at = max(ready_at, observed_at)
        except (KeyError, TypeError, ValueError):
            # The lifecycle records malformed evidence with its normal reason.
            pass
        if candidate is not None:
            candidate_at = candidate.retrieval_finished_at_utc
            if candidate_at.utcoffset() is None:
                return ReplayResult(ReplayStage.FAILED, "candidate_time_unverified")
            ready_at = max(ready_at, candidate_at)
        if ready_at >= self.cutoff:
            return ReplayResult(ReplayStage.CLOSED, "observation_outside_replay_window")
        if now < ready_at:
            return ReplayResult(
                ReplayStage.WAITING, "observation_not_due", retry_at=ready_at
            )

        try:
            receipt = self.lifecycle.observe(record, self.cycle, candidate=candidate)
        except (SnapshotStoreError, EspnAdapterError, sqlite3.Error):
            return ReplayResult(ReplayStage.FAILED, "observation_persistence_failed")
        if receipt.status is not SettlementStatus.ELIGIBLE:
            return ReplayResult(ReplayStage.CLASSIFIED, receipt.reason, receipt=receipt)
        if receipt.published_snapshot_id is not None:
            return self.reconcile(receipt.observation_id)
        if not publish:
            return ReplayResult(ReplayStage.VALIDATED, receipt.reason, receipt=receipt)

        if candidate is None:
            return ReplayResult(
                ReplayStage.FAILED, "candidate_unavailable", receipt=receipt
            )
        before_publication = self.clock()
        if before_publication.utcoffset() is None or before_publication < now:
            return ReplayResult(
                ReplayStage.FAILED, "replay_clock_invalid", receipt=receipt
            )
        if before_publication >= self.cutoff:
            return ReplayResult(
                ReplayStage.CLOSED, "replay_cutoff_reached", receipt=receipt
            )
        if may_publish is not None and not may_publish():
            return ReplayResult(
                ReplayStage.VALIDATED,
                "publication_authorization_withdrawn",
                receipt=receipt,
            )
        try:
            snapshot = self.lifecycle.publish(receipt.observation_id, candidate)
            receipt = self.lifecycle.get(receipt.observation_id, cycle=self.cycle)
        except SettlementPublicationError as exc:
            return self._recover(receipt.observation_id, failure=exc.code)
        except (SnapshotStoreError, EspnAdapterError, sqlite3.Error):
            return self._recover(receipt.observation_id, failure="publication_failed")
        return ReplayResult(
            ReplayStage.PUBLISHED,
            "publication_receipt_verified",
            receipt=receipt,
            snapshot=snapshot,
        )

    def reconcile(self, observation_id: int) -> ReplayResult:
        """Reopen and verify a recorded receipt without performing publication."""
        return self._recover(observation_id)

    def _recover(
        self, observation_id: int, *, failure: str | None = None
    ) -> ReplayResult:
        try:
            receipt = self.lifecycle.get(observation_id, cycle=self.cycle)
        except (SnapshotStoreError, sqlite3.Error):
            return ReplayResult(ReplayStage.FAILED, "receipt_unavailable")
        if receipt.published_snapshot_id is None:
            if failure:
                return ReplayResult(ReplayStage.FAILED, failure, receipt=receipt)
            if receipt.status is SettlementStatus.ELIGIBLE:
                return ReplayResult(
                    ReplayStage.VALIDATED, "publication_not_committed", receipt=receipt
                )
            return ReplayResult(ReplayStage.CLASSIFIED, receipt.reason, receipt=receipt)
        try:
            snapshot = self.lifecycle.store.verify(receipt.published_snapshot_id)
            if receipt.status is not SettlementStatus.ELIGIBLE or (
                snapshot.league_id,
                snapshot.season,
            ) != (self.cycle.league_id, self.cycle.season):
                raise SnapshotStoreError(
                    "Committed receipt does not match settlement scope."
                )
        except (SnapshotStoreError, sqlite3.Error, OSError):
            return ReplayResult(
                ReplayStage.FAILED, "committed_snapshot_unverified", receipt=receipt
            )
        return ReplayResult(
            ReplayStage.PUBLISHED,
            "publication_receipt_verified",
            receipt=receipt,
            snapshot=snapshot,
        )
