"""Small synthetic replays for opt-in workflow diagnostics."""

import json

from fantasy_football.app import transaction_plan
from fantasy_football.app.contracts import BaselineAnalysisRequest
from fantasy_football.app.decision_performance import CONTRACT, capture
from fantasy_football.player_outcomes import ProvisionalNormalModel
from tests import (
    test_acquisition_outlook,
    test_background_runs,
    test_trade_discovery,
    test_transaction_plan,
)

outlook_fixture = test_acquisition_outlook.outlook_fixture
trade_fixture = test_trade_discovery.trade_fixture
source_fixture = test_trade_discovery.trade_fixture
fixture = test_transaction_plan.fixture
background = test_background_runs.background


def report(records):
    for record in records:
        assert record["contract"] == CONTRACT
        assert record["total_wall_ns"] >= 0
        assert (
            sum(p["exclusive_wall_ns"] for p in record["phases"].values())
            <= record["total_wall_ns"]
        )
        print("DECISION_PERF " + json.dumps(record, sort_keys=True))


def test_synthetic_acquisition_and_trade_observations_preserve_results(
    outlook_fixture, trade_fixture
):
    acquisition, _, acquisition_request = outlook_fixture
    trades, _, trade_request = trade_fixture
    cases = (
        (
            acquisition,
            "acquisition-outlook",
            acquisition_request,
            "acquisition_discovery",
        ),
        (
            trades,
            "trade-discovery",
            {**trade_request, "counterparty_team_id": None},
            "trade_discovery",
        ),
    )
    records = []
    for client, route, request, workflow in cases:
        path = "/api/v1/analyses/" + route
        unchanged = client.post(path, json=request)
        with capture(records.append):
            measured = client.post(path, json=request)
        assert measured.status_code == unchanged.status_code == 200
        assert measured.json() == unchanged.json()
        row = next(record for record in records if record["workflow"] == workflow)
        assert row["metadata"]["simulation_paths"] == 0
        assert row["metadata"]["canonical_sha256"]
        assert row["phases"]["candidate_and_feasibility"]["calls"] > 1
        assert client.get("/api/v1/runs").json() == []
    report(records)


def test_conditional_preview_paired_and_reopen(fixture, monkeypatch):
    client, _ = fixture
    monkeypatch.setattr(transaction_plan, "_supports_analysis", lambda _: True)
    actions = [
        {"kind": "waiver", "player_id": 91, "drop_id": 14, "slot_id": 20},
        {"kind": "drop", "player_id": 10},
    ]
    original = test_transaction_plan._inspect(fixture, *actions)
    records = []
    with capture(records.append):
        checked = test_transaction_plan._inspect(fixture, *actions)
        assert checked == original
        request = test_transaction_plan._analysis_request(
            fixture, actions, checked, failed=0
        )
        monkeypatch.setattr(
            ProvisionalNormalModel,
            "generate_scenario",
            test_transaction_plan.generate_synthetic_scenario,
        )
        submitted = client.post("/api/v1/runs/manual-scenario", json=request)
        assert submitted.status_code == 202, submitted.text
        run_id = submitted.json()["run_id"]
        assert test_transaction_plan._completed(client, run_id)["status"] == "completed"
        first = client.get(f"/api/v1/runs/{run_id}/result").json()
        assert client.get(f"/api/v1/runs/{run_id}/result").json() == first
    replay = client.post("/api/v1/runs/manual-scenario", json=request).json()
    replay_id = replay["run_id"]
    assert test_transaction_plan._completed(client, replay_id)["status"] == "completed"
    comparable = client.get(f"/api/v1/runs/{replay_id}/result").json()["result"]
    for key in (
        "scenario_sha256",
        "mixed_plan_state_sha256",
        "teams",
        "matched_path_count",
        "baseline_engine_run_identity_sha256",
        "hypothetical_engine_run_identity_sha256",
    ):
        assert comparable[key] == first["result"][key]
    assert len(client.get("/api/v1/runs").json()) == 2
    worker = next(row for row in records if row["workflow"] == "background_run")
    assert (
        worker["metadata"]["baseline_paths"]
        == worker["metadata"]["hypothetical_paths"]
        == 2
    )
    assert worker["metadata"]["queue_delay_ns"] >= 0
    assert {"simulation_baseline", "simulation_hypothetical", "retention"} <= worker[
        "phases"
    ].keys()
    report(records)


def test_cold_baseline_and_compatible_retained_reuse(background):
    snapshot, _, store, coordinator = background
    req = BaselineAnalysisRequest(
        snapshot=test_background_runs._selector(snapshot),
        simulation=test_background_runs._simulation(),
        precision=test_background_runs._precision(),
        outcome_model=test_background_runs._model(),
    )
    records = []
    with capture(records.append):
        new = coordinator.ensure_baseline(req)
        assert not new.reused
        assert test_background_runs._wait(store, new.run_id).status == "completed"
        warm = coordinator.ensure_baseline(req)
        assert warm.reused and warm.run_id == new.run_id
        assert store.result(new.run_id).run.run_id == new.run_id
    assert len(store.list()) == 1
    admissions = [row for row in records if row["workflow"] == "coordinator_admission"]
    assert [row["metadata"]["reuse"] for row in admissions] == [
        "new_run",
        "compatible_completed",
    ]
    report(records)


def test_cancelled_replay_marks_partial_phases(fixture, monkeypatch):
    records = []
    with capture(records.append):
        test_transaction_plan.test_unsupported_branch_and_cancelled_job_create_no_result(
            fixture, monkeypatch
        )
    worker = next(
        record for record in records if record["workflow"] == "background_run"
    )
    assert worker["metadata"]["outcome"] == "cancelled"
    assert worker["phases"]["simulation_baseline"]["returned"] == 0
    assert "simulation_hypothetical" in worker["unobserved_phases"]
    report(records)
