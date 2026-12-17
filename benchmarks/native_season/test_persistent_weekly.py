from dataclasses import replace

import pytest

from benchmarks.native_season.persistent_weekly import UnsupportedWeeklySeason, WeeklyExecution
from fantasy_football.canonical.model import MatchupPhase, ProjectionClass, ProjectionSource
from fantasy_football.monte_carlo import MonteCarloCancelled
from fantasy_football.player_outcomes import ProvisionalNormalModel
from fantasy_football.season_simulator import simulate_deterministic_season
from tests.test_automatic_rosters import _owned_policy
from tests.test_indexed_weekly import _weekly_fixture
from tests.test_monte_carlo import _config
from tests.test_season_simulator import _fourteen_team_postseason_snapshot, _snapshot


def workload(name):
    snapshot, policy = _weekly_fixture()
    if name == "high-reuse":
        return snapshot, policy
    if name == "ordinary":
        snapshot, automatic = _owned_policy(_fourteen_team_postseason_snapshot())
        return snapshot, replace(policy, automatic_rosters=automatic)
    snapshot = _snapshot()
    qb = next(p for p in snapshot.players if p.player_id == 4)
    players = snapshot.players + tuple(
        replace(qb, player_id=pid, display_name=f"Synthetic QB {pid}", acquisition_status=status)
        for pid, status in ((500, "WAIVERS"), (501, "FREEAGENT"))
    )
    records = tuple(
        replace(row, raw_projection=None, effective_projection=0.0,
                projection_class=ProjectionClass.MISSING,
                effective_source=ProjectionSource.MISSING_PROJECTION_POLICY)
        if row.player_id in {2, 3, 4} and row.scoring_week == 16 else row
        for row in snapshot.player_weeks
    ) + tuple(
        replace(row, player_id=pid)
        for pid in (500, 501) for row in snapshot.player_weeks if row.player_id == 4
    )
    teams = tuple(
        replace(team, wins=6, losses=7, points_for=1200.0 + team.team_id / 10)
        if team.team_id in {2, 3, 4} else team
        for team in snapshot.teams
    )
    postseason_periods = {p.matchup_period_id for p in snapshot.matchup_periods
                          if p.phase is MatchupPhase.POSTSEASON}
    snapshot, automatic = _owned_policy(replace(
        snapshot, players=players, player_weeks=records, teams=teams,
        fantasy_matchups=tuple(m for m in snapshot.fantasy_matchups
                              if m.matchup_period_id not in postseason_periods),
    ))
    return snapshot, replace(policy, automatic_rosters=automatic)


@pytest.mark.parametrize("name", ("ordinary", "high-reuse", "divergent"))
def test_persistent_full_reference_result_and_resumed_cache(name):
    module = pytest.importorskip("_fantasyos_native_season")
    snapshot, policy = workload(name)
    config = replace(_config(11, 12), transaction_policy=policy)
    model = ProvisionalNormalModel(3.0, 0.35)
    paths = tuple((i, model.generate_scenario(snapshot, master_seed=config.master_seed, path_index=i))
                  for i in config.path_indices)
    expected = tuple(simulate_deterministic_season(
        snapshot, scenario, ir_policy=config.ir_policy, transaction_policy=policy,
    ) for _, scenario in paths)
    executor = WeeklyExecution(snapshot, config, module)
    assert executor.run(paths, retain_trace=True) == expected
    first_misses = executor.execution.transition_misses
    assert first_misses > 0
    assert executor.run(paths[:4], retain_trace=True) + executor.run(paths[4:], retain_trace=True) == expected
    assert executor.execution.transition_misses == first_misses
    assert executor.execution.transition_hits > 0
    if name == "divergent":
        assert len({r.final_evolving_state.roster_entries for r in expected}) > 1
    if name != "ordinary":
        assert executor.metrics["changed_cells"] > 0


def test_weekly_rejects_unsupported_policy_before_loading_extension():
    snapshot, _ = workload("ordinary")
    with pytest.raises(UnsupportedWeeklySeason, match="unsupported transaction"):
        WeeklyExecution(snapshot, _config(), None)


def test_weekly_cancel_during_transaction_handoff_discards_batch(monkeypatch):
    module = pytest.importorskip("_fantasyos_native_season")
    snapshot, policy = workload("high-reuse")
    config = replace(_config(11, 1), transaction_policy=policy)
    scenario = ProvisionalNormalModel(3.0, 0.35).generate_scenario(
        snapshot, master_seed=config.master_seed, path_index=11,
    )
    executor = WeeklyExecution(snapshot, config, module)
    original = executor.execution.weekly
    ran = []

    def weekly(*args, **kwargs):
        ran.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(executor.execution, "weekly", weekly)
    with pytest.raises(MonteCarloCancelled):
        executor.run([(11, scenario)], stop_requested=lambda: bool(ran))
    assert len(ran) == 1
    expected = simulate_deterministic_season(snapshot, scenario, ir_policy=config.ir_policy,
                                             transaction_policy=policy)
    assert executor.run([(11, scenario)], retain_trace=True) == (expected,)



@pytest.mark.parametrize("name", ("ordinary", "high-reuse", "divergent"))
def test_persistent_service_crossover(name, tmp_path, monkeypatch):
    pytest.importorskip("_fantasyos_native_season")
    from benchmarks.native_season.test_service_comparison import compare

    snapshot, policy = workload(name)
    print(f"persistent fixture {name}", flush=True)
    compare(tmp_path, monkeypatch, snapshot, policy, "persistent")



def test_unresolved_seeding_stops_before_any_transaction():
    module = pytest.importorskip("_fantasyos_native_season")
    snapshot, policy = workload("high-reuse")
    snapshot = replace(snapshot, teams=tuple(
        replace(team, wins=1, losses=1, ties=0, points_for=10.0) for team in snapshot.teams
    ))
    config = replace(_config(11, 1), transaction_policy=policy, require_complete=False)
    scenario = ProvisionalNormalModel(3.0, 0.35).generate_scenario(
        snapshot, master_seed=config.master_seed, path_index=11,
    )
    executor = WeeklyExecution(snapshot, config, module)
    expected = simulate_deterministic_season(snapshot, scenario, ir_policy=config.ir_policy,
                                             transaction_policy=policy)
    assert expected.unresolved_capabilities == ("postseason_seeding_unresolved",)
    assert executor.run([(11, scenario)], retain_trace=True) == (expected,)
    assert executor.execution.transition_misses == 0
    assert executor.execution.transition_hits == 0
