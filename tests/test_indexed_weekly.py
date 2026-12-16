from dataclasses import replace

import pytest

from fantasy_football.canonical.model import (
    LineupSlotNamespace, LineupSlotRule, Player, PlayerWeek, PositionLimit,
    ProjectionClass, ProjectionSource, RosterEntry, SlotKind,
)
from fantasy_football.compact_season_state import CompactSeasonState
from fantasy_football.evolving_state import (
    IRPolicy, TransactionPhase, TransactionStateError, initialize_evolving_state,
)
from fantasy_football.indexed_weekly import (
    _INDEXED_WEEKLY, IndexedWeeklyWindow, KernelCounts,
)
from fantasy_football.lineup_optimizer import prepare_lineup_optimization
from fantasy_football.player_outcomes import ProvisionalNormalModel
from fantasy_football.season_simulator import simulate_deterministic_season
from fantasy_football.weekly_transactions import (
    WaiverBoundaryPolicy, WeeklyTransactionPolicy, execute_weekly_essential_transactions,
)
from tests.test_automatic_rosters import _owned_policy
from tests.test_season_simulator import _fourteen_team_postseason_snapshot


def _weekly_fixture():
    snapshot = _fourteen_team_postseason_snapshot()
    first = snapshot.first_simulation_week
    source = snapshot.sources[0].source_id
    acting = {13, 14}
    players = [
        replace(player, eligible_lineup_slot_ids=(0, 20)) for player in snapshot.players
    ]
    entries = list(snapshot.roster_entries)
    for team in snapshot.teams:
        pid = 200 + team.team_id
        players.append(Player(pid, f"WR {pid}", 4, (20, 23), 4, "ACTIVE", "ONTEAM", False, source))
        entries.append(RosterEntry(pid, team.team_id, 23, team.team_id))
    for team_id in sorted(acting):
        for base, position, slots in ((300, 1, (0, 20)), (400, 4, (20, 23))):
            pid = base + team_id
            players.append(Player(pid, f"Bench {pid}", position, slots, position, "ACTIVE", "ONTEAM", False, source))
            entries.append(RosterEntry(pid, team_id, 20, team_id))
    for pid, status in ((500, "WAIVERS"), (501, "FREEAGENT")):
        players.append(Player(pid, f"Candidate {pid}", 1, (0, 20), 1, "ACTIVE", status, False, source))
    records = []
    for player in players:
        pid = player.player_id
        for week in range(first, snapshot.final_simulation_week + 1):
            missing = week == first and pid in {113, 114, 313, 314}
            value = 0.0 if missing else 30.0 if pid in {313, 314} else 12.0
            records.append(PlayerWeek(
                pid, snapshot.season, week, None if missing else value,
                ProjectionClass.MISSING if missing else ProjectionClass.PRESENT, value,
                ProjectionSource.MISSING_PROJECTION_POLICY if missing else ProjectionSource.ESPN,
                source,
            ))
    snapshot, automatic = _owned_policy(replace(
        snapshot,
        players=tuple(players),
        player_weeks=tuple(records),
        roster_entries=tuple(entries),
        lineup_slot_namespace=LineupSlotNamespace((0, 20, 23)),
        rules=replace(
            snapshot.rules,
            lineup_slots=(
                LineupSlotRule(0, 1, SlotKind.STARTER, "QB"),
                LineupSlotRule(20, 2, SlotKind.BENCH, "Bench"),
                LineupSlotRule(23, 1, SlotKind.STARTER, "WR"),
            ),
            position_limits=(PositionLimit(1, 2), PositionLimit(4, 2)),
        ),
    ))
    return snapshot, WeeklyTransactionPolicy(
        WaiverBoundaryPolicy.MODELED_WEEKLY_V1, automatic_rosters=automatic,
    )


