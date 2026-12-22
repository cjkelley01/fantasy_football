from __future__ import annotations

import sqlite3
import subprocess
import sys
import time
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from fantasy_football import monte_carlo, search_orchestration
from fantasy_football.monte_carlo import MonteCarloCancelled
from fantasy_football.app.background import (
    BackgroundRunCoordinator,
    BackgroundRunPolicy,
    BackgroundRunStore,
    _now,
)
from fantasy_football.app.automatic_baseline import (
    AutomaticBaselineScheduler, automatic_baseline_request,
)
from fantasy_football.app.contracts import (
    BaselineAnalysisRequest,
    ManualScenarioRequest,
    SnapshotListQuery,
)
from fantasy_football.app.http import create_app
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from fantasy_football.postseason import PostseasonCapabilityError
from fantasy_football.snapshot_store import SnapshotStore
from tests.test_app_service import (
    FixtureStore,
    _action_request,
    _model,
    _precision,
    _selector,
    _simulation,
)
from tests.test_scenario_evaluator import _scenario_snapshot


def test_storage_accounting_tolerates_disappearing_sqlite_sidecar(
    tmp_path, monkeypatch
) -> None:
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    original = Path.stat

    def disappearing_sidecar(path: Path, *args, **kwargs):
        if str(path).endswith("-shm"):
            raise FileNotFoundError(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", disappearing_sidecar)
    try:
        assert store.storage_bytes() >= 0
    finally:
        store.release_lease()


def _wait(store, run_id, statuses=("completed", "cancelled", "failed"), timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        item = store.get(run_id)
        if item.status in statuses:
            return item
        time.sleep(0.01)
    raise AssertionError(f"run {run_id} did not reach {statuses}")


def _wait_released(coordinator, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if coordinator.transient_reference_count() == 0:
            return
        time.sleep(0.005)
    raise AssertionError("coordinator retained terminal Future/Event references")


@pytest.fixture
def background(tmp_path):
    snapshot = _scenario_snapshot()
    service = ApplicationService(ApplicationDependencies(
        FixtureStore(snapshot), execution_nonce_factory=lambda: "background-run",
        build_revision="background-build",
    ))
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(
        service, store, BackgroundRunPolicy(
            maximum_active_runs=1, maximum_pending_runs=2,
            maximum_engine_workers_per_run=1, maximum_wall_clock_seconds=30,
            maximum_evaluation_states=20, maximum_paths_per_state=10,
            retention_seconds=3600, maximum_retained_runs=10,
        ),
    )
    yield snapshot, service, store, coordinator
    coordinator.close()


def test_background_baseline_lifecycle_and_direct_parity(background) -> None:
    snapshot, service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    submission = coordinator.submit("baseline", request)
    assert submission.status == "queued"
    terminal = _wait(store, submission.run_id)
    assert terminal.status == "completed"
    result = store.result(submission.run_id)
    direct = service.run_baseline(request)
    assert result.result["teams"] == direct.model_dump(mode="json")["teams"]
    assert result.result["provenance"]["engine_run_identity_sha256"] == direct.provenance.engine_run_identity_sha256
    assert store.progress(submission.run_id).status == "completed"


def _unsupported_projected_snapshot():
    from fantasy_football.espn_adapter import translate_bundle
    from tests.adapter_fixtures import source_bundle

    bundle = source_bundle()
    for team in bundle.pro_schedule.payload["settings"]["proTeams"]:
        for game in team.get("proGamesByScoringPeriod", {}).get("2", []):
            game.pop("status", None)
            game["statsOfficial"] = False
    captured = translate_bundle(replace(bundle, preserve_current_week=True)).snapshot
    return replace(captured, snapshot_id="unsupported-boundary")


def test_unsupported_projected_boundary_is_rejected_before_queueing(tmp_path, monkeypatch):
    snapshot = _unsupported_projected_snapshot()

    def unexpected_engine(*args, **kwargs):
        pytest.fail("unsupported projected baseline reached the engine")

    monkeypatch.setattr("fantasy_football.app.service.run_monte_carlo_to_precision", unexpected_engine)
    service = ApplicationService(ApplicationDependencies(FixtureStore(snapshot)))
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(service, store)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    try:
        client = TestClient(create_app(service, background_coordinator=coordinator))
        for route in (
            "/api/v1/analyses/baseline", "/api/v1/runs/baseline",
            "/api/v1/runs/baseline/ensure",
        ):
            response = client.post(route, json=request.model_dump(mode="json"))
            assert response.status_code == 422, response.text
            error = response.json()["error"]
            assert error["code"] == "baseline_scoring_boundary_unavailable"
            assert "Match projected season policies" in error["message"]
        assert store.list() == ()
        status = client.get(f"/api/v1/snapshots/{snapshot.snapshot_id}/baseline-status")
        assert status.status_code == 200
        assert status.json() is None
    finally:
        coordinator.close()


@pytest.mark.parametrize("boundary", ["legacy", "unplayed", "partial_required", "observed_opt_in"])
def test_admission_guard_defers_other_boundaries_to_existing_validation(boundary):
    from fantasy_football.espn_adapter import translate_bundle
    from tests.adapter_fixtures import source_bundle
    from tests.test_current_week import _bundle

    if boundary == "legacy":
        snapshot = _scenario_snapshot()
    elif boundary == "unplayed":
        snapshot = translate_bundle(source_bundle()).snapshot
    elif boundary == "partial_required":
        snapshot = translate_bundle(_bundle()).snapshot
        assert snapshot.live_scoring.partial_week_simulation_required
    else:
        snapshot = _unsupported_projected_snapshot()

    snapshot = replace(snapshot, snapshot_id="scoring-boundary-fixture")
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot),
        simulation=_simulation().model_copy(update={
            "use_observed_current_week_lineup": boundary == "observed_opt_in",
        }),
        precision=_precision(),
        outcome_model=_model(),
    )
    ApplicationService.validate_baseline_scoring_boundary(request, snapshot)


@pytest.mark.parametrize("reused_manual", [False, True])
def test_rejected_automatic_replacement_preserves_manual_jobs(background, monkeypatch, reused_manual):
    snapshot, service, store, coordinator = background
    first = service.inspect_snapshot(_selector(snapshot))
    unsupported = _unsupported_projected_snapshot()
    unsupported_store = FixtureStore(unsupported)
    newer = first.model_copy(update={
        "snapshot_id": unsupported.snapshot_id,
        "published_at_utc": first.published_at_utc + timedelta(seconds=1),
    })
    load = service._load

    def load_either(selector):
        if selector.snapshot_id == unsupported.snapshot_id:
            return unsupported_store.load(selector.snapshot_id)
        return load(selector)

    monkeypatch.setattr(service, "_load", load_either)
    release = Event()
    started = Event()

    def wait_for_cancel_or_release(_request, *, stop_requested=None, parallel_execution=None):
        started.set()
        deadline = time.monotonic() + 8
        while not release.wait(.005):
            if stop_requested and stop_requested():
                raise MonteCarloCancelled
            assert time.monotonic() < deadline
        raise MonteCarloCancelled

    monkeypatch.setattr(service, "run_baseline", wait_for_cancel_or_release)
    ensure = coordinator.ensure_baseline
    admissions = []
    rejections = []
    admitted_first = Event()
    rejected_newer = Event()

    def track_admission(request, *, automatic=False):
        try:
            admission = ensure(request, automatic=automatic)
        except ApplicationServiceError as exc:
            rejections.append((exc.code, tuple(store.list())))
            rejected_newer.set()
            raise
        admissions.append(admission)
        admitted_first.set()
        return admission

    monkeypatch.setattr(coordinator, "ensure_baseline", track_admission)
    request = automatic_baseline_request(first)
    if not reused_manual:
        request = request.model_copy(update={"simulation": request.simulation.model_copy(
            update={"master_seed": request.simulation.master_seed + 1}
        )})
    scheduler = AutomaticBaselineScheduler(coordinator)
    try:
        if reused_manual:
            manual = coordinator.submit("baseline", request)
        scheduler.offer(first)
        assert admitted_first.wait(3)
        assert started.wait(3)
        assert admissions[0].reused is reused_manual
        if not reused_manual:
            manual = coordinator.submit("baseline", request)
        scheduler.offer(newer)
        assert rejected_newer.wait(5)
        assert len(rejections) == 1
        code, runs = rejections[0]
        assert code == "baseline_scoring_boundary_unavailable"
        by_id = {run.run_id: run for run in runs}
        assert all(run.snapshot_id != unsupported.snapshot_id for run in runs)
        assert by_id[manual.run_id].status in {"running", "queued"}
        if not reused_manual:
            superseded = by_id[admissions[0].run_id]
            assert superseded.status == "cancelled"
            assert superseded.stop_reason == "superseded_snapshot"
            assert not superseded.result_available
    finally:
        scheduler.close()
        release.set()


def test_snapshot_baseline_status_is_scoped_and_prefers_active_work(background, monkeypatch):
    snapshot, service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    previous = coordinator.submit("baseline", request)
    assert _wait(store, previous.run_id).status == "completed"
    release = Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        assert release.wait(5)
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    with TestClient(create_app(service, background_coordinator=coordinator)) as client:
        path = f"/api/v1/snapshots/{snapshot.snapshot_id}/baseline-status"
        try:
            active = coordinator.submit("baseline", request)
            response = client.get(path)
            assert response.headers["cache-control"] == "no-store"
            assert response.json()["run_id"] == active.run_id
            assert response.json()["status"] in {"queued", "running"}
            assert client.get("/api/v1/snapshots/elsewhere/baseline-status").json() is None
        finally:
            release.set()
        assert _wait(store, active.run_id).status == "completed"
        assert client.get(path).json()["status"] == "completed"


def test_ensure_baseline_reuses_active_and_qualified_completed_runs(background, monkeypatch) -> None:
    snapshot, service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    release = Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        if not release.wait(timeout=10):
            raise AssertionError("Test did not release the baseline worker")
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    try:
        with ThreadPoolExecutor(max_workers=2) as callers:
            submissions = list(callers.map(coordinator.ensure_baseline, [request, request]))
        assert len({item.run_id for item in submissions}) == 1
        assert sorted(item.reused for item in submissions) == [False, True]
        assert len(store.list()) == 1
    finally:
        release.set()
    run_id = submissions[0].run_id
    assert _wait(store, run_id).status == "completed"
    with TestClient(create_app(service, background_coordinator=coordinator)) as client:
        response = client.post("/api/v1/runs/baseline/ensure", json=request.model_dump(mode="json"))
        assert response.status_code == 200
        assert response.json()["run_id"] == run_id
        assert response.json()["reused"] is True
        with store._connection() as connection:
            connection.execute(
                "UPDATE runs SET expires_at=? WHERE run_id=?",
                ((_now() - timedelta(seconds=1)).isoformat(), run_id),
            )
        for suffix in ("", "/progress", "/result"):
            expired = client.get(f"/api/v1/runs/{run_id}{suffix}")
            assert expired.status_code == 404
            assert expired.json()["error"]["code"] == "run_expired"
        assert any(item.run_id == run_id for item in store.list())
        response = client.post("/api/v1/runs/baseline/ensure", json=request.model_dump(mode="json"))
        assert response.status_code == 202
        assert response.json()["run_id"] != run_id
        assert response.json()["reused"] is False
        explicit = client.post("/api/v1/runs/baseline", json=request.model_dump(mode="json"))
        assert explicit.status_code == 202
        assert explicit.json()["run_id"] != response.json()["run_id"]


def test_ensure_baseline_does_not_reuse_precision_limited_completion(background) -> None:
    snapshot, _, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(),
        precision=_precision().model_copy(update={"target_half_width_probability": 0.005}),
        outcome_model=_model(),
    )
    first = coordinator.ensure_baseline(request)
    assert _wait(store, first.run_id).status == "completed"
    assert store.result(first.run_id).result["league_wide_precision_reached"] is False
    second = coordinator.ensure_baseline(request)
    assert second.run_id != first.run_id
    assert not second.reused


