"""Disposable fixture coverage for the private retained weekly lifecycle."""

import json
import sqlite3
from dataclasses import replace
from hashlib import sha256
from datetime import timedelta
from threading import Event

import pytest

from fantasy_football.app import background
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.contracts import (
    NormalOutcomeModelConfiguration,
    SnapshotSelector,
)
from fantasy_football.app.http import create_app
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from fantasy_football.app.weekly_matchup_retained import (
    WeeklyCounts,
    account_paths,
    build_weekly_request,
    execute_weekly_evidence,
    proposed_event_intervals,
)
from fantasy_football.player_outcomes import ProvisionalNormalModel
from fantasy_football.snapshot_store import SnapshotIntegrityError, SnapshotStore
from tests.test_background_runs import _wait
from tests.test_current_week import _publish
from tests.test_weekly_lineup import _pregame_bundle


@pytest.fixture
def weekly_fixture(tmp_path, monkeypatch):
    snapshot, _ = _publish(tmp_path, _pregame_bundle())
    service = ApplicationService(
        ApplicationDependencies(
            SnapshotStore(tmp_path / "snapshots.sqlite3"),
            build_revision="weekly-fixture",
        )
    )
    pairing = next(
        row
        for row in snapshot.fantasy_matchups
        if row.matchup_period_id == 2 and {row.home_team_id, row.away_team_id} == {3, 4}
    )
    now = [snapshot.retrieval_finished_at_utc]
    monkeypatch.setattr(background, "_now", lambda: now[0])
    request = build_weekly_request(
        service,
        SnapshotSelector(snapshot_id=snapshot.snapshot_id),
        matchup_period_id=2,
        matchup_id=pairing.matchup_id,
        as_of_utc=now[0],
        outcome_model=NormalOutcomeModelConfiguration(
            base_stddev_points=4.0, projection_scale=0.2
        ),
        master_seed=21,
        first_path_index=11,
        path_count=4,
    )
    return service, request, now, tmp_path / "private-weekly.sqlite3"



def _rebuild(service, request, **overrides):
    match = request.matchup
    return build_weekly_request(service, request.snapshot, **{
        "matchup_period_id": match.matchup_period_id,
        "matchup_id": match.matchup_id,
        "as_of_utc": match.as_of_utc,
        "outcome_model": request.outcome_model,
        "master_seed": request.master_seed,
        "first_path_index": request.first_path_index,
        "path_count": request.path_count,
        **overrides,
    })


def test_request_reconstruction_uses_one_fully_verified_bundle(weekly_fixture, monkeypatch):
    service, request, _, _ = weekly_fixture
    store = service.dependencies.store
    load = store.load
    loaded = load(request.snapshot.snapshot_id)
    home = service.weekly_lineup(request.snapshot, request.matchup.home_team_id)
    away = service.weekly_lineup(request.snapshot, request.matchup.away_team_id)
    rules = json.dumps(json.loads(loaded.canonical_json)["rules"], sort_keys=True, separators=(",", ":"))
    expected = request.model_copy(update={
        "matchup": replace(request.matchup, home_starters=home.saved_starters, away_starters=away.saved_starters),
        "rules_sha256": sha256(rules.encode()).hexdigest(),
    })
    calls = []

    def counted(snapshot_id, *, verify_sources=True):
        calls.append((snapshot_id, verify_sources))
        return load(snapshot_id, verify_sources=verify_sources)

    monkeypatch.setattr(store, "load", counted)
    actual = _rebuild(service, request)
    assert calls == [(request.snapshot.snapshot_id, True)]
    assert actual.model_dump_json().encode() == expected.model_dump_json().encode()


def test_reconstruction_refuses_changed_raw_source_and_cutoff(weekly_fixture):
    service, request, _, _ = weekly_fixture
    with pytest.raises(ApplicationServiceError) as error:
        _rebuild(service, request, as_of_utc=request.matchup.first_starter_kickoff_utc)
    assert error.value.code == "weekly_matchup_pregame_cutoff_passed"
    with sqlite3.connect(service.dependencies.store.path) as db:
        db.execute("DROP TRIGGER raw_responses_no_update")
        db.execute("UPDATE raw_responses SET compressed_payload=?", (b"corrupt",))
    with pytest.raises(SnapshotIntegrityError, match="compressed payload is corrupt"):
        _rebuild(service, request)


