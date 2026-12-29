"""Conditional production and discrete-event research primitives, offline only."""

from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

from fantasy_football.nfl_participation_research import (
    SCORING_FIELDS,
    ConditionalOutcome,
    compose_distribution,
    valid_components,
)
from fantasy_football.nfl_ppr_components import EVENTS, WEIGHTS
from fantasy_football.nfl_role_ridge import RoleRow
from fantasy_football.nfl_usage_research import valid_count


@dataclass(frozen=True)
class ProductionRow:
    role: RoleRow
    components: tuple[int | None, ...]

    def __post_init__(self):
        if not valid_components(self.components):
            raise ValueError("Invalid signed production components")


def _complete(row):
    return (
        row.role.played is True
        and row.role.game.settled
        and len(row.role.counts) == 3
        and all(valid_count(v) for v in row.role.counts)
        and all(v is not None for v in row.components)
        and row.components[SCORING_FIELDS.index("receptions")] <= row.role.counts[2]
    )


def _target_identity(role):
    return (
        role.player,
        role.game.id,
        role.team,
        role.position,
        role.game.season,
        role.game.week,
    )


def prepare(
    target: RoleRow,
    ledger: tuple[ProductionRow, ...],
    earliest_week_day: date,
    window: int,
):
    """Select observations before validating them; incomplete rows never backfill."""
    if (
        window not in (4, 8)
        or target.game.season not in range(2020, 2024)
        or target.position not in ("QB", "RB", "WR", "TE")
        or earliest_week_day > target.game.day
    ):
        raise ValueError("Invalid or protected target")
    if any(
        r.role.player != target.player or r.role.game.season not in range(2020, 2024)
        for r in ledger
    ) or len({r.role.game.id for r in ledger}) != len(ledger):
        raise ValueError("Invalid or protected player ledger")
    selected = sorted(
        (
            r
            for r in ledger
            if r.role.played is not False
            and (r.role.game.season, r.role.game.week)
            < (target.game.season, target.game.week)
            and r.role.game.day < earliest_week_day - timedelta(days=7)
        ),
        key=lambda r: (r.role.game.day, r.role.game.id),
        reverse=True,
    )[:window]
    if len(selected) != window:
        return "short_history", None
    if len({r.role.game.day for r in selected}) != window or any(
        r.role.position != target.position or not _complete(r) for r in selected
    ):
        return "incomplete_history", None
    atoms = tuple(
        ConditionalOutcome(Fraction(1, window), r.role.counts, r.components)
        for r in selected
    )
    joint = compose_distribution(Fraction(1), atoms)
    channels = {"rushing_yards": 1}
    if target.position == "QB":
        channels["passing_yards"] = 0
    else:
        channels.update({"receptions": 2, "receiving_yards": 2})
    efficiency = {}
    for name, channel in channels.items():
        field = SCORING_FIELDS.index(name)
        pairs = [
            (r.role.counts[channel], r.components[field])
            for r in selected
            if r.role.counts[channel] > 0
        ]
        efficiency[name] = (
            None
            if not pairs
            else {
                "exposures": len(pairs),
                "opportunities": sum(d for d, _ in pairs),
                "equal_game_rate": sum((Fraction(v, d) for d, v in pairs), Fraction(0))
                / len(pairs),
                "pooled_rate": Fraction(
                    sum(v for _, v in pairs), sum(d for d, _ in pairs)
                ),
            }
        )
    events = {}
    for name in EVENTS:
        field = SCORING_FIELDS.index(name)
        values = [r.components[field] for r in selected]
        positive = sum(v > 0 for v in values)
        events[name] = {
            "positive_games": positive,
            "mean_count": Fraction(sum(values), window),
            "empirical_probability": Fraction(positive, window),
            "jeffreys_probability": Fraction(2 * positive + 1, 2 * (window + 1)),
        }
    # Every scoring component is counted exactly once. Nonmodeled channels and
    # zero-denominator production remain in the signed residual.
    volume_mean = (
        sum(
            (
                WEIGHTS[name] * r.components[SCORING_FIELDS.index(name)]
                for r in selected
                for name, channel in channels.items()
                if r.role.counts[channel] > 0
            ),
            Fraction(0),
        )
        / window
    )
    event_mean = sum(
        (WEIGHTS[name] * value["mean_count"] for name, value in events.items()),
        Fraction(0),
    )
    residual = joint["expected_points"] - volume_mean - event_mean
    point_estimates = {}
    for method in ("pooled_rate", "equal_game_rate"):
        modeled = sum(
            (
                WEIGHTS[name]
                * joint["expected_opportunities"][channel]
                * efficiency[name][method]
                for name, channel in channels.items()
                if efficiency[name] is not None
            ),
            Fraction(0),
        )
        point_estimates[method] = modeled + event_mean + residual
    if point_estimates["pooled_rate"] != joint["expected_points"]:
        raise ValueError(
            "Pooled-volume accounting does not reconcile to rolling incumbent"
        )
    return "prepared", {
        "target_identity": _target_identity(target),
        "window": window,
        "history": tuple(r.role.game.id for r in selected),
        "joint_played_state": joint,
        "efficiency": efficiency,
        "events": events,
        "conditional_point_incumbent": joint["expected_points"],
        "component_point_estimates": point_estimates,
        "mean_event_points": event_mean,
        "mean_residual_points": residual,
    }


