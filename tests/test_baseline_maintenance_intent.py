"""Offline durability checks against disposable snapshot and run stores."""

import sqlite3
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from fantasy_football.app.automatic_baseline import automatic_baseline_request
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.baseline_maintenance_intent import (
    BaselineMaintenanceIntents,
    IntentState,
    MaintenanceIntentError,
)
from fantasy_football.app.contracts import (
    BaselineAnalysisRequest,
    BaselineAnalysisResult,
)
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    _SyntheticBatch,
)
from fantasy_football.espn_adapter import EspnSourceBundle
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from fantasy_football.settlement_lifecycle import SettlementLifecycle
from tests.test_settlement import _settled_bundle
from tests.test_settlement_lifecycle import _change, _shift
from tests.test_source_changes import _publish, _store

GRANT = "operator-grant-1"


@dataclass
class Harness:
    bundle: EspnSourceBundle
    lifecycle: SettlementLifecycle
    coordinator: BackgroundRunCoordinator
    journal: BaselineMaintenanceIntents
    receipt: int
    request: BaselineAnalysisRequest

    def observe(self):
        return self.journal.observe(self.receipt, self.request, authorization_id=GRANT)

    def reconcile(self, intent, authorization_id=GRANT):
        return self.journal.reconcile(
            intent.identity.intent_id, authorization_id=authorization_id
        )

    def connect(self):
        return closing(self.lifecycle.store._connect())


@pytest.fixture
def harness(tmp_path, monkeypatch):
    base = _settled_bundle()
    lifecycle = _store(tmp_path, base)
    bundle = _shift(base, 2)
    receipt = _publish(lifecycle, bundle)
    service = ApplicationService(
        ApplicationDependencies(lifecycle.store, build_revision="r6b-fixture")
    )
    runs = BackgroundRunStore(tmp_path / "runs.sqlite")
    coordinator = BackgroundRunCoordinator(service, runs)
    journal = BaselineMaintenanceIntents(coordinator, enabled=True)
    request = automatic_baseline_request(lifecycle.store.newest_metadata(77, 2026))

    def forbidden(*args, **kwargs):
        pytest.fail(
            "Intent bookkeeping attempted analytical execution, admission or cancellation."
        )

    monkeypatch.setattr(service, "run_baseline", forbidden)
    for name in ("submit", "ensure_baseline", "_submit", "_execute", "cancel"):
        monkeypatch.setattr(BackgroundRunCoordinator, name, forbidden)
    try:
        yield Harness(bundle, lifecycle, coordinator, journal, receipt, request)
    finally:
        coordinator._futures.clear()
        # Only fixture records are present. Releasing the lease permits restart tests.
        coordinator._executor.shutdown(wait=True)
        runs.release_lease()


def test_default_off_and_exact_repeated_observations(harness):
    disabled = BaselineMaintenanceIntents(harness.coordinator)
    with pytest.raises(MaintenanceIntentError, match="intent_bookkeeping_disabled"):
        disabled.initialize()
    with pytest.raises(MaintenanceIntentError, match="intent_bookkeeping_disabled"):
        disabled.observe(harness.receipt, harness.request, authorization_id=GRANT)
    with harness.connect() as connection:
        assert (
            connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='baseline_maintenance_intents_v1'"
            ).fetchone()
            is None
        )

    harness.journal.initialize()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = tuple(pool.map(lambda _: harness.observe(), range(2)))
    assert first == second == harness.observe()
    assert first.identity.request.model_dump_json() == harness.request.model_dump_json()
    assert first.identity.observation_id == harness.receipt
    assert first.state is IntentState.PENDING
    with harness.connect() as connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM baseline_maintenance_intents_v1"
            ).fetchone()[0]
            == 1
        )
    assert harness.reconcile(first).reason == "no_equivalent_run"
    assert not harness.coordinator.store.list()


