from pathlib import Path

import pytest

from fantasy_football.nfl_direct import task_rows


@pytest.fixture
def components(monkeypatch):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "src" / "fantasy_football")
    )
    import nfl_components

    return nfl_components


def test_unknown_does_not_update_observed_history():
    pool = [
        (2017, i, i, i, str(i), "A", "P", {}, label)
        for i, label in enumerate([{"volume": (0,)}, {}, {"volume": (3,)}], 1)
    ]
    rows = list(task_rows(pool, "volume", False, include_unlabelled=True))
    assert rows[1][6] is None and rows[2][7] == (0.0,)
    assert rows[2][5]["history.observations"] == 1


def test_caps_and_invalid_inputs(components):
    assert components.bounded(6, [8, 1, 1], [2, 2, 4]) == pytest.approx([2, 2, 2])
    with pytest.raises(ValueError, match="Infeasible allocation"):
        components.bounded(10, [1, 1], [2, 1])
    assert components.opportunity(-1e-17) == 0
    with pytest.raises(ValueError, match="Invalid expected opportunity"):
        components.opportunity(-0.1)


def test_shared_volume_and_remainder(components):
    league = {k: 0.05 for k in components.RATES}
    league.update(
        fg_made=0.8,
        pat_made=0.95,
        receptions=0.6,
        passing_yards=7,
        receiving_yards=11,
        rushing_yards=4,
    )
    obs = (30, 20, 3, 28, 18, 200, 80, 2, 1, 1, 0, 3)
    totals = components.resolve(components.team_components(obs), league)
    assert totals["plays"] == pytest.approx(53)
    assert totals["fg_made"] == 0 and totals["receiving_yards"] == pytest.approx(200)
    predicted = components.reconcile(
        totals,
        [({"attempts": 30, "targets": 2, "carries": 0}, league)],
        {k: 0.1 for k in components.VOLUME},
        league,
    )
    assert predicted[0]["attempts"] == pytest.approx(27)
    assert predicted[1]["carries"] == pytest.approx(20)
    for r in predicted:
        assert r["receiving_tds"] <= r["receptions"] <= r["targets"]
    assert components.player_rates(
        [{"attempts": 0, "targets": 0, "carries": 0, "receptions": 0}], league
    ) == pytest.approx({k: league[k] for k in components.RATES})
