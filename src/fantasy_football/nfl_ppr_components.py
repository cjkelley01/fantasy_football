"""Bounded retrospective offensive full-PPR component forecasting study."""

import argparse
import json
import math
import platform
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import monotonic

from fantasy_football import nfl_ppr_baseline, nfl_research_catalog
from fantasy_football.nfl_offensive_research import POSITIONS
from fantasy_football.nfl_ppr_baseline import _digest, _json, _windows_peak
from fantasy_football.nfl_research_catalog import SCORING_ID, SIGNED_SCORING

WEIGHTS = {name: Fraction(value) for name, value in SIGNED_SCORING.items()}
EVENTS = (
    "passing_tds",
    "rushing_tds",
    "receiving_tds",
    "special_teams_tds",
    "passing_interceptions",
    "sack_fumbles_lost",
    "rushing_fumbles_lost",
    "receiving_fumbles_lost",
    "passing_2pt_conversions",
    "rushing_2pt_conversions",
    "receiving_2pt_conversions",
)
CORE = ("passing_yards", "rushing_yards", "receptions", "receiving_yards")
GROUPS = ("total", "volume", "events", "residual")
POLICY = {
    "development": [2020, 2021, 2022],
    "reused_validation": [2023],
    "windows": [4, 8],
    "research_only": True,
    "chronology": "Earlier regular-season weeks strictly before earliest scheduled target-week date minus seven days. Historical revisions and publication vintages unverified.",
    "position_rule": "Reject mixed positions in the latest N chronological rows without backfill.",
    "incomplete_rule": "Reject incomplete latest-N history, unresolved targets and all-zero modeled-volume windows.",
    "incumbent": "Equal-weight mean of exact signed PPR over the selected history.",
    "volume": "Weights N through 1 by recency for attempts, carries and targets. Pool numerator and denominator over rows with positive applicable denominator.",
    "qb": "Forecast pass yards from pass attempts and rush yards from carries.",
    "rb_wr_te": "Forecast rush yards from carries, catches from targets and receiving yards from projected catches. Receiving yards rate uses catches on target-positive rows.",
    "events": EVENTS,
    "residual": "Equal mean of all observed points left after subtracting modeled volume and every event, including signed non-modeled channel and zero-denominator production.",
    "continuation": {
        "absolute_mae": 0.10,
        "relative_mae": 0.02,
        "max_relative_rmse_growth": 0.02,
        "weekly_win_ratio": "2/3",
    },
    "limits": nfl_ppr_baseline.POLICY["resources"],
}


@dataclass(frozen=True)
class Production:
    attempts: int
    carries: int
    targets: int
    stats: dict[str, int]


@dataclass(frozen=True)
class Game:
    game_id: str
    player_id: str
    season: int
    week: int
    position: str
    played_on: date
    settled: bool
    production: Production | None


@dataclass(frozen=True)
class Accounting:
    total: Fraction
    volume: Fraction
    events: Fraction
    residual: Fraction


def channel_inputs(position, row):
    """Map observed rows to explicit denominator and usable signed numerator."""
    stats = row.stats
    channels = {"rushing_yards": (row.carries, stats["rushing_yards"])}
    if position == "QB":
        channels["passing_yards"] = (row.attempts, stats["passing_yards"])
    elif position in POSITIONS:
        channels["receptions"] = (row.targets, stats["receptions"])
        channels["receiving_yards"] = (
            stats["receptions"] if row.targets else 0,
            stats["receiving_yards"],
        )
    else:
        raise ValueError("Unsupported offensive position.")
    return channels


def account(position, row):
    if (
        set(row.stats) != set(WEIGHTS)
        or set(CORE) & set(EVENTS)
        or set(CORE + EVENTS) != set(WEIGHTS)
    ):
        raise ValueError("Scoring components do not form an exact partition.")
    total = sum(
        (WEIGHTS[field] * value for field, value in row.stats.items()), Fraction()
    )
    volume = sum(
        (
            WEIGHTS[field] * value
            for field, (denominator, value) in channel_inputs(position, row).items()
            if denominator
        ),
        Fraction(),
    )
    events = sum((WEIGHTS[field] * row.stats[field] for field in EVENTS), Fraction())
    return Accounting(total, volume, events, total - volume - events)


