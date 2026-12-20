import sqlite3
from dataclasses import replace
from datetime import date
from fractions import Fraction

import pytest

from fantasy_football.nfl_usage_research import (
    Game,
    predict,
    reconcile,
    select_history,
    summarize,
)


def test_fractional_predictions_preserve_zeros_and_recency():
    assert predict((0, 4, 8, 1)) == (Fraction(13, 4), Fraction(29, 10))
    assert predict((0,) * 8) == (0, 0)
    summary = summarize(
        [(0, Fraction(0), Fraction(3, 2)), (4, Fraction(-2), Fraction(-1))]
    )
    assert summary["paired_mae_change"] == 0.25
    assert summary["realized_counts"] == {0: 1, 4: 1}


def test_cutoff_cross_season_and_incomplete_history_without_backfill():
    base = Game("p", "old", "A", 2022, 1, "RB", date(2022, 9, 1), True, (0, 0, 0))
    games = [
        replace(base, game=str(i), week=i, day=date(2022, 9, i)) for i in range(1, 6)
    ]
    target = replace(
        base, game="target", team="B", season=2023, week=8, day=date(2023, 10, 20)
    )
    cutoff = target.day
    noise = [
        replace(target, game="same_week", day=date(2023, 10, 1)),
        replace(target, game="embargo", week=7, day=date(2023, 10, 13)),
        replace(target, game="future", week=7, day=date(2023, 10, 21)),
    ]
    reason, prior = select_history(target, games + noise, cutoff, 4, 1)
    assert reason == "eligible"
    assert [item.game for item in prior] == ["5", "4", "3", "2"]
    for latest, reason in [
        (replace(games[-1], counts=(0, None, 0)), "incomplete_history"),
        (replace(games[-1], settled=False), "incomplete_history"),
        (replace(games[-1], position="WR"), "position_change"),
    ]:
        assert select_history(target, games[:-1] + [latest], cutoff, 4, 1) == (
            reason,
            (),
        )
    assert select_history(target, games, cutoff, 8, 1) == ("short_history", ())


def test_reconciliation_requires_full_team_counts_and_reports_stats_absence():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE games(game_id,season,game_type,home_team,away_team,home_score,away_score);
            CREATE TABLE player_game(game_id,team,season,season_type,player_id,attempts,carries,targets);
            CREATE TABLE team_game(game_id,team,attempts,carries,targets);
            CREATE TABLE snaps(game_id,season,position,pfr_player_id,offense_snaps);
            CREATE TABLE pfr_crosswalk(pfr_id,gsis_id);
            INSERT INTO games VALUES ('G',2023,'REG','A','B',7,0);
            INSERT INTO player_game VALUES ('G','A',2023,'REG','played',4,3,2),
                                           ('G','B',2023,'REG','other',1,0,1);
            INSERT INTO team_game VALUES ('G','A',4,3,2),('G','B',1,0,1);
            INSERT INTO pfr_crosswalk VALUES ('PFR','missing');
            INSERT INTO snaps VALUES ('G',2023,'RB','PFR',2);
        """)
        assert reconcile(db) == {
            "reconciled_team_games": 2,
            "offensive_snap_coverage": {"2023/RB/mapped_missing_stat": 1},
        }
        db.execute("UPDATE team_game SET carries=4 WHERE team='A'")
        with pytest.raises(ValueError, match="do not reconcile"):
            reconcile(db)
