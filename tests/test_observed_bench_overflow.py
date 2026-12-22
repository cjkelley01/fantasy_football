"""Adversarial team-scoped overflow transition fixtures."""

from dataclasses import replace

import pytest

from fantasy_football.automatic_rosters import release_modeled_drops
from fantasy_football.canonical.model import ProjectionClass, RosterEntry
from fantasy_football.effective_trades import (
    EffectiveTrade, EffectiveTradeError, TradeTransfer, apply_effective_trade,
)
from fantasy_football.evolving_state import (
    IRPolicy, TransactionPhase, TransactionStateError, add_player, advance_cycle,
    drop_player, initialize_evolving_state, validate_evolving_state,
)
from fantasy_football.observed_overflow import has_overflow_permission
from fantasy_football.weekly_transactions import execute_weekly_essential_transactions
from tests.test_automatic_rosters import _owned_policy
from tests.test_roster_value import _valuation_snapshot
from tests.test_weekly_transactions import _policy


@pytest.fixture
def observed():
    snapshot = _valuation_snapshot(competing_teams=1)
    source_id = snapshot.sources[0].source_id
    qb = next(p for p in snapshot.players if p.player_id == 20)
    extra = tuple(replace(qb, player_id=pid, is_undroppable=False, undroppable_source_id=source_id) for pid in (21, 22))
    template = tuple(w for w in snapshot.player_weeks if w.player_id == 20)
    snapshot = replace(
        snapshot,
        players=tuple(
            replace(p, acquisition_status="ONTEAM") if p.player_id == -202 else p
            for p in snapshot.players
        ) + extra,
        roster_entries=snapshot.roster_entries + tuple(RosterEntry(pid, 2, 20, 2) for pid in (21, 22, -202)),
        player_weeks=tuple(
            replace(w, raw_projection=0., effective_projection=0., projection_class=ProjectionClass.EXPLICIT_ZERO)
            if w.player_id == -202 else w for w in snapshot.player_weeks
        ) + tuple(replace(w, player_id=pid) for pid in (21, 22) for w in template),
    )
    state = initialize_evolving_state(
        snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED,
        _allow_observed_bench_overflow=True,
    )
    return snapshot, state


def test_ir_trials_for_observed_overflow_keep_the_reference_boundary(observed, monkeypatch):
    from fantasy_football import automatic_rosters
    from fantasy_football.compact_season_state import CompactSeasonState
    from fantasy_football.lineup_optimizer import prepare_lineup_optimization
    from fantasy_football.observed_overflow import overflow_scoring_scope
    from fantasy_football.prepared_season import prepare_season

    snapshot, _ = observed
    snapshot = replace(
        snapshot,
        players=tuple(
            replace(player, eligible_lineup_slot_ids=tuple(sorted(
                set(player.eligible_lineup_slot_ids) | {21}
            ))) if player.player_id == 20 else player
            for player in snapshot.players
        ),
        roster_entries=tuple(
            replace(entry, lineup_slot_id=21) if entry.player_id == 20 else entry
            for entry in snapshot.roster_entries
        ),
    )
    snapshot, policy = _owned_policy(snapshot)
    initial = initialize_evolving_state(
        snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED,
        _allow_observed_bench_overflow=True,
    )
    assert has_overflow_permission(initial, 2)
    ownership = automatic_rosters.ownership_percentages(snapshot, policy)
    prepared = prepare_season(snapshot)
    parent = CompactSeasonState.from_reference(prepared, initial)
    assert parent._ir_trial_parent_roster(team_id=2, player_id=20) is None

    def reconcile():
        with overflow_scoring_scope(snapshot, (2,)):
            return automatic_rosters.reconcile_ir(
                snapshot, initial, {2}, prepare_lineup_optimization(snapshot), prepared,
                ownership,
            )

    actual = reconcile()
    monkeypatch.setattr(CompactSeasonState, "_incremental_ir_reference", lambda *_: None)
    assert reconcile() == actual
    validate_evolving_state(actual, snapshot)
    assert not has_overflow_permission(actual, 2)


def _team_entries(state, team_id):
    return frozenset(entry for entry in state.roster_entries if entry.team_id == team_id)


