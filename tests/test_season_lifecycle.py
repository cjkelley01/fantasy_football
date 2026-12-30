"""Synthetic CGL-shaped calendar. No production or ESPN access."""

from copy import deepcopy
from dataclasses import replace
import pytest
from fantasy_football.canonical.lifecycle import (
    complete_periods,
    rule_confirmations,
    season_blocker,
)
from fantasy_football.canonical.model import JsonArray, JsonObject
from fantasy_football.canonical.validation import (
    validate_snapshot,
    CanonicalValidationError,
)
from fantasy_football.espn_adapter import (
    capture_response,
    translate_bundle,
    PlayerPage,
    SeasonConfigurationError,
)
from fantasy_football.snapshot_store import SnapshotStore, publish_and_verify
from fantasy_football.postseason import initialize_postseason, PostseasonError
from tests.adapter_fixtures import source_bundle, _player
from tests.test_espn_adapter import _consolation_period_override


def recapture(source, payload):
    return capture_response(
        payload,
        source_id=source.source_id,
        request_type=source.request_type,
        endpoint=source.endpoint,
        view=source.view,
        parameters=source.parameters,
        retrieved_at_utc=source.retrieved_at_utc,
    )


def calendar(week, *, final=False, count=14):
    b = source_bundle()
    payload = deepcopy(b.league_initial.payload)
    payload["scoringPeriodId"] = week
    payload["settings"]["scheduleSettings"].update(
        matchupPeriodCount=14,
        matchupPeriods={**{str(i): [i] for i in range(1, 17)}, "17": [17, 18]},
        playoffTeamCount=6,
        playoffMatchupPeriodLengthByRound={"1": 1, "2": 1, "3": 2},
    )
    payload["settings"]["size"] = count
    for i in range(5, count + 1):
        t = deepcopy(payload["teams"][-1])
        t.update(id=i, name=f"Team {i}", waiverRank=i, playoffSeed=i)
        entry = t["roster"]["entries"][0]
        entry.update(playerId=i, playerPoolEntry=_player(i, "ONTEAM", i, 1.0, week))
        payload["teams"].append(t)
    payload["schedule"] = [
        dict(
            id=100 + i,
            matchupPeriodId=14,
            home={"teamId": i},
            away={"teamId": i + 1},
            winner="UNDECIDED",
        )
        for i in range(1, count, 2)
    ]

    def page(w, role):
        players = [
            _player(
                -101 if i == 1 else i,
                "ONTEAM",
                i,
                None if role == "current" else 5.0,
                w,
            )
            for i in range(1, count + 1)
        ]
        response = capture_response(
            {"players": players},
            source_id=f"player-{role}-{w}",
            request_type=f"player_pool_{role}",
            endpoint="https://example.invalid/players",
            view="kona_player_info",
            parameters=(("scoringPeriodId", w), ("offset", 0), ("limit", 100)),
            retrieved_at_utc=b.current_player_pages[0].response.retrieved_at_utc,
        )
        return PlayerPage(w, 0, 100, response)

    pro = deepcopy(b.pro_schedule.payload)
    for team in pro["settings"]["proTeams"]:
        template = team["proGamesByScoringPeriod"].get("1", [])
        team["byeWeek"] = 10
        team["proGamesByScoringPeriod"] = {
            str(w): [
                dict(
                    g,
                    id=g["id"] + 100 * w,
                    scoringPeriodId=w,
                    status="STATUS_FINAL" if w < week or final else "STATUS_SCHEDULED",
                )
                for g in template
                if w != 10
            ]
            for w in range(1, 19)
        }
    return replace(
        b,
        first_simulation_week=week,
        preserve_current_week=True,
        league_initial=recapture(b.league_initial, payload),
        league_reconciliation=recapture(b.league_reconciliation, deepcopy(payload)),
        pro_schedule=recapture(b.pro_schedule, pro),
        current_player_pages=(page(week, "current"),),
        future_player_pages=tuple(page(w, "future") for w in range(week, 19)),
    )


def approved(ids=(15, 16, 17)):
    return (
        _consolation_period_override(
            JsonObject(
                (
                    ("round_matchup_period_ids", JsonArray(ids)),
                    ("structure", "bounded_winner_up_loser_down_v1"),
                )
            )
        ),
    )


