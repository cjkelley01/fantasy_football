from dataclasses import replace
from datetime import date, timedelta

import pytest

from fantasy_football.nfl_role_ridge import (
    Game,
    RoleRow,
    Sample,
    construct,
    evaluate,
    fit,
    predict,
)


def fixture():
    games = tuple(
        Game(f"g{i}", 2023, i, date(2023, 9, 1) + timedelta(days=7 * i), "A", "B", True)
        for i in range(1, 10)
    )
    rows = tuple(
        RoleRow("p", g, "A", "QB", True, (i, 0, 0), 0.5) for i, g in enumerate(games, 1)
    )
    totals = {(g.id, t): (30, 20, 20) for g in games for t in ("A", "B")}
    return games, rows, totals


def test_exact_latest_window_and_embargo():
    games, rows, totals = fixture()
    samples, _coverage = construct(games, rows, totals)
    sample = next(s for s in samples if s.key == ("p", "g9", "QB/attempts", 4))
    assert sample.history == ("g7", "g6", "g5", "g4")
    assert sample.features[0] == 5.5
    broken = tuple(replace(r, played=None) if r.game.id == "g7" else r for r in rows)
    samples, counts = construct(games, broken, totals)
    assert not any(s.key == sample.key for s in samples)
    assert counts["2023/QB/attempts/4"]["incomplete_history"] > 0
    with pytest.raises(ValueError, match="protected"):
        construct(
            (*games, replace(games[-1], id="protected", season=2024)), rows, totals
        )
    with pytest.raises(ValueError, match="Conflicting player-game"):
        construct(games, (*rows, rows[0]), totals)


def test_regularized_fit_is_training_only_and_nonnegative():
    rows = [
        Sample(
            (str(i), str(i), "QB/attempts", 4),
            2021,
            1,
            (),
            (float(i), 0, 0, 0, 0, 0, 0),
            i + 2,
        )
        for i in range(1, 6)
    ]
    model = fit(rows)
    assert predict(model, rows[0]) == pytest.approx((1, 3))
    with pytest.raises(ValueError, match="development"):
        fit([replace(rows[0], season=2023)])
    assert (
        evaluate([replace(rows[0], season=2023)])["QB/attempts/4"]["status"]
        == "inconclusive"
    )


def test_synthetic_complete_comparison_and_protected_rejection():
    rows = [
        Sample(
            (str(i), str(year), "QB/attempts", 4),
            year,
            i % 18 + 1,
            (),
            (float(i % 10), 0, 0, 0, 0, 0, 0),
            i % 10 + 2,
        )
        for year in (2022, 2023)
        for i in range(500)
    ]
    result = evaluate(rows)["QB/attempts/4"]
    assert result["status"] == "qualifies_for_further_research"
    assert result["challenger"]["mae"] == pytest.approx(0)
    with pytest.raises(ValueError, match="protected"):
        evaluate([replace(rows[0], season=2024)])


def test_cli_requires_frozen_authorization_and_refuses_duplicate_start(
    tmp_path, monkeypatch
):
    import json
    import sys
    from hashlib import sha256

    from fantasy_football import nfl_role_ridge

    freeze = b'{"synthetic":true}'
    (tmp_path / "freeze.json").write_bytes(freeze)
    monkeypatch.setattr(
        sys,
        "argv",
        ["nfl_role_ridge", "evaluate", "missing.sqlite3", "0" * 64, str(tmp_path)],
    )

    def forbidden(*_args):
        pytest.fail("Catalog read before authorization and exclusive start")

    monkeypatch.setattr(nfl_role_ridge, "load_catalog", forbidden)
    (tmp_path / "authorization.json").write_text(
        json.dumps({"scope": "wrong", "freeze_sha256": sha256(freeze).hexdigest()})
    )
    with pytest.raises(ValueError, match="Exact reviewed freeze"):
        nfl_role_ridge.main()
    assert not (tmp_path / "execution-start.json").exists()
    (tmp_path / "authorization.json").write_text(
        json.dumps(
            {
                "scope": "one_conditional_role_ridge_v1_comparison",
                "freeze_sha256": sha256(freeze).hexdigest(),
            }
        )
    )
    (tmp_path / "execution-start.json").write_text("original")
    with pytest.raises(FileExistsError):
        nfl_role_ridge.main()
    assert (tmp_path / "execution-start.json").read_text() == "original"