def test_action_search_reports_observed_overflow_without_publishing(observed, tmp_path):
    from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
    from fantasy_football.app.service import ApplicationDependencies, ApplicationService, ApplicationServiceError
    from tests.test_app_service import FixtureStore, _action_request
    from tests.test_background_runs import _wait

    snapshot, _ = observed
    service = ApplicationService(ApplicationDependencies(FixtureStore(snapshot)))
    request = _action_request(snapshot)
    with pytest.raises(ApplicationServiceError, match="preserves an ESPN-observed bench overflow") as error:
        service.run_action_search(request)
    assert error.value.code == "action_search_observed_overflow_unsupported"
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(service, store)
    try:
        run = coordinator.submit("action_search", request)
        terminal = _wait(store, run.run_id)
        assert terminal.status == "failed"
        assert terminal.error_code == error.value.code
        assert terminal.error_message == str(error.value)
        assert not terminal.result_available
    finally:
        assert coordinator.close()


@pytest.mark.parametrize("source_state", ["unverified", "locked", "unlocked"])
def test_pregame_acquisition_and_baseline_with_observed_overflow(
    observed, tmp_path, monkeypatch, source_state,
):
    import json
    from types import SimpleNamespace

    from fantasy_football import current_week
    from fantasy_football.app.background import (
        BackgroundRunCoordinator,
        BackgroundRunStore,
    )
    from fantasy_football.app.contracts import BaselineAnalysisRequest, UnifiedCandidateConfiguration
    from fantasy_football.app.service import (
        ApplicationDependencies, ApplicationService, ApplicationServiceError,
    )
    from fantasy_football.app.shared_forecast import shared_forecast
    from fantasy_football.canonical.model import (
        InterpretationStatus,
        JsonArray,
        JsonObject,
        RuleInterpretation,
    )
    from fantasy_football.espn_adapter import capture_response
    from fantasy_football.indexed_weekly import _INDEXED_WEEKLY, IndexedWeeklyWindow
    from fantasy_football.live_scoring import NFLGameStatus, resolve_live_scoring_state
    from fantasy_football.monte_carlo import simulation_configuration_fingerprint
    from fantasy_football.partial_week import LockState
    from fantasy_football.snapshot_store import StoredRawResponse
    from tests.test_app_service import FixtureStore, _action_request, _precision
    from tests.test_background_runs import _wait

    snapshot, _ = observed
    source_id = snapshot.sources[0].source_id
    games = tuple(replace(game, status=NFLGameStatus.SCHEDULED, status_source_id=source_id)
                  for game in snapshot.nfl_games)
    live = resolve_live_scoring_state(
        current_scoring_period=15, scoring_weeks=(15, 16, 17), games=games,
        matchup_period_scoring_weeks=((15,), (16,), (17,)), source_ids=(source_id,),
    )
    periods = JsonObject(tuple((str(week), JsonArray((week,))) for week in (15, 16, 17)))
    membership = RuleInterpretation(
        "matchup_period_configuration", "settings.scheduleSettings.matchupPeriods",
        periods, periods, InterpretationStatus.UNDERSTOOD, source_id,
    )
    snapshot = replace(
        snapshot, nfl_games=games, live_scoring=live,
        rules=replace(
            snapshot.rules, interpretations=snapshot.rules.interpretations + (membership,),
            consolation=replace(snapshot.rules.consolation, enabled=True),
        ),
    )

    def source_evidence(*_):
        if source_state == "unverified":
            raise current_week.CurrentWeekEvidenceError("The observed roster capture disagrees.")
        lock = LockState.VERIFIED_CHANGEABLE if source_state == "unlocked" else LockState.VERIFIED_LOCKED
        return SimpleNamespace(evidence=SimpleNamespace(lineups=(SimpleNamespace(lock_state=lock),)))

    monkeypatch.setattr(current_week, "build_current_week_input", source_evidence)
    snapshot, ownership = _owned_policy(snapshot)
    fixtures = FixtureStore(snapshot)
    source = snapshot.sources[-1]
    (_, raw), = ownership.ownership_sources
    response = capture_response(
        json.loads(raw), source_id=source.source_id, request_type="player_page",
        endpoint=source.endpoint, view=source.view, parameters=source.parameters,
        retrieved_at_utc=source.retrieved_at_utc,
    )
    fixtures.loaded = replace(fixtures.loaded, raw_sources=(StoredRawResponse(response, len(raw), "gzip"),))
    class OverflowProbeService(ApplicationService):
        def run_baseline(self, *args, **kwargs):
            token = _INDEXED_WEEKLY.set(True)
            try:
                return super().run_baseline(*args, **kwargs)
            finally:
                _INDEXED_WEEKLY.reset(token)

    def unexpected_window(*args):
        pytest.fail("observed overflow entered the indexed weekly kernel")

    monkeypatch.setattr(IndexedWeeklyWindow, "start", unexpected_window)
    service = OverflowProbeService(ApplicationDependencies(fixtures))
    request = _action_request(snapshot).model_copy(update={
        "candidate_search": UnifiedCandidateConfiguration(
            requesting_team_id=1, action_families=("acquisition",),
            action_orderings=("standalone_acquisition",), acquisition_player_ids=(-300,),
            eligible_drop_player_ids=(), waiver_boundary="modeled_weekly_v1",
        ),
    })
    store = BackgroundRunStore(tmp_path / "runs.sqlite3")
    coordinator = BackgroundRunCoordinator(service, store)
    baseline = BaselineAnalysisRequest(
        snapshot=request.snapshot, simulation=request.simulation,
        precision=_precision(), outcome_model=request.outcome_model,
    )
    try:
        submitted = coordinator.submit("action_search", request)
        terminal = _wait(store, submitted.run_id)
        if source_state != "unlocked":
            assert terminal.status == "failed"
            assert terminal.error_code == "action_search_observed_overflow_unsupported"
            expected = "capture disagrees" if source_state == "unverified" else "locked or unverified player"
            assert expected in terminal.error_message
            assert not terminal.result_available
            for admit in (
                lambda: service.run_baseline(baseline),
                lambda: coordinator.submit("baseline", baseline),
                lambda: coordinator.ensure_baseline(baseline, automatic=True),
            ):
                with pytest.raises(ApplicationServiceError, match=expected) as error:
                    admit()
                assert error.value.code == "baseline_observed_overflow_unverified"
            assert store.list() == (terminal,)
            return
        assert terminal.status == "completed", terminal.error_message
        retained = store.result(submitted.run_id).result
        assert retained["provenance"]["snapshot_id"] == snapshot.snapshot_id
        assert retained["provenance"]["canonical_sha256"] == fixtures.loaded.metadata.canonical_sha256
        candidate, = retained["candidates"]
        assert candidate["evaluated_paths"] == 1
        detail = store.candidate_detail(submitted.run_id, candidate["candidate_id"])
        assert detail.actions[0].acquired_player_id == -300
        assert detail.destination_slot_id is not None
        assert detail.destination_slot_id in next(
            player.eligible_lineup_slot_ids for player in snapshot.players if player.player_id == -300
        )
        assert "source_verified_initial_bench_overflow_v1" in detail.required_assumptions
        impact = store.state_detail(submitted.run_id, candidate["completed_state_sha256"])
        assert impact.evaluated_paths == 1

        state = service.baseline_overflow_initial_state(fixtures.loaded, baseline)
        assert set(state.roster_entries) == set(snapshot.roster_entries)
        assert has_overflow_permission(state, 2)
        submitted_baseline = coordinator.ensure_baseline(baseline, automatic=True)
        assert _wait(store, submitted_baseline.run_id).status == "completed"
        forecast = shared_forecast(service, store, baseline.snapshot)
        assert forecast is not None and forecast.run.run_id == submitted_baseline.run_id
        assert forecast.result.provenance.canonical_sha256 == fixtures.loaded.metadata.canonical_sha256

        strict_config = service._simulation(baseline.simulation, loaded=fixtures.loaded)
        strict_digest = simulation_configuration_fingerprint(
            snapshot, strict_config, service._model(baseline.outcome_model),
        )
        assert strict_digest != forecast.result.provenance.simulation_config_sha256
        stale = forecast.result.model_dump(mode="json")
        stale["provenance"]["simulation_config_sha256"] = strict_digest
        with store._connection() as connection:
            connection.execute("UPDATE runs SET result_json=? WHERE run_id=?", (
                json.dumps(stale), submitted_baseline.run_id,
            ))
        assert shared_forecast(service, store, baseline.snapshot) is None
        replacement = coordinator.ensure_baseline(baseline, automatic=True)
        assert not replacement.reused
        assert _wait(store, replacement.run_id).status == "completed"
    finally:
        assert coordinator.close()


