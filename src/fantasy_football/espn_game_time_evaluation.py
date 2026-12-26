"""Offline staged ESPN benchmark. No retrieval, runtime dispatch or promotion."""

import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from math import exp, log, pi, sqrt
from statistics import NormalDist, fmean
from time import perf_counter

from .espn_benchmark_preflight import PARTITIONS, inventory_saved_benchmark
from .outcome_distribution_research import (
    DEFAULT_CANDIDATES,
    EvidencePolicy,
    ResearchConfiguration,
    TemporalSplit,
    _crps,
    _forecast,
    _mean,
    _negative_log_score,
    _Observation,
    _pit,
    _quantile,
)
from .player_outcomes import ProvisionalNormalModel

# Pinned to the existing shared automatic baseline. No fit or variance floor.
_INCUMBENT = ProvisionalNormalModel(base_stddev=4.0, projection_scale=0.2)
_CONFIG = ResearchConfiguration(
    EvidencePolicy.INCLUDE_UNVERIFIED_EXPLORATORY,
    TemporalSplit(2025, 1),
    (5.0, 15.0),
    100,
    500,
    500,
    100.0,
    0.25,
    101,
)
_CANDIDATES = {
    item.candidate_id: item
    for item in DEFAULT_CANDIDATES
    if item.candidate_id
    in (
        "projection_empirical_residual",
        "position_projection_hybrid_empirical_partial_pooling",
    )
}


@dataclass(frozen=True, slots=True)
class ValidationReview:
    dataset_sha256: str
    selected_candidate: str | None
    metrics: dict
    population: dict | None = None
    elapsed_wall_seconds: float | None = None


def _partition(dataset, periods):
    return tuple(
        sorted(
            (
                _Observation(
                    row["season"],
                    row["scoring_week"],
                    row["player_id"],
                    row["position_id"],
                    float(row["raw_projection"]),
                    float(row["actual_score"]),
                    False,
                )
                for row in dataset["rows"]
                if (row["season"], row["scoring_week"]) in periods
                and row["eligible_unverified_exploratory_pair"]
                and row["raw_projection"] is not None
                and row["actual_score"] is not None
                and row["policy_imputed_projection"] is None
            ),
            key=lambda row: (row.season, row.week, row.player_id),
        )
    )


def _normal_metrics(observation, _training):
    mean = observation.projection
    sigma = _INCUMBENT.base_stddev + _INCUMBENT.projection_scale * abs(mean)
    standard = NormalDist()
    z = (observation.actual - mean) / sigma
    density = exp(-z * z / 2) / sqrt(2 * pi)
    crps = sigma * (z * (2 * standard.cdf(z) - 1) + 2 * density - 1 / sqrt(pi))
    nll = log(sigma) + log(2 * pi) / 2 + z * z / 2
    return (
        mean,
        crps,
        nll,
        standard.cdf(z),
        0.0,
        NormalDist(mean, sigma).inv_cdf,
        False,
        False,
    )


def _candidate_metrics(candidate, observation, training):
    forecast, fallback, sparse = _forecast(candidate, observation, training, _CONFIG)
    return (
        _mean(forecast),
        _crps(forecast, observation.actual),
        _negative_log_score(forecast, observation.actual),
        _pit(forecast, observation.actual),
        forecast.zero_probability,
        lambda p: _quantile(forecast, p),
        fallback,
        sparse,
    )


def _order_diagnostic(rows, means):
    groups = {}
    for row, mean in zip(rows, means, strict=True):
        groups.setdefault((row.season, row.week, row.position_id), []).append(
            (row, mean)
        )
    counts = Counter()
    for group in groups.values():
        for i, (first, first_mean) in enumerate(group):
            for second, second_mean in group[i + 1 :]:
                if first.projection == second.projection or first_mean == second_mean:
                    counts["forecast_tie"] += 1
                elif (first.projection > second.projection) != (
                    first_mean > second_mean
                ):
                    counts["reversed"] += 1
                    if first.actual == second.actual:
                        counts["actual_tie"] += 1
                    elif (first_mean > second_mean) == (first.actual > second.actual):
                        counts["candidate_order_correct"] += 1
                    else:
                        counts["espn_order_correct"] += 1
    return dict(counts)


def _paired_summary(scores, reference):
    difference = fmean(
        value - base for value, base in zip(scores, reference, strict=True)
    )
    baseline = fmean(reference)
    return {
        "pairs": len(scores),
        "challenger_minus_incumbent_crps": difference,
        "absolute_improvement": -difference,
        "relative_improvement": -difference / baseline if baseline > 0 else None,
    }


