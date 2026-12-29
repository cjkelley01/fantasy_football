from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta

import pytest

from fantasy_football.nfl_game_forecast import (
    ContextExample,
    GameRequest,
    PlayerRole,
    TeamGameObservation,
    TeamProfile,
    configuration_digest,
    context_features,
    context_prediction,
    fit_context,
    historical_benchmark,
    sample_game,
)


def refs():
    profile = TeamProfile(
        6, 30, 0.55, 0.6, 11, 4, 0.06, 0.03, 0.02, 0.05, 0.03, 0.3, 0.85
    )
    request = GameRequest(
        "g",
        2023,
        10,
        "A",
        "B",
        date(2023, 11, 1),
        "2023-10-31T10:00:00+00:00",
        "a" * 64,
        "b" * 64,
        "c" * 64,
        7,
    )
    roles = (
        PlayerRole("qb", "A", "QB", 1, (5, 0, 1, 0), evidence="fixture"),
        PlayerRole("wr", "A", "WR", 1, (0, 5, 0, 0), evidence="fixture"),
        PlayerRole(
            "inactive",
            "A",
            "RB",
            0,
            (0, 1, 5, 0),
            unavailable_team_multiplier=0.9,
            evidence="fixture",
        ),
        PlayerRole(
            "rookie", "B", "RB", 1, (0, 2, 4, 0), evidence="explicit rookie assumption"
        ),
    )
    return request, profile, roles


def test_joint_game_reconciles_and_absolute_path_replays():
    req, p, roles = refs()
    profiles = {"A": p, "B": p}
    remainder = {"A": (1, 1, 1, 1), "B": (1, 1, 1, 1)}

    req = replace(
        req,
        configuration_sha256=configuration_digest(
            profiles, roles, remainder, "drive-v1"
        ),
    )

    def run(i):
        return sample_game(req, profiles, roles, remainder, i)

    paths = [run(i) for i in range(3)]
    with ThreadPoolExecutor(2) as executor:
        assert list(executor.map(run, [2, 0, 1])) == [paths[2], paths[0], paths[1]]
    for path in paths:
        assert path["remaining_seconds"] == 0
        assert not path["players"]["inactive"]["participated"]
        assert not any(path["players"]["inactive"]["stats"].values())
        for team, stats in path["teams"].items():
            assert (
                stats["passing_yards"] == stats["receiving_yards"]
                and stats["attempts"] == stats["targets"]
            )
            assert (
                stats["points"]
                == 6 * (stats["passing_tds"] + stats["rushing_tds"])
                + stats["extra_points_made"]
                + 3 * stats["field_goals_made"]
            )
            assert (
                stats["plays"] == stats["attempts"] + stats["carries"] + stats["sacks"]
            )
            assert path["remainder"][team]["drives"] > 0
    assert paths[0]["scenario_sha256"] != paths[1]["scenario_sha256"]
    assert (
        sample_game(
            replace(
                req,
                configuration_sha256=configuration_digest(
                    profiles, roles, remainder, "aggregate-v1"
                ),
            ),
            profiles,
            roles,
            remainder,
            0,
            family="aggregate-v1",
        )["scenario_sha256"]
        != paths[0]["scenario_sha256"]
    )


def test_historical_and_context_fit_restricted_to_development():
    req, p, _ = refs()
    observations = tuple(
        TeamGameObservation(
            f"old{i}",
            2023,
            i,
            date(2023, 9, 1) + timedelta(days=i * 7),
            t,
            "C",
            p,
            p,
            True,
            "a" * 64,
        )
        for t in ("A", "B")
        for i in range(1, 7)
    )
    assert historical_benchmark(req, observations, "A") == p
    features = context_features(req, observations, "A")
    examples = [ContextExample(str(i), "A", 2021, features, p) for i in range(3)]
    prediction = context_prediction(fit_context(examples), features)
    assert prediction.pass_rate == pytest.approx(p.pass_rate)
    with pytest.raises(ValueError, match="Development-only"):
        fit_context([ContextExample("bad", "A", 2024, features, p)])
    with pytest.raises(ValueError, match="Incomplete"):
        historical_benchmark(req, observations[:2], "A")
