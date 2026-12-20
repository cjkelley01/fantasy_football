from collections import defaultdict
from dataclasses import replace
from datetime import date

import pytest

from fantasy_football.nfl_context_usage import (
    Sample,
    TeamGame,
    contextual_features,
    fit,
)
from fantasy_football.nfl_usage_research import Game


def test_context_excludes_realized_target_values_and_binds_original_team():
    target = Game("P", "new", "B", 2023, 3, "RB", date(2023, 9, 25), True, (0, 20, 2))
    cutoff = date(2023, 9, 24)
    prior = tuple(
        replace(
            target,
            game=str(i),
            team="A",
            season=2022,
            week=i,
            day=date(2022, 9, i),
            counts=(0, 4, 1),
        )
        for i in range(4, 0, -1)
    )
    teams = defaultdict(list)
    originals = {}
    snaps = {}
    for game in prior:
        original = TeamGame(
            game.game, 2022, game.week, game.day, True, (30, 10, 30), (32, 25, 29)
        )
        originals["A", game.game] = original
        snaps["P", game.game, "A"] = 0.5
        teams["B"].append(replace(original, counts=(25, 20, 25)))
        teams["C"].append(replace(original, faced=(25, 50, 25)))
    future = TeamGame(
        "new", 2023, 3, target.day, True, (200, 300, 200), (200, 300, 200)
    )
    teams["B"].append(future)
    teams["C"].append(future)
    args = (prior, 1, cutoff, "B", "C", teams, originals, snaps)
    reason, x, ids = contextual_features(target, *args)
    assert reason == "eligible"
    assert x[:8] == pytest.approx((0.5, 0.4, 0, 1, 20, 25 / 45, 50, 1))
    assert "new" not in ids[0] + ids[1]
    model = fit(
        [Sample(target, 10, 4, 4, x), Sample(target, 13, 4, 4, tuple(v * 2 for v in x))]
    )
    teams["B"][-1] = replace(future, counts=(0, 0, 0))
    teams["C"][-1] = replace(future, faced=(0, 0, 0))
    snaps["P", "new", "B"] = 0.99
    changed = replace(target, counts=(0, 900, 34))
    _, x_changed, _ = contextual_features(changed, *args)
    assert x == x_changed
    assert model.predict_raw(4, x) == model.predict_raw(4, x_changed)
    missing = dict(snaps)
    del missing["P", "1", "A"]
    assert (
        contextual_features(target, *args[:-1], missing)[0]
        == "missing_or_invalid_snap_share"
    )
    no_share = {
        key: replace(value, counts=(30, 0, 30)) for key, value in originals.items()
    }
    assert (
        contextual_features(target, *args[:-2], no_share, snaps)[0]
        == "zero_feature_denominator"
    )
    assert (
        contextual_features(
            target, prior, 1, cutoff, "B", "X", teams, originals, snaps
        )[0]
        == "incomplete_team_or_opponent_history"
    )


def test_ridge_objective_with_constant_column_and_training_only_scaling():
    game = Game("P", "id", "A", 2020, 3, "QB", date(2020, 9, 20), True, (3, 0, 0))
    rows = [Sample(game, 3, 2, 2, (1.0, 0.0)), Sample(game, 7, 2, 2, (3.0, 0.0))]
    fitted = fit(rows)
    assert fitted.centers == (2.0, 0.0)
    assert fitted.scales == (1.0, 0.0)
    assert fitted.intercept == 3.0
    assert fitted.coefficients == pytest.approx((2 / 1.1, 0))
    assert fitted.predict_raw(2, (2.0, 200.0)) == 5.0
    assert fitted.correlations[1] == (None, None)