def _game_sensitivity(rows, scores, reference, game_groups):
    # The caller must independently verify the game mapping against source evidence.
    # This diagnostic never affects candidate eligibility.
    if not game_groups:
        return {"status": "unavailable", "reason": "No reviewed game mapping supplied."}
    groups = {}
    membership = []
    for row, score, base in zip(rows, scores, reference, strict=True):
        game = game_groups.get((row.season, row.week, row.player_id))
        if type(game) is not str or not game:
            return {"status": "inconclusive", "reason": "Incomplete game mapping."}
        membership.append((row.season, row.week, row.player_id, game))
        groups.setdefault((row.season, row.week, game), []).append(score - base)
    if len(groups) < 2:
        return {"status": "inconclusive", "game_groups": len(groups)}
    total = sum(sum(group) for group in groups.values())
    leave_out = [
        (total - sum(group)) / (len(rows) - len(group)) for group in groups.values()
    ]
    return {
        "status": "descriptive",
        "game_groups": len(groups),
        "leave_one_game_out_min": min(leave_out),
        "leave_one_game_out_max": max(leave_out),
        "confidence_interval": None,
        "matched_group_mapping_sha256": sha256(
            json.dumps(sorted(membership), separators=(",", ":")).encode()
        ).hexdigest(),
    }


def _metrics(
    training, rows, measure, *, reference=None, score_output=None, game_groups=None
):
    started = perf_counter()
    errors, crps, log_scores, zero_errors, means = [], [], [], [], []
    pit = [0] * 10
    widths = {level: [] for level in (50, 80, 90)}
    covered, tails, fallbacks, support = Counter(), Counter(), Counter(), Counter()
    weeks = {}
    positions = Counter()
    position_details = {}
    paired_weeks = {}
    for index, row in enumerate(rows):
        mean, score, nll, probability, zero, quantile, pooled, sparse = measure(
            row, training
        )
        means.append(mean)
        errors.append(mean - row.actual)
        crps.append(score)
        group = position_details.setdefault(
            row.position_id,
            {
                "errors": [],
                "crps": [],
                "widths": {level: [] for level in widths},
                "covered": Counter(),
            },
        )
        group["errors"].append(mean - row.actual)
        group["crps"].append(score)
        if reference is not None:
            pair = paired_weeks.setdefault((row.season, row.week), ([], []))
            pair[0].append(score)
            pair[1].append(reference[index])
        log_scores.append(nll)
        zero_errors.append((zero - (row.actual == 0)) ** 2)
        pit[min(9, int(probability * 10))] += 1
        for level, interval_widths in widths.items():
            tail = (100 - level) / 200
            low, high = quantile(tail), quantile(1 - tail)
            interval_widths.append(high - low)
            covered[level] += low <= row.actual <= high
            group["widths"][level].append(high - low)
            group["covered"][level] += low <= row.actual <= high
        tails["below_p10"] += row.actual < quantile(0.1)
        tails["above_p90"] += row.actual > quantile(0.9)
        fallbacks["pooled"] += pooled
        fallbacks["sparse_partial_pooling"] += sparse
        positions[row.position_id] += 1
        band = (
            "below_5"
            if row.projection < 5
            else "5_to_15"
            if row.projection < 15
            else "15_plus"
        )
        support[band] += 1
        weeks.setdefault((row.season, row.week), []).append(score)
    if score_output is not None:
        score_output.extend(crps)
    result = {
        "pairs": len(rows),
        "mae": fmean(abs(error) for error in errors),
        "rmse": sqrt(fmean(error * error for error in errors)),
        "mean_error": fmean(errors),
        "mean_crps": fmean(crps),
        "mean_log_score": fmean(log_scores),
        "zero_brier": fmean(zero_errors),
        "pit_histogram_10": pit,
        "intervals": {
            level: {
                "coverage": covered[level] / len(rows),
                "mean_width": fmean(widths[level]),
            }
            for level in widths
        },
        "tail_rates": {key: count / len(rows) for key, count in tails.items()},
        "fallback_counts": dict(fallbacks),
        "positions": dict(positions),
        "position_metrics": {
            position: {
                "pairs": len(group["errors"]),
                "mae": fmean(abs(error) for error in group["errors"]),
                "rmse": sqrt(fmean(error * error for error in group["errors"])),
                "mean_error": fmean(group["errors"]),
                "mean_crps": fmean(group["crps"]),
                "intervals": {
                    level: {
                        "coverage": group["covered"][level] / len(group["errors"]),
                        "mean_width": fmean(group["widths"][level]),
                    }
                    for level in widths
                },
            }
            for position, group in sorted(position_details.items())
        },
        "projection_bands": dict(support),
        "week_crps": {f"{y}-{w}": fmean(items) for (y, w), items in weeks.items()},
        "within_position_order_diagnostic": _order_diagnostic(rows, means),
    }
    if reference is not None:
        result["paired_crps"] = _paired_summary(crps, reference)
        result["paired_week_crps"] = {
            f"{year}-{week}": _paired_summary(scores, base)
            for (year, week), (scores, base) in sorted(paired_weeks.items())
        }
        result["game_group_sensitivity"] = _game_sensitivity(
            rows, crps, reference, game_groups
        )
        result["paired_uncertainty"] = {
            "status": "inconclusive",
            "week_groups": len(paired_weeks),
            "game_groups": result["game_group_sensitivity"].get("game_groups"),
            "reason": "Two evaluation weeks cannot establish robust week-clustered uncertainty.",
        }
    result["elapsed_wall_seconds"] = perf_counter() - started
    return result


