"""Supervised offline service replay and real process-stop coverage."""

import gzip
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from fantasy_football.app.settlement_replay import (
    ReplayStage,
    SupervisedSettlementReplay,
)
from fantasy_football.espn_adapter import translate_bundle
from fantasy_football.settlement import SettlementCycle, SettlementStatus
from fantasy_football.settlement_lifecycle import SettlementLifecycle
from fantasy_football.snapshot_store import SnapshotStore, SnapshotStoreError
from tests.test_settlement import _candidate, _record, _settled_bundle
from tests.test_settlement_lifecycle import CYCLE, _change, _shift


def _service(store, now, cycle=CYCLE, *, cutoff=None):
    return SupervisedSettlementReplay(
        SettlementLifecycle(store),
        cycle,
        clock=lambda: now,
        cutoff=cutoff or now + timedelta(hours=1),
    )


def _early(bundle):
    early = _shift(_change(bundle, lambda raw: raw.update(scoringPeriodId=1)), -5)
    record = _record(early, 1)
    record.update(current_scoring_week_at_start=1, current_scoring_week_at_finish=1)
    return early, record


def _store(path):
    store = SnapshotStore(path)
    store.initialize()
    store.publish(translate_bundle(_candidate()))
    return store


def test_supervised_eligibility_wait_and_cutoff(tmp_path):
    store = _store(tmp_path / "snapshots.sqlite")
    bundle = _settled_bundle()
    early, record = _early(bundle)
    current = store.newest_metadata(77, 2026)
    start = early.retrieval_started_at_utc
    cutoff = bundle.retrieval_finished_at_utc + timedelta(minutes=10)
    service = _service(store, start, cutoff=cutoff)
    waiting = service.step(record, scheduled_at=start)
    assert (waiting.stage, waiting.retry_at, waiting.receipt) == (
        ReplayStage.WAITING,
        early.retrieval_finished_at_utc,
        None,
    )
    result = _service(store, early.retrieval_finished_at_utc, cutoff=cutoff).step(
        record, scheduled_at=start
    )
    assert result.receipt.status is SettlementStatus.UNSETTLED
    assert store.newest_metadata(77, 2026) == current
    closed = _service(store, cutoff, cutoff=cutoff).step(record, scheduled_at=start)
    assert (closed.stage, closed.retry_at) == (ReplayStage.CLOSED, None)
    assert store.newest_metadata(77, 2026) == current


def test_cutoff_reached_during_validation_leaves_candidate_staged(tmp_path):
    store = _store(tmp_path / "snapshots.sqlite")
    bundle = _settled_bundle()
    now = bundle.retrieval_finished_at_utc
    cutoff = now + timedelta(seconds=1)
    times = iter((now, cutoff))
    service = SupervisedSettlementReplay(
        SettlementLifecycle(store), CYCLE, clock=lambda: next(times), cutoff=cutoff
    )
    result = service.step(
        _record(bundle, 1), scheduled_at=now, candidate=bundle, publish=True
    )
    assert result.stage is ReplayStage.CLOSED
    assert result.receipt.status is SettlementStatus.ELIGIBLE
    assert result.receipt.published_snapshot_id is None
    assert len(store.list_snapshots()) == 1


def test_private_capture_service_replay(tmp_path):
    source_dir = os.environ.get("FANTASYOS_R1_REPLAY")
    if not source_dir:
        pytest.skip("Optional authorized private Week 14 captures")
    paths = sorted(Path(source_dir).glob("capture-*.partial.json.gz"))
    assert len(paths) == 3
    digests = [sha256(path.read_bytes()).digest() for path in paths]
    records = sorted(
        (json.loads(gzip.decompress(path.read_bytes())) for path in paths),
        key=lambda row: row["retrieval_started_at_utc"],
    )
    cycle = SettlementCycle(records[0]["league_id"], 2026, 14)
    store = _store(tmp_path / "private-replay.sqlite")
    previous = store.list_snapshots()
    for record, expected in zip(
        records, ("unsettled", "unsettled", "reconciled_rollover"), strict=True
    ):
        scheduled = datetime.fromisoformat(record["retrieval_started_at_utc"])
        finished = datetime.fromisoformat(record["retrieval_finished_at_utc"])
        wait = _service(store, scheduled, cycle).step(record, scheduled_at=scheduled)
        assert wait.stage is ReplayStage.WAITING
        service = _service(SnapshotStore(store.path), finished, cycle)
        result = service.step(record, scheduled_at=scheduled, publish=True)
        assert result.stage is ReplayStage.CLASSIFIED
        assert result.receipt.status == expected
        assert result.receipt.candidate_sha256 is None
        assert (
            service.reconcile(result.receipt.observation_id).receipt == result.receipt
        )
    assert store.list_snapshots() == previous
    assert [sha256(path.read_bytes()).digest() for path in paths] == digests