@pytest.mark.parametrize("native_policy", [False, True])
def test_unrelated_essential_add_and_week_boundary_preserve_observed_team(observed, native_policy):
    snapshot, state = observed
    with pytest.raises(TransactionStateError, match="exceeds capacity"):
        initialize_evolving_state(snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED)
    policy = _policy()
    if native_policy:
        snapshot, automatic = _owned_policy(snapshot)
        policy = replace(policy, automatic_rosters=automatic)
    result = execute_weekly_essential_transactions(snapshot, state, policy, eligible_team_ids=(1,))
    assert tuple((a.team_id, a.acquired_player_id) for a in result.acquisitions) == ((1, -300),)
    assert _team_entries(result.state, 2) == _team_entries(state, 2)
    carried = advance_cycle(result.state, snapshot, cycle_id=2, scoring_week=16)
    assert _team_entries(carried, 2) == _team_entries(state, 2)
    assert has_overflow_permission(carried, 2)


def test_corrective_drop_revokes_permission_and_reacquisition_cannot_restore_it(observed):
    snapshot, state = observed
    with pytest.raises(TransactionStateError, match="restore observed bench capacity"):
        add_player(state, snapshot, team_id=2, player_id=-300, lineup_slot_id=16)
    corrected = drop_player(state, snapshot, team_id=2, player_id=21)
    assert not has_overflow_permission(corrected, 2)
    with pytest.raises(TransactionStateError, match="not free_agent"):
        add_player(corrected, snapshot, team_id=2, player_id=21, lineup_slot_id=20)
    later = advance_cycle(corrected, snapshot, cycle_id=2, scoring_week=16)
    later = release_modeled_drops(snapshot, later, modeled_boundary=True)
    with pytest.raises(TransactionStateError, match="exceeds capacity"):
        add_player(later, snapshot, team_id=2, player_id=21, lineup_slot_id=20, phase=TransactionPhase.WAIVER)
    assert not has_overflow_permission(later, 2)
    with pytest.raises(TransactionStateError, match="duplicate modeled ownership"):
        validate_evolving_state(replace(state, roster_entries=state.roster_entries + (RosterEntry(21, 1, 20, 1),)), snapshot)


