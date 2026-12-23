"""Opt-in decision diagnostics. Output stays outside analytical DTOs and stores."""

import json
import logging
import os
from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps
from time import perf_counter_ns, thread_time_ns

LOGGER = logging.getLogger(__name__)
CONTRACT = "fantasyos.decision-performance.v1"
PHASES = (
    "admission",
    "source_load",
    "source_verification",
    "input_preparation",
    "candidate_generation",
    "candidate_and_feasibility",
    "feasibility_eligibility",
    "current_week_valuation",
    "remaining_season_valuation",
    "simulation_baseline",
    "simulation_hypothetical",
    "retention",
    "result_retrieval",
)
_CURRENT = ContextVar("decision_performance", default=None)
_SINK = ContextVar("decision_performance_sink", default=None)


_COOPERATIVE_STOP = ContextVar("decision_performance_stop", default=None)


def cooperative_stop(check):
    from contextlib import contextmanager

    @contextmanager
    def scoped():
        token = _COOPERATIVE_STOP.set(check)
        try:
            yield
        finally:
            _COOPERATIVE_STOP.reset(token)

    return scoped()


def checkpoint():
    check = _COOPERATIVE_STOP.get()
    if check is not None:
        check()


def enabled():
    return _SINK.get() is not None or os.getenv("FANTASYOS_DECISION_PERFORMANCE") == "1"


def capture(sink: Callable):
    """Capture records for an offline replay with an explicitly supplied sink."""
    from contextlib import contextmanager

    @contextmanager
    def collecting():
        token = _SINK.set(sink)
        try:
            yield
        finally:
            _SINK.reset(token)

    return collecting()


def annotate(**metadata):
    current = _CURRENT.get()
    if current is not None:
        current["metadata"].update(metadata)


def _emit(current, sink):
    try:
        if sink is None:
            LOGGER.info("%s", json.dumps(current, sort_keys=True))
        else:
            sink(current)
    except Exception:  # noqa: BLE001, S110
        # A diagnostic outlet must never alter request or worker success.
        pass


def observed(workflow, mode):
    def decorate(function):
        @wraps(function)
        def run(*args, **kwargs):
            if _CURRENT.get() is not None or not enabled():
                return function(*args, **kwargs)
            current = {
                "contract": CONTRACT,
                "workflow": workflow,
                "mode": mode,
                "metadata": {},
                "phases": {},
                "status": "returned",
                "_stack": [],
            }
            token = _CURRENT.set(current)
            start, cpu = perf_counter_ns(), thread_time_ns()
            try:
                return function(*args, **kwargs)
            except BaseException:
                current["status"] = "raised"
                raise
            finally:
                current["total_wall_ns"] = perf_counter_ns() - start
                current["calling_thread_cpu_ns"] = thread_time_ns() - cpu
                del current["_stack"]
                current["unattributed_wall_ns"] = max(
                    0,
                    current["total_wall_ns"]
                    - sum(
                        item["exclusive_wall_ns"] for item in current["phases"].values()
                    ),
                )
                current["unobserved_phases"] = [
                    name for name in PHASES if name not in current["phases"]
                ]
                current["process_peak_bytes"] = None
                current["child_process_peak_bytes"] = None
                current["phase_clock_scope"] = "same_thread_monotonic_nested"
                _CURRENT.reset(token)
                _emit(current, _SINK.get())

        return run

    return decorate


def queued(function, *args, **kwargs):
    """Capture monotonic queue delay across the existing executor thread boundary."""
    admitted = perf_counter_ns()
    sink = _SINK.get()

    @observed("background_run", "worker")
    def execute():
        annotate(queue_delay_ns=perf_counter_ns() - admitted)
        return function(*args, **kwargs)

    def worker():
        token = _SINK.set(sink)
        try:
            return execute()
        finally:
            _SINK.reset(token)

    return worker


def measured(name):
    def decorate(function):
        @wraps(function)
        def run(*args, **kwargs):
            return measure_call(name, function, *args, **kwargs)

        return run

    return decorate


def measure_call(name, function, /, *args, **kwargs):
    checkpoint()
    current = _CURRENT.get()
    if current is None:
        return function(*args, **kwargs)
    stack = current["_stack"]
    stack.append(0)
    started = perf_counter_ns()
    completed = False
    try:
        value = function(*args, **kwargs)
        completed = True
        checkpoint()
        return value
    finally:
        elapsed = perf_counter_ns() - started
        child_time = stack.pop()
        if stack:
            stack[-1] += elapsed
        phase = current["phases"].setdefault(
            name,
            {"inclusive_wall_ns": 0, "exclusive_wall_ns": 0, "calls": 0, "returned": 0},
        )
        phase["exclusive_wall_ns"] += max(0, elapsed - child_time)
        phase["inclusive_wall_ns"] += elapsed
        phase["calls"] += 1
        phase["returned"] += completed
