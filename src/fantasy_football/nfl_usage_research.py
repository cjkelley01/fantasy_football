"""One bounded, scoring-independent retrospective NFL usage comparison."""

import argparse
import json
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

from fantasy_football import nfl_ppr_baseline, nfl_ppr_components, nfl_research_catalog
from fantasy_football.nfl_ppr_baseline import _digest, _json, _windows_peak
from fantasy_football.nfl_ppr_components import _metrics

TARGETS = {
    "qb_attempts": ("QB", 0, "0.50"),
    "rb_carries": ("RB", 1, "0.25"),
    "rb_targets": ("RB", 2, "0.15"),
}
POLICY = {
    "targets": TARGETS,
    "windows": [4, 8],
    "seasons": {"development": [2020, 2021, 2022], "reused_validation": [2023]},
    "population": "Settled, schedule-reconciled regular-season games with explicit player statistics.",
    "chronology": "Earlier scoring week and game date strictly earlier than first target-week game date minus seven days. Historical publication vintages unverified.",
    "missingness": "Keep explicit zeros. Reject incomplete or position-mixed selected histories without backfill. Never infer missing player rows as zero.",
    "candidates": ["Equal weight", "Newest-first linear weights N through 1"],
    "weekly_win_fraction": "2/3",
    "minimum_relative_mae_gain": 0.02,
    "maximum_relative_rmse_growth": 0.02,
    "signed_error_bins": "Left-closed bins of width five, keyed by lower endpoint",
    "limits": nfl_ppr_baseline.POLICY["resources"],
}


@dataclass(frozen=True)
class Game:
    player: str
    game: str
    team: str
    season: int
    week: int
    position: str
    day: date
    settled: bool
    counts: tuple[int | None, ...]


def valid_count(value):
    return type(value) is int and value >= 0


def select_history(target, games, cutoff, window, index):
    prior = sorted(
        (
            game
            for game in games
            if (game.season, game.week) < (target.season, target.week)
            and game.day < cutoff - timedelta(days=7)
        ),
        key=lambda game: (game.day, game.game),
        reverse=True,
    )[:window]
    if len(prior) != window:
        return "short_history", ()
    if any(game.position != target.position for game in prior):
        return "position_change", ()
    if any(not game.settled or not valid_count(game.counts[index]) for game in prior):
        return "incomplete_history", ()
    return "eligible", tuple(prior)


def predict(counts):
    n = len(counts)
    weights = range(n, 0, -1)
    return Fraction(sum(counts), n), Fraction(
        sum(count * weight for count, weight in zip(counts, weights, strict=True)),
        sum(weights),
    )


def reconcile(db):
    rows = db.execute("""
        WITH totals AS (
            SELECT p.game_id,p.team,sum(attempts) att,sum(carries) car,sum(targets) tar,
                   count(*) n,count(attempts) na,count(carries) nc,count(targets) nt
            FROM player_game p WHERE p.season BETWEEN 2020 AND 2023
            AND p.season_type='REG' GROUP BY p.game_id,p.team
        ), scope AS (
            SELECT g.game_id,g.home_team team FROM games g
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            UNION ALL SELECT g.game_id,g.away_team FROM games g
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
        )
        SELECT s.game_id,s.team,count(t.game_id),max(t.attempts),max(t.carries),
               max(t.targets),a.att,a.car,a.tar,a.n,a.na,a.nc,a.nt
        FROM scope s LEFT JOIN team_game t USING(game_id,team)
        LEFT JOIN totals a USING(game_id,team) GROUP BY s.game_id,s.team
    """).fetchall()
    if not rows or any(
        count != 1
        or any(v is None for v in team)
        or team != player
        or n is None
        or any(observed != n for observed in counts)
        for _, _, count, *values in rows
        for team, player, n, counts in [
            (values[:3], values[3:6], values[6], values[7:])
        ]
    ):
        raise ValueError(
            "Recorded player opportunity totals do not reconcile to team-game totals."
        )
    duplicates = db.execute("""
        SELECT count(*) FROM (
          SELECT game_id,player_id FROM player_game WHERE season BETWEEN 2020 AND 2023
          AND season_type='REG' GROUP BY game_id,player_id
          HAVING count(*)!=1 OR player_id IS NULL
        )
    """).fetchone()[0]
    if duplicates:
        raise ValueError(
            "Duplicate or missing player identity in reconciliation scope."
        )
    coverage = {}
    for season, position, mapped, count in db.execute("""
        SELECT s.season,s.position,x.gsis_id IS NOT NULL,count(*)
        FROM snaps s JOIN games g USING(game_id)
        LEFT JOIN pfr_crosswalk x ON x.pfr_id=s.pfr_player_id
        LEFT JOIN player_game p ON p.game_id=s.game_id AND p.player_id=x.gsis_id
        WHERE g.season BETWEEN 2020 AND 2023 AND g.game_type='REG'
        AND g.home_score IS NOT NULL AND g.away_score IS NOT NULL AND s.offense_snaps>0
        AND s.position IN ('QB','RB','FB') AND p.player_id IS NULL
        GROUP BY s.season,s.position,x.gsis_id IS NOT NULL
    """):
        coverage[
            f"{season}/{position}/{'mapped_missing_stat' if mapped else 'unmapped_snap'}"
        ] = count
    return {"reconciled_team_games": len(rows), "offensive_snap_coverage": coverage}