def score_distribution(distribution, actual: Fraction):
    """Exact finite CRPS, MAE, squared error and discrete zero-event Brier."""
    if (
        not distribution
        or any(w <= 0 for _, w in distribution)
        or sum(w for _, w in distribution) != 1
    ):
        raise ValueError("Incomplete distribution")
    mean = sum((x * w for x, w in distribution), Fraction(0))
    first = sum((abs(x - actual) * w for x, w in distribution), Fraction(0))
    second = (
        sum(
            (abs(x - y) * w * v for x, w in distribution for y, v in distribution),
            Fraction(0),
        )
        / 2
    )
    zero = sum((w for x, w in distribution if x == 0), Fraction(0))
    return {
        "crps": first - second,
        "absolute_error": abs(mean - actual),
        "squared_error": (mean - actual) ** 2,
        "bias": mean - actual,
        "zero_brier": (zero - int(actual == 0)) ** 2,
    }


def actual_score(row: ProductionRow):
    if not _complete(row):
        raise ValueError("Unresolved settled production")
    return sum(
        (
            WEIGHTS[name] * value
            for name, value in zip(SCORING_FIELDS, row.components, strict=True)
        ),
        Fraction(0),
    )


def compare_prepared(prepared, actual: ProductionRow):
    """Paired diagnostics on one explicit played-state target; no catalog reads."""
    if actual.role.game.season not in range(2020, 2024) or not _complete(actual):
        raise ValueError("Unresolved or protected production target")
    if prepared.get("target_identity") != _target_identity(actual.role):
        raise ValueError("Prepared production target identity mismatch")
    score = actual_score(actual)
    incumbent = prepared["conditional_point_incumbent"]
    challenger = prepared["component_point_estimates"]["equal_game_rate"]
    position = actual.role.position
    channels = {"rushing_yards": 1}
    if position == "QB":
        channels["passing_yards"] = 0
    else:
        channels.update({"receptions": 2, "receiving_yards": 2})
    efficiency = {}
    for name, index in channels.items():
        denominator = actual.role.counts[index]
        rates = prepared["efficiency"][name]
        if denominator == 0 or rates is None:
            efficiency[name] = None
            continue
        observed = Fraction(actual.components[SCORING_FIELDS.index(name)], denominator)
        efficiency[name] = {
            key: rates[key] - observed for key in ("equal_game_rate", "pooled_rate")
        }
    events = {}
    for name, estimates in prepared["events"].items():
        occurred = int(actual.components[SCORING_FIELDS.index(name)] > 0)
        events[name] = {
            "occurred": occurred,
            **{
                key: (estimates[key] - occurred) ** 2
                for key in ("empirical_probability", "jeffreys_probability")
            },
        }
    return {
        "point_errors": {
            "rolling": incumbent - score,
            "equal_game_efficiency": challenger - score,
        },
        "efficiency_errors": efficiency,
        "event_brier": events,
        "reference_distribution": score_distribution(
            prepared["joint_played_state"]["distribution"], score
        ),
    }
