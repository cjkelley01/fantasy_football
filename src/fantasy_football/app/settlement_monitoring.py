"""Read-only startup reconciliation for an explicitly configured settlement cycle."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from ..settlement import SettlementCycle, SettlementStatus
from ..settlement_lifecycle import SettlementLifecycle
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
    snapshot_id = readback.last_published_snapshot_id
    failure = None
    if latest and latest.status in {
        SettlementStatus.INCOMPLETE,
        SettlementStatus.CONTRADICTORY,
        SettlementStatus.OUT_OF_ORDER,
        SettlementStatus.UNSUPPORTED,
    }:
        failure = latest.reason

    publication = None
    recovery = "no_publication_to_verify"
    if snapshot_id:
        try:
            verified = lifecycle.store.verify(snapshot_id)
            if (verified.league_id, verified.season) != (cycle.league_id, cycle.season):
                raise SnapshotStoreError(
                    "Committed snapshot does not match settlement scope."
                )
            publication = verified
        except (SnapshotStoreError, sqlite3.Error, OSError):
            recovery = "committed_snapshot_unverified"
            failure = recovery
        else:
            recovery = "publication_verified"

    eligible = False
    outstanding = None
    if current is None:
        state, outstanding = "awaiting_observation", "verified_settlement_observation"
    elif current.published_snapshot_id:
        state = "published" if publication else "publication_unverified"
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
    elif current.status is SettlementStatus.UNCHANGED and publication:
        state = "published"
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
        last_publication_snapshot_id=snapshot_id,
        last_successful_publication_at=publication.published_at_utc
        if publication
        else None,
        recovery_status=recovery,
        failure_reason=failure,
    )
