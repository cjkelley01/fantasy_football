"""Exercise settlement monitoring through the real application lifespan and HTTP seam."""

import sqlite3
from contextlib import closing
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.app.settlement_monitoring import SettlementMonitoring
from fantasy_football.app.settlement_replay import SupervisedSettlementReplay
from fantasy_football.espn_adapter import translate_bundle
from fantasy_football.settlement import SettlementCycle
from fantasy_football.settlement_lifecycle import (
    CommittedPublicationUnverified,
    SettlementLifecycle,
)
from fantasy_football.snapshot_store import (
    SnapshotIntegrityError,
    SnapshotStore,
    SnapshotStoreError,
)
from tests.test_settlement import _candidate, _record, _settled_bundle
from tests.test_settlement_lifecycle import CYCLE, _change, _shift
from tests.test_settlement_replay import _early

STATUS = "/api/v1/refresh/settlement"


@pytest.fixture
def snapshot_store(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail(
            "Monitoring attempted live retrieval, refresh submission or analytical admission."
        )

    monkeypatch.setattr("fantasy_football.app.refresh.fetch_current_state", forbidden)
    monkeypatch.setattr(
        "fantasy_football.app.refresh.SnapshotRefreshCoordinator.submit", forbidden
    )
    monkeypatch.setattr(
        "fantasy_football.app.background.BackgroundRunCoordinator.ensure_baseline",
        forbidden,
    )
    store = SnapshotStore(tmp_path / "snapshots.sqlite")
    store.initialize()
    store.publish(translate_bundle(_candidate()))
    return store


def _read(store, monitoring=None):
    app = create_app(database_path=store.path, settlement_monitoring=monitoring)
    with TestClient(app) as client:
        response = client.get(STATUS)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert client.post(STATUS).status_code == 405
        assert not app.state.background_coordinator.store.list()
        assert client.get("/api/v1/refreshes/current").json() is None
        return response.json()


def test_optional_startup_recovers_committed_receipt_without_reminting(
    snapshot_store, monkeypatch
):
    store = snapshot_store
    prior = store.newest_metadata(77, 2026)
    bundle = _settled_bundle()
    now = bundle.retrieval_finished_at_utc
    window = now + timedelta(minutes=30)
    monitoring = SettlementMonitoring(CYCLE, lambda: now, (window,))
    assert _read(store)["state"] == "disabled"
    initial = _read(store, monitoring)
    assert initial["state"] == "awaiting_observation"
    assert (
        initial["next_eligible_observation_at"].replace("Z", "+00:00")
        == window.isoformat()
    )

    lifecycle = SettlementLifecycle(store)
    _, early = _early(bundle)
    lifecycle.observe(early, CYCLE)
    unsettled = _read(store, monitoring)
    assert unsettled["state"] == "unsettled" and unsettled["unfinished"]
    assert unsettled["last_successful_observation_at"] is not None
    assert unsettled["last_accepted_snapshot_id"] == prior.snapshot_id

    record = _record(bundle, 1)
    lifecycle.observe(record, CYCLE)
    assert (
        _read(store, monitoring)["outstanding_evidence"]
        == "validated_next_week_candidate"
    )
    invalid = _record(_shift(bundle, 5), 1)
    invalid["sources"].pop()
    lifecycle.observe(invalid, CYCLE)
    incomplete = _read(store, monitoring)
    assert incomplete["state"] == "observation_unverified"
    assert incomplete["failure_reason"] == "capture_integrity_or_roles_unverified"
    receipt = lifecycle.observe(record, CYCLE, candidate=bundle)
    staged = _read(store, monitoring)
    assert staged["publication_eligible"] and staged["unfinished"]
    assert (
        not staged["publication_authorized"]
        and not staged["automatic_operation_enabled"]
    )
    assert len(store.list_snapshots()) == 1

    def lost_ack(snapshot_id):
        raise SnapshotStoreError("simulated loss after commit")

    with monkeypatch.context() as patch:
        patch.setattr(store, "verify", lost_ack)
        with pytest.raises(CommittedPublicationUnverified):
            lifecycle.publish(receipt.observation_id, bundle)
    committed = lifecycle.get(receipt.observation_id).published_snapshot_id
    assert committed is not None
    reopened = _read(store, monitoring)
    assert reopened["state"] == "published" and not reopened["unfinished"]
    assert (
        reopened["last_publication_snapshot_id"]
        == reopened["last_accepted_snapshot_id"]
        == committed
    )
    assert reopened["recovery_status"] == "publication_verified"
    assert reopened["last_successful_publication_at"] is not None
    assert _read(store, monitoring) == reopened
    assert len(store.list_snapshots()) == 2
    store.require_database_integrity()


def test_cycle_monitoring_does_not_substitute_another_scope(snapshot_store):
    store = snapshot_store
    bundle = _settled_bundle()
    _read(store, SettlementMonitoring(CYCLE, lambda: bundle.retrieval_finished_at_utc))
    receipt = SettlementLifecycle(store).observe(
        _record(bundle, 1), CYCLE, candidate=bundle
    )
    assert receipt.candidate_sha256
    other = SettlementMonitoring(
        SettlementCycle(78, 2026, 1), lambda: bundle.retrieval_finished_at_utc
    )
    result = _read(store, other)
    assert result["state"] == "awaiting_observation"
    assert result["last_accepted_snapshot_id"] is None
    assert result["last_publication_snapshot_id"] is None


def _has_journal(store):
    with closing(sqlite3.connect(store.path)) as connection:
        return (
            connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='settlement_observations_v1'"
            ).fetchone()
            is not None
        )


