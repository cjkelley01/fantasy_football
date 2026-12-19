"""Verified publication source-change replay on isolated stores only."""

import gzip
import json
import os
import sqlite3
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from fantasy_football.espn_adapter import _raw_json_bytes, translate_bundle
from fantasy_football.settlement import SettlementCycle
from fantasy_football.settlement_lifecycle import SettlementLifecycle
from fantasy_football.snapshot_store import SnapshotStore
from fantasy_football.source_changes import (
    ChangeCategory,
    SourceChangeError,
    compare_publication,
)
from tests.adapter_fixtures import _player
from tests.test_settlement import _record, _settled_bundle
from tests.test_settlement_lifecycle import CYCLE, _change, _shift


def _store(tmp_path, bundle=None):
    lifecycle = SettlementLifecycle(SnapshotStore(tmp_path / "changes.sqlite"))
    lifecycle.store.initialize()
    lifecycle.initialize()
    if bundle is not None:
        lifecycle.store.publish(translate_bundle(bundle))
    return lifecycle


def _publish(lifecycle, bundle, cycle=CYCLE, *, observed_week=2):
    record = _record(bundle, cycle.scoring_week)
    record.update(
        current_scoring_week_at_start=observed_week,
        current_scoring_week_at_finish=observed_week,
    )
    receipt = lifecycle.observe(record, cycle, candidate=bundle)
    lifecycle.publish(receipt.observation_id, bundle)
    return receipt.observation_id


def _page_change(page, update):
    payload = deepcopy(page.response.payload)
    for wrapper in payload["players"]:
        update(wrapper)
    return replace(
        page,
        response=replace(
            page.response,
            payload=payload,
            payload_sha256=sha256(_raw_json_bytes(payload)).hexdigest(),
        ),
    )


def _roster_changes(bundle, changes):
    """Only fixture edits. A change maps a player to (owner, slot, raw status)."""

    def roster(raw):
        for team in raw["teams"]:
            team["roster"]["entries"] = [
                row
                for row in team["roster"]["entries"]
                if row["playerId"] not in changes
            ]
            for player_id, (owner, slot, status) in changes.items():
                if owner == team["id"]:
                    team["roster"]["entries"].append(
                        {
                            "playerId": player_id,
                            "lineupSlotId": slot,
                            "playerPoolEntry": _player(player_id, status, owner, 1, 2),
                        }
                    )

    def wrapper(row):
        if row["id"] in changes:
            owner, _, status = changes[row["id"]]
            row.update(onTeamId=owner, status=status)

    changed = _change(bundle, roster)
    return replace(
        changed,
        current_player_pages=tuple(
            _page_change(page, wrapper) for page in changed.current_player_pages
        ),
        future_player_pages=tuple(
            _page_change(page, wrapper) for page in changed.future_player_pages
        ),
    )


@pytest.mark.parametrize(
    ("updates", "expected"),
    [
        ({5: (1, 20, "ONTEAM")}, [(5, None, 1)]),
        ({3: (0, None, "FREEAGENT")}, [(3, 3, None)]),
        ({3: (4, 20, "ONTEAM")}, [(3, 3, 4)]),
        ({3: (0, None, "WAIVERS"), 5: (3, 20, "ONTEAM")}, [(3, 3, None), (5, None, 3)]),
        (
            {3: (4, 20, "ONTEAM"), 4: (3, 0, "ONTEAM"), 5: (2, 20, "ONTEAM")},
            [(3, 3, 4), (4, 4, 3), (5, None, 2)],
        ),
    ],
)
def test_owned_changes_and_grouped_observations(tmp_path, updates, expected):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    changed = _roster_changes(_shift(bundle, 2), updates)
    receipt_id = _publish(lifecycle, changed)
    comparison = compare_publication(lifecycle, receipt_id)
    assert [
        (event.player_id, event.previous_team_id, event.current_team_id)
        for event in comparison.events
        if event.category is ChangeCategory.ROSTER_OWNERSHIP
    ] == expected
    assert all(
        event.transaction_attribution == "unsupported"
        and event.observation_certainty == "direct_observation"
        and event.effective_at is None
        and event.prior_evidence
        and event.current_evidence
        for event in comparison.events
    )
    assert len({event.event_id for event in comparison.events}) == len(
        comparison.events
    )
    assert comparison == compare_publication(
        SettlementLifecycle(SnapshotStore(lifecycle.store.path)), receipt_id
    )
    assert len(lifecycle.store.list_snapshots()) == 2


