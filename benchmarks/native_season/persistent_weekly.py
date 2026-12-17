"""Experimental coroutine over the authoritative Python transition cache."""

from dataclasses import replace
from time import perf_counter

from benchmarks.native_season.adapter import _bracket, check_stop
from fantasy_football.canonical.model import MatchupEntryStatus, MatchupPhase
from fantasy_football.canonical.validation import validated_snapshot
from fantasy_football.evolving_state import IRPolicy, initialize_evolving_state
from fantasy_football.indexed_weekly import indexed_lineup, supports_indexed_snapshot
from fantasy_football.lineup_optimizer import prepare_lineup_optimization
from fantasy_football.observed_overflow import observed_bench_overflow_teams
from fantasy_football.postseason import (
    WeeklyTeamScore, apply_postseason_team_scores, initialize_postseason,
)
from fantasy_football.prepared_execution import PreparedExecution
from fantasy_football.season_simulator import (
    DEFAULT_POSTSEASON_TRANSACTION_POLICY, DeterministicSeasonResult, FrozenTeamWeek,
    SeasonCompletionStatus, SeasonWeekTransition, _active_postseason_teams,
    _incomplete_result, _preflight, _team_records,
)
from fantasy_football.weekly_engine import (
    _allow_tied_matchup, initialize_standings, rank_standings, resolve_regular_season_week,
)
from fantasy_football.weekly_transactions import DecisionOutcome, WaiverBoundaryPolicy


class UnsupportedWeeklySeason(ValueError):
    """Choose the reference route before a native batch enters."""