def test_indexed_weekly_decisions_share_one_parent_and_match_reference(monkeypatch):
    from fantasy_football import automatic_rosters, evolving_state, weekly_transactions

    snapshot, policy = _weekly_fixture()
    initial = initialize_evolving_state(
        snapshot, scoring_week=snapshot.first_simulation_week, ir_policy=IRPolicy.PROJECTION_BASED,
    )
    additions = []
    valuations = []
    conversions = []
    validations = []
    add = CompactSeasonState.add_player
    value = automatic_rosters._owned_projected_value
    import_state = CompactSeasonState.from_reference
    materialize = CompactSeasonState.to_reference
    validate = weekly_transactions.validate_evolving_state

    def trace_add(state, **kwargs):
        expected_attempt = None
        if isinstance(state.ledger, list):
            # Build the oracle input from the original dense branch. Bypass the
            # measurement wrapper so test-only conversions are excluded.
            before = materialize(state)
            try:
                expected_attempt = evolving_state.add_player(before, snapshot, **kwargs)
            except TransactionStateError as error:
                expected_attempt = error
        try:
            add(state, **kwargs)
        except TransactionStateError as exc:
            if expected_attempt is not None:
                assert isinstance(expected_attempt, TransactionStateError)
                assert (exc.code, str(exc)) == (expected_attempt.code, str(expected_attempt))
            additions.append((kwargs, exc.code, str(exc)))
            raise
        if expected_attempt is not None:
            assert materialize(state) == expected_attempt
        additions.append((kwargs, None, None))

    def trace_value(snapshot, owned, first_week, workspace):
        result = value(snapshot, owned, first_week, workspace)
        valuations.append((owned, first_week, result))
        return result

    def import_probe(cls, prepared, state):
        conversions.append("import")
        return import_state(prepared, state)

    def materialize_probe(state):
        conversions.append("materialize")
        return materialize(state)

    def validate_probe(state, source):
        validations.append(state)
        return validate(state, source)

    monkeypatch.setattr(CompactSeasonState, "add_player", trace_add)
    monkeypatch.setattr(automatic_rosters, "_owned_projected_value", trace_value)
    monkeypatch.setattr(CompactSeasonState, "from_reference", classmethod(import_probe))
    monkeypatch.setattr(CompactSeasonState, "to_reference", materialize_probe)
    monkeypatch.setattr(weekly_transactions, "validate_evolving_state", validate_probe)
    reference = execute_weekly_essential_transactions(snapshot, initial, policy)
    expected = tuple(additions), tuple(valuations)
    old_counts = conversions.count("import"), conversions.count("materialize"), len(validations)
    additions.clear()
    valuations.clear()
    conversions.clear()
    validations.clear()

    from fantasy_football.prepared_season import prepare_season

    workspace = prepare_lineup_optimization(snapshot)
    workspace.prepared_season = prepare_season(snapshot)
    counts = KernelCounts()
    window = IndexedWeeklyWindow(workspace.prepared_season, counts)
    parents = []
    commit = window.commit

    def trace_commit(*args):
        parents.append(window.state)
        return commit(*args)

    monkeypatch.setattr(window, "commit", trace_commit)
    actual = execute_weekly_essential_transactions(
        snapshot, initial, policy, lineup_workspace=workspace, _indexed=window,
    )
    assert actual == reference
    assert (tuple(additions), tuple(valuations)) == expected
    assert len({record.team_id for record in actual.acquisitions}) == 2
    assert {record.phase for record in actual.acquisitions} == {
        TransactionPhase.WAIVER, TransactionPhase.FREE_AGENT,
    }
    assert any(error is not None for _, error, _ in additions)
    assert valuations and any(exact for _, _, (_, exact) in valuations)
    assert len(parents) == counts.commits == 2 and all(parent is parents[0] for parent in parents)
    assert counts.candidate_deltas >= len(additions)
    assert (counts.imports, counts.materializations, counts.boundary_validations) == (1, 1, 2)
    assert (conversions.count("import"), conversions.count("materialize"), len(validations)) == (1, 1, 2)
    assert old_counts == (4, 2, 2)
    assert counts.candidate_deltas == 4


def test_indexed_kernel_full_season_and_scoring_match_reference(monkeypatch):
    from fantasy_football import season_simulator

    snapshot, policy = _weekly_fixture()
    scenario = ProvisionalNormalModel(3.0, 0.35).generate_scenario(snapshot, master_seed=161, path_index=7)
    frozen = []
    original = season_simulator._freeze_and_score

    def trace(*args, **kwargs):
        result = original(*args, **kwargs)
        frozen.append(result)
        return result

    monkeypatch.setattr(season_simulator, "_freeze_and_score", trace)
    reference = simulate_deterministic_season(
        snapshot, scenario, ir_policy=IRPolicy.PROJECTION_BASED, transaction_policy=policy,
    )
    expected = tuple(frozen)
    frozen.clear()
    workspace = prepare_lineup_optimization(snapshot)
    token = _INDEXED_WEEKLY.set(True)
    try:
        result = simulate_deterministic_season(
            snapshot, scenario, ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=policy, lineup_workspace=workspace, _native_execution=True,
        )
    finally:
        _INDEXED_WEEKLY.reset(token)
    assert result == replace(reference, weeks=())
    assert tuple(frozen) == expected
    assert workspace.execution.kernel_counts.commits == 2


def _initialize_kernel_probe(*args):
    import os
    from pathlib import Path

    from fantasy_football.monte_carlo_parallel import _initialize_worker

    _initialize_worker(*args)
    original = IndexedWeeklyWindow.commit

    def commit(self, *args):
        records = original(self, *args)
        assert _INDEXED_WEEKLY.get()
        (Path(os.environ["FANTASYOS_TEST_WEEKLY_PROBE"]) / str(os.getpid())).touch()
        return records

    IndexedWeeklyWindow.commit = commit


