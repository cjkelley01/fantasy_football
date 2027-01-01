from collections import Counter
from dataclasses import replace

import pytest

from fantasy_football.nfl_game_forecast import (
    ContextExample,
    context_prediction,
    fit_context,
)
from fantasy_football.nfl_matched import bindings, losses
from tests.test_nfl_game_forecast import refs


def test_exposure_distinguishes_zero_and_missing():
    _, p, _ = refs()
    missing = replace(p, field_goal_rate=0, field_goal_accuracy=None)
    missed = replace(p, field_goal_accuracy=0)
    x = (1.0,) * 26
    rows = [
        ContextExample(str(i), "A", 2020, x, v)
        for i, v in enumerate((missing, missed, p))
    ]
    result = context_prediction(fit_context(rows), x)
    assert result.field_goal_accuracy == pytest.approx(0.425)
    assert result.field_goal_rate == pytest.approx(0.2)
    with pytest.raises(
        ValueError, match="No exposed training target field_goal_accuracy"
    ):
        fit_context(rows[:1])
    with pytest.raises(ValueError, match="Unsupported team profile"):
        replace(p, field_goal_accuracy=None)


def test_role_and_remainder():
    outcomes = {
        (g, "A"): (
            Counter(),
            {"p": Counter(snaps=1, targets=int(g == "1"))} if g in "12" else {},
            {"p": "WR"},
        )
        for g in "12345"
    }
    roles, remainder = bindings("A", list("4321"), outcomes)
    assert roles[0].participation_probability == 0.5
    assert roles[0].shares == (0, 1, 0, 0)
    assert remainder == (1, 1, 1, 1)
    with pytest.raises(ValueError, match="four distinct"):
        bindings("A", list("1123"), outcomes)
    assert losses([0, 2], 1) == (0, 0, 0, 0.5)
