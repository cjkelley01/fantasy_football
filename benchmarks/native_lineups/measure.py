"""Bounded Windows/CPython native feasibility measurement."""
import json
import random
import statistics
import sys
from threading import Event, Thread
from time import perf_counter

import psutil

from fantasy_football.exact_scores import score_units
from fantasy_football.lineup_optimizer import (
    _Candidate, _native_unlimited_assignment, _reference_assignment,
    prepare_lineup_optimization,
)
from tests.test_indexed_weekly import _weekly_fixture
from tests.test_season_simulator import _fourteen_team_postseason_snapshot, _snapshot


def candidate(pid, points, slots):
    return _Candidate(pid, points, score_units(points), tuple(slots))


def frozen():
    jobs = []
    for snapshot in (_snapshot(), _fourteen_team_postseason_snapshot(), _weekly_fixture()[0]):
        prepared = prepare_lineup_optimization(snapshot)
        for week in range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1):
            for team in snapshot.teams:
                rows = prepared.team_roster(snapshot.roster_entries, team.team_id)
                candidates = []
                for row in rows:
                    player = prepared.players[row.player_id]
                    record = prepared.week_records[week][row.player_id]
                    eligible = tuple(i for i, slot in enumerate(prepared.slots)
                                     if slot.lineup_slot_id in player.eligible_lineup_slot_ids)
                    if eligible and record.projected_lineup_available and row.lineup_slot_id not in prepared.reserve_slot_ids:
                        candidates.append(candidate(row.player_id, record.effective_projection, eligible))
                jobs.append((tuple(candidates), len(prepared.slots)))
    return jobs


def full_lineups():
    rng = random.Random(2913)
    # QB, RB, RB, WR, WR, TE, FLEX, DST, K with position-specific depth.
    groups = [((0,), 2), ((1, 2, 6), 4), ((3, 4, 6), 5),
              ((5, 6), 3), ((7,), 1), ((8,), 1)]
    return [
        (tuple(candidate(i + 1, round(rng.uniform(-4, 35), 2), eligible)
               for i, eligible in enumerate(slot for slot, size in groups for _ in range(size))), 9)
        for _ in range(192)
    ]


def adversarial():
    rng = random.Random(34)
    cases = [
        ((), 0),
        ((candidate(-2, 0.0, (0,)), candidate(1, -0.0, (0,))), 1),
        ((candidate(3, sys.float_info.max, (0,)), candidate(4, 5e-324, (1,))), 2),
        ((candidate(3, -sys.float_info.max, (0,)), candidate(4, 5e-324, (1,))), 2),
        ((candidate(1, 1.0, (0,)),), 13),
    ]
    for _ in range(64):
        count = rng.randrange(1, 6)
        rows = tuple(candidate(i + 1, rng.choice((-2.0, 0.0, 1.0, 1.5)),
                               (j for j in range(count) if rng.choice((True, False))))
                     for i in range(rng.randrange(8)))
        cases.append((tuple(reversed(rows)), count))
    return cases


def main():
    process = psutil.Process()
    initial_rss = process.memory_info().rss
    stop = Event()
    samples = []

    def sample():
        while not stop.is_set():
            samples.append(process.memory_info().rss)
            stop.wait(0.01)

    sampler = Thread(target=sample, daemon=True)
    sampler.start()
    try:
        if "--python-only" in sys.argv:
            for jobs in (frozen(), full_lineups()):
                for _ in range(5):
                    tuple(_native_unlimited_assignment(*job) for job in jobs)
            print(json.dumps({"python_only_peak_rss_mib": max(samples, default=initial_rss) / 2**20}))
            return

        start = perf_counter()
        from kernel import complete_fallbacks, pack, solve_batch, unpack
        import_seconds = perf_counter() - start

        def compare(jobs, independent=False):
            p = pack(jobs)
            native = complete_fallbacks(jobs, p[2], unpack(len(jobs), p[1], solve_batch(*p[0])))
            python = tuple(_native_unlimited_assignment(*job) for job in jobs)
            assert native == python
            if independent:
                oracle = tuple(
                    _reference_assignment(rows, tuple((i, 1) for i in range(n)), frozenset(), None)
                    for rows, n in jobs
                )
                assert native == oracle
            return len(p[2])

        cold = pack([((candidate(1, 2.0, (0,)),), 1)])
        started = perf_counter()
        solve_batch(*cold[0])
        compile_seconds = perf_counter() - started
        assert solve_batch.nopython_signatures
        frozen_jobs = frozen()
        shaped = full_lineups()
        adversarial_jobs = adversarial()
        adversarial_fallbacks = compare(adversarial_jobs, independent=True)
        workloads = {}
        for name, jobs in (("frozen", frozen_jobs), ("nine_slot", shaped)):
            fallback = compare(jobs, independent=True)
            measurements = []
            for repeat in range(5):
                def python():
                    start = perf_counter()
                    result = tuple(_native_unlimited_assignment(*job) for job in jobs)
                    return result, perf_counter() - start

                def native():
                    start = perf_counter()
                    vectors, meta, declined = pack(jobs)
                    packed = perf_counter()
                    raw = solve_batch(*vectors)
                    executed = perf_counter()
                    decoded = unpack(len(jobs), meta, raw)
                    decoded_at = perf_counter()
                    result = complete_fallbacks(jobs, declined, decoded)
                    finished = perf_counter()
                    return result, (packed - start, executed - packed, decoded_at - executed,
                                    finished - decoded_at, finished - start)

                if repeat % 2:
                    nr, phases = native()
                    pr, baseline = python()
                else:
                    pr, baseline = python()
                    nr, phases = native()
                assert pr == nr
                measurements.append((baseline, *phases))
            workloads[name] = {
                "jobs": len(jobs), "fallback": fallback,
                "samples_seconds": measurements,
                "median_seconds": dict(zip(
                    ("python", "pack", "native", "unpack", "fallback", "native_total"),
                    map(statistics.median, zip(*measurements)), strict=True,
                )),
            }
    finally:
        stop.set()
        sampler.join()
    print(json.dumps({
        "workloads": workloads, "adversarial_exact_jobs": len(adversarial_jobs),
        "adversarial_fallbacks": adversarial_fallbacks,
        "cold_import_seconds": import_seconds, "cold_compile_seconds": compile_seconds,
        "initial_rss_mib": initial_rss / 2**20,
        "sampled_peak_rss_mib": max(samples) / 2**20,
    }, indent=2))


if __name__ == "__main__":
    main()
