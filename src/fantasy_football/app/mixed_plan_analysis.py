"""Admission and paired evaluation for exact ordered full-week plans."""

from dataclasses import replace
from time import monotonic

from ..monte_carlo import MonteCarloCancelled, run_monte_carlo_batch
from ..scenario_evaluator import (
    CompletedManualScenario,
    compare_completed_scenario_batches,
)
from .decision_performance import annotate, measure_call, measured
from .service import ApplicationServiceError
from .transaction_plan import (
    _checked_digest,
    _impact,
    _prepare_plan,
    _replay,
    _supports_analysis,
)

MAX_PLAN_PATHS = 100
MAX_PLAN_SECONDS = 30


@measured("input_preparation")
def prepare_exact_plan(service, request, loaded):
    evidence = request.mixed_plan
    plan = evidence.plan
    config = request.simulation
    failed = evidence.failed_claim_index
    if (
        request.snapshot != plan.snapshot
        or plan.discover
        or not service.build.build_revision
        or evidence.build != service.build
        or request.scenario.scenario_id != evidence.checked_plan_sha256
        or request.scenario.changes
        or request.scenario.effective_trades
        or request.scenario.protected_players
        or config.use_observed_current_week_lineup
        or config.ir_policy != "projection_based"
        or config.waiver_boundary != "modeled_weekly_v1"
        or not config.require_complete
        or not config.reject_incomplete_valuations
        or config.path_count > MAX_PLAN_PATHS
        or (
            failed is not None
            and (failed >= len(plan.actions) or plan.actions[failed].kind != "waiver")
        )
    ):
        raise ApplicationServiceError(
            "mixed_plan_request_invalid",
            "invalid_request",
            "Submit the exact checked plan and branch under the supported full-week analysis configuration.",
        )
    snapshot = loaded.snapshot
    if not _supports_analysis(snapshot):
        raise ApplicationServiceError(
            "mixed_plan_boundary_unsupported",
            "unsupported_configuration",
            "The observed-lineup or partial-week executor cannot accept edited initial rosters.",
        )
    initial, partial, timing, projections, verify = _prepare_plan(service, plan, loaded)
    final, teams, steps, complete = _replay(
        snapshot,
        initial,
        plan.requesting_team_id,
        plan.actions,
        timing,
        partial.evidence,
        projections,
        failed_index=failed,
    )
    if (
        not complete
        or tuple(step["state_sha256"] for step in steps)
        != evidence.ordered_state_sha256
        or _checked_digest(loaded, plan, initial, steps, failed)
        != evidence.checked_plan_sha256
    ):
        raise ApplicationServiceError(
            "mixed_plan_check_mismatch",
            "unsupported_configuration",
            "The selected branch is blocked, incomplete or differs from the checked states.",
        )
    simulation = service._simulation(config, loaded=loaded)
    if simulation.partial_week is not None:
        raise ApplicationServiceError(
            "mixed_plan_boundary_unsupported",
            "unsupported_configuration",
            "Only the full-week projected-optimal lineup policy is supported.",
        )
    verify()
    assumptions = (
        "Existing full-week projected-optimal lineup and future roster policies apply to both sides.",
        "Comparison is conditional on the exact ordered plan at the saved pregame boundary.",
        "All nominated waiver claims are assumed successful."
        if failed is None
        else f"Waiver claim on action {failed + 1} fails. Its linked drop is skipped; other claims are assumed successful.",
        "Trade approval is hypothetical. Waiver and trade acceptance probabilities are unavailable.",
    )
    # Roster transitions and ledger were applied in order by the checker. The
    # comparison receives the completed state directly, without M4 completion.
    completed = CompletedManualScenario(
        request.scenario.scenario_id,
        evidence.checked_plan_sha256,
        snapshot.snapshot_id,
        final,
        (),
        (),
        (),
        (),
        tuple(sorted(teams)),
        assumptions,
    )
    return initial, completed, simulation, projections, steps


def execute_exact_plan(service, request, *, stop_requested, time_budget):
    deadline = monotonic() + min(time_budget, MAX_PLAN_SECONDS)

    def stop():
        if stop_requested():
            return True
        if monotonic() >= deadline:
            raise ApplicationServiceError(
                "mixed_plan_time_budget",
                "resource_exhausted",
                "The paired comparison reached its time budget before completion.",
            )
        return False

    if stop():
        raise MonteCarloCancelled
    loaded = service._load(request.snapshot)
    initial, completed, simulation, projections, steps = prepare_exact_plan(
        service, request, loaded
    )
    precision = service._precision(request.precision)
    model = service._model(request.outcome_model)
    impacts = tuple(
        _impact(
            loaded.snapshot,
            initial,
            completed.state,
            completed.affected_team_ids,
            projections,
            deadline,
            set(completed.affected_team_ids),
        )
    )
    baseline = measure_call(
        "simulation_baseline",
        run_monte_carlo_batch,
        loaded.snapshot,
        replace(simulation, initial_evolving_state=initial),
        model,
        stop_requested=stop,
    )
    annotate(baseline_paths=len(baseline.paths))
    hypothetical = measure_call(
        "simulation_hypothetical",
        run_monte_carlo_batch,
        loaded.snapshot,
        replace(simulation, initial_evolving_state=completed.state),
        model,
        stop_requested=stop,
    )
    annotate(hypothetical_paths=len(hypothetical.paths))
    result = compare_completed_scenario_batches(
        loaded.snapshot,
        initial,
        completed,
        baseline,
        hypothetical,
        precision,
    )
    if stop():
        raise MonteCarloCancelled
    return service._manual_scenario_result(loaded, request, result).model_copy(
        update={
            "mixed_plan_impacts": impacts,
            "mixed_plan_state_sha256": tuple(step["state_sha256"] for step in steps),
        }
    )
