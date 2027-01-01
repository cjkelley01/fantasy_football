from datetime import date

import pytest

from fantasy_football.nfl_direct import covariates, player_targets, task_rows


def test_inactive_missing_and_exposed_zero_are_distinct():
    row = {
        "game_id": "g",
        "gsis_id": "p",
        "attempts": None,
        "attributed": None,
        "state": "unknown",
    }
    assert player_targets(row, None, None) == {}
    assert player_targets(row, "ACT", None) == {"available": (1.0,)}
    row["state"] = "reported_out"
    assert player_targets(row, None, None) == {}
    inactive = player_targets(row, "INA", None)
    assert inactive["participates"] == (0.0,) and not any(inactive["production"])
    row.update(state="offense_exposed", attributed=0)
    exposed = player_targets(row, None, None)
    assert exposed["volume"] == (0, 0, 0) and "production" not in exposed
    with pytest.raises(ValueError, match="Conflicting inactivity g/p"):
        player_targets(row, "INA", None)


def test_rolling_uses_last_four_before_embargo():
    def sample(week, day, value, cutoff):
        return (
            2020,
            week,
            date(2020, 10, day),
            date(2020, 10, cutoff),
            str(week),
            "A",
            "pid",
            {},
            {"volume": (value,), "participates": (1.0,)},
        )

    pool = [sample(i, i, i, 1) for i in range(1, 7)]
    pool.append(sample(7, 14, 100, 6))
    last = list(task_rows(pool[::-1], "volume", True))[-1]
    assert last[7:] == ((3.0,), (3.5,))
    assert last[5]["history.observations"] == 5


def test_context_exclusions():
    f = covariates(
        {
            "spread_line": -7,
            "total_line": 40,
            "temp": 74,
            "wind": 5,
            "rest": 6,
            "own_coach": "A",
            "opponent_allowed_plays": 60,
        },
        None,
        {},
    )
    assert f["environment"] == {"rest": 6}
    assert f["coaching"] == {"own_coach": "A"}
    assert f["matchup"] == {"opponent_allowed_plays": 60}
    assert sum(map(len, f.values())) == 3
