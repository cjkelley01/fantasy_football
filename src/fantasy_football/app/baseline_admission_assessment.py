"""Advisory admission for the existing opt-in automatic shared baseline."""

import sqlite3
from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from ..monte_carlo import (
    baseline_configuration_fingerprint_scope,
    monte_carlo_run_identity,
    simulation_configuration_fingerprint,
)
from ..monte_carlo_precision import precision_configuration_fingerprint
from ..snapshot_store import SnapshotStoreError
from .automatic_baseline import automatic_baseline_request
from .background import _TERMINAL_METADATA_RESERVE_BYTES, BackgroundRunCoordinator
from .contracts import BaselineAnalysisRequest, BuildProvenance
from .service import ApplicationServiceError, _sha256


class AdmissionDisposition(StrEnum):
    ATTACH_ACTIVE = "attach_active"
    ATTACH_PENDING = "attach_pending"
    REUSE_RETAINED = "reuse_retained"
    ELIGIBLE_NEW = "eligible_new_computation"
    DEFER_RESOURCES = "defer_resources"
    WITHHOLD_EVIDENCE = "withhold_insufficient_evidence"
    WITHHOLD_UNSUPPORTED = "withhold_unsupported_state"
    WITHHOLD_DISABLED = "withhold_automatic_maintenance_disabled"


@dataclass(frozen=True, slots=True)
class BaselineAdmissionDecision:
    disposition: AdmissionDisposition
    reason: str
    snapshot_id: str
    request_sha256: str
    run_id: str | None = None


def assess_automatic_baseline(
    coordinator: BackgroundRunCoordinator,
    request: BaselineAnalysisRequest,
    *,
    verified_canonical_sha256: str,
    maintenance_enabled: bool,
) -> BaselineAdmissionDecision:
    """Assess exactly one shared policy request without admitting or reserving work."""
    selector = request.snapshot
    request_sha = _sha256(request.model_dump(mode="json"))

    def decision(disposition, reason, run_id=None):
        return BaselineAdmissionDecision(
            disposition, reason, selector.snapshot_id, request_sha, run_id
        )

    if maintenance_enabled is not True:
        return decision(
            AdmissionDisposition.WITHHOLD_DISABLED, "automatic_maintenance_disabled"
        )
    try:
        loaded = coordinator._validate("baseline", request)
        metadata = loaded.metadata
        if metadata.canonical_sha256 != verified_canonical_sha256 or (
            selector.league_id,
            selector.season,
        ) != (metadata.league_id, metadata.season):
            return decision(
                AdmissionDisposition.WITHHOLD_EVIDENCE,
                "verified_source_identity_mismatch",
            )
        latest = coordinator.service.dependencies.store.newest_metadata(
            metadata.league_id, metadata.season
        )
        if latest != metadata:
            return decision(
                AdmissionDisposition.WITHHOLD_EVIDENCE,
                "source_is_not_latest_publication",
            )
        if request != automatic_baseline_request(metadata):
            return decision(
                AdmissionDisposition.WITHHOLD_UNSUPPORTED,
                "request_outside_automatic_baseline_policy",
            )
        service = coordinator.service
        service.validate_baseline_scoring_boundary(request, loaded.snapshot)
        initial = service.baseline_overflow_initial_state(loaded, request)
        simulation = service._simulation(
            request.simulation, loaded=loaded, initial_state=initial
        )
        model = service._model(request.outcome_model)
        with baseline_configuration_fingerprint_scope(
            loaded.snapshot, simulation, model
        ):
            exact_identity = (
                simulation_configuration_fingerprint(
                    loaded.snapshot, simulation, model
                ),
                monte_carlo_run_identity(loaded.snapshot, simulation, model),
                precision_configuration_fingerprint(
                    service._precision(request.precision)
                ),
            )
    except ApplicationServiceError as exc:
        disposition = (
            AdmissionDisposition.DEFER_RESOURCES
            if exc.category == "resource_exhausted"
            else AdmissionDisposition.WITHHOLD_UNSUPPORTED
            if exc.category == "unsupported_configuration"
            else AdmissionDisposition.WITHHOLD_EVIDENCE
        )
        return decision(disposition, exc.code)
    except (SnapshotStoreError, sqlite3.Error):
        return decision(
            AdmissionDisposition.WITHHOLD_EVIDENCE, "snapshot_evidence_unavailable"
        )

    rejected_retained = False
    try:
        with coordinator._lock:
            if coordinator._closing:
                return decision(
                    AdmissionDisposition.DEFER_RESOURCES, "coordinator_closing"
                )
            for row in coordinator.store.matching_baselines(
                selector.snapshot_id, request.model_dump_json()
            ):
                if row["status"] in {"running", "queued"}:
                    future = coordinator._futures.get(row["run_id"])
                    if (
                        future is None
                        or future.done()
                        or BuildProvenance.model_validate_json(row["build_json"])
                        != service.build
                    ):
                        return decision(
                            AdmissionDisposition.WITHHOLD_EVIDENCE,
                            "equivalent_run_ownership_unverified",
                        )
                    if row["status"] == "running":
                        return decision(
                            AdmissionDisposition.ATTACH_ACTIVE,
                            "exact_active_run",
                            row["run_id"],
                        )
                    return decision(
                        AdmissionDisposition.ATTACH_PENDING,
                        "exact_queued_run",
                        row["run_id"],
                    )
                if BuildProvenance.model_validate_json(
                    row["build_json"]
                ) == service.build and coordinator._compatible_completed_baseline(
                    row,
                    request,
                    metadata.canonical_sha256,
                    exact_identity,
                    expected_build=service.build,
                ):
                    return decision(
                        AdmissionDisposition.REUSE_RETAINED,
                        "exact_precision_satisfied_result",
                        row["run_id"],
                    )
                rejected_retained = True
            if (
                coordinator.store.active_count()
                >= coordinator.policy.maximum_active_runs
                + coordinator.policy.maximum_pending_runs
            ):
                return decision(
                    AdmissionDisposition.DEFER_RESOURCES, "background_queue_full"
                )
            if (
                coordinator.store.logical_storage_bytes()
                + _TERMINAL_METADATA_RESERVE_BYTES
                > coordinator.policy.maximum_result_store_bytes
            ):
                return decision(
                    AdmissionDisposition.DEFER_RESOURCES,
                    "background_result_storage_full",
                )
    except (sqlite3.Error, ValidationError):
        return decision(AdmissionDisposition.WITHHOLD_EVIDENCE, "run_state_unverified")
    return decision(
        AdmissionDisposition.ELIGIBLE_NEW,
        "existing_result_does_not_satisfy_contract"
        if rejected_retained
        else "no_equivalent_run",
    )
