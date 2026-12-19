"""R4C source transitions on verified publication pairs and saved observations."""

import gzip
import json
import os
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from fantasy_football.app.contracts import SnapshotSelector
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from fantasy_football.espn_adapter import (
    CapturedResponse,
    _raw_json_bytes,
    _scoreboard_statuses,
)
from fantasy_football.live_evidence_capture import verify_capture
from fantasy_football.live_scoring import NFLGameStatus
from fantasy_football.source_changes import ChangeCategory, compare_publication
from tests.test_settlement import _settled_bundle
from tests.test_settlement_lifecycle import _shift
from tests.test_source_changes import _publish, _store

_GAME = "1016"
_OTHER = "1017"
_SCHEDULED = "STATUS_SCHEDULED"
_STARTED = "STATUS_IN_PROGRESS"
_FINAL = "STATUS_FINAL"
_POSTPONED = "STATUS_POSTPONED"


def _source_with_payload(source, payload):
    return replace(
        source,
        payload=payload,
        payload_sha256=sha256(_raw_json_bytes(payload)).hexdigest(),
    )


def _states(bundle, states, *, scoreboard=()):
    payload = deepcopy(bundle.pro_schedule.payload)
    for team in payload["settings"]["proTeams"]:
        for game in team["proGamesByScoringPeriod"].get("2", []):
            game_id = str(game["id"])
            if game_id not in states:
                continue
            if states[game_id] is None:
                del game["status"]
                game["statsOfficial"] = False
                game["score"] = 99
            else:
                game["status"] = states[game_id]
    scoreboard_payload = {
        "events": [
            {
                "id": game_id,
                "status": {"type": {"name": token, "state": phase, "completed": done}},
            }
            for game_id, token, phase, done in scoreboard
        ]
    }
    return replace(
        bundle,
        preserve_current_week=True,
        pro_schedule=_source_with_payload(bundle.pro_schedule, payload),
        nfl_scoreboard=_source_with_payload(bundle.nfl_scoreboard, scoreboard_payload),
    )


def test_simultaneous_progress_is_ordered_and_repeatable(tmp_path):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    first = _states(_shift(bundle, 2), {_GAME: _STARTED, _OTHER: _FINAL})
    receipt = _publish(lifecycle, first)
    result = compare_publication(lifecycle, receipt)
    assert [
        (e.game_id, e.category, e.previous_value, e.current_value)
        for e in result.events
    ] == [
        (
            _GAME,
            ChangeCategory.NFL_GAME_STATE,
            NFLGameStatus.SCHEDULED,
            NFLGameStatus.IN_PROGRESS,
        ),
        (
            _OTHER,
            ChangeCategory.NFL_GAME_STATE,
            NFLGameStatus.SCHEDULED,
            NFLGameStatus.COMPLETED,
        ),
    ]
    assert result == compare_publication(lifecycle, receipt)
    service = ApplicationService(ApplicationDependencies(lifecycle.store))
    with pytest.raises(ApplicationServiceError) as rejected:
        service.weekly_lineup(
            SnapshotSelector(
                snapshot_id=result.current_snapshot_id, league_id=77, season=2026
            ),
            team_id=1,
        )
    assert rejected.value.code == "weekly_lineup_unavailable"
    assert len({event.event_id for event in result.events}) == 2
    for event in result.events:
        assert (
            event.player_id is None
            and event.nfl_team_ids
            and event.effective_at is None
        )
        assert event.transaction_attribution == "not_applicable"
        assert event.prior_evidence and event.current_evidence
        assert event.observed_at == max(
            row.observed_at for row in event.current_evidence
        )
    completed = _states(_shift(first, 2), {_GAME: _FINAL})
    end = compare_publication(lifecycle, _publish(lifecycle, completed))
    assert [(event.previous_value, event.current_value) for event in end.events] == [
        (NFLGameStatus.IN_PROGRESS, NFLGameStatus.COMPLETED)
    ]
    repeated = compare_publication(lifecycle, _publish(lifecycle, _shift(completed, 2)))
    assert not repeated.events


def test_postponement_and_observed_revision_have_no_inferred_execution_time(tmp_path):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    delayed = _states(_shift(bundle, 2), {_GAME: _POSTPONED})
    result = compare_publication(lifecycle, _publish(lifecycle, delayed))
    assert result.events[0].current_value == NFLGameStatus.POSTPONED
    restarted = _states(_shift(delayed, 2), {_GAME: _STARTED})
    compare_publication(lifecycle, _publish(lifecycle, restarted))
    corrected = _states(_shift(restarted, 2), {_GAME: _SCHEDULED})
    revision = compare_publication(lifecycle, _publish(lifecycle, corrected)).events[0]
    assert revision.category == ChangeCategory.NFL_GAME_STATUS_REVISION
    assert revision.effective_at is None


