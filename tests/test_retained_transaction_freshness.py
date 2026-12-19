"""Offline retained freshness assessment without analytical execution."""

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.background import BackgroundRunCoordinator
from fantasy_football.app.http import create_app
from fantasy_football.app.retained_transaction_freshness import (
    assess_retained_transaction,
)
from fantasy_football.app.service import ApplicationService
from tests.test_add_drop_compatibility import _retained, _setup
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


def test_freshness_keeps_exact_earlier_evidence(tmp_path):
    base, lifecycle, service, request = _setup(tmp_path)
    retained = _retained(tmp_path, service, request)
    coordinator = BackgroundRunCoordinator(service, retained.store)
    try:
        before = retained.store.result(retained.run_id)
        with TestClient(
            create_app(service, background_coordinator=coordinator)
        ) as client:
            route = f"/api/v1/runs/{retained.run_id}/freshness"
            response = client.get(route, params={"candidate_id": retained.candidate_id})
            assert response.status_code == 200, response.text
            assert response.headers["cache-control"] == "no-store"
            assert (
                response.json()["original_source"]["snapshot_id"]
                == request.snapshot.snapshot_id
            )
            assert client.get(route).status_code == 422
        current = assess_retained_transaction(
            coordinator, retained.run_id, retained.candidate_id
        )
        assert current.freshness == "current"
        assert current.original_assessment.retained_precision_reached
        _publish(lifecycle, _shift(base, 2))
        earlier = assess_retained_transaction(
            coordinator, retained.run_id, retained.candidate_id
        )
        assert earlier.freshness == "earlier"
        assert earlier.original_source == current.original_source
        assert earlier.latest_verified_source != earlier.original_source
        assert earlier.latest_assessment is not None
        assert not earlier.latest_assessment.exact_request_identity
        assert (
            earlier.latest_assessment.disposition
            != current.latest_assessment.disposition
        )
        assert earlier.original_assessment == current.original_assessment
        assert retained.store.result(retained.run_id) == before
    finally:
        coordinator.close()


def test_unverified_latest_keeps_original_evidence(tmp_path, monkeypatch):
    _, lifecycle, service, request = _setup(tmp_path)
    retained = _retained(tmp_path, service, request)
    coordinator = BackgroundRunCoordinator(service, retained.store)
    try:
        monkeypatch.setattr(lifecycle.store, "newest_metadata", lambda *_: None)
        result = assess_retained_transaction(
            coordinator, retained.run_id, retained.candidate_id
        )
        assert result.freshness == "latest_unverified"
        assert (
            result.latest_verified_source is None and result.latest_assessment is None
        )
        assert result.original_assessment.retained_identity_verified
    finally:
        coordinator.close()
