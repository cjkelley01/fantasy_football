from dataclasses import replace
from datetime import date
from fractions import Fraction

import pytest

from fantasy_football.nfl_ppr_components import (
    WEIGHTS,
    Accounting,
    Game,
    Production,
    account,
    forecasts,
    history,
)


def production(attempts=0, carries=0, targets=0, **stats):
    return Production(attempts, carries, targets, dict.fromkeys(WEIGHTS, 0) | stats)


@pytest.mark.parametrize(
    ("position", "row", "expected"),
    [
        (
            "QB",
            production(
                20,
                3,
                1,
                passing_yards=100,
                rushing_yards=-5,
                receptions=1,
                receiving_yards=20,
                passing_tds=1,
                receiving_tds=1,
                passing_interceptions=1,
                sack_fumbles_lost=1,
                passing_2pt_conversions=1,
            ),
            Accounting(Fraction("14.5"), Fraction("3.5"), Fraction(8), Fraction(3)),
        ),
        (
            "RB",
            production(
                0,
                5,
                0,
                rushing_yards=20,
                rushing_tds=1,
                receiving_yards=10,
                special_teams_tds=1,
            ),
            Accounting(Fraction(15), Fraction(2), Fraction(12), Fraction(1)),
        ),
        (
            "WR",
            production(
                2,
                0,
                3,
                passing_yards=30,
                rushing_yards=-3,
                receptions=2,
                receiving_yards=25,
                passing_tds=1,
                receiving_fumbles_lost=1,
            ),
            Accounting(Fraction("7.4"), Fraction("4.5"), Fraction(2), Fraction(".9")),
        ),
        (
            "TE",
            production(0, 0, 2, receiving_yards=18, receiving_2pt_conversions=1),
            Accounting(Fraction("3.8"), Fraction(0), Fraction(2), Fraction("1.8")),
        ),
    ],
)
def test_signed_accounting_partitions_every_component(position, row, expected):
    observed = account(position, row)
    assert observed == expected
    assert observed.total == observed.volume + observed.events + observed.residual
    assert forecasts(position, [row] * 4) == (expected, expected)


def test_weighting_excludes_zero_denominator_yards_from_pooled_rate():
    latest = production(10, 0, 0, passing_yards=50, rushing_yards=-5)
    older = production(20, 0, 0, passing_yards=200)
    incumbent, challenger = forecasts("QB", [latest, latest, older, older])
    assert incumbent.volume == Fraction(5)
    assert challenger.volume == Fraction(13, 3)
    assert challenger.residual == Fraction(-1, 4)


def test_receiving_efficiency_keeps_zero_catch_yards_in_residual():
    latest = production(0, 0, 4, receptions=2, receiving_yards=20)
    older = production(0, 0, 2, receptions=0, receiving_yards=40)
    incumbent, challenger = forecasts("WR", [latest, latest, older, older])
    assert challenger.volume == Fraction(34, 15)
    assert challenger.residual == incumbent.residual == Fraction(2)


def test_history_checks_latest_window_without_backfilling():
    prior = Game("a", "p", 2022, 1, "RB", date(2022, 9, 1), True, production(carries=1))
    target = replace(prior, game_id="target", season=2023, week=8)
    cutoff = date(2023, 10, 20)
    games = [
        replace(prior, game_id=str(i), week=i, played_on=date(2022, 9, i))
        for i in range(1, 6)
    ]
    noise = [
        replace(target, game_id="same-week", played_on=date(2023, 9, 15)),
        replace(target, game_id="future", week=7, played_on=date(2023, 10, 22)),
        replace(target, game_id="embargo", week=7, played_on=date(2023, 10, 13)),
    ]
    status, admitted = history(target, games + noise, cutoff, 4)
    assert status == "eligible"
    assert [game.game_id for game in admitted] == ["5", "4", "3", "2"]
    assert history(target, games, cutoff, 8)[0] == "short_history"
    assert (
        history(target, games[:-1] + [replace(games[-1], position="WR")], cutoff, 4)[0]
        == "position_change"
    )
    assert (
        history(target, games[:-1] + [replace(games[-1], production=None)], cutoff, 4)[
            0
        ]
        == "incomplete_history"
    )
    assert (
        history(
            target, [replace(g, production=production()) for g in games], cutoff, 4
        )[0]
        == "zero_volume_history"
    )
