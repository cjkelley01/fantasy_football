"""Offline development-only preparation of reviewed nflverse possession rows."""

from dataclasses import replace
from collections import defaultdict
from datetime import date
from math import isfinite
from fantasy_football.nfl_game_forecast import (
    TeamProfile,
    TeamGameObservation,
    context_prediction,
    context_features,
    historical_benchmark,
    configuration_digest,
    sample_game,
)

PBP = {
    2020: "05542194fdf3eed4b99d52847bba784bea3bea77448efa3b3acd6b640b5ab554",
    2021: "4fa691f7e5db3c4ddb61b244f221e993779380166ed6cd20da7673a5bf3cc176",
    2022: "0016adff5a7aa07463042cabea026fd2e002d2fa013f54ee7a4650b90181e59f",
    2023: "9e829a9dc15d240de5254e4c1dc965507a980bc30db59ec80293505c09c0005f",
}


def prepare_game(
    rows, *, season, week, game, played_on, teams, source_sha256, expected_plays
):
    """Caller independently verifies bytes, settled schedule and eligible play inventory."""
    if (
        season not in (2020, 2021, 2022)
        or source_sha256 != PBP[season]
        or len(set(teams)) != 2
        or len(teams) != 2
        or not game
        or not 1 <= week <= 18
        or type(played_on) != date
        or played_on.year not in (season, season + 1)
    ):
        raise ValueError(f"Invalid development game {game}")
    drives = defaultdict(list)
    seen = set()
    owners = {}
    for r in rows:
        pid = r["play_id"]
        team = r["posteam"]
        drive = r["fixed_drive"]
        if (
            (r["game_id"], r["season"], r["week"]) != (game, season, week)
            or {team, r["defteam"]} != set(teams)
            or pid in seen
            or type(pid) is not int
            or type(drive) is not int
            or drive < 1
            or owners.setdefault(drive, team) != team
        ):
            raise ValueError(f"Invalid possession {game}/{drive}/{pid}")
        seen.add(pid)
        drives[team, drive].append(r)
    if seen != set(expected_plays) or len(seen) != len(expected_plays):
        raise ValueError(f"Incomplete plays {game}")
    profiles = {}
    detail = {}
    for team in teams:
        groups = {d: v for (t, d), v in drives.items() if t == team}
        plays = [p for group in groups.values() for p in group]
        for d, v in groups.items():
            durations = {p["drive_time_of_possession"] for p in v}
            if len(durations) != 1:
                raise ValueError(f"Conflicting duration {game}/{d}")
            m, s = map(int, durations.pop().split(":"))
            if m < 0 or not 0 <= s < 60:
                raise ValueError(f"Invalid duration {game}/{d}")
            detail[team, d] = (len(v), 60 * m + s)
        passes = [p for p in plays if p["play_type"] == "pass"]
        runs = [p for p in plays if p["play_type"] == "run"]
        kicks = [p for p in plays if p["play_type"] == "field_goal"]

        def total(group, key, flag=True):
            values = [p[key] for p in group]
            if any(
                type(x) not in (int, float)
                or not isfinite(x)
                or (flag and x not in (0, 1))
                for x in values
            ):
                raise ValueError(f"Invalid {key} {game}/{team}")
            return sum(values)

        sacks = total(passes, "sack")
        attempts = len(passes) - sacks
        catches = total(passes, "complete_pass")
        snaps = len(passes) + len(runs)
        if (
            not min(attempts, catches, len(runs))
            or any(
                p["field_goal_result"] not in ("made", "missed", "blocked")
                for p in kicks
            )
            or len(plays) != snaps + len(kicks)
        ):
            raise ValueError(f"Unsupported play or empty denominator {game}/{team}")
        profiles[team] = TeamProfile(
            snaps / len(groups),
            sum(detail[team, d][1] for d in groups) / snaps,
            len(passes) / snaps,
            catches / attempts,
            total([p for p in passes if p["complete_pass"]], "passing_yards", False)
            / catches,
            total(runs, "rushing_yards", False) / len(runs),
            sacks / len(passes),
            total(passes, "interception") / attempts,
            total(runs, "fumble_lost") / len(runs),
            total(passes, "pass_touchdown") / attempts,
            total(runs, "rush_touchdown") / len(runs),
            len(kicks) / len(groups),
            sum(p["field_goal_result"] == "made" for p in kicks) / len(kicks)
            if kicks
            else None,
        )
    return detail, tuple(
        TeamGameObservation(
            game,
            season,
            week,
            played_on,
            t,
            o,
            profiles[t],
            profiles[o],
            True,
            source_sha256,
        )
        for t, o in (teams, teams[::-1])
    )


def compare(request, history, model, roles, remainder, path):
    if request.season not in (2020, 2021, 2022, 2023) or any(
        o.season not in (2020, 2021, 2022, 2023) or o.season > request.season
        for o in history
    ):
        raise ValueError("Protected comparison partition")
    teams = (request.home, request.away)
    output = {}
    for label, profiles in (
        ("history", {t: historical_benchmark(request, history, t) for t in teams}),
        (
            "ridge",
            {
                t: context_prediction(model, context_features(request, history, t))
                for t in teams
            },
        ),
    ):
        for family in ("aggregate-v1", "drive-v1"):
            bound = replace(
                request,
                configuration_sha256=configuration_digest(
                    profiles, roles, remainder, family
                ),
            )
            output[label, family] = sample_game(
                bound, profiles, roles, remainder, path, family=family
            )
    return output
