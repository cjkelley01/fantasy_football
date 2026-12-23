from dataclasses import replace
from types import SimpleNamespace

import pytest

from fantasy_football.app import transaction_plan
from fantasy_football.canonical.model import ProjectionClass, ProjectionSource
from fantasy_football.partial_week import PlayerScoreState
from tests import test_trade_discovery
from tests.test_app_service import FixtureStore

source_fixture = test_trade_discovery.trade_fixture


@pytest.fixture
def fixture(source_fixture, monkeypatch):
    client, store, request = source_fixture
    source = store.loaded.snapshot
    free = next(row for row in source.players if row.player_id == -101)
    snapshot = replace(
        source,
        players=tuple(
            sorted(
                (
                    *(
                        replace(p, eligible_lineup_slot_ids=(4, 16, 20))
                        if p.player_id == -101
                        else p
                        for p in source.players
                    ),
                    replace(
                        free,
                        player_id=91,
                        display_name="Claim target",
                        acquisition_status="WAIVERS",
                    ),
                ),
                key=lambda p: p.player_id,
            )
        ),
        player_weeks=tuple(
            sorted(
                (
                    *source.player_weeks,
                    *(
                        replace(
                            row,
                            player_id=91,
                            raw_projection=3.0,
                            effective_projection=3.0,
                            projection_class=ProjectionClass.PRESENT,
                            effective_source=ProjectionSource.ESPN,
                        )
                        for row in source.player_weeks
                        if row.player_id == -101
                    ),
                ),
                key=lambda row: (row.player_id, row.scoring_week),
            )
        ),
    )
    store.loaded = FixtureStore(snapshot).loaded
    request["canonical_sha256"] = store.loaded.metadata.canonical_sha256
    projections = {
        row.player_id: row.effective_projection
        for row in snapshot.player_weeks
        if row.scoring_week == snapshot.first_simulation_week
    }
    evidence = SimpleNamespace(
        lineups=(),
        players=tuple(
            SimpleNamespace(player_id=pid, score_state=PlayerScoreState.UNSTARTED)
            for pid in projections
        ),
    )
    monkeypatch.setattr(
        transaction_plan,
        "build_current_week_input",
        lambda *_: SimpleNamespace(evidence=evidence),
    )
    monkeypatch.setattr(
        transaction_plan, "_pregame_projections", lambda *_: projections
    )
    monkeypatch.setattr(
        transaction_plan,
        "inspect_trade_timing",
        lambda *_: (
            (snapshot.first_simulation_week,),
            {row.player_id: snapshot.first_simulation_week for row in source.players},
        ),
    )
    monkeypatch.setattr(
        transaction_plan,
        "datetime",
        SimpleNamespace(now=lambda _: snapshot.retrieval_finished_at_utc),
    )
    request.pop("counterparty_team_id")
    return client, request


TRADE = {"kind": "trade", "partner_id": 2, "outgoing": [14], "incoming": [15]}


def _inspect(fixture, *actions, discover=False):
    client, request = fixture
    response = client.post(
        "/api/v1/analyses/transaction-plan",
        json={**request, "actions": actions, "discover": discover},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_trade_then_acquisition_requires_preceding_ownership(fixture):
    add = {"kind": "add", "player_id": -101, "drop_id": 15, "slot_id": 4}
    result = _inspect(fixture, TRADE, add)
    assert result["complete"], result["steps"]
    assert {row["team_id"] for row in result["impacts"]} == {1, 2}
    assert any(
        row["player_id"] == 15 and row["team_id"] == 1
        for row in result["steps"][0]["roster"]
    )
    assert any(
        row["player_id"] == -101 and row["team_id"] == 1
        for row in result["steps"][1]["roster"]
    )
    reversed_plan = _inspect(fixture, add, TRADE)
    assert not reversed_plan["complete"] and reversed_plan["impacts"] == []
    assert "not owned" in reversed_plan["steps"][0]["reason"]


def test_acquisition_then_trade_and_multiple_trades(fixture):
    add = {"kind": "add", "player_id": -101, "drop_id": 10, "slot_id": 4}
    second = {"kind": "trade", "partner_id": 3, "outgoing": [15], "incoming": [12]}
    plan = _inspect(fixture, add, TRADE, second)
    assert plan["complete"], plan["steps"]
    assert any(
        row["team_id"] == 3 and row["player_id"] == 15
        for row in plan["steps"][2]["roster"]
    )
    assert not _inspect(fixture, second, TRADE)["complete"]


def test_waiver_failure_keeps_linked_drop_and_can_block_following_add(fixture):
    claim = {"kind": "waiver", "player_id": 91, "drop_id": 14, "slot_id": 20}
    add = {"kind": "add", "player_id": -101, "drop_id": 91, "slot_id": 20}
    result = _inspect(fixture, claim, add)
    assert result["complete"], result["steps"]
    assert result["steps"][0]["status"] == "conditional"
    failed = result["claim_failure_cases"][0]["steps"]
    assert [step["status"] for step in failed] == ["claim_failed", "blocked"]
    assert any(
        row["team_id"] == 1 and row["player_id"] == 14 for row in failed[0]["roster"]
    )


def test_explicit_drop_creates_capacity_and_stale_source_rejects(fixture):
    add = {"kind": "add", "player_id": -101, "slot_id": 20}
    drop = {"kind": "drop", "player_id": 14}
    assert not _inspect(fixture, add, drop)["complete"]
    assert _inspect(fixture, drop, add)["complete"]
    client, request = fixture
    assert (
        client.post(
            "/api/v1/analyses/transaction-plan",
            json={
                **request,
                "canonical_sha256": "0" * 64,
                "actions": [drop],
            },
        ).json()["error"]["code"]
        == "transaction_plan_stale"
    )
    assert client.get("/api/v1/runs").json() == []


def test_bounded_recommendation_paths_are_replayed(fixture):
    add = {"kind": "add", "player_id": -101, "drop_id": 10, "slot_id": 4}
    plan = _inspect(fixture, add, TRADE, discover=True)
    assert plan["recommendations"]["generated"] > 0
    assert plan["recommendations"]["options"]
    for option in plan["recommendations"]["options"]:
        assert _inspect(fixture, *option["actions"])["complete"]
