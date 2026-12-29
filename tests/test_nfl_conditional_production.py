from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction

from fantasy_football.nfl_conditional_production import (
    ProductionRow,
    actual_score,
    prepare,
    score_distribution,
)
from fantasy_football.nfl_participation_research import SCORING_FIELDS
from fantasy_football.nfl_role_ridge import Game, RoleRow


def fixture():
    games = [
        Game(f"g{i}", 2023, i, date(2023, 9, 1) + timedelta(days=7 * i), "A", "B", True)
        for i in range(1, 9)
    ]
    rows = []
    for i, g in enumerate(games):
        role = RoleRow("p", g, "A", "RB", True, (0, i + 1, 2), 0.5)
        stats = {
            "rushing_yards": i * 5,
            "receiving_yards": 10,
            "receptions": 1,
            "rushing_tds": int(i == 0),
        }
        rows.append(ProductionRow(role, tuple(stats.get(k, 0) for k in SCORING_FIELDS)))
    return tuple(rows)


def test_exact_conditioned_production_and_events():
    rows = fixture()
    status, result = prepare(rows[-1].role, rows, rows[-1].role.game.day, 4)
    assert status == "prepared" and result["history"] == ("g6", "g5", "g4", "g3")
    assert result["events"]["rushing_tds"]["empirical_probability"] == 0
    assert result["events"]["rushing_tds"]["jeffreys_probability"] == Fraction(1, 10)
    assert result["efficiency"]["rushing_yards"]["pooled_rate"] == Fraction(70, 18)
    assert (
        result["conditional_point_incumbent"]
        == sum(actual_score(r) for r in rows[2:6]) / 4
    )
    assert (
        result["component_point_estimates"]["pooled_rate"]
        == result["conditional_point_incumbent"]
    )
    assert (
        result["component_point_estimates"]["equal_game_rate"]
        != result["conditional_point_incumbent"]
    )
    assert score_distribution(((Fraction(1), Fraction(1)),), Fraction(2))["crps"] == 1


def test_missing_prior_never_backfills():
    rows = fixture()
    changed = replace(rows[5], role=replace(rows[5].role, played=None))
    status, result = prepare(
        rows[-1].role, (*rows[:5], changed, *rows[6:]), rows[-1].role.game.day, 4
    )
    assert status == "incomplete_history" and result is None


def test_paired_point_efficiency_and_event_diagnostics():
    from fantasy_football.nfl_conditional_production import compare_prepared

    rows = fixture()
    _, prepared = prepare(rows[-1].role, rows, rows[-1].role.game.day, 4)
    diagnostics = compare_prepared(prepared, rows[-1])
    assert set(diagnostics["point_errors"]) == {"rolling", "equal_game_efficiency"}
    assert diagnostics["event_brier"]["rushing_tds"]["empirical_probability"] == 0
    assert diagnostics["event_brier"]["rushing_tds"][
        "jeffreys_probability"
    ] == Fraction(1, 100)


def test_prepared_target_cannot_be_substituted():
    import pytest

    from fantasy_football.nfl_conditional_production import compare_prepared

    rows = fixture()
    _, prepared = prepare(rows[-1].role, rows, rows[-1].role.game.day, 4)
    with pytest.raises(ValueError, match="target identity mismatch"):
        compare_prepared(prepared, rows[-2])
