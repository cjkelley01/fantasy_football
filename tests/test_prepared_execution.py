"""Differential gates for native internals; readable execution stays available."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import replace
from decimal import (
    ROUND_DOWN,
    ROUND_HALF_EVEN,
    ROUND_UP,
    Decimal,
    Inexact,
    localcontext,
)

import pytest

from fantasy_football.canonical.model import (
    LineupSlotNamespace,
    LineupSlotRule,
    Player,
    PlayerWeek,
    ProjectionClass,
    ProjectionSource,
    RosterEntry,
    SlotKind,
)
from fantasy_football.evolving_state import IRPolicy
from fantasy_football.lineup_optimizer import (
    _Candidate,
    _native_unlimited_assignment,
    _reference_assignment,
    prepare_lineup_optimization,
)
from fantasy_football.monte_carlo import (
    MonteCarloError,
    _scenario_digest,
    run_monte_carlo_path,
)
from fantasy_football.player_outcomes import (
    PlayerOutcomeError,
    PreparedNormalOutcomes,
    ProvisionalNormalModel,
    reuse_matched_normal_scenarios,
    share_normal_preparation,
)
from fantasy_football.season_simulator import (
    DeterministicScoreScenario,
    simulate_deterministic_season,
)
from fantasy_football.weekly_engine import RealizedPlayerScore
from fantasy_football.weekly_transactions import (
    WaiverBoundaryPolicy,
    WeeklyTransactionPolicy,
)
from tests.test_automatic_rosters import _owned_policy
from tests.test_monte_carlo import _config
from tests.test_season_simulator import (
    _fourteen_team_postseason_snapshot,
    _postseason_shared_player_fixture,
    _snapshot,
)


def test_prepared_draws_match_original_serialization_for_signed_zero_missing_and_custom_versions():
    snapshot = _snapshot()
    snapshot = replace(
        snapshot,
        player_weeks=tuple(
            replace(
                row,
                raw_projection=None,
                effective_projection=0.0,
                projection_class=ProjectionClass.MISSING,
                effective_source=ProjectionSource.MISSING_PROJECTION_POLICY,
            )
            if row.player_id == 1 and row.scoring_week == 15
            else replace(
                row,
                raw_projection=-7.0,
                effective_projection=-7.0,
                projection_class=ProjectionClass.PRESENT,
            )
            if row.player_id == 2 and row.scoring_week == 15
            else row
            for row in snapshot.player_weeks
        ),
    )
    for version in ("provisional-independent-normal-v1", 'custom:"\\\u03bb'):
        model = ProvisionalNormalModel(3.0, 0.35, version)
        for seed in (-123, 8128):
            prepared = PreparedNormalOutcomes(snapshot, model, seed)
            for path in (0, 1, 99):
                assert prepared.generate_scenario(path) == model.generate_scenario(
                    snapshot, master_seed=seed, path_index=path
                )
                scenario = prepared.last_scenario
                assert _scenario_digest(scenario, prepared) == _scenario_digest(
                    scenario
                )


def test_prepared_digest_matches_exact_json_and_rejects_unrelated_scenario_identity():
    snapshot = _snapshot()
    for magnitude in (0.0, -0.0, 1e-300, -1e100):
        fixture = replace(
            snapshot,
            player_weeks=tuple(
                replace(row, effective_projection=magnitude)
                for row in snapshot.player_weeks
            ),
        )
        model = ProvisionalNormalModel(1e-320, 0.0, 'custom:"\\\u03bb')
        prepared = PreparedNormalOutcomes(fixture, model, -999999999999999999999)
        scenario = prepared.generate_scenario(999999999999999999999)
        payload = tuple(
            (s.player_id, s.season, s.scoring_week, s.points) for s in scenario.scores
        )
        expected = hashlib.sha256(
            json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode(
                "utf-8"
            )
        ).hexdigest()
        assert _scenario_digest(scenario, prepared) == expected
        # Equal copies, reordered rows, integers, nonfinite values and altered
        # coordinates must use the general encoder, never stale row fragments.
        for other in (
            replace(scenario),
            replace(scenario, scores=scenario.scores[::-1]),
            replace(scenario, scores=(RealizedPlayerScore(-123, 2000, 1, -0.0),)),
            replace(scenario, scores=(RealizedPlayerScore(1, 2000, 1, 7),)),
            replace(scenario, scores=(RealizedPlayerScore(1, 2000, 1, float("inf")),)),
        ):
            assert prepared.scenario_digest(other) is None
            assert _scenario_digest(other, prepared) == _scenario_digest(other)
        prepared.generate_scenario(0)
        assert prepared.scenario_digest(scenario) is None


def test_matched_scenarios_bind_source_model_seed_and_path_and_clear_on_error():
    snapshot = _snapshot()
    model = ProvisionalNormalModel(3.0, 0.35)
    matched = PreparedNormalOutcomes(snapshot, model, 19, prepare_index=True)
    with pytest.raises(RuntimeError, match="end scope"):
        with (
            share_normal_preparation(snapshot, model),
            reuse_matched_normal_scenarios(
                snapshot, model, seed=19, first_path=7, path_count=2,
            ),
        ):
            baseline = matched.generate_scenario(7)
            assert matched._score_index_for(snapshot, baseline) is not None
            alternative = PreparedNormalOutcomes(snapshot, model, 19, prepare_index=True)
            assert alternative.generate_scenario(7) is baseline
            assert alternative._score_index_for(snapshot, baseline) is None
            assert _scenario_digest(baseline, alternative) == _scenario_digest(baseline)
            for source, outcome_model, seed, index in (
                (replace(snapshot), model, 19, 7),
                (snapshot, replace(model), 19, 7),
                (snapshot, replace(model, base_stddev=5.0), 19, 7),
                (snapshot, model, 20, 7),
                (snapshot, model, 19, 9),
            ):
                workspace = PreparedNormalOutcomes(source, outcome_model, seed)
                generated = workspace.generate_scenario(index)
                assert generated is not baseline
                assert workspace.generate_scenario(index) is not generated
                assert generated == outcome_model.generate_scenario(
                    source, master_seed=seed, path_index=index
                )
            second = alternative.generate_scenario(8)
            assert second.scenario_id != baseline.scenario_id
            assert _scenario_digest(second) != _scenario_digest(baseline)
            assert matched.generate_scenario(8) is second
            with pytest.raises(PlayerOutcomeError, match="nonnegative integer"):
                matched.generate_scenario(True)
            raise RuntimeError("end scope")
    assert matched.generate_scenario(7) is not baseline


@pytest.mark.parametrize("limited_by", ["paths", "rows"])
def test_matched_scenario_reuse_respects_memory_bounds(monkeypatch, limited_by):
    from fantasy_football import player_outcomes

    snapshot = _snapshot()
    model = ProvisionalNormalModel(3.0, 0.35)
    budget = "_MAX_MATCHED_PATHS" if limited_by == "paths" else "_MAX_MATCHED_SCORE_ROWS"
    monkeypatch.setattr(player_outcomes, budget, 1)
    with (
        share_normal_preparation(snapshot, model),
        reuse_matched_normal_scenarios(
            snapshot, model, seed=19, first_path=7, path_count=2,
        ),
    ):
        left = PreparedNormalOutcomes(snapshot, model, 19).generate_scenario(7)
        right = PreparedNormalOutcomes(snapshot, model, 19).generate_scenario(7)
        assert left == right and left is not right


def test_prepared_score_index_matches_reference_and_binds_the_exact_draw(monkeypatch):
    from fantasy_football import season_simulator

    snapshot, automatic = _active_fixture()
    model = ProvisionalNormalModel(3.0, 0.35)
    config = replace(
        _config(first=7, count=2, complete=False),
        transaction_policy=WeeklyTransactionPolicy(
            WaiverBoundaryPolicy.MODELED_WEEKLY_V1, automatic_rosters=automatic
        ),
    )
    workspace = prepare_lineup_optimization(snapshot)
    ordinary = season_simulator._validate_scenario
    validated = []

    def record(source, scenario):
        validated.append(scenario)
        return ordinary(source, scenario)

    monkeypatch.setattr(season_simulator, "_validate_scenario", record)
    optimized = run_monte_carlo_path(snapshot, config, model, 7, lineup_workspace=workspace)
    outcomes = workspace.outcomes
    scenario = outcomes.last_scenario
    index = outcomes._score_index_for(snapshot, scenario)
    assert validated == []
    assert index == ordinary(snapshot, scenario)
    assert tuple(index.values()) == scenario.scores
    assert _scenario_digest(scenario, outcomes) == _scenario_digest(scenario)
    assert outcomes._score_index_for(replace(snapshot), scenario) is None
    assert outcomes._score_index_for(snapshot, replace(scenario)) is None
    with pytest.raises(TypeError):
        index[(1, 1)] = scenario.scores[0]

    # Public deterministic execution always validates even if handed the
    # generator's original scenario and workspace.
    simulate_deterministic_season(
        snapshot, scenario, ir_policy=config.ir_policy,
        transaction_policy=config.transaction_policy, lineup_workspace=workspace,
    )
    assert validated == [scenario]
    with monkeypatch.context() as reference:
        reference.setattr(PreparedNormalOutcomes, "_score_index_for", lambda *_: None)
        expected = run_monte_carlo_path(
            snapshot, config, model, 7, lineup_workspace=prepare_lineup_optimization(snapshot)
        )
        assert expected == optimized
    assert len(validated) == 2
    run_monte_carlo_path(snapshot, config, replace(model), 8, lineup_workspace=workspace)
    assert workspace.outcomes is not outcomes
    assert workspace.outcomes._score_index_for(snapshot, scenario) is None


@pytest.mark.parametrize(
    ("defect", "error"),
    [("duplicate", "duplicate realized score"), ("nonfinite", "score must be finite"),
     ("unknown", "references unknown player"), ("type", "invalid realized score record")],
)
def test_prepared_score_index_does_not_authorize_modified_scenarios(defect, error):
    from fantasy_football.season_simulator import SeasonSimulationError

    snapshot = _snapshot()
    workspace = PreparedNormalOutcomes(
        snapshot, ProvisionalNormalModel(3.0, 0.35), 19, prepare_index=True
    )
    scenario = workspace.generate_scenario(7)
    assert workspace._score_index_for(snapshot, scenario) is not None
    first = scenario.scores[0]
    extra = {
        "duplicate": first,
        "nonfinite": replace(first, points=float("nan")),
        "unknown": replace(first, player_id=-987654321),
        "type": object(),
    }[defect]
    modified = replace(scenario, scores=(extra,) + scenario.scores)
    with pytest.raises(SeasonSimulationError, match=error):
        simulate_deterministic_season(
            snapshot, modified, ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=WeeklyTransactionPolicy(WaiverBoundaryPolicy.MODELED_WEEKLY_V1),
            _normal_outcomes=workspace,
        )
    with pytest.raises(SeasonSimulationError, match="transaction_policy must be"):
        simulate_deterministic_season(
            snapshot, modified, ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=None, _normal_outcomes=workspace,
        )


def test_duplicate_prepared_coordinates_cannot_supply_a_score_index(monkeypatch):
    from fantasy_football.season_simulator import SeasonSimulationError, _validate_scenario

    snapshot = _snapshot()
    original = PreparedNormalOutcomes._prepare_tables

    def duplicate(source, model):
        records, prefixes = original(source, model)
        return records + records[:1], prefixes + prefixes[:1]

    monkeypatch.setattr(PreparedNormalOutcomes, "_prepare_tables", staticmethod(duplicate))
    workspace = PreparedNormalOutcomes(
        snapshot, ProvisionalNormalModel(3.0, 0.35), 19, prepare_index=True
    )
    scenario = workspace.generate_scenario(7)
    assert workspace._score_index_for(snapshot, scenario) is None
    with pytest.raises(SeasonSimulationError, match="duplicate realized score"):
        _validate_scenario(snapshot, scenario)


def test_encoded_assignment_matches_reference_order_vacancies_and_decimal_contexts():
    randomizer = random.Random(161042)
    for size in (0, 1, 2, 3, 4, 7, 8, 9, 16):
        ids = randomizer.sample(range(-100, 100), size)
        slots = 5
        candidates = [
            _Candidate(
                pid,
                value,
                Decimal.from_float(value),
                tuple(slot for slot in range(slots) if randomizer.randrange(2)),
            )
            for pid, value in zip(
                ids,
                (randomizer.choice((0.0, 0.1, 1.0, 1e30)) for _ in ids),
                strict=True,
            )
        ]
        for precision, rounding in (
            (1, ROUND_DOWN),
            (3, ROUND_UP),
            (28, ROUND_HALF_EVEN),
        ):
            with localcontext() as context:
                context.prec, context.rounding = precision, rounding
                context.clear_flags()
                expected = _reference_assignment(
                    candidates, tuple(range(slots)), frozenset(), None
                )
                expected_flags = dict(context.flags)
                context.clear_flags()
                actual = _native_unlimited_assignment(candidates, slots)
                assert actual == expected
                assert dict(context.flags) == expected_flags


def test_native_lineup_kernel_matches_readable_oracle_including_decimal_ties():
    randomizer = random.Random(161)
    for _ in range(40):
        count = randomizer.randint(1, 5)
        candidates = []
        for pid in range(-3, randomizer.randint(1, 7)):
            points = randomizer.choice((0.1, 1.0, 1.0, 7.0, 1e30))
            slots = tuple(
                slot for slot in range(count) if randomizer.choice((True, False))
            )
            candidates.append(
                _Candidate(pid, points, Decimal.from_float(points), slots)
            )
        expected = _reference_assignment(
            candidates, tuple(range(count)), frozenset(), None
        )
        assert _native_unlimited_assignment(candidates, count) == expected
    # A blocked placement must not perform Decimal arithmetic that the
    # reference skipped (and unexpectedly trip the caller's decimal trap).
    with localcontext() as context:
        context.prec = 3
        context.traps[Inexact] = True
        candidates = [
            _Candidate(1, 1000.0, Decimal(1000), (0,)),
            _Candidate(2, 1.0, Decimal(1), (0,)),
        ]
        assert _native_unlimited_assignment(candidates, 1) == _reference_assignment(
            candidates, (0,), frozenset(), None
        )


def test_projection_profile_reuse_invalidates_changed_projections_across_decimal_contexts(
    monkeypatch,
):
    import fantasy_football.lineup_optimizer as module

    snapshot = _fourteen_team_postseason_snapshot()
    snapshot = replace(
        snapshot,
        player_weeks=tuple(
            replace(row, raw_projection=10.1, effective_projection=10.1)
            if row.player_id == 111 and row.scoring_week == 17
            else row
            for row in snapshot.player_weeks
        ),
    )
    workspace = prepare_lineup_optimization(snapshot)
    original = module._native_unlimited_assignment
    calls = []

    def solve(*args):
        calls.append(1)
        return original(*args)

    monkeypatch.setattr(module, "_native_unlimited_assignment", solve)
    ids = tuple(player.player_id for player in snapshot.players)
    with localcontext() as context:
        context.clear_flags()
        first = module.optimize_candidate_lineup(snapshot, 15, ids, workspace=workspace)
        second = module.optimize_candidate_lineup(
            snapshot, 16, ids, workspace=workspace
        )
        assert first == second and len(calls) == 1
        changed = module.optimize_candidate_lineup(
            snapshot, 17, ids, workspace=workspace
        )
        assert changed.assignments[0].player_id == 111
        assert len(calls) == 2
        context.prec = 1
        reused = module.optimize_candidate_lineup(snapshot, 18, ids, workspace=workspace)
        assert reused == first and len(calls) == 2
        fresh = module.optimize_candidate_lineup(
            snapshot, 18, ids, workspace=prepare_lineup_optimization(snapshot)
        )
        assert fresh == reused and len(calls) == 3
        assert not any(context.flags.values())


def _active_fixture():
    snapshot, _ = _postseason_shared_player_fixture(consolation_enabled=True)
    source = snapshot.sources[0].source_id
    players = tuple(
        Player(
            pid,
            f"IR fixture {pid}",
            1,
            (0, 20, 21),
            1,
            "ACTIVE" if pid == 500 else "OUT",
            "ONTEAM",
            False,
            source,
        )
        for pid in (500, 501)
    )
    records = tuple(
        PlayerWeek(
            pid,
            snapshot.season,
            week,
            value,
            ProjectionClass.EXPLICIT_ZERO if value == 0 else ProjectionClass.PRESENT,
            value,
            ProjectionSource.ESPN,
            source,
        )
        for pid in (500, 501)
        for week in range(
            snapshot.first_simulation_week, snapshot.final_simulation_week + 1
        )
        for value in (
            0.0
            if pid == 501 and week == snapshot.first_simulation_week
            else 20.0
            if pid == 500
            else 30.0,
        )
    )
    snapshot = replace(
        snapshot,
        players=snapshot.players + players,
        player_weeks=snapshot.player_weeks + records,
        roster_entries=snapshot.roster_entries
        + (RosterEntry(500, 1, 21, 1), RosterEntry(501, 1, 20, 1)),
        lineup_slot_namespace=LineupSlotNamespace(
            tuple(
                sorted(set(snapshot.lineup_slot_namespace.observed_slot_ids) | {20, 21})
            )
        ),
        rules=replace(
            snapshot.rules,
            lineup_slots=tuple(
                rule
                for rule in snapshot.rules.lineup_slots
                if rule.slot_id not in {20, 21}
            )
            + (
                LineupSlotRule(20, 1, SlotKind.BENCH, "Bench"),
                LineupSlotRule(21, 1, SlotKind.RESERVE, "IR"),
            ),
            position_limits=tuple(
                replace(limit, maximum=3) if limit.position_id == 1 else limit
                for limit in snapshot.rules.position_limits
            ),
        ),
    )
    return _owned_policy(snapshot)


@pytest.mark.parametrize("active", [False, True])
def test_native_shared_coordinator_matches_full_reference_and_frozen_scores(
    monkeypatch, active
):
    import fantasy_football.season_simulator as module

    snapshot, automatic = (
        _active_fixture()
        if active
        else _owned_policy(_fourteen_team_postseason_snapshot())
    )
    policy = WeeklyTransactionPolicy(
        WaiverBoundaryPolicy.MODELED_WEEKLY_V1, automatic_rosters=automatic
    )
    model = ProvisionalNormalModel(3.0, 0.35)
    workspace = prepare_lineup_optimization(snapshot)
    original = module._freeze_and_score
    captured = []

    def freeze(*args, **kwargs):
        result = original(*args, **kwargs)
        captured.append(result)
        return result

    monkeypatch.setattr(module, "_freeze_and_score", freeze)
    for index in (0, 1, 2):
        scenario = model.generate_scenario(snapshot, master_seed=161, path_index=index)
        captured.clear()
        reference = simulate_deterministic_season(
            snapshot,
            scenario,
            ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=policy,
        )
        reference_scores = tuple(captured)
        captured.clear()
        actual = simulate_deterministic_season(
            snapshot,
            scenario,
            ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=policy,
            lineup_workspace=workspace,
            _native_execution=True,
        )
        assert actual == replace(reference, weeks=())
        assert tuple(captured) == reference_scores
    if active:
        actions = {row.action.value for row in actual.final_evolving_state.ledger}
        assert {
            "add",
            "ir_activate",
            "ir_place",
            "drop",
            "availability_release",
        } <= actions
    else:
        assert workspace.execution.no_action_weeks > 0


def test_persistent_ir_season_and_mode_isolated_weekly_cache(monkeypatch):
    from fantasy_football import automatic_rosters, season_simulator
    from fantasy_football.prepared_execution import PreparedExecution, _PERSISTENT_IR

    snapshot, automatic = _active_fixture()
    policy = WeeklyTransactionPolicy(
        WaiverBoundaryPolicy.MODELED_WEEKLY_V1, automatic_rosters=automatic,
    )
    scenario = ProvisionalNormalModel(3.0, 0.35).generate_scenario(
        snapshot, master_seed=161, path_index=0,
    )
    workspace = prepare_lineup_optimization(snapshot)
    captures = []
    used = []
    freeze = season_simulator._freeze_and_score
    verify = automatic_rosters._verified_persistent_ir_state

    def capture(*args, **kwargs):
        result = freeze(*args, **kwargs)
        captures.append(result)
        return result

    def verify_and_count(*args):
        result = verify(*args)
        used.append(result)
        return result

    monkeypatch.setattr(season_simulator, "_freeze_and_score", capture)
    monkeypatch.setattr(automatic_rosters, "_verified_persistent_ir_state", verify_and_count)

    def season(native, **kwargs):
        result = simulate_deterministic_season(
            snapshot, scenario, ir_policy=IRPolicy.PROJECTION_BASED,
            transaction_policy=policy, lineup_workspace=workspace,
            _native_execution=native, **kwargs,
        )
        frozen = tuple(captures)
        captures.clear()
        return result, frozen

    reference, reference_frozen = season(False)
    default_result, default_frozen = season(True)
    assert not used
    assert default_result == replace(reference, weeks=())
    assert default_frozen == reference_frozen

    execution: PreparedExecution = workspace.execution
    misses = execution.transition_misses
    token = _PERSISTENT_IR.set(True)
    try:
        assert season(True) == (default_result, default_frozen)
        assert used
        assert execution.transition_misses > misses
        keys = tuple(execution.transitions)
        assert any(key[-1] for key in keys) and any(not key[-1] for key in keys)
        hits = execution.transition_hits
        assert season(True) == (default_result, default_frozen)
        assert execution.transition_hits > hits
        used.clear()

        # External initial-state input and public detailed traces keep the
        # existing route even while the internal prototype flag is enabled.
        hypothetical = execution.initial_references[IRPolicy.PROJECTION_BASED]
        assert season(True, initial_evolving_state=hypothetical) == (default_result, default_frozen)
        assert season(True, _retain_native_trace=True) == (reference, reference_frozen)
        assert not used
    finally:
        _PERSISTENT_IR.reset(token)


def test_native_incomplete_seeding_retains_reference_state_and_status():
    snapshot = _snapshot()
    snapshot = replace(
        snapshot,
        teams=tuple(
            replace(team, wins=0, losses=0, ties=0, points_for=0.0, points_against=0.0)
            for team in snapshot.teams
        ),
    )
    scenario = DeterministicScoreScenario(
        "ties",
        tuple(
            RealizedPlayerScore(row.player_id, row.season, row.scoring_week, 0.0)
            for row in snapshot.player_weeks
        ),
    )
    policy = WeeklyTransactionPolicy(WaiverBoundaryPolicy.MODELED_WEEKLY_V1)
    reference = simulate_deterministic_season(
        snapshot,
        scenario,
        ir_policy=IRPolicy.PROJECTION_BASED,
        transaction_policy=policy,
    )
    native = simulate_deterministic_season(
        snapshot,
        scenario,
        ir_policy=IRPolicy.PROJECTION_BASED,
        transaction_policy=policy,
        _native_execution=True,
    )
    assert reference.unresolved_capabilities
    assert native == replace(reference, weeks=())


@pytest.mark.parametrize("fault", ["boundary", "incomplete", "source"])
def test_full_lineup_shortcut_does_not_bypass_policy_or_source_validation(fault):
    from fantasy_football.automatic_rosters import AutomaticRosterPolicy

    snapshot = _snapshot()
    policy = (
        WeeklyTransactionPolicy("invalid")
        if fault == "boundary"
        else WeeklyTransactionPolicy(reject_incomplete_valuations=False)
        if fault == "incomplete"
        else WeeklyTransactionPolicy(
            automatic_rosters=AutomaticRosterPolicy("different-snapshot")
        )
    )
    with pytest.raises(
        MonteCarloError,
        match="unsupported waiver boundary|incomplete roster valuations|different snapshot",
    ):
        run_monte_carlo_path(
            snapshot,
            replace(_config(count=1), transaction_policy=policy),
            ProvisionalNormalModel(3.0, 0.35),
            0,
        )