def freeze(catalog, expected, guard):
    if _digest(catalog) != expected:
        raise ValueError("Catalog checksum mismatch.")
    players = defaultdict(list)
    seen = set()
    with closing(
        sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        diagnostics = reconcile(db)
        guard()
        cutoffs = {
            (season, week): date.fromisoformat(day)
            for season, week, day in db.execute("""
                SELECT season,week,min(gameday) FROM games
                WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
                GROUP BY season,week HAVING count(gameday)=count(*)
            """)
        }
        rows = db.execute("""
            WITH relevant AS (
                SELECT DISTINCT player_id FROM player_game WHERE season BETWEEN 2020 AND 2023
                AND season_type='REG' AND position IN ('QB','RB')
            )
            SELECT p.player_id,p.game_id,p.team,p.season,p.week,p.position,g.gameday,
                   g.home_score,g.away_score,g.season,g.week,g.game_type,
                   g.home_team,g.away_team,p.opponent_team,p.attempts,p.carries,p.targets
            FROM player_game p JOIN relevant r USING(player_id) LEFT JOIN games g USING(game_id)
            WHERE p.season BETWEEN 2020 AND 2023 AND p.season_type='REG'
            ORDER BY p.season,p.week,p.player_id,p.game_id
        """)
        for index, row in enumerate(rows, 1):
            if index > POLICY["limits"]["labeled_player_games"]:
                raise ValueError("Player-game limit exceeded.")
            if index % 256 == 0:
                guard()
            (
                player,
                game,
                team,
                season,
                week,
                position,
                day,
                home,
                away,
                gs,
                gw,
                gt,
                ht,
                at,
                opp,
                *counts,
            ) = row
            if not player or not game or (player, game) in seen:
                raise ValueError("Missing or duplicate player-game identity.")
            seen.add((player, game))
            if (
                not day
                or (season, week, "REG") != (gs, gw, gt)
                or {team, opp} != {ht, at}
            ):
                raise ValueError(
                    "Contradictory or missing player-game schedule identity."
                )
            players[player].append(
                Game(
                    player,
                    game,
                    team,
                    season,
                    week,
                    position,
                    date.fromisoformat(day),
                    home is not None and away is not None,
                    tuple(counts),
                )
            )
    counts = defaultdict(Counter)
    samples = []
    digest = sha256()
    for games in players.values():
        guard()
        for target in games:
            cutoff = cutoffs.get((target.season, target.week))
            for label, (position, index, _) in TARGETS.items():
                if target.position != position:
                    continue
                for window in POLICY["windows"]:
                    coverage = counts[f"{target.season}/{label}/{window}"]
                    if (
                        cutoff is None
                        or not target.settled
                        or not valid_count(target.counts[index])
                    ):
                        coverage["unresolved_target"] += 1
                        continue
                    reason, prior = select_history(target, games, cutoff, window, index)
                    coverage[reason] += 1
                    if prior:
                        samples.append((label, window, target, prior))
                        digest.update(
                            _json(
                                [
                                    label,
                                    window,
                                    target.player,
                                    target.team,
                                    target.game,
                                    target.season,
                                    target.week,
                                    cutoff.isoformat(),
                                    target.counts[index],
                                    [(p.game, p.team, p.counts[index]) for p in prior],
                                ]
                            )
                            + b"\n"
                        )
    if {(t.season, label, window) for label, window, t, _ in samples} != {
        (season, label, window)
        for season in range(2020, 2024)
        for label in TARGETS
        for window in POLICY["windows"]
    }:
        raise ValueError("Frozen cohort does not cover every specified slice.")
    return {
        "catalog_sha256": expected,
        "cohort_sha256": digest.hexdigest(),
        "unique_player_games": len(seen),
        "counts": counts,
        "diagnostics": diagnostics,
        "policy": POLICY,
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "os": platform.platform(),
        },
        "source_sha256": {
            Path(path).name: _digest(Path(path))
            for path in (
                __file__,
                nfl_ppr_baseline.__file__,
                nfl_ppr_components.__file__,
                nfl_research_catalog.__file__,
            )
        },
    }, samples