def test_indexed_kernel_worker_checkpoint_and_cancellation(tmp_path, monkeypatch):
    import os

    from fantasy_football import monte_carlo_parallel
    from fantasy_football.monte_carlo import run_monte_carlo_batch
    from fantasy_football.monte_carlo_execution import (
        ExecutionProfileName, SimulationExecutionProfile, execute_monte_carlo_profile,
    )
    from fantasy_football.monte_carlo_parallel import ParallelExecutionConfiguration
    from fantasy_football.monte_carlo_precision import PrecisionConfiguration, StoppingReason
    from tests.test_monte_carlo import _config
    from tests.test_monte_carlo_execution import _store

    snapshot, policy = _weekly_fixture()
    config = replace(_config(first=7, count=4), transaction_policy=policy)
    profile = SimulationExecutionProfile(
        ExecutionProfileName.CUSTOM, PrecisionConfiguration(0.95, 0.01, 2, 4, 2),
        ParallelExecutionConfiguration(2, 1),
    )
    model = ProvisionalNormalModel(3.0, 0.35)
    reference = execute_monte_carlo_profile(snapshot, config, model, profile)
    store = _store(tmp_path)
    stopped = execute_monte_carlo_profile(
        snapshot, config, model, profile,
        checkpoint_store=store, cancellation_requested=lambda: True,
    )
    assert stopped.result.stopping_reason is StoppingReason.CANCELLED
    assert stopped.result.requested_paths == 2

    token = _INDEXED_WEEKLY.set(True)
    try:
        assert run_monte_carlo_batch(snapshot, config, model) == reference.result.batch
        monkeypatch.setattr(monte_carlo_parallel, "_initialize_worker", _initialize_kernel_probe)
        probe_dir = tmp_path / "resumed"
        probe_dir.mkdir()
        monkeypatch.setenv("FANTASYOS_TEST_WEEKLY_PROBE", str(probe_dir))
        resumed = execute_monte_carlo_profile(
            snapshot, config, model, profile, checkpoint_store=store, resume=True,
        )
        assert any(path.name != str(os.getpid()) for path in probe_dir.iterdir())
        probe_dir = tmp_path / "fresh"
        probe_dir.mkdir()
        monkeypatch.setenv("FANTASYOS_TEST_WEEKLY_PROBE", str(probe_dir))
        fresh = execute_monte_carlo_profile(snapshot, config, model, profile)
        assert any(path.name != str(os.getpid()) for path in probe_dir.iterdir())
    finally:
        _INDEXED_WEEKLY.reset(token)
    assert resumed.recovered_paths == resumed.newly_executed_paths == 2
    assert resumed.result == fresh.result == reference.result


def test_indexed_boundary_error_never_retries_reference_executor(monkeypatch):
    snapshot, policy = _weekly_fixture()
    scenario = ProvisionalNormalModel(3.0, 0.35).generate_scenario(
        snapshot, master_seed=161, path_index=7,
    )
    original = IndexedWeeklyWindow.commit
    calls = []

    def fail_after_commit(window, *args):
        calls.append(original(window, *args))
        raise ValueError("fixture failure after indexed commit")

    monkeypatch.setattr(IndexedWeeklyWindow, "commit", fail_after_commit)
    token = _INDEXED_WEEKLY.set(True)
    try:
        with pytest.raises(ValueError, match="fixture failure after indexed commit"):
            simulate_deterministic_season(
                snapshot, scenario, ir_policy=IRPolicy.PROJECTION_BASED,
                transaction_policy=policy, _native_execution=True,
            )
    finally:
        _INDEXED_WEEKLY.reset(token)
    assert len(calls) == 1


def test_unsupported_authority_and_incomplete_result_keep_reference_contract(monkeypatch):
    from fantasy_football.season_simulator import DeterministicScoreScenario
    from fantasy_football.weekly_engine import RealizedPlayerScore
    from tests.test_season_simulator import _snapshot

    snapshot, automatic = _owned_policy(_snapshot())
    snapshot = replace(snapshot, teams=tuple(
        replace(team, wins=0, losses=0, ties=0, points_for=0.0, points_against=0.0)
        for team in snapshot.teams
    ))
    policy = WeeklyTransactionPolicy(
        WaiverBoundaryPolicy.MODELED_WEEKLY_V1, automatic_rosters=automatic,
    )
    scenario = DeterministicScoreScenario("ties", tuple(
        RealizedPlayerScore(row.player_id, row.season, row.scoring_week, 0.0)
        for row in snapshot.player_weeks
    ))
    expected = simulate_deterministic_season(
        snapshot, scenario, ir_policy=IRPolicy.STRICT, transaction_policy=policy,
    )
    assert expected.status.value == "incomplete"

    def unexpected(*args):
        pytest.fail("strict IR route entered experimental window")

    monkeypatch.setattr(IndexedWeeklyWindow, "start", unexpected)
    token = _INDEXED_WEEKLY.set(True)
    try:
        actual = simulate_deterministic_season(
            snapshot, scenario, ir_policy=IRPolicy.STRICT,
            transaction_policy=policy, _native_execution=True,
        )
    finally:
        _INDEXED_WEEKLY.reset(token)
    assert actual == replace(expected, weeks=())


def test_weekly_cache_keeps_reference_and_indexed_routes_separate():
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, policy = _weekly_fixture()
    initial = initialize_evolving_state(
        snapshot, scoring_week=snapshot.first_simulation_week, ir_policy=IRPolicy.PROJECTION_BASED,
    )
    execution = PreparedExecution(prepare_lineup_optimization(snapshot))
    before, ordinary, after = execution.weekly(execution.start(initial), policy, None)
    incoming = execution.start(initial)
    before_new, indexed, after_new = execution.weekly(incoming, policy, None, indexed=True)
    assert (before_new, indexed, after_new.to_reference()) == (before, ordinary, after.to_reference())
    assert execution.kernel_counts.imports == 0
    assert execution.kernel_counts.commits == 2
    assert execution.kernel_counts.materializations == 2
    assert execution.transition_misses == 2
    _, replayed, branch = execution.weekly(execution.start(initial), policy, None, indexed=True)
    assert replayed == indexed
    assert branch.ledger is not after_new.ledger
    assert execution.transition_hits == 1


