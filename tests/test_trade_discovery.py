from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app import trade_discovery
from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.canonical.model import (
    LineupSlotNamespace,
    LineupSlotRule,
    ProjectionClass,
    ProjectionSource,
    RosterEntry,
    SlotKind,
)
from fantasy_football.trade_candidates import (
    TradeShape,
    breadth_first_trade_candidates,
    enumerate_single_trade_candidates,
)
from tests.test_app_service import FixtureStore
from tests.test_trade_candidates import _config, _snapshot, _state


def test_filtered_round_robin_attempts_match_exhaustive_reference():
    source = _snapshot()
    state = _state(source)
    config = _config(
        counterparties=(2, 3),
        universe=(1, 2, 3, 10, 11, 12),
        shapes=tuple(TradeShape(a, b) for a in (1, 2) for b in (1, 2)),
    )
    reference = enumerate_single_trade_candidates(source, state, config)
    count, stream = breadth_first_trade_candidates(source, state, config)
    rows = list(stream)
    assert count == len(rows) == reference.coverage.combination_count
    assert {
        row.counterparty_team_id
        for row in rows[:8]
        if hasattr(row, "counterparty_team_id")
    } == {2, 3}
    assert {row.candidate_id for row in rows if hasattr(row, "candidate_id")} == {
        row.candidate_id for row in reference.candidates
    }
    count, stream = breadth_first_trade_candidates(source, state, config, targets={12})
    rows = list(stream)
    assert count == len(rows) == 6
    assert {row.candidate_id for row in rows if hasattr(row, "candidate_id")} == {
        row.candidate_id
        for row in reference.candidates
        if 12 in row.incoming_player_ids
    }


def _rosters():
    source = _snapshot()
    players = {row.player_id: row for row in source.players}
    receivers = (10, 11, 12, 13, 15)
    additions = tuple(
        replace(
            players[11],
            player_id=pid,
            display_name=f"Extra player {pid}",
            default_position_id=4 if pid == 15 else 1,
            eligible_lineup_slot_ids=(4, 20) if pid == 15 else (0, 20),
        )
        for pid in range(14, 18)
    )
    points = {
        1: 20.0,
        2: 5.0,
        3: 10.0,
        4: 10.0,
        10: 4.0,
        11: 16.0,
        12: 10.0,
        13: 10.0,
        14: 14.0,
        15: 15.0,
        16: 4.0,
        17: 4.0,
    }
    player_weeks = []
    for row in source.player_weeks:
        if row.player_id == 11:
            player_weeks.extend(replace(row, player_id=pid) for pid in range(14, 18))
        player_weeks.append(row)
    return replace(
        source,
        lineup_slot_namespace=LineupSlotNamespace(
            tuple(sorted({*source.lineup_slot_namespace.observed_slot_ids, 4}))
        ),
        rules=replace(
            source.rules,
            lineup_slots=(
                *source.rules.lineup_slots,
                LineupSlotRule(4, 1, SlotKind.STARTER, "WR"),
            ),
        ),
        players=tuple(
            sorted(
                (
                    *(
                        replace(
                            row, default_position_id=4, eligible_lineup_slot_ids=(4, 20)
                        )
                        if row.player_id in receivers
                        else row
                        for row in source.players
                    ),
                    *additions,
                ),
                key=lambda row: row.player_id,
            )
        ),
        player_weeks=tuple(
            sorted(
                (
                    replace(
                        row,
                        raw_projection=points[row.player_id],
                        effective_projection=points[row.player_id],
                        projection_class=ProjectionClass.PRESENT,
                        effective_source=ProjectionSource.ESPN,
                    )
                    if row.player_id in points
                    else row
                    for row in player_weeks
                ),
                key=lambda row: (row.player_id, row.scoring_week),
            )
        ),
        roster_entries=tuple(
            sorted(
                (
                    *(
                        replace(row, lineup_slot_id=4)
                        if row.player_id in receivers
                        else row
                        for row in source.roster_entries
                    ),
                    *(
                        RosterEntry(pid, pid - 13, 20, pid - 13)
                        for pid in range(14, 18)
                    ),
                ),
                key=lambda row: (row.team_id, row.player_id),
            )
        ),
    )