@pytest.mark.parametrize(
    ("explicit", "scoreboard", "issue"),
    [
        (None, (), "explicit_game_status_missing"),
        (
            _SCHEDULED,
            ((_GAME, _FINAL, "post", True),),
            "game_status_conflicts_with_source",
        ),
    ],
)
def test_missing_or_contradictory_status_never_proves_completion(
    tmp_path, explicit, scoreboard, issue
):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    second = _states(
        _shift(bundle, 2), {_GAME: explicit, _OTHER: _STARTED}, scoreboard=scoreboard
    )
    result = compare_publication(lifecycle, _publish(lifecycle, second))
    assert [
        (item.game_id, item.current_issue) for item in result.game_state_issues
    ] == [(_GAME, issue)]
    assert [(event.game_id, event.current_value) for event in result.events] == [
        (_OTHER, NFLGameStatus.IN_PROGRESS)
    ]


@pytest.mark.parametrize(
    ("prior_status", "current_status"),
    [(_SCHEDULED, _SCHEDULED), (_FINAL, _FINAL), (_SCHEDULED, _STARTED)],
)
def test_participant_conflict_precedes_status_comparison(
    tmp_path, prior_status, current_status
):
    prior = _states(_settled_bundle(), {_GAME: prior_status, _OTHER: _SCHEDULED})
    lifecycle = _store(tmp_path, prior)
    current = _states(_shift(prior, 2), {_GAME: current_status, _OTHER: _STARTED})
    schedule = deepcopy(current.pro_schedule.payload)
    for team in schedule["settings"]["proTeams"]:
        for game in team["proGamesByScoringPeriod"].get("2", []):
            if str(game["id"]) == _GAME:
                game["homeProTeamId"], game["awayProTeamId"] = (
                    game["awayProTeamId"],
                    game["homeProTeamId"],
                )
    current = replace(
        current, pro_schedule=_source_with_payload(current.pro_schedule, schedule)
    )
    receipt = _publish(lifecycle, current)
    result = compare_publication(lifecycle, receipt)

    assert [
        (issue.scoring_week, issue.game_id, issue.previous_issue, issue.current_issue)
        for issue in result.game_state_issues
    ] == [(2, _GAME, None, "game_participants_conflict")]
    assert [
        (event.game_id, event.category, event.previous_value, event.current_value)
        for event in result.events
    ] == [
        (
            _OTHER,
            ChangeCategory.NFL_GAME_STATE,
            NFLGameStatus.SCHEDULED,
            NFLGameStatus.IN_PROGRESS,
        )
    ]
    assert compare_publication(lifecycle, receipt) == result


def test_explicit_scoreboard_status_supplies_bound_game_evidence(tmp_path):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    second = _states(
        _shift(bundle, 2), {_GAME: None}, scoreboard=((_GAME, _FINAL, "post", True),)
    )
    result = compare_publication(lifecycle, _publish(lifecycle, second))
    (event,) = result.events
    assert event.current_value == NFLGameStatus.COMPLETED
    assert event.current_evidence[0].source_id == second.nfl_scoreboard.source_id
    assert (
        event.current_evidence[0].payload_sha256 == second.nfl_scoreboard.payload_sha256
    )


def test_saved_week14_scoreboards_only_observe_already_final_games():
    directory = os.environ.get("FANTASYOS_R1_REPLAY")
    if not directory:
        pytest.skip("Optional authorized private Week 14 observations")
    files = sorted(Path(directory).glob("capture-*.partial.json.gz"))
    original = [sha256(path.read_bytes()).digest() for path in files]
    assert len(files) == 3
    for path in files:
        capture = json.loads(gzip.decompress(path.read_bytes()))
        verify_capture(capture)
        raw = next(
            src for src in capture["sources"] if src["request_type"] == "nfl_scoreboard"
        )
        source = CapturedResponse(
            **(
                raw
                | {
                    "retrieved_at_utc": datetime.fromisoformat(raw["retrieved_at_utc"]),
                    "parameters": tuple(tuple(pair) for pair in raw["parameters"]),
                }
            )
        )
        assert dict(source.parameters)["week"] == 14
        assert Counter(_scoreboard_statuses(source).values()) == {
            NFLGameStatus.COMPLETED: 15
        }
    assert [sha256(path.read_bytes()).digest() for path in files] == original
