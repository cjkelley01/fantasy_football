from dataclasses import replace
import math

import pytest

from benchmarks.native_season.adapter import (
    FIXED_POLICY, UnsupportedSeason, prepare,
)
from fantasy_football.canonical.validation import supports_immutable_snapshot_reuse
from fantasy_football.monte_carlo import MonteCarloCancelled
from tests.test_season_simulator import _run, _scenario, _snapshot


def fixture(*, multiweek=False):
    snapshot = _snapshot()
    snapshot = replace(
        snapshot,
        rules=replace(snapshot.rules, acquisition=replace(
            snapshot.rules.acquisition, waiver_order_resets=False,
        )),
        fantasy_matchups=tuple(m for m in snapshot.fantasy_matchups if m.bracket_type is None),
    )
    if not multiweek:
        return snapshot
    return replace(
        snapshot,
        matchup_periods=tuple(
            replace(period, scoring_weeks=(16, 17)) if period.matchup_period_id == 2 else period
            for period in snapshot.matchup_periods if period.matchup_period_id != 3
        ),
        fantasy_matchups=tuple(match for match in snapshot.fantasy_matchups
                               if match.matchup_period_id != 3),
    )


@pytest.mark.parametrize("multiweek", [False, True])
def test_admission_and_packing(multiweek):
    snapshot = fixture(multiweek=multiweek)
    scenario = _scenario(snapshot)
    assert supports_immutable_snapshot_reuse(snapshot)
    prepared = prepare(snapshot, transaction_policy=FIXED_POLICY)
    assert prepared.weeks == (15, 16, 17)
    assert all(len(node[0]) == (2 if multiweek else 1) for node in prepared.bracket)
    assert len(prepared.pack([(81, scenario)])[0][1]) == len(prepared.score_keys)
    assert _run(snapshot, scenario, policy=FIXED_POLICY).status.value == "complete"
    with pytest.raises(ValueError, match="ordered and unique"):
        prepared.pack([(81, scenario), (81, scenario)])
    with pytest.raises(ValueError, match="duplicate"):
        prepared.pack([(81, replace(scenario, scores=scenario.scores + scenario.scores))])
    with pytest.raises(MonteCarloCancelled):
        prepared.pack([(81, scenario)], lambda: True)


def test_reject_observed_pairings_before_creating_kernel():
    with pytest.raises(UnsupportedSeason):
        prepare(_snapshot(), transaction_policy=FIXED_POLICY)


@pytest.mark.parametrize("multiweek", [False, True])
def test_native_paths_match_independent_reference(multiweek):
    module = pytest.importorskip("_fantasyos_native_season")
    snapshot = fixture(multiweek=multiweek)
    prepared = prepare(snapshot, transaction_policy=FIXED_POLICY)
    execution = prepared.bind(module)
    scenario = _scenario(snapshot)
    different = replace(scenario, scenario_id="postseason-tie", scores=tuple(
        replace(score, points=0.0) if score.scoring_week == 17 else score
        for score in scenario.scores
    ))
    paths = [(11, scenario), (89, different)]
    rows = execution.run(paths)
    assert rows == execution.run(paths[:1]) + execution.run(paths[1:])
    for (_, records, weekly, seeds, places), (_, scenario) in zip(rows, paths, strict=True):
        expected = _run(snapshot, scenario, policy=FIXED_POLICY)
        assert records == [(r.wins, r.losses, r.ties, r.points_for, r.points_against)
                           for r in expected.final_regular_standings]
        assert [prepared.team_ids[i] for i in seeds] == [
            r.team_id for r in expected.final_postseason_state.seeds
        ]
        assert [prepared.team_ids[i] for i in places] == [
            r.team_id for r in expected.final_postseason_state.placements
        ]
        for week_scores, period in zip(weekly, expected.weeks, strict=True):
            for team in period.frozen_team_weeks:
                actual = week_scores[prepared.team_ids.index(team.team_id)]
                assert math.copysign(1, actual) == math.copysign(1, team.realized_points)
                assert actual == team.realized_points