def test_restart_reopens_without_promoting_exact_active_manual_job(harness):
    harness.journal.initialize()
    intent = harness.observe()
    coordinator = harness.coordinator
    store = coordinator.store
    request = harness.request
    store.create(
        "manual",
        "baseline",
        request.model_dump_json(),
        request.snapshot.snapshot_id,
        coordinator.service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )
    future = Future()
    coordinator._futures["manual"] = future
    before = store.get("manual")
    queued = harness.reconcile(intent)
    assert (queued.state, queued.reason, queued.observed_run_id) == (
        IntentState.RECONCILED,
        "exact_queued_run",
        "manual",
    )
    assert store.get("manual") == before
    assert store.transition_running("manual")
    running = store.get("manual")
    assert harness.reconcile(intent).reason == "exact_active_run"
    assert store.get("manual") == running and not future.done()
    store.release_lease()

    reopened_store = BackgroundRunStore(store.path)
    reopened = BackgroundRunCoordinator(coordinator.service, reopened_store)
    try:
        journal = BaselineMaintenanceIntents(reopened, enabled=True)
        assert journal.get(intent.identity.intent_id).observed_run_id == "manual"
        assert reopened_store.get("manual").status == "interrupted"
        rescanned = journal.reconcile(intent.identity.intent_id, authorization_id=GRANT)
        assert (
            rescanned.state is IntentState.PENDING and rescanned.observed_run_id is None
        )
        assert len(reopened_store.list()) == 1
        with harness.connect() as connection:
            assert (
                connection.execute(
                    "SELECT count(*) FROM baseline_maintenance_intents_v1"
                ).fetchone()[0]
                == 1
            )
    finally:
        reopened.close()


def test_completed_match_reopens_original_retained_result(harness):
    harness.journal.initialize()
    intent = harness.observe()
    service = harness.coordinator.service
    store = harness.coordinator.store
    request = harness.request
    loaded = service._load(request.snapshot)
    simulation = service._simulation(request.simulation, loaded=loaded)
    result = BaselineAnalysisResult(
        provenance=service._provenance(
            loaded,
            _SyntheticBatch(simulation, service._model(request.outcome_model), loaded),
            request,
            "synthetic",
        ),
        precision_config_sha256=precision_configuration_fingerprint(
            service._precision(request.precision)
        ),
        stopping_reason="precision_reached",
        league_wide_precision_reached=True,
        requested_paths=1000,
        completed_paths=1000,
        incomplete_paths=0,
        teams=(),
        incomplete_capabilities=(),
        limitations=(),
    )
    store.create(
        "retained",
        "baseline",
        request.model_dump_json(),
        request.snapshot.snapshot_id,
        service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )
    assert store.transition_running("retained")
    assert store.finish("retained", "completed", result_json=result.model_dump_json())
    before = store.result("retained")
    decision = harness.reconcile(intent)
    assert (decision.state, decision.reason, decision.observed_run_id) == (
        IntentState.RECONCILED,
        "exact_precision_satisfied_result",
        "retained",
    )
    assert store.result("retained") == before


def test_disable_withdraw_and_supersede(harness):
    harness.journal.initialize()
    intent = harness.observe()
    disabled = harness.reconcile(intent, None)
    assert disabled.state is IntentState.WITHHELD
    assert disabled.reason == "maintenance_authorization_disabled"
    assert harness.reconcile(intent).state is IntentState.PENDING
    withdrawn = harness.reconcile(intent, "new-grant")
    assert withdrawn.reason == "maintenance_authorization_withdrawn"
    assert harness.reconcile(intent) == withdrawn

    second = harness.journal.observe(
        harness.receipt, harness.request, authorization_id="new-grant"
    )

    def change_waiver_order(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    _publish(harness.lifecycle, _change(_shift(harness.bundle, 2), change_waiver_order))
    outcome = harness.reconcile(second, "new-grant")
    assert outcome.state is IntentState.SUPERSEDED
    assert outcome.reason == "newer_verified_publication"
    assert outcome.observed_run_id is None
    assert harness.reconcile(second, "new-grant") == outcome
    with pytest.raises(
        MaintenanceIntentError, match="source_is_not_latest_publication"
    ):
        harness.observe()
    assert not harness.coordinator.store.list()


def test_missing_and_corrupt_evidence_fails_closed(harness):
    harness.journal.initialize()
    with pytest.raises(MaintenanceIntentError, match="intent_missing"):
        harness.journal.reconcile("nonexistent", authorization_id=GRANT)
    with pytest.raises(MaintenanceIntentError, match="publication_receipt_unverified"):
        harness.journal.observe(99999, harness.request, authorization_id=GRANT)
    altered = harness.request.model_copy(
        update={
            "simulation": harness.request.simulation.model_copy(
                update={"master_seed": 1}
            )
        }
    )
    with pytest.raises(
        MaintenanceIntentError, match="request_outside_automatic_baseline_policy"
    ):
        harness.journal.observe(harness.receipt, altered, authorization_id=GRANT)
    intent = harness.observe()
    with harness.connect() as connection, connection:
        connection.execute(
            "UPDATE settlement_observations_v1 SET payloads_sha256=? WHERE observation_id=?",
            ("0" * 64, harness.receipt),
        )
    assert harness.reconcile(intent).reason == "publication_receipt_unverified"
    with harness.connect() as connection, connection:
        connection.execute(
            "UPDATE baseline_maintenance_intents_v1 SET identity_json=replace(identity_json, ?, ?)",
            (GRANT, "replacement-grant"),
        )
    with pytest.raises(MaintenanceIntentError, match="intent_evidence_invalid"):
        harness.reconcile(intent)
    assert not harness.coordinator.store.list()


def test_sqlite_write_failure_rolls_back_and_replay_is_idempotent(harness):
    harness.journal.initialize()
    with harness.connect() as connection, connection:
        connection.execute(
            """CREATE TRIGGER fail_insert AFTER INSERT ON baseline_maintenance_intents_v1
               BEGIN SELECT RAISE(ABORT, 'fixture insertion failure'); END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="fixture insertion failure"):
        harness.observe()
    with harness.connect() as connection, connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM baseline_maintenance_intents_v1"
            ).fetchone()[0]
            == 0
        )
        connection.execute("DROP TRIGGER fail_insert")
    intent = harness.observe()
    with harness.connect() as connection, connection:
        connection.execute(
            """CREATE TRIGGER fail_update AFTER UPDATE ON baseline_maintenance_intents_v1
               BEGIN SELECT RAISE(ABORT, 'fixture update failure'); END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="fixture update failure"):
        harness.reconcile(intent, None)
    assert harness.journal.get(intent.identity.intent_id) == intent == harness.observe()


def test_equivalent_receipt_alias_does_not_create_a_second_intent(harness):
    harness.journal.initialize()
    intent = harness.observe()
    alias = _publish(harness.lifecycle, _shift(harness.bundle, 2))
    alias_receipt = harness.lifecycle.get(alias)
    assert alias != harness.receipt
    assert alias_receipt.published_snapshot_id == harness.request.snapshot.snapshot_id
    repeated = harness.journal.observe(alias, harness.request, authorization_id=GRANT)
    assert repeated == intent
    with harness.connect() as connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM baseline_maintenance_intents_v1"
            ).fetchone()[0]
            == 1
        )


