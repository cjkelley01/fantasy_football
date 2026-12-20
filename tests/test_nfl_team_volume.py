import sqlite3
from datetime import date, timedelta
from fractions import Fraction

import pytest

from fantasy_football.nfl_team_volume import (
    Fixture,
    Pair,
    allocate,
    evaluate,
    freeze,
    prior_four,
)


def test_exact_allocation_and_remainder_only_zero_volume():
    result = allocate(
        "G",
        "A",
        0,
        (8, 12, 8, 12),
        (20, 20, 20, 20),
        ("a",) * 4,
        ("b",) * 4,
        [("p", 30), ("q", 0)],
    )
    assert (result.baseline, result.challenger) == (10, 15)
    assert result.players[0].incumbent == Fraction(15, 2)
    assert result.players[0].challenger == Fraction(45, 4)
    assert result.players[1].share == 0
    assert result.remainder_share == Fraction(1, 4)
    assert sum(p.challenger for p in result.players) + result.challenger_remainder == 15

    zero = allocate("G", "A", 0, (0,) * 4, (4,) * 4, (), (), [("p", 0)])
    assert zero.allocation_state == "zero_team_denominator"
    assert not zero.players
    assert zero.challenger_remainder == zero.challenger == 2
    empty = allocate("G", "A", 0, (2,) * 4, (4,) * 4, (), (), [])
    assert empty.allocation_state == "no_eligible_modeled_player"
    assert empty.remainder_share == 1
    with pytest.raises(ValueError, match="exceed"):
        allocate("G", "A", 0, (1,) * 4, (2,) * 4, (), (), [("p", 5)])


def test_embargo_week_and_cross_season_selection():
    target = Fixture("G", 2023, 2, date(2023, 9, 20), "A", "B")
    candidates = [
        Fixture("old", 2022, 18, date(2023, 1, 3), "A", "B"),
        Fixture("prior", 2023, 1, date(2023, 9, 12), "A", "B"),
        Fixture("embargo", 2023, 1, target.day - timedelta(days=7), "A", "B"),
        Fixture("same_week", 2023, 2, date(2023, 9, 1), "A", "B"),
    ]
    assert [g.game for g in prior_four(candidates, target, target.day)] == [
        "prior",
        "old",
    ]


def database():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE games(game_id,season,week,gameday,home_team,away_team,game_type,home_score,away_score);
        CREATE TABLE team_game(game_id,team,opponent_team,season,week,season_type,attempts,carries,targets);
        CREATE TABLE player_game(game_id,team,opponent_team,season,week,season_type,player_id,position,attempts,carries,targets);
        CREATE TABLE players(gsis_id);
        CREATE TABLE snaps(game_id,position,pfr_player_id,offense_snaps);
        CREATE TABLE pfr_crosswalk(pfr_id,gsis_id);
        INSERT INTO players VALUES ('AQ'),('BQ'),('AR'),('BR'),('missing');
        INSERT INTO pfr_crosswalk VALUES ('not-in-stats','missing');
        INSERT INTO snaps VALUES ('6','RB','not-in-stats',5);
    """)
    for week in range(1, 7):
        gid = str(week)
        day = (date(2023, 9, 1) + timedelta(days=8 * week)).isoformat()
        db.execute(
            "INSERT INTO games VALUES (?,2023,?,?, 'A','B','REG',7,3)", (gid, week, day)
        )
        for team, opp in (("A", "B"), ("B", "A")):
            db.execute(
                "INSERT INTO team_game VALUES (?,?,?,2023,?,'REG',8,4,3)",
                (gid, team, opp, week),
            )
            db.execute(
                "INSERT INTO player_game VALUES (?,?,?,2023,?,'REG',?,'QB',8,0,0)",
                (gid, team, opp, week, team + "Q"),
            )
            db.execute(
                "INSERT INTO player_game VALUES (?,?,?,2023,?,'REG',?,'RB',0,4,3)",
                (gid, team, opp, week, team + "R"),
            )
    return db


def test_target_mutation_cannot_change_the_frozen_forecasts():
    with database() as db:
        initial, original_pairs = freeze(db, lambda: None)
        assert initial["positive_snaps_without_resolved_stat_row"] == {
            "2023/RB/mapped_missing_stat": 1
        }
        db.execute(
            "UPDATE player_game SET attempts=50 WHERE game_id='6' AND player_id='AQ'"
        )
        db.execute("UPDATE team_game SET attempts=50 WHERE game_id='6' AND team='A'")
        db.execute("UPDATE games SET home_score=35 WHERE game_id='6'")
        changed, changed_pairs = freeze(db, lambda: None)
    assert changed["feature_sha256"] == initial["feature_sha256"]
    assert changed["label_sha256"] != initial["label_sha256"]
    assert changed["paired_cohort_sha256"] != initial["paired_cohort_sha256"]
    assert len(changed_pairs) == len(original_pairs)


def test_coverage_is_counted_before_missing_label_filter():
    with database() as db:
        db.execute(
            "UPDATE player_game SET carries=NULL WHERE game_id='6' AND player_id='AR'"
        )
        receipt, pairs = freeze(db, lambda: None)
    team = receipt["coverage"]["2023/carries/team"]
    player = receipt["coverage"]["2023/carries/player"]
    assert team["otherwise_eligible"] == 4
    assert team["matched"] == 3
    assert player["otherwise_rolling_eligible"] == 4
    assert player["matched_identity_before_label_check"] == 4
    assert player["matched"] == 3
    report, decisions = evaluate(pairs, receipt["coverage"], lambda: None)
    assert report["2023/carries/player"]["coverage"] == Fraction(3, 4)
    assert not decisions["carries"]


def test_changed_affiliation_withheld_and_missing_history_not_backfilled():
    with database() as db:
        db.execute(
            "UPDATE player_game SET player_id=CASE player_id WHEN 'AR' THEN 'BR' ELSE 'AR' END "
            "WHERE game_id='5' AND position='RB'"
        )
        receipt, _ = freeze(db, lambda: None)
        assert (
            receipt["coverage"]["2023/carries/player"]["transfer_or_position_change"]
            == 2
        )
        assert (
            receipt["coverage"]["2023/carries/player"][
                "target_affiliation_or_position_mismatch"
            ]
            == 2
        )
        db.execute("DELETE FROM team_game WHERE game_id='5' AND team='A'")
        receipt, _ = freeze(db, lambda: None)
        assert (
            receipt["coverage"]["2023/carries/team"]["missing_selected_team_evidence"]
            == 1
        )


def test_conflicting_target_joins_fail_closed():
    with database() as db:
        db.execute(
            "UPDATE player_game SET opponent_team='C' WHERE game_id='6' AND player_id='AR'"
        )
        with pytest.raises(ValueError, match="scheduled team/game"):
            freeze(db, lambda: None)


def test_scoring_rejects_any_protected_year():
    with pytest.raises(ValueError, match="Protected years"):
        evaluate(
            (Pair(2024, 1, 0, "team", 5, Fraction(5), Fraction(6)),), {}, lambda: None
        )

def test_historical_scoring_requires_receipt_before_opening_catalog(monkeypatch, tmp_path):
    import sys

    from fantasy_football.nfl_team_volume import main

    missing = tmp_path / "must-not-open.sqlite3"
    monkeypatch.setattr(sys, "argv", ["runner", "evaluate", str(missing), str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert not (tmp_path / "failure.json").exists()
    assert not (tmp_path / "execution-start.json").exists()
