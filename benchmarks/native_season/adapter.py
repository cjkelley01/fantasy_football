"""Offline adapter for the experimental fixed-roster native season kernel."""

from dataclasses import dataclass
from typing import Any

from fantasy_football.canonical.model import LeagueSnapshot, MatchupEntryStatus, MatchupPhase
from fantasy_football.canonical.validation import supports_immutable_snapshot_reuse, validate_snapshot
from fantasy_football.evolving_state import (
    EvolvingLeagueState,
    IRPolicy,
    advance_cycle,
    initialize_evolving_state,
)
from fantasy_football.lineup_optimizer import optimize_starting_lineup
from fantasy_football.monte_carlo import MonteCarloCancelled
from fantasy_football.postseason import (
    _periods,
    generate_championship_graph,
    generate_consolation_graph,
)
from fantasy_football.season_simulator import (
    DEFAULT_POSTSEASON_TRANSACTION_POLICY,
    _phase_by_week,
    _preflight,
)
from fantasy_football.weekly_engine import _allow_tied_matchup, initialize_standings
from fantasy_football.weekly_transactions import (
    DecisionOutcome,
    WaiverBoundaryPolicy,
    WeeklyTransactionPolicy,
    execute_weekly_essential_transactions,
)

VERSION = 1
MAX_BATCH = 32
FIXED_POLICY = WeeklyTransactionPolicy(waiver_boundary=WaiverBoundaryPolicy.MODELED_WEEKLY_V1)


class UnsupportedSeason(ValueError):
    """The caller may choose the Python executor before invoking the kernel."""


@dataclass(frozen=True)
class Prepared:
    snapshot: LeagueSnapshot
    team_ids: tuple[int, ...]
    weeks: tuple[int, ...]
    score_keys: tuple[tuple[int, int], ...]
    initial: tuple
    starters: tuple
    regular: tuple
    bracket: tuple
    final_state: EvolvingLeagueState

    def bind(self, module):
        kernel = module.PreparedSeason(
            VERSION, self.initial, self.starters, self.regular, self.bracket,
            len(self.score_keys),
        )
        return _Execution(self, kernel)

    def pack(self, paths, stop_requested=None):
        packed = []
        for index, scenario in paths:
            check_stop(stop_requested)
            if type(index) is not int or not 0 <= index < 2**64 or (
                packed and index <= packed[-1][0]
            ):
                raise ValueError("absolute path indices must be ordered and unique")
            if len(packed) == MAX_BATCH:
                raise ValueError("native path batch exceeds its cancellation boundary")
            score_index = _preflight(
                self.snapshot, scenario, FIXED_POLICY,
                DEFAULT_POSTSEASON_TRANSACTION_POLICY, None,
            )
            packed.append((index, tuple(score_index[key].points for key in self.score_keys)))
        return packed


def check_stop(stop_requested):
    if stop_requested is not None and stop_requested():
        raise MonteCarloCancelled


def _bracket(snapshot, week_index, qualifiers):
    championship = snapshot.rules.championship
    consolation = snapshot.rules.consolation
    championship_periods = _periods(snapshot, championship.rounds)
    consolation_periods = _periods(snapshot, consolation.rounds)
    championship_graph = generate_championship_graph(
        tuple(range(1, qualifiers + 1)), len(championship_periods),
    )
    consolation_graph = generate_consolation_graph(
        tuple(range(qualifiers + 1, len(snapshot.teams) + 1)), len(consolation_periods),
    )
    if championship_graph.unresolved_capabilities or consolation_graph.unresolved_capabilities:
        raise UnsupportedSeason("placement graph is incomplete")
    if any(w not in week_index for periods in (championship_periods, consolation_periods)
           for _, weeks in periods.values() for w in weeks):
        raise UnsupportedSeason("bracket outside simulation horizon")
    first_postseason = min(week_index[w] for _, weeks in championship_periods.values() for w in weeks)
    if any(week_index[w] < first_postseason for _, weeks in consolation_periods.values() for w in weeks):
        raise UnsupportedSeason("consolation begins before championship")

    nodes = []
    node_index = {}
    for graph, periods in ((championship_graph, championship_periods),
                           (consolation_graph, consolation_periods)):
        is_title = graph is championship_graph
        for node in graph.nodes:
            _, weeks = periods[node.round_number]
            sources = tuple(
                (0, source.seed - 1) if source.seed is not None else
                (1 if source.outcome == "winner" else 2, node_index[source.matchup_id])
                for source in node.sources
            )
            place = None
            if node.round_number == graph.round_count:
                place = 0 if is_title else qualifiers + node.position * 2
            node_index[node.node_id] = len(nodes)
            nodes.append((tuple(week_index[w] for w in weeks), sources, place))
        if is_title:
            _, final_weeks = periods[graph.round_count]
            for round_number in range(1, graph.round_count):
                losers = tuple(
                    (2, node_index[node.node_id]) for node in graph.nodes
                    if node.round_number == round_number and len(node.sources) == 2
                )
                if len(losers) == 2:
                    place = 2 ** (graph.round_count - round_number)
                    nodes.append((tuple(week_index[w] for w in final_weeks), losers, place))
    return tuple(nodes)


