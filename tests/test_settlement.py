"""Offline settlement tests and opt-in replay of private saved observations."""

import gzip
import json
import os
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from fantasy_football.espn_adapter import (
    _raw_json_bytes,
    capture_response,
    translate_bundle,
)
from fantasy_football.settlement import (
    SettlementCycle,
    SettlementStatus,
    classify_settlement,
)
from fantasy_football.snapshot_store import SnapshotStore
from tests.adapter_fixtures import source_bundle


def _record(bundle, week):
    def source(response):
        return dict(
            asdict(response), retrieved_at_utc=response.retrieved_at_utc.isoformat()
        )

    return {
        "schema": "war_room_live_evidence_v1",
        "league_id": bundle.league_id,
        "season": bundle.season,
        "target_scoring_week": week,
        "target_matchup_period": str(week),
        "current_scoring_week_at_start": 2,
        "current_scoring_week_at_finish": 2,
        "retrieval_started_at_utc": bundle.retrieval_started_at_utc.isoformat(),
        "retrieval_finished_at_utc": bundle.retrieval_finished_at_utc.isoformat(),
        "sources": [
            source(bundle.league_initial),
            dict(
                source(bundle.current_player_pages[0].response),
                request_type="player_pool_evidence",
            ),
            source(bundle.pro_schedule),
            source(bundle.nfl_scoreboard),
            source(bundle.league_reconciliation),
        ],
    }


def _candidate():
    base = source_bundle()
    scoreboard = capture_response(
        {"events": []},
        source_id="nfl-scoreboard",
        request_type="nfl_scoreboard",
        endpoint="https://example.invalid/scoreboard",
        view="scoreboard",
        parameters=(("dates", 2026), ("seasontype", 2), ("week", 2)),
        retrieved_at_utc=base.pro_schedule.retrieved_at_utc,
    )
    return replace(base, nfl_scoreboard=scoreboard)


def _change_leagues(record, mutate):
    for item in record["sources"]:
        if item["request_type"].startswith("league_"):
            mutate(item["payload"])
            item["payload_sha256"] = sha256(
                _raw_json_bytes(item["payload"])
            ).hexdigest()


def test_in_week_candidate_uses_adapter_and_does_not_need_settled_games():
    bundle = _candidate()
    cycle = SettlementCycle(77, 2026, 2)
    record = _record(bundle, 2)
    unresolved = classify_settlement(record, cycle)
    assert unresolved.status == SettlementStatus.UNSETTLED
    eligible = classify_settlement(record, cycle, candidate=bundle)
    assert eligible.status == SettlementStatus.ELIGIBLE
    assert eligible.candidate_sha256 == translate_bundle(bundle).report.canonical_sha256
    wrong_week = replace(bundle, first_simulation_week=3)
    assert (
        classify_settlement(record, cycle, candidate=wrong_week).reason
        == "candidate_source_or_week_unverified"
    )
    wrong_pool = replace(bundle, current_player_pages=bundle.current_player_pages[1:])
    assert (
        classify_settlement(record, cycle, candidate=wrong_pool).status
        == SettlementStatus.INCOMPLETE
    )


def _settled_bundle():
    bundle = _candidate()

    def settled(response):
        raw = deepcopy(response.payload)
        raw["schedule"][:0] = [
            {
                "id": 10,
                "matchupPeriodId": 1,
                "winner": "HOME",
                "home": {"teamId": 1, "totalPoints": 90},
                "away": {"teamId": 2, "totalPoints": 80},
            },
            {
                "id": 11,
                "matchupPeriodId": 1,
                "winner": "TIE",
                "home": {"teamId": 3, "totalPoints": 70},
                "away": {"teamId": 4, "totalPoints": 70},
            },
        ]
        for team, values in zip(
            raw["teams"],
            [
                (1, 0, 0, 90, 80),
                (0, 1, 0, 80, 90),
                (0, 0, 1, 70, 70),
                (0, 0, 1, 70, 70),
            ],
            strict=True,
        ):
            team["record"]["overall"] = dict(
                zip(
                    ("wins", "losses", "ties", "pointsFor", "pointsAgainst"),
                    values,
                    strict=True,
                )
            )
        return replace(
            response,
            payload=raw,
            payload_sha256=sha256(_raw_json_bytes(raw)).hexdigest(),
        )

    return replace(
        bundle,
        league_initial=settled(bundle.league_initial),
        league_reconciliation=settled(bundle.league_reconciliation),
    )