def test_duplicates_waiver_slots_and_projection_revisions(tmp_path):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    identical = _publish(lifecycle, _shift(bundle, 2))
    no_changes = compare_publication(lifecycle, identical)
    assert no_changes.events == ()
    # Same input payloads at a later time reuse the latest R2 publication.
    alias = _publish(lifecycle, _shift(bundle, 4))
    duplicate = compare_publication(lifecycle, alias)
    assert duplicate.events == ()
    assert duplicate.prior_snapshot_id == duplicate.current_snapshot_id

    changed = _roster_changes(
        _shift(bundle, 6),
        {2: (2, 20, "ONTEAM"), 3: (3, 21, "ONTEAM"), 5: (0, None, "WAIVERS")},
    )

    def projection(row):
        if row["id"] == 2:
            row["player"]["stats"][0]["appliedTotal"] = 0
        if row["id"] == 3:
            row["player"]["stats"] = []

    changed = replace(
        changed,
        future_player_pages=tuple(
            _page_change(page, projection) if page.scoring_week == 2 else page
            for page in changed.future_player_pages
        ),
    )
    result = compare_publication(lifecycle, _publish(lifecycle, changed))
    assert [
        (e.player_id, e.category, e.previous_value, e.current_value)
        for e in result.events
    ] == [
        (2, ChangeCategory.LINEUP_ASSIGNMENT, 0, 20),
        (2, ChangeCategory.PROJECTION, 12.25, 0),
        (3, ChangeCategory.IR_ASSIGNMENT, 0, 21),
        (3, ChangeCategory.PROJECTION, 0, None),
        (5, ChangeCategory.ACQUISITION_STATUS, "FREEAGENT", "WAIVERS"),
    ]
    restored = compare_publication(lifecycle, _publish(lifecycle, _shift(bundle, 8)))
    assert any(
        (e.category, e.previous_value, e.current_value)
        == (ChangeCategory.IR_ASSIGNMENT, 21, 0)
        for e in restored.events
    )
    assert {e.event_id for e in result.events}.isdisjoint(
        {e.event_id for e in restored.events}
    )


def test_missing_scope_order_and_distinct_rules_fail_closed(tmp_path, monkeypatch):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    receipt = _publish(lifecycle, _shift(bundle, 2))
    original_load = lifecycle.store.load

    def without_current_pool(identity):
        loaded = original_load(identity)
        return replace(
            loaded,
            raw_sources=tuple(
                src
                for src in loaded.raw_sources
                if src.response.request_type != "player_pool_current"
            ),
        )

    with monkeypatch.context() as patch:
        patch.setattr(lifecycle.store, "load", without_current_pool)
        with pytest.raises(SourceChangeError, match="coverage"):
            compare_publication(lifecycle, receipt)

    changed = _change(
        _shift(bundle, 4),
        lambda raw: raw["settings"]["acquisitionSettings"].update(waiverHours=48),
    )
    changed_receipt = _publish(lifecycle, changed)
    with pytest.raises(SourceChangeError, match="rules changed"):
        compare_publication(lifecycle, changed_receipt)

    # Corrupt only test journal lineage, pointing an older publication at a later one.
    late = lifecycle.get(changed_receipt).published_snapshot_id
    with sqlite3.connect(lifecycle.store.path) as db:
        db.execute(
            "UPDATE settlement_observations_v1 SET previous_snapshot_id=? WHERE observation_id=?",
            (late, receipt),
        )
    with pytest.raises(SourceChangeError, match="not consecutive"):
        compare_publication(lifecycle, receipt)

    def incompatible(identity):
        loaded = original_load(identity)
        if identity == late:
            return replace(loaded, snapshot=replace(loaded.snapshot, schema_version=3))
        return loaded

    with monkeypatch.context() as patch:
        patch.setattr(lifecycle.store, "load", incompatible)
        with pytest.raises(SourceChangeError, match="schema is incompatible"):
            compare_publication(lifecycle, changed_receipt)