def _coordinator(service, path):
    return BackgroundRunCoordinator(
        service, BackgroundRunStore(path, weekly_evidence_only=True)
    )


def test_weekly_retained_exact_reopen_restart_expiry_and_http_isolation(weekly_fixture):
    service, request, now, path = weekly_fixture
    coordinator = _coordinator(service, path)
    try:
        with pytest.raises(ValueError, match="cannot be exposed"):
            create_app(service, background_coordinator=coordinator)
        with pytest.raises(ApplicationServiceError, match="authorized private"):
            coordinator.ensure_weekly_evidence(request)
        submitted = coordinator.ensure_weekly_evidence(request, authorized=True)
        assert (
            coordinator.ensure_weekly_evidence(request, authorized=True).run_id
            == submitted.run_id
        )
        assert _wait(coordinator.store, submitted.run_id).status == "completed"
        run, retained_request, result, freshness = coordinator.reopen_weekly_evidence(
            submitted.run_id, authorized=True
        )
        assert retained_request == request
        assert freshness == "current_pregame"
        assert [item.path_index for item in result.paths] == [11, 12, 13, 14]
        assert sum(result.counts.model_dump().values()) == result.denominator == 4
        assert result.precision_status == "pending_independent_review"
        assert len(coordinator.store.list()) == 1
    finally:
        coordinator.close()

    with pytest.raises(ValueError, match="require separate stores"):
        BackgroundRunStore(path)
    reopened = _coordinator(service, path)
    try:
        assert reopened.reopen_weekly_evidence(submitted.run_id, authorized=True) == (
            run,
            request,
            result,
            freshness,
        )
        now[0] = request.matchup.first_starter_kickoff_utc
        with pytest.raises(ApplicationServiceError) as exc:
            reopened.reopen_weekly_evidence(submitted.run_id, authorized=True)
        assert exc.value.code == "run_expired"
        with pytest.raises(ApplicationServiceError) as exc:
            reopened.ensure_weekly_evidence(request, authorized=True)
        assert exc.value.code == "run_expired"
    finally:
        reopened.close()


def test_private_delivery_requires_exact_request_and_never_submits(
    weekly_fixture, monkeypatch
):
    service, request, now, path = weekly_fixture
    coordinator = _coordinator(service, path)
    try:
        query = coordinator.query_private_weekly_delivery
        with pytest.raises(ApplicationServiceError, match="authorized private"):
            query(request)
        assert query(request, authorized=True).reason == "no_exact_run"
        assert not coordinator.store.list()
        run = coordinator.ensure_weekly_evidence(request, authorized=True)
        assert _wait(coordinator.store, run.run_id).status == "completed"

        def unexpected(*args, **kwargs):
            pytest.fail("A delivery lookup attempted execution or submission.")

        monkeypatch.setattr(coordinator, "_enqueue_locked", unexpected)
        monkeypatch.setattr(ProvisionalNormalModel, "generate_scenario", unexpected)
        before = path.read_bytes()
        summary = query(request, authorized=True)
        assert summary.state == "current"
        assert summary.request_sha256 == run.request_sha256
        assert summary.run_id == run.run_id
        assert summary.completed_paths == 4
        assert summary.precision_status == "pending_independent_review"
        assert "counts" not in summary.model_dump() and "odds" not in summary.model_dump()
        other = request.model_copy(update={"first_path_index": 12})
        assert query(other, authorized=True).reason == "no_exact_run"
        unsupported = request.model_copy(update={"rules_sha256": "0" * 64})
        assert query(unsupported, authorized=True).state == "unsupported"
        now[0] = request.matchup.as_of_utc - timedelta(seconds=1)
        assert query(request, authorized=True).state == "stale"
        now[0] = run.expires_at_utc
        expired = query(request, authorized=True)
        assert expired.state == "expired"
        assert expired.completed_paths is None
        assert path.read_bytes() == before
    finally:
        coordinator.close()


