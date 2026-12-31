from dataclasses import replace

import pytest

from fantasy_football.canonical.model import ScoringRule
from fantasy_football.evolving_state import (
    IRPolicy,
    TransactionStateError,
    initialize_evolving_state,
)
from fantasy_football.redraft_market import (
    Claim,
    MarketKind,
    MarketPolicy,
    MarketState,
    evaluate_choice,
    league_capabilities,
    resolve_market,
    score_stat_components,
)
from tests.canonical_fixtures import canonical_snapshot


def market(kind, *, missing_priority=False):
    snapshot = canonical_snapshot()
    raw = {
        MarketKind.TRADITIONAL: "WAIVERS_TRADITIONAL",
        MarketKind.FAAB: "SYNTHETIC_FAAB",
        MarketKind.FREE_AGENCY: "SYNTHETIC_FREE",
    }[kind]
    snapshot = replace(
        snapshot,
        rules=replace(
            snapshot.rules,
            acquisition=replace(
                snapshot.rules.acquisition,
                acquisition_type=raw,
                uses_budget=kind == MarketKind.FAAB,
            ),
        ),
    )
    if missing_priority:
        snapshot = replace(
            snapshot,
            teams=tuple(replace(t, waiver_priority=None) for t in snapshot.teams),
        )
    state = initialize_evolving_state(
        snapshot,
        scoring_week=15,
        ir_policy=IRPolicy.PROJECTION_BASED,
        modeled_market_order=(1, 2, 3, 4) if missing_priority else None,
    )
    policy = MarketPolicy(
        kind,
        raw,
        "explicit synthetic mode and event ordering",
        True,
        "fixed_priority" if kind == MarketKind.FAAB else None,
    )
    return snapshot, MarketState(
        state,
        policy,
        tuple((t.team_id, 10) for t in snapshot.teams)
        if kind == MarketKind.FAAB
        else (),
    )


def test_faab_competition_and_persistent_budget_and_ownership():
    snapshot, state = market(MarketKind.FAAB)
    claims = (
        Claim(1, 4, 20, None, 0, 3),
        Claim(2, 4, 20, None, 1, 7),
        Claim(3, 4, 20, None, 2, 20),
    )
    result = resolve_market(snapshot, state, claims, (4,))
    assert [d.disposition for d in result.decisions] == [
        "rejected",
        "acquired",
        "lost_competition",
    ]
    assert dict(result.state.balances)[2] == 3 and dict(state.balances)[2] == 10
    assert (
        next(r.team_id for r in result.state.roster.roster_entries if r.player_id == 4)
        == 2
    )
    assert (
        resolve_market(snapshot, result.state, (Claim(1, 4, 20, None, 0, 1),), (4,))
        .decisions[0]
        .disposition
        == "withheld"
    )


def test_free_agent_arrival_and_traditional_priority_separate():
    snapshot, state = market(MarketKind.FREE_AGENCY, missing_priority=True)
    result = resolve_market(
        snapshot, state, (Claim(2, 3, 20, None, 1), Claim(1, 3, 20, None, 0)), (3,)
    )
    assert (
        next(d.claim.team_id for d in result.decisions if d.disposition == "acquired")
        == 1
    )
    assert (
        resolve_market(snapshot, state, (Claim(1, 4, 20, None, 0),), (4,))
        .decisions[0]
        .disposition
        == "withheld"
    )
    snapshot, state = market(MarketKind.TRADITIONAL)
    result = resolve_market(
        snapshot, state, (Claim(2, 4, 20, None, 0), Claim(1, 4, 20, None, 1)), (4,)
    )
    assert result.state.roster.current_waiver_priority == (2, 3, 4, 1)
    assert (
        evaluate_choice(snapshot, state, Claim(1, 3, 20, None, 0))["weekly_delta"]
        is None
    )


def test_scoring_and_capabilities_use_exact_saved_league_identity():
    a = canonical_snapshot()
    b = replace(
        a,
        snapshot_id="other",
        league_id=78,
        rules=replace(
            a.rules,
            scoring=(ScoringRule(1, 0.1), ScoringRule(2, -1), ScoringRule(3, 1)),
        ),
    )
    stats = {"yards": 100, "turnovers": 1, "receptions": 7}
    assert score_stat_components(a, stats, {1: "yards", 2: "turnovers"}) == 2
    assert (
        score_stat_components(b, stats, {1: "yards", 2: "turnovers", 3: "receptions"})
        == 16
    )
    assert league_capabilities(b)["league_id"] == 78 and league_capabilities(b)[
        "period_lengths"
    ] == ((1, 1), (2, 2))
    with pytest.raises(ValueError, match="Missing"):
        score_stat_components(
            b,
            {"yards": 100, "turnovers": 1},
            {1: "yards", 2: "turnovers", 3: "receptions"},
        )
    _, state = market(MarketKind.TRADITIONAL)
    with pytest.raises(TransactionStateError, match="snapshot"):
        resolve_market(b, state, (Claim(1, 3, 20, None, 0),), (3,))