def test_injected_service_owns_journal_and_replay_readback(snapshot_store, tmp_path):
    intended = snapshot_store
    unrelated = SnapshotStore(tmp_path / "unrelated.sqlite")
    unrelated.initialize()
    unrelated_before = (tmp_path / "unrelated.sqlite").read_bytes()
    service = ApplicationService(ApplicationDependencies(intended))
    bundle = _settled_bundle()
    monitoring = SettlementMonitoring(CYCLE, lambda: bundle.retrieval_finished_at_utc)

    with TestClient(create_app(service, database_path=unrelated.path)) as client:
        assert client.get(STATUS).json()["state"] == "disabled"
        assert not _has_journal(intended)
    app = create_app(
        service, database_path=unrelated.path, settlement_monitoring=monitoring
    )
    with TestClient(app) as client:
        assert _has_journal(intended)
        initial = client.get(STATUS).json()
        assert (
            initial["last_accepted_snapshot_id"]
            == intended.newest_metadata(77, 2026).snapshot_id
        )
        lifecycle = SettlementLifecycle(intended)
        receipt = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
        result = client.get(STATUS).json()
        assert result["state"] == "candidate_validated"
        assert lifecycle.get(receipt.observation_id).published_snapshot_id is None
        assert not app.state.background_coordinator.store.list()

    assert not _has_journal(unrelated)
    assert (tmp_path / "unrelated.sqlite").read_bytes() == unrelated_before


def test_committed_corrupt_snapshot_stays_unverified_and_is_not_replaced(
    snapshot_store,
    monkeypatch,
):
    store = snapshot_store
    bundle = _settled_bundle()
    monitoring = SettlementMonitoring(CYCLE, lambda: bundle.retrieval_finished_at_utc)
    lifecycle = SettlementLifecycle(store)
    lifecycle.initialize()
    receipt = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    committed = lifecycle.publish(receipt.observation_id, bundle)
    verify = SnapshotStore.verify

    def corrupt_readback(current, snapshot_id):
        if snapshot_id == committed.snapshot_id:
            raise SnapshotIntegrityError("injected committed source checksum failure")
        return verify(current, snapshot_id)

    monkeypatch.setattr(SnapshotStore, "verify", corrupt_readback)

    recovered = _read(store, monitoring)
    assert recovered["state"] == "publication_unverified"
    assert recovered["recovery_status"] == "committed_snapshot_unverified"
    assert recovered["observation_publication_snapshot_id"] == committed.snapshot_id
    assert recovered["last_publication_snapshot_id"] is None
    assert recovered["last_successful_publication_at"] is None
    assert not recovered["publication_authorized"]
    service = SupervisedSettlementReplay(
        SettlementLifecycle(SnapshotStore(store.path)),
        CYCLE,
        clock=lambda: bundle.retrieval_finished_at_utc,
        cutoff=bundle.retrieval_finished_at_utc + timedelta(minutes=30),
    )
    unavailable = service.reconcile(receipt.observation_id)
    assert unavailable.reason == "committed_snapshot_unverified"
    assert unavailable.snapshot is None
    assert unavailable.receipt.published_snapshot_id == committed.snapshot_id
    with pytest.raises(CommittedPublicationUnverified) as failure:
        lifecycle.publish(receipt.observation_id, bundle)
    assert failure.value.snapshot_id == committed.snapshot_id
    assert len(store.list_snapshots()) == 2
    assert lifecycle.get(receipt.observation_id) == unavailable.receipt


