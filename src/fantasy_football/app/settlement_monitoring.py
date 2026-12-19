"""Read-only startup reconciliation for an explicitly configured settlement cycle."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from ..settlement import SettlementCycle, SettlementStatus
from ..settlement_lifecycle import SettlementLifecycle, SettlementReceipt
from ..snapshot_store import SnapshotStoreError


@dataclass(frozen=True, slots=True)
class SettlementMonitoring:
    cycle: SettlementCycle
    clock: Callable[[], datetime]
    observation_windows: tuple[datetime, ...] = ()

    def __post_init__(self) -> None:
        if any(window.utcoffset() is None for window in self.observation_windows):
            raise ValueError("Settlement monitoring windows require UTC offsets.")
        if tuple(sorted(set(self.observation_windows))) != self.observation_windows:
            raise ValueError(
                "Settlement monitoring windows must be unique and ordered."
            )


@dataclass(frozen=True, slots=True)
class SettlementStatusView:
    monitoring_enabled: bool = False
    automatic_operation_enabled: bool = False
    cycle: SettlementCycle | None = None
    state: str = "disabled"
    unfinished: bool = False
    last_successful_observation_at: datetime | None = None
    next_eligible_observation_at: datetime | None = None
    last_accepted_snapshot_id: str | None = None
    publication_eligible: bool = False
    publication_authorized: bool = False
    outstanding_evidence: str | None = None
    observation_id: int | None = None
    observation_publication_snapshot_id: str | None = None
    last_verified_publication_observation_id: int | None = None
    last_publication_snapshot_id: str | None = None
    last_successful_publication_at: datetime | None = None
    recovery_status: str = "not_configured"
    failure_reason: str | None = None


def settlement_status(
    lifecycle: SettlementLifecycle, monitoring: SettlementMonitoring
) -> SettlementStatusView:
    """Reopen receipts and verify committed evidence without submitting work."""
    cycle = monitoring.cycle
    try:
        readback = lifecycle.read_cycle(cycle)
        now = monitoring.clock()
        if now.utcoffset() is None:
            raise ValueError("Settlement monitoring clock requires a UTC offset.")
    except (SnapshotStoreError, sqlite3.Error, ValueError):
        return SettlementStatusView(
            monitoring_enabled=True,
            cycle=cycle,
            state="unavailable",
            recovery_status="readback_failed",
            failure_reason="settlement_status_unavailable",
        )
    current = readback.current
    latest = readback.latest
    failure = None
    if latest and latest.status in {
        SettlementStatus.INCOMPLETE,
        SettlementStatus.CONTRADICTORY,
        SettlementStatus.OUT_OF_ORDER,
        SettlementStatus.UNSUPPORTED,
    }:
        failure = latest.reason

    def verify_publication(receipt: SettlementReceipt):
        if (
            receipt.status is not SettlementStatus.ELIGIBLE
            or not receipt.published_snapshot_id
        ):
            return None
        try:
            verified = lifecycle.store.verify(receipt.published_snapshot_id)
        except (SnapshotStoreError, sqlite3.Error, OSError):
            return None
        if (verified.snapshot_id, verified.league_id, verified.season) == (
            receipt.published_snapshot_id,
            cycle.league_id,
            cycle.season,
        ):
            return verified
        return None

    observation_snapshot_id = latest.published_snapshot_id if latest else None
    current_publication = (
        verify_publication(latest) if observation_snapshot_id else None
    )
    recovery = "no_publication_to_verify"
    if observation_snapshot_id:
        recovery = (
            "publication_verified"
            if current_publication
            else "committed_snapshot_unverified"
        )
        if current_publication is None:
            failure = recovery

    historical = None
    historical_receipt = None
    checked = (
        {observation_snapshot_id: current_publication}
        if observation_snapshot_id
        else {}
    )
    for receipt in readback.published_receipts:
        if receipt.status is not SettlementStatus.ELIGIBLE:
            continue
        snapshot_id = receipt.published_snapshot_id
        if snapshot_id not in checked:
            checked[snapshot_id] = verify_publication(receipt)
        historical = checked[snapshot_id]
        if historical is not None:
            historical_receipt = receipt
            break

    eligible = False
    outstanding = None
    if observation_snapshot_id:
        state = "published" if current_publication else "publication_unverified"
    elif failure:
        state, outstanding = "observation_unverified", "verified_settlement_observation"
    elif current is None:
        state, outstanding = "awaiting_observation", "verified_settlement_observation"
    elif current.status is SettlementStatus.ELIGIBLE:
        eligible = current.previous_snapshot_id == readback.last_accepted_snapshot_id
        state = "candidate_validated" if eligible else "candidate_needs_revalidation"
        outstanding = (
            "explicit_publication_request" if eligible else "current_source_candidate"
        )
    elif current.status is SettlementStatus.RECONCILED or (
        current.status is SettlementStatus.UNCHANGED
        and current.reason == "same_verified_rollover_payloads"
    ):
        state, outstanding = "awaiting_candidate", "validated_next_week_candidate"
    else:
        state, outstanding = "unsettled", "reconciled_rollover_evidence"

    next_at = next(
        (window for window in monitoring.observation_windows if window >= now), None
    )
    return SettlementStatusView(
        monitoring_enabled=True,
        cycle=cycle,
        state=state,
        unfinished=state != "published",
        last_successful_observation_at=readback.last_observed_at,
        next_eligible_observation_at=next_at,
        last_accepted_snapshot_id=readback.last_accepted_snapshot_id,
        publication_eligible=eligible,
        outstanding_evidence=outstanding,
        observation_id=latest.observation_id if latest else None,
        observation_publication_snapshot_id=observation_snapshot_id,
        last_verified_publication_observation_id=historical_receipt.observation_id
        if historical_receipt
        else None,
        last_publication_snapshot_id=historical.snapshot_id if historical else None,
        last_successful_publication_at=historical.published_at_utc
        if historical
        else None,
        recovery_status=recovery,
        failure_reason=failure,
    )
