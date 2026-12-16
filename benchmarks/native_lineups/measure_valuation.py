"""Fresh-process, copied fixture benchmark for the native valuation experiment."""
from collections import Counter
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter, sleep

import psutil

from fantasy_football import monte_carlo as mc, monte_carlo_parallel as parallel
from fantasy_football.app import service as application
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunPolicy, BackgroundRunStore
from fantasy_football.app.contracts import BaselineAnalysisRequest
from fantasy_football.espn_adapter import CapturedResponse
from fantasy_football.indexed_weekly import _INDEXED_WEEKLY
from fantasy_football.lineup_optimizer import _Candidate, _reference_assignment
from fantasy_football.snapshot_store import StoredRawResponse
from tests.test_app_service import FixtureStore, _model, _precision, _selector, _simulation
from valuation_experiment import instrument
from valuation_fixture import fixture_source

ORIGINAL_INIT = parallel._initialize_worker
ORIGINAL_CHUNK = parallel._run_worker_chunk


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def worker_init(*args):
    global metrics, stages, audits, paths, init_seconds
    start = perf_counter()
    ORIGINAL_INIT(*args)
    init_seconds = perf_counter() - start
    metrics, stages, audits = instrument(os.environ["FANTASYOS_VALUATION_MODE"] == "native")
    paths = {}
    original = mc.simulate_deterministic_season

    def track(*args, **kwargs):
        result = original(*args, **kwargs)
        paths[result.scenario_id] = digest(mc._deterministic_value(result.final_evolving_state))
        return result

    mc.simulate_deterministic_season = track


def worker_chunk(indices):
    metrics["tasks"] += 1
    result = ORIGINAL_CHUNK(indices)
    metrics["paths"] += len(result)
    folder = Path(os.environ["FANTASYOS_VALUATION_STORE"])
    (folder / f"worker-{os.getpid()}.json").write_text(json.dumps({
        "counts": metrics, "seconds": stages, "audit": audits, "states": paths, "init": init_seconds,
    }))
    return result


def run_job(name, mode, folder, revision):
    os.environ["FANTASYOS_VALUATION_MODE"] = mode
    os.environ["FANTASYOS_VALUATION_STORE"] = str(folder)
    elapsed_at = perf_counter()
    snapshot, policy = fixture_source(name)
    snapshots = FixtureStore(snapshot)
    captures = []
    for source_id, payload in policy.ownership_sources:
        source = next(s for s in snapshot.sources if s.source_id == source_id)
        captures.append(StoredRawResponse(CapturedResponse(
            source_id, "fixture", source.endpoint, source.view, source.parameters,
            source.retrieved_at_utc, source.payload_sha256, json.loads(payload),
        ), len(payload), "fixture"))
    snapshots.loaded = replace(snapshots.loaded, raw_sources=tuple(captures))
    request = BaselineAnalysisRequest(
        snapshot=_selector(snapshot), simulation=_simulation(32),
        precision=_precision(32).model_copy(update={"minimum_paths": 32, "evaluation_interval_paths": 32}),
        outcome_model=_model(),
    )
    original_precision = application.run_monte_carlo_to_precision
    evidence = {}

    def precision(*args, **kwargs):
        start = perf_counter()
        result = original_precision(*args, **kwargs)
        evidence["engine_seconds"] = perf_counter() - start
        evidence["ordered_result"] = digest(mc._deterministic_value(result))
        return result

    class ExperimentService(application.ApplicationService):
        def run_baseline(self, *args, **kwargs):
            token = _INDEXED_WEEKLY.set(True)
            try:
                return super().run_baseline(*args, **kwargs)
            finally:
                _INDEXED_WEEKLY.reset(token)

    application.run_monte_carlo_to_precision = precision
    parallel._initialize_worker = worker_init
    parallel._run_worker_chunk = worker_chunk
    service = ExperimentService(application.ApplicationDependencies(
        snapshots, execution_nonce_factory=lambda: "native-valuation-experiment",
        build_revision=revision,
    ))
    store = BackgroundRunStore(folder / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(
        service, store, BackgroundRunPolicy(maximum_engine_workers_per_run=1),
    )
    proc = psutil.Process()
    started = perf_counter()
    peak = 0
    try:
        run = coordinator.ensure_baseline(request, automatic=True)
        while True:
            rss = 0
            for process in [proc, *proc.children(recursive=True)]:
                try:
                    rss += process.memory_info().rss
                except psutil.NoSuchProcess:
                    continue
            peak = max(peak, rss)
            if perf_counter() - started > 75 or peak > 1024 ** 3:
                coordinator.cancel(run.run_id)
                raise RuntimeError("synthetic job exceeded its budget")
            record = store.get(run.run_id)
            if record.status in ("completed", "failed", "cancelled"):
                assert record.status == "completed", record
                submit_to_result = perf_counter() - started
                break
            sleep(0.02)
        saved = store.result(run.run_id)
        assert saved.run.run_id == run.run_id
        assert saved.result["completed_paths"] == 32 and saved.result["incomplete_paths"] == 0
    finally:
        assert coordinator.close()
    assert not proc.children(recursive=True)
    worker_file, = folder.glob("worker-*.json")
    worker = json.loads(worker_file.read_text())
    assert len(worker["states"]) == worker["counts"]["paths"] == 32
    for candidates, slots, total, assignment in worker["audit"]:
        rows = tuple(_Candidate(pid, score, units, tuple(eligible)) for pid, score, units, eligible in candidates)
        expected = _reference_assignment(rows, tuple((i, 1) for i in range(slots)), frozenset(), None)
        assert (expected.exact_total, expected.assignment) == (total, tuple(assignment))
    receipt = {
        **evidence, "elapsed_seconds": perf_counter() - elapsed_at, "submit_seconds": submit_to_result,
        "peak_rss_mib": peak / 2**20, "request_sha256": record.request_sha256,
        "retained": digest(saved.result), "provenance": saved.result["provenance"],
        "states": digest(worker["states"]), "worker": worker["counts"],
        "stage_seconds": worker["seconds"], "worker_init": worker["init"], "oracle_jobs": len(worker["audit"]),
    }
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2), flush=True)


def main():
    if len(sys.argv) == 6 and sys.argv[1] == "job":
        _, _, name, mode, folder, revision = sys.argv
        run_job(name, mode, Path(folder), revision)
        return
    root = Path(sys.argv[1]).resolve()
    root.mkdir()
    revision = sys.argv[2]
    parity = ("ordered_result", "states", "request_sha256", "retained", "provenance")
    pair = {}
    for fixture, mode in (("frozen", "python"), ("frozen", "native"), ("nine-slot", "native"), ("nine-slot", "python")):
        folder = root / f"{fixture}-{mode}"
        folder.mkdir()
        subprocess.run([sys.executable, __file__, "job", fixture, mode, str(folder), revision],
                       check=True)
        result = json.loads((folder / "receipt.json").read_text())
        identity = tuple(result[key] for key in parity)
        if pair.setdefault(fixture, identity) != identity:
            raise AssertionError("paired analytical results, ordered state/ledger or provenance differ")


if __name__ == "__main__":
    main()