def test_effective_trade_can_leave_overflow_untouched_or_restore_capacity(observed):
    snapshot, state = observed
    swap = EffectiveTrade(15, (TradeTransfer(30, 3, 4), TradeTransfer(40, 4, 3)))
    untouched = apply_effective_trade(snapshot, state, swap)
    assert _team_entries(untouched, 2) == _team_entries(state, 2)
    assert has_overflow_permission(untouched, 2)
    incoming = EffectiveTrade(15, (TradeTransfer(30, 3, 2),))
    with pytest.raises(EffectiveTradeError, match="cannot fit the complete trade"):
        apply_effective_trade(snapshot, state, incoming)
    outgoing = EffectiveTrade(15, (TradeTransfer(21, 2, 3),))
    corrected = apply_effective_trade(snapshot, state, outgoing)
    assert not has_overflow_permission(corrected, 2)
    assert next(e.team_id for e in corrected.roster_entries if e.player_id == 21) == 3
    validate_evolving_state(corrected, snapshot)


@pytest.mark.parametrize("native_policy", [False, True])
def test_mandatory_claim_can_restore_capacity_by_dropping_from_bench(observed, native_policy):
    snapshot, state = observed
    snapshot = replace(snapshot, players=tuple(
        replace(p, acquisition_status="WAIVERS") if p.player_id == -300 else p
        for p in snapshot.players
    ))
    policy = _policy(waivers=True)
    if native_policy:
        snapshot, automatic = _owned_policy(snapshot)
        policy = replace(policy, automatic_rosters=automatic)
    state = initialize_evolving_state(
        snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED,
        _allow_observed_bench_overflow=True,
    )
    result = execute_weekly_essential_transactions(snapshot, state, policy, eligible_team_ids=(2,))
    claim, = result.acquisitions
    assert claim.team_id == 2 and claim.acquired_player_id == -300
    assert not has_overflow_permission(result.state, 2)
    assert len(_team_entries(result.state, 2)) == len(_team_entries(state, 2))
    validate_evolving_state(result.state, snapshot)


def test_partial_repair_cannot_leave_a_changed_team_over_capacity(observed):
    snapshot, _ = observed
    snapshot = replace(snapshot, roster_entries=tuple(
        replace(e, lineup_slot_id=20) if e.player_id == 20 else e
        for e in snapshot.roster_entries
    ))
    state = initialize_evolving_state(
        snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED,
        _allow_observed_bench_overflow=True,
    )
    with pytest.raises(TransactionStateError, match="exceeds capacity"):
        drop_player(state, snapshot, team_id=2, player_id=21)
    assert state.ledger == ()
    assert _team_entries(state, 2) == frozenset(
        e for e in snapshot.roster_entries if e.team_id == 2
    )