def prepare(snapshot, *, transaction_policy, stop_requested=None):
    """Admit only a no-mutation season whose lineage is proved by Python."""
    check_stop(stop_requested)
    if not supports_immutable_snapshot_reuse(snapshot):
        raise UnsupportedSeason("snapshot has no immutable representation proof")
    validate_snapshot(snapshot)
    rules = snapshot.rules
    qualifiers = rules.championship.qualifier_count
    teams = tuple(sorted(team.team_id for team in snapshot.teams))
    weeks = tuple(range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1))
    phases = _phase_by_week(snapshot)
    postseason_weeks = tuple(w for w in weeks if phases[w] is MatchupPhase.POSTSEASON)
    playoff_period_ids = {
        period.matchup_period_id for period in snapshot.matchup_periods
        if period.phase is MatchupPhase.POSTSEASON
    }
    tie_rule = next((rule for rule in rules.interpretations
                     if rule.rule_id == rules.championship.matchup_tie_rule_id), None)
    if (
        type(transaction_policy) is not WeeklyTransactionPolicy
        or transaction_policy != FIXED_POLICY
        or rules.acquisition.waiver_order_resets is not False
        or rules.standings.first_seeding_tiebreak != "TOTAL_POINTS_SCORED"
        or rules.championship.enabled is not True or rules.championship.reseed is not False
        or qualifiers not in (2, 4, 6)
        or rules.consolation.enabled is not True
        or len(teams) - qualifiers <= 0 or (len(teams) - qualifiers) % 2
        or rules.consolation.participant_count not in (None, len(teams) - qualifiers)
        or not postseason_weeks or len(teams) > 32 or len(weeks) > 32
        or tie_rule is None or tie_rule.status.value != "understood"
        or tie_rule.normalized_value != "higher_seed"
        or any(m.matchup_period_id in playoff_period_ids and
               m.entry_status in (MatchupEntryStatus.SCHEDULED, MatchupEntryStatus.BYE)
               for m in snapshot.fantasy_matchups)
    ):
        raise UnsupportedSeason("unsupported fixed-roster season policy or saved postseason pairing")
    _allow_tied_matchup(snapshot)
    team_index = {team: index for index, team in enumerate(teams)}
    week_index = {week: index for index, week in enumerate(weeks)}
    bracket = _bracket(snapshot, week_index, qualifiers)
    if min(min(node[0]) for node in bracket) != week_index[postseason_weeks[0]]:
        raise UnsupportedSeason("postseason plan does not start at the scoring boundary")

    initial = tuple((r.wins, r.losses, r.ties, r.points_for, r.points_against)
                    for r in initialize_standings(snapshot))
    state = initialize_evolving_state(
        snapshot, scoring_week=weeks[0], ir_policy=IRPolicy.PROJECTION_BASED,
    )
    score_columns = {}
    starters = []
    regular = []
    for week in weeks:
        check_stop(stop_requested)
        if week != weeks[0]:
            state = advance_cycle(state, snapshot, cycle_id=state.cycle_id + 1, scoring_week=week)
        result = execute_weekly_essential_transactions(snapshot, state, transaction_policy)
        if (
            result.state.roster_entries != state.roster_entries
            or result.state.ledger != state.ledger
            or any(d.outcome in {DecisionOutcome.UNRESOLVED_AUTHORIZATION,
                                 DecisionOutcome.UNRESOLVED_VALUATION} for d in result.decisions)
        ):
            raise UnsupportedSeason("weekly transaction execution changes the fixed roster or ledger")
        state = result.state
        team_starters = []
        for team in teams:
            lineup = optimize_starting_lineup(snapshot, team, week, roster_entries=state.roster_entries)
            team_starters.append(tuple(
                score_columns.setdefault((a.player_id, week), len(score_columns))
                for a in lineup.assignments
            ))
        starters.append(tuple(team_starters))
        matches = []
        if phases[week] is MatchupPhase.REGULAR:
            period = next(p for p in snapshot.matchup_periods if week in p.scoring_weeks)
            if period.scoring_weeks != (week,):
                raise UnsupportedSeason("regular season uses a multiweek matchup")
            for match in sorted(snapshot.fantasy_matchups, key=lambda m: m.matchup_id):
                if match.matchup_period_id == period.matchup_period_id:
                    if match.entry_status is not MatchupEntryStatus.SCHEDULED:
                        raise UnsupportedSeason("regular matchup is not fully scheduled")
                    matches.append((team_index[match.home_team_id], team_index[match.away_team_id]))
            if sorted(i for pair in matches for i in pair) != list(range(len(teams))):
                raise UnsupportedSeason("regular matchup coverage is incomplete")
        regular.append(tuple(matches))
    return Prepared(snapshot, teams, weeks, tuple(score_columns), initial,
                    tuple(starters), tuple(regular), bracket, state)


@dataclass(frozen=True)
class _Execution:
    prepared: Prepared
    kernel: Any

    def run(self, paths, stop_requested=None):
        packed = self.prepared.pack(paths, stop_requested)
        check_stop(stop_requested)
        results = self.kernel.run(VERSION, packed)
        check_stop(stop_requested)
        if [row[0] for row in results] != [row[0] for row in packed]:
            raise ValueError("native path result identity mismatch")
        return results