@pytest.mark.parametrize(
    "newer", ["staged", "unchanged", "incomplete", "unverified", "verified"]
)
def test_monitoring_keeps_observation_and_publication_provenance(
    snapshot_store, monkeypatch, newer
):
    store = snapshot_store
    lifecycle = SettlementLifecycle(store)
    lifecycle.initialize()
    bundle = _settled_bundle()
    first = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    publication_a = lifecycle.publish(first.observation_id, bundle)
    verify = SnapshotStore.verify

    def fail_readback_for(failed_id):
        def fail_one_readback(current, snapshot_id):
            if snapshot_id == failed_id:
                raise SnapshotIntegrityError("injected checksum failure")
            return verify(current, snapshot_id)

        monkeypatch.setattr(SnapshotStore, "verify", fail_one_readback)

    if newer == "verified":
        fail_readback_for(publication_a.snapshot_id)
        first_result = _read(
            store, SettlementMonitoring(CYCLE, lambda: bundle.retrieval_finished_at_utc)
        )
        assert first_result["state"] == "publication_unverified"
        assert first_result["observation_id"] == first.observation_id
        assert first_result["last_publication_snapshot_id"] is None

    newer_bundle = _shift(bundle, 5)

    def change_waiver_order(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    if newer not in {"unchanged", "incomplete"}:
        newer_bundle = _change(newer_bundle, change_waiver_order)
    record = _record(newer_bundle, 1)
    if newer == "incomplete":
        record["sources"].pop()
    candidate = newer_bundle if newer not in {"unchanged", "incomplete"} else None
    second = lifecycle.observe(record, CYCLE, candidate=candidate)
    assert second.observation_id != first.observation_id
    if newer == "unchanged":
        assert second.status.value == "unchanged"
    publication_b = (
        lifecycle.publish(second.observation_id, newer_bundle)
        if newer in {"unverified", "verified"}
        else None
    )
    if publication_b is not None:
        assert publication_b.snapshot_id != publication_a.snapshot_id
        if newer == "unverified":
            fail_readback_for(publication_b.snapshot_id)

    result = _read(
        store,
        SettlementMonitoring(CYCLE, lambda: newer_bundle.retrieval_finished_at_utc),
    )
    assert result["observation_id"] == second.observation_id
    assert result["observation_publication_snapshot_id"] == (
        publication_b.snapshot_id if publication_b else None
    )
    if newer == "verified":
        assert result["state"] == "published"
        assert result["recovery_status"] == "publication_verified"
        assert result["failure_reason"] is None
        assert (
            result["last_verified_publication_observation_id"] == second.observation_id
        )
        assert result["last_publication_snapshot_id"] == publication_b.snapshot_id
    else:
        assert (
            result["state"]
            == {
                "staged": "candidate_validated",
                "unchanged": "awaiting_candidate",
                "incomplete": "observation_unverified",
                "unverified": "publication_unverified",
            }[newer]
        )
        assert result["unfinished"]
        assert result["recovery_status"] == (
            "committed_snapshot_unverified"
            if newer == "unverified"
            else "no_publication_to_verify"
        )
        assert (
            result["last_verified_publication_observation_id"] == first.observation_id
        )
        assert result["last_publication_snapshot_id"] == publication_a.snapshot_id
    assert not result["publication_authorized"]
