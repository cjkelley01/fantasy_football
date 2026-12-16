"""Isolated experiment. Install hooks only inside a disposable spawn worker."""
from collections import Counter
from copy import copy
from time import perf_counter

from fantasy_football import automatic_rosters as automatic
from fantasy_football import lineup_optimizer as lineup


def instrument(enabled):
    counts = Counter()
    elapsed = Counter()
    original_value = automatic._owned_projected_value
    original_lineup = automatic.optimize_candidate_lineup
    python_solve = lineup._native_unlimited_assignment
    backend = None
    audit = []

    def solve_native(jobs):
        nonlocal backend
        if backend is None:
            start = perf_counter()
            import kernel
            backend = kernel
            elapsed["import"] += perf_counter() - start
        start = perf_counter()
        arrays, metadata, fallback = backend.pack(jobs)
        packed = perf_counter()
        cold = not backend.solve_batch.nopython_signatures
        answer = backend.solve_batch(*arrays) if metadata else ((), ())
        solved = perf_counter()
        results = backend.unpack(len(jobs), metadata, answer)
        decoded = perf_counter()
        results = backend.complete_fallbacks(jobs, fallback, results)
        elapsed.update({
            "packing": packed - start, "jit" if cold and metadata else "compiled": solved - packed,
            "decoding": decoded - solved, "python_fallback": perf_counter() - decoded,
        })
        counts["batch_jobs"] += len(jobs)
        counts[f"batch_size_{len(jobs)}"] += 1
        counts["native_jobs"] += len(metadata)
        counts["fallback_jobs"] += len(fallback)
        return results

    def value(snapshot, owned, first_week, workspace):
        started = perf_counter()
        counts["valuations"] += 1
        key = first_week, tuple(sorted(owned))
        try:
            if key in workspace.projected_values:
                counts["valuation_hits"] += 1
                return original_value(snapshot, owned, first_week, workspace)

            counts["valuation_misses"] += 1
            planned = ()

            def observe(candidates, slots):
                counts["solver_misses"] += 1
                counts["candidates"] += len(candidates)
                counts[f"slot_count_{slots}"] += 1
                return python_solve(candidates, slots)

            if enabled and len(workspace.slots) >= 7 and snapshot.final_simulation_week > first_week:
                plan_start = perf_counter()
                shadow = copy(workspace)
                shadow.candidate_cache = workspace.candidate_cache.copy()
                shadow.projection_profiles = workspace.projection_profiles.copy()
                jobs = []

                def discover(candidates, slots):
                    jobs.append((tuple(candidates), slots))
                    return lineup._State(0, (None,) * slots)

                # The same lookup and insertion sequence runs on an isolated LRU.
                # Its placeholder results are discarded before authoritative replay.
                lineup._native_unlimited_assignment = discover
                for week in range(first_week, snapshot.final_simulation_week + 1):
                    original_lineup(snapshot, week, key[1], workspace=shadow)
                elapsed["planning"] += perf_counter() - plan_start
                if len(jobs) >= 2:
                    results = solve_native(jobs)
                    planned = tuple(zip(jobs, results, strict=True))

            pending = iter(planned)

            def replay(candidates, slots):
                if not planned:
                    return observe(candidates, slots)
                job, result = next(pending)
                if job != (tuple(candidates), slots):
                    raise AssertionError("planned lineup miss differs from the real cache miss")
                counts["solver_misses"] += 1
                counts["candidates"] += len(candidates)
                counts[f"slot_count_{slots}"] += 1
                audit.append((
                    tuple((c.player_id, c.projection, c.exact_projection, c.eligible_slot_indices)
                          for c in candidates), slots, result.exact_total, result.assignment,
                ))
                return result

            def counted(*args, **kwargs):
                ws = kwargs["workspace"]
                before = ws.candidate_hits
                misses = counts["solver_misses"]
                result = original_lineup(*args, **kwargs)
                if ws.candidate_hits != before:
                    counts["lineup_key_hits"] += 1
                elif counts["solver_misses"] == misses:
                    counts["projection_profile_hits"] += 1
                return result

            lineup._native_unlimited_assignment = replay
            automatic.optimize_candidate_lineup = counted
            result = original_value(snapshot, owned, first_week, workspace)
            if next(pending, None) is not None:
                raise AssertionError("unused planned lineup miss")
            return result
        finally:
            lineup._native_unlimited_assignment = python_solve
            automatic.optimize_candidate_lineup = original_lineup
            elapsed["valuation_total"] += perf_counter() - started

    automatic._owned_projected_value = value
    return counts, elapsed, audit
