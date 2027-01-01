import pytest

from fantasy_football.nfl_windows import season_weights


def test_full_and_truncated_history():
    assert list(season_weights(2022, 2016, "five")) == list(range(2017, 2022))
    assert list(season_weights(2022, 2016, "three")) == [2019, 2020, 2021]
    assert season_weights(2018, 2016, "five") == season_weights(2018, 2016, "expanding")
    assert season_weights(2020, 2019, "one") == {2019: 1.0}
    with pytest.raises(ValueError, match="Invalid development fold"):
        season_weights(2023, 2016, "one")


def test_two_year_half_life():
    weights = season_weights(2022, 2016, "exponential")
    assert weights[2021] == 1 and weights[2019] == 0.5 and weights[2017] == 0.25
    assert max(weights) == 2021