def _repeated_manager_fixture(season_limit, matchup_limit=2):
    snapshot, policy = _weekly_fixture()
    first = snapshot.first_simulation_week
    records = []
    for row in snapshot.player_weeks:
        if row.scoring_week == first and row.player_id in {113, 313}:
            row = replace(row, raw_projection=12.0, effective_projection=12.0,
                          projection_class=ProjectionClass.PRESENT, effective_source=ProjectionSource.ESPN)
        if row.scoring_week == first and row.player_id in {214, 414}:
            row = replace(row, raw_projection=None, effective_projection=0.0,
                          projection_class=ProjectionClass.MISSING,
                          effective_source=ProjectionSource.MISSING_PROJECTION_POLICY)
        records.append(row)
    records.extend(replace(row, player_id=502, raw_projection=16.0, effective_projection=16.0)
                   for row in records.copy() if row.player_id == 501)
    wr = replace(next(p for p in snapshot.players if p.player_id == 214),
                 player_id=502, acquisition_status="FREEAGENT")
    snapshot, automatic = _owned_policy(replace(
        snapshot, players=snapshot.players + (wr,), player_weeks=tuple(records),
        teams=tuple(replace(team, waiver_priority=1 if team.team_id == 14 else team.team_id + 1)
                    for team in snapshot.teams),
        rules=replace(snapshot.rules, acquisition=replace(
            snapshot.rules.acquisition, season_limit=season_limit, matchup_limit=matchup_limit,
        )),
    ))
    counts = {team.team_id: 0 for team in snapshot.teams}
    initial = initialize_evolving_state(
        snapshot, scoring_week=first, ir_policy=IRPolicy.PROJECTION_BASED,
        season_acquisition_counts=counts, matchup_acquisition_counts=counts,
    )
    return snapshot, replace(policy, automatic_rosters=automatic), initial


def _window(snapshot):
    from fantasy_football.prepared_season import prepare_season

    workspace = prepare_lineup_optimization(snapshot)
    workspace.prepared_season = prepare_season(snapshot)
    return workspace, IndexedWeeklyWindow(workspace.prepared_season, KernelCounts())


@pytest.mark.parametrize(("season_limit", "matchup_limit"), [(1, 2), (2, 1), (2, 2)])
def test_same_manager_waiver_then_free_agent_matches_reference(season_limit, matchup_limit, monkeypatch):
    from fantasy_football import automatic_rosters
    from fantasy_football.evolving_state import TransactionErrorCode

    limit = min(season_limit, matchup_limit)
    snapshot, policy, initial = _repeated_manager_fixture(season_limit, matchup_limit)
    trace = []
    value = automatic_rosters._owned_projected_value
    add = CompactSeasonState.add_player

    def track_value(snapshot, owned, week, workspace):
        result = value(snapshot, owned, week, workspace)
        trace.append(("value", owned, week, result))
        return result

    def track_add(state, **kwargs):
        try:
            add(state, **kwargs)
        except TransactionStateError as error:
            trace.append((kwargs, error.code, str(error)))
            raise
        trace.append((kwargs, None, None))

    monkeypatch.setattr(automatic_rosters, "_owned_projected_value", track_value)
    monkeypatch.setattr(CompactSeasonState, "add_player", track_add)
    expected = execute_weekly_essential_transactions(snapshot, initial, policy)
    expected_trace = tuple(trace)
    trace.clear()
    workspace, window = _window(snapshot)
    result = execute_weekly_essential_transactions(
        snapshot, initial, policy, lineup_workspace=workspace, _indexed=window,
    )
    assert result == expected
    assert tuple(trace) == expected_trace
    assert [(row.team_id, row.phase, row.acquired_player_id) for row in result.acquisitions] == (
        [(14, TransactionPhase.WAIVER, 500)]
        + ([(14, TransactionPhase.FREE_AGENT, 502)] if limit == 2 else [])
    )
    assert window.counts.commits == limit
    assert result.final_waiver_priority == initial.current_waiver_priority[1:] + (14,)
    assert result.state.initial_window_waiver_priority == initial.current_waiver_priority
    assert dict(result.state.season_acquisition_counts)[14] == limit
    assert dict(result.state.matchup_acquisition_counts)[14] == limit
    if limit == 2:
        assert any(item[0] == "value" and {500, 502} <= set(item[1]) for item in trace)
        assert all(row.dropped_player_ids for row in result.acquisitions)
    else:
        label = "season" if season_limit == 1 else "matchup-period"
        assert any(
            item[1:] == (TransactionErrorCode.ACQUISITION_LIMIT,
                         f"team 14 has reached {label} acquisition limit 1")
            for item in trace
        )


def _waiver_trial(window):
    trial = window.trial()
    trial.state.drop_player(team_id=14, player_id=114, phase=TransactionPhase.WAIVER)
    trial.state.add_player(team_id=14, player_id=500, lineup_slot_id=0, phase=TransactionPhase.WAIVER)
    return trial