def test_superseded_automatic_run_stops_and_retains_no_result(background, monkeypatch):
    snapshot, service, store, coordinator = background
    started = Event()
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )

    def run(_request, *, stop_requested, parallel_execution=None):
        started.set()
        deadline = time.monotonic() + 5
        while not stop_requested() and time.monotonic() < deadline:
            time.sleep(0.005)
        assert stop_requested()
        raise MonteCarloCancelled

    monkeypatch.setattr(service, "run_baseline", run)
    accepted = coordinator.ensure_baseline(request, automatic=True)
    assert started.wait(2)
    coordinator.cancel(accepted.run_id, reason="superseded_snapshot")
    terminal = _wait(store, accepted.run_id)
    assert terminal.status == "cancelled"
    assert terminal.stop_reason == "superseded_snapshot"
    assert not terminal.result_available


@pytest.mark.parametrize("reused_manual", [False, True])
def test_automatic_baseline_scheduler_keeps_newest_and_never_cancels_reused_manual(background, reused_manual):
    snapshot, service, _, _ = background
    first = service.inspect_snapshot(_selector(snapshot))
    intermediate, newest = [
        first.model_copy(update={
            "snapshot_id": item,
            "published_at_utc": first.published_at_utc + timedelta(seconds=index),
        })
        for index, item in enumerate(("intermediate", "newest"), start=1)
    ]
    first_admission = Event()
    cancellation_requested = Event()
    cancellation_finished = Event()
    latest_admission = Event()
    admitted = []
    cancelled = []

    def ensure(request, *, automatic):
        assert automatic
        run_id = request.snapshot.snapshot_id
        admitted.append(run_id)
        is_first = len(admitted) == 1
        (first_admission if is_first else latest_admission).set()
        return SimpleNamespace(run_id=run_id, reused=is_first and reused_manual)

    def cancel(run_id, *, reason):
        cancelled.append((run_id, reason))
        cancellation_requested.set()
        return SimpleNamespace(status="cancel_requested")

    scheduler = AutomaticBaselineScheduler(SimpleNamespace(
        ensure_baseline=ensure, cancel=cancel,
        store=SimpleNamespace(get=lambda _id: SimpleNamespace(
            status="cancelled" if cancellation_finished.is_set() else "cancel_requested",
        )),
    ))
    try:
        scheduler.offer(first)
        assert first_admission.wait(2)
        if not reused_manual:
            scheduler.offer(intermediate)
            assert cancellation_requested.wait(2)
        scheduler.offer(newest)
        cancellation_finished.set()
        assert latest_admission.wait(2)
        assert admitted == [first.snapshot_id, newest.snapshot_id]
        assert cancelled == ([] if reused_manual else [(first.snapshot_id, "superseded_snapshot")])
    finally:
        scheduler.close()