def forecasts(position, rows):
    n = len(rows)
    observed = [account(position, row) for row in rows]
    incumbent = Accounting(
        *(sum(getattr(item, key) for item in observed) / n for key in GROUPS)
    )
    channels = [channel_inputs(position, row) for row in rows]
    weights = range(n, 0, -1)
    projected = {}
    for key in channels[0]:
        pairs = [item[key] for item in channels]
        denominator = sum(count for count, _ in pairs)
        if not denominator:
            projected[key] = Fraction()
            continue
        rate = Fraction(sum(value for count, value in pairs if count), denominator)
        if key == "receiving_yards":
            volume = projected["receptions"]
        else:
            volume = Fraction(
                sum(
                    count * weight
                    for (count, _), weight in zip(pairs, weights, strict=True)
                ),
                sum(weights),
            )
        projected[key] = volume * rate
    volume_score = sum(
        (WEIGHTS[key] * value for key, value in projected.items()), Fraction()
    )
    challenger = Accounting(
        volume_score + incumbent.events + incumbent.residual,
        volume_score,
        incumbent.events,
        incumbent.residual,
    )
    return incumbent, challenger


def history(target, games, cutoff, window):
    previous = sorted(
        (
            game
            for game in games
            if (game.season, game.week) < (target.season, target.week)
            and game.played_on < cutoff - timedelta(days=7)
        ),
        key=lambda game: (game.played_on, game.game_id),
        reverse=True,
    )[:window]
    if len(previous) < window:
        return "short_history", ()
    if any(game.position != target.position for game in previous):
        return "position_change", ()
    if any(not game.settled or game.production is None for game in previous):
        return "incomplete_history", ()
    rows = tuple(game.production for game in previous)
    if not any(
        (row.carries or (row.attempts if target.position == "QB" else row.targets))
        for row in rows
    ):
        return "zero_volume_history", ()
    return "eligible", tuple(previous)


