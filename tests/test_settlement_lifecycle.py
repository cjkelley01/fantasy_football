"""Offline restart and fault checks for settlement publication."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from threading import Barrier

import pytest

from fantasy_football.espn_adapter import _raw_json_bytes, translate_bundle
from fantasy_football.settlement import SettlementCycle, SettlementStatus
from fantasy_football.settlement_lifecycle import (
    CommittedPublicationUnverified,
    SettlementLifecycle,
)
from fantasy_football.snapshot_store import SnapshotStore, SnapshotStoreError
from tests.test_settlement import _candidate, _record, _settled_bundle

CYCLE = SettlementCycle(77, 2026, 1)


@pytest.fixture
def lifecycle(tmp_path):
    path = tmp_path / "snapshots.sqlite"
    store = SnapshotStore(path)
    store.initialize()
    store.publish(translate_bundle(_candidate()))
    lifecycle = SettlementLifecycle(store)
    lifecycle.initialize()
    return lifecycle


def _restart(lifecycle):
    reopened = SettlementLifecycle(SnapshotStore(lifecycle.store.path))
    reopened.initialize()
    reopened.store.require_database_integrity()
    return reopened


def _shift(bundle, minutes):
    offset = timedelta(minutes=minutes)

    def shift(source):
        return replace(source, retrieved_at_utc=source.retrieved_at_utc + offset)

    return replace(
        bundle,
        retrieval_started_at_utc=bundle.retrieval_started_at_utc + offset,
        retrieval_finished_at_utc=bundle.retrieval_finished_at_utc + offset,
        league_initial=shift(bundle.league_initial),
        league_reconciliation=shift(bundle.league_reconciliation),
        pro_schedule=shift(bundle.pro_schedule),
        nfl_scoreboard=shift(bundle.nfl_scoreboard),
        current_player_pages=tuple(
            replace(page, response=shift(page.response))
            for page in bundle.current_player_pages
        ),
        future_player_pages=tuple(
            replace(page, response=shift(page.response))
            for page in bundle.future_player_pages
        ),
    )


def _change(bundle, edit):
    def change(source):
        raw = deepcopy(source.payload)
        edit(raw)
        return replace(
            source, payload=raw, payload_sha256=sha256(_raw_json_bytes(raw)).hexdigest()
        )

    return replace(
        bundle,
        league_initial=change(bundle.league_initial),
        league_reconciliation=change(bundle.league_reconciliation),
    )


def test_restarts_and_candidate_upgrade(lifecycle, monkeypatch):
    bundle = _settled_bundle()
    prior_snapshot = lifecycle.store.newest_metadata(77, 2026)
    record = _record(bundle, 1)

    def interrupted(*args, **kwargs):
        raise InterruptedError("before classification completed")

    with monkeypatch.context() as patch:
        patch.setattr(
            "fantasy_football.settlement_lifecycle.classify_settlement", interrupted
        )
        with pytest.raises(InterruptedError):
            lifecycle.observe(record, CYCLE)
    lifecycle = _restart(lifecycle)

    early = _record(
        _shift(_change(bundle, lambda raw: raw.update(scoringPeriodId=1)), -5), 1
    )
    early.update(current_scoring_week_at_start=1, current_scoring_week_at_finish=1)
    first = lifecycle.observe(early, CYCLE)
    assert first.status is SettlementStatus.UNSETTLED
    lifecycle = _restart(lifecycle)
    assert lifecycle.observe(early, CYCLE).status is SettlementStatus.DUPLICATE
    settled = lifecycle.observe(record, CYCLE)
    assert settled.status is SettlementStatus.RECONCILED
    lifecycle = _restart(lifecycle)
    assert lifecycle.observe(early, CYCLE).status is SettlementStatus.OUT_OF_ORDER
    missing = _record(_shift(bundle, 5), 1)
    missing["sources"].pop()
    assert lifecycle.observe(missing, CYCLE).status is SettlementStatus.INCOMPLETE
    contradictory = _record(
        _change(
            _shift(bundle, 5), lambda raw: raw["schedule"][0].update(winner="AWAY")
        ),
        1,
    )
    assert (
        lifecycle.observe(contradictory, CYCLE).status is SettlementStatus.CONTRADICTORY
    )
    eligible = lifecycle.observe(record, CYCLE, candidate=bundle)
    assert eligible.status is SettlementStatus.ELIGIBLE
    assert eligible.previous_snapshot_id == prior_snapshot.snapshot_id
    lifecycle = _restart(lifecycle)
    assert lifecycle.get(eligible.observation_id) == eligible
    assert lifecycle.store.newest_metadata(77, 2026) == prior_snapshot
    published = lifecycle.publish(eligible.observation_id, bundle)
    lifecycle = _restart(lifecycle)
    assert (
        lifecycle.get(eligible.observation_id).published_snapshot_id
        == published.snapshot_id
    )
    assert lifecycle.publish(eligible.observation_id, bundle) == published
    assert (
        lifecycle.observe(record, CYCLE, candidate=bundle).observation_id
        == eligible.observation_id
    )
    assert len(lifecycle.store.list_snapshots()) == 2


def test_publication_rollback_and_lost_postcommit_ack(lifecycle, monkeypatch):
    bundle = _settled_bundle()
    eligible = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    original_insert = lifecycle.store._insert_prepared

    def interrupted(connection, prepared):
        original_insert(connection, prepared)
        raise InterruptedError("after snapshot rows but before receipt/commit")

    with monkeypatch.context() as patch:
        patch.setattr(lifecycle.store, "_insert_prepared", interrupted)
        with pytest.raises(InterruptedError):
            lifecycle.publish(eligible.observation_id, bundle)
    lifecycle = _restart(lifecycle)
    assert len(lifecycle.store.list_snapshots()) == 1
    assert lifecycle.get(eligible.observation_id).published_snapshot_id is None

    def lost_ack(snapshot_id):
        raise InterruptedError(
            "after atomic commit but before readback acknowledgement"
        )

    with monkeypatch.context() as patch:
        patch.setattr(lifecycle.store, "verify", lost_ack)
        with pytest.raises(CommittedPublicationUnverified) as failure:
            lifecycle.publish(eligible.observation_id, bundle)
    lifecycle = _restart(lifecycle)
    receipt = lifecycle.get(eligible.observation_id)
    assert failure.value.observation_id == receipt.observation_id
    assert failure.value.snapshot_id == receipt.published_snapshot_id
    assert isinstance(failure.value.__cause__, InterruptedError)
    assert (
        lifecycle.publish(eligible.observation_id, bundle).snapshot_id
        == receipt.published_snapshot_id
    )
    assert len(lifecycle.store.list_snapshots()) == 2


def test_equivalent_observation_and_legitimate_changes(lifecycle):
    bundle = _settled_bundle()
    first = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    published = lifecycle.publish(first.observation_id, bundle)
    equivalent = _shift(bundle, 5)
    second = lifecycle.observe(_record(equivalent, 1), CYCLE, candidate=equivalent)
    assert lifecycle.publish(second.observation_id, equivalent) == published

    def correct(raw):
        raw["schedule"][0]["home"]["totalPoints"] += 1
        raw["teams"][0]["record"]["overall"]["pointsFor"] += 1
        raw["teams"][1]["record"]["overall"]["pointsAgainst"] += 1

    correction = _change(_shift(bundle, 10), correct)
    third = lifecycle.observe(_record(correction, 1), CYCLE, candidate=correction)
    corrected = lifecycle.publish(third.observation_id, correction)
    assert corrected.snapshot_id != published.snapshot_id

    def change_waiver_order(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    in_week = _change(_shift(correction, 5), change_waiver_order)
    fourth = lifecycle.observe(_record(in_week, 1), CYCLE, candidate=in_week)
    assert (
        lifecycle.publish(fourth.observation_id, in_week).snapshot_id
        != corrected.snapshot_id
    )
    assert len(lifecycle.store.list_snapshots()) == 4


def test_concurrent_duplicate_publication(lifecycle):
    bundle = _settled_bundle()
    eligible = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    barrier = Barrier(2, timeout=10)

    def publish():
        barrier.wait()
        return SettlementLifecycle(SnapshotStore(lifecycle.store.path)).publish(
            eligible.observation_id, bundle
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = executor.submit(publish), executor.submit(publish)
        assert first.result(timeout=15) == second.result(timeout=15)
    assert len(_restart(lifecycle).store.list_snapshots()) == 2


def test_changed_head_and_wrong_candidate_are_rejected(lifecycle):
    bundle = _settled_bundle()
    eligible = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    with pytest.raises(SnapshotStoreError, match="exact eligible"):
        lifecycle.publish(eligible.observation_id, _shift(bundle, 5))
    lifecycle.store.publish(translate_bundle(_candidate()))
    with pytest.raises(SnapshotStoreError, match="head changed"):
        lifecycle.publish(eligible.observation_id, bundle)


def test_private_week14_journal_replay(lifecycle):
    import gzip
    import json
    import os
    from pathlib import Path

    directory = os.environ.get("FANTASYOS_R1_REPLAY")
    if not directory:
        pytest.skip("Optional authorized private Week 14 bundle")
    paths = sorted(Path(directory).glob("capture-*.partial.json.gz"))
    assert len(paths) == 3
    originals = [sha256(path.read_bytes()).digest() for path in paths]
    captures = sorted(
        (json.loads(gzip.decompress(path.read_bytes())) for path in paths),
        key=lambda row: row["retrieval_started_at_utc"],
    )
    cycle = SettlementCycle(captures[0]["league_id"], 2026, 14)
    before = lifecycle.store.list_snapshots()
    for record, expected in zip(
        captures, ("unsettled", "unsettled", "reconciled_rollover"), strict=True
    ):
        receipt = lifecycle.observe(record, cycle)
        assert receipt.status == expected
        assert receipt.candidate_sha256 is None
        lifecycle = _restart(lifecycle)
        assert lifecycle.get(receipt.observation_id) == receipt
    assert lifecycle.store.list_snapshots() == before
    assert [sha256(path.read_bytes()).digest() for path in paths] == originals


def test_older_candidate_cannot_replace_newer_snapshot(lifecycle):
    lifecycle.store.publish(translate_bundle(_shift(_candidate(), 5)))
    bundle = _settled_bundle()
    eligible = lifecycle.observe(_record(bundle, 1), CYCLE, candidate=bundle)
    with pytest.raises(SnapshotStoreError, match="predates the current"):
        lifecycle.publish(eligible.observation_id, bundle)
    assert len(lifecycle.store.list_snapshots()) == 2
    assert lifecycle.get(eligible.observation_id).published_snapshot_id is None