def test_indexed_weekly_retains_exact_fixture_baseline(tmp_path):
    import json
    from fantasy_football.espn_adapter import CapturedResponse
    from fantasy_football.indexed_weekly import _INDEXED_WEEKLY
    from fantasy_football.snapshot_store import StoredRawResponse
    from tests.test_prepared_execution import _active_fixture

    snapshot, ownership = _active_fixture()
    snapshots = FixtureStore(snapshot)
    captures = []
    for source_id, payload in ownership.ownership_sources:
        source = next(item for item in snapshot.sources if item.source_id == source_id)
        captures.append(StoredRawResponse(
            CapturedResponse(
                source_id, "fixture", source.endpoint, source.view, source.parameters,
                source.retrieved_at_utc, source.payload_sha256, json.loads(payload),
            ),
            len(payload), "fixture",
        ))
    snapshots.loaded = replace(snapshots.loaded, raw_sources=tuple(captures))
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(2),
        precision=_precision(2).model_copy(update={"minimum_paths": 2}),
        outcome_model=_model(),
    )

    def retained(enabled):
        class FixtureModeService(ApplicationService):
            def run_baseline(self, request, **kwargs):
                # Explicitly select the experiment in the test coordinator
                # thread. The normal application exposes no such switch.
                token = _INDEXED_WEEKLY.set(enabled)
                try:
                    return super().run_baseline(request, **kwargs)
                finally:
                    _INDEXED_WEEKLY.reset(token)

        service = FixtureModeService(ApplicationDependencies(
            snapshots, execution_nonce_factory=lambda: "indexed-weekly-fixture",
            build_revision="fixture-revision",
        ))
        store = BackgroundRunStore(tmp_path / f"kernel-{enabled}.sqlite3")
        coordinator = BackgroundRunCoordinator(service, store)
        try:
            run = coordinator.submit("baseline", request)
            record = _wait(store, run.run_id, timeout=20)
            assert record.status == "completed", record
            saved = store.result(run.run_id)
            assert saved.run.run_id == run.run_id
            assert saved.result["completed_paths"] == 2
            return record.request_sha256, saved.result
        finally:
            assert coordinator.close()

    assert retained(True) == retained(False)