@pytest.mark.parametrize(
    ("closed", "newer", "invalid", "state", "reason"),
    [
        (False, False, False, "unavailable", "no_exact_run"),
        (True, False, False, "stale", "weekly_pregame_window_unavailable"),
        (False, True, False, "superseded", "weekly_source_superseded"),
        (True, True, False, "stale", "weekly_pregame_window_unavailable"),
        (False, False, True, "unsupported", "weekly_request_unverified"),
        (True, True, True, "unsupported", "weekly_request_unverified"),
    ],
)
def test_weekly_absent_attempt_checks_frozen_identity_then_window_then_source(
    weekly_fixture, monkeypatch, closed, newer, invalid, state, reason,
):
    service, request, now, path = weekly_fixture
    if closed:
        now[0] = request.matchup.first_starter_kickoff_utc
    if newer:
        store = service.dependencies.store
        initial = store.verify(request.snapshot.snapshot_id)
        monkeypatch.setattr(
            store, "newest_metadata",
            lambda *_args: replace(initial, snapshot_id="newer-source"),
        )
    if invalid:
        request = request.model_copy(update={"rules_sha256": "0" * 64})
    coordinator = _coordinator(service, path)
    try:
        def unexpected(*args, **kwargs):
            pytest.fail("An absent attempt lookup initiated work.")

        monkeypatch.setattr(coordinator, "_enqueue_locked", unexpected)
        monkeypatch.setattr(ProvisionalNormalModel, "generate_scenario", unexpected)
        before = path.read_bytes()
        delivery = coordinator.query_private_weekly_delivery(request, authorized=True)
        assert (delivery.state, delivery.reason) == (state, reason)
        assert delivery.run_id is None
        assert delivery.expires_at_utc is None
        assert delivery.completed_paths is None
        assert not coordinator.store.list()
        assert path.read_bytes() == before
    finally:
        coordinator.close()


def test_absolute_indices_replay_and_invalid_complete_accounting(weekly_fixture):
    service, request, now, _ = weekly_fixture
    options = {
        "now": lambda: now[0],
        "stop_requested": lambda: False,
        "time_budget": 30,
    }
    result = execute_weekly_evidence(service, request, **options).result
    replay = execute_weekly_evidence(service, request, **options).result
    assert result == replay
    suffix = execute_weekly_evidence(
        service,
        request.model_copy(update={"first_path_index": 13, "path_count": 2}),
        **options,
    ).result
    assert result.paths[2:] == suffix.paths
    for paths, message in [
        (result.paths[:-1], "exactly cover"),
        (result.paths[:-1] + result.paths[:1], "exactly cover"),
        (
            (
                result.paths[0].model_copy(update={"scenario_id": "different"}),
                *result.paths[1:],
            ),
            "scenario identity",
        ),
    ]:
        with pytest.raises(ApplicationServiceError, match=message):
            account_paths(request, result.model_id, paths)
    with pytest.raises(ApplicationServiceError, match="time budget"):
        execute_weekly_evidence(service, request, **{**options, "time_budget": 0})


def test_review_only_intervals_require_complete_exposure_and_keep_rare_event_bounds():
    counts = WeeklyCounts(home_win=128, away_win=0, tie=0)
    home, away, tie = proposed_event_intervals(counts, 128)
    assert home[1] == 1 and 0 < home[0] < 1
    assert away == tie and away[0] == 0 and away[1] > 0
    with pytest.raises(ValueError, match="complete fixed-budget"):
        proposed_event_intervals(counts, 129)