def test_private_captures_are_observations_without_publication_pair(tmp_path):
    directory = os.environ.get("FANTASYOS_R1_REPLAY")
    if not directory:
        pytest.skip("Optional authorized private Week 14 evidence")
    captures = list(Path(directory).glob("capture-*.partial.json.gz"))
    original = {path: sha256(path.read_bytes()).digest() for path in captures}
    observations = sorted(
        [json.loads(gzip.decompress(path.read_bytes())) for path in captures],
        key=lambda row: row["retrieval_started_at_utc"],
    )
    assert len(observations) == 3
    lifecycle = _store(tmp_path)
    cycle = SettlementCycle(observations[0]["league_id"], 2026, 14)
    for observation in observations:
        receipt = lifecycle.observe(observation, cycle)
        with pytest.raises(SourceChangeError, match="committed eligible publication"):
            compare_publication(lifecycle, receipt.observation_id)
    assert lifecycle.store.list_snapshots() == ()
    assert {path: sha256(path.read_bytes()).digest() for path in captures} == original


def _rollover_bundle(bundle):
    def settle(raw):
        raw["scoringPeriodId"] = 3
        for row in raw["schedule"]:
            if row["matchupPeriodId"] == 2:
                row["winner"] = "AWAY"
                row["home"]["totalPoints"] = 50
                row["away"]["totalPoints"] = 60
        for team in raw["teams"]:
            is_home = team["id"] % 2 == 1
            record = team["record"]["overall"]
            record["wins"] += not is_home
            record["losses"] += is_home
            record["pointsFor"] += 50 if is_home else 60
            record["pointsAgainst"] += 60 if is_home else 50

    def current(page):
        return replace(
            page,
            scoring_week=3,
            response=replace(
                page.response,
                parameters=tuple(
                    (name, 3 if name == "scoringPeriodId" else value)
                    for name, value in page.response.parameters
                ),
            ),
        )

    result = _change(bundle, settle)
    return replace(
        result,
        first_simulation_week=3,
        preserve_current_week=True,
        current_player_pages=tuple(
            current(page) for page in result.current_player_pages
        ),
        future_player_pages=tuple(
            page for page in result.future_player_pages if page.scoring_week == 3
        ),
        nfl_scoreboard=replace(
            result.nfl_scoreboard,
            parameters=(("dates", 2026), ("seasontype", 2), ("week", 3)),
        ),
    )


def test_weekly_rollover_is_observed_without_false_lineup_or_expired_projection_events(
    tmp_path,
):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    changed = _roster_changes(
        _rollover_bundle(_shift(bundle, 2)),
        {3: (3, 21, "ONTEAM"), 5: (0, None, "WAIVERS")},
    )
    receipt = _publish(
        lifecycle, changed, SettlementCycle(77, 2026, 2), observed_week=3
    )
    comparison = compare_publication(lifecycle, receipt)
    assert (comparison.prior_scoring_week, comparison.current_scoring_week) == (2, 3)
    assert "lineup_and_ir_comparison_withheld_at_rollover" in comparison.limitations
    assert [(e.category, e.player_id) for e in comparison.events] == [
        (ChangeCategory.ACQUISITION_STATUS, 5)
    ]


def test_reconciled_stat_revision_preserves_provenance_without_assuming_cause(tmp_path):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)

    def revise(raw):
        raw["schedule"][0]["home"]["totalPoints"] += 1
        raw["teams"][0]["record"]["overall"]["pointsFor"] += 1
        raw["teams"][1]["record"]["overall"]["pointsAgainst"] += 1

    receipt = _publish(lifecycle, _change(_shift(bundle, 2), revise))
    comparison = compare_publication(lifecycle, receipt)
    assert comparison.prior_canonical_sha256 != comparison.current_canonical_sha256
    assert comparison.events == ()