def test_shared_forecast_uses_retained_compatible_run_and_rejects_expiry(background, monkeypatch):
    snapshot, service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    baseline = coordinator.submit("baseline", request)
    assert _wait(store, baseline.run_id).status == "completed"
    incompatible = request.model_copy(update={
        "simulation": request.simulation.model_copy(update={"require_complete": False}),
    })
    rejected = coordinator.submit("baseline", incompatible)
    assert _wait(store, rejected.run_id).status == "completed"
    source, = service.list_snapshots(SnapshotListQuery(
        league_id=snapshot.league_id, season=snapshot.season,
    ))
    active = source.model_copy(update={
        "snapshot_id":"later-snapshot",
        "published_at_utc":source.published_at_utc + timedelta(minutes=1),
    })
    monkeypatch.setattr(service, "list_snapshots", lambda _query: (active, source))
    with TestClient(create_app(service, background_coordinator=coordinator)) as client:
        query = {"league_id":snapshot.league_id, "season":snapshot.season}
        for item in (source, active):
            path = f"/api/v1/snapshots/{item.snapshot_id}/shared-forecast"
            response = client.get(path, params=query)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert response.json()["run"]["run_id"] == baseline.run_id
            assert response.json()["snapshot"]["snapshot_id"] == source.snapshot_id
        with store._connection() as connection:
            connection.execute("UPDATE runs SET expires_at=? WHERE run_id=?", (
                (_now() - timedelta(seconds=1)).isoformat(), baseline.run_id,
            ))
        assert client.get(path, params=query).json() is None


@pytest.mark.parametrize(("active_runs", "expected_workers"), [(1, 2), (2, 1), (3, None)])
def test_background_baseline_respects_shared_worker_budget(
    tmp_path, monkeypatch, active_runs, expected_workers
) -> None:
    snapshot = _scenario_snapshot()
    service = ApplicationService(ApplicationDependencies(FixtureStore(snapshot)))
    store = BackgroundRunStore(tmp_path / "worker-budget.sqlite3")
    coordinator = BackgroundRunCoordinator(
        service, store, BackgroundRunPolicy(maximum_active_runs=active_runs)
    )
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot),
        simulation=_simulation(paths=20),
        precision=_precision(paths=20).model_copy(update={"minimum_paths": 20}),
        outcome_model=_model().model_copy(update={
            "base_stddev_points": 0.01, "projection_scale": 0.0,
        }),
    )
    direct = service.run_baseline(request).model_dump(mode="json")
    actual_workers = []
    original = service.run_baseline

    def observe(request, *, parallel_execution=None):
        actual_workers.append(parallel_execution.worker_count if parallel_execution else None)
        return original(request, parallel_execution=parallel_execution)

    monkeypatch.setattr(service, "run_baseline", observe)
    try:
        submission = coordinator.submit("baseline", request)
        assert _wait(store, submission.run_id, timeout=30).status == "completed"
        assert actual_workers == [expected_workers]
        actual = store.result(submission.run_id).result
        for result in (actual, direct):
            result["provenance"].pop("application_run")
        assert actual == direct
    finally:
        coordinator.close()