def test_sparse_trial_rejection_and_stale_sibling_isolation():
    snapshot, _, initial = _repeated_manager_fixture(2)
    _, window = _window(snapshot)
    window.start(initial)
    parent = window.state
    before = parent.to_reference()
    rejected = window.trial()
    rejected.state.drop_player(team_id=14, player_id=114, phase=TransactionPhase.WAIVER)
    with pytest.raises(TransactionStateError, match="not waivers"):
        rejected.state.add_player(
            team_id=14, player_id=501, lineup_slot_id=0, phase=TransactionPhase.WAIVER,
        )
    assert parent.to_reference() == before
    winner = _waiver_trial(window)
    sibling = _waiver_trial(window)
    assert parent.to_reference() == before
    with pytest.raises(ValueError, match="invalid commit ledger"):
        window.commit(rejected, 14, True)
    assert parent.to_reference() == before
    records = window.commit(winner, 14, True)
    committed = parent.to_reference()
    assert [item.action.value for item in records] == ["drop", "add", "priority_move"]
    assert committed.ledger == before.ledger + records
    with pytest.raises(ValueError, match="no longer matches"):
        window.commit(sibling, 14, True)
    assert parent.to_reference() == committed


@pytest.mark.parametrize("field", ["slot_by_player", "waiver_priority", "ledger"])
def test_commit_rolls_back_every_write_on_unexpected_failure(field):
    class FailingList(list):
        def __setitem__(self, key, value):
            super().__setitem__(key, value)
            raise RuntimeError("injected post-write failure")

        def extend(self, values):
            super().extend(values)
            raise RuntimeError("injected post-write failure")

    snapshot, _, initial = _repeated_manager_fixture(2)
    _, window = _window(snapshot)
    window.start(initial)
    parent = window.state
    setattr(parent, field, FailingList(getattr(parent, field)))
    before = parent.to_reference()
    indexes = parent.team_index_rows
    trial = _waiver_trial(window)
    assert trial.state.team_index_rows is not indexes
    with pytest.raises(RuntimeError, match="injected post-write failure"):
        window.commit(trial, 14, True)
    assert parent.to_reference() == before
    assert parent.team_index_rows is indexes
    assert window.counts.commits == 0 and not window.committed


def _assert_team_indexes(state, reference):
    from collections import Counter

    prepared = state.prepared
    for team_id in prepared.team_ids:
        entries = tuple(sorted(
            (row for row in reference.roster_entries if row.team_id == team_id),
            key=lambda row: row.player_id,
        ))
        team = prepared.team_index(team_id)
        slot_counts = Counter(row.lineup_slot_id for row in entries)
        pos_counts = Counter(
            prepared.player_positions[prepared.player_index(row.player_id)] for row in entries
        )
        assert state.team_roster(team_id) == entries
        assert state.team_index_rows[team].slots == tuple(slot_counts[slot] for slot in prepared.slot_ids)
        assert dict(state.team_index_rows[team].positions) == dict(pos_counts)


def test_team_indexes_persist_across_week_and_unchanged_cache_paths(monkeypatch):
    from fantasy_football import compact_season_state
    from fantasy_football.evolving_state import advance_cycle
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, policy, initial = _repeated_manager_fixture(2)
    workspace = prepare_lineup_optimization(snapshot)
    builds = []
    build = compact_season_state.build_team_rosters

    def count_build(*args):
        builds.append(None)
        return build(*args)

    monkeypatch.setattr(compact_season_state, "build_team_rosters", count_build)
    execution = PreparedExecution(workspace)
    execution.initial_references[IRPolicy.PROJECTION_BASED] = initial
    start = execution.start(initial, indexed=True)
    sibling = execution.start(initial, indexed=True)
    assert len(builds) == 1 and start.team_index_rows is sibling.team_index_rows
    _assert_team_indexes(start, initial)
    _, result, after = execution.weekly(start, policy, None, indexed=True)
    assert result == execute_weekly_essential_transactions(snapshot, initial, policy)
    _assert_team_indexes(after, result.state)
    _assert_team_indexes(sibling, initial)
    _, result_cached, cached = execution.weekly(sibling, policy, None, indexed=True)
    assert result_cached == result and cached.team_index_rows is after.team_index_rows
    assert cached.owner_by_player is after.owner_by_player
    assert cached.ledger is not after.ledger
    next_week = after.scoring_week + 1
    previous_indexes = after.team_index_rows
    execution.advance(after, next_week)
    advanced = advance_cycle(
        result.state, snapshot, cycle_id=after.cycle_id, scoring_week=next_week,
    )
    assert after.to_reference() == advanced
    assert after.team_index_rows is previous_indexes
    _assert_team_indexes(after, advanced)
    # The following weekly reference release boundary may replace the compact state.
    _, next_result, next_state = execution.weekly(after, policy, None, indexed=True)
    assert next_result == execute_weekly_essential_transactions(snapshot, advanced, policy)
    _assert_team_indexes(next_state, next_result.state)
    assert len(builds) == 2  # initial preparation and the changed authoritative release boundary


