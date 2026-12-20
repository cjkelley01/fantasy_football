from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from fantasy_football.nfl_offensive_research import (
    PriorGame,
    prior_history,
    reconcile_label,
)


def test_signed_components_and_explicit_zero():
    evidence = {
        "position": "QB",
        "expected_signature": "reviewed",
        "observed_signature": "reviewed",
        "required_stat_ids": frozenset((3, 4, 20)),
        "components": (
            (3, "yards", Decimal(".04")),
            (4, "td", Decimal(4)),
            (20, "interception", Decimal(-2)),
        ),
        "espn_stats": {3: Decimal(20), 4: Decimal(0), 20: Decimal(1)},
        "catalog_stats": {
            "yards": Decimal(20),
            "td": Decimal(0),
            "interception": Decimal(1),
        },
        "espn_total": Decimal("-1.2"),
    }
    assert reconcile_label(**evidence).score == Decimal("-1.2")
    for change, reason in [
        ({"position": "K"}, "unsupported_position"),
        ({"position": "DST"}, "unsupported_position"),
        ({"observed_signature": "other"}, "unverified_scoring_signature"),
        ({"required_stat_ids": frozenset((3, 4, 20, 72))}, "unreviewed_rule_coverage"),
        (
            {"catalog_stats": {"yards": Decimal(20), "interception": Decimal(1)}},
            "missing_or_invalid_evidence",
        ),
        (
            {"espn_stats": {3: Decimal(21), 4: Decimal(0), 20: Decimal(1)}},
            "component_mismatch",
        ),
        ({"espn_total": Decimal("1.2")}, "total_mismatch"),
    ]:
        assert reconcile_label(**(evidence | change)).disposition == reason


def test_history_excludes_future_same_week_and_embargo_without_backfill():
    root = PriorGame("0", "p", 2023, 1, date(2023, 9, 1), True, Decimal(0), 1)
    history = [
        replace(root, game_id=str(i), week=i, played_on=date(2023, 9, i))
        for i in range(1, 7)
    ]
    identity = {
        "player_id": "p",
        "season": 2023,
        "week": 10,
        "cutoff": date(2023, 9, 20),
        "window": 4,
    }
    excluded = [
        replace(root, game_id="future", played_on=date(2023, 9, 21)),
        replace(root, game_id="same-week", week=10),
        replace(root, game_id="embargo", played_on=date(2023, 9, 13)),
        replace(root, game_id="other-player", player_id="other"),
    ]
    assert [g.game_id for g in prior_history(history + excluded, **identity)] == [
        "6",
        "5",
        "4",
        "3",
    ]
    assert not prior_history(history, **(identity | {"window": 8}))
    assert not prior_history(
        history[:-1] + [replace(history[-1], settled=False)], **identity
    )
    assert not prior_history(
        history[:-1] + [replace(history[-1], opportunity=None)], **identity
    )
    with pytest.raises(ValueError, match="Duplicate prior"):
        prior_history(history + [history[-1]], **identity)


def test_frozen_baseline_formulas_keep_signed_values_and_explicit_zero():
    from fantasy_football.nfl_ppr_baseline import predict

    base = PriorGame("g", "p", 2022, 1, date(2022, 9, 1), True, Decimal(0), 0)
    history = tuple(
        replace(base, label=Decimal(points), opportunity=volume)
        for points, volume in ((-4, 1), (2, 1), (-2, 0), (0, 1))
    )
    rolling, recency, opportunity = predict(history)
    assert rolling == Decimal(-1)
    assert recency == Decimal("-1.4")
    assert opportunity == Decimal("-1.066666666666666666666666667")