@pytest.mark.parametrize("evaluation_mode", ["fixed", "progressive"])
def test_partial_week_search_rejects_before_enumeration_and_paths(
    tmp_path, monkeypatch, evaluation_mode
) -> None:
    from tests.test_current_week import _bundle, _publish

    snapshot, _ = _publish(tmp_path, _bundle())
    assert snapshot.live_scoring.partial_week_simulation_required
    service = ApplicationService(
        ApplicationDependencies(SnapshotStore(tmp_path / "snapshots.sqlite3"))
    )
    request = _action_request(snapshot).model_copy(
        update={"evaluation_mode": evaluation_mode}
    )
    paths = []

    def unexpected_path(_snapshot, _config, _model, path_index, **_kwargs):
        paths.append(path_index)
        pytest.fail("unsupported search started a Monte Carlo path")

    def unexpected_enumeration(*_args, **_kwargs):
        pytest.fail("unsupported search started candidate enumeration")

    monkeypatch.setattr(monte_carlo, "run_monte_carlo_path", unexpected_path)
    monkeypatch.setattr(
        search_orchestration, "_bounded_enumeration", unexpected_enumeration
    )
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(service, store)
    try:
        client = TestClient(create_app(service, background_coordinator=coordinator))
        response = client.post(
            "/api/v1/analyses/action-search", json=request.model_dump(mode="json")
        )
        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "partial_week_action_search_unsupported"
        assert error["category"] == "unsupported_configuration"
        assert "Trade Lab" in error["message"]

        submission = coordinator.submit("action_search", request)
        terminal = _wait(store, submission.run_id)
        assert terminal.status == "failed"
        assert terminal.error_code == error["code"]
        assert terminal.error_message == error["message"]
        assert not terminal.result_available
        assert store.progress(submission.run_id).simulation_paths_completed == 0
        assert paths == []
    finally:
        coordinator.close()


def test_background_action_retains_queryable_candidates_and_shared_states(background) -> None:
    snapshot, service, store, coordinator = background
    request = _action_request(snapshot, execution_mode="bounded_overlap")
    submission = coordinator.submit("action_search", request)
    terminal = _wait(store, submission.run_id)
    assert terminal.status == "completed"
    assert terminal.action_search_context.model_dump() == {
        "requesting_team_id": request.candidate_search.requesting_team_id,
        "includes_acquisitions": False,
    }
    assert store.result(submission.run_id).result["search_run_sha256"] == (
        service.run_action_search(request).search_run_sha256
    )
    page = store.query_candidates(
        submission.run_id, offset=0, limit=20, sort_key="requester_improvement",
        direction="desc", evaluated=None,
    )
    assert page.total >= 1
    assert tuple(item.candidate_id for item in page.candidates) == tuple(
        item.candidate_id for item in store.query_candidates(
            submission.run_id, offset=0, limit=20, sort_key="requester_improvement",
            direction="desc", evaluated=None,
        ).candidates
    )
    detail = store.candidate_detail(submission.run_id, page.candidates[0].candidate_id)
    assert detail.candidate.completed_state_sha256 == page.candidates[0].completed_state_sha256
    assert detail.actions
    assert detail.destination_slot_id is None
    state = store.state_detail(submission.run_id, detail.candidate.completed_state_sha256)
    assert detail.candidate.candidate_id in state.candidate_ids
    assert tuple(item.team_id for item in state.all_team_impacts) == tuple(
        sorted(team.team_id for team in snapshot.teams)
    )
    involved = store.query_candidates(
        submission.run_id, offset=0, limit=20, sort_key="candidate_id",
        direction="asc", evaluated=None, team_id=1,
    )
    assert involved.total == page.total


def test_retained_acquisition_context_is_bound_to_the_recorded_snapshot(background) -> None:
    snapshot, service, store, _ = background
    request = _action_request(snapshot)
    request = request.model_copy(update={"candidate_search": request.candidate_search.model_copy(
        update={"action_families": ("acquisition",), "action_orderings": ("standalone_acquisition",)}
    )})
    for run_id, snapshot_id in (("bound-search", snapshot.snapshot_id), ("other-search", "elsewhere")):
        store.create(run_id, "action_search", request.model_dump_json(), snapshot_id,
                     service.build, datetime.now(timezone.utc) + timedelta(minutes=5))
        assert store.transition_running(run_id)
        assert store.finish(run_id, "completed", result_json="{}")
    context = store.get("bound-search").action_search_context
    assert context is not None and context.includes_acquisitions
    assert context.requesting_team_id == 1
    assert store.get("other-search").action_search_context is None