def test_two_team_superflex_market_and_lineup():
    from fantasy_football.canonical.model import LineupSlotRule, SlotKind
    from fantasy_football.redraft_market import nominate_manager_claim

    snapshot, original = market(MarketKind.FREE_AGENCY)
    snapshot = replace(
        snapshot,
        teams=snapshot.teams[:2],
        fantasy_matchups=snapshot.fantasy_matchups[:2],
        rules=replace(
            snapshot.rules,
            team_count=2,
            consolation=replace(
                snapshot.rules.consolation,
                enabled=False,
                participant_count=0,
                rounds=(),
            ),
            lineup_slots=snapshot.rules.lineup_slots
            + (LineupSlotRule(25, 1, SlotKind.STARTER, "Superflex"),),
        ),
        players=tuple(
            replace(p, eligible_lineup_slot_ids=p.eligible_lineup_slot_ids + (25,))
            if p.player_id == 3
            else p
            for p in snapshot.players
        ),
    )
    state = replace(
        original,
        roster=initialize_evolving_state(
            snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
        ),
    )
    choice = Claim(1, 3, 20, None, 0)
    result = resolve_market(snapshot, state, (choice,), (3,))
    assert result.decisions[0].disposition == "acquired"
    assert league_capabilities(snapshot)["team_count"] == 2
    assert any(slot[0] == 25 for slot in league_capabilities(snapshot)["slots"])
    report = nominate_manager_claim(
        snapshot,
        state,
        1,
        (choice,),
        maximum_candidates=1,
        objective="vacancy_then_weekly",
    )
    assert report["coverage_complete"] and report["selected"] is None


def test_withheld_and_window_progression():
    from fantasy_football.redraft_market import nominate_manager_claim, simulate_windows

    snapshot, state = market(MarketKind.FREE_AGENCY)
    snapshot = replace(
        snapshot,
        player_weeks=tuple(
            replace(
                next(
                    x
                    for x in snapshot.player_weeks
                    if x.player_id == 4 and x.scoring_week == r.scoring_week
                ),
                player_id=3,
            )
            if r.player_id == 3
            else r
            for r in snapshot.player_weeks
        ),
    )
    state = replace(
        state,
        roster=initialize_evolving_state(
            snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
        ),
    )
    choices = (Claim(1, 3, 20, None, 0), Claim(1, 4, 20, None, 1))
    report = nominate_manager_claim(
        snapshot,
        state,
        1,
        choices,
        maximum_candidates=2,
        objective="vacancy_then_weekly",
    )
    assert report["unresolved"] == 1 and report["selected"] is None
    rows = simulate_windows(
        snapshot,
        state,
        [(15, (3,), {1: (choices[:1], "vacancy_then_weekly")}), (16, (), {})],
    )
    assert rows[-1][1].state.roster.scoring_week == 16
    assert (
        rows[0][1].state.roster.roster_entries
        == rows[-1][1].state.roster.roster_entries
    )


def test_interleaved_free_agents():
    snapshot, state = market(MarketKind.FREE_AGENCY)
    snapshot = replace(
        snapshot,
        players=tuple(
            replace(p, acquisition_status="FREEAGENT") if p.player_id == 4 else p
            for p in snapshot.players
        ),
    )
    state = replace(
        state,
        roster=initialize_evolving_state(
            snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
        ),
    )
    claims = (
        Claim(1, 3, 20, None, 2),
        Claim(2, 4, 20, None, 1),
        Claim(3, 3, 20, None, 0),
    )
    result = resolve_market(snapshot, state, claims, (4, 3))
    assert [d.claim.sequence for d in result.decisions] == [0, 1, 2]