def test_indexed_trials_and_scoring_do_not_scan_owner_vector():
    from fantasy_football.compact_weekly_search import optimistic_coverage_possible
    from fantasy_football.indexed_weekly import indexed_lineup
    from fantasy_football.lineup_optimizer import optimize_starting_lineup

    class NoOwnerScan(list):
        def __iter__(self):
            pytest.fail("indexed team operation scanned the league owner vector")

    snapshot, _, initial = _repeated_manager_fixture(2)
    workspace, window = _window(snapshot)
    window.start(initial)
    parent = window.state
    parent.owner_by_player = NoOwnerScan(parent.owner_by_player)
    team = parent.prepared.team_index(14)
    exact = optimize_starting_lineup(snapshot, 14, initial.scoring_week, workspace=workspace)
    assert indexed_lineup(parent, workspace, 14) == exact
    from fantasy_football.prepared_execution import PreparedExecution

    assert not PreparedExecution(workspace).no_actions(parent, None)
    slots, eligible = workspace.acquisition_preparation(initial.scoring_week)
    assert optimistic_coverage_possible(
        parent.prepared, parent, team_id=14, candidate_id=500,
        baseline_filled=exact.filled_starting_slot_count,
        starting_slot_ids=slots.starters, projected_available=eligible,
    )
    illegal = window.trial()
    ordinary = next(slot for slot, _ in slots.ordinary if slot == 0)
    with pytest.raises(TransactionStateError, match="exceeds capacity"):
        illegal.state.add_player(
            team_id=14, player_id=500, lineup_slot_id=ordinary, phase=TransactionPhase.WAIVER,
        )
    trial = _waiver_trial(window)
    assert 500 in trial.valuation_input(team).ordinary_player_ids
    assert 114 not in trial.valuation_input(team).ordinary_player_ids
    assert 114 in {row.player_id for row in parent.team_roster(14)}
    window.commit(trial, 14, True)
    assert 500 in {row.player_id for row in parent.team_roster(14)}


def test_distinct_waiver_histories_keep_distinct_indexed_rosters():
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, policy = _weekly_fixture()
    initial = initialize_evolving_state(
        snapshot, scoring_week=snapshot.first_simulation_week, ir_policy=IRPolicy.PROJECTION_BASED,
    )
    altered_priority = tuple(reversed(initial.current_waiver_priority))
    alternate = replace(
        initial, current_waiver_priority=altered_priority,
        initial_window_waiver_priority=altered_priority,
    )
    execution = PreparedExecution(prepare_lineup_optimization(snapshot))
    outcomes = []
    for state in (initial, alternate):
        _, actual, indexed = execution.weekly(execution.start(state, indexed=True), policy, None, indexed=True)
        assert actual == execute_weekly_essential_transactions(snapshot, state, policy)
        _assert_team_indexes(indexed, actual.state)
        outcomes.append(actual.state.roster_entries)
    assert outcomes[0] != outcomes[1]
    assert execution.transition_misses == 2


def test_frozen_path_arrays_share_until_commit_and_keep_branch_metadata_separate():
    from fantasy_football.path_arrays import PATH_ARRAY_FIELDS, PathArray
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, _, initial = _repeated_manager_fixture(2)
    workspace, _ = _window(snapshot)
    execution = PreparedExecution(workspace)
    parent = execution.start(initial, indexed=True)
    sibling = parent.fork()
    original = parent.to_reference()
    assert all(
        isinstance(getattr(parent, field), PathArray)
        and getattr(parent, field) is getattr(sibling, field)
        for field in PATH_ARRAY_FIELDS
    )
    with pytest.raises(ValueError, match="requires an isolated"):
        sibling.drop_player(team_id=14, player_id=114, phase=TransactionPhase.WAIVER)
    assert sibling.to_reference() == original

    window = IndexedWeeklyWindow(execution.prepared, KernelCounts(), incoming=sibling, reference=initial)
    window.start(initial)
    first = _waiver_trial(window)
    stale = _waiver_trial(window)
    assert sibling.to_reference() == original
    window.commit(first, 14, True)
    assert all(getattr(parent, field) is not getattr(sibling, field) for field in PATH_ARRAY_FIELDS)
    with pytest.raises(ValueError, match="no longer matches"):
        window.commit(stale, 14, True)
    assert parent.to_reference() == original
    assert sibling.season_acquisitions != parent.season_acquisitions
    assert sibling.ledger != parent.ledger
    assert sibling.waiver_priority != parent.waiver_priority
    _assert_team_indexes(sibling, sibling.to_reference())


def test_frozen_commit_preserves_buffers_on_rollback():
    from fantasy_football.path_arrays import PATH_ARRAY_FIELDS
    from fantasy_football.prepared_execution import PreparedExecution

    class FailingLedger(list):
        def extend(self, records):
            super().extend(records)
            raise RuntimeError("injected write failure")

    snapshot, _, initial = _repeated_manager_fixture(2)
    workspace, _ = _window(snapshot)
    execution = PreparedExecution(workspace)
    state = execution.start(initial, indexed=True)
    state.ledger = FailingLedger(state.ledger)
    window = IndexedWeeklyWindow(execution.prepared, KernelCounts(), incoming=state, reference=initial)
    window.start(initial)
    previous = tuple(getattr(state, name) for name in PATH_ARRAY_FIELDS)
    with pytest.raises(RuntimeError, match="injected write failure"):
        window.commit(_waiver_trial(window), 14, True)
    assert execution.reference_state(state) == initial
    assert all(getattr(state, name) is array for name, array in zip(PATH_ARRAY_FIELDS, previous, strict=True))
    assert not window.committed