@pytest.mark.parametrize(
    "week,final",
    [(14, False), (15, False), (16, False), (17, False), (18, False), (18, True)],
)
def test_lifecycle(week, final, tmp_path):
    result = translate_bundle(calendar(week, final=final), manual_overrides=approved())
    store = SnapshotStore(tmp_path / "fixture.sqlite3")
    store.initialize()
    receipt = publish_and_verify(store, result)
    s = store.load(receipt.snapshot_id).snapshot
    periods = complete_periods(s)
    assert len(periods) == 17 and periods[-1].scoring_weeks == (17, 18)
    assert s.matchup_periods[-1].scoring_weeks == ((18,) if week == 18 else (17, 18))
    assert s.rules.championship.rounds == s.rules.consolation.rounds
    assert [
        (r.round_number, r.matchup_period_id) for r in s.rules.championship.rounds
    ] == [(i, p) for i, p in enumerate((15, 16, 17), 1) if p >= min(week, 17)]
    assert (
        next(
            g for g in rule_confirmations(s) if g.gap_id == "consolation_ladder"
        ).status
        == "confirmed"
    )
    if week >= 16:
        reason = "No future" if final else "Postseason continuation"
        assert reason in season_blocker(s)
        with pytest.raises(PostseasonError, match=reason):
            initialize_postseason(s, ())
    else:
        assert season_blocker(s) is None


@pytest.mark.parametrize(
    "ids,category", [((14, 16, 17), "phase"), ((15, 16, 19), "absent")]
)
def test_invalid_periods_remain_invalid(ids, category):
    with pytest.raises(SeasonConfigurationError) as exc:
        translate_bundle(calendar(17), manual_overrides=approved(ids))
    assert exc.value.category == category


def test_completed_round_duration_still_checked():
    b = calendar(17)
    b.league_initial.payload["settings"]["scheduleSettings"][
        "playoffMatchupPeriodLengthByRound"
    ]["1"] = 2
    with pytest.raises(SeasonConfigurationError, match="duration conflicts"):
        translate_bundle(b, manual_overrides=approved())


def test_round_renumbering_rejected():
    s = translate_bundle(calendar(17), manual_overrides=approved()).snapshot
    group = s.rules.consolation
    bad = replace(group, rounds=(replace(group.rounds[0], round_number=1),))
    with pytest.raises(CanonicalValidationError, match="execution rounds"):
        validate_snapshot(replace(s, rules=replace(s.rules, consolation=bad)))


def test_legacy_rule_evidence_remains_readable():
    s = translate_bundle(calendar(14), manual_overrides=approved()).snapshot
    legacy = replace(
        s,
        rules=replace(
            s.rules,
            interpretations=tuple(
                i
                for i in s.rules.interpretations
                if i.rule_id not in ("regular_period_count", "playoff_round_lengths")
            ),
        ),
    )
    validate_snapshot(legacy)
    assert complete_periods(legacy) is None


def test_missing_boundary():
    b = calendar(17)
    del b.league_initial.payload["settings"]["scheduleSettings"]["matchupPeriodCount"]
    with pytest.raises(SeasonConfigurationError, match="boundary"):
        translate_bundle(b, manual_overrides=approved())


def test_missing_leading_regular_period_rejected_before_and_after_projection():
    b = calendar(17)
    s = translate_bundle(b, manual_overrides=approved()).snapshot
    del b.league_initial.payload["settings"]["scheduleSettings"]["matchupPeriods"]["1"]
    with pytest.raises(SeasonConfigurationError, match="Incomplete regular period map"):
        translate_bundle(b, manual_overrides=approved())

    def truncate(item):
        if item.rule_id != "matchup_period_configuration":
            return item
        value = JsonObject(tuple(pair for pair in item.raw_value.items if pair[0] != "1"))
        return replace(item, raw_value=value, normalized_value=value)

    rules = replace(s.rules, interpretations=tuple(map(truncate, s.rules.interpretations)))
    with pytest.raises(CanonicalValidationError, match="regular period population"):
        validate_snapshot(replace(s, rules=rules))
