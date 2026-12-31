from datetime import date
from dataclasses import replace
import pytest
from fantasy_football.nfl_drive_history import prepare_game, PBP, compare
from fantasy_football.nfl_game_forecast import (
    ContextExample,
    fit_context,
    context_features,
)
from tests.test_nfl_game_forecast import refs


def test_prepare_compare():
    rows = [
        dict(
            game_id="x",
            season=2022,
            week=1,
            play_id=i * 3 + j,
            posteam=t,
            defteam=o,
            fixed_drive=i + 1,
            drive_time_of_possession="01:00",
            play_type=k,
            sack=0,
            complete_pass=1,
            passing_yards=9,
            rushing_yards=4,
            interception=0,
            fumble_lost=0,
            pass_touchdown=0,
            rush_touchdown=0,
            field_goal_result="made",
        )
        for i, (t, o) in enumerate(("AB", "BA"))
        for j, k in enumerate(("run", "pass", "field_goal"))
    ]
    args = dict(
        season=2022,
        week=1,
        game="x",
        played_on=date(2022, 9, 1),
        teams=("A", "B"),
        source_sha256=PBP[2022],
        expected_plays=range(6),
    )
    detail, obs = prepare_game(rows, **args)
    from fantasy_football.nfl_play_intake import reviewed_game

    raw = [dict(r, season_type="REG", home_team="A", away_team="B") for r in rows]
    raw.append(dict(raw[0], play_id=6, play_type="no_play"))
    assert reviewed_game(raw, all_plays=range(7), **args) == (detail, obs)
    with pytest.raises(ValueError, match="Incomplete raw population"):
        reviewed_game(raw[:-1], all_plays=range(7), **args)
    assert (
        detail["A", 1] == (3, 60)
        and obs[1].defense_faced.pass_yards_per_completion == 9
    )
    with pytest.raises(ValueError, match="Incomplete"):
        prepare_game(rows[:-1], **args)
    with pytest.raises(ValueError, match="development"):
        prepare_game(rows, **dict(args, season=2023))
    req, _, roles = refs()
    history = [
        replace(o, game_id=str(i), week=i, played_on=date(2022, 9, i))
        for i in range(1, 5)
        for o in obs
    ]
    model = fit_context(
        [
            ContextExample(
                "train", "A", 2022, context_features(req, history, "A"), obs[0].offense
            )
        ]
    )
    assert (
        len(compare(req, history, model, roles, {t: (1, 1, 1, 1) for t in "AB"}, 0))
        == 4
    )


def test_intake(tmp_path):
    from fantasy_football.nfl_play_intake import checked_rows, audit_participation

    with pytest.raises(ValueError, match="Unsupported NFL research partition"):
        checked_rows(tmp_path, 2024, family="pbp")
    (tmp_path / "receipt.json").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="Unapproved bytes"):
        checked_rows(tmp_path, 2020, family="participation")
    row = dict(
        nflverse_game_id="2020_X",
        play_id=1,
        possession_team="A",
        offense_players="00-0000001",
        defense_players="00-0000002",
        n_offense=1,
        n_defense=1,
    )
    expected = {("2020_X", 1): ("A", {"00-0000001"}, {"00-0000002"})}

    def audit(rows):
        return audit_participation(rows, season=2020, expected=expected)

    assert audit([row])["appearances"] == dict(offense=1, defense=1)
    with pytest.raises(ValueError, match="Invalid offense"):
        audit([dict(row, offense_players=row["defense_players"])])
    with pytest.raises(ValueError, match="Missing participation plays"):
        audit([])
    with pytest.raises(ValueError, match="duplicate participation"):
        audit([row, row])
