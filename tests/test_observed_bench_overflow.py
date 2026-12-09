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