@pytest.fixture
def trade_fixture(monkeypatch, tmp_path):
    snapshot = _rosters()
    monkeypatch.setattr(
        trade_discovery,
        "datetime",
        SimpleNamespace(now=lambda _: snapshot.retrieval_finished_at_utc),
    )
    store = FixtureStore(snapshot)
    monkeypatch.setattr(
        store, "newest_metadata", lambda *_: store.loaded.metadata, raising=False
    )
    monkeypatch.setattr(
        trade_discovery,
        "inspect_trade_timing",
        lambda *_: (
            (snapshot.first_simulation_week,),
            {row.player_id: snapshot.first_simulation_week for row in snapshot.players},
        ),
    )
    service = ApplicationService(
        ApplicationDependencies(store, build_revision="trade-fixture")
    )
    monkeypatch.setattr(
        service, "_weekly_lineup_from_loaded", lambda *_, **__: object()
    )
    from fantasy_football.partial_week import PlayerScoreState

    evidence = SimpleNamespace(
        lineups=(),
        players=tuple(
            SimpleNamespace(
                player_id=row.player_id, score_state=PlayerScoreState.UNSTARTED
            )
            for row in snapshot.player_weeks
            if row.scoring_week == snapshot.first_simulation_week
        ),
    )
    monkeypatch.setattr(
        trade_discovery,
        "build_current_week_input",
        lambda *_: SimpleNamespace(evidence=evidence),
    )
    monkeypatch.setattr(
        trade_discovery,
        "_pregame_projections",
        lambda loaded, *_: {
            row.player_id: row.effective_projection
            for row in loaded.snapshot.player_weeks
            if row.scoring_week == snapshot.first_simulation_week
            and row.raw_projection is not None
        },
    )

    def no_draw(*_args, **_kwargs):
        pytest.fail("Trade discovery generated a sampled scenario.")

    monkeypatch.setattr(
        "fantasy_football.player_outcomes.ProvisionalNormalModel.generate_scenario",
        no_draw,
    )
    payload = {
        "snapshot": {"snapshot_id": snapshot.snapshot_id},
        "requesting_team_id": 1,
        "counterparty_team_id": 2,
        "canonical_sha256": store.loaded.metadata.canonical_sha256,
    }
    with TestClient(create_app(service, database_path=tmp_path / "runs.db")) as client:
        yield client, store, payload


