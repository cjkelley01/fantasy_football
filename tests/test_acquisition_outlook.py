from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from fantasy_football.acquisition_candidates import (
    ImmediateAcquisitionSearchConfiguration,
    enumerate_immediate_acquisition_candidates,
)
from fantasy_football.app import acquisition_outlook
from fantasy_football.app.contracts import WeeklyLineupDecision
from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.canonical.model import ProjectionClass, ProjectionSource
from fantasy_football.evolving_state import IRPolicy, initialize_evolving_state
from fantasy_football.lineup_optimizer import optimize_starting_lineup
from fantasy_football.roster_value import value_roster_for_ordering
from fantasy_football.weekly_transactions import WaiverBoundaryPolicy
from tests.canonical_fixtures import canonical_snapshot
from tests.test_app_service import FixtureStore


@pytest.fixture
def outlook_fixture(monkeypatch, tmp_path):
    source = canonical_snapshot()
    snapshot = replace(source, player_weeks=tuple(
        replace(row, raw_projection=3.0, effective_projection=3.0) if row.player_id == -101 else
        replace(row, raw_projection=30.0, effective_projection=30.0)
        if row.player_id == 4 and row.scoring_week > source.first_simulation_week else
        replace(row, raw_projection=1.0, effective_projection=1.0, projection_class=ProjectionClass.PRESENT,
                effective_source=ProjectionSource.ESPN)
        if row.player_id == 3 and row.scoring_week > source.first_simulation_week else row
        for row in source.player_weeks
    ))
    store = FixtureStore(snapshot)
    monkeypatch.setattr(store, "newest_metadata", lambda *_: store.loaded.metadata, raising=False)
    service = ApplicationService(ApplicationDependencies(store, build_revision="outlook-fixture"))
    lineup = optimize_starting_lineup(snapshot, 1, snapshot.first_simulation_week)
    evidence = WeeklyLineupDecision(
        snapshot_id=snapshot.snapshot_id, canonical_sha256=store.loaded.metadata.canonical_sha256,
        team_id=1, scoring_week=snapshot.first_simulation_week, matchup_period_id=1,
        retrieval_finished_at_utc=snapshot.retrieval_finished_at_utc, saved_starters=(),
        projected_starters=(), saved_projected_points=lineup.total_projected_points,
        optimized_projected_points=lineup.total_projected_points,
    )
    monkeypatch.setattr(service, "_weekly_lineup_from_loaded", lambda *_: evidence)

    def no_draw(*_args, **_kwargs):
        pytest.fail("Deterministic acquisition outlook generated scenarios.")

    monkeypatch.setattr("fantasy_football.player_outcomes.ProvisionalNormalModel.generate_scenario", no_draw)
    request = {
        "snapshot": {"snapshot_id":snapshot.snapshot_id,"league_id":snapshot.league_id,"season":snapshot.season},
        "requesting_team_id": 1, "canonical_sha256": evidence.canonical_sha256,
    }
    with TestClient(create_app(service, database_path=tmp_path/"outlook.sqlite3")) as client:
        yield client, store, request


def test_complete_outlook_matches_reference_and_keeps_future_only_options(outlook_fixture):
    client, store, request = outlook_fixture
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    snapshot = store.loaded.snapshot
    week = snapshot.first_simulation_week
    state = initialize_evolving_state(snapshot, scoring_week=week, ir_policy=IRPolicy.PROJECTION_BASED)
    candidates = enumerate_immediate_acquisition_candidates(
        snapshot, state, ImmediateAcquisitionSearchConfiguration(
            1, (3, 4), waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1,
        ),
    )
    expected = []
    baseline_ros, _ = value_roster_for_ordering(snapshot, state, 1, first_scoring_week=week + 1)
    for item in candidates.candidates:
        if item.resulting_state is None:
            continue
        future, exact = value_roster_for_ordering(snapshot, item.resulting_state, 1, first_scoring_week=week + 1)
        if future.is_complete and baseline_ros.is_complete:
            expected.append((-exact, item.candidate_id))
    assert result["stop_reason"] == "complete"
    assert result["attempted"] == candidates.coverage.raw_combination_count
    assert result["rejected"] > 0 and result["unresolved_current_week"] > 0
    assert [move["candidate_id"] for move in result["rest_of_season"]] == [
        candidate_id for _, candidate_id in sorted(expected)[:20]
    ]
    assert any(move["disposition"] == "conditional_waiver" and move["rest_of_season_delta"] > 0
               and move["current_week_delta"] == 0 for move in result["rest_of_season"]), result
    assert client.get("/api/v1/runs").json() == []


def test_outlook_reports_bound_and_refuses_stale_source(outlook_fixture, monkeypatch):
    client, store, request = outlook_fixture
    monkeypatch.setattr(acquisition_outlook, "ATTEMPT_LIMIT", 1)
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.status_code == 200, response.text
    assert response.json()["stop_reason"] == "attempt_limit"
    monkeypatch.setattr(store, "newest_metadata", lambda *_: replace(store.loaded.metadata,snapshot_id="newer"))
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.json()["error"]["code"] == "acquisition_outlook_stale"
    assert client.get("/api/v1/runs").json() == []