def freeze(catalog, expected_digest, guard):
    if _digest(catalog) != expected_digest:
        raise ValueError("Catalog SHA-256 differs from the authorized pin.")
    grouped = defaultdict(list)
    cutoffs = {}
    seen = set()
    with closing(
        sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        transforms = db.execute(
            "SELECT transform_id,weights_json FROM scoring_transform"
        ).fetchall()
        if (
            len(transforms) != 1
            or transforms[0][0] != SCORING_ID
            or json.loads(transforms[0][1]) != SIGNED_SCORING
        ):
            raise ValueError("Scoring transform disagrees with the audited definition.")
        for season, week, cutoff in db.execute("""
            SELECT season,week,min(gameday) FROM games
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            GROUP BY season,week HAVING count(gameday)=count(*)
        """):
            cutoffs[season, week] = date.fromisoformat(cutoff)
        fields = ",".join(f"p.{key}" for key in WEIGHTS)
        query = f"""WITH offensive AS (
            SELECT DISTINCT player_id FROM player_game
            WHERE season BETWEEN 2020 AND 2023 AND season_type='REG'
            AND position IN ('QB','RB','WR','TE')
        ) SELECT p.game_id,p.player_id,p.season,p.week,p.position,
            g.gameday,g.home_score,g.away_score,p.attempts,p.carries,p.targets,
            p.fantasy_points_ppr,g.season,g.week,g.game_type,g.home_team,g.away_team,
            p.team,p.opponent_team,{fields}
            FROM player_game p JOIN offensive o USING(player_id) LEFT JOIN games g USING(game_id)
            WHERE p.season BETWEEN 2020 AND 2023 AND p.season_type='REG'
            ORDER BY p.season,p.week,p.player_id,p.game_id"""
        for index, record in enumerate(db.execute(query), 1):
            if index > POLICY["limits"]["labeled_player_games"]:
                raise ValueError("Player-game budget exceeded.")
            if index % 256 == 0:
                guard()
            (
                gid,
                player,
                season,
                week,
                position,
                day,
                home,
                away,
                attempts,
                carries,
                targets,
                reference,
                gs,
                gw,
                gt,
                home_team,
                away_team,
                team,
                opponent,
                *values,
            ) = record
            if not gid or not player or (player, gid) in seen:
                raise ValueError("Missing or duplicate player-game identity.")
            seen.add((player, gid))
            if (
                (season, week, "REG") != (gs, gw, gt)
                or {team, opponent} != {home_team, away_team}
                or not day
            ):
                raise ValueError("Missing or contradictory schedule evidence.")
            production = None
            if position in POSITIONS and all(type(v) is int for v in values):
                stats = dict(zip(WEIGHTS, values, strict=True))
                total = sum((WEIGHTS[key] * stats[key] for key in WEIGHTS), Fraction())
                oracle = nfl_research_catalog.audit_ppr(stats)
                if total != Fraction(oracle):
                    raise ValueError(
                        "Exact PPR arithmetic disagrees with the catalog scoring implementation."
                    )
                if reference is not None and abs(
                    total - Fraction(str(reference))
                ) > Fraction(1, 1000000):
                    raise ValueError(
                        "PPR total disagrees with pinned catalog reference."
                    )
                volumes = (attempts, carries, targets)
                if reference is not None and all(
                    type(v) is int and v >= 0 for v in volumes
                ):
                    production = Production(*volumes, stats)
                    observed = account(position, production)
                    if (
                        observed.total
                        != observed.volume + observed.events + observed.residual
                    ):
                        raise ValueError("Component accounting identity failed.")
            grouped[player].append(
                Game(
                    gid,
                    player,
                    season,
                    week,
                    position,
                    date.fromisoformat(day),
                    home is not None and away is not None,
                    production,
                )
            )
    counts = defaultdict(Counter)
    cohort = sha256()
    samples = []
    for index, games in enumerate(grouped.values()):
        if index % 32 == 0:
            guard()
        for target in games:
            if target.position not in POSITIONS:
                continue
            cutoff = cutoffs.get((target.season, target.week))
            for window in POLICY["windows"]:
                count = counts[f"{target.season}/{target.position}/{window}"]
                if not target.settled or target.production is None or cutoff is None:
                    count["unresolved_target"] += 1
                    continue
                disposition, prior = history(target, games, cutoff, window)
                count[disposition] += 1
                if not prior:
                    continue
                cohort.update(
                    _json(
                        [
                            target.season,
                            target.week,
                            target.position,
                            target.player_id,
                            target.game_id,
                            window,
                            cutoff.isoformat(),
                            [game.game_id for game in prior],
                        ]
                    )
                    + b"\n"
                )
                samples.append((target, window, prior))
    if {(t.season, t.position, w) for t, w, _ in samples} != {
        (season, position, window)
        for season in range(2020, 2024)
        for position in POSITIONS
        for window in POLICY["windows"]
    }:
        raise ValueError("Frozen cohort does not cover all preregistered slices.")
    return {
        "catalog_sha256": expected_digest,
        "transform": SCORING_ID,
        "scoring_weights": SIGNED_SCORING,
        "policy": POLICY,
        "counts": counts,
        "cohort_sha256": cohort.hexdigest(),
        "unique_player_games": len(seen),
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "os": platform.platform(),
        },
        "source_sha256": {
            "runner": _digest(Path(__file__)),
            "scoring": _digest(Path(nfl_research_catalog.__file__)),
            "runtime_helpers": _digest(Path(nfl_ppr_baseline.__file__)),
        },
    }, samples


def _metrics(errors):
    n = len(errors)
    return {
        "mae": math.fsum(abs(x) for x in errors) / n,
        "rmse": math.sqrt(math.fsum(x * x for x in errors) / n),
        "signed_error": math.fsum(errors) / n,
    }


