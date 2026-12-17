"""Bounded process execution for deterministic Monte Carlo path batches."""

from __future__ import annotations

import multiprocessing
import os
import pickle
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path

from fantasy_football.canonical.model import LeagueSnapshot
from fantasy_football.canonical.validation import supports_immutable_snapshot_reuse, validated_snapshot
from fantasy_football.monte_carlo import (
    MonteCarloBatchResult,
    MonteCarloCancelled,
    MonteCarloConfig,
    MonteCarloError,
    MonteCarloPathSummary,
    aggregate_monte_carlo_paths,
    monte_carlo_run_identity,
    run_monte_carlo_batch,
    run_monte_carlo_path,
    simulation_configuration_fingerprint,
)
from fantasy_football.indexed_weekly import _INDEXED_WEEKLY, _WORKER_INDEXED_PROOF
from fantasy_football.player_outcomes import PlayerOutcomeModel
from fantasy_football.spawn_preparation import SpawnPreparation


class ParallelExecutionError(MonteCarloError):
    """Raised when bounded process execution cannot preserve its contract."""


@dataclass(frozen=True, slots=True)
class ParallelExecutionConfiguration:
    worker_count: int
    paths_per_task: int
    start_method: str = "spawn"
    max_in_flight_tasks: int | None = None

    def __post_init__(self) -> None:
        for name in ("worker_count", "paths_per_task"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ParallelExecutionError(f"{name} must be a positive integer")
        if self.start_method not in multiprocessing.get_all_start_methods():
            raise ParallelExecutionError(
                f"unsupported multiprocessing start_method={self.start_method!r}"
            )
        if self.max_in_flight_tasks is not None and (
            isinstance(self.max_in_flight_tasks, bool)
            or not isinstance(self.max_in_flight_tasks, int)
            or self.max_in_flight_tasks < 1
        ):
            raise ParallelExecutionError(
                "max_in_flight_tasks must be a positive integer or None"
            )


@dataclass(frozen=True, slots=True)
class ParallelExecutionDiagnostics:
    requested_workers: int
    workers_used: int
    paths_per_task: int
    task_count: int
    submitted_path_count: int
    elapsed_seconds: float
    start_method: str
    immutable_inputs_initialized_once_per_worker: bool


@dataclass(frozen=True, slots=True)
class ParallelMonteCarloResult:
    batch: MonteCarloBatchResult
    diagnostics: ParallelExecutionDiagnostics


_WORKER_SNAPSHOT: LeagueSnapshot | None = None
_WORKER_CONFIG: MonteCarloConfig | None = None
_WORKER_MODEL: PlayerOutcomeModel | None = None
_WORKER_PREPARATION = None
_WORKER_STOP = None


def _initialize_worker(
    snapshot: LeagueSnapshot,
    config: MonteCarloConfig,
    model: PlayerOutcomeModel,
    stop_event=None,
    indexed_weekly: bool = False,
) -> None:
    global _WORKER_SNAPSHOT, _WORKER_CONFIG, _WORKER_MODEL, _WORKER_PREPARATION, _WORKER_STOP
    _WORKER_SNAPSHOT = snapshot
    _WORKER_CONFIG = config
    _WORKER_MODEL = model
    _WORKER_STOP = stop_event
    _INDEXED_WEEKLY.set(indexed_weekly)
    from fantasy_football.lineup_optimizer import prepare_lineup_optimization

    _WORKER_PREPARATION = None
    workspace = prepare_lineup_optimization(snapshot)
    # The workspace constructor above performs authoritative validation.
    proof = (snapshot, workspace) if indexed_weekly and supports_immutable_snapshot_reuse(snapshot) else None
    _WORKER_PREPARATION = workspace, proof


def _initialize_lightweight_worker(preparation, stop_event, indexed_weekly):
    global _WORKER_STOP
    _WORKER_STOP = stop_event
    try:
        snapshot, config, model = preparation.read(stop_event)
    except MonteCarloCancelled:
        # Let a submitted task report cooperative cancellation.
        return
    if (
        not isinstance(snapshot, LeagueSnapshot) or not isinstance(config, MonteCarloConfig)
        or not getattr(model, "model_id", None) or not callable(getattr(model, "generate_scenario", None))
    ):
        raise ParallelExecutionError("invalid Windows spawn preparation")
    if stop_event is None or not stop_event.is_set():
        _initialize_worker(snapshot, config, model, stop_event, indexed_weekly)


def _run_worker_chunk(
    path_indices: tuple[int, ...],
) -> tuple[MonteCarloPathSummary, ...]:
    if _WORKER_STOP is not None and _WORKER_STOP.is_set():
        raise MonteCarloCancelled
    if (
        _WORKER_SNAPSHOT is None or _WORKER_CONFIG is None or _WORKER_MODEL is None
        or _WORKER_PREPARATION is None
    ):
        raise ParallelExecutionError("Monte Carlo worker was not initialized")
    workspace, proof = _WORKER_PREPARATION
    token = _WORKER_INDEXED_PROOF.set(proof)
    try:
        with validated_snapshot(_WORKER_SNAPSHOT):
            paths = []
            for path_index in path_indices:
                if _WORKER_STOP is not None and _WORKER_STOP.is_set():
                    raise MonteCarloCancelled
                paths.append(run_monte_carlo_path(
                    _WORKER_SNAPSHOT,
                    _WORKER_CONFIG,
                    _WORKER_MODEL,
                    path_index,
                    lineup_workspace=workspace,
                )[0])
            return tuple(paths)
    finally:
        _WORKER_INDEXED_PROOF.reset(token)


def _chunks(values: tuple[int, ...], size: int) -> tuple[tuple[int, ...], ...]:
    return tuple(values[index : index + size] for index in range(0, len(values), size))


def run_monte_carlo_batch_parallel(
    snapshot: LeagueSnapshot,
    config: MonteCarloConfig,
    model: PlayerOutcomeModel,
    execution: ParallelExecutionConfiguration,
) -> ParallelMonteCarloResult:
    """Execute exact path chunks in bounded processes and reconcile in path order."""

    with ParallelMonteCarloExecutor(snapshot, config, model, execution) as executor:
        return executor.run_batch(config)


class ParallelMonteCarloExecutor:
    """Reusable bounded worker pool initialized once with immutable run inputs."""

    def __init__(
        self,
        snapshot: LeagueSnapshot,
        config: MonteCarloConfig,
        model: PlayerOutcomeModel,
        execution: ParallelExecutionConfiguration,
        *,
        stop_requested: Callable[[], bool] | None = None,
        isolate_single_worker: bool = False,
    ) -> None:
        if not isinstance(execution, ParallelExecutionConfiguration):
            raise ParallelExecutionError(
                "execution must be ParallelExecutionConfiguration"
            )
        if not getattr(model, "model_id", None) or not hasattr(model, "generate_scenario"):
            raise ParallelExecutionError("model does not satisfy PlayerOutcomeModel")
        self._lightweight_spawn = (
            os.name == "nt" and execution.start_method == "spawn"
            and os.environ.get("WAR_ROOM_LIGHTWEIGHT_SPAWN") == "true"
            and (isolate_single_worker or (
                execution.worker_count > 1 and config.path_count > execution.paths_per_task
            ))
        )
        if not self._lightweight_spawn:
            self._serialize_preparation(snapshot, config, model)
        self._snapshot = snapshot
        self._config = config
        self._model = model
        self._execution = execution
        self._pool: ProcessPoolExecutor | None = None
        self._active = False
        self._lineup_workspace = None
        self._stop_requested = stop_requested
        self._isolate_single_worker = isolate_single_worker
        self._stop_event = None
        self._indexed_weekly = _INDEXED_WEEKLY.get()
        self._preparation_dir = None

    @staticmethod
    def _serialize_preparation(snapshot, config, model):
        try:
            return pickle.dumps((snapshot, config, model), protocol=pickle.HIGHEST_PROTOCOL)
        except (pickle.PickleError, TypeError, AttributeError) as exc:
            raise ParallelExecutionError(
                "snapshot, configuration, and outcome model must be process-serializable"
            ) from exc

    def __enter__(self) -> ParallelMonteCarloExecutor:
        if self._active:
            raise ParallelExecutionError("parallel executor is already active")
        self._active = True
        path_chunks = _chunks(
            self._config.path_indices, self._execution.paths_per_task
        )
        workers = min(self._execution.worker_count, len(path_chunks))
        if workers > 1 or self._isolate_single_worker:
            context = multiprocessing.get_context(self._execution.start_method)
            self._stop_event = context.Event() if self._stop_requested is not None else None
            initializer = _initialize_worker
            initargs = (self._snapshot, self._config, self._model, self._stop_event, self._indexed_weekly)
            try:
                self._check_cancelled()
                if self._lightweight_spawn:
                    self._preparation_dir = tempfile.TemporaryDirectory(prefix="fantasyos-spawn-")
                    preparation = SpawnPreparation.write(
                        Path(self._preparation_dir.name),
                        self._serialize_preparation(self._snapshot, self._config, self._model),
                    )
                    self._check_cancelled()
                    initializer = _initialize_lightweight_worker
                    initargs = (preparation, self._stop_event, self._indexed_weekly)
                self._pool = ProcessPoolExecutor(
                    max_workers=workers, mp_context=context,
                    initializer=initializer, initargs=initargs,
                )
            except BaseException:
                self.__exit__(*sys.exc_info())
                raise
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        try:
            if self._pool is not None:
                if exc is not None and self._stop_event is not None:
                    self._stop_event.set()
                self._pool.shutdown(wait=True, cancel_futures=exc is not None)
        finally:
            self._pool = None
            self._active = False
            self._stop_event = None
            if self._preparation_dir is not None:
                self._preparation_dir.cleanup()
                self._preparation_dir = None

    def _check_cancelled(self) -> None:
        if self._stop_requested is not None and self._stop_requested():
            if self._stop_event is not None:
                self._stop_event.set()
            raise MonteCarloCancelled

    def run_batch(self, config: MonteCarloConfig) -> ParallelMonteCarloResult:
        if not self._active:
            raise ParallelExecutionError("parallel executor must be used as a context manager")
        self._check_cancelled()
        if simulation_configuration_fingerprint(
            self._snapshot, config, self._model
        ) != simulation_configuration_fingerprint(
            self._snapshot, self._config, self._model
        ):
            raise ParallelExecutionError(
                "batch configuration does not match initialized simulation identity"
            )
        if monte_carlo_run_identity(
            self._snapshot, config, self._model
        ) != monte_carlo_run_identity(
            self._snapshot, self._config, self._model
        ):
            raise ParallelExecutionError(
                "batch run identity does not match initialized executor"
            )
        if not set(config.path_indices).issubset(self._config.path_indices):
            raise ParallelExecutionError(
                "batch path range is outside initialized executor range"
            )
        path_chunks = _chunks(config.path_indices, self._execution.paths_per_task)
        workers_used = min(self._execution.worker_count, len(path_chunks))
        started = time.perf_counter()
        if workers_used == 1 and not self._isolate_single_worker:
            if self._lineup_workspace is None:
                from fantasy_football.lineup_optimizer import (
                    prepare_lineup_optimization,
                )

                self._lineup_workspace = prepare_lineup_optimization(self._snapshot)
            token = _INDEXED_WEEKLY.set(self._indexed_weekly)
            try:
                batch = run_monte_carlo_batch(
                    self._snapshot,
                    config,
                    self._model,
                    _lineup_workspace=self._lineup_workspace,
                    stop_requested=self._stop_requested,
                )
            finally:
                _INDEXED_WEEKLY.reset(token)
        else:
            if self._pool is None:
                raise ParallelExecutionError("parallel executor is not active")
            completed: list[MonteCarloPathSummary] = []
            maximum = self._execution.max_in_flight_tasks or len(path_chunks)
            if self._stop_requested is not None:
                maximum = min(maximum, workers_used)
            chunks = iter(path_chunks)
            pending = set()
            for _ in range(min(maximum, len(path_chunks))):
                pending.add(self._pool.submit(_run_worker_chunk, next(chunks)))
            while pending:
                done, pending = wait(
                    pending, timeout=0.1 if self._stop_requested is not None else None,
                    return_when=FIRST_COMPLETED,
                )
                self._check_cancelled()
                for future in done:
                    completed.extend(future.result())
                    try:
                        path_chunk = next(chunks)
                    except StopIteration:
                        continue
                    pending.add(self._pool.submit(_run_worker_chunk, path_chunk))
            batch = aggregate_monte_carlo_paths(
                self._snapshot, config, self._model, tuple(completed)
            )
        elapsed = time.perf_counter() - started
        return ParallelMonteCarloResult(
            batch,
            ParallelExecutionDiagnostics(
                self._execution.worker_count,
                workers_used,
                self._execution.paths_per_task,
                len(path_chunks),
                config.path_count,
                elapsed,
                self._execution.start_method,
                True,
            ),
        )