def _evaluate(training, rows, candidate_ids, *, game_groups=None):
    reference = []
    comparator = _metrics(training, rows, _normal_metrics, score_output=reference)
    comparator["point_source"] = "raw_espn_weekly_projection"
    comparator["model_id"] = _INCUMBENT.model_id
    comparator["parameters"] = _INCUMBENT.parameters
    return {
        "production_normal": comparator,
        **{
            key: _metrics(
                training,
                rows,
                lambda row, train, candidate=_CANDIDATES[key]: _candidate_metrics(
                    candidate, row, train
                ),
                reference=reference,
                game_groups=game_groups,
            )
            for key in candidate_ids
        },
    }


def _training(dataset, expected_digest):
    preflight = inventory_saved_benchmark(dataset, expected_digest)
    if not preflight["passes_proposed_pair_floor"]:
        raise ValueError("The benchmark does not meet the predeclared pair floor.")
    return _partition(dataset, PARTITIONS["training"]), preflight


def evaluate_validation(
    dataset: dict, expected_digest: str, *, game_groups=None
) -> ValidationReview:
    """Evaluate validation only and freeze the candidate under the predeclared numeric screen."""
    started = perf_counter()
    training, preflight = _training(dataset, expected_digest)
    rows = _partition(dataset, PARTITIONS["validation"])
    options = {"game_groups": game_groups} if game_groups is not None else {}
    metrics = _evaluate(training, rows, tuple(sorted(_CANDIDATES)), **options)
    incumbent = metrics["production_normal"]
    eligible = [
        key
        for key in _CANDIDATES
        if metrics[key]["mean_crps"] < incumbent["mean_crps"]
        and all(
            abs(metrics[key]["intervals"][level]["coverage"] - level / 100)
            - abs(incumbent["intervals"][level]["coverage"] - level / 100)
            <= 0.05
            for level in (80, 90)
        )
    ]
    selected = min(
        eligible, key=lambda key: (metrics[key]["mean_crps"], key), default=None
    )
    return ValidationReview(
        expected_digest, selected, metrics, preflight, perf_counter() - started
    )


def evaluate_restricted_final(
    dataset: dict, review: ValidationReview, *, game_groups=None
) -> dict:
    """Read a caller-selected repeat benchmark partition under operator control.

    The caller must independently verify the validation receipt and approval.
    This primitive does not authenticate the supplied review or enforce
    authorization, sealed access, or the external execution budget.
    """
    if review.selected_candidate not in _CANDIDATES:
        raise ValueError(
            "No validation candidate was frozen for the restricted final readout."
        )
    started = perf_counter()
    training, preflight = _training(dataset, review.dataset_sha256)
    rows = _partition(dataset, PARTITIONS["restricted_final"])
    options = {"game_groups": game_groups} if game_groups is not None else {}
    metrics = _evaluate(training, rows, (review.selected_candidate,), **options)
    return {
        "dataset_sha256": review.dataset_sha256,
        "untouched_holdout": False,
        "promotion_eligible": False,
        "selected_candidate": review.selected_candidate,
        "metrics": metrics,
        "population": preflight,
        "elapsed_wall_seconds": perf_counter() - started,
    }