def evaluate(samples, guard):
    groups = defaultdict(list)
    for index, (target, window, prior) in enumerate(samples):
        if index % 128 == 0:
            guard()
        actual = account(target.position, target.production)
        incumbent, challenger = forecasts(
            target.position, [game.production for game in prior]
        )
        errors = tuple(
            tuple(
                float(getattr(item, field) - getattr(actual, field)) for field in GROUPS
            )
            for item in (incumbent, challenger)
        )
        split = "validation" if target.season == 2023 else "development"
        for key in (
            f"{split}/{target.position}/{window}",
            f"{target.season}/{target.week}/{target.position}/{window}",
        ):
            groups[key].append(errors)
    results = {}
    for key, rows in groups.items():
        guard()
        results[key] = {
            "rows": len(rows),
            "incumbent": {
                field: _metrics([pair[0][i] for pair in rows])
                for i, field in enumerate(GROUPS)
            },
            "challenger": {
                field: _metrics([pair[1][i] for pair in rows])
                for i, field in enumerate(GROUPS)
            },
            "paired_mae_change": {
                field: math.fsum(abs(pair[1][i]) - abs(pair[0][i]) for pair in rows)
                / len(rows)
                for i, field in enumerate(GROUPS)
            },
        }
    decisions = {}
    for position in sorted(POSITIONS):
        for window in POLICY["windows"]:
            key = f"{position}/{window}"
            pooled = results[f"validation/{key}"]
            weeks = [
                result
                for label, result in results.items()
                if label.startswith("2023/") and label.endswith(f"/{key}")
            ]
            wins = sum(w["paired_mae_change"]["total"] < 0 for w in weeks)
            i, c = (pooled[k]["total"] for k in ("incumbent", "challenger"))
            rules = POLICY["continuation"]
            improvement = -pooled["paired_mae_change"]["total"]
            checks = {
                "absolute_mae": improvement >= rules["absolute_mae"],
                "relative_mae": improvement >= rules["relative_mae"] * i["mae"],
                "rmse": c["rmse"]
                <= (1 + rules["max_relative_rmse_growth"]) * i["rmse"],
                "weekly": bool(weeks) and 3 * wins >= 2 * len(weeks),
            }
            decisions[key] = {
                "qualifies": all(checks.values()),
                "checks": checks,
                "weeks_won": wins,
                "weeks": len(weeks),
            }
    return results, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("catalog_sha256")
    parser.add_argument("receipt_dir", type=Path)
    args = parser.parse_args()
    start = monotonic()
    limits = POLICY["limits"]

    def guard():
        if (
            monotonic() - start >= limits["seconds"]
            or _windows_peak() > limits["peak_bytes"]
        ):
            raise RuntimeError("Wall time or peak working-set budget exceeded.")

    def write(name, data):
        content = _json(data) + b"\n"
        used = sum(p.stat().st_size for p in args.receipt_dir.iterdir() if p.is_file())
        if used + len(content) > limits["new_artifact_bytes"]:
            raise RuntimeError("Private output budget exceeded.")
        with (args.receipt_dir / name).open("xb") as stream:
            stream.write(content)

    guard()
    receipt, samples = freeze(args.catalog, args.catalog_sha256, guard)
    guard()
    if args.mode == "freeze":
        write("freeze.json", receipt)
        return
    frozen = args.receipt_dir / "freeze.json"
    if _json(receipt) != _json(json.loads(frozen.read_bytes())):
        raise ValueError("Preflight differs from the frozen experiment.")
    write("execution-start.json", {"freeze_sha256": _digest(frozen)})
    try:
        groups, decisions = evaluate(samples, guard)
        guard()
        write(
            "results.json",
            {
                "groups": groups,
                "decisions": decisions,
                "seconds": monotonic() - start,
                "peak_working_set_bytes": _windows_peak(),
                "freeze_sha256": _digest(frozen),
            },
        )
    except Exception as error:
        write("execution-failure.json", {"error_type": type(error).__name__})
        raise


if __name__ == "__main__":
    main()