def _search(client, request, **update):
    response = client.post(
        "/api/v1/analyses/trade-discovery", json={**request, **update}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_mutual_gain_from_positional_surplus_and_one_sided_options(trade_fixture):
    client, _, request = trade_fixture
    result = _search(client, request)
    best = result["current_week"][0]
    assert best["outgoing_player_ids"] == [14]
    assert best["incoming_player_ids"] == [15]
    assert best["current_week_outlook"] == "mutual_gain"
    assert [row["current_week_delta"] for row in best["impacts"]] == [11.0, 9.0]
    assert best["rest_of_season_outlook"] == "mutual_gain"
    assert any(
        row["current_week_outlook"] == "one_sided" for row in result["current_week"]
    )
    assert client.get("/api/v1/runs").json() == []


def test_unbalanced_trade_completion_and_filtered_coverage(trade_fixture):
    client, _, request = trade_fixture
    result = _search(client, request, include_multi_player=True, target_player_id=15)
    assert result["attempted"] == result["combinations"] == 18
    rows = result["current_week"] + result["rest_of_season"] + result["unresolved"]
    assert all(15 in row["incoming_player_ids"] for row in rows)
    unequal = [
        row
        for row in rows
        if len(row["outgoing_player_ids"]) != len(row["incoming_player_ids"])
    ]
    assert any(
        {event["action"] for event in row["completion"]} == {"drop", "add"}
        for row in unequal
    )


def test_missing_ros_evidence_does_not_hide_weekly_signal(trade_fixture):
    client, store, request = trade_fixture
    source = store.loaded.snapshot
    changed = replace(
        source,
        player_weeks=tuple(
            replace(
                row,
                raw_projection=None,
                effective_projection=0.0,
                projection_class=ProjectionClass.MISSING,
                effective_source=ProjectionSource.MISSING_PROJECTION_POLICY,
            )
            if row.player_id == 15 and row.scoring_week > source.first_simulation_week
            else row
            for row in source.player_weeks
        ),
    )
    store.loaded = replace(store.loaded, snapshot=changed)
    result = _search(client, request, target_player_id=15)
    best = result["current_week"][0]
    assert best["current_week_outlook"] == "mutual_gain"
    assert best["rest_of_season_outlook"] == "unresolved"
    assert result["rest_of_season_scored"] < result["current_week_scored"]


def test_stale_or_time_limited_discovery_never_admits_work(trade_fixture, monkeypatch):
    client, _, request = trade_fixture
    monkeypatch.setattr(trade_discovery, "COOPERATIVE_SECONDS", -1)
    result = _search(client, request)
    assert result["attempted"] == 0 < result["combinations"]
    assert result["stop_reason"] == "time_limit"
    assert result["rest_of_season_assessed"] == 0
    assert (
        client.post(
            "/api/v1/analyses/trade-discovery",
            json={
                **request,
                "canonical_sha256": "0" * 64,
            },
        ).status_code
        == 422
    )
    assert client.get("/api/v1/runs").json() == []


def test_weekly_and_future_can_conflict_on_exact_same_exchange(trade_fixture):
    client, store, request = trade_fixture
    source = store.loaded.snapshot
    store.loaded = replace(
        store.loaded,
        snapshot=replace(
            source,
            player_weeks=tuple(
                replace(row, raw_projection=23.0, effective_projection=23.0)
                if row.player_id == 15
                and row.scoring_week > source.first_simulation_week
                else replace(row, raw_projection=1.0, effective_projection=1.0)
                if row.player_id == 14
                and row.scoring_week > source.first_simulation_week
                else row
                for row in source.player_weeks
            ),
        ),
    )
    result = _search(client, request)
    option = next(
        row
        for row in result["current_week"]
        if row["outgoing_player_ids"] == [14] and row["incoming_player_ids"] == [15]
    )
    assert option["current_week_outlook"] == "mutual_gain"
    assert option["rest_of_season_outlook"] == "one_sided"
    assert option["conflicting_horizons"] is True


def test_later_eligible_transfer_has_no_current_week_comparison(
    trade_fixture, monkeypatch
):
    client, store, request = trade_fixture
    snapshot = store.loaded.snapshot
    week = snapshot.first_simulation_week
    monkeypatch.setattr(
        trade_discovery,
        "inspect_trade_timing",
        lambda *_: (
            (week, week + 1),
            {row.player_id: week + (row.player_id == 15) for row in snapshot.players},
        ),
    )
    result = _search(client, request, target_player_id=15)
    assert result["current_week_scored"] == 0
    assert not result["current_week"]
    assert result["rest_of_season_scored"] > 0


@pytest.mark.parametrize("disabled", [False, True])
def test_passed_deadline_or_disabled_rules_block_discovery(trade_fixture, disabled):
    client, store, request = trade_fixture
    source = store.loaded.snapshot
    trade_rules = replace(
        source.rules.trades,
        enabled=not disabled,
        deadline_utc=source.retrieval_finished_at_utc - timedelta(seconds=1),
    )
    store.loaded = replace(
        store.loaded,
        snapshot=replace(source, rules=replace(source.rules, trades=trade_rules)),
    )
    response = client.post("/api/v1/analyses/trade-discovery", json=request)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "trade_discovery_blocked"
    assert (
        "prohibit trades" if disabled else "deadline has passed"
    ) in response.json()["error"]["message"]


def test_unresolved_trade_permissions_are_hypothetical_only(trade_fixture, monkeypatch):
    client, store, request = trade_fixture
    week = store.loaded.snapshot.first_simulation_week
    monkeypatch.setattr(
        trade_discovery, "inspect_trade_timing", lambda *_: ((week,), {})
    )
    result = _search(client, request)
    assert not result["current_week"] and not result["rest_of_season"]
    assert result["unresolved"]
    assert all(
        row["eligibility"] == "unresolved" and not row["analysis_compatible"]
        for row in result["unresolved"]
    )


def test_later_timing_survives_scoring_failure_and_valuation_starts_at_boundary(
    trade_fixture, monkeypatch
):
    client, store, request = trade_fixture
    snapshot = store.loaded.snapshot
    week = snapshot.first_simulation_week
    effective = week + 2
    monkeypatch.setattr(
        trade_discovery,
        "inspect_trade_timing",
        lambda *_: (
            (week, week + 1, effective),
            {row.player_id: effective for row in snapshot.players},
        ),
    )

    def unavailable(*_):
        raise trade_discovery.CurrentWeekEvidenceError("Missing scoring evidence")

    monkeypatch.setattr(trade_discovery, "build_current_week_input", unavailable)
    observed = []
    original = trade_discovery.value_roster_for_ordering

    def track(*args, **kwargs):
        observed.append(kwargs["first_scoring_week"])
        return original(*args, **kwargs)

    monkeypatch.setattr(trade_discovery, "value_roster_for_ordering", track)
    result = _search(client, request, target_player_id=15)
    assert result["rest_of_season"]
    assert set(observed) == {effective}
    assert all(
        row["eligibility"] == "later_eligible"
        and row["effective_week"] == effective
        and not row["analysis_compatible"]
        for row in result["rest_of_season"]
    )


def test_admitted_exchange_passes_exact_trade_lab_preparation(
    trade_fixture, monkeypatch
):
    client, _, request = trade_fixture
    checks = []
    original = trade_discovery.prepare_manual_transaction

    def observe(snapshot, state, scenario, **kwargs):
        result = original(snapshot, state, scenario, **kwargs)
        checks.append((kwargs["trades"][0], scenario.changes))
        return result

    monkeypatch.setattr(trade_discovery, "prepare_manual_transaction", observe)
    result = _search(client, request, include_multi_player=True)
    best = result["current_week"][0]
    assert best["analysis_compatible"] is True and not best["completion"]
    assert any(
        trade.scoring_week == best["effective_week"]
        and {move.player_id for move in changes}
        == set(best["outgoing_player_ids"] + best["incoming_player_ids"])
        for trade, changes in checks
    )
    structural = [row for row in result["unresolved"] if row["completion"]]
    assert structural
    assert all(
        row["eligibility"] == "structural_hypothetical"
        and not row["analysis_compatible"]
        for row in structural
    )
