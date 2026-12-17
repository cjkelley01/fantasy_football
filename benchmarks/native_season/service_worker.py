"""Explicit opt-in worker adapter for the synthetic service comparison only."""

import json
import os
from pathlib import Path
from time import perf_counter

from benchmarks.native_season.adapter import FIXED_POLICY, check_stop, prepare
from fantasy_football import monte_carlo_parallel as worker
from fantasy_football.evolving_state import IRPolicy
from fantasy_football.canonical.validation import validated_snapshot
from fantasy_football.monte_carlo import MonteCarloPathSummary, PathTeamOutcome, _scenario_digest
from fantasy_football.season_simulator import (
    DEFAULT_POSTSEASON_TRANSACTION_POLICY, SeasonCompletionStatus,
)

_prepared_worker = None


def measured_chunk(indices):
    mode = os.environ["FANTASYOS_NATIVE_SEASON_EXPERIMENT"]
    started = perf_counter()
    timing = {}
    if mode == "rust":
        with validated_snapshot(worker._WORKER_SNAPSHOT):
            results = native_chunk(indices, timing)
    elif mode == "python":
        results = worker._run_worker_chunk(indices)
    else:
        raise ValueError("unknown synthetic worker comparison mode")
    elapsed = perf_counter() - started
    trace = Path(os.environ["FANTASYOS_NATIVE_SEASON_TRACE"]) / f"{os.getpid()}.jsonl"
    with trace.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(dict(indices=indices, start=started, seconds=elapsed, **timing)) + "\n")
    return results


def native_chunk(indices, timing):
    global _prepared_worker
    snapshot, config, model = worker._WORKER_SNAPSHOT, worker._WORKER_CONFIG, worker._WORKER_MODEL
    stop = worker._WORKER_STOP
    stopped = None if stop is None else stop.is_set
    check_stop(stopped)
    if (config.transaction_policy != FIXED_POLICY or config.ir_policy is not IRPolicy.PROJECTION_BASED
        or config.postseason_transaction_policy != DEFAULT_POSTSEASON_TRANSACTION_POLICY
        or config.consolation_configuration is not None or config.initial_evolving_state is not None
        or config.partial_week is not None or config.effective_trades):
        raise ValueError("unsupported synthetic native execution context")

    started = perf_counter()
    if _prepared_worker is None:
        import _fantasyos_native_season
        prepared = prepare(snapshot, transaction_policy=config.transaction_policy, stop_requested=stopped)
        _prepared_worker = (snapshot, config, model, prepared.bind(_fantasyos_native_season))
    prior_snapshot, prior_config, prior_model, execution = _prepared_worker
    if prior_snapshot is not snapshot or prior_config is not config or prior_model is not model:
        raise ValueError("prepared native context no longer matches this worker job")
    timing["prepare"] = perf_counter() - started

    started = perf_counter()
    workspace, _ = worker._WORKER_PREPARATION
    from fantasy_football.player_outcomes import PreparedNormalOutcomes

    if PreparedNormalOutcomes.supports(model):
        if workspace.outcomes is None:
            workspace.outcomes = PreparedNormalOutcomes(snapshot, model, config.master_seed, prepare_index=True)
        scenarios = tuple(workspace.outcomes.generate_scenario(index) for index in indices)
    else:
        scenarios = tuple(model.generate_scenario(snapshot, master_seed=config.master_seed,
                                                  path_index=index) for index in indices)
    timing["scenarios"] = perf_counter() - started
    started = perf_counter()
    packed = execution.prepared.pack(zip(indices, scenarios, strict=True), stop_requested=stopped)
    timing["pack"] = perf_counter() - started

    started = perf_counter()
    output = execution.kernel.run(1, packed)
    timing["native_call_including_transfer"] = perf_counter() - started
    check_stop(stopped)
    if tuple(row[0] for row in output) != tuple(indices):
        raise ValueError("native worker returned a different ordered path range")
    started = perf_counter()
    summaries = []
    for (index, records, _weekly, seeds, placements), scenario in zip(output, scenarios, strict=True):
        if not seeds:
            raise ValueError(f"synthetic native comparison hit unresolved seeding for path {index}")
        seed = {team: rank for rank, team in enumerate(seeds, 1)}
        place = {team: rank for rank, team in enumerate(placements, 1)}
        outcomes = tuple(
            PathTeamOutcome(team_id, seed[i] <= snapshot.rules.championship.qualifier_count,
                            place[i], seed[i], records[i][0], records[i][3])
            for i, team_id in enumerate(execution.prepared.team_ids)
        )
        summaries.append(MonteCarloPathSummary(
            index, scenario.scenario_id, _scenario_digest(scenario, workspace.outcomes),
            SeasonCompletionStatus.COMPLETE, (), outcomes,
        ))
    timing["decode"] = perf_counter() - started
    return tuple(summaries)