def test_rollover_requires_new_week_candidate_and_leaves_existing_publication_intact(
    tmp_path,
):
    bundle = _settled_bundle()
    cycle = SettlementCycle(77, 2026, 1)
    record = _record(bundle, 1)
    store = SnapshotStore(tmp_path / "settlement.sqlite")
    store.initialize()
    published = store.publish(translate_bundle(source_bundle()))
    before = store.list_snapshots(league_id=77, season=2026)
    assert classify_settlement(record, cycle).status == SettlementStatus.RECONCILED
    assert (
        classify_settlement(record, cycle, candidate=bundle).status
        == SettlementStatus.ELIGIBLE
    )
    assert store.list_snapshots(league_id=77, season=2026) == before
    assert store.load(published.snapshot_id).metadata == published


@pytest.mark.parametrize(
    ("mutate", "status", "reason"),
    [
        (
            lambda raw: raw["schedule"][0].update(winner="UNDECIDED"),
            SettlementStatus.INCOMPLETE,
            "prior_winners_unresolved",
        ),
        (
            lambda raw: raw["schedule"][0].update(winner="AWAY"),
            SettlementStatus.CONTRADICTORY,
            "winner_score_disagreement",
        ),
        (
            lambda raw: raw["teams"][0]["record"]["overall"].update(wins=0),
            SettlementStatus.CONTRADICTORY,
            "standings_prefix_disagreement",
        ),
        (
            lambda raw: raw["schedule"].pop(0),
            SettlementStatus.INCOMPLETE,
            "standings_prefix_incomplete",
        ),
    ],
)
def test_rejects_inconsistent_rollover(mutate, status, reason):
    record = deepcopy(_record(_settled_bundle(), 1))
    _change_leagues(record, mutate)
    actual = classify_settlement(record, SettlementCycle(77, 2026, 1))
    assert (actual.status, actual.reason) == (status, reason)


def test_order_duplicate_unchanged_scope_and_missing_roles():
    record = _record(_candidate(), 2)
    cycle = SettlementCycle(77, 2026, 2)
    previous = classify_settlement(record, cycle).observation
    assert classify_settlement(record, cycle) == classify_settlement(
        deepcopy(record), cycle
    )
    assert (
        classify_settlement(record, cycle, prior=previous).status
        == SettlementStatus.DUPLICATE
    )
    later = deepcopy(record)
    for target, key in [
        (later, "retrieval_started_at_utc"),
        (later, "retrieval_finished_at_utc"),
        *((item, "retrieved_at_utc") for item in later["sources"]),
    ]:
        target[key] = (
            datetime.fromisoformat(target[key]) + timedelta(minutes=5)
        ).isoformat()
    second = classify_settlement(later, cycle, prior=previous)
    assert second.status == SettlementStatus.UNCHANGED
    assert (
        classify_settlement(record, cycle, prior=second.observation).status
        == SettlementStatus.OUT_OF_ORDER
    )
    assert (
        classify_settlement(record, replace(cycle, league_id=78)).status
        == SettlementStatus.UNSUPPORTED
    )
    missing = deepcopy(record)
    missing["sources"].pop()
    assert (
        classify_settlement(missing, cycle).reason
        == "capture_integrity_or_roles_unverified"
    )
    ambiguous = deepcopy(record)
    extra = deepcopy(ambiguous["sources"][0])
    ambiguous["sources"].append(dict(extra, source_id="extra"))
    assert classify_settlement(ambiguous, cycle).reason == "ambiguous_league_role"


def test_private_week14_replay():
    directory = os.environ.get("FANTASYOS_R1_REPLAY")
    if not directory:
        pytest.skip(
            "Optional authorized private copy of the three Week 14 observations"
        )
    files = sorted(Path(directory).glob("capture-*.partial.json.gz"))
    assert len(files) == 3
    digests = [sha256(path.read_bytes()).digest() for path in files]
    records = sorted(
        (json.loads(gzip.decompress(path.read_bytes())) for path in files),
        key=lambda record: record["retrieval_started_at_utc"],
    )
    cycle = SettlementCycle(records[0]["league_id"], 2026, 14)
    prior = None
    for record, expected in zip(
        records,
        (
            SettlementStatus.UNSETTLED,
            SettlementStatus.UNSETTLED,
            SettlementStatus.RECONCILED,
        ),
        strict=True,
    ):
        result = classify_settlement(record, cycle, prior=prior)
        assert result.status == expected, result.reason
        assert result.candidate_sha256 is None
        prior = result.observation
    assert (
        classify_settlement(records[-1], cycle, prior=prior).status
        == SettlementStatus.DUPLICATE
    )
    assert (
        classify_settlement(records[0], cycle, prior=prior).status
        == SettlementStatus.OUT_OF_ORDER
    )
    assert [sha256(path.read_bytes()).digest() for path in files] == digests
