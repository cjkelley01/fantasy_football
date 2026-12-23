from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from fantasy_football.acquisition_candidates import (
    ImmediateAcquisitionSearchConfiguration,
    enumerate_immediate_acquisition_candidates,
)
from fantasy_football.app import acquisition_outlook
from fantasy_football.app.contracts import AcquisitionOutlookMove, WeeklyLineupDecision
from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.canonical.model import (
    ProjectionClass,
    ProjectionSource,
    RosterEntry,
)
from fantasy_football.evolving_state import IRPolicy, initialize_evolving_state
from fantasy_football.exact_scores import score_units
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
    monkeypatch.setattr(service, "_weekly_lineup_from_loaded", lambda *_, **__: evidence)
    monkeypatch.setattr(acquisition_outlook, "build_current_week_input", lambda *_: object())
    monkeypatch.setattr(acquisition_outlook, "_pregame_projections", lambda *_: {-101: 3.0, 1: 10.0, 4: 5.5})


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
    _assert_coverage(result)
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

def test_current_value_requires_full_assignment_and_distinguishes_zero_from_missing():
    source = canonical_snapshot()
    team = 1
    snapshot = replace(source, players=tuple(
        replace(player, eligible_lineup_slot_ids=(0,)) if player.player_id == 4 else player
        for player in source.players
    ))
    entries = tuple(replace(row, lineup_slot_id=20) if row.player_id == 1 else row
                    for row in snapshot.roster_entries) + (RosterEntry(4, team, 0, None),)
    # Player 4 has no bench edge. The higher-projection QB 1 cannot start
    # while retaining a legal placement for the entire post-addition roster.
    assert acquisition_outlook._current_value(snapshot, entries, team, {-101: 3.0, 1: 50.0, 4: 0.0}) == (
        3.0, score_units(3.0),
    )
    assert acquisition_outlook._current_value(snapshot, entries, team, {-101: 3.0, 1: 50.0}) is None
    assert acquisition_outlook._current_value(snapshot, entries, team, {-101: 3.0, 1: 50.0, 4: None}) is None


def test_current_units_order_values_that_round_to_the_same_total():
    snapshot = canonical_snapshot()
    first = acquisition_outlook._current_value(snapshot, snapshot.roster_entries, 1, {-101: .25, 1: 2**53})
    second = acquisition_outlook._current_value(snapshot, snapshot.roster_entries, 1, {-101: .50, 1: 2**53})
    assert first[0] == second[0] and first[1] < second[1]
    base = {"acquired_player_id": 4, "dropped_player_id": None, "destination_slot_id": 20, "disposition": "authorized_immediate"}
    rows = [(AcquisitionOutlookMove(candidate_id="a", **base), first[1]),
            (AcquisitionOutlookMove(candidate_id="z", **base), second[1])]
    assert [move.candidate_id for move in acquisition_outlook._rank(rows)] == ["z", "a"]


def test_ros_budget_does_not_end_current_week_evaluation(outlook_fixture, monkeypatch):
    client, _, request = outlook_fixture

    def no_remaining_budget(*_args):
        return {}

    monkeypatch.setattr(acquisition_outlook, "_remaining_values", no_remaining_budget)
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["attempted"] == result["scope_destinations"]
    assert result["current_week"] and not result["rest_of_season"]
    assert result["evaluated_rest_of_season"] == 0
    _assert_coverage(result)


def test_breadth_preserves_late_acquisition_under_attempt_bound(outlook_fixture, monkeypatch):
    _, store, _ = outlook_fixture
    source = store.loaded.snapshot
    players = {row.player_id: row for row in source.players}
    snapshot = replace(source,
        players=(*source.players, *(replace(players[3], player_id=pid) for pid in (5, 6)),
                 replace(players[4], player_id=90)),
        player_weeks=tuple(
            [replace(row, raw_projection=5.5, effective_projection=5.5) if row.player_id == 4 else row
             for row in source.player_weeks] +
            [replace(row, player_id=pid) for pid in (5, 6, 90)
             for row in source.player_weeks if row.player_id == (4 if pid == 90 else 3)]
        ),
    )
    monkeypatch.setattr(acquisition_outlook, "ATTEMPT_LIMIT", 20)
    result = acquisition_outlook._evaluate(
        snapshot, 1, snapshot.first_simulation_week, None, {-101: 3, 1: 10, 4: 5.5, 90: 5.5},
        acquisition_outlook.monotonic() + 10,
    )
    assert result["stop_reason"] == "attempt_limit"
    assert result["rest_of_season"][0].acquired_player_id == 90
    _assert_coverage(result)


