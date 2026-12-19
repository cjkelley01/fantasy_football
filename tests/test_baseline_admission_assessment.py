"""Offline advisory admission tests with no analytical execution."""

from concurrent.futures import Future
from datetime import UTC, datetime, timedelta

import pytest

from fantasy_football.app.automatic_baseline import automatic_baseline_request
from fantasy_football.app.background import (
    BackgroundRunCoordinator,
    BackgroundRunPolicy,
    BackgroundRunStore,
)
from fantasy_football.app.baseline_admission_assessment import (
    AdmissionDisposition as D,
)
from fantasy_football.app.baseline_admission_assessment import assess_automatic_baseline
from fantasy_football.app.contracts import BaselineAnalysisResult
from fantasy_football.app.service import ApplicationService, _SyntheticBatch
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from tests.test_add_drop_compatibility import _setup
from tests.test_settlement_lifecycle import _shift
from tests.test_source_changes import _publish


@pytest.fixture(autouse=True)
def fake_execution_boundary(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("A read-only assessment attempted execution or admission.")

    for name in ("run_baseline", "run_action_search", "run_manual_scenario"):
        monkeypatch.setattr(ApplicationService, name, forbidden)
    for name in ("submit", "ensure_baseline"):
        monkeypatch.setattr(BackgroundRunCoordinator, name, forbidden)


@pytest.fixture
def admission(tmp_path):
    base, lifecycle, service, _ = _setup(tmp_path)
    metadata = lifecycle.store.newest_metadata(77, 2026)
    request = automatic_baseline_request(metadata)
    store = BackgroundRunStore(tmp_path / "baseline.sqlite")
    coordinator = BackgroundRunCoordinator(
        service, store, BackgroundRunPolicy(maximum_result_store_bytes=100_000)
    )

    def check(request=request, *, digest=metadata.canonical_sha256, enabled=True):
        return assess_automatic_baseline(
            coordinator,
            request,
            verified_canonical_sha256=digest,
            maintenance_enabled=enabled,
        )

    yield base, lifecycle, coordinator, request, check
    coordinator._futures.clear()
    coordinator.close()


def _create(coordinator, request, run_id="exact"):
    coordinator.store.create(
        run_id,
        "baseline",
        request.model_dump_json(),
        request.snapshot.snapshot_id,
        coordinator.service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )


def test_admission_scope_and_source(admission):
    base, lifecycle, coordinator, request, check = admission
    assert check().disposition is D.ELIGIBLE_NEW
    assert check() == check()
    assert check(enabled=False).disposition is D.WITHHOLD_DISABLED
    assert check(digest="incorrect").reason == "verified_source_identity_mismatch"
    missing = request.model_copy(
        update={
            "snapshot": request.snapshot.model_copy(update={"snapshot_id": "missing"})
        }
    )
    assert check(missing).disposition is D.WITHHOLD_EVIDENCE
    changed = request.model_copy(
        update={"simulation": request.simulation.model_copy(update={"master_seed": 88})}
    )
    assert check(changed).disposition is D.WITHHOLD_UNSUPPORTED
    _create(coordinator, changed, "different")
    assert check().disposition is D.ELIGIBLE_NEW
    _publish(lifecycle, _shift(base, 2))
    assert check().reason == "source_is_not_latest_publication"
    assert len(coordinator.store.list()) == 1


def test_admission_queued_running_and_resource_changes(admission, monkeypatch):
    _, _, coordinator, request, check = admission
    assert check().disposition is D.ELIGIBLE_NEW
    with monkeypatch.context() as patch:
        patch.setattr(coordinator.store, "active_count", lambda: 999)
        assert check().reason == "background_queue_full"
        patch.setattr(coordinator.store, "active_count", lambda: 0)
        patch.setattr(coordinator.store, "logical_storage_bytes", lambda: 100_000)
        assert check().reason == "background_result_storage_full"
    _create(coordinator, request)
    assert check().reason == "equivalent_run_ownership_unverified"
    coordinator._futures["exact"] = Future()
    assert check().disposition is D.ATTACH_PENDING
    assert coordinator.store.transition_running("exact")
    assert check().disposition is D.ATTACH_ACTIVE
    assert len(coordinator.store.list()) == 1


@pytest.mark.parametrize("defect", [None, "precision", "coverage", "identity"])
def test_admission_retained_receipt(admission, defect):
    base, lifecycle, coordinator, request, check = admission
    service, store = coordinator.service, coordinator.store
    loaded = service._load(request.snapshot)
    initial = service.baseline_overflow_initial_state(loaded, request)
    simulation = service._simulation(
        request.simulation, loaded=loaded, initial_state=initial
    )
    provenance = service._provenance(
        loaded,
        _SyntheticBatch(simulation, service._model(request.outcome_model), loaded),
        request,
        "fixture",
    )
    if defect == "identity":
        provenance = provenance.model_copy(
            update={"engine_run_identity_sha256": "wrong"}
        )
    result = BaselineAnalysisResult(
        provenance=provenance,
        precision_config_sha256=precision_configuration_fingerprint(
            service._precision(request.precision)
        ),
        stopping_reason="precision_reached",
        league_wide_precision_reached=defect != "precision",
        requested_paths=1000,
        completed_paths=999 if defect == "coverage" else 1000,
        incomplete_paths=1 if defect == "coverage" else 0,
        teams=(),
        incomplete_capabilities=(),
        limitations=(),
    )
    _create(coordinator, request)
    assert store.transition_running("exact")
    assert store.finish("exact", "completed", result_json=result.model_dump_json())
    before = store.result("exact")
    outcome = check()
    assert outcome.disposition is (
        D.REUSE_RETAINED if defect is None else D.ELIGIBLE_NEW
    )
    assert outcome.run_id == ("exact" if defect is None else None)
    assert store.result("exact") == before
    if defect is None:
        _publish(lifecycle, _shift(base, 2))
        assert check().reason == "source_is_not_latest_publication"
        assert store.result("exact") == before


def test_reopened_store_does_not_attach_interrupted_work(tmp_path):
    _, lifecycle, service, _ = _setup(tmp_path)
    metadata = lifecycle.store.newest_metadata(77, 2026)
    request = automatic_baseline_request(metadata)
    path = tmp_path / "reopened.sqlite"
    original = BackgroundRunCoordinator(service, BackgroundRunStore(path))
    _create(original, request)
    assert original.store.transition_running("exact")
    original.store.release_lease()
    reopened = BackgroundRunCoordinator(service, BackgroundRunStore(path))
    try:
        assert reopened.store.get("exact").status == "interrupted"
        decision = assess_automatic_baseline(
            reopened,
            request,
            verified_canonical_sha256=metadata.canonical_sha256,
            maintenance_enabled=True,
        )
        assert decision.disposition is D.ELIGIBLE_NEW and decision.run_id is None
        assert len(reopened.store.list()) == 1
    finally:
        reopened.close()
        original.close()
