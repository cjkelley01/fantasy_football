from datetime import date

import pytest

from fantasy_football.nfl_panel import (
    distance,
    number,
    observed,
    prior_games,
    ratio,
    records,
    team,
    unique,
)


def test_embargo_strict_in_date_and_week():
    rows = [(date(2020, 10, i), (2020, i), str(i)) for i in range(1, 9)]
    rows.append((date(2020, 10, 3), (2020, 10), "rescheduled"))
    admitted = prior_games(rows, date(2020, 10, 7), (2020, 9))
    assert [r[2] for r in admitted] == ["3", "4", "5", "6"]
    with pytest.raises(ValueError, match="Reserved season 2023"):
        list(records({}, "stats_team_week", 2023))


def test_exposure_preserves_missingness():
    assert number("") is None and number("0") == 0
    assert ratio(0, 1) == 0 and ratio(0, 0) is None
    assert observed(None, None, None) == "unknown"
    assert observed(None, 0, None) == "zero_offense_snaps"
    assert observed(None, None, "Out") == "reported_out"
    assert observed(None, 1, None) == "offense_exposed"
    with pytest.raises(ValueError, match="Nonfinite"):
        number("NaN")


def test_identity_and_venue():
    assert team("OAK") == "LV" and team("SD") == "LAC"
    assert distance((0, 0), (0, 1)) == pytest.approx(111.195, abs=0.001)
    with pytest.raises(ValueError, match="Duplicate key"):
        unique({"game": 1}, "game", 2)
