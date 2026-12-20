"""Integrated settlement-to-forecast checks using saved-shape fixtures and a stub engine."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.automatic_baseline import automatic_baseline_request
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.baseline_maintenance_intent import IntentState
from fantasy_football.app.contracts import BaselineAnalysisResult
from fantasy_football.app.http import create_app
from fantasy_football.app.local_recovery import (
    prepare_backup,
    stage_restore,
    verify_backup,
)
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    _SyntheticBatch,
)
from fantasy_football.app.settlement_replay import ReplayStage
from fantasy_football.app.shared_forecast import shared_forecast
from fantasy_football.app.supervised_forecast_maintenance import (
    SupervisedForecastMaintenance,
)
from fantasy_football.espn_adapter import EspnSourceBundle
from fantasy_football.monte_carlo import baseline_configuration_fingerprint_scope
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from fantasy_football.settlement_lifecycle import SettlementLifecycle
from fantasy_football.snapshot_store import SnapshotStore
from tests.test_background_runs import _wait
from tests.test_settlement import _record, _settled_bundle
from tests.test_settlement_lifecycle import CYCLE, _change, _shift
from tests.test_source_changes import _store


@dataclass
class Fixture:
    bundle: EspnSourceBundle
    lifecycle: SettlementLifecycle
    coordinator: BackgroundRunCoordinator
    authorization: list[str | None]
    clock: list
    entered: Event
    release: Event
    calls: list

    def supervisor(self, coordinator=None, **kwargs):
        return SupervisedForecastMaintenance(
            coordinator or self.coordinator,
            CYCLE,
            clock=lambda: self.clock[0],
            cutoff=self.bundle.retrieval_finished_at_utc + timedelta(hours=1),
            authorize=lambda: self.authorization[0],
            **kwargs,
        )

    def poll(self, supervisor, bundle=None, **kwargs):
        bundle = bundle or self.bundle
        return supervisor.poll(
            scheduled_at=bundle.retrieval_finished_at_utc,
            read_observation=lambda: (_record(bundle, CYCLE.scoring_week), bundle),
            **kwargs,
        )


@pytest.fixture
def saved(tmp_path, monkeypatch):
    base = _settled_bundle()
    bundle = _shift(base, 2)
    lifecycle = _store(tmp_path, base)
    service = ApplicationService(
        ApplicationDependencies(lifecycle.store, build_revision="supervised-fixture")
    )
    store = BackgroundRunStore(tmp_path / "runs.sqlite")
    coordinator = BackgroundRunCoordinator(service, store)
    entered, release = Event(), Event()
    calls = []

    def stub_baseline(request, **kwargs):
        calls.append((request, "stop_requested" in kwargs))
        entered.set()
        assert release.wait(5), "stub was not released"
        loaded = service._load(request.snapshot)
        prepared = service._simulation(request.simulation, loaded=loaded)
        model = service._model(request.outcome_model)
        with baseline_configuration_fingerprint_scope(loaded.snapshot, prepared, model):
            provenance = service._provenance(
                loaded, _SyntheticBatch(prepared, model, loaded), request, "stub"
            )
        return BaselineAnalysisResult(
            provenance=provenance,
            precision_config_sha256=precision_configuration_fingerprint(
                service._precision(request.precision)
            ),
            stopping_reason="path_budget_exhausted",
            league_wide_precision_reached=False,
            requested_paths=1000,
            completed_paths=1000,
            incomplete_paths=0,
            teams=(),
            incomplete_capabilities=(),
            limitations=(),
        )

    monkeypatch.setattr(service, "run_baseline", stub_baseline)
    fixture = Fixture(
        bundle,
        lifecycle,
        coordinator,
        ["fixture-grant"],
        [bundle.retrieval_finished_at_utc],
        entered,
        release,
        calls,
    )
    try:
        yield fixture
    finally:
        release.set()
        coordinator.close()


def test_disabled_and_not_due_poll_do_not_read_or_initialize(saved):
    def forbidden():
        pytest.fail("Disabled or future observation was requested")

    now = saved.clock[0]
    assert (
        saved.supervisor()
        .poll(
            scheduled_at=now,
            read_observation=forbidden,
            publish=True,
            execute=True,
        )
        .reason
        == "maintenance_disabled"
    )
    supervisor = saved.supervisor(enabled=True)
    future = supervisor.poll(
        scheduled_at=now + timedelta(minutes=1), read_observation=forbidden
    )
    assert future.settlement.stage is ReplayStage.WAITING
    with closing(saved.lifecycle.store._connect()) as connection:
        assert (
            connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='baseline_maintenance_intents_v1'"
            ).fetchone()
            is None
        )
    assert not saved.coordinator.store.list()


def test_saved_publication_admission_retention_and_duplicate_delivery(saved):
    supervisor = saved.supervisor(enabled=True)
    staged = saved.poll(supervisor)
    assert staged.settlement.stage is ReplayStage.VALIDATED
    assert staged.intent is None and not saved.coordinator.store.list()

    pending = saved.poll(supervisor, publish=True)
    assert pending.intent.state is IntentState.PENDING
    receipt = pending.settlement.receipt.observation_id
    assert (
        pending.settlement.snapshot.snapshot_id
        == pending.intent.identity.request.snapshot.snapshot_id
    )
    admitted = supervisor.resume(receipt, execute=True)
    assert admitted.reason == "maintenance_admitted", admitted
    assert saved.entered.wait(5)
    duplicate = saved.poll(supervisor, publish=True, execute=True)
    assert duplicate.intent.identity.intent_id == pending.intent.identity.intent_id
    assert duplicate.run == saved.coordinator.store.get(admitted.run.run_id)
    assert len(saved.calls) == 1 and saved.calls[0] == (
        pending.intent.identity.request,
        True,
    )
    saved.release.set()
    assert _wait(saved.coordinator.store, admitted.run.run_id).status == "completed"

    retained = supervisor.resume(receipt, execute=True)
    assert retained.forecast.run.run_id == admitted.run.run_id
    assert retained.forecast == shared_forecast(
        saved.coordinator.service,
        saved.coordinator.store,
        pending.intent.identity.request.snapshot,
    )
    assert (
        retained.forecast.result.provenance.snapshot_id
        == pending.settlement.snapshot.snapshot_id
    )
    assert not retained.forecast.result.league_wide_precision_reached
    snapshot = pending.settlement.snapshot
    prior = saved.lifecycle.store.publication_predecessor(snapshot.snapshot_id)
    app = create_app(
        saved.coordinator.service, background_coordinator=saved.coordinator
    )
    with TestClient(app) as client:
        query = {"league_id": snapshot.league_id, "season": snapshot.season}
        shared = client.get(
            f"/api/v1/snapshots/{snapshot.snapshot_id}/shared-forecast", params=query
        )
        assert shared.status_code == 200
        assert shared.headers["cache-control"] == "no-store"
        assert shared.json() == retained.forecast.model_dump(mode="json")
        result = client.get(f"/api/v1/runs/{admitted.run.run_id}/result")
        assert result.status_code == 200
        assert result.json()["run"]["run_id"] == admitted.run.run_id
        assert result.json()["result"] == retained.forecast.result.model_dump(
            mode="json"
        )
        old = client.get(
            f"/api/v1/snapshots/{prior.snapshot_id}/shared-forecast", params=query
        )
        assert old.status_code == 200 and old.json() is None
    assert len(saved.coordinator.store.list()) == 1
    assert len(saved.calls) == 1


def test_foreground_job_is_untouched_and_newer_source_supersedes_old_intent(saved):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    prior = saved.lifecycle.store.publication_predecessor(
        pending.settlement.snapshot.snapshot_id
    )
    manual = saved.coordinator.submit("baseline", automatic_baseline_request(prior))
    assert saved.entered.wait(5)
    deferred = supervisor.resume(
        pending.settlement.receipt.observation_id, execute=True
    )
    assert deferred.reason == "maintenance_yields_to_existing_work"
    assert saved.coordinator.store.get(manual.run_id).status == "running"

    def move_priority(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    later = _change(_shift(saved.bundle, 2), move_priority)
    saved.clock[0] = later.retrieval_finished_at_utc
    fresh = saved.poll(supervisor, later, publish=True, execute=True)
    assert fresh.reason == "maintenance_yields_to_existing_work"
    assert (
        supervisor.reconcile_intent(pending.intent.identity.intent_id).state
        is IntentState.SUPERSEDED
    )
    assert saved.coordinator.store.get(manual.run_id).status == "running"
    assert len(saved.calls) == 1 and saved.calls[0][1] is False

    saved.release.set()
    _wait(saved.coordinator.store, manual.run_id)
    saved.authorization[0] = None
    assert (
        supervisor.resume(fresh.settlement.receipt.observation_id, execute=True).reason
        == "maintenance_disabled"
    )
    assert (
        supervisor.reconcile_intent(fresh.intent.identity.intent_id).state
        is IntentState.WITHHELD
    )
    saved.authorization[0] = "fixture-grant"
    allowed = supervisor.resume(fresh.settlement.receipt.observation_id, execute=True)
    assert allowed.reason == "maintenance_admitted"
    assert _wait(saved.coordinator.store, allowed.run.run_id).status == "completed"


def test_restart_between_durable_admission_and_worker_start_never_duplicates(
    saved, monkeypatch
):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    receipt = pending.settlement.receipt.observation_id

    def interrupted(*args, **kwargs):
        raise SystemExit("simulated exit after durable admission")

    monkeypatch.setattr(saved.coordinator._executor, "submit", interrupted)
    with pytest.raises(SystemExit, match="simulated exit"):
        supervisor.resume(receipt, execute=True)
    store = saved.coordinator.store
    attempt = store.maintenance_attempt(pending.intent.identity.intent_id)
    assert store.get(attempt).status == "queued"
    store.release_lease()

    reopened = BackgroundRunCoordinator(
        saved.coordinator.service, BackgroundRunStore(store.path)
    )
    try:
        recovered = saved.supervisor(reopened, enabled=True).resume(
            receipt, execute=True
        )
        assert recovered.run.run_id == attempt
        assert recovered.run.status == "interrupted"
        assert recovered.reason == "process_interrupted"
        assert not saved.calls and len(reopened.store.list()) == 1
    finally:
        reopened.close()


def test_admission_marker_rolls_back_if_run_insert_fails(saved):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    receipt = pending.settlement.receipt.observation_id
    store = saved.coordinator.store
    with store._connection() as connection:
        connection.execute(
            """CREATE TRIGGER fixture_refuse_run BEFORE INSERT ON runs
               BEGIN SELECT RAISE(ABORT, 'injected storage failure'); END"""
        )
    failed = supervisor.resume(receipt, execute=True)
    assert failed.reason == "maintenance_admission_unverified"
    assert store.maintenance_attempt(pending.intent.identity.intent_id) is None
    assert not saved.calls and not store.list()
    with store._connection() as connection:
        connection.execute("DROP TRIGGER fixture_refuse_run")
    saved.release.set()
    admitted = supervisor.resume(receipt, execute=True)
    assert admitted.reason == "maintenance_admitted"
    assert _wait(store, admitted.run.run_id).status == "completed"


def test_cancelled_maintenance_run_is_not_resubmitted(saved):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    receipt = pending.settlement.receipt.observation_id
    admitted = supervisor.resume(receipt, execute=True)
    assert saved.entered.wait(5)
    saved.coordinator.cancel(admitted.run.run_id)
    saved.release.set()
    assert _wait(saved.coordinator.store, admitted.run.run_id).status == "cancelled"

    reopened = supervisor.resume(receipt, execute=True)
    assert reopened.run.status == "cancelled"
    assert reopened.run.run_id == admitted.run.run_id
    assert reopened.forecast is None
    assert len(saved.calls) == 1


def test_authorization_withdrawn_before_publication(saved, monkeypatch):
    supervisor = saved.supervisor(enabled=True)
    original = SettlementLifecycle.observe

    def observe_then_withdraw(self, *args, **kwargs):
        receipt = original(self, *args, **kwargs)
        saved.authorization[0] = None
        return receipt

    monkeypatch.setattr(SettlementLifecycle, "observe", observe_then_withdraw)
    status = saved.poll(supervisor, publish=True, execute=True)
    assert status.reason == "publication_authorization_withdrawn"
    assert status.settlement.receipt.published_snapshot_id is None
    assert status.intent is None and not saved.calls


def _stage_newer_publication(saved):
    def move_priority(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    bundle = _change(_shift(saved.bundle, 2), move_priority)
    saved.clock[0] = bundle.retrieval_finished_at_utc
    receipt = saved.lifecycle.observe(
        _record(bundle, CYCLE.scoring_week), CYCLE, candidate=bundle
    )
    return receipt.observation_id, bundle


def test_new_publication_before_fence_prevents_stale_admission(saved, monkeypatch):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    old_intent = pending.intent.identity.intent_id
    new_receipt, bundle = _stage_newer_publication(saved)
    admit = supervisor._admit

    def publish_after_preassessment(settled, intent, authorization):
        assert intent.state is IntentState.PENDING
        saved.lifecycle.publish(new_receipt, bundle)
        return admit(settled, intent, authorization)

    with monkeypatch.context() as patch:
        patch.setattr(supervisor, "_admit", publish_after_preassessment)
        stale = supervisor.resume(
            pending.settlement.receipt.observation_id, execute=True
        )

    assert stale.reason == "source_changed_before_admission"
    assert saved.coordinator.store.maintenance_attempt(old_intent) is None
    assert not saved.coordinator.store.list() and not saved.calls
    saved.release.set()
    current = supervisor.resume(new_receipt, execute=True)
    assert current.reason == "maintenance_admitted"
    assert _wait(saved.coordinator.store, current.run.run_id).status == "completed"
    assert saved.calls == [(current.intent.identity.request, True)]
    assert supervisor.reconcile_intent(old_intent).state is IntentState.SUPERSEDED


def test_concurrent_publication_cannot_overtake_durable_insert(saved, monkeypatch):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    old_intent = pending.intent.identity
    new_receipt, bundle = _stage_newer_publication(saved)
    store = saved.coordinator.store
    enqueue = saved.coordinator._enqueue_locked
    connect = type(saved.lifecycle.store)._connect

    def connect_without_wait(self, **kwargs):
        connection = connect(self, **kwargs)
        connection.execute("PRAGMA busy_timeout = 0")
        return connection

    with ThreadPoolExecutor(max_workers=1) as publisher:

        def enqueue_while_publisher_contends(*args, **kwargs):
            assert store.maintenance_attempt(old_intent.intent_id) is None
            future = publisher.submit(saved.lifecycle.publish, new_receipt, bundle)
            with pytest.raises(sqlite3.OperationalError, match="database is locked"):
                future.result(timeout=5)
            assert saved.lifecycle.get(new_receipt).published_snapshot_id is None
            assert (
                saved.lifecycle.store.newest_metadata(
                    CYCLE.league_id, CYCLE.season
                ).snapshot_id
                == old_intent.request.snapshot.snapshot_id
            )
            return enqueue(*args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(type(saved.lifecycle.store), "_connect", connect_without_wait)
            patch.setattr(
                saved.coordinator, "_enqueue_locked", enqueue_while_publisher_contends
            )
            first = supervisor.resume(
                pending.settlement.receipt.observation_id, execute=True
            )
        assert first.reason == "maintenance_admitted"
        assert store.maintenance_attempt(old_intent.intent_id) == first.run.run_id
        published = publisher.submit(
            saved.lifecycle.publish, new_receipt, bundle
        ).result(timeout=5)

    assert published.snapshot_id != first.run.snapshot_id
    saved.release.set()
    assert _wait(store, first.run.run_id).status == "completed"
    current = supervisor.resume(new_receipt)
    assert current.intent.state is IntentState.PENDING
    assert (
        supervisor.reconcile_intent(old_intent.intent_id).state
        is IntentState.SUPERSEDED
    )
    supervisor.resume(pending.settlement.receipt.observation_id, execute=True)
    assert len(store.list()) == 1 and saved.calls == [(old_intent.request, True)]


@pytest.mark.parametrize("replacement", [None, "replacement-fixture-grant"])
def test_authorization_changes_at_final_admission_check(
    saved, monkeypatch, replacement
):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    store = saved.coordinator.store
    active_ids = store.active_ids

    def inspect_then_change_authorization():
        active = active_ids()
        saved.authorization[0] = replacement
        return active

    monkeypatch.setattr(store, "active_ids", inspect_then_change_authorization)
    status = supervisor.resume(pending.settlement.receipt.observation_id, execute=True)
    assert status.reason == "maintenance_authorization_changed"
    assert status.run is None and not store.list() and not saved.calls
    assert store.maintenance_attempt(pending.intent.identity.intent_id) is None


def test_executor_rejection_reports_original_failed_attempt_without_retry(
    saved, monkeypatch
):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    receipt = pending.settlement.receipt.observation_id
    store = saved.coordinator.store
    key = pending.intent.identity.intent_id
    rejected = []

    def reject(_execute, run_id, *_args):
        assert store.maintenance_attempt(key) == run_id
        assert store.get(run_id).status == "queued"
        rejected.append(run_id)
        raise RuntimeError("synthetic executor rejection")

    monkeypatch.setattr(saved.coordinator._executor, "submit", reject)
    failed = supervisor.resume(receipt, execute=True)
    assert failed.reason == "background_submission_failed"
    assert failed.run.run_id == rejected[0]
    assert failed.run.status == "failed"
    assert failed.run.stop_reason == "executor_submission_failed"
    assert failed.forecast is None and not saved.calls

    repeated = supervisor.resume(receipt, execute=True)
    assert repeated.run == failed.run
    assert store.maintenance_attempt(key) == failed.run.run_id
    assert rejected == [failed.run.run_id] and len(store.list()) == 1


def test_recovery_round_trip_preserves_exact_publication_and_retained_run(
    saved, tmp_path
):
    supervisor = saved.supervisor(enabled=True)
    saved.release.set()
    pending = saved.poll(supervisor, publish=True)
    receipt = pending.settlement.receipt.observation_id
    admitted = supervisor.resume(receipt, execute=True)

    run_store = saved.coordinator.store
    run_id = admitted.run.run_id
    assert _wait(run_store, run_id).status == "completed"
    original = run_store.result(run_id)
    saved.coordinator.close()

    snapshot = pending.settlement.snapshot
    original_source = saved.lifecycle.store.path
    backup = tmp_path / "backup"
    stage = tmp_path / "staged"
    prepare_backup(original_source, Path(run_store.path), backup)
    sealed = verify_backup(backup)
    stage_restore(backup, stage)
    assert verify_backup(stage) == sealed
    assert (
        SnapshotStore(stage / "fantasy_football.sqlite3").verify(snapshot.snapshot_id)
        == snapshot
    )
    restored = BackgroundRunStore(stage / "fantasy_football.runs.sqlite3")
    try:
        assert restored.result(run_id) == original
        assert restored.maintenance_attempt(pending.intent.identity.intent_id) == run_id
    finally:
        restored.release_lease()
    assert verify_backup(backup) == sealed
    assert saved.lifecycle.get(receipt).published_snapshot_id == snapshot.snapshot_id


def test_backup_refuses_application_lease_before_creating_destination(saved, tmp_path):
    dest = tmp_path / "backup"
    with pytest.raises(ValueError, match="lease or unfinished work"):
        prepare_backup(
            saved.lifecycle.store.path, Path(saved.coordinator.store.path), dest
        )
    assert not dest.exists()


def test_restore_refuses_changed_backup_and_existing_destination(saved, tmp_path):
    saved.coordinator.close()
    backup = tmp_path / "backup"
    dest = tmp_path / "restore"
    prepare_backup(
        saved.lifecycle.store.path, Path(saved.coordinator.store.path), backup
    )
    dest.mkdir()
    with pytest.raises(FileExistsError):
        stage_restore(backup, dest)
    assert list(dest.iterdir()) == []

    with (
        closing(sqlite3.connect(backup / "fantasy_football.sqlite3")) as connection,
        connection,
    ):
        connection.execute("CREATE TABLE drift (id INTEGER)")
    with pytest.raises(ValueError, match="does not match the recovery manifest"):
        stage_restore(backup, tmp_path / "untrusted")
    assert not (tmp_path / "untrusted").exists()


def test_recovery_refuses_unrelated_snapshot_and_run_stores(saved, tmp_path):
    supervisor = saved.supervisor(enabled=True)
    pending = saved.poll(supervisor, publish=True)
    saved.release.set()
    outcome = supervisor.resume(pending.settlement.receipt.observation_id, execute=True)
    store = saved.coordinator.store
    assert _wait(store, outcome.run.run_id).status == "completed"
    saved.coordinator.close()
    unrelated = _store(tmp_path / "unrelated", _settled_bundle())
    dest = tmp_path / "backup"
    with pytest.raises(ValueError, match="outside the supplied pair"):
        prepare_backup(unrelated.store.path, Path(store.path), dest)
    assert not dest.exists()
