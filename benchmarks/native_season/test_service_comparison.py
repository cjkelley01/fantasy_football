"""Hosted Windows service comparison over two 12-path precision checkpoints."""

import json
from time import perf_counter, sleep

import psutil
import pytest

from benchmarks.native_season.adapter import FIXED_POLICY, prepare
from benchmarks.native_season.service_worker import measured_chunk
from benchmarks.native_season.test_adapter import fixture
from fantasy_football import monte_carlo_parallel as parallel
from fantasy_football.app import service as app_service
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.contracts import BaselineAnalysisRequest
from fantasy_football.evolving_state import IRPolicy
from fantasy_football.monte_carlo import MonteCarloConfig, run_monte_carlo_path
from tests.test_app_service import FixtureStore, _model, _precision, _selector, _simulation


def test_synthetic_service_comparison(tmp_path, monkeypatch):
    pytest.importorskip("_fantasyos_native_season")
    compare(tmp_path, monkeypatch, fixture(), FIXED_POLICY, "rust")


def compare(tmp_path, monkeypatch, snapshot, policy, candidate):
    simulation = _simulation(24).model_copy(update={"first_path_index": 11})
    precision = _precision(24).model_copy(update={
        "target_half_width_probability": 0.001, "minimum_paths": 12,
        "evaluation_interval_paths": 12,
    })
    request = BaselineAnalysisRequest(snapshot=_selector(snapshot), simulation=simulation,
                                      precision=precision, outcome_model=_model())
    model = app_service.ApplicationService._model(request.outcome_model)

    class FixedFixtureService(app_service.ApplicationService):
        def _simulation(self, configuration, *, initial_state=None, loaded=None):
            assert loaded.snapshot is snapshot and initial_state is None
            return MonteCarloConfig(
                master_seed=configuration.master_seed, path_count=configuration.path_count,
                first_path_index=configuration.first_path_index,
                ir_policy=IRPolicy(configuration.ir_policy), transaction_policy=policy,
                require_complete=configuration.require_complete,
            )

    # Audit the fixed roster and ledger independently of the timed comparisons.
    service = FixedFixtureService(app_service.ApplicationDependencies(
        FixtureStore(snapshot), execution_nonce_factory=lambda: "native-fixed-fixture-v1",
        build_revision="c114a39022255d1ba08a7970cd536b81c6b7e8eb",
    ))
    config = service._simulation(simulation, loaded=service._load(request.snapshot))
    if candidate == "rust":
        prepared = prepare(snapshot, transaction_policy=FIXED_POLICY)
        for index in config.path_indices[:2]:
            _, reference = run_monte_carlo_path(snapshot, config, model, index, retain_result=True)
            assert prepared.final_state == reference.final_evolving_state

    trace = []
    shutdown = []
    exit_executor = parallel.ParallelMonteCarloExecutor.__exit__

    def timed_exit(self, *args):
        started = perf_counter()
        try:
            return exit_executor(self, *args)
        finally:
            shutdown.append(perf_counter() - started)

    monkeypatch.setattr(parallel.ParallelMonteCarloExecutor, "__exit__", timed_exit)
    run_precision = app_service.run_monte_carlo_to_precision

    def timed_engine(*args, **kwargs):
        started = perf_counter()
        result = run_precision(*args, **kwargs)
        trace.append((started, perf_counter() - started, result))
        return result

    monkeypatch.setattr(parallel, "_run_worker_chunk", measured_chunk)
    monkeypatch.setattr(app_service, "run_monte_carlo_to_precision", timed_engine)
    monkeypatch.delenv("WAR_ROOM_LIGHTWEIGHT_SPAWN", raising=False)
    process = psutil.Process()
    baseline = None
    for ordinal, mode in enumerate(("python", candidate, candidate, "python")):
        folder = tmp_path / str(ordinal)
        folder.mkdir()
        monkeypatch.setenv("FANTASYOS_NATIVE_SEASON_EXPERIMENT", mode)
        monkeypatch.setenv("FANTASYOS_NATIVE_SEASON_TRACE", str(folder))
        store = BackgroundRunStore(folder / "runs.sqlite3")
        coordinator = BackgroundRunCoordinator(service, store)
        before = {p.pid for p in process.children(recursive=True)}
        peak = 0
        started = perf_counter()
        try:
            submitted = coordinator.submit("baseline", request)
            deadline = started + 20
            while perf_counter() < deadline:
                total = process.memory_info().rss
                for child in process.children(recursive=True):
                    try:
                        total += child.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
                peak = max(peak, total)
                row = store.get(submitted.run_id)
                if row.status not in ("queued", "running"):
                    break
                sleep(0.005)
            assert row.status == "completed", row.model_dump_json()
            retained = store.result(submitted.run_id)
            latency = perf_counter() - started
            assert retained.run.run_id == submitted.run_id
            assert retained.result["completed_paths"] == 24
        finally:
            assert coordinator.close(wait_seconds=5)
        assert {p.pid for p in process.children(recursive=True)} <= before
        engine_start, engine_time, engine = trace[-1]
        assert [checkpoint.completed_paths for checkpoint in engine.checkpoints] == [12, 24]
        evidence = (retained.run.request_sha256, retained.result, engine)
        if baseline is None:
            baseline = evidence
        else:
            assert baseline == evidence
        reads = {file.stem: [json.loads(line) for line in file.read_text().splitlines()]
                 for file in folder.glob("*.jsonl")}
        assert sorted(i for worker in reads.values() for chunk in worker for i in chunk["indices"]) == list(config.path_indices)
        if mode == "persistent":
            assert all(not chunk["fallback"] for worker in reads.values() for chunk in worker)
        print(json.dumps(dict(mode=mode, engine_seconds=engine_time,
                              submit_to_retained_seconds=latency, peak_rss_bytes=peak,
                              first_task_seconds=min(chunk["start"] for worker in reads.values() for chunk in worker) - engine_start,
                              pool_shutdown_seconds=shutdown[-1], workers=reads)), flush=True)
