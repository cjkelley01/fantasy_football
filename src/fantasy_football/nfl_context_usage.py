"""Frozen contextual ridge experiment on retrospective observed NFL usage."""

import argparse
import json
import math
import random
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from statistics import mean
from time import monotonic

from fantasy_football import nfl_usage_research as usage
from fantasy_football.nfl_ppr_baseline import _digest, _json, _windows_peak
from fantasy_football.nfl_ppr_components import _metrics

FEATURES = (
    "mean_prior_snap_share",
    "pooled_player_opportunity_share",
    "recent_snap_share_change",
    "team_change",
    "team_mean_volume",
    "team_pass_attempt_share",
    "opponent_mean_volume_faced",
    "home",
    "days_since_last_eligible_team_game",
)
POLICY = {
    "base_protocol": usage.POLICY,
    "features": FEATURES,
    "team_history": "Latest four settled regular-season games across 2020-2023, including earlier seasons, strictly earlier week and before target-week first date minus seven days. No backfill.",
    "snap_units": "PFR offense_pct as stored, a fraction in [0,1]",
    "role_change": "Latest two snap shares minus mean of remaining selected player histories",
    "team_change": "Target affiliation differs from latest eligible player game affiliation",
    "share": "Sum player counts over sum matching original team-game counts",
    "team_tendency": "Pooled attempts divided by pooled attempts plus carries",
    "information_age": "Target-week first scheduled date minus last eligible current-team game date",
    "penalty": 0.10,
    "estimator": "Centered binary64 ridge normal equations and Cholesky, population training standard deviation, unpenalized intercept, floor only final count",
    "fit_partitions": {
        "2021": [2020],
        "2022": [2020, 2021],
        "2023": [2020, 2021, 2022],
    },
    "bootstrap": {
        "seed": 53173,
        "replicates": 2000,
        "confidence": 0.95,
        "unit": "paired whole 2023 scoring weeks sampled with replacement",
        "statistic": "row-weighted contextual-minus-rolling MAE using sampled week totals",
        "quantiles": "sorted indices floor(.025*(B-1)) and ceil(.975*(B-1))",
    },
}


@dataclass(frozen=True)
class TeamGame:
    game: str
    season: int
    week: int
    day: date
    settled: bool
    counts: tuple[int, int, int]
    faced: tuple[int, int, int]


@dataclass(frozen=True)
class Sample:
    target: usage.Game
    observed: int
    baseline: float
    recency: float
    x: tuple[float, ...]
    sparse: bool = False


def team_history(games, season, week, cutoff):
    prior = sorted(
        (
            g
            for g in games
            if (g.season, g.week) < (season, week)
            and g.day < cutoff - timedelta(days=7)
        ),
        key=lambda g: (g.day, g.game),
        reverse=True,
    )[:4]
    if len(prior) != 4:
        return ()
    if any(
        not g.settled or not all(usage.valid_count(v) for v in g.counts + g.faced)
        for g in prior
    ):
        return ()
    return tuple(prior)


def contextual_features(
    target, prior, index, cutoff, home, opponent, teams, team_rows, snaps
):
    team = team_history(teams[target.team], target.season, target.week, cutoff)
    defense = team_history(teams[opponent], target.season, target.week, cutoff)
    if not team or not defense:
        return "incomplete_team_or_opponent_history", (), ()
    shares = [snaps.get((g.player, g.game, g.team)) for g in prior]
    if any(v is None or not math.isfinite(v) or not 0 <= v <= 1 for v in shares):
        return "missing_or_invalid_snap_share", (), ()
    original = [team_rows.get((g.team, g.game)) for g in prior]
    if any(
        g is None or not g.settled or not usage.valid_count(g.counts[index])
        for g in original
    ):
        return "missing_original_team_volume", (), ()
    pool = sum(g.counts[index] for g in original)
    tendency = sum(g.counts[0] + g.counts[1] for g in team)
    if not pool or not tendency:
        return "zero_feature_denominator", (), ()
    if any(
        p.counts[index] > g.counts[index] for p, g in zip(prior, original, strict=True)
    ):
        raise ValueError("Player usage exceeds its original team's volume.")
    x = (
        mean(shares),
        sum(g.counts[index] for g in prior) / pool,
        mean(shares[:2]) - mean(shares[2:]),
        float(target.team != prior[0].team),
        mean(g.counts[index] for g in team),
        sum(g.counts[0] for g in team) / tendency,
        mean(g.faced[index] for g in defense),
        float(target.team == home),
        float((cutoff - team[0].day).days),
    )
    return "eligible", x, ([g.game for g in team], [g.game for g in defense])