class WeeklyExecution:
    """A single worker owns this preparation and the existing bounded caches."""

    def __init__(self, snapshot, config, module):
        policy = config.transaction_policy
        automatic = policy.automatic_rosters
        if (
            config.partial_week is not None or config.effective_trades
            or config.initial_evolving_state is not None or config.consolation_configuration is not None
            or config.ir_policy is not IRPolicy.PROJECTION_BASED
            or config.postseason_transaction_policy != DEFAULT_POSTSEASON_TRANSACTION_POLICY
            or policy.waiver_boundary is not WaiverBoundaryPolicy.MODELED_WEEKLY_V1
            or automatic is None or automatic.standings_fallback_seed is not None
            or snapshot.rules.standings.first_seeding_tiebreak != "TOTAL_POINTS_SCORED"
            or observed_bench_overflow_teams(snapshot)
        ):
            raise UnsupportedWeeklySeason("unsupported transaction or authority configuration")
        self.snapshot = snapshot
        self.policy = policy
        self.weeks = tuple(range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1))
        available = {w: p.phase for p in snapshot.matchup_periods for w in p.scoring_weeks}
        self.phases = tuple(available.get(w) for w in self.weeks)
        if any(phase not in (MatchupPhase.REGULAR, MatchupPhase.POSTSEASON) for phase in self.phases):
            raise UnsupportedWeeklySeason("scoring horizon coverage is incomplete")
        if MatchupPhase.REGULAR in self.phases:
            _allow_tied_matchup(snapshot)
        if any(m.entry_status in (MatchupEntryStatus.SCHEDULED, MatchupEntryStatus.BYE)
               for m in snapshot.fantasy_matchups if any(
                   p.matchup_period_id == m.matchup_period_id and p.phase is MatchupPhase.POSTSEASON
                   for p in snapshot.matchup_periods
               )):
            raise UnsupportedWeeklySeason("saved postseason pairings require the established executor")
        self.initial_standings = initialize_standings(snapshot)
        if not snapshot.rules.championship.enabled or not snapshot.rules.consolation.enabled:
            raise UnsupportedWeeklySeason("placement graph is incomplete")
        tie_rule = next((r for r in snapshot.rules.interpretations
                         if r.rule_id == snapshot.rules.championship.matchup_tie_rule_id), None)
        if (snapshot.rules.championship.reseed is not False or tie_rule is None
            or tie_rule.status.value != "understood" or tie_rule.normalized_value != "higher_seed"):
            raise UnsupportedWeeklySeason("unsupported championship rules")
        self.workspace = prepare_lineup_optimization(snapshot)
        if not supports_indexed_snapshot(snapshot, self.workspace):
            raise UnsupportedWeeklySeason("snapshot does not support immutable indexed execution")
        self.execution = PreparedExecution(self.workspace)
        self.initial = initialize_evolving_state(
            snapshot, scoring_week=self.weeks[0], ir_policy=config.ir_policy,
        )
        self.execution.initial_references[config.ir_policy] = self.initial
        self.base = self.execution.start(self.initial, indexed=True)
        self.players = self.execution.prepared.player_ids
        self.teams = self.execution.prepared.team_ids
        self.player_rows = {player: i for i, player in enumerate(self.players)}
        by_team = {team: i for i, team in enumerate(self.teams)}
        regular = tuple(tuple(
            (by_team[game.home_team_id], by_team[game.away_team_id])
            for game in self.execution.regular_games.get(week, ())
        ) for week in self.weeks)
        if any(phase is MatchupPhase.REGULAR and sorted(i for game in games for i in game) != list(range(len(self.teams)))
               for phase, games in zip(self.phases, regular, strict=True)):
            raise UnsupportedWeeklySeason("unsupported regular matchup coverage")
        self.metrics = {"boundaries": 0, "changed_cells": 0, "boundary_seconds": 0.0,
                        "packing_seconds": 0.0, "native_including_callbacks_seconds": 0.0,
                        "cache_and_transaction_seconds": 0.0, "miss_transaction_seconds": 0.0,
                        "state_conversion_seconds": 0.0,
                        "reconstruction_seconds": 0.0, "python_to_native_payload_bytes": 0,
                        "native_to_python_payload_bytes": 0}
        self.kernel = module.PreparedSeason(
            1, [(r.wins, r.losses, r.ties, r.points_for, r.points_against) for r in self.initial_standings],
            tuple(tuple(() for _ in self.teams) for _ in self.weeks), regular,
            _bracket(snapshot, {w: i for i, w in enumerate(self.weeks)}, snapshot.rules.championship.qualifier_count),
            len(self.players) * len(self.weeks),
        )
        self.initial_cells = tuple(self._cell(self.base, i) for i in range(len(self.players)))

    @staticmethod
    def _cell(state, index):
        row = state.availability_by_player[index]
        return (state.owner_by_player[index], state.slot_by_player[index],
                state.raw_owner_by_player[index], row.status.value,
                row.hold_until_cycle, row.prohibited_cycle_id,
                row.clearance_at_utc, row.source_id)

    def run(self, paths, *, stop_requested=None, retain_trace=False):
        with validated_snapshot(self.snapshot):
            return self._run(tuple(paths), stop_requested, retain_trace)

    def _run(self, paths, stop_requested, retain_trace):
        snapshot = self.snapshot
        cases = {}
        packed = []
        started = perf_counter()
        for index, scenario in paths:
            check_stop(stop_requested)
            score_index = _preflight(
                snapshot, scenario, self.policy, DEFAULT_POSTSEASON_TRANSACTION_POLICY, None,
            )
            if any((p, w) not in score_index for w in self.weeks for p in self.players):
                raise UnsupportedWeeklySeason("native batch requires complete score coverage")
            packed.append((index, tuple(
                score_index[player, week].points for week in self.weeks for player in self.players
            )))
            cases[index] = [scenario, score_index, self.base.fork(), [], None]

        # Logical scalar payload, excluding PyObject and container overhead.
        self.metrics["python_to_native_payload_bytes"] += sum(8 + len(scores) * 8 for _, scores in packed)
        self.metrics["python_to_native_payload_bytes"] += sum(_cell_bytes(cell) for cell in self.initial_cells)
        self.metrics["packing_seconds"] += perf_counter() - started

        def boundary(index, offset, ledger_len, seeds):
            started = perf_counter()
            self.metrics["native_to_python_payload_bytes"] += 24 + 8 * len(seeds)
            try:
                return transition(index, offset, ledger_len, seeds)
            finally:
                self.metrics["boundary_seconds"] += perf_counter() - started

        def transition(index, offset, ledger_len, seeds):
            check_stop(stop_requested)
            case = cases[index]
            _, score_index, state, trace, _ = case
            if ledger_len != len(state.ledger):
                raise ValueError("persistent weekly ledger identity mismatch")
            week = self.weeks[offset]
            if offset:
                self.execution.advance(state, week)
                if snapshot.rules.acquisition.waiver_order_resets:
                    if not seeds:
                        case[4] = f"week_{week}_waiver_reset_ranking_unresolved"
                        return None
                    self.execution.reset_priority(state, tuple(self.teams[i] for i in reversed(seeds)))
            if self.phases[offset] is MatchupPhase.POSTSEASON and not seeds:
                case[4] = "postseason_seeding_unresolved"
                return None
            prior = state.fork()
            self.metrics["boundaries"] += 1
            before_misses = self.execution.transition_misses
            started = perf_counter()
            _, transaction, state = self.execution.weekly(state, self.policy, None, indexed=True)
            elapsed = perf_counter() - started
            self.metrics["cache_and_transaction_seconds"] += elapsed
            if self.execution.transition_misses != before_misses:
                self.metrics["miss_transaction_seconds"] += elapsed
            case[2] = state
            decision = next((d for d in transaction.decisions if d.outcome is DecisionOutcome.UNRESOLVED_VALUATION), None)
            if decision is not None:
                case[4] = f"week_{week}_transaction_valuation_unresolved_for_team_{decision.team_id}"
                return None
            unresolved = sorted({d.team_id for d in transaction.decisions
                                 if d.outcome is DecisionOutcome.UNRESOLVED_AUTHORIZATION
                                 and indexed_lineup(state, self.workspace, d.team_id).vacancy_count})
            if unresolved:
                case[4] = f"week_{week}_transaction_authorization_unresolved_for_teams_" + "_".join(map(str, unresolved))
                return None
            lineups = tuple(indexed_lineup(state, self.workspace, team) for team in self.teams)
            columns = []
            for lineup in lineups:
                assignments = []
                for assignment in lineup.assignments:
                    if (assignment.player_id, week) not in score_index:
                        raise ValueError(f"team {lineup.team_id} starter {assignment.player_id} lacks realized score for week {week}")
                    assignments.append(offset * len(self.players) + self.player_rows[assignment.player_id])
                columns.append(tuple(assignments))
            trace.append((replace(transaction, valuation_seconds=0.0), lineups))
            conversion_started = perf_counter()
            changed = ()
            if any(getattr(state, name) is not getattr(prior, name) for name in (
                "owner_by_player", "slot_by_player", "raw_owner_by_player", "availability_by_player",
            )):
                changed = tuple((i, after) for i in range(len(self.players))
                                if (after := self._cell(state, i)) != self._cell(prior, i))
            self.metrics["python_to_native_payload_bytes"] += (
                24 + 16 * len(self.teams) + 8 * sum(map(len, columns))
                + sum(8 + _cell_bytes(cell) for _, cell in changed)
            )
            self.metrics["changed_cells"] += len(changed)
            self.metrics["state_conversion_seconds"] += perf_counter() - conversion_started
            check_stop(stop_requested)
            return (state.cycle_id, len(state.ledger), state.matchup_period_id, changed, state.waiver_priority,
                    state.season_acquisitions, state.matchup_acquisitions, columns)

        started = perf_counter()
        outputs = self.kernel.run_weekly(1, packed, self.initial_cells, boundary)
        self.metrics["native_including_callbacks_seconds"] += perf_counter() - started
        check_stop(stop_requested)
        started = perf_counter()
        result = tuple(
            self._result(index, cases[index], native, partial, mirror, retain_trace)
            for (index, _), (native, partial, mirror) in zip(paths, outputs, strict=True)
        )
        self.metrics["reconstruction_seconds"] += perf_counter() - started
        return result

    def _result(self, index, case, native, partial, mirror, retain_trace):
        scenario, score_index, state, trace, incomplete = case
        if mirror is not None:
            expected = (
                [self._cell(state, i) for i in range(len(self.players))], state.waiver_priority,
                state.season_acquisitions, state.matchup_acquisitions,
                state.cycle_id, len(state.ledger), state.matchup_period_id,
            )
            if mirror != expected:
                raise ValueError("native final state mirror differs from the authoritative state")
            self.metrics["native_to_python_payload_bytes"] += (
                24 + 68 * len(self.teams) + sum(_cell_bytes(cell) for cell in mirror[0])
            )
        final_state = self.execution.reference_state(state)
        provenance = (
            "postseason_transactions:approved_v1_assumption:all_teams_continue_essential_acquisitions_v1",
            f"automatic_rosters:{self.policy.automatic_rosters.policy_id}",
            "standings_fallback_seed:None",
        )
        if native is None and incomplete is None:
            raise ValueError("native path ended without an authoritative reason")
        totals = partial if native is None else native[2]
        self.metrics["native_to_python_payload_bytes"] += 8 * sum(map(len, totals))
        if len(trace) != len(totals):
            raise ValueError("native weekly evidence has different coverage")
        standings = self.initial_standings
        postseason = None
        transitions = []
        for offset, (transaction, lineups) in enumerate(trace):
            week = self.weeks[offset]
            phase = self.phases[offset]
            regular = None
            if phase is MatchupPhase.REGULAR:
                team_ids = self.teams
                regular = resolve_regular_season_week(
                    self.snapshot, week, standings, lineups,
                    tuple(score for (_, w), score in score_index.items() if w == week),
                    roster_entries=transaction.state.roster_entries,
                )
                standings = regular.standings
                if [r.total_realized_points for r in regular.team_scores] != totals[offset]:
                    raise ValueError("native weekly totals disagree with regular trace")
            else:
                if postseason is None:
                    postseason = initialize_postseason(self.snapshot, standings)
                team_ids = _active_postseason_teams(postseason, week)
                postseason = apply_postseason_team_scores(
                    self.snapshot, postseason, week, tuple(
                        WeeklyTeamScore(week, team, totals[offset][self.teams.index(team)])
                        for team in team_ids
                    ),
                )
            if retain_trace:
                frozen = tuple(FrozenTeamWeek(team, lineups[self.teams.index(team)],
                                              totals[offset][self.teams.index(team)])
                               for team in team_ids)
                transitions.append(SeasonWeekTransition(
                    week, phase, transaction, frozen, regular, postseason,
                ))
        failed_week = self.weeks[len(totals)] if incomplete is not None else None
        if failed_week is not None:
            if (incomplete.startswith(f"week_{failed_week}_transaction_")
                and self.phases[len(totals)] is MatchupPhase.POSTSEASON and postseason is None):
                postseason = initialize_postseason(self.snapshot, standings)
            return _incomplete_result(
                scenario=scenario, snapshot=self.snapshot, reason=incomplete,
                initial_standings=self.initial_standings, standings=standings,
                weeks=transitions, evolving_state=final_state, postseason_state=postseason,
                configuration_provenance=provenance,
            )
        path, records, _, seeds, places = native
        ranking = rank_standings(self.snapshot, standings)
        if path != index or [self.teams[i] for i in seeds] != list(ranking.require_unique_order()):
            raise ValueError("native result path or ranking identity mismatch")
        reference_records = [(r.wins, r.losses, r.ties, r.points_for, r.points_against) for r in standings]
        if records != reference_records:
            raise ValueError("native final regular standings differ from evidence reconstruction")
        if [self.teams[i] for i in places] != [item.team_id for item in postseason.placements]:
            raise ValueError("native placement differs from evidence reconstruction")
        return DeterministicSeasonResult(
            scenario.scenario_id, self.snapshot.snapshot_id, self.snapshot.season,
            SeasonCompletionStatus.COMPLETE, (), provenance, self.initial_standings,
            standings, ranking, tuple(transitions), final_state, postseason,
            _team_records(self.snapshot, self.initial_standings, standings, ranking, postseason),
        )



def _cell_bytes(cell):
    owner, slot, raw_owner, status, held, prohibited, clearance, source = cell
    return (16 + sum(1 if number is None else 9 for number in (raw_owner, held, prohibited))
            + sum(len(value.encode("utf-8")) for value in (status, clearance, source) if value is not None))
