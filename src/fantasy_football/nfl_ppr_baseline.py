"""Freeze and replay the bounded, retrospective nflfastR PPR baseline comparison."""

import argparse
import itertools
import json
import math
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from hashlib import file_digest, sha256
from pathlib import Path
from time import monotonic

from fantasy_football import nfl_offensive_research
from fantasy_football.nfl_offensive_research import POSITIONS, PriorGame, prior_history
from fantasy_football.nfl_research_catalog import SCORING_ID, SIGNED_SCORING, audit_ppr

POLICY = {
    "research_only": True,
    "development": [2020, 2021, 2022],
    "validation": [2023],
    "positions": sorted(POSITIONS),
    "windows": [4, 8],
    "cutoff": "Earliest saved scheduled game date of the target regular-season week",
    "history": "Earlier regular-season week and strictly before cutoff minus seven days",
    "missing_history": "Reject incomplete selected window without replacing any history",
    "opportunity": "Pass attempts + carries + targets for QB, RB, WR and TE",
    "zero_opportunity": "Keep explicit zero games, exclude zero-total windows for all candidates",
    "candidates": {
        "rolling": "Equal-weight mean of signed points",
        "recency": "Weights N through 1 in most-recent-first order",
        "opportunity": "Recency-weighted opportunities times total signed points / total opportunities",
    },
    "resources": {
        "workers": 1,
        "seconds": 300,
        "peak_bytes": 512 * 1024**2,
        "labeled_player_games": 40000,
        "new_artifact_bytes": 100 * 1024**2,
    },
}


@dataclass(frozen=True)
class Sample:
    target: PriorGame
    window: int
    history: tuple[PriorGame, ...]


def predict(history):
    """Return three frozen estimates from one admitted recent-first history."""
    with localcontext() as context:
        context.prec = 28
        n = len(history)
        scores = [game.label for game in history]
        volume = [game.opportunity for game in history]
        weights = range(n, 0, -1)
        weight_sum = sum(weights)
        return (
            sum(scores) / n,
            sum(a * b for a, b in zip(scores, weights, strict=True)) / weight_sum,
            (
                Decimal(sum(a * b for a, b in zip(volume, weights, strict=True)))
                / weight_sum
            )
            * sum(scores)
            / sum(volume),
        )


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def _add_disposition(counts, game, position, window, key):
    counts[f"{game.season}/{position}/{window}"][key] += 1


def freeze(catalog, expected_digest, guard):
    if _digest(catalog) != expected_digest:
        raise ValueError("Catalog SHA-256 differs from reviewed input.")
    components = ",".join(f"p.{name}" for name in SIGNED_SCORING)
    grouped = defaultdict(list)
    cutoffs = {}
    eligible_positions = {}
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
            raise ValueError(
                "Scoring transform differs from the audited specification."
            )
        for season, week, cutoff in db.execute("""
            SELECT season,week,min(gameday) FROM games
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            GROUP BY season,week HAVING count(gameday)=count(*)
        """):
            cutoffs[season, week] = date.fromisoformat(cutoff)
        query = f"""SELECT p.game_id,p.player_id,p.season,p.week,p.position,
            g.gameday,g.home_score,g.away_score,p.attempts,p.carries,p.targets,
            p.fantasy_points_ppr,{components},g.season,g.week,g.home_team,g.away_team,
            p.team,p.opponent_team
            FROM player_game p LEFT JOIN games g USING(game_id)
            WHERE p.season BETWEEN 2020 AND 2023 AND p.season_type='REG'
              AND p.position IN ('QB','RB','WR','TE')
            ORDER BY p.season,p.week,p.player_id,p.game_id"""
        seen = set()
        for index, row in enumerate(db.execute(query), 1):
            if index > POLICY["resources"]["labeled_player_games"]:
                raise ValueError("Labeled player-game budget exceeded.")
            if index % 512 == 0:
                guard()
            (
                gid,
                player,
                season,
                week,
                position,
                played_on,
                home,
                away,
                attempts,
                carries,
                targets,
                reference,
                *remaining,
            ) = row
            *fields, game_season, game_week, home_team, away_team, team, opponent = (
                remaining
            )
            if not gid or not player or (player, gid) in seen:
                raise ValueError("Missing or duplicate player-game identity.")
            seen.add((player, gid))
            if (
                (season, week) != (game_season, game_week)
                or {team, opponent} != {home_team, away_team}
                or not played_on
            ):
                raise ValueError(
                    "Missing or conflicting schedule join in frozen input."
                )
            score = audit_ppr(dict(zip(SIGNED_SCORING, fields, strict=True)))
            if (
                score is not None
                and reference is not None
                and abs(score - Decimal(str(reference))) > Decimal(".000001")
            ):
                raise ValueError("PPR label disagrees with audited reference.")
            values = (attempts, carries, targets)
            opportunity = (
                sum(values)
                if all(type(value) is int and value >= 0 for value in values)
                else None
            )
            game = PriorGame(
                gid,
                player,
                season,
                week,
                date.fromisoformat(played_on),
                home is not None and away is not None,
                score if reference is not None else None,
                opportunity,
            )
            grouped[player].append(game)
            eligible_positions[player, gid] = position
    counts = defaultdict(Counter)
    cohort = sha256()
    samples = []
    for index, games in enumerate(grouped.values()):
        if index % 64 == 0:
            guard()
        for target in games:
            position = eligible_positions[target.player_id, target.game_id]
            cutoff = cutoffs.get((target.season, target.week))
            for window in POLICY["windows"]:
                if not target.settled or target.label is None or cutoff is None:
                    _add_disposition(
                        counts, target, position, window, "unresolved_target"
                    )
                    continue
                # Target volume is deliberately irrelevant to admission.
                history = prior_history(
                    games,
                    player_id=target.player_id,
                    season=target.season,
                    week=target.week,
                    cutoff=cutoff,
                    window=window,
                )
                if not history:
                    _add_disposition(
                        counts, target, position, window, "ineligible_history"
                    )
                    continue
                _add_disposition(counts, target, position, window, "eligible")
                cohort.update(
                    _json(
                        [
                            position,
                            target.season,
                            target.week,
                            target.player_id,
                            target.game_id,
                            str(target.label),
                            window,
                            [[g.game_id, str(g.label), g.opportunity] for g in history],
                        ]
                    )
                    + b"\n"
                )
                samples.append((position, Sample(target, window, history)))
    if {sample.target.season for _, sample in samples} != {2020, 2021, 2022, 2023}:
        raise ValueError("Frozen season coverage differs from protocol.")
    receipt = {
        "catalog_sha256": expected_digest,
        "transform": SCORING_ID,
        "scoring_weights": SIGNED_SCORING,
        "cohort_sha256": cohort.hexdigest(),
        "unique_player_games": len(seen),
        "counts": counts,
        "policy": POLICY,
        "source_sha256": {
            "runner": _digest(Path(__file__)),
            "research_helpers": _digest(Path(nfl_offensive_research.__file__)),
        },
    }
    return receipt, samples


