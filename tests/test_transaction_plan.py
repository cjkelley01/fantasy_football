from dataclasses import replace
from types import SimpleNamespace

import pytest

from fantasy_football.app import transaction_plan
from fantasy_football.canonical.model import (
    MatchupPhase,
    ProjectionClass,
    ProjectionSource,
)
from fantasy_football.partial_week import PlayerScoreState
from fantasy_football.player_outcomes import ProvisionalNormalModel
from tests import test_trade_discovery
from tests.test_app_service import FixtureStore

generate_synthetic_scenario = ProvisionalNormalModel.generate_scenario
source_fixture = test_trade_discovery.trade_fixture


@pytest.fixture
def fixture(source_fixture, monkeypatch, tmp_path):
    import sqlite3

    client, store, request = source_fixture
    store.path = tmp_path / "plan-source.db"
    monkeypatch.setattr(
        store, "_connect", lambda: sqlite3.connect(store.path), raising=False
    )
    source = store.loaded.snapshot
    free = next(row for row in source.players if row.player_id == -101)
    snapshot = replace(
        source,
        fantasy_matchups=tuple(
            row
            for row in source.fantasy_matchups
            if row.matchup_period_id
            in {
                period.matchup_period_id
                for period in source.matchup_periods
                if period.phase is MatchupPhase.REGULAR
            }
        ),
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


def _analysis_request(fixture, actions, result, failed=None):
    _, plan = fixture
    branch = (
        result
        if failed is None
        else next(
            row for row in result["claim_failure_cases"] if row["index"] == failed
        )
    )
    digest = branch["analysis_sha256"]
    assert digest
    return {
        "snapshot": plan["snapshot"],
        "simulation": {
            "master_seed": 7,
            "first_path_index": 0,
            "path_count": 2,
            "ir_policy": "projection_based",
            "waiver_boundary": "modeled_weekly_v1",
            "require_complete": True,
            "reject_incomplete_valuations": True,
        },
        "precision": {
            "family_confidence_level": 0.95,
            "target_half_width_probability": 0.1,
            "minimum_paths": 2,
            "maximum_paths": 2,
            "evaluation_interval_paths": 2,
        },
        "outcome_model": {
            "model_type": "provisional_normal",
            "base_stddev_points": 3,
            "projection_scale": 0.35,
        },
        "scenario": {"scenario_id": digest, "changes": []},
        "mixed_plan": {
            "plan": {**plan, "actions": actions},
            "failed_claim_index": failed,
            "checked_plan_sha256": digest,
            "build": result["analysis_build"],
            "ordered_state_sha256": [step["state_sha256"] for step in branch["steps"]],
        },
    }


def _completed(client, run_id):
    from time import monotonic, sleep

    deadline = monotonic() + 5
    while monotonic() < deadline:
        record = client.get(f"/api/v1/runs/{run_id}").json()
        if record["status"] not in ("queued", "running", "cancel_requested"):
            return record
        sleep(0.02)
    pytest.fail("Synthetic plan job did not finish.")


def test_exact_mixed_branch_retains_paired_result_and_states(fixture, monkeypatch):
    client, _ = fixture
    monkeypatch.setattr(transaction_plan, "_supports_analysis", lambda _: True)
    monkeypatch.setattr(
        ProvisionalNormalModel, "generate_scenario", generate_synthetic_scenario
    )
    actions = [TRADE, {"kind": "add", "player_id": -101, "drop_id": 15, "slot_id": 4}]
    checked = _inspect(fixture, *actions)
    request = _analysis_request(fixture, actions, checked)
    assert client.get("/api/v1/runs").json() == []
    response = client.post("/api/v1/runs/manual-scenario", json=request)
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    run = _completed(client, run_id)
    assert run["status"] == "completed", run
    assert run["plan_requesting_team_id"] == 1
    first = client.get(f"/api/v1/runs/{run_id}/result")
    assert first.status_code == 200, first.text
    payload = first.json()
    assert payload["result"]["matched_path_count"] == 2
    assert payload["result"]["mixed_plan"]["plan"]["actions"][1]["drop_id"] == 15
    assert payload["result"]["scenario_sha256"] == checked["analysis_sha256"]
    assert payload["result"]["mixed_plan_state_sha256"] == [
        step["state_sha256"] for step in checked["steps"]
    ]
    assert (
        payload["result"]["baseline_engine_run_identity_sha256"]
        != payload["result"]["hypothetical_engine_run_identity_sha256"]
    )
    assert client.get(f"/api/v1/runs/{run_id}/result").json() == payload
    assert len(client.get("/api/v1/runs").json()) == 1


def test_failure_branch_has_distinct_seal_and_stale_or_modified_admission_fails(
    fixture, monkeypatch
):
    client, _ = fixture
    monkeypatch.setattr(transaction_plan, "_supports_analysis", lambda _: True)
    actions = [
        {"kind": "waiver", "player_id": 91, "drop_id": 14, "slot_id": 20},
        {"kind": "drop", "player_id": 10},
    ]
    checked = _inspect(fixture, *actions)
    request = _analysis_request(fixture, actions, checked, failed=0)
    assert checked["analysis_sha256"] != request["mixed_plan"]["checked_plan_sha256"]
    request["mixed_plan"]["plan"]["actions"] = list(reversed(actions))
    response = client.post("/api/v1/runs/manual-scenario", json=request)
    assert response.json()["error"]["code"] == "mixed_plan_request_invalid"
    # The failed-claim index now names a drop. Restore order and change the source instead.
    request["mixed_plan"]["plan"]["actions"] = actions
    request["mixed_plan"]["plan"]["canonical_sha256"] = "0" * 64
    response = client.post("/api/v1/runs/manual-scenario", json=request)
    assert response.json()["error"]["code"] == "transaction_plan_stale"
    assert client.get("/api/v1/runs").json() == []


def test_complete_failed_claim_is_analyzed_and_preserved(fixture, monkeypatch):
    client, _ = fixture
    monkeypatch.setattr(transaction_plan, "_supports_analysis", lambda _: True)
    monkeypatch.setattr(
        ProvisionalNormalModel, "generate_scenario", generate_synthetic_scenario
    )
    actions = [
        {"kind": "waiver", "player_id": 91, "drop_id": 14, "slot_id": 20},
        {"kind": "drop", "player_id": 10},
    ]
    checked = _inspect(fixture, *actions)
    failed = checked["claim_failure_cases"][0]
    assert failed["steps"][0]["status"] == "claim_failed"
    response = client.post(
        "/api/v1/runs/manual-scenario",
        json=_analysis_request(fixture, actions, checked, failed=0),
    )
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    run = _completed(client, run_id)
    assert run["status"] == "completed", run
    result = client.get(f"/api/v1/runs/{run_id}/result").json()["result"]
    assert result["mixed_plan"]["failed_claim_index"] == 0
    assert result["scenario_sha256"] == failed["analysis_sha256"]
    assert any(
        "Its linked drop is skipped" in message for message in result["assumptions"]
    )


def test_unsupported_branch_and_cancelled_job_create_no_result(fixture, monkeypatch):
    from threading import Event

    from fantasy_football.app import mixed_plan_analysis
    from fantasy_football.monte_carlo import MonteCarloCancelled

    client, _ = fixture
    actions = [TRADE, {"kind": "add", "player_id": -101, "drop_id": 15, "slot_id": 4}]
    assert _inspect(fixture, *actions)["analysis_sha256"] is None
    monkeypatch.setattr(transaction_plan, "_supports_analysis", lambda _: True)
    request = _analysis_request(fixture, actions, _inspect(fixture, *actions))
    monkeypatch.setattr(mixed_plan_analysis, "_supports_analysis", lambda _: False)
    assert (
        client.post("/api/v1/runs/manual-scenario", json=request).json()["error"][
            "code"
        ]
        == "mixed_plan_boundary_unsupported"
    )
    assert client.get("/api/v1/runs").json() == []
    monkeypatch.setattr(mixed_plan_analysis, "_supports_analysis", lambda _: True)
    started = Event()
    released = Event()

    def cancellable(*_, stop_requested, **__):
        started.set()
        assert released.wait(5)
        assert stop_requested()
        raise MonteCarloCancelled

    monkeypatch.setattr(mixed_plan_analysis, "run_monte_carlo_batch", cancellable)
    response = client.post("/api/v1/runs/manual-scenario", json=request)
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    assert started.wait(5)
    try:
        assert client.post(f"/api/v1/runs/{run_id}/cancel").status_code == 200
    finally:
        released.set()
    run = _completed(client, run_id)
    assert run["status"] == "cancelled", run
    assert not run["result_available"]
