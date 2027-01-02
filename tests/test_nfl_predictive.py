from pathlib import Path

import pytest


@pytest.fixture
def workload(monkeypatch):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "src" / "fantasy_football")
    )
    import nfl_workload

    return nfl_workload


def test_direct_anchor(workload):
    old = {"game": "g", "team": "A", "interceptions": 1.0}
    raw = {
        "plays": 60,
        "attempts": 30,
        "targets": 31,
        "carries": 28,
        "receptions": 18,
        "passing_yards": 200,
        "rushing_yards": 110,
        "passing_tds": 2,
        "rushing_tds": 1,
    }
    out = workload.team_anchor(old, raw)
    assert out["targets"] == 30 and out["sacks_suffered"] == 2
    assert out["receiving_yards"] == 200 and out["yards"] == 310
    with pytest.raises(ValueError, match="Infeasible direct"):
        workload.team_anchor(old, {**raw, "plays": 50})
    with pytest.raises(ValueError, match="Non-development"):
        workload.season("2023_01_X_Y")


def test_scoring_and_concentration(workload):
    row = dict.fromkeys(workload.SIGNED_SCORING, 0)
    row.update(
        receiving_yards=71,
        receptions=5,
        receiving_tds=1,
        receiving_fumbles_lost=1,
        receiving_2pt_conversions=1,
    )
    assert workload.scoring(row) == pytest.approx(18.1)
    prior = ("2019_01_A_B", "A")
    future = ("2020_01_A_B", "A")
    roster = {prior: ["p", "q"], future: ["r"]}
    forecasts = {
        (*prior, k): dict.fromkeys(workload.VOLUME, v)
        for k, v in (("p", 0.8), ("q", 0.2))
    }
    records = {
        (*prior, k): {c: {"actual": v} for c in workload.VOLUME}
        for k, v in (("p", 9), ("q", 1))
    }
    weights = workload.concentration(
        2020,
        forecasts,
        roster,
        records,
        {prior: dict.fromkeys(workload.VOLUME, 10)},
        {2019: ({}, dict.fromkeys(workload.VOLUME, 0))},
    )
    assert set(weights.values()) == {1.5}