def test_native_exact_summation_and_input_contract():
    module = pytest.importorskip("_fantasyos_native_season")
    kernel = module.PreparedSeason(
        1, [(0, 0, 0, 0.0, 0.0)] * 2,
        [[[0, 1, 2], [3]], [[0, 1, 2], [3]]], [[(0, 1)], []],
        [([1], [(0, 0), (0, 1)], 0)], 4,
    )
    for scores in ((1e16, 1.0, -1e16, 0.0), (1.0, 2**-53, 2**-1074, 0.0)):
        assert kernel.run(1, [(3, scores)])[0][2][0][0] == math.fsum(scores[:3])
    with pytest.raises(ValueError, match="ordered path batch"):
        kernel.run(1, [(3, (0.0, 0.0, float("nan"), 0.0))])
    with pytest.raises(ValueError, match="overflow"):
        kernel.run(1, [(3, (1e308, 1e308, -1e308, 0.0))])



def test_cancelled_batch_is_discarded_without_retry():
    snapshot = fixture()
    prepared = prepare(snapshot, transaction_policy=FIXED_POLICY)
    calls = []

    class StubModule:
        class PreparedSeason:
            def __init__(self, *args):
                pass

            def run(self, version, paths):
                calls.append((version, paths))
                return [(paths[0][0],)]

    with pytest.raises(MonteCarloCancelled):
        prepared.bind(StubModule).run([(15, _scenario(snapshot))], lambda: bool(calls))
    assert len(calls) == 1

@pytest.mark.parametrize("all_tied", [False, True])
def test_native_byes_and_multi_round_consolation(all_tied):
    module = pytest.importorskip("_fantasyos_native_season")
    from benchmarks.native_season.adapter import _bracket
    from fantasy_football.postseason import (
        MatchupStatus, WeeklyTeamScore, apply_postseason_team_scores,
        initialize_postseason,
    )
    from tests.test_postseason import _snapshot as playoff_snapshot, _standings

    snapshot = playoff_snapshot(team_count=14, qualifier_count=6)
    initial = _standings(snapshot)
    week_indices = {week: index for index, week in enumerate(range(15, 19))}
    team_count = len(initial)
    bracket = _bracket(snapshot, week_indices, 6)
    starters = [[(index * team_count + team,) for team in range(team_count)]
                for index in week_indices.values()]
    records = [(row.wins, row.losses, row.ties, row.points_for, row.points_against)
               for row in initial]
    scores = [0.0 if all_tied else float((index * 11 + index // team_count * 9) % 29 - 14)
              for index in range(len(starters) * team_count)]
    kernel = module.PreparedSeason(1, records, starters, [()] * 4, bracket, len(scores))
    [(index, observed_records, _, seeds, places)] = kernel.run(1, [(347, scores)])
    expected = initialize_postseason(snapshot, initial)
    assert sum(row.status is MatchupStatus.BYE for row in expected.championship_matchups) == 2
    for week, offset in week_indices.items():
        active = {
            team for match in expected.championship_matchups + expected.consolation_matchups
            if week in match.scoring_weeks and match.status in (
                MatchupStatus.SCHEDULED, MatchupStatus.IN_PROGRESS,
            )
            for team in (match.home_team_id, match.away_team_id)
        }
        expected = apply_postseason_team_scores(snapshot, expected, week, tuple(
            WeeklyTeamScore(week, team, scores[offset * team_count + team - 1])
            for team in sorted(active)
        ))
    assert index == 347
    assert observed_records == records
    assert [team + 1 for team in seeds] == [row.team_id for row in expected.seeds]
    assert [team + 1 for team in places] == [row.team_id for row in expected.placements]
    assert len(places) == team_count


@pytest.mark.parametrize("records", [
    [(2, 2, 0, 10.0, 0.0), (2, 2, 0, 10.0, 0.0)],
    [(2, 2, 0, 15.0, 0.0), (1, 1, 2, 10.0, 0.0)],
])
def test_native_does_not_invent_a_seed_on_unresolved_standings(records):
    module = pytest.importorskip("_fantasyos_native_season")
    from fantasy_football.weekly_engine import ModeledStanding, rank_standings
    from tests.test_postseason import _snapshot as playoff_snapshot

    snapshot = playoff_snapshot(team_count=2, qualifier_count=2)
    expected = rank_standings(snapshot, tuple(
        ModeledStanding(team, *row) for team, row in enumerate(records, 1)
    ))
    assert not expected.has_unique_order
    kernel = module.PreparedSeason(
        1, records, [[(0,), (1,)]], [()], [([0], [(0, 0), (0, 1)], 0)], 2,
    )
    assert kernel.run(1, [(1, [0.0, 0.0])])[0][3:] == ([], [])
