"""Offline conditional usage preparation and ridge evaluation; no production entry point.

The caller must independently review the sealed cohort before granting one run.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite, sqrt
from statistics import fmean

from fantasy_football.nfl_usage_research import valid_count

TARGETS = {
    "QB": (("attempts", 0, 0.50),),
    "RB": (("carries", 1, 0.25), ("targets", 2, 0.15)),
    "WR": (("targets", 2, 0.15),),
    "TE": (("targets", 2, 0.15),),
}
WINDOWS = (4, 8)
FEATURES = (
    "rolling_mean",
    "pooled_share",
    "mean_offense_snap_fraction",
    "recent_two_minus_older_snap_fraction",
    "prior_four_own_team_volume",
    "prior_four_opponent_faced_volume",
    "same_team_fraction",
)
POLICY = {
    "version": "conditional-role-ridge-v1",
    "history": WINDOWS,
    "features": FEATURES,
    "targets": TARGETS,
    "development": [2020, 2021, 2022],
    "validation": [2023],
    "penalty": 0.10,
    "minimum_rows": 500,
    "minimum_weeks": 12,
    "minimum_week_rows": 20,
    "embargo_days": 7,
    "maximum_games": 40000,
    "maximum_seconds": 600,
    "maximum_memory_bytes": 512 * 1024**2,
    "maximum_artifact_bytes": 100 * 1024**2,
}


@dataclass(frozen=True)
class Game:
    id: str
    season: int
    week: int
    day: date
    home: str
    away: str
    settled: bool


@dataclass(frozen=True)
class RoleRow:
    player: str
    game: Game
    team: str
    position: str
    played: bool | None
    counts: tuple[int | None, ...]
    snap_fraction: float | None


@dataclass(frozen=True)
class Sample:
    key: tuple[str, str, str, int]
    season: int
    week: int
    history: tuple[str, ...]
    features: tuple[float, ...]
    actual: int


def construct(
    games: tuple[Game, ...],
    rows: tuple[RoleRow, ...],
    team_counts: dict[tuple[str, str], tuple[int | None, ...]],
    guard=lambda: None,
):
    """Use union ledger of stat and snap records; missing joins interrupt histories.

    This contract is conditional on verified positive snaps, not full enrollment.
    Every row in the independently reviewed ledger, including unresolved rows and
    other positions, must be supplied. No complete-case filtering before history selection.
    """
    if len(rows) > POLICY["maximum_games"]:
        raise ValueError("Player-game limit exceeded")
    index = {g.id: g for g in games}
    if len(index) != len(games) or any(
        g.season not in range(2020, 2024) or g.home == g.away or not 1 <= g.week <= 18
        for g in games
    ):
        raise ValueError("Invalid or protected schedule")
    week_start = {}
    team_games = defaultdict(list)
    for g in games:
        key = (g.season, g.week)
        week_start[key] = min(g.day, week_start.get(key, g.day))
        for team in (g.home, g.away):
            team_games[team].append(g)
    players = defaultdict(list)
    seen = set()
    for row in rows:
        key = (row.player, row.game.id)
        if (
            key in seen
            or not row.player
            or index.get(row.game.id) != row.game
            or row.team not in (row.game.home, row.game.away)
            or len(row.counts) != 3
        ):
            raise ValueError("Conflicting player-game ledger")
        seen.add(key)
        players[row.player].append(row)
    for (gid, team), counts in team_counts.items():
        if (
            gid not in index
            or team not in (index[gid].home, index[gid].away)
            or len(counts) != 3
        ):
            raise ValueError("Conflicting team-game ledger")
    coverage = defaultdict(Counter)
    samples = []

    def earlier(g, target, cutoff):
        return (g.season, g.week) < (target.season, target.week) and g.day < cutoff

    def volume(team, target, cutoff, channel, faced=False):
        recent = sorted(
            (g for g in team_games[team] if earlier(g, target, cutoff)),
            key=lambda g: (g.day, g.id),
            reverse=True,
        )[:4]
        values = []
        for g in recent:
            side = (g.away if g.home == team else g.home) if faced else team
            value = team_counts.get((g.id, side), (None,) * 3)[channel]
            if not g.settled or not valid_count(value):
                return None
            values.append(value)
        return (
            fmean(values)
            if len(values) == 4 and len({g.day for g in recent}) == 4
            else None
        )

    for player, ledger in sorted(players.items()):
        guard()
        for target in sorted(ledger, key=lambda r: (r.game.day, r.game.id)):
            if target.position not in TARGETS:
                continue
            g = target.game
            cutoff = week_start[g.season, g.week] - timedelta(days=7)
            opponent = g.away if target.team == g.home else g.home
            prior = sorted(
                (
                    r
                    for r in ledger
                    if r.played is not False and earlier(r.game, g, cutoff)
                ),
                key=lambda r: (r.game.day, r.game.id),
                reverse=True,
            )
            for name, channel, _ in TARGETS[target.position]:
                for window in WINDOWS:
                    count = coverage[f"{g.season}/{target.position}/{name}/{window}"]
                    if (
                        not g.settled
                        or target.played is not True
                        or not valid_count(target.counts[channel])
                    ):
                        count["unresolved_target"] += 1
                        continue
                    selected = prior[:window]
                    if len(selected) != window:
                        count["short_history"] += 1
                        continue
                    if len({r.game.day for r in selected}) != window or any(
                        r.position != target.position
                        or r.played is not True
                        or not r.game.settled
                        or not valid_count(r.counts[channel])
                        or r.snap_fraction is None
                        or not isfinite(r.snap_fraction)
                        or not 0 <= r.snap_fraction <= 1
                        for r in selected
                    ):
                        count["incomplete_history"] += 1
                        continue
                    totals = [
                        team_counts.get((r.game.id, r.team), (None,) * 3)[channel]
                        for r in selected
                    ]
                    if any(
                        not valid_count(v) or r.counts[channel] > v
                        for r, v in zip(selected, totals, strict=True)
                    ) or not sum(totals):
                        count["missing_share"] += 1
                        continue
                    own = volume(target.team, g, cutoff, channel)
                    faced = volume(opponent, g, cutoff, channel, True)
                    if own is None or faced is None:
                        count["missing_context"] += 1
                        continue
                    snaps = [r.snap_fraction for r in selected]
                    vals = [r.counts[channel] for r in selected]
                    features = (
                        fmean(vals),
                        sum(vals) / sum(totals),
                        fmean(snaps),
                        fmean(snaps[:2]) - fmean(snaps[2:]),
                        own,
                        faced,
                        sum(r.team == target.team for r in selected) / window,
                    )
                    samples.append(
                        Sample(
                            (player, g.id, target.position + "/" + name, window),
                            g.season,
                            g.week,
                            tuple(r.game.id for r in selected),
                            features,
                            target.counts[channel],
                        )
                    )
                    count["eligible"] += 1
    return tuple(sorted(samples, key=lambda s: s.key)), dict(coverage)


def solve(matrix, rhs):
    """Small deterministic pivoted linear-system solver."""
    a = [list(row) + [value] for row, value in zip(matrix, rhs, strict=True)]
    for i in range(len(a)):
        pivot = max(range(i, len(a)), key=lambda j: abs(a[j][i]))
        a[i], a[pivot] = a[pivot], a[i]
        if abs(a[i][i]) < 1e-12:
            raise ValueError("Singular ridge system")
        divisor = a[i][i]
        a[i] = [v / divisor for v in a[i]]
        for j in range(len(a)):
            if j != i:
                factor = a[j][i]
                a[j] = [v - factor * w for v, w in zip(a[j], a[i], strict=True)]
    return tuple(row[-1] for row in a)


def fit(development):
    if not development or any(s.season not in (2020, 2021, 2022) for s in development):
        raise ValueError("Training requires development rows only")
    cols = list(zip(*(s.features for s in development), strict=True))
    center = tuple(fmean(col) for col in cols)
    scales = tuple(
        sqrt(fmean((v - m) ** 2 for v in col)) or 1.0
        for col, m in zip(cols, center, strict=True)
    )

    def transform(s):
        return (
            1.0,
            *(
                (v - m) / scale
                for v, m, scale in zip(s.features, center, scales, strict=True)
            ),
        )

    design = [transform(s) for s in development]
    residual = [s.actual - s.features[0] for s in development]
    n = len(design)
    size = len(center) + 1
    gram = [
        [
            sum(row[i] * row[j] for row in design) / n + (0.10 if i == j and i else 0)
            for j in range(size)
        ]
        for i in range(size)
    ]
    rhs = [
        sum(row[i] * y for row, y in zip(design, residual, strict=True)) / n
        for i in range(size)
    ]
    coefficients = solve(gram, rhs)
    return center, scales, coefficients


def predict(model, s):
    center, scales, coefficients = model
    x = (
        1.0,
        *(
            (v - m) / scale
            for v, m, scale in zip(s.features, center, scales, strict=True)
        ),
    )
    return s.features[0], max(
        0.0, s.features[0] + sum(a * b for a, b in zip(x, coefficients, strict=True))
    )


def metrics(errors):
    return {
        "mae": fmean(abs(e) for e in errors),
        "rmse": sqrt(fmean(e * e for e in errors)),
        "bias": fmean(errors),
    }


def evaluate(samples, guard=lambda: None):
    grouped = defaultdict(list)
    seen = set()
    for s in samples:
        if (
            s.key in seen
            or s.season not in range(2020, 2024)
            or len(s.features) != len(FEATURES)
            or not all(isfinite(x) for x in s.features)
            or not valid_count(s.actual)
        ):
            raise ValueError("Invalid or protected frozen row")
        seen.add(s.key)
        grouped[s.key[2:]].append(s)
    out = {}
    for position, targets in TARGETS.items():
        for name, _, threshold in targets:
            for window in WINDOWS:
                key = (position + "/" + name, window)
                guard()
                rows = grouped[key]
                training = [s for s in rows if s.season <= 2022]
                validation = [s for s in rows if s.season == 2023]
                weeks = {
                    week
                    for week, count in Counter(s.week for s in validation).items()
                    if count >= POLICY["minimum_week_rows"]
                }
                admitted = (
                    len(training) >= 500
                    and len(validation) >= 500
                    and len(weeks) >= POLICY["minimum_weeks"]
                )
                namekey = f"{key[0]}/{window}"
                if not admitted:
                    out[namekey] = {
                        "status": "inconclusive",
                        "development": len(training),
                        "validation": len(validation),
                        "weeks": len(weeks),
                    }
                    continue
                model = fit(training)
                paired = defaultdict(list)
                for s in validation:
                    a, b = predict(model, s)
                    paired[s.week].append((s.actual, a - s.actual, b - s.actual))
                flat = [r for block in paired.values() for r in block]

                def summary(block):
                    return (
                        {
                            "rows": len(block),
                            "baseline": metrics([r[1] for r in block]),
                            "challenger": metrics([r[2] for r in block]),
                            "paired_mae_gain": fmean(
                                abs(r[1]) - abs(r[2]) for r in block
                            ),
                        }
                        if block
                        else {"rows": 0}
                    )

                report = summary(flat)
                a = report["baseline"]
                b = report["challenger"]
                gain = report["paired_mae_gain"]
                wins = sum(
                    summary(block)["paired_mae_gain"] > 0
                    for week, block in paired.items()
                    if week in weeks
                )
                checks = {
                    "absolute": gain >= threshold,
                    "relative": a["mae"] > 0 and gain >= 0.02 * a["mae"],
                    "rmse": b["rmse"] <= 1.02 * a["rmse"],
                    "weeks": 3 * wins >= 2 * len(weeks),
                }
                out[namekey] = {
                    **report,
                    "status": "qualifies_for_further_research"
                    if all(checks.values())
                    else "nonqualifying",
                    "checks": checks,
                    "qualified_week_groups": len(weeks),
                    "weeks_won": wins,
                    "development": len(training),
                    "weekly": {
                        str(w): summary(block) for w, block in sorted(paired.items())
                    },
                    "zero": summary([r for r in flat if r[0] == 0]),
                    "positive": summary([r for r in flat if r[0] > 0]),
                }
    return out


def load_catalog(path, expected, guard):
    """Read only the admitted seasons, retaining unresolved stat/snap union rows."""
    import sqlite3
    from contextlib import closing
    from pathlib import Path

    from fantasy_football.nfl_ppr_baseline import _digest
    from fantasy_football.nfl_usage_research import reconcile

    path = Path(path).resolve(strict=True)
    if _digest(path) != expected or any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Catalog seal mismatch")
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        db.execute("PRAGMA query_only=ON")
        diagnostics = reconcile(db)
        guard()
        games = tuple(
            Game(gid, season, week, date.fromisoformat(day), home, away, bool(settled))
            for gid, season, week, day, home, away, settled in db.execute(
                "SELECT game_id,season,week,gameday,home_team,away_team,home_score IS NOT NULL AND away_score IS NOT NULL FROM games WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'"
            )
        )
        index = {g.id: g for g in games}
        team_counts = {}
        for gid, team, *values in db.execute(
            "SELECT game_id,team,attempts,carries,targets FROM team_game WHERE season BETWEEN 2020 AND 2023 AND season_type='REG'"
        ):
            if (gid, team) in team_counts:
                raise ValueError("Duplicate team totals")
            team_counts[gid, team] = tuple(values)
        snap = {}
        stats = {}
        relevant = {
            r[0]
            for r in db.execute(
                "SELECT DISTINCT x.gsis_id FROM snaps s JOIN pfr_crosswalk x ON s.pfr_player_id=x.pfr_id WHERE season BETWEEN 2020 AND 2023 AND game_type='REG' AND position IN ('QB','RB','WR','TE') UNION SELECT DISTINCT player_id FROM player_game WHERE season BETWEEN 2020 AND 2023 AND season_type='REG' AND position IN ('QB','RB','WR','TE')"
            )
        }
        for player, gid, team, position, offense, defense, special, pct in db.execute(
            "SELECT x.gsis_id,s.game_id,s.team,s.position,s.offense_snaps,s.defense_snaps,s.st_snaps,s.offense_pct FROM snaps s JOIN pfr_crosswalk x ON s.pfr_player_id=x.pfr_id WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'"
        ):
            if player not in relevant:
                continue
            if (player, gid) in snap:
                raise ValueError("Ambiguous snap identity")
            played = (
                True
                if any(valid_count(v) and v > 0 for v in (offense, defense, special))
                else None
            )
            snap[player, gid] = (team, position, played, pct)
        for player, gid, team, position, *counts in db.execute(
            "SELECT player_id,game_id,team,position,attempts,carries,targets FROM player_game WHERE season BETWEEN 2020 AND 2023 AND season_type='REG'"
        ):
            if player not in relevant:
                continue
            if (player, gid) in stats:
                raise ValueError("Ambiguous stat identity")
            stats[player, gid] = (team, position, tuple(counts))
        rows = []
        for key in sorted(snap.keys() | stats.keys()):
            if len(rows) >= POLICY["maximum_games"]:
                raise ValueError("Player-game limit exceeded")
            if len(rows) % 256 == 0:
                guard()
            player, gid = key
            s = snap.get(key)
            p = stats.get(key)
            if gid not in index:
                raise ValueError("Unresolved game identity")
            if s and p and s[0] != p[0]:
                raise ValueError("Conflicting affiliation")
            team, position = (s or p)[:2]
            played = s[2] if s else None
            counts = p[2] if p and (not s or p[1] == s[1]) else (None,) * 3
            pct = s[3] if s else None
            # Catalog snap shares are fractional units (0..1).
            fraction = pct if type(pct) in (int, float) and 0 <= pct <= 1 else None
            rows.append(
                RoleRow(player, index[gid], team, position, played, counts, fraction)
            )
    if _digest(path) != expected or any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Catalog changed during read")
    samples, coverage = construct(games, tuple(rows), team_counts, guard)
    return samples, coverage, diagnostics, len(rows)


def main():
    import argparse
    import json
    import platform
    import sqlite3
    from dataclasses import asdict
    from hashlib import sha256
    from pathlib import Path
    from time import monotonic

    from fantasy_football import (
        nfl_ppr_baseline,
        nfl_ppr_components,
        nfl_research_catalog,
        nfl_usage_research,
    )
    from fantasy_football.nfl_ppr_baseline import _digest, _json, _windows_peak

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("catalog_sha256")
    parser.add_argument("receipt_dir", type=Path)
    args = parser.parse_args()
    directory = args.receipt_dir
    start = monotonic()

    def guard():
        if (
            monotonic() - start >= POLICY["maximum_seconds"]
            or _windows_peak() > POLICY["maximum_memory_bytes"]
        ):
            raise RuntimeError("Research resource ceiling exceeded")

    def write(name, value):
        raw = _json(value)
        if (
            len(raw) + sum(p.stat().st_size for p in directory.iterdir() if p.is_file())
            > POLICY["maximum_artifact_bytes"]
        ):
            raise RuntimeError("Artifact ceiling exceeded")
        with (directory / name).open("xb") as f:
            f.write(raw)

    if args.mode == "evaluate":
        freeze_path = directory / "freeze.json"
        identity = _digest(freeze_path)
        if json.loads((directory / "authorization.json").read_bytes()) != {
            "scope": "one_conditional_role_ridge_v1_comparison",
            "freeze_sha256": identity,
        }:
            raise ValueError(
                "Exact reviewed freeze and execution authorization required"
            )
        write("execution-start.json", {"freeze_sha256": identity})
    try:
        guard()
        samples, coverage, diagnostics, n = load_catalog(
            args.catalog, args.catalog_sha256, guard
        )
        cohort = sha256()
        for s in samples:
            cohort.update(_json(asdict(s)) + b"\n")
        week_counts = defaultdict(Counter)
        for sample in samples:
            week_counts[f"{sample.season}/{sample.key[2]}/{sample.key[3]}"][
                str(sample.week)
            ] += 1
        receipt = {
            "catalog_sha256": args.catalog_sha256,
            "cohort_sha256": cohort.hexdigest(),
            "coverage": coverage,
            "week_counts": week_counts,
            "diagnostics": diagnostics,
            "unique_player_games": n,
            "policy": POLICY,
            "environment": {
                "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version,
                "platform": platform.platform(),
            },
            "source_sha256": {
                Path(p).name: _digest(Path(p))
                for p in (
                    __file__,
                    nfl_ppr_baseline.__file__,
                    nfl_ppr_components.__file__,
                    nfl_research_catalog.__file__,
                    nfl_usage_research.__file__,
                )
            },
        }
        if args.mode == "freeze":
            directory.mkdir(parents=True, exist_ok=False)
            write("freeze.json", receipt)
        else:
            if freeze_path.read_bytes() != _json(receipt):
                raise ValueError("Frozen design, cohort or environment changed")
            results = evaluate(samples, guard)
            guard()
            write("results.json", {"freeze_sha256": identity, "results": results})
    except BaseException as error:
        if args.mode == "evaluate":
            write("failure.json", {"type": type(error).__name__, "message": str(error)})
        raise


if __name__ == "__main__":
    main()
