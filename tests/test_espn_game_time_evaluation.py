from math import log, pi, sqrt
from types import SimpleNamespace

import pytest

from fantasy_football import espn_game_time_evaluation as evaluation
from fantasy_football.app.automatic_baseline import automatic_baseline_request
from fantasy_football.outcome_distribution_research import _Observation
from tests.test_espn_benchmark_preflight import _fixture, _pin


def test_production_comparator_uses_exact_normal_for_signed_and_explicit_zero_forecasts():
    rows = (
        _Observation(2025, 8, 1, 1, -5.0, -5.0, False),
        _Observation(2025, 8, 2, 1, 0.0, 0.0, False),
    )
    request = automatic_baseline_request(
        SimpleNamespace(
            snapshot_id="test", league_id=77, season=2026, canonical_sha256="a" * 64
        )
    )
    assert evaluation._INCUMBENT.base_stddev == request.outcome_model.base_stddev_points
    assert (
        evaluation._INCUMBENT.projection_scale == request.outcome_model.projection_scale
    )
    for row, sigma in zip(rows, (5.0, 4.0), strict=True):
        mean, crps, nll, pit, zero, quantile, *_ = evaluation._normal_metrics(row, ())
        assert mean == row.projection and pit == 0.5 and zero == 0.0
        assert crps == pytest.approx(sigma * (sqrt(2 / pi) - 1 / sqrt(pi)))
        assert nll == pytest.approx(log(sigma * sqrt(2 * pi)))
        assert quantile(0.9) > mean
    summary = evaluation._metrics((), rows, evaluation._normal_metrics)
    assert summary["mae"] == 0 and summary["zero_brier"] == 0.5


def test_staged_evaluation_only_fits_2024_and_freezes_the_validation_selection(
    monkeypatch,
):
    dataset = _fixture()
    # Use a synthetic low-count cohort to exercise orchestration, not the review floor.
    dataset_id = _pin(dataset)
    original = evaluation.inventory_saved_benchmark
    observed = []

    def inspect(data, pinned):
        return {**original(data, pinned), "passes_proposed_pair_floor": True}

    def metrics(training, rows, candidate_ids):
        observed.append(
            (
                {(row.season, row.week) for row in training},
                {(row.season, row.week) for row in rows},
                candidate_ids,
            )
        )
        coverage = {80: {"coverage": 0.8}, 90: {"coverage": 0.9}}
        return {
            "production_normal": {"mean_crps": 3, "intervals": coverage},
            **{
                key: {"mean_crps": 2 + index, "intervals": coverage}
                for index, key in enumerate(candidate_ids)
            },
        }

    monkeypatch.setattr(evaluation, "inventory_saved_benchmark", inspect)
    monkeypatch.setattr(evaluation, "_evaluate", metrics)
    review = evaluation.evaluate_validation(dataset, dataset_id)
    report = evaluation.evaluate_restricted_final(dataset, review)
    assert len(observed) == 2
    train = {(2024, week) for week in (1, 8, 14, 17)}
    assert observed[0] == (
        train,
        {(2025, 1), (2025, 8)},
        tuple(sorted(evaluation._CANDIDATES)),
    )
    assert observed[1] == (
        train,
        {(2025, 14), (2025, 17)},
        (review.selected_candidate,),
    )
    assert (
        report["untouched_holdout"] is False and report["promotion_eligible"] is False
    )
    dataset["rows"][0]["actual_score"] = 1000
    with pytest.raises(ValueError, match="identity"):
        evaluation.evaluate_restricted_final(dataset, review)


def test_small_saved_cohort_does_not_enter_any_candidate_stage():
    dataset = _fixture()
    dataset_id = _pin(dataset)
    with pytest.raises(ValueError, match="pair floor"):
        evaluation.evaluate_validation(dataset, dataset_id)
    with pytest.raises(ValueError, match="No validation candidate"):
        evaluation.evaluate_restricted_final(
            dataset, evaluation.ValidationReview(dataset_id, None, {})
        )


def test_bounded_candidates_reuse_existing_metrics_on_synthetic_scores():
    training = tuple(
        _Observation(2024, 1, player, 1, 12.0, 10.0 + player / 10, False)
        for player in range(1, 8)
    )
    targets = tuple(
        _Observation(2025, 1, player, 1, 12.0 + player / 100, 10.0, False)
        for player in range(1, 4)
    )
    metrics = evaluation._evaluate(
        training, targets, tuple(sorted(evaluation._CANDIDATES))
    )
    assert set(metrics) == {"production_normal", *evaluation._CANDIDATES}
    assert all(result["pairs"] == len(targets) for result in metrics.values())
    assert all(
        sum(result["pit_histogram_10"]) == len(targets) for result in metrics.values()
    )


def test_subgroup_and_paired_metrics_preserve_exact_scores():
    targets = (
        _Observation(2025, 1, 1, 1, 0.0, 2.0, False),
        _Observation(2025, 1, 2, 2, 3.0, 1.0, False),
        _Observation(2025, 8, 1, 1, 5.0, 5.0, False),
    )
    exact = [evaluation._normal_metrics(row, ())[1] for row in targets]
    reference = [value + 1 for value in exact]
    report = evaluation._metrics(
        (), targets, evaluation._normal_metrics, reference=reference
    )
    assert report["mean_crps"] == pytest.approx(sum(exact) / 3)
    assert report["position_metrics"][1]["mae"] == 1
    assert report["position_metrics"][1]["rmse"] == pytest.approx(sqrt(2))
    assert report["position_metrics"][1]["mean_error"] == -1
    assert report["position_metrics"][2]["mean_error"] == 2
    assert report["position_metrics"][1]["intervals"][80]["coverage"] == 1
    assert report["paired_crps"]["absolute_improvement"] == pytest.approx(1)
    assert report["paired_crps"]["relative_improvement"] == pytest.approx(
        1 / (sum(reference) / 3)
    )
    assert report["paired_week_crps"]["2025-1"]["pairs"] == 2
    assert report["paired_week_crps"]["2025-8"][
        "challenger_minus_incumbent_crps"
    ] == pytest.approx(-1)
    assert report["paired_uncertainty"]["status"] == "inconclusive"
    assert report["paired_uncertainty"]["game_groups"] is None
    assert report["elapsed_wall_seconds"] >= 0
    assert evaluation._paired_summary([1.0], [0.0])["relative_improvement"] is None


def test_game_sensitivity_reports_grouped_leave_out_and_incomplete_mapping():
    rows = (
        _Observation(2025, 1, 1, 1, 0.0, 0.0, False),
        _Observation(2025, 1, 2, 1, 0.0, 0.0, False),
        _Observation(2025, 1, 3, 1, 0.0, 0.0, False),
    )
    groups = {(2025, 1, 1): "A", (2025, 1, 2): "A", (2025, 1, 3): "B"}
    report = evaluation._game_sensitivity(rows, [2, 4, 1], [1, 1, 2], groups)
    assert report["game_groups"] == 2
    assert report["leave_one_game_out_min"] == -1
    assert report["leave_one_game_out_max"] == 2
    assert report["confidence_interval"] is None
    del groups[(2025, 1, 3)]
    assert (
        evaluation._game_sensitivity(rows, [2, 4, 1], [1, 1, 2], groups)["status"]
        == "inconclusive"
    )