def evaluate(samples, guard):
    groups = defaultdict(list)
    for index, (position, sample) in enumerate(samples):
        if index % 512 == 0:
            guard()
        target = sample.target
        errors = tuple(float(value - target.label) for value in predict(sample.history))
        split = "validation" if target.season == 2023 else "development"
        for key in (
            f"{split}/{position}/{sample.window}",
            f"{target.season}/{target.week}/{position}/{sample.window}",
        ):
            groups[key].append(errors)
    result = {}
    for key, rows in groups.items():
        n = len(rows)
        metrics = {}
        for index, name in enumerate(POLICY["candidates"]):
            errors = [row[index] for row in rows]
            metrics[name] = {
                "mae": math.fsum(abs(x) for x in errors) / n,
                "rmse": math.sqrt(math.fsum(x * x for x in errors) / n),
                "signed_error": math.fsum(errors) / n,
            }
        result[key] = {
            "rows": n,
            "metrics": metrics,
            "paired_mae_difference": {
                f"{left}-{right}": math.fsum(abs(row[i]) - abs(row[j]) for row in rows)
                / n
                for (i, left), (j, right) in itertools.combinations(
                    enumerate(POLICY["candidates"]), 2
                )
            },
        }
    return result


def _windows_peak():
    import ctypes as c

    class Counters(c.Structure):
        _fields_ = [("cb", c.c_ulong), ("faults", c.c_ulong)] + [
            (name, c.c_size_t)
            for name in (
                "peak",
                "working",
                "peak_paged",
                "paged",
                "peak_nonpaged",
                "nonpaged",
                "pagefile",
                "peak_pagefile",
            )
        ]

    counters = Counters()
    counters.cb = c.sizeof(counters)
    c.windll.kernel32.GetCurrentProcess.restype = c.c_void_p
    if not c.windll.psapi.GetProcessMemoryInfo(
        c.c_void_p(c.windll.kernel32.GetCurrentProcess()),
        c.byref(counters),
        counters.cb,
    ):
        raise RuntimeError("Unable to verify process working-set budget.")
    return counters.peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("catalog_sha256")
    parser.add_argument("receipt_dir", type=Path)
    args = parser.parse_args()
    start = monotonic()
    resources = POLICY["resources"]

    def guard():
        if (
            monotonic() - start >= resources["seconds"]
            or _windows_peak() > resources["peak_bytes"]
        ):
            raise RuntimeError("Wall time or working-set budget exceeded.")

    def write(name, data):
        content = _json(data)
        used = sum(p.stat().st_size for p in args.receipt_dir.iterdir() if p.is_file())
        if used + len(content) > resources["new_artifact_bytes"]:
            raise RuntimeError("Private output budget exceeded.")
        with (args.receipt_dir / name).open("xb") as stream:
            stream.write(content + b"\n")

    guard()
    receipt, samples = freeze(args.catalog, args.catalog_sha256, guard)
    guard()
    if args.mode == "freeze":
        write("freeze.json", receipt)
        return
    if _json(receipt) != _json(
        json.loads((args.receipt_dir / "freeze.json").read_bytes())
    ):
        raise ValueError(
            "Preflight does not reproduce the frozen catalog, cohort and policy."
        )
    write(
        "execution-start.json",
        {"frozen_receipt_sha256": _digest(args.receipt_dir / "freeze.json")},
    )
    try:
        metrics = evaluate(samples, guard)
        guard()
        write(
            "results.json",
            {
                "groups": metrics,
                "seconds": monotonic() - start,
                "peak_working_set_bytes": _windows_peak(),
                "frozen_receipt_sha256": _digest(args.receipt_dir / "freeze.json"),
            },
        )
    except Exception as error:
        write("execution-failure.json", {"error_type": type(error).__name__})
        raise


if __name__ == "__main__":
    main()