def test_background_manual_scenario_matches_direct_service(background) -> None:
    snapshot, service, store, coordinator = background
    request = ManualScenarioRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
        scenario={"scenario_id": "background-identity", "changes": (), "protected_players": ()},
    )
    run = coordinator.submit("manual_scenario", request)
    assert _wait(store, run.run_id).status == "completed"
    summary = store.result(run.run_id)
    assert summary.proposed_scenario == request.scenario
    assert summary.run.request_sha256 == store.get(run.run_id).request_sha256
    retained = summary.result
    direct = service.run_manual_scenario(request).model_dump(mode="json")
    assert retained["scenario_sha256"] == direct["scenario_sha256"]
    assert retained["teams"] == direct["teams"]


def test_queued_cancellation_is_idempotent_and_never_executes(background, monkeypatch) -> None:
    snapshot, service, store, coordinator = background
    entered, release = Event(), Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        entered.set()
        release.wait(5)
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    first = coordinator.submit("baseline", request)
    assert entered.wait(2)
    second = coordinator.submit("baseline", request)
    assert coordinator.cancel(second.run_id).status == "cancelled"
    assert coordinator.cancel(second.run_id).status == "cancelled"
    release.set()
    assert _wait(store, first.run_id).status == "completed"
    assert store.get(second.run_id).started_at_utc is None
    _wait_released(coordinator)


def test_running_cancellation_cannot_be_overwritten_by_completion(background, monkeypatch) -> None:
    snapshot, service, store, coordinator = background
    entered, release = Event(), Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        entered.set()
        release.wait(5)
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    run = coordinator.submit("baseline", request)
    assert entered.wait(2)
    assert coordinator.cancel(run.run_id).status == "cancel_requested"
    release.set()
    assert _wait(store, run.run_id).status == "cancelled"
    assert coordinator.cancel(run.run_id).status == "cancelled"
    _wait_released(coordinator)


def test_close_is_bounded_and_retains_lease_until_blocked_worker_finishes(
    background, monkeypatch
) -> None:
    snapshot, service, store, coordinator = background
    entered, release = Event(), Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        entered.set()
        release.wait(5)
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    run = coordinator.submit("baseline", request)
    assert entered.wait(2)

    started = time.monotonic()
    assert coordinator.close(wait_seconds=0.01) is False
    assert time.monotonic() - started < 0.5
    assert store.get(run.run_id).status == "cancel_requested"
    with sqlite3.connect(store.path) as connection:
        assert connection.execute("SELECT count(*) FROM application_lease").fetchone() == (1,)
    with pytest.raises(ApplicationServiceError, match="shutting down") as rejected:
        coordinator.submit("baseline", request)
    assert rejected.value.code == "background_coordinator_closing"

    release.set()
    assert _wait(store, run.run_id).status == "cancelled"
    _wait_released(coordinator)
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        with sqlite3.connect(store.path) as connection:
            if connection.execute("SELECT count(*) FROM application_lease").fetchone() == (0,):
                break
        time.sleep(0.01)
    else:
        raise AssertionError("store lease was not released after the final worker terminated")


def test_cancellation_wins_at_atomic_completion_boundary(background, monkeypatch) -> None:
    snapshot, _service, store, coordinator = background
    completion_entered, allow_commit = Event(), Event()
    original_finish = store.finish

    def gated_finish(run_id, status, **kwargs):
        if status == "completed":
            completion_entered.set()
            assert allow_commit.wait(2)
        return original_finish(run_id, status, **kwargs)

    monkeypatch.setattr(store, "finish", gated_finish)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    run = coordinator.submit("baseline", request)
    assert completion_entered.wait(2)
    assert coordinator.cancel(run.run_id).status == "cancel_requested"
    allow_commit.set()
    terminal = _wait(store, run.run_id)
    assert terminal.status == "cancelled"
    assert terminal.result_available is False
    with pytest.raises(ApplicationServiceError) as unavailable:
        store.result(run.run_id)
    assert unavailable.value.code == "result_not_available"
    _wait_released(coordinator)


def test_cancellation_after_atomic_completion_preserves_success(background) -> None:
    snapshot, _service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    run = coordinator.submit("baseline", request)
    assert _wait(store, run.run_id).status == "completed"
    assert coordinator.cancel(run.run_id).status == "completed"
    assert store.result(run.run_id).run.status == "completed"
    _wait_released(coordinator)


