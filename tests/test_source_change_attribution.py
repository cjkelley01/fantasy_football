"""R4B guards for unauthenticated transaction-like fields."""

import pytest

from fantasy_football.source_changes import ChangeCategory, compare_publication
from tests.test_settlement import _settled_bundle
from tests.test_settlement_lifecycle import _change, _shift
from tests.test_source_changes import _publish, _roster_changes, _store


@pytest.mark.parametrize(
    "unverified_rows",
    [
        [
            {
                "id": "offer",
                "type": "TRADE_ACCEPT",
                "status": "PENDING",
                "acceptedDate": 123,
            }
        ],
        [
            {
                "id": "offer",
                "type": "TRADE_ACCEPT",
                "status": "EXECUTED",
                "processDate": 124,
            }
        ],
        [
            {
                "id": "duplicate",
                "type": "WAIVER",
                "status": "EXECUTED",
                "processDate": 125,
            },
            {
                "id": "duplicate",
                "type": "WAIVER",
                "status": "EXECUTED",
                "processDate": 125,
            },
        ],
        [{"type": "FREEAGENT", "status": "EXECUTED", "processDate": 126}],
        [
            {"id": "conflict", "type": "FREEAGENT", "status": "EXECUTED", "teamId": 4},
            {"id": "conflict", "type": "WAIVER", "status": "FAILED", "teamId": 2},
        ],
    ],
    ids=("pending", "processed", "duplicate-id", "missing-id", "conflict"),
)
def test_unverified_activity_never_suppresses_or_attributes_observed_changes(
    tmp_path, unverified_rows
):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    changed = _roster_changes(
        _shift(bundle, 2), {3: (0, None, "WAIVERS"), 5: (3, 20, "ONTEAM")}
    )
    changed = _change(changed, lambda raw: raw.update(transactions=unverified_rows))
    receipt_id = _publish(lifecycle, changed)
    result = compare_publication(lifecycle, receipt_id)
    ownership = [
        event
        for event in result.events
        if event.category == ChangeCategory.ROSTER_OWNERSHIP
    ]
    assert [
        (event.player_id, event.previous_team_id, event.current_team_id)
        for event in ownership
    ] == [
        (3, 3, None),
        (5, None, 3),
    ]
    assert len(ownership) == len({event.event_id for event in ownership})
    for event in result.events:
        assert event.observation_certainty == "direct_observation"
        assert event.transaction_attribution == "unsupported"
        assert event.effective_at is None
        assert event.observed_at == max(
            source.observed_at for source in event.current_evidence
        )
    assert compare_publication(lifecycle, receipt_id) == result


def test_unverified_trade_status_revision_without_roster_changes_emits_no_event(
    tmp_path,
):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    pending = _change(
        _shift(bundle, 2),
        lambda raw: raw.update(
            transactions=[{"id": "trade", "status": "PENDING", "proposedDate": 123}]
        ),
    )
    assert not compare_publication(lifecycle, _publish(lifecycle, pending)).events
    processed = _change(
        _shift(pending, 2),
        lambda raw: raw.update(
            transactions=[{"id": "trade", "status": "EXECUTED", "processDate": 124}]
        ),
    )
    assert not compare_publication(lifecycle, _publish(lifecycle, processed)).events
    correction = _roster_changes(_shift(processed, 2), {3: (4, 20, "ONTEAM")})
    result = compare_publication(lifecycle, _publish(lifecycle, correction))
    assert any(
        event.category == ChangeCategory.ROSTER_OWNERSHIP
        and (event.previous_team_id, event.current_team_id) == (3, 4)
        and event.transaction_attribution == "unsupported"
        for event in result.events
    )