def test_service_failures_are_bounded_and_scoped(tmp_path, monkeypatch):
    store = _store(tmp_path / "snapshots.sqlite")
    bundle = _settled_bundle()
    now = bundle.retrieval_finished_at_utc
    service = _service(store, now)
    record = _record(bundle, 1)
    staged = service.step(record, scheduled_at=now, candidate=bundle)
    assert staged.stage is ReplayStage.VALIDATED
    assert (
        _service(store, now, SettlementCycle(77, 2026, 2))
        .reconcile(staged.receipt.observation_id)
        .reason
        == "receipt_unavailable"
    )
    with monkeypatch.context() as patch:

        def unavailable(*args):
            raise SnapshotStoreError("unavailable")

        patch.setattr(store, "_insert_prepared", unavailable)
        failed = service.step(record, scheduled_at=now, candidate=bundle, publish=True)
        assert (failed.stage, failed.reason) == (
            ReplayStage.FAILED,
            "publication_failed",
        )
        assert failed.receipt.published_snapshot_id is None
    assert len(store.list_snapshots()) == 1
    # A manual publication changes the head while the service is stopped.
    store.publish(translate_bundle(_candidate()))
    stale = _service(store, now).step(
        record, scheduled_at=now, candidate=bundle, publish=True
    )
    assert (stale.stage, stale.reason) == (ReplayStage.FAILED, "snapshot_head_changed")
    assert len(store.list_snapshots()) == 2


def _worker(path, operation, receipt_id=None):
    """Test-only subprocess runner. Exit markers identify injected process boundaries."""
    store = SnapshotStore(path)
    bundle = _settled_bundle()
    early, early_record = _early(bundle)
    now = bundle.retrieval_finished_at_utc
    service = _service(store, now)
    record, candidate = _record(bundle, 1), None
    if operation == "before":
        os._exit(41)
    if operation in {"early", "duplicate"}:
        record = early_record
    if operation == "wait":
        service = _service(store, early.retrieval_finished_at_utc)
    if operation == "incomplete":
        candidate = _shift(bundle, 5)
        candidate = _change(candidate, lambda raw: raw["teams"][0].update(waiverRank=9))
        now = candidate.retrieval_finished_at_utc
        service = _service(store, now)
    if operation in {"stage", "lose_ack"}:
        candidate = bundle
    if operation == "lose_ack":
        store.verify = lambda _: os._exit(42)
    if operation == "lose_reconcile":
        store.verify = lambda _: os._exit(43)
    if operation == "update":

        def change(raw):
            raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

        candidate = _change(_shift(bundle, 10), change)
        now = candidate.retrieval_finished_at_utc
        service = _service(store, now)
        record = _record(candidate, 1)
    if operation in {"lose_reconcile", "reconcile"}:
        result = service.reconcile(receipt_id)
    else:
        result = service.step(
            record,
            scheduled_at=now,
            candidate=candidate,
            publish=operation in {"incomplete", "lose_ack", "update"},
        )
    print(
        json.dumps(
            {
                "stage": result.stage,
                "reason": result.reason,
                "status": result.receipt.status if result.receipt else None,
                "id": result.receipt.observation_id if result.receipt else None,
                "snapshot": result.snapshot.snapshot_id if result.snapshot else None,
            }
        ),
        flush=True,
    )


def test_process_exit_and_restart_at_service_boundaries(tmp_path):
    store = _store(tmp_path / "snapshots.sqlite")
    original = store.newest_metadata(77, 2026)

    def run(operation, *, exit_code=0, receipt_id=None):
        args = [
            sys.executable,
            "-m",
            "tests.test_settlement_replay",
            str(store.path),
            operation,
        ]
        if receipt_id is not None:
            args.append(str(receipt_id))
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=20, check=False
        )
        assert result.returncode == exit_code, result.stderr
        return json.loads(result.stdout) if exit_code == 0 else None

    run("before", exit_code=41)
    assert run("early")["status"] == "unsettled"
    assert run("duplicate")["status"] == "duplicate"
    assert run("wait")["stage"] == "waiting"
    assert run("rollover")["status"] == "reconciled_rollover"
    assert run("incomplete")["status"] == "incomplete"
    staged = run("stage")
    assert staged["stage"] == "candidate_validated"
    assert store.newest_metadata(77, 2026) == original
    run("lose_ack", exit_code=42)
    run("lose_reconcile", exit_code=43, receipt_id=staged["id"])
    recovered = run("reconcile", receipt_id=staged["id"])
    assert recovered["stage"] == "publication_verified"
    assert run("stage")["snapshot"] == recovered["snapshot"]
    assert len(store.list_snapshots()) == 2
    assert run("update")["snapshot"] != recovered["snapshot"]
    assert len(store.list_snapshots()) == 3
    store.require_database_integrity()


if __name__ == "__main__":
    _worker(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) == 4 else None)