def test_indexed_key_has_exact_dense_key_equivalence_and_history_isolation():
    from fantasy_football.path_arrays import PATH_ARRAY_FIELDS, PathArray
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, policy, initial = _repeated_manager_fixture(2)
    execution = PreparedExecution(prepare_lineup_optimization(snapshot))
    state = execution.start(initial, indexed=True)
    dense = execution.start(initial)
    exact = execution._transition_key(state, policy, None, True)
    original = execution._transition_key(dense, policy, None, False)
    assert tuple(value.values if isinstance(value, PathArray) else value for value in exact[:-1]) == original[:-1]
    independently_prepared = execution.start(initial, indexed=True)
    same = execution._transition_key(independently_prepared, policy, None, True)
    assert exact == same and hash(exact) == hash(same)
    assert exact != original

    def assert_distinct(changed):
        assert execution._transition_key(changed, policy, None, True) != exact

    for field in PATH_ARRAY_FIELDS:
        changed = state.fork()
        vector = getattr(changed, field)
        setattr(changed, field, PathArray(tuple(reversed(vector.values))))
        assert_distinct(changed)

    for field in ("waiver_priority", "initial_waiver_priority", "season_acquisitions", "matchup_acquisitions"):
        changed = state.fork()
        getattr(changed, field)[0] += 1
        assert_distinct(changed)

    changed = state.fork()
    execution.advance(changed, initial.scoring_week + 1)
    changed.scoring_week, changed.cycle_id, changed.matchup_period_id = (
        state.scoring_week, state.cycle_id, state.matchup_period_id,
    )
    assert_distinct(changed)
    assert_distinct(replace(state, source=replace(initial, assumption_ids=initial.assumption_ids + ("test",))))


@pytest.mark.parametrize("fail_after", ["slot_by_player", "team_index_rows"])
def test_frozen_commit_rolls_back_after_installing_buffers(monkeypatch, fail_after):
    from fantasy_football.path_arrays import PATH_ARRAY_FIELDS
    from fantasy_football.prepared_execution import PreparedExecution

    snapshot, _, initial = _repeated_manager_fixture(2)
    workspace, _ = _window(snapshot)
    execution = PreparedExecution(workspace)
    state = execution.start(initial, indexed=True)
    window = IndexedWeeklyWindow(execution.prepared, KernelCounts(), incoming=state, reference=initial)
    window.start(initial)
    trial = _waiver_trial(window)
    previous = {name: getattr(state, name) for name in PATH_ARRAY_FIELDS}
    prior_indexes = state.team_index_rows
    prior_counters = (state.season_acquisitions.copy(), state.matchup_acquisitions.copy())
    prior_priorities = (state.waiver_priority.copy(), state.initial_waiver_priority.copy())
    prior_ledger = state.ledger.copy()
    original_setattr = CompactSeasonState.__setattr__
    failure = RuntimeError("fault after immutable buffer installation")
    observed = []

    def fail_after_install(target, name, value):
        original_setattr(target, name, value)
        if target is state and name == fail_after and not observed:
            observed.append(tuple(
                field for field, prior in previous.items() if getattr(state, field) is not prior
            ))
            assert observed[-1] == (
                ("owner_by_player", "slot_by_player")
                if fail_after == "slot_by_player" else PATH_ARRAY_FIELDS
            )
            assert state.ledger != prior_ledger
            assert (state.season_acquisitions, state.matchup_acquisitions) != prior_counters
            assert state.waiver_priority != prior_priorities[0]
            assert (state.team_index_rows is prior_indexes) is (fail_after == "slot_by_player")
            raise failure

    monkeypatch.setattr(CompactSeasonState, "__setattr__", fail_after_install)
    with pytest.raises(RuntimeError) as error:
        window.commit(trial, 14, True)
    assert error.value is failure
    assert len(observed) == 1
    assert execution.reference_state(state) == initial
    assert all(getattr(state, name) is prior for name, prior in previous.items())
    assert state.team_index_rows is prior_indexes
    assert (state.season_acquisitions, state.matchup_acquisitions) == prior_counters
    assert (state.waiver_priority, state.initial_waiver_priority) == prior_priorities
    assert state.ledger == prior_ledger
    assert not window.committed and window.counts.commits == 0


@pytest.mark.parametrize("field", ["owner_by_player", "availability_by_player"])
@pytest.mark.parametrize("operation", ["freeze_path_arrays", "fork"])
def test_mixed_immutable_player_buffers_are_rejected(field, operation):
    from fantasy_football.path_arrays import PATH_ARRAY_FIELDS, PathArray

    snapshot, _, initial = _repeated_manager_fixture(2)
    _, window = _window(snapshot)
    window.start(initial)
    state = window.state
    setattr(state, field, PathArray(tuple(getattr(state, field))))
    previous = tuple(getattr(state, name) for name in PATH_ARRAY_FIELDS)
    with pytest.raises(ValueError, match="all immutable or all mutable"):
        getattr(state, operation)()
    assert all(getattr(state, name) is prior for name, prior in zip(PATH_ARRAY_FIELDS, previous, strict=True))