def summarize(rows):
    first = [float(x) for _, x, _ in rows]
    second = [float(y) for _, _, y in rows]
    return {
        "rows": len(rows),
        "incumbent": _metrics(first),
        "challenger": _metrics(second),
        "paired_mae_change": float(
            sum(abs(y) - abs(x) for _, x, y in rows) / len(rows)
        ),
        "realized_counts": Counter(actual for actual, _, _ in rows),
        "error_histograms": [
            Counter(int(5 * (error // 5)) for error in series)
            for series in (first, second)
        ],
    }


def evaluate(samples, guard):
    grouped = defaultdict(list)
    for number, (label, window, target, history) in enumerate(samples):
        if number % 256 == 0:
            guard()
        _, index, _ = TARGETS[label]
        actual = target.counts[index]
        left, right = predict([p.counts[index] for p in history])
        split = "validation" if target.season == 2023 else "development"
        for key in (
            f"{split}/{label}/{window}",
            f"{target.season}/{target.week}/{label}/{window}",
        ):
            grouped[key].append((actual, left - actual, right - actual))
    report = {}
    for key, rows in grouped.items():
        guard()
        summary = summarize(rows)
        if key.startswith(("development/", "validation/")):
            for subgroup, mask in (("zero", False), ("positive", True)):
                subset = [row for row in rows if bool(row[0]) == mask]
                summary[subgroup] = summarize(subset) if subset else {"rows": 0}
        report[key] = summary
    decisions = {}
    for label, (_, _, threshold) in TARGETS.items():
        for window in POLICY["windows"]:
            key = f"{label}/{window}"
            weeks = [
                rows
                for name, rows in grouped.items()
                if name.startswith("2023/") and name.endswith(f"/{key}")
            ]
            wins = sum(sum(abs(y) - abs(x) for _, x, y in week) < 0 for week in weeks)
            rows = grouped[f"validation/{key}"]
            total_left = sum(abs(x) for _, x, _ in rows)
            gain = sum(abs(x) - abs(y) for _, x, y in rows)
            checks = {
                "absolute_mae": gain >= Fraction(threshold) * len(rows),
                "relative_mae": gain >= Fraction(1, 50) * total_left,
                "rmse": sum(y * y for _, _, y in rows)
                <= Fraction(51, 50) ** 2 * sum(x * x for _, x, _ in rows),
                "weekly": bool(weeks) and 3 * wins >= 2 * len(weeks),
            }
            decisions[key] = {
                "qualifies": all(checks.values()),
                "checks": checks,
                "weeks_won": wins,
                "weeks": len(weeks),
            }
    return report, decisions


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
            raise RuntimeError(
                "Wall-time or process peak working-set ceiling exceeded."
            )

    def write(name, value):
        data = _json(value) + b"\n"
        if (
            len(data)
            + sum(p.stat().st_size for p in args.receipt_dir.iterdir() if p.is_file())
            > limits["new_artifact_bytes"]
        ):
            raise RuntimeError("Artifact ceiling exceeded.")
        with (args.receipt_dir / name).open("xb") as stream:
            stream.write(data)

    try:
        guard()
        receipt, samples = freeze(args.catalog, args.catalog_sha256, guard)
        guard()
        if args.mode == "freeze":
            write("freeze.json", receipt)
            return
        frozen = args.receipt_dir / "freeze.json"
        if _json(receipt) != _json(json.loads(frozen.read_bytes())):
            raise ValueError("Execution inputs differ from the frozen preflight.")
        write("execution-start.json", {"freeze_sha256": _digest(frozen)})
        groups, decisions = evaluate(samples, guard)
        guard()
        write(
            "results.json",
            {
                "groups": groups,
                "decisions": decisions,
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