def test_stale_active_run_is_interrupted_on_store_restart(tmp_path) -> None:
    path = tmp_path / "restart.sqlite3"
    store = BackgroundRunStore(path)
    build = ApplicationService(ApplicationDependencies(FixtureStore(_scenario_snapshot()))).build
    item = store.create(
        "stale", "baseline", "{}", "snapshot", build, _now() + timedelta(hours=1)
    )
    assert item.status == "queued"
    store.release_lease()  # emulate the prior process no longer owning the store
    restarted = BackgroundRunStore(path)
    record = restarted.get("stale")
    assert record.status == "interrupted"
    assert record.stop_reason == "process_restart"
    restarted.release_lease()


def test_different_live_process_lease_blocks_competing_owner(tmp_path) -> None:
    path = tmp_path / "cross-process.sqlite3"
    script = (
        "import sys,time; "
        "from fantasy_football.app.background import BackgroundRunStore; "
        "store=BackgroundRunStore(sys.argv[1]); print('ready', flush=True); time.sleep(30)"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", script, str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout is not None
        assert child.stdout.readline().strip() == "ready"
        with pytest.raises(ApplicationServiceError) as rejected:
            BackgroundRunStore(path)
        assert rejected.value.code == "background_store_in_use"
    finally:
        child.terminate()
        child.wait(timeout=5)


def test_initialization_failure_releases_acquired_lease(tmp_path, monkeypatch) -> None:
    path = tmp_path / "initialization-failure.sqlite3"
    original = BackgroundRunStore.mark_stale_interrupted

    def fail(_store):
        raise RuntimeError("deliberate startup recovery failure")

    monkeypatch.setattr(BackgroundRunStore, "mark_stale_interrupted", fail)
    with pytest.raises(RuntimeError, match="startup recovery failure"):
        BackgroundRunStore(path)
    monkeypatch.setattr(BackgroundRunStore, "mark_stale_interrupted", original)
    recovered = BackgroundRunStore(path)
    recovered.release_lease()


def test_queue_and_background_resource_limits_fail_before_execution(background) -> None:
    snapshot, _service, _store, coordinator = background
    request = _action_request(snapshot).model_copy(update={
        "resources": _action_request(snapshot).resources.model_copy(update={"worker_count": 2})
    })
    with pytest.raises(ApplicationServiceError, match="engine workers") as error:
        coordinator.submit("action_search", request)
    assert error.value.code == "background_worker_limit_exceeds_policy"


@pytest.mark.parametrize("run_type", ("baseline", "manual_scenario"))
def test_baseline_and_manual_path_admission_is_bounded(tmp_path, run_type) -> None:
    snapshot = _scenario_snapshot()
    service = ApplicationService(ApplicationDependencies(FixtureStore(snapshot)))
    store = BackgroundRunStore(tmp_path / f"{run_type}.sqlite3")
    coordinator = BackgroundRunCoordinator(
        service, store, BackgroundRunPolicy(
            maximum_baseline_paths=1, maximum_manual_scenario_paths=1
        ),
    )
    if run_type == "baseline":
        request = BaselineAnalysisRequest(
            snapshot=_selector(snapshot), simulation=_simulation(2), precision=_precision(2),
            outcome_model=_model(),
        )
    else:
        request = ManualScenarioRequest(
            snapshot=_selector(snapshot), simulation=_simulation(2), precision=_precision(2),
            outcome_model=_model(),
            scenario={"scenario_id": "bounded", "changes": (), "protected_players": ()},
        )
    try:
        with pytest.raises(ApplicationServiceError) as rejected:
            coordinator.submit(run_type, request)
        assert rejected.value.code == f"background_{run_type}_path_limit_exceeded"
        assert store.list() == ()
    finally:
        coordinator.close()


def test_pending_queue_is_bounded(background, monkeypatch) -> None:
    snapshot, service, store, coordinator = background
    entered, release = Event(), Event()
    original = service.run_baseline

    def blocked(request, **kwargs):
        entered.set()
        release.wait(5)
        return original(request, **kwargs)

    monkeypatch.setattr(service, "run_baseline", blocked)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    runs = [coordinator.submit("baseline", request)]
    assert entered.wait(2)
    runs.extend(coordinator.submit("baseline", request) for _ in range(2))
    with pytest.raises(ApplicationServiceError) as full:
        coordinator.submit("baseline", request)
    assert full.value.code == "background_queue_full"
    release.set()
    for run in runs:
        assert _wait(store, run.run_id).status == "completed"


def test_unexpected_worker_failure_becomes_safe_terminal_record(background, monkeypatch) -> None:
    snapshot, service, store, coordinator = background
    monkeypatch.setattr(
        service, "run_baseline", lambda _request, **_kwargs: (_ for _ in ()).throw(RuntimeError("secret path"))
    )
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    run = coordinator.submit("baseline", request)
    terminal = _wait(store, run.run_id)
    assert terminal.status == "failed"
    assert terminal.error_code == "background_execution_failed"
    assert "secret" not in terminal.error_message
    _wait_released(coordinator)
    assert coordinator.close(wait_seconds=0.1) is True


def test_known_postseason_capability_failure_preserves_safe_semantic_code(
    background, monkeypatch
) -> None:
    snapshot, service, store, coordinator = background
    monkeypatch.setattr(
        service,
        "run_baseline",
        lambda _request, **_kwargs: (_ for _ in ()).throw(
            PostseasonCapabilityError(
                "consolation_first_round_period_unconfigured",
                "Consolation simulation requires an approved first-round matchup period mapping.",
            )
        ),
    )
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )

    terminal = _wait(store, coordinator.submit("baseline", request).run_id)

    assert terminal.status == "failed"
    assert terminal.error_code == "consolation_first_round_period_unconfigured"
    assert terminal.error_message == (
        "Consolation simulation requires an approved first-round matchup period mapping."
    )
    _wait_released(coordinator)