@pytest.mark.parametrize(
    "conflict",
    [
        "previous_snapshot_id=NULL",
        "payloads_sha256=printf('%064d', 0)",
        "candidate_key=printf('%064d', 0)",
        "scoring_week=scoring_week+1",
        "observed_week=observed_week+1",
    ],
)
def test_conflicting_receipt_alias_cannot_create_or_reopen_intent(harness, conflict):
    harness.journal.initialize()
    alias = _publish(harness.lifecycle, _shift(harness.bundle, 2))
    canonical = harness.lifecycle.get(harness.receipt)
    duplicate = harness.lifecycle.get(alias)
    assert canonical.previous_snapshot_id
    assert duplicate.previous_snapshot_id == canonical.published_snapshot_id
    assert duplicate.published_snapshot_id == canonical.published_snapshot_id
    with harness.connect() as connection, connection:
        connection.execute(
            f"UPDATE settlement_observations_v1 SET {conflict} WHERE observation_id=?",
            (alias,),
        )

    def observe_alias():
        return harness.journal.observe(alias, harness.request, authorization_id=GRANT)

    with pytest.raises(
        MaintenanceIntentError, match="publication_receipt_alias_conflict"
    ):
        observe_alias()
    with harness.connect() as connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM baseline_maintenance_intents_v1"
            ).fetchone()[0]
            == 0
        )

    original = harness.observe()
    with pytest.raises(
        MaintenanceIntentError, match="publication_receipt_alias_conflict"
    ):
        observe_alias()
    assert harness.journal.get(original.identity.intent_id) == original


def test_source_change_during_reconciliation_withholds_stale_disposition(
    harness, monkeypatch
):
    from fantasy_football.app import baseline_maintenance_intent as module

    harness.journal.initialize()
    intent = harness.observe()
    assess = module.assess_automatic_baseline

    def advance_head(*args, **kwargs):
        verdict = assess(*args, **kwargs)

        def swap_waiver_order(raw):
            raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

        _publish(
            harness.lifecycle, _change(_shift(harness.bundle, 2), swap_waiver_order)
        )
        return verdict

    monkeypatch.setattr(module, "assess_automatic_baseline", advance_head)
    interrupted = harness.reconcile(intent)
    assert (interrupted.state, interrupted.reason, interrupted.observed_run_id) == (
        IntentState.WITHHELD,
        "source_changed_during_reconciliation",
        None,
    )
    assert harness.reconcile(intent).state is IntentState.SUPERSEDED
    assert not harness.coordinator.store.list()