def test_market_season():
    from fantasy_football.redraft_market import (
        experimental_seeds,
        market_season,
        reseed_round,
    )
    from tests.test_season_simulator import _scenario, _snapshot

    snapshot = _snapshot()
    snapshot = replace(
        snapshot,
        rules=replace(
            snapshot.rules,
            acquisition=replace(snapshot.rules.acquisition, waiver_order_resets=False),
        ),
    )
    _, template = market(MarketKind.TRADITIONAL)
    state = replace(
        template,
        roster=initialize_evolving_state(
            snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
        ),
    )
    rows = market_season(
        snapshot, state, tuple((w, (), {}) for w in (15, 16, 17)), _scenario(snapshot)
    )
    from tests.test_season_simulator import _run

    reference = _run(snapshot)
    assert tuple(r[1] for r in rows) == tuple(
        w.frozen_team_weeks for w in reference.weeks
    )
    assert rows[-1][3] == reference.final_postseason_state
    assert rows[-1][0].state.roster == reference.final_evolving_state
    assert len(rows[-1][3].placements) == 4
    assert experimental_seeds((1, 2, 3, 4), {1: "A", 2: "A", 3: "B", 4: "B"}, 3) == (
        1,
        3,
        2,
    )
    assert reseed_round((1, 2, 3, 4, 5, 6), (2, 4, 5, 6)) == ((2, 6), (4, 5))


def test_simulation_uses_declared_exposure_only(monkeypatch):
    import time

    from fantasy_football.redraft_market import simulate_windows

    snapshot, state = market(MarketKind.TRADITIONAL)
    choice = Claim(3, 4, 20, None, 0)
    window = (15, (4,), {3: ((choice,), "vacancy_then_weekly")})
    expected = simulate_windows(snapshot, state, (window,))
    assert expected[0][0][3]["selected"] == choice
    with monkeypatch.context() as patch:
        patch.setattr(
            time,
            "monotonic",
            lambda: pytest.fail("clock affected deterministic nomination"),
        )
        assert simulate_windows(snapshot, state, (window,)) == expected
    duplicate = (
        15,
        (4,),
        {**window[2], 2: ((replace(choice, team_id=2),), "vacancy_then_weekly")},
    )
    with pytest.raises(ValueError, match="Duplicate claim sequence in week 15"):
        simulate_windows(snapshot, state, (duplicate,))


def precision_market(candidate):
    snapshot, original = market(MarketKind.FREE_AGENCY)
    values = {-101: 1e30, 1: 1.0, 3: candidate, 4: 3.0}
    template = snapshot.player_weeks[0]

    def projected(w):
        if w.player_id == 4 and w.scoring_week > 15:
            return candidate
        return values[w.player_id]

    snapshot = replace(
        snapshot,
        players=tuple(
            replace(p, acquisition_status="FREEAGENT") if p.player_id == 4 else p
            for p in snapshot.players
        ),
        player_weeks=tuple(
            replace(
                template,
                player_id=w.player_id,
                scoring_week=w.scoring_week,
                raw_projection=projected(w),
                effective_projection=projected(w),
            )
            if w.player_id in values
            else w
            for w in snapshot.player_weeks
        ),
    )
    state = replace(
        original,
        roster=initialize_evolving_state(
            snapshot, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
        ),
    )
    return snapshot, state


@pytest.mark.parametrize(
    "candidate,selected", [(2.0, True), (1.0, False), (0.5, False)]
)
def test_weekly_nomination_preserves_sub_ulp_gain(candidate, selected):
    from fantasy_football.redraft_market import nominate_manager_claim

    snapshot, state = precision_market(candidate)
    choice = Claim(1, 3, 20, None, 0)
    result = nominate_manager_claim(
        snapshot,
        state,
        1,
        (choice,),
        maximum_candidates=1,
        objective="vacancy_then_weekly",
    )
    assert result["reports"][0][1]["weekly_delta"] == 0.0
    assert result["selected"] == (choice if selected else None)


@pytest.mark.parametrize("objective", ["vacancy_then_weekly", "vacancy_then_future"])
def test_equal_future_values_use_exact_weekly_order(objective):
    from fantasy_football.redraft_market import nominate_manager_claim

    snapshot, state = precision_market(2.0)
    first, second = Claim(1, 3, 20, None, 0), Claim(1, 4, 20, None, 1)
    result = nominate_manager_claim(
        snapshot, state, 1, (first, second), maximum_candidates=2, objective=objective
    )
    a, b = (report for _, report in result["reports"])
    assert a["weekly_delta"] == b["weekly_delta"] == 0
    assert (
        a["future"]["exact_ordering_delta"] == b["future"]["exact_ordering_delta"] > 0
    )
    assert result["selected"] == second