def test_ros_missing_projection_is_not_covered_by_model_completeness(outlook_fixture):
    _, store, _ = outlook_fixture
    snapshot = store.loaded.snapshot
    week = snapshot.first_simulation_week + 1
    missing_row = replace(next(row for row in snapshot.player_weeks if row.player_id == 4 and row.scoring_week == week),
                          projection_class=ProjectionClass.MISSING, raw_projection=None,
                          effective_projection=0, effective_source=ProjectionSource.MISSING_PROJECTION_POLICY)
    changed = replace(snapshot, player_weeks=tuple(
        missing_row if row.player_id == 4 and row.scoring_week == week else row for row in snapshot.player_weeks
    ))
    result = acquisition_outlook._evaluate(changed, 1, week-1, None, {-101: 3, 1: 10, 4: 5.5},
                                           acquisition_outlook.monotonic() + 10)
    assert any(move.acquired_player_id == 4 and move.rest_of_season_delta is None for move in result["unranked"])
    assert not any(move.acquired_player_id == 4 for move in result["rest_of_season"])
    _assert_coverage(result)


def _assert_coverage(result):
    assert result["scope_destinations"] >= result["attempted"]
    legal = result["attempted"] - result["rejected"]
    assert legal == result["evaluated"] + result["unevaluated_current_week"]
    assert legal == result["evaluated_rest_of_season"] + result["unevaluated_rest_of_season"]
    assert result["unresolved_current_week"] <= result["evaluated"]
    assert result["unresolved_rest_of_season"] <= result["evaluated_rest_of_season"]


def test_time_stop_counts_no_unattempted_candidate_as_checked(outlook_fixture, monkeypatch):
    client, _, request = outlook_fixture
    monkeypatch.setattr(acquisition_outlook, "COOPERATIVE_SECONDS", -1)
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["stop_reason"] == "time_limit" and result["attempted"] == 0 < result["scope_destinations"]
    _assert_coverage(result)


def test_new_player_week_requires_matching_unlocked_source_and_projection():
    from types import SimpleNamespace as Row

    week = 15
    snapshot = Row(
        live_scoring=Row(observations=[
            Row(player_id=3, source_id="observed", scoring_week=week),
            Row(player_id=4, source_id="observed", scoring_week=week),
            Row(player_id=5, source_id="different-page", scoring_week=week),
            Row(player_id=6, source_id="observed", scoring_week=week),
        ]),
        players=[Row(player_id=pid, nfl_team_id=1) for pid in (3, 4, 5, 6)],
        player_weeks=[
            Row(player_id=pid, scoring_week=week, raw_projection=value, effective_projection=value,
                projection_class=ProjectionClass.MISSING if value is None else (ProjectionClass.EXPLICIT_ZERO if value == 0 else ProjectionClass.PRESENT))
            for pid, value in ((3, 0.0), (4, None), (5, 14.0), (6, 18.0))
        ],
        nfl_teams=[],
        nfl_games=[Row(scoring_week=week, status=acquisition_outlook.NFLGameStatus.SCHEDULED,
                       home_nfl_team_id=1, away_nfl_team_id=2)],
    )
    response = Row(
        view="kona_player_info", parameters={"scoringPeriodId": week}, source_id="observed",
        payload={"players": [
            {"id": 3, "lineupLocked": False},
            {"id": 4, "lineupLocked": False},
            {"id": 5, "lineupLocked": False},
            {"id": 6, "lineupLocked": False, "rosterLocked": True},
        ]},
    )
    loaded = Row(snapshot=snapshot, raw_sources=[Row(response=response)])
    partial = Row(evidence=Row(players=[]))

    assert acquisition_outlook._pregame_projections(loaded, partial, week) == {3: 0.0}



def test_distinct_move_cap_still_accounts_for_all_destinations(outlook_fixture, monkeypatch):
    client, _, request = outlook_fixture
    monkeypatch.setattr(acquisition_outlook, "VALUATION_LIMIT", 1)
    response = client.post("/api/v1/analyses/acquisition-outlook", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["stop_reason"] == "complete"
    assert result["attempted"] == result["scope_destinations"]
    assert result["unevaluated_current_week"] > 0
    assert result["unevaluated_rest_of_season"] > 0
    _assert_coverage(result)