def freeze_catalog(catalog, digest, guard):
    base, broader = usage.freeze(catalog, digest, guard)
    teams = defaultdict(list)
    meta = {}
    team_rows = {}
    snaps = {}
    cutoffs = {}
    with closing(
        sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        for game, season, week, day, home, away, hs, aws, *values in db.execute("""
            SELECT g.game_id,g.season,g.week,g.gameday,g.home_team,g.away_team,g.home_score,g.away_score,
                   h.attempts,h.carries,h.targets,a.attempts,a.carries,a.targets
            FROM games g JOIN team_game h ON h.game_id=g.game_id AND h.team=g.home_team
            JOIN team_game a ON a.game_id=g.game_id AND a.team=g.away_team
            WHERE g.season BETWEEN 2020 AND 2023 AND g.game_type='REG'
            ORDER BY g.season,g.week,g.game_id
        """):
            if (
                game in meta
                or home == away
                or not day
                or not all(usage.valid_count(v) for v in values)
            ):
                raise ValueError("Ambiguous team context.")
            day = date.fromisoformat(day)
            meta[game] = (home, away)
            cutoffs[season, week] = min(day, cutoffs.get((season, week), day))
            h, a = tuple(values[:3]), tuple(values[3:])
            for team, own, faced in ((home, h, a), (away, a, h)):
                record = TeamGame(
                    game,
                    season,
                    week,
                    day,
                    hs is not None and aws is not None,
                    own,
                    faced,
                )
                teams[team].append(record)
                team_rows[team, game] = record
        for player, game, team, pct in db.execute("""
            SELECT x.gsis_id,s.game_id,s.team,s.offense_pct FROM snaps s
            JOIN pfr_crosswalk x ON x.pfr_id=s.pfr_player_id
            WHERE s.season BETWEEN 2020 AND 2023 AND s.game_type='REG'
        """):
            key = player, game, team
            if key in snaps:
                raise ValueError("Ambiguous snap evidence.")
            snaps[key] = pct
    coverage = defaultdict(Counter)
    cohorts = defaultdict(list)
    frozen = sha256()
    eight = {
        (label, target.player, target.game)
        for label, window, target, _ in broader
        if window == 8
    }
    for number, (label, window, target, prior) in enumerate(broader):
        if number % 128 == 0:
            guard()
        _, index, _ = usage.TARGETS[label]
        home, away = meta[target.game]
        opponent = away if target.team == home else home
        cutoff = cutoffs[target.season, target.week]
        reason, x, context_ids = contextual_features(
            target, prior, index, cutoff, home, opponent, teams, team_rows, snaps
        )
        coverage[f"{target.season}/{label}/{window}"][reason] += 1
        if not x:
            continue
        rolling, recency = usage.predict([g.counts[index] for g in prior])
        sparse = (label, target.player, target.game) not in eight
        cohorts[label, window].append(
            Sample(
                target, target.counts[index], float(rolling), float(recency), x, sparse
            )
        )
        frozen.update(
            _json(
                [
                    label,
                    window,
                    target.player,
                    target.game,
                    target.team,
                    target.counts[index],
                    [g.game for g in prior],
                    context_ids,
                    x,
                    cutoff.isoformat(),
                    sparse,
                ]
            )
            + b"\n"
        )
    if {
        (label, w, row.target.season)
        for (label, w), rows in cohorts.items()
        for row in rows
    } != {
        (label, w, season)
        for label in usage.TARGETS
        for w in (4, 8)
        for season in range(2020, 2024)
    }:
        raise ValueError("Incomplete contextual partition.")
    return {
        "base_freeze": base,
        "context_cohort_sha256": frozen.hexdigest(),
        "context_coverage": coverage,
        "policy": POLICY,
        "runner_sha256": _digest(Path(__file__)),
        "usage_source_sha256": _digest(Path(usage.__file__)),
        "numerics": "Python standard library only; dependency versions in base_freeze",
    }, cohorts


@dataclass(frozen=True)
class Ridge:
    centers: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[float, ...]
    intercept: float
    correlations: tuple[tuple[float | None, ...], ...]

    def predict_raw(self, baseline, x):
        return (
            baseline
            + self.intercept
            + math.fsum(
                c * (v - m) / s
                for v, m, s, c in zip(
                    x, self.centers, self.scales, self.coefficients, strict=True
                )
                if s
            )
        )


def cholesky_solve(matrix, rhs):
    n = len(rhs)
    l = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            value = matrix[i][j] - math.fsum(l[i][k] * l[j][k] for k in range(j))
            l[i][j] = math.sqrt(value) if i == j else value / l[j][j]
    y = [0.0] * n
    for i in range(n):
        y[i] = (rhs[i] - math.fsum(l[i][j] * y[j] for j in range(i))) / l[i][i]
    beta = [0.0] * n
    for i in reversed(range(n)):
        beta[i] = (y[i] - math.fsum(l[j][i] * beta[j] for j in range(i + 1, n))) / l[i][
            i
        ]
    return beta


def fit(rows):
    if not rows:
        raise ValueError("Empty ridge training partition.")
    columns = tuple(zip(*(row.x for row in rows), strict=True))
    centers = tuple(mean(c) for c in columns)
    scales = tuple(
        math.sqrt(mean((v - m) ** 2 for v in c)) if min(c) != max(c) else 0.0
        for c, m in zip(columns, centers, strict=True)
    )
    responses = [row.observed - row.baseline for row in rows]
    intercept = mean(responses)
    active = [i for i, scale in enumerate(scales) if scale]
    z = {i: [(v - centers[i]) / scales[i] for v in columns[i]] for i in active}

    def cross(i, j):
        return math.fsum(a * b for a, b in zip(z[i], z[j], strict=True)) / len(rows)

    correlations = tuple(
        tuple(cross(i, j) if i in z and j in z else None for j in range(len(columns)))
        for i in range(len(columns))
    )
    matrix = [
        [correlations[i][j] + (POLICY["penalty"] if i == j else 0.0) for j in active]
        for i in active
    ]
    rhs = [
        math.fsum(a * (b - intercept) for a, b in zip(z[i], responses, strict=True))
        / len(rows)
        for i in active
    ]
    solved = dict(zip(active, cholesky_solve(matrix, rhs), strict=True))
    return Ridge(
        centers,
        scales,
        tuple(solved.get(i, 0.0) for i in range(len(columns))),
        intercept,
        correlations,
    )


def score(model, rows):
    groups = defaultdict(list)
    for row in rows:
        raw = model.predict_raw(row.baseline, row.x)
        pairs = tuple(
            value - row.observed for value in (row.baseline, row.recency, max(0.0, raw))
        )
        groups["all"].append((pairs, raw < 0))
        groups["zero" if row.observed == 0 else "positive"].append((pairs, raw < 0))
        groups["team_change" if row.x[3] else "same_team"].append((pairs, raw < 0))
        if row.sparse:
            groups["four_only_history"].append((pairs, raw < 0))
        if row.x[0] <= 0.25:
            groups["low_snap_history"].append((pairs, raw < 0))
        groups[f"week:{row.target.season}/{row.target.week}"].append((pairs, raw < 0))
    out = {}
    for key, values in groups.items():
        columns = tuple(zip(*(item[0] for item in values), strict=True))
        out[key] = {
            "rows": len(values),
            "floored": sum(item[1] for item in values),
            "metrics": {
                name: _metrics(column)
                for name, column in zip(
                    ("rolling", "recency", "ridge"), columns, strict=True
                )
            },
            "paired_change": {
                name: math.fsum(
                    abs(a) - abs(b) for a, b in zip(column, columns[0], strict=True)
                )
                / len(values)
                for name, column in zip(("recency", "ridge"), columns[1:], strict=True)
            },
        }
    return out


def week_interval(weeks, guard):
    rng = random.Random(POLICY["bootstrap"]["seed"])
    values = [(w["rows"], w["rows"] * w["paired_change"]["ridge"]) for w in weeks]
    replicates = []
    for i in range(POLICY["bootstrap"]["replicates"]):
        if i % 128 == 0:
            guard()
        sampled = rng.choices(values, k=len(values))
        replicates.append(math.fsum(v[1] for v in sampled) / sum(v[0] for v in sampled))
    replicates.sort()
    n = len(replicates) - 1
    return replicates[math.floor(0.025 * n)], replicates[math.ceil(0.975 * n)]


def evaluate(cohorts, guard):
    results = {}
    for (label, window), rows in sorted(cohorts.items()):
        guard()
        training = [row for row in rows if row.target.season <= 2022]
        final = fit(training)
        diagnostics = {}
        for year in (2021, 2022):
            earlier = [row for row in training if row.target.season < year]
            diagnostic = fit(earlier)
            diagnostics[str(year)] = score(
                diagnostic, [row for row in training if row.target.season == year]
            )
        observed = score(final, [row for row in rows if row.target.season == 2023])
        weeks = [v for k, v in sorted(observed.items()) if k.startswith("week:")]
        wins = sum(w["paired_change"]["ridge"] < 0 for w in weeks)
        full = observed["all"]
        base, challenger = (full["metrics"][key] for key in ("rolling", "ridge"))
        gain = -full["paired_change"]["ridge"]
        checks = {
            "absolute_mae": gain >= float(usage.TARGETS[label][2]),
            "relative_mae": gain >= 0.02 * base["mae"],
            "rmse": challenger["rmse"] <= 1.02 * base["rmse"],
            "weekly": 3 * wins >= 2 * len(weeks),
        }
        results[f"{label}/{window}"] = {
            "fit_diagnostics": {
                field: getattr(final, field) for field in Ridge.__dataclass_fields__
            },
            "in_sample": score(final, training),
            "chronological_diagnostics": diagnostics,
            "reused_validation": observed,
            "weekly_wins": wins,
            "weeks": len(weeks),
            "paired_week_interval": week_interval(weeks, guard),
            "screen": checks,
            "qualifies": window == 8 and all(checks.values()),
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("catalog_sha256")
    parser.add_argument("receipt_dir", type=Path)
    args = parser.parse_args()
    start = monotonic()
    limits = usage.POLICY["limits"]

    def guard():
        if (
            monotonic() - start >= limits["seconds"]
            or _windows_peak() > limits["peak_bytes"]
        ):
            raise RuntimeError("Wall-time or peak working-set ceiling exceeded.")

    def write(name, data):
        content = _json(data) + b"\n"
        if (
            len(content)
            + sum(p.stat().st_size for p in args.receipt_dir.iterdir() if p.is_file())
            > limits["new_artifact_bytes"]
        ):
            raise RuntimeError("Artifact ceiling exceeded.")
        with (args.receipt_dir / name).open("xb") as stream:
            stream.write(content)

    try:
        guard()
        receipt, cohorts = freeze_catalog(args.catalog, args.catalog_sha256, guard)
        guard()
        if args.mode == "freeze":
            write("freeze.json", receipt)
            return
        frozen = args.receipt_dir / "freeze.json"
        if _json(receipt) != _json(json.loads(frozen.read_bytes())):
            raise ValueError(
                "Preflight does not reproduce the frozen protocol and cohort."
            )
        write("execution-start.json", {"freeze_sha256": _digest(frozen)})
        results = evaluate(cohorts, guard)
        guard()
        write(
            "results.json",
            {
                "results": results,
                "freeze_sha256": _digest(frozen),
                "seconds": monotonic() - start,
                "peak_working_set_bytes": _windows_peak(),
            },
        )
    except Exception as error:
        write("failure.json", {"stage": args.mode, "reason": str(error)})
        raise


if __name__ == "__main__":
    main()