def test_known_transaction_valuation_failure_cannot_publish_a_search(background, monkeypatch) -> None:
    from fantasy_football.monte_carlo import TransactionValuationIncomplete

    snapshot, service, store, coordinator = background

    def fail(*args, **kwargs):
        raise TransactionValuationIncomplete("Eligible transaction valuation was incomplete.")

    monkeypatch.setattr(service, "run_action_search", fail)
    terminal = _wait(store, coordinator.submit("action_search", _action_request(snapshot)).run_id)
    assert terminal.status == "failed"
    assert terminal.error_code == "transaction_valuation_unresolved"
    assert terminal.error_message == "Eligible transaction valuation was incomplete."
    assert not terminal.result_available


def test_terminal_runs_release_transient_coordinator_references(background) -> None:
    snapshot, _service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    for _ in range(20):
        run = coordinator.submit("baseline", request)
        assert _wait(store, run.run_id).status == "completed"
        _wait_released(coordinator)
    assert len(store.list(limit=50)) == coordinator.policy.maximum_retained_runs
    assert coordinator.transient_reference_count() == 0


def test_executor_submission_failure_is_compensated_without_transient_leak(
    background, monkeypatch
) -> None:
    snapshot, _service, store, coordinator = background
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )

    def reject(*_args, **_kwargs):
        raise RuntimeError("executor is shutting down")

    monkeypatch.setattr(coordinator._executor, "submit", reject)
    with pytest.raises(ApplicationServiceError) as rejected:
        coordinator.submit("baseline", request)
    assert rejected.value.code == "background_submission_failed"
    records = store.list(status="failed")
    assert len(records) == 1
    assert records[0].stop_reason == "executor_submission_failed"
    assert records[0].error_code == "background_submission_failed"
    assert records[0].started_at_utc is None
    assert records[0].result_available is False
    assert store.active_count() == 0
    assert coordinator.transient_reference_count() == 0


def test_global_sort_precedes_pagination_and_delete_cascades(background) -> None:
    snapshot, _service, store, coordinator = background
    run = coordinator.submit("action_search", _action_request(snapshot))
    assert _wait(store, run.run_id).status == "completed"
    all_rows = store.query_candidates(
        run.run_id, offset=0, limit=200, sort_key="candidate_id", direction="desc",
        evaluated=None,
    )
    first = store.query_candidates(
        run.run_id, offset=0, limit=1, sort_key="candidate_id", direction="desc",
        evaluated=None,
    )
    assert first.candidates == all_rows.candidates[:1]
    with pytest.raises(ApplicationServiceError) as invalid_filter:
        store.query_candidates(
            run.run_id, offset=0, limit=1, sort_key="candidate_id", direction="asc",
            evaluated=None, authorization="caller_supplied_sql",
        )
    assert invalid_filter.value.code == "invalid_candidate_filter"
    store.delete(run.run_id)
    with pytest.raises(ApplicationServiceError) as error:
        store.get(run.run_id)
    assert error.value.code == "run_not_found"
    with sqlite3.connect(store.path) as connection:
        assert connection.execute("SELECT count(*) FROM candidates").fetchone()[0] == 0


def test_background_http_submission_polling_result_and_cleanup(background) -> None:
    snapshot, _service, store, coordinator = background
    app = create_app(_service, background_coordinator=coordinator)
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(), precision=_precision(),
        outcome_model=_model(),
    )
    with TestClient(app) as client:
        submitted = client.post(
            "/api/v1/runs/baseline", json=request.model_dump(mode="json")
        )
        assert submitted.status_code == 202
        run_id = submitted.json()["run_id"]
        assert _wait(store, run_id).status == "completed"
        status_response = client.get(f"/api/v1/runs/{run_id}")
        assert status_response.json()["status"] == "completed"
        assert client.get(f"/api/v1/runs/{run_id}/progress").json()["status"] == "completed"
        result = client.get(f"/api/v1/runs/{run_id}/result")
        assert result.status_code == 200
        assert len(result.json()["result"]["teams"]) == snapshot.rules.team_count
        assert client.delete(f"/api/v1/runs/{run_id}").status_code == 204
        assert client.get(f"/api/v1/runs/{run_id}").status_code == 404
