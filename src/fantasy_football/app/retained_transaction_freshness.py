"""Read-only freshness assessment for an exact retained transaction result."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from pydantic import ValidationError

from ..settlement_lifecycle import SettlementLifecycle
from ..snapshot_store import SnapshotMetadata, SnapshotStoreError
from .add_drop_compatibility import (
    RetainedAddDrop,
    TransactionCompatibility,
    assess_add_drop,
)
from .background import BackgroundRunCoordinator
from .service import ApplicationServiceError
from .timed_trade_compatibility import assess_timed_trade


@dataclass(frozen=True, slots=True)
class VerifiedSource:
    snapshot_id: str
    canonical_sha256: str
    retrieved_at_utc: datetime

    @classmethod
    def from_metadata(cls, metadata: SnapshotMetadata):
        return cls(
            metadata.snapshot_id,
            metadata.canonical_sha256,
            metadata.retrieval_finished_at_utc,
        )


@dataclass(frozen=True, slots=True)
class RetainedTransactionFreshness:
    run_id: str
    request_sha256: str
    candidate_id: str | None
    original_source: VerifiedSource
    latest_verified_source: VerifiedSource | None
    freshness: str
    original_assessment: TransactionCompatibility
    latest_assessment: TransactionCompatibility | None


def assess_retained_transaction(
    coordinator: BackgroundRunCoordinator, run_id: str, candidate_id: str | None
) -> RetainedTransactionFreshness:
    store = coordinator.store
    service = coordinator.service
    run = store.get(run_id)
    if run.run_type == "action_search" and candidate_id:
        load_request = store.retained_action_search_request

        def assess(request, observation_id=None):
            return assess_add_drop(
                service,
                request,
                RetainedAddDrop(store, run_id, candidate_id),
                observation_id=observation_id,
            )
    elif run.run_type == "manual_scenario" and candidate_id is None:
        load_request = store.retained_manual_scenario_request

        def assess(request, observation_id=None):
            return assess_timed_trade(
                service,
                request,
                run_id,
                retained_store=store,
                observation_id=observation_id,
            )
    else:
        raise ApplicationServiceError(
            "retained_transaction_scope_invalid",
            "invalid_request",
            "Select an exact retained acquisition candidate or a saved manual scenario.",
            run_id=run_id,
        )
    try:
        request = load_request(run_id)
        original = service._load(request.snapshot).metadata
    except (ValidationError, SnapshotStoreError, sqlite3.Error) as exc:
        raise ApplicationServiceError(
            "retained_source_unverified",
            "invalid_request",
            "The original saved source could not be verified.",
            run_id=run_id,
        ) from exc
    original_assessment = assess(request)
    latest = None
    latest_assessment = None
    freshness = "latest_unverified"
    snapshots = service.dependencies.store
    try:
        newest = snapshots.newest_metadata(original.league_id, original.season)
        if newest is not None:
            selector = request.snapshot.model_copy(
                update={"snapshot_id": newest.snapshot_id}
            )
            verified = service._load(selector).metadata
            if verified == newest:
                latest = verified
    except (ApplicationServiceError, SnapshotStoreError, sqlite3.Error):
        pass  # Report unverified latest evidence while preserving the original result.

    if latest is not None:
        if original == latest:
            freshness = "current"
            latest_assessment = original_assessment
        else:
            freshness = "earlier"
            try:
                observation_id = SettlementLifecycle(
                    snapshots
                ).publication_observation_id(original.snapshot_id, latest.snapshot_id)
            except (SnapshotStoreError, sqlite3.Error):
                observation_id = None
            latest_assessment = assess(
                request.model_copy(update={"snapshot": selector}), observation_id
            )

    return RetainedTransactionFreshness(
        run_id,
        run.request_sha256,
        candidate_id,
        VerifiedSource.from_metadata(original),
        VerifiedSource.from_metadata(latest) if latest is not None else None,
        freshness,
        original_assessment,
        latest_assessment,
    )