def test_worker_snapshot_proof_is_validated_and_scoped_to_exact_preparation(monkeypatch):
    from contextvars import copy_context
    from threading import Event

    from fantasy_football import indexed_weekly, monte_carlo_parallel
    from fantasy_football.canonical import validation
    from fantasy_football.monte_carlo import MonteCarloCancelled
    from tests.test_monte_carlo import _config

    snapshot, policy = _weekly_fixture()
    config = replace(_config(first=7, count=4), transaction_policy=policy)
    model = ProvisionalNormalModel(3.0, 0.35)
    equal_snapshot = replace(snapshot)
    later_snapshot = replace(snapshot, sources=())
    fallback_inputs = []
    original_validate = validation._validate_snapshot
    observed_validation = []
    watched_workers = []

    def validate(source):
        original_validate(source)
        observed_validation.append(source)

    def establish(source):
        assert observed_validation[-1] is source
        watched_workers.append(source)
        return validation.supports_immutable_snapshot_reuse(source)

    def fallback(source):
        fallback_inputs.append(source)
        return validation.supports_immutable_snapshot_reuse(source)

    observed = []

    def exercise_path(source, config, model, index, *, lineup_workspace):
        assert indexed_weekly.supports_indexed_snapshot(source, lineup_workspace)
        assert indexed_weekly.supports_indexed_snapshot(source, lineup_workspace)
        assert indexed_weekly.supports_indexed_snapshot(equal_snapshot, lineup_workspace)
        # Stale source evidence and a replacement workspace cannot reuse the proof.
        indexed_weekly.supports_indexed_snapshot(later_snapshot, lineup_workspace)
        assert indexed_weekly.supports_indexed_snapshot(
            source, prepare_lineup_optimization(source),
        )
        observed.append(index)
        return index, None

    monkeypatch.setattr(validation, "_validate_snapshot", validate)
    monkeypatch.setattr(monte_carlo_parallel, "supports_immutable_snapshot_reuse", establish)
    monkeypatch.setattr(indexed_weekly, "supports_immutable_snapshot_reuse", fallback)
    monkeypatch.setattr(monte_carlo_parallel, "run_monte_carlo_path", exercise_path)
    for name in ("_WORKER_SNAPSHOT", "_WORKER_CONFIG", "_WORKER_MODEL", "_WORKER_STOP", "_WORKER_PREPARATION"):
        monkeypatch.setattr(monte_carlo_parallel, name, None)

    def run_worker():
        event = Event()
        monte_carlo_parallel._initialize_worker(snapshot, config, model, event, indexed_weekly=True)
        assert indexed_weekly._WORKER_INDEXED_PROOF.get() is None
        assert monte_carlo_parallel._run_worker_chunk((7,)) == (7,)
        assert monte_carlo_parallel._run_worker_chunk((8,)) == (8,)
        event.set()
        with pytest.raises(MonteCarloCancelled):
            monte_carlo_parallel._run_worker_chunk((9,))
        assert indexed_weekly._WORKER_INDEXED_PROOF.get() is None
        monte_carlo_parallel._initialize_worker(equal_snapshot, config, model, indexed_weekly=False)
        assert monte_carlo_parallel._WORKER_PREPARATION[1] is None

    copy_context().run(run_worker)
    assert observed == [7, 8]
    assert len(watched_workers) == 1 and watched_workers[0] is snapshot
    assert len(fallback_inputs) == 6
    for offset in (0, 3):
        assert all(left is right for left, right in zip(
            fallback_inputs[offset:offset + 3], (equal_snapshot, later_snapshot, snapshot), strict=True,
        ))


def test_worker_snapshot_proof_rejects_mutable_and_invalid_sources(monkeypatch):
    from contextvars import copy_context

    from fantasy_football import indexed_weekly, monte_carlo_parallel
    from tests.test_monte_carlo import _config

    snapshot, _ = _weekly_fixture()
    from dataclasses import fields

    class AlternateSnapshot(type(snapshot)):
        pass

    alternate = AlternateSnapshot(**{field.name: getattr(snapshot, field.name) for field in fields(snapshot)})
    mutable = replace(snapshot, players=list(snapshot.players))
    incomplete = replace(snapshot, roster_entries=(), sources=())
    model = ProvisionalNormalModel(3.0, 0.35)
    for name in ("_WORKER_SNAPSHOT", "_WORKER_CONFIG", "_WORKER_MODEL", "_WORKER_STOP", "_WORKER_PREPARATION"):
        monkeypatch.setattr(monte_carlo_parallel, name, None)

    def check_sources():
        monte_carlo_parallel._initialize_worker(alternate, _config(), model, indexed_weekly=True)
        workspace, proof = monte_carlo_parallel._WORKER_PREPARATION
        assert proof is None
        assert not indexed_weekly.supports_indexed_snapshot(alternate, workspace)
        mutable.players.append(snapshot.players[0])
        with pytest.raises(ValueError, match="immutable tuple"):
            monte_carlo_parallel._initialize_worker(mutable, _config(), model, indexed_weekly=True)
        assert monte_carlo_parallel._WORKER_PREPARATION is None
        with pytest.raises(ValueError):
            monte_carlo_parallel._initialize_worker(incomplete, _config(), model, indexed_weekly=True)
        assert monte_carlo_parallel._WORKER_PREPARATION is None

    copy_context().run(check_sources)