def test_supersession_preserves_exact_retained_result_and_blocks_new_attempt(
    weekly_fixture, monkeypatch
):
    service, request, _now, path = weekly_fixture
    coordinator = _coordinator(service, path)
    try:
        run = coordinator.ensure_weekly_evidence(request, authorized=True)
        assert _wait(coordinator.store, run.run_id).status == "completed"
        prior = coordinator.reopen_weekly_evidence(run.run_id, authorized=True)
        snapshots = service.dependencies.store
        initial = snapshots.verify(request.snapshot.snapshot_id)
        monkeypatch.setattr(
            snapshots,
            "newest_metadata",
            lambda *_args: replace(initial, snapshot_id="newer-source"),
        )
        stale = coordinator.reopen_weekly_evidence(run.run_id, authorized=True)
        assert stale[:3] == prior[:3]
        assert stale[3] == "weekly_source_superseded"
        delivery = coordinator.query_private_weekly_delivery(request, authorized=True)
        assert delivery.state == "superseded"
        assert delivery.run_id == run.run_id
        with pytest.raises(ApplicationServiceError) as exc:
            coordinator.ensure_weekly_evidence(
                request.model_copy(update={"first_path_index": 20}), authorized=True
            )
        assert exc.value.code == "weekly_source_superseded"
        assert len(coordinator.store.list()) == 1
    finally:
        coordinator.close()


def test_running_cancellation_retains_no_partial_weekly_payload(
    weekly_fixture, monkeypatch
):
    service, request, _now, path = weekly_fixture
    entered, proceed = Event(), Event()
    generate = ProvisionalNormalModel.generate_scenario

    def held_generation(model, snapshot, *, master_seed, path_index):
        entered.set()
        if not proceed.wait(timeout=5):
            raise AssertionError("Synthetic cancellation fixture was not released.")
        return generate(model, snapshot, master_seed=master_seed, path_index=path_index)

    monkeypatch.setattr(ProvisionalNormalModel, "generate_scenario", held_generation)
    coordinator = _coordinator(service, path)
    try:
        run = coordinator.ensure_weekly_evidence(request, authorized=True)
        assert entered.wait(timeout=5)
        assert coordinator.query_private_weekly_delivery(
            request, authorized=True,
        ).state == "pending"
        coordinator.cancel(run.run_id)
        proceed.set()
        finished = _wait(coordinator.store, run.run_id)
        assert finished.status == "cancelled"
        assert not finished.result_available
        cancelled = coordinator.query_private_weekly_delivery(request, authorized=True)
        assert cancelled.state == "unavailable"
        assert cancelled.completed_paths is None
        assert (
            coordinator.ensure_weekly_evidence(request, authorized=True).run_id
            == run.run_id
        )
    finally:
        proceed.set()
        coordinator.close()


def test_retained_weekly_tamper_is_withheld(weekly_fixture):
    service, request, _now, path = weekly_fixture
    coordinator = _coordinator(service, path)
    try:
        run = coordinator.ensure_weekly_evidence(request, authorized=True)
        assert _wait(coordinator.store, run.run_id).status == "completed"
        with coordinator.store._connection() as connection:
            connection.execute(
                "UPDATE runs SET result_json=json_set(result_json, '$.result.denominator', 2) WHERE run_id=?",
                (run.run_id,),
            )
        delivery = coordinator.query_private_weekly_delivery(request, authorized=True)
        assert delivery.state == "unverified"
        assert delivery.completed_paths is None
        with pytest.raises(ApplicationServiceError, match="exact weekly result"):
            coordinator.reopen_weekly_evidence(run.run_id, authorized=True)
        assert (
            coordinator.ensure_weekly_evidence(request, authorized=True).run_id
            == run.run_id
        )
        with coordinator.store._connection() as connection:
            connection.execute(
                "UPDATE runs SET request_sha256='corrupt' WHERE run_id=?", (run.run_id,)
            )
        with pytest.raises(ValueError, match="Conflicting retained weekly attempts"):
            coordinator.ensure_weekly_evidence(request, authorized=True)
        assert len(coordinator.store.list()) == 1
    finally:
        coordinator.close()


@pytest.mark.parametrize(("paths", "expected"), [(128, 0.13675), (1000, 0.04893)])
def test_review_interval_distinguishes_radius_full_width_and_unobserved_ties(paths, expected):
    counts = WeeklyCounts(home_win=paths // 2, away_win=paths // 2, tie=0)
    home, _, tie = proposed_event_intervals(counts, paths)
    assert home[1] - 0.5 == pytest.approx(expected, abs=1e-5)
    assert home[1] - home[0] == pytest.approx(2 * expected, abs=2e-5)
    assert tie == pytest.approx((0., expected), abs=1e-5)
