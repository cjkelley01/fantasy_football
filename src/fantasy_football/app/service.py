"""HTTP-independent M6.1 application services over accepted engine functions."""

from __future__ import annotations

import hashlib
import json
import math
import os
from collections.abc import Callable
from dataclasses import dataclass, replace
from importlib.metadata import PackageNotFoundError, version
from itertools import islice
from time import monotonic
from uuid import uuid4

from fantasy_football.app.decision_performance import annotate, measured
from fantasy_football.app.contracts import (
    ActionSearchRequest,
    ActionSearchResult,
    FocusedAcquisitionCheck,
    FocusedAcquisitionCheckRequest,
    FocusedAcquisitionOption,
    AnalysisProvenance,
    BaselineAnalysisRequest,
    BaselineAnalysisResult,
    BuildProvenance,
    CandidateSummary,
    ConfidenceInterval,
    DraftRosterEvidence,
    LeagueStructure,
    LiveScoringSummary,
    ManualScenarioInput,
    ManualScenarioRequest,
    ManualScenarioResult,
    MatchupPeriodSummary,
    MatchupSummary,
    PairedMetricResult,
    PlacementProbability,
    PlayerSummary,
    ProbabilityValue,
    ProjectedBaselineRequest,
    ProjectedBaselineResult,
    ProjectedOpportunityCandidate,
    ProjectedOpportunityRequest,
    ProjectedOpportunityResult,
    ProjectedOpportunitySeason,
    ProjectedScenarioRequest,
    ProjectedScenarioResult,
    RosterAssignment,
    RuleCapability,
    RunIdentity,
    ScoringWeekStateSummary,
    SearchCoverageResult,
    SnapshotListQuery,
    SnapshotSelector,
    SnapshotSummary,
    TeamLineupResult,
    TeamProbabilityResult,
    TeamScenarioResult,
    TeamSummary,
    WeeklyLineupResult,
    WeeklyBenchAlternative,
    WeeklyLineupDecision,
    WeeklyPlayerContext,
    SavedChampionshipStructure,
    ProjectedChampionshipRound,
    WeeklyStarter,
)
from fantasy_football.canonical.model import LeagueSnapshot, SlotKind
from fantasy_football.canonical.validation import (
    authoritative_current_matchup_period_scoring_weeks,
    validated_snapshot,
)
from fantasy_football.effective_trades import (
    EffectiveTradeError,
    TradeTransfer,
    inspect_trade_timing,
    prepare_trade_timeline,
)
from fantasy_football.evolving_state import (
    EvolvingLeagueState,
    AcquisitionAvailability,
    IRPolicy,
    initialize_evolving_state,
)
from fantasy_football.live_scoring import BoundaryMethod, has_safe_v1_boundary
from fantasy_football.monte_carlo_parallel import ParallelExecutionConfiguration
from fantasy_football.monte_carlo import (
    MonteCarloConfig,
    baseline_configuration_fingerprint_scope,
)
from fantasy_football.monte_carlo_precision import (
    MonteCarloPrecisionResult,
    PrecisionConfiguration,
    run_monte_carlo_to_precision,
)
from fantasy_football.player_outcomes import ProvisionalNormalModel
from fantasy_football.reusable_baseline import ReusableBaseline
from fantasy_football.scenario_evaluator import (
    ExplicitRosterChange,
    ManualScenario,
    ProtectedPlayerPin,
    evaluate_effective_trade_plan,
    evaluate_manual_scenario,
    prepare_manual_transaction,
)
from fantasy_football.search_orchestration import (
    SearchEvaluationMode,
    SearchExecutionMode,
    SearchOrchestrationConfiguration,
    SearchPreflightConfiguration,
    SearchResourceConfiguration,
    execute_search_orchestration,
)
from fantasy_football.season_simulator import PartialWeekInitialRosterError
from fantasy_football.snapshot_store import (
    LoadedSnapshot,
    SnapshotStore,
    SnapshotStoreError,
)
from fantasy_football.trade_candidates import TradeShape
from fantasy_football.trade_search import ProgressiveSamplingConfiguration
from fantasy_football.unified_actions import (
    ActionFamily,
    ActionOrdering,
    UnifiedActionSearchConfiguration,
)
from fantasy_football.weekly_transactions import (
    WaiverBoundaryPolicy,
    WeeklyTransactionPolicy,
)


def _manual_scenario(intent: ManualScenarioInput) -> ManualScenario:
    return ManualScenario(
        intent.scenario_id,
        tuple(ExplicitRosterChange(item.player_id, item.from_team_id, item.to_team_id)
              for item in intent.changes),
        tuple(ProtectedPlayerPin(item.team_id, item.player_id)
              for item in intent.protected_players),
    )


def _requested_trade_timeline(loaded, intent):
    requested = tuple(
        (
            trade.selected_week,
            tuple(TradeTransfer(move.player_id, move.from_team_id, move.to_team_id)
                  for move in trade.transfers),
        )
        for trade in intent.effective_trades
    )
    return prepare_trade_timeline(
        loaded.snapshot, tuple(item.response for item in loaded.raw_sources), requested
    ) if requested else ()


class ApplicationServiceError(ValueError):
    """Stable application-boundary error with a public semantic code."""

    def __init__(self, code: str, category: str, message: str, **context: object):
        self.code = code
        self.category = category
        self.context = context
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class SynchronousSearchSafetyPolicy:
    """Application transport limits; these are not engine or league rules."""

    maximum_wall_clock_seconds: float = 30.0
    maximum_evaluation_states: int = 25
    maximum_candidate_limit: int = 10_000
    maximum_paths_per_state: int = 1_000

    def __post_init__(self) -> None:
        for name in ("maximum_evaluation_states", "maximum_candidate_limit", "maximum_paths_per_state"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        value = self.maximum_wall_clock_seconds
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise ValueError("maximum_wall_clock_seconds must be positive")


@dataclass(frozen=True, slots=True)
class ApplicationDependencies:
    store: SnapshotStore
    execution_nonce_factory: Callable[[], str] = lambda: str(uuid4())
    build_revision: str | None = None
    synchronous_search_policy: SynchronousSearchSafetyPolicy = SynchronousSearchSafetyPolicy()


def discover_build_provenance(explicit_revision: str | None = None) -> BuildProvenance:
    """Return packaged version plus an optional explicit immutable build revision."""

    try:
        package_version = version("fantasy-football-decision-engine")
    except PackageNotFoundError:
        package_version = "unknown"
    revision = explicit_revision or os.environ.get("FANTASY_FOOTBALL_BUILD_REVISION")
    revision = revision.strip() if revision and revision.strip() else None
    return BuildProvenance(
        package_version=package_version,
        build_revision=revision,
        revision_status="explicit" if revision is not None else "unknown",
    )


def _sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def build_run_identity(
    *, analytical_identity: str, request_identity: str, execution_nonce: str,
    build: BuildProvenance,
) -> RunIdentity:
    execution = _sha256(("application-run-identity-v1", analytical_identity, request_identity,
                         execution_nonce, build.model_dump(mode="json")))
    presentation = _sha256(("application-result-query-v1", execution, "unfiltered"))
    return RunIdentity(
        identity_schema_version="application-run-identity-v1",
        analytical_equivalence_sha256=analytical_identity,
        application_execution_sha256=execution,
        presentation_query_sha256=presentation,
        execution_nonce=execution_nonce,
        build=build,
    )


class ApplicationService:
    """Synchronous application facade; all analytical decisions remain in the engine."""

    def __init__(self, dependencies: ApplicationDependencies):
        self._trade_baselines = ReusableBaseline()
        self.dependencies = dependencies
        self.build = discover_build_provenance(dependencies.build_revision)

    @measured("source_load")
    def _load(self, selector: SnapshotSelector) -> LoadedSnapshot:
        try:
            loaded = self.dependencies.store.load(selector.snapshot_id)
        except SnapshotStoreError as exc:
            if "not found" in str(exc):
                raise ApplicationServiceError(
                    "snapshot_not_found", "not_found", "The selected snapshot does not exist.",
                    snapshot_id=selector.snapshot_id,
                ) from exc
            raise
        if selector.league_id is not None and loaded.snapshot.league_id != selector.league_id:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The selected snapshot does not belong to the requested league.",
                snapshot_id=selector.snapshot_id, league_id=selector.league_id,
            )
        if selector.season is not None and loaded.snapshot.season != selector.season:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The selected snapshot does not belong to the requested season.",
                snapshot_id=selector.snapshot_id, season=selector.season,
            )
        annotate(snapshot_id=loaded.metadata.snapshot_id, canonical_sha256=loaded.metadata.canonical_sha256,
                 build_revision=self.build.build_revision)
        return loaded

    def _validate_synchronous_search_resources(self, request: ActionSearchRequest) -> None:
        resources = request.resources
        policy = self.dependencies.synchronous_search_policy
        if resources.wall_clock_seconds is None:
            raise ApplicationServiceError(
                "synchronous_wall_clock_required", "unsupported_configuration",
                "Synchronous action search requires a finite wall_clock_seconds budget.",
                maximum_wall_clock_seconds=policy.maximum_wall_clock_seconds,
            )
        if resources.evaluation_state_limit is None:
            raise ApplicationServiceError(
                "synchronous_evaluation_limit_required", "unsupported_configuration",
                "Synchronous action search requires a finite evaluation_state_limit.",
                maximum_evaluation_states=policy.maximum_evaluation_states,
            )
        if resources.wall_clock_seconds > policy.maximum_wall_clock_seconds:
            raise ApplicationServiceError(
                "synchronous_wall_clock_exceeds_policy", "resource_exhausted",
                "Requested wall-clock budget exceeds the synchronous application policy.",
                requested_wall_clock_seconds=resources.wall_clock_seconds,
                maximum_wall_clock_seconds=policy.maximum_wall_clock_seconds,
            )
        if resources.evaluation_state_limit > policy.maximum_evaluation_states:
            raise ApplicationServiceError(
                "synchronous_evaluation_limit_exceeds_policy", "resource_exhausted",
                "Requested evaluation-state budget exceeds the synchronous application policy.",
                requested_evaluation_states=resources.evaluation_state_limit,
                maximum_evaluation_states=policy.maximum_evaluation_states,
            )
        if (
            resources.candidate_limit is not None
            and resources.candidate_limit > policy.maximum_candidate_limit
        ):
            raise ApplicationServiceError(
                "synchronous_candidate_limit_exceeds_policy", "resource_exhausted",
                "Requested candidate budget exceeds the synchronous application policy.",
                requested_candidate_limit=resources.candidate_limit,
                maximum_candidate_limit=policy.maximum_candidate_limit,
            )
        if request.sampling.maximum_paths_per_state > policy.maximum_paths_per_state:
            raise ApplicationServiceError(
                "synchronous_paths_per_state_exceeds_policy", "resource_exhausted",
                "Requested per-state path budget exceeds the synchronous application policy.",
                requested_paths_per_state=request.sampling.maximum_paths_per_state,
                maximum_paths_per_state=policy.maximum_paths_per_state,
            )

    def list_snapshots(self, query: SnapshotListQuery) -> tuple[SnapshotSummary, ...]:
        try:
            items = self.dependencies.store.list_snapshots(
                league_id=query.league_id, season=query.season
            )
        except SnapshotStoreError:
            raise
        return tuple(
            SnapshotSummary(
                snapshot_id=item.metadata.snapshot_id,
                league_id=item.metadata.league_id,
                season=item.metadata.season,
                canonical_schema_version=item.metadata.canonical_schema_version,
                canonical_sha256=item.metadata.canonical_sha256,
                source_count=item.metadata.source_count,
                published_at_utc=item.metadata.published_at_utc,
                retrieval_finished_at_utc=item.metadata.retrieval_finished_at_utc,
                first_simulation_week=item.first_simulation_week,
                final_simulation_week=item.final_simulation_week,
                team_count=None,
            )
            for item in items
        )

    def weekly_lineup(self, selector: SnapshotSelector, team_id: int) -> WeeklyLineupDecision:
        return self._weekly_lineup_from_loaded(self._load(selector), team_id)

    def _weekly_lineup_from_loaded(self, loaded: LoadedSnapshot, team_id: int, *, partial=None) -> WeeklyLineupDecision:
        from fantasy_football.current_week import CurrentWeekEvidenceError, build_current_week_input
        from fantasy_football.lineup_optimizer import optimize_roster_slots
        from fantasy_football.partial_week import (
            LockState, PartialWeekError, PlayerScoreState, ProposedLineupAssignment,
            validate_proposed_lineup,
        )

        snapshot = loaded.snapshot
        week = snapshot.first_simulation_week
        if not any(team.team_id == team_id for team in snapshot.teams):
            raise ApplicationServiceError(
                "team_not_found", "not_found", "The selected team is absent from this snapshot.",
                snapshot_id=snapshot.snapshot_id, team_id=team_id,
            )

        def unavailable(message):
            return ApplicationServiceError(
                "weekly_lineup_unavailable", "unsupported_configuration", message,
                snapshot_id=snapshot.snapshot_id, team_id=team_id, scoring_week=week,
            )

        live = snapshot.live_scoring
        if (
            live is None or live.current_scoring_period != week or live.partial_week_simulation_required
            or not has_safe_v1_boundary(
                live,
                authoritative_current_matchup_period_scoring_weeks=(
                    authoritative_current_matchup_period_scoring_weeks(snapshot)
                ),
            )
        ):
            raise unavailable("Lineup guidance requires a verified pregame start for the saved scoring week.")
        if partial is None:
            try:
                partial = build_current_week_input(snapshot, tuple(item.response for item in loaded.raw_sources))
            except CurrentWeekEvidenceError as exc:
                raise unavailable(str(exc)) from exc

        evidence = partial.evidence
        roster = tuple(row for row in evidence.lineups if row.team_id == team_id)
        if not roster or any(row.lock_state is not LockState.VERIFIED_CHANGEABLE for row in roster):
            raise unavailable("The saved team roster has locked or unverified lineup permissions.")
        rules = sorted(snapshot.rules.lineup_slots, key=lambda rule: rule.slot_id)
        kinds = {rule.slot_id: rule.kind for rule in rules}
        ordinary = {row.player_id: row for row in roster if kinds[row.lineup_slot_id] is not SlotKind.RESERVE}
        players = {row.player_id: row for row in evidence.players}
        if any(players[pid].score_state not in {PlayerScoreState.UNSTARTED, PlayerScoreState.NONPARTICIPATING}
               for pid in ordinary):
            raise unavailable("A rostered player has missing or unsupported pregame projection evidence.")
        projections = {
            pid: players[pid].full_game_projection for pid in ordinary
            if players[pid].score_state is PlayerScoreState.UNSTARTED
        }
        starters = tuple((rule.slot_id, ordinal) for rule in rules if rule.kind is SlotKind.STARTER
                         for ordinal in range(rule.capacity))
        bench = tuple((rule.slot_id, ordinal) for rule in rules if rule.kind is SlotKind.BENCH
                      for ordinal in range(rule.capacity))
        placement = optimize_roster_slots(
            starters, bench, {pid: row.eligible_lineup_slot_ids for pid, row in ordinary.items()}, projections,
        )
        if placement is None or placement.keys() != ordinary.keys():
            raise unavailable("A complete legal roster assignment could not be verified.")
        proposed = tuple(
            ProposedLineupAssignment(row.player_id, row.team_id, placement[row.player_id])
            if row.team_id == team_id and row.player_id in placement else row
            for row in partial.lineup
        )
        try:
            validate_proposed_lineup(snapshot, evidence, proposed)
        except PartialWeekError as exc:
            raise unavailable(str(exc)) from exc

        def lineup_rows(assignments, kind=SlotKind.STARTER):
            return tuple(
                WeeklyStarter(player_id=row.player_id, lineup_slot_id=row.lineup_slot_id,
                              projected_points=projections.get(row.player_id, 0.0))
                for row in sorted(assignments, key=lambda item: (item.lineup_slot_id, item.player_id))
                if row.team_id == team_id and kinds[row.lineup_slot_id] is kind
            )

        saved = lineup_rows(partial.lineup)
        optimized = lineup_rows(proposed)
        saved_bench = lineup_rows(partial.lineup, SlotKind.BENCH)
        alternatives = []
        # A direct exchange preserves ownership and slot occupancy. Validate the
        # saved assignment once and require verified permission for both legs.
        if len(saved) == len(starters) and saved_bench:
            try:
                validate_proposed_lineup(snapshot, evidence, partial.lineup)
            except PartialWeekError as exc:
                raise unavailable(str(exc)) from exc
            for bench_row in saved_bench:
                for starter in saved:
                    if (
                        starter.lineup_slot_id
                        not in ordinary[bench_row.player_id].eligible_lineup_slot_ids
                        or bench_row.lineup_slot_id
                        not in ordinary[starter.player_id].eligible_lineup_slot_ids
                    ):
                        continue
                    alternatives.append(WeeklyBenchAlternative(
                        bench_player_id=bench_row.player_id,
                        starter_player_id=starter.player_id,
                        starter_slot_id=starter.lineup_slot_id,
                        projected_points=math.fsum(
                            bench_row.projected_points if row.player_id == starter.player_id
                            else row.projected_points for row in saved
                        ),
                    ))
            alternatives.sort(key=lambda row: (
                -row.projected_points, row.starter_slot_id, row.bench_player_id,
                row.starter_player_id,
            ))
        nfl_teams = {team.nfl_team_id: team.abbreviation for team in snapshot.nfl_teams}
        week_games = tuple(game for game in snapshot.nfl_games if game.scoring_week == week)
        player_context = []
        roster_ids = {row.player_id for row in roster}
        for player in sorted(snapshot.players, key=lambda row: row.player_id):
            if player.player_id not in roster_ids:
                continue
            score = players[player.player_id]
            reserve_projection = None
            if player.player_id not in ordinary:
                if score.score_state is PlayerScoreState.UNSTARTED:
                    reserve_projection = score.full_game_projection
                elif score.score_state is PlayerScoreState.NONPARTICIPATING:
                    reserve_projection = 0.0
            nfl_team = player.nfl_team_id
            games = tuple(game for game in week_games if nfl_team in (game.home_nfl_team_id, game.away_nfl_team_id))
            game = games[0] if len(games) == 1 else None
            opponent = (game.away_nfl_team_id if game.home_nfl_team_id == nfl_team else game.home_nfl_team_id) if game else None
            player_context.append(WeeklyPlayerContext(
                player_id=player.player_id, nfl_team=nfl_teams.get(nfl_team),
                nfl_opponent=nfl_teams.get(opponent) if opponent is not None else None,
                kickoff_utc=game.kickoff_utc if game else None,
                nfl_home=game.home_nfl_team_id == nfl_team if game else None,
                reserve_projected_points=reserve_projection,
            ))
        if len(optimized) != len(starters):
            raise unavailable("The optimizer could not fill every starting slot with a supported player.")
        return WeeklyLineupDecision(
            snapshot_id=loaded.metadata.snapshot_id, canonical_sha256=loaded.metadata.canonical_sha256,
            team_id=team_id, scoring_week=week, retrieval_finished_at_utc=snapshot.retrieval_finished_at_utc,
            saved_starters=saved, projected_starters=optimized,
            matchup_period_id=evidence.matchup_period_id,
            saved_bench=saved_bench, bench_alternatives=tuple(alternatives),
            player_context=tuple(player_context),
            saved_projected_points=math.fsum(row.projected_points for row in saved),
            optimized_projected_points=math.fsum(row.projected_points for row in optimized),
        )

    def draft_roster_evidence(self, selector: SnapshotSelector) -> DraftRosterEvidence:
        """Read a verified saved source; publication timing alone cannot prove draft finality."""
        loaded = self._load(selector)
        snapshot = loaded.snapshot
        newest = self.dependencies.store.newest_metadata(snapshot.league_id, snapshot.season)
        scoring = json.loads(loaded.canonical_json)["rules"]["scoring"]
        roster_sources = [
            (source.response.request_type, source.response.source_id)
            for source in loaded.raw_sources
            if "mRoster" in source.response.view.split(",")
            and source.response.request_type in {"league_initial", "league_reconciliation"}
        ]
        roles = dict(roster_sources)
        return DraftRosterEvidence(
            snapshot_id=loaded.metadata.snapshot_id,
            canonical_sha256=loaded.metadata.canonical_sha256,
            league_id=snapshot.league_id,
            season=snapshot.season,
            retrieval_started_at_utc=snapshot.retrieval_started_at_utc,
            retrieval_finished_at_utc=snapshot.retrieval_finished_at_utc,
            latest_saved=newest is not None and (
                newest.snapshot_id, newest.canonical_sha256
            ) == (loaded.metadata.snapshot_id, loaded.metadata.canonical_sha256),
            scoring_identity="sha256:" + _sha256(scoring),
            roster_source_ids=tuple(roles[key] for key in ("league_initial", "league_reconciliation"))
            if len(roster_sources) == 2 and set(roles) == {"league_initial", "league_reconciliation"} else (),
            teams=tuple(sorted(team.team_id for team in snapshot.teams)),
            players=tuple(sorted(
                (p.player_id, tuple(sorted(p.eligible_lineup_slot_ids))) for p in snapshot.players
            )),
            slots=tuple(sorted((s.slot_id, s.capacity, s.kind.value) for s in snapshot.rules.lineup_slots)),
            finite_position_limits=tuple(sorted(
                (p.position_id, p.maximum) for p in snapshot.rules.position_limits if p.maximum is not None
            )),
            owners=tuple(sorted((entry.player_id, entry.team_id, entry.lineup_slot_id)
                                for entry in snapshot.roster_entries)),
        )

    def inspect_snapshot(self, selector: SnapshotSelector) -> SnapshotSummary:
        loaded = self._load(selector)
        snapshot = loaded.snapshot
        nfl_teams = {team.nfl_team_id: team.abbreviation for team in snapshot.nfl_teams}
        from fantasy_football.canonical.lifecycle import final_schedule_complete, rule_confirmations, season_blocker

        blocker = season_blocker(snapshot)
        capabilities = tuple(
            RuleCapability(
                capability=capability,
                status=gap.status,
                source_id=gap.source_id,
                detail=(f"{gap.gap_id}: approved manual interpretation on file."
                        if gap.status == "confirmed" else f"{gap.gap_id}: {gap.reason}"),
            )
            for gap in rule_confirmations(snapshot)
            for capability in gap.capabilities
        )
        if blocker:
            capabilities += (RuleCapability(capability="season_simulation", status="unsupported", detail=blocker),)
        live = snapshot.live_scoring
        if final_schedule_complete(snapshot):
            capabilities += (RuleCapability(
                capability="season_schedule", status="complete",
                detail="All final-week NFL games have ended. Official fantasy settlement remains unverified.",
            ),)
        live_ready = live is not None and has_safe_v1_boundary(
            live,
            authoritative_current_matchup_period_scoring_weeks=(
                authoritative_current_matchup_period_scoring_weeks(snapshot)
            ),
        )
        live_summary = None if live is None else LiveScoringSummary(
            current_scoring_period=live.current_scoring_period,
            last_fully_completed_period=live.last_fully_completed_period,
            earliest_unresolved_period=live.earliest_unresolved_period,
            next_fully_unplayed_period=live.next_fully_unplayed_period,
            supported_simulation_week=(
                live.supported_simulation_week if live_ready else None
            ),
            partial_week_simulation_required=live.partial_week_simulation_required,
            boundary_method=(
                live.boundary_method.value if live_ready else BoundaryMethod.UNRESOLVED.value
            ),
            boundary_rationale=(
                live.boundary_rationale
                if live_ready
                else blocker or "Stored live-scoring metadata does not establish a safe V1 boundary; refresh before simulation."
            ),
            weeks=tuple(ScoringWeekStateSummary(
                scoring_week=item.scoring_week, status=item.status.value, rationale=item.rationale,
            ) for item in live.weeks),
            unresolved_capabilities=tuple(sorted(set(
                live.unresolved_capabilities
                + (() if live_ready else ("validated_simulation_boundary",))
            ))),
        )
        if (
            live_summary is not None
            and not final_schedule_complete(snapshot)
            and snapshot.first_simulation_week == live.current_scoring_period
        ):
            from fantasy_football.current_week import (
                CurrentWeekEvidenceError,
                build_current_week_input,
            )

            responses = tuple(item.response for item in loaded.raw_sources)
            try:
                trade_weeks, player_weeks = inspect_trade_timing(snapshot, responses)
                live_summary = live_summary.model_copy(
                    update={
                        "supported_trade_weeks": trade_weeks,
                        "player_earliest_trade_weeks": tuple(sorted(player_weeks.items())),
                    }
                )
            except EffectiveTradeError as exc:
                live_summary = live_summary.model_copy(
                    update={"trade_timing_limitation": str(exc)}
                )
            try:
                partial_input = build_current_week_input(snapshot, responses)
                missing_count = sum(
                    p.score_state.value == "missing"
                    for p in partial_input.evidence.players
                )
                live_summary = live_summary.model_copy(
                    update={
                        "current_week_execution_available": True,
                        "current_week_limitations": (
                            (
                                f"Current score/projection unavailable for {missing_count} non-starter(s); no starter contribution is assigned.",
                            )
                            if missing_count
                            else ()
                        ),
                    }
                )
            except CurrentWeekEvidenceError as exc:
                live_summary = live_summary.model_copy(
                    update={"current_week_limitations": (str(exc),)}
                )
        championship = _saved_championship_structure(snapshot)
        return SnapshotSummary(
            snapshot_id=loaded.metadata.snapshot_id,
            league_id=snapshot.league_id,
            league_name=snapshot.league_name,
            season=snapshot.season,
            canonical_schema_version=snapshot.schema_version,
            canonical_sha256=loaded.metadata.canonical_sha256,
            source_count=loaded.metadata.source_count,
            source_ids=tuple(sorted(item.source_id for item in snapshot.sources)),
            published_at_utc=loaded.metadata.published_at_utc,
            retrieval_finished_at_utc=snapshot.retrieval_finished_at_utc,
            first_simulation_week=snapshot.first_simulation_week,
            final_simulation_week=snapshot.final_simulation_week,
            team_count=snapshot.rules.team_count,
            championship_structure=championship,
            league_structure=LeagueStructure(
                lineup_slot_capacities=tuple(
                    (item.slot_id, item.capacity, item.kind.value)
                    for item in sorted(snapshot.rules.lineup_slots, key=lambda value: value.slot_id)
                ),
                ordinary_roster_capacity=sum(
                    item.capacity for item in snapshot.rules.lineup_slots
                    if item.kind is not SlotKind.RESERVE
                ),
                reserve_roster_capacity=sum(
                    item.capacity for item in snapshot.rules.lineup_slots
                    if item.kind is SlotKind.RESERVE
                ),
                championship_qualifier_count=snapshot.rules.championship.qualifier_count,
                championship_round_count=len(championship.rounds) if championship else 0,
                consolation_enabled=snapshot.rules.consolation.enabled,
                acquisition_type=snapshot.rules.acquisition.acquisition_type,
                acquisition_uses_budget=snapshot.rules.acquisition.uses_budget,
                lineup_slot_labels=tuple(
                    (slot.slot_id, slot.label)
                    for slot in sorted(snapshot.rules.lineup_slots, key=lambda slot: slot.slot_id)
                ),
                scoring_rule_count=len(snapshot.rules.scoring),
                division_ids=tuple(sorted({
                    team.division_id for team in snapshot.teams if team.division_id is not None
                })),
                playoff_reseed=snapshot.rules.championship.reseed,
                season_acquisition_limit=snapshot.rules.acquisition.season_limit,
                matchup_acquisition_limit=snapshot.rules.acquisition.matchup_limit,
                first_seeding_tiebreak=snapshot.rules.standings.first_seeding_tiebreak,
                production_market_supported=(
                    snapshot.rules.acquisition.acquisition_type == "WAIVERS_TRADITIONAL"
                    and not snapshot.rules.acquisition.uses_budget
                ),
            ),
            teams=tuple(
                TeamSummary(
                    team_id=team.team_id, display_name=team.display_name, wins=team.wins,
                    losses=team.losses, ties=team.ties, points_for=team.points_for,
                    standing=team.standing, playoff_seed=team.playoff_seed,
                    waiver_priority=team.waiver_priority,
                ) for team in sorted(snapshot.teams, key=lambda item: item.team_id)
            ),
            players=tuple(
                PlayerSummary(
                    player_id=player.player_id,
                    display_name=player.display_name,
                    default_position_id=player.default_position_id,
                    eligible_lineup_slot_ids=player.eligible_lineup_slot_ids,
                    nfl_team_id=player.nfl_team_id,
                    nfl_team_abbreviation=nfl_teams.get(player.nfl_team_id),
                    injury_status=player.injury_status,
                    acquisition_status=player.acquisition_status,
                    is_undroppable=player.is_undroppable,
                )
                for player in sorted(snapshot.players, key=lambda item: item.player_id)
            ),
            roster_assignments=tuple(
                RosterAssignment(
                    player_id=item.player_id,
                    team_id=item.team_id,
                    lineup_slot_id=item.lineup_slot_id,
                )
                for item in sorted(
                    snapshot.roster_entries,
                    key=lambda value: (value.team_id, value.lineup_slot_id, value.player_id),
                )
            ),
            matchup_periods=tuple(
                MatchupPeriodSummary(
                    matchup_period_id=item.matchup_period_id,
                    scoring_weeks=item.scoring_weeks,
                    phase=item.phase.value,
                )
                for item in sorted(
                    snapshot.matchup_periods, key=lambda value: value.matchup_period_id
                )
            ),
            matchups=tuple(
                MatchupSummary(
                    matchup_id=item.matchup_id,
                    matchup_period_id=item.matchup_period_id,
                    home_team_id=item.home_team_id,
                    away_team_id=item.away_team_id,
                    bracket_type=item.bracket_type,
                    entry_status=item.entry_status.value,
                )
                for item in sorted(
                    snapshot.fantasy_matchups,
                    key=lambda value: (value.matchup_period_id, value.matchup_id),
                )
            ),
            capabilities=capabilities,
            live_scoring=live_summary,
        )

    @staticmethod
    def _model(configuration):
        return ProvisionalNormalModel(
            configuration.base_stddev_points, configuration.projection_scale
        )

    @staticmethod
    def _precision(configuration) -> PrecisionConfiguration:
        return PrecisionConfiguration(
            configuration.family_confidence_level,
            configuration.target_half_width_probability,
            configuration.minimum_paths,
            configuration.maximum_paths,
            configuration.evaluation_interval_paths,
        )

    @staticmethod
    def _simulation(
        configuration, *, initial_state=None, loaded=None
    ) -> MonteCarloConfig:
        from fantasy_football.automatic_rosters import (
            automatic_policy_from_loaded_snapshot,
        )

        if loaded is None:
            raise ApplicationServiceError(
                "automatic_policy_snapshot_required",
                "invalid_request",
                "Automatic management requires a loaded immutable snapshot.",
            )
        automatic = automatic_policy_from_loaded_snapshot(
            loaded, configuration.standings_fallback_seed
        )
        partial = None
        if (
            loaded.snapshot.live_scoring is not None
            and (
                loaded.snapshot.live_scoring.partial_week_simulation_required
                or configuration.use_observed_current_week_lineup
            )
        ):
            from fantasy_football.current_week import (
                CurrentWeekEvidenceError,
                build_current_week_input,
            )

            try:
                partial = build_current_week_input(
                    loaded.snapshot, tuple(item.response for item in loaded.raw_sources)
                )
            except CurrentWeekEvidenceError as exc:
                raise ApplicationServiceError(
                    "current_week_evidence_unresolved",
                    "unsupported_configuration",
                    str(exc),
                ) from exc
        return MonteCarloConfig(
            master_seed=configuration.master_seed,
            path_count=configuration.path_count,
            first_path_index=configuration.first_path_index,
            ir_policy=IRPolicy(configuration.ir_policy),
            transaction_policy=WeeklyTransactionPolicy(
                WaiverBoundaryPolicy(configuration.waiver_boundary),
                configuration.reject_incomplete_valuations,
                automatic_rosters=automatic,
            ),
            require_complete=configuration.require_complete,
            initial_evolving_state=initial_state,
            partial_week=partial,
        )

    @staticmethod
    def _validate_precision_paths(simulation, precision) -> None:
        if simulation.path_count != precision.maximum_paths:
            raise ApplicationServiceError(
                "path_budget_mismatch", "invalid_request",
                "simulation path_count must equal precision maximum_paths.",
                path_count=simulation.path_count, maximum_paths=precision.maximum_paths,
            )

    def _provenance(self, loaded, batch, request, analytical_identity) -> AnalysisProvenance:
        request_identity = _sha256(request.model_dump(mode="json"))
        run = build_run_identity(
            analytical_identity=analytical_identity,
            request_identity=request_identity,
            execution_nonce=self.dependencies.execution_nonce_factory(),
            build=self.build,
        )
        return AnalysisProvenance(
            snapshot_id=loaded.metadata.snapshot_id,
            canonical_sha256=loaded.metadata.canonical_sha256,
            simulation_config_sha256=batch.simulation_config_sha256,
            engine_run_identity_sha256=batch.run_identity_sha256,
            model_id=batch.model_id,
            model_parameters=batch.model_parameters,
            master_seed=batch.master_seed,
            first_path_index=batch.path_indices[0],
            requested_path_count=batch.requested_paths,
            effective_request_sha256=request_identity,
            application_run=run,
        )

    @staticmethod
    def _probability(item) -> ProbabilityValue:
        interval = None if item.interval is None else ConfidenceInterval(
            method=item.interval.method,
            interval_confidence_level=item.interval.confidence_level,
            simultaneous_family_confidence_level=item.interval.simultaneous_family_confidence_level,
            lower_probability=item.interval.lower,
            upper_probability=item.interval.upper,
            half_width_probability=item.interval.half_width,
        )
        return ProbabilityValue(
            successes=item.successes, trials=item.trials, probability=item.probability,
            interval=interval, precision_reached=item.precision_reached,
        )

    def _team_probabilities(self, result: MonteCarloPrecisionResult):
        return tuple(
            TeamProbabilityResult(
                team_id=team.team_id,
                championship=self._probability(team.championship),
                playoff_qualification=self._probability(team.playoff_qualification),
                final_placements=tuple(
                    PlacementProbability(placement=item.placement, estimate=self._probability(item))
                    for item in team.final_placements
                ),
            ) for team in result.teams
        )

    def run_projected_baseline(
self, request: ProjectedBaselineRequest, *, observed_lineup: bool = False
    ) -> ProjectedBaselineResult:
        from fantasy_football.app.projected_baseline import project_baseline

        loaded = self._load(request.snapshot)
        self._require_season(loaded.snapshot)
        if request.canonical_sha256 != loaded.metadata.canonical_sha256:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The snapshot content differs from the analysis selection.",
            )
        from fantasy_football.automatic_rosters import AutomaticRosterError
        from fantasy_football.current_week import CurrentWeekEvidenceError
        from fantasy_football.partial_week import PartialWeekError
        from fantasy_football.season_simulator import SeasonSimulationError

        try:
            result = project_baseline(loaded, request, observed_lineup=observed_lineup)
        except CurrentWeekEvidenceError as exc:
            raise ApplicationServiceError(
                "current_week_evidence_unresolved", "unsupported_configuration", str(exc)
            ) from exc
        except (SeasonSimulationError, PartialWeekError, AutomaticRosterError) as exc:
            raise ApplicationServiceError(
                "engine_request_rejected", "unsupported_configuration", str(exc)
            ) from exc
        if observed_lineup and result.status != "complete":
            raise ApplicationServiceError(
                "engine_request_rejected", "unsupported_configuration",
                "The observed-lineup projection is incomplete. " + " ".join(result.unresolved_capabilities),
            )
        return result

    def run_projected_scenario(self, request: ProjectedScenarioRequest) -> ProjectedScenarioResult:
        from fantasy_football.app.projected_baseline import (
            prepare_projection_request,
            projected_season_result,
        )
        from fantasy_football.automatic_rosters import AutomaticRosterError
        from fantasy_football.current_week import CurrentWeekEvidenceError
        from fantasy_football.partial_week import PartialWeekError
        from fantasy_football.projected_season import compare_projected_scenario
        from fantasy_football.season_simulator import SeasonSimulationError

        loaded = self._load(request.snapshot)
        self._require_season(loaded.snapshot)
        digest = loaded.metadata.canonical_sha256
        if request.canonical_sha256 != digest:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The snapshot content differs from the analysis selection.",
            )
        try:
            with validated_snapshot(loaded.snapshot):
                trades = _requested_trade_timeline(loaded, request.scenario)
                inputs = prepare_projection_request(loaded, request, observed_lineup=bool(trades))
                baseline, hypothetical, completed = compare_projected_scenario(
                    inputs, _manual_scenario(request.scenario), trades=trades,
                )
        except EffectiveTradeError as exc:
            raise ApplicationServiceError(
                "partial_week_trade_timing_unresolved", "unsupported_configuration", str(exc)
            ) from exc
        except CurrentWeekEvidenceError as exc:
            raise ApplicationServiceError(
                "current_week_evidence_unresolved", "unsupported_configuration", str(exc)
            ) from exc
        except (SeasonSimulationError, PartialWeekError, AutomaticRosterError) as exc:
            raise ApplicationServiceError(
                "engine_request_rejected", "unsupported_configuration", str(exc)
            ) from exc

        return ProjectedScenarioResult(
            scenario_id=request.scenario.scenario_id,
            timeline=trades,
            explicit_changes=request.scenario.changes,
            forced_drops=completed.forced_drops if completed else (),
            automatic_additions=completed.automatic_additions if completed else (),
            baseline=projected_season_result(digest, inputs, *baseline),
            hypothetical=projected_season_result(digest, inputs, *hypothetical),
            baseline_final_roster=baseline[0].final_evolving_state.roster_entries,
            hypothetical_final_roster=hypothetical[0].final_evolving_state.roster_entries,
        )

    @staticmethod
    def _require_season(snapshot: LeagueSnapshot) -> None:
        from fantasy_football.canonical.lifecycle import season_blocker

        blocker = season_blocker(snapshot)
        if blocker:
            raise ApplicationServiceError("season_continuation_unsupported", "unsupported_configuration",
                                          blocker, snapshot_id=snapshot.snapshot_id)

    @staticmethod
    def validate_baseline_scoring_boundary(
        request: BaselineAnalysisRequest, snapshot: LeagueSnapshot
    ) -> None:
        ApplicationService._require_season(snapshot)
        live = snapshot.live_scoring
        if (
            live is None
            or live.partial_week_simulation_required
            or request.simulation.use_observed_current_week_lineup
            or has_safe_v1_boundary(
                live,
                authoritative_current_matchup_period_scoring_weeks=(
                    authoritative_current_matchup_period_scoring_weeks(snapshot)
                ),
            )
        ):
            return
        raise ApplicationServiceError(
            "baseline_scoring_boundary_unavailable",
            "unsupported_configuration",
            "This snapshot does not support the projected season scoring boundary. "
            "Turn off Match projected season policies to use the observed current-week "
            "lineup, or refresh the league snapshot.",
            snapshot_id=snapshot.snapshot_id,
        )

    def run_baseline(
        self, request: BaselineAnalysisRequest, *,
        parallel_execution: ParallelExecutionConfiguration | None = None,
        stop_requested: Callable[[], bool] | None = None,
    ) -> BaselineAnalysisResult:
        loaded = self._load(request.snapshot)
        self.validate_baseline_scoring_boundary(request, loaded.snapshot)
        initial_state = self.baseline_overflow_initial_state(loaded, request)
        simulation = self._simulation(request.simulation, loaded=loaded, initial_state=initial_state)
        precision = self._precision(request.precision)
        self._validate_precision_paths(simulation, precision)
        model = self._model(request.outcome_model)
        with baseline_configuration_fingerprint_scope(loaded.snapshot, simulation, model):
            result = run_monte_carlo_to_precision(
                loaded.snapshot, simulation, model, precision,
                parallel_execution=parallel_execution,
                stop_requested=stop_requested,
                isolate_single_worker=parallel_execution is not None,
            )
        return BaselineAnalysisResult(
            provenance=self._provenance(
                loaded, result.batch, request,
                _sha256((result.analysis_sha256, result.batch.simulation_config_sha256)),
            ),
            precision_config_sha256=result.precision_config_sha256,
            stopping_reason=result.stopping_reason.value,
            league_wide_precision_reached=result.league_wide_precision_reached,
            requested_paths=result.requested_paths,
            completed_paths=result.completed_paths,
            incomplete_paths=result.incomplete_paths,
            teams=self._team_probabilities(result),
            incomplete_capabilities=result.incomplete_capabilities,
            limitations=result.limitations,
        )

    @staticmethod
    def _paired(item) -> PairedMetricResult:
        return PairedMetricResult(
            baseline_probability=item.baseline_probability,
            scenario_probability=item.scenario_probability,
            difference_probability_points=item.difference,
            improved_paths=item.improved_paths,
            worsened_paths=item.worsened_paths,
            unchanged_paths=item.unchanged_paths,
            interval_lower_probability_points=item.interval.lower,
            interval_upper_probability_points=item.interval.upper,
        )

    @staticmethod
    def _validated_timed_trade_state(loaded, request, scenario, simulation, trades):
        if simulation.partial_week is None:
            raise EffectiveTradeError(
                "A timed trade requires a verified current-week snapshot."
            )
        state = initialize_evolving_state(
            loaded.snapshot, scoring_week=loaded.snapshot.first_simulation_week,
            ir_policy=IRPolicy(request.simulation.ir_policy),
            _allow_observed_bench_overflow=True,
        )
        prepare_manual_transaction(
            loaded.snapshot, state, scenario, trades=trades,
            observed_evidence=simulation.partial_week.evidence,
        )
        return state

    def run_manual_scenario(
        self, request: ManualScenarioRequest
    ) -> ManualScenarioResult:
        if request.mixed_plan is not None:
            raise ApplicationServiceError("mixed_plan_background_required", "invalid_request",
                                          "Mixed plan analysis requires explicit background admission.")
        loaded = self._load(request.snapshot)
        self._require_season(loaded.snapshot)
        if not request.scenario.effective_trades:
            state = initialize_evolving_state(
                loaded.snapshot, scoring_week=loaded.snapshot.first_simulation_week,
                ir_policy=IRPolicy(request.simulation.ir_policy),
            )
        simulation_input = request.simulation
        trades = ()
        if request.scenario.effective_trades:
            simulation_input = simulation_input.model_copy(
                update={"use_observed_current_week_lineup": True}
            )
            try:
                trades = _requested_trade_timeline(loaded, request.scenario)
            except EffectiveTradeError as exc:
                raise ApplicationServiceError(
                    "partial_week_trade_timing_unresolved",
                    "unsupported_configuration",
                    str(exc),
                ) from exc
        try:
            simulation = self._simulation(simulation_input, loaded=loaded)
        except ApplicationServiceError as exc:
            if not trades or exc.code != "current_week_evidence_unresolved":
                raise
            scheduled = ", ".join(str(trade.scoring_week) for trade in trades)
            raise ApplicationServiceError(
                exc.code,
                exc.category,
                f"Trade timing verified for scoring week(s) {scheduled}. "
                f"Season simulation unavailable: {exc}",
                effective_scoring_weeks=scheduled,
            ) from exc
        if (
            simulation.partial_week is not None
            and request.scenario.changes
            and not request.scenario.effective_trades
        ):
            raise ApplicationServiceError(
                "partial_week_trade_timing_unresolved",
                "unsupported_configuration",
                "This snapshot requires observed current-week lineups. Trade timing "
                "permission is unresolved, so roster changes cannot be applied to "
                "the observed week.",
            )
        precision = self._precision(request.precision)
        self._validate_precision_paths(simulation, precision)
        scenario = _manual_scenario(request.scenario)
        if request.scenario.effective_trades:
            try:
                state = self._validated_timed_trade_state(loaded, request, scenario, simulation, trades)
            except ValueError as exc:
                raise ApplicationServiceError(
                    "partial_week_trade_timing_unresolved",
                    "unsupported_configuration",
                    str(exc),
                ) from exc
            try:
                result = evaluate_effective_trade_plan(
                    loaded.snapshot,
                    state,
                    scenario.scenario_id,
                    simulation,
                    self._model(request.outcome_model),
                    precision,
                    trades,
                    baseline=self._trade_baselines,
                )
            except ValueError as exc:
                if not isinstance(exc.__cause__, EffectiveTradeError):
                    raise
                raise ApplicationServiceError(
                    "partial_week_trade_timing_unresolved",
                    "unsupported_configuration",
                    str(exc.__cause__),
                ) from exc
        else:
            result = evaluate_manual_scenario(
                loaded.snapshot,
                state,
                scenario,
                simulation,
                self._model(request.outcome_model),
                precision,
            )
        return self._manual_scenario_result(loaded, request, result)

    def _manual_scenario_result(self, loaded, request, result) -> ManualScenarioResult:
        teams = tuple(
            TeamScenarioResult(
                team_id=team.team_id,
                championship=self._paired(team.championship),
                playoff_qualification=self._paired(team.playoff_qualification),
                final_placements=tuple((item.placement, self._paired(item))
                                       for item in team.final_placements),
            ) for team in result.teams
        )
        lineup_explanations = tuple(
            TeamLineupResult(
                team_id=item.team_id,
                changed_scoring_weeks=item.changed_scoring_weeks,
                weeks=tuple(WeeklyLineupResult(
                    scoring_week=week.scoring_week,
                    baseline_starter_player_ids=week.baseline_starter_player_ids,
                    hypothetical_starter_player_ids=week.hypothetical_starter_player_ids,
                    baseline_bench_player_ids=week.baseline_bench_player_ids,
                    hypothetical_bench_player_ids=week.hypothetical_bench_player_ids,
                    baseline_reserve_player_ids=week.baseline_reserve_player_ids,
                    hypothetical_reserve_player_ids=week.hypothetical_reserve_player_ids,
                    baseline_projected_points=week.baseline_projected_points,
                    hypothetical_projected_points=week.hypothetical_projected_points,
                    projected_points_difference=week.projected_points_difference,
                    baseline_vacancy_count=week.baseline_vacancy_count,
                    hypothetical_vacancy_count=week.hypothetical_vacancy_count,
                ) for week in item.weeks),
            ) for item in result.lineup_explanations
        )
        return ManualScenarioResult(
            provenance=self._provenance(
                loaded, result.hypothetical.batch, request, result.comparison_sha256
            ),
            scenario_id=result.scenario.scenario_id,
            scenario_sha256=result.scenario.scenario_sha256,
            precision_config_sha256=result.baseline.precision_config_sha256,
            baseline_simulation_config_sha256=result.baseline.simulation_config_sha256,
            hypothetical_simulation_config_sha256=result.hypothetical.simulation_config_sha256,
            baseline_engine_run_identity_sha256=result.baseline.run_identity_sha256,
            hypothetical_engine_run_identity_sha256=result.hypothetical.run_identity_sha256,
            matched_path_count=result.matched_path_count,
            affected_team_ids=result.scenario.affected_team_ids,
            forced_drop_player_ids=tuple(
                item.player_id for item in result.scenario.forced_drops
            ),
            automatic_addition_player_ids=tuple(
                item.player_id for item in result.scenario.automatic_additions
            ),
            teams=teams,
            lineup_explanations=lineup_explanations,
            mixed_plan=request.mixed_plan,
            assumptions=(
                result.assumptions + result.scenario.assumptions
                if request.scenario.effective_trades or request.mixed_plan is not None
                else result.assumptions
            ),
        )

    def run_projected_opportunities(
        self, request: ProjectedOpportunityRequest
    ) -> ProjectedOpportunityResult:
        from fantasy_football.app.projected_baseline import (
            prepare_projection_request,
            projected_season_result,
        )
        from fantasy_football.automatic_rosters import AutomaticRosterError
        from fantasy_football.current_week import CurrentWeekEvidenceError
        from fantasy_football.partial_week import PartialWeekError
        from fantasy_football.projected_opportunities import (
            evaluate_projected_opportunities,
        )
        from fantasy_football.season_simulator import SeasonSimulationError

        loaded = self._load(request.snapshot)
        self._require_season(loaded.snapshot)
        digest = loaded.metadata.canonical_sha256
        if request.canonical_sha256 != digest:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The snapshot content differs from the analysis selection.",
            )
        snapshot = loaded.snapshot
        team, counterparty = request.requesting_team_id, request.counterparty_team_id
        pools = tuple(
            tuple(row.player_id for row in snapshot.roster_entries if row.team_id == team_id)
            for team_id in (team, counterparty)
        )
        if team == counterparty or not all(pools) or len(pools[0]) * len(pools[1]) > 400:
            raise ApplicationServiceError(
                "projected_search_scope_unsupported", "invalid_request",
                "Choose two different rostered teams with at most 400 possible one-for-one exchanges.",
            )
        config = UnifiedActionSearchConfiguration(
            team, (ActionFamily.TRADE,), (ActionOrdering.STANDALONE_TRADE,),
            counterparty_team_ids=(counterparty,), tradeable_player_ids=pools[0] + pools[1],
            trade_shapes=(TradeShape(1, 1),), waiver_boundary=WaiverBoundaryPolicy(request.waiver_boundary),
            maximum_completed_paths=6,
        )
        responses = tuple(item.response for item in loaded.raw_sources)
        deadline = monotonic() + 10
        try:
            with validated_snapshot(snapshot):
                inputs = prepare_projection_request(
                    loaded, request, observed_lineup=snapshot.live_scoring is not None,
                )
                search = evaluate_projected_opportunities(
                    inputs, responses, config, should_stop=lambda: monotonic() >= deadline,
                )
        except CurrentWeekEvidenceError as exc:
            raise ApplicationServiceError(
                "current_week_evidence_unresolved", "unsupported_configuration", str(exc)
            ) from exc
        except (SeasonSimulationError, PartialWeekError, AutomaticRosterError) as exc:
            raise ApplicationServiceError(
                "engine_request_rejected", "unsupported_configuration", str(exc)
            ) from exc

        def season(output):
            return ProjectedOpportunitySeason(
                season=projected_season_result(digest, inputs, *output),
                final_roster=output[0].final_evolving_state.roster_entries,
            )

        return ProjectedOpportunityResult(
            snapshot_id=request.snapshot.snapshot_id, canonical_sha256=digest,
            configuration_sha256=search.configuration_sha256,
            generated_candidates=search.generated_candidates,
            candidate_coverage_complete=search.coverage_complete,
            evaluation_coverage_complete=search.evaluation_complete,
            truncation_reason=search.truncation_reason,
            baseline=season(search.baseline) if search.baseline is not None else None,
            evaluations=tuple(season(output) for output in search.evaluations),
            candidates=tuple(
                ProjectedOpportunityCandidate(
                    candidate_id=item.candidate.candidate_id, actions=item.candidate.actions,
                    completed_state_sha256=item.candidate.completed_state_sha256,
                    timeline=item.timeline,
                    explicit_changes=tuple(
                        {"player_id": move.player_id, "from_team_id": move.from_team_id, "to_team_id": move.to_team_id}
                        for move in item.candidate.scenario.changes
                    ),
                    forced_drops=item.candidate.completed.forced_drops if item.candidate.completed else (),
                    automatic_additions=item.candidate.completed.automatic_additions if item.candidate.completed else (),
                    caveats=item.candidate.caveats,
                    evaluation_index=item.evaluation_index, limitation=item.limitation,
                )
                for item in search.candidates
            ),
        )

    @staticmethod
    def _verified_pregame_overflow_state(
        loaded: LoadedSnapshot, ir_policy: IRPolicy,
    ) -> EvolvingLeagueState:
        from fantasy_football.current_week import (
            CurrentWeekEvidenceError,
            build_current_week_input,
        )
        from fantasy_football.observed_overflow import VERIFIED_PREGAME_OVERFLOW
        from fantasy_football.partial_week import LockState

        snapshot = loaded.snapshot
        if (
            snapshot.live_scoring is None
            or snapshot.live_scoring.current_scoring_period != snapshot.first_simulation_week
            or snapshot.live_scoring.partial_week_simulation_required
            or not has_safe_v1_boundary(
                snapshot.live_scoring,
                authoritative_current_matchup_period_scoring_weeks=(
                    authoritative_current_matchup_period_scoring_weeks(snapshot)
                ),
            )
        ):
            raise CurrentWeekEvidenceError("The analysis requires a verified, unlocked pregame boundary.")
        current = build_current_week_input(
            snapshot, tuple(source.response for source in loaded.raw_sources)
        )
        if any(row.lock_state is not LockState.VERIFIED_CHANGEABLE for row in current.evidence.lineups):
            raise CurrentWeekEvidenceError("At least one observed roster assignment has a locked or unverified player.")
        state = initialize_evolving_state(
            snapshot, scoring_week=snapshot.first_simulation_week,
            ir_policy=ir_policy, _allow_observed_bench_overflow=True,
        )
        return replace(state, assumption_ids=state.assumption_ids + (VERIFIED_PREGAME_OVERFLOW,))

    def baseline_overflow_initial_state(
        self, loaded: LoadedSnapshot, request: BaselineAnalysisRequest,
    ) -> EvolvingLeagueState | None:
        from fantasy_football.current_week import CurrentWeekEvidenceError
        from fantasy_football.observed_overflow import observed_bench_overflow_teams

        snapshot = loaded.snapshot
        live = snapshot.live_scoring
        if (
            request.simulation.use_observed_current_week_lineup
            or (live is not None and live.partial_week_simulation_required)
            or not observed_bench_overflow_teams(snapshot)
        ):
            return None
        try:
            return self._verified_pregame_overflow_state(loaded, IRPolicy(request.simulation.ir_policy))
        except CurrentWeekEvidenceError as exc:
            raise ApplicationServiceError(
                "baseline_observed_overflow_unverified", "unsupported_configuration",
                f"This snapshot preserves an ESPN-observed bench overflow. {exc}",
                snapshot_id=request.snapshot.snapshot_id,
            ) from exc

    def baseline_overflow_identity(
        self, loaded: LoadedSnapshot, request: BaselineAnalysisRequest,
        state: EvolvingLeagueState | None,
    ) -> tuple[str, str, str] | None:
        from fantasy_football.monte_carlo import (
            monte_carlo_run_identity,
            simulation_configuration_fingerprint,
        )
        from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint

        if state is None:
            return None
        simulation = self._simulation(request.simulation, loaded=loaded, initial_state=state)
        model = self._model(request.outcome_model)
        with baseline_configuration_fingerprint_scope(loaded.snapshot, simulation, model):
            return (
                simulation_configuration_fingerprint(loaded.snapshot, simulation, model),
                monte_carlo_run_identity(loaded.snapshot, simulation, model),
                precision_configuration_fingerprint(self._precision(request.precision)),
            )

    def _action_search_state(self, loaded, request: ActionSearchRequest):
        """Resolve the existing initial state and standalone overflow permission."""
        from fantasy_football.observed_overflow import (
            observed_bench_overflow_teams,
        )

        self._require_season(loaded.snapshot)
        overflow_teams = observed_bench_overflow_teams(loaded.snapshot)
        candidate = request.candidate_search
        if overflow_teams:
            from fantasy_football.current_week import CurrentWeekEvidenceError

            try:
                if (
                    set(candidate.action_families) != {"acquisition"}
                    or set(candidate.action_orderings) != {"standalone_acquisition"}
                ):
                    raise CurrentWeekEvidenceError("Only standalone acquisitions are supported for this snapshot.")
                if request.simulation.use_observed_current_week_lineup:
                    raise CurrentWeekEvidenceError("The search requires a verified, unlocked pregame boundary.")
                state = self._verified_pregame_overflow_state(loaded, IRPolicy(request.simulation.ir_policy))
            except CurrentWeekEvidenceError as exc:
                raise ApplicationServiceError(
                    "action_search_observed_overflow_unsupported", "unsupported_configuration",
                    f"This snapshot preserves an ESPN-observed bench overflow. {exc}",
                    snapshot_id=request.snapshot.snapshot_id,
                ) from exc
        else:
            state = initialize_evolving_state(
                loaded.snapshot, scoring_week=loaded.snapshot.first_simulation_week,
                ir_policy=IRPolicy(request.simulation.ir_policy),
            )
        return state, overflow_teams

    def check_focused_acquisition(
        self, check: FocusedAcquisitionCheckRequest,
    ) -> FocusedAcquisitionCheck:
        """Verify a saved add/drop draft without evaluating or submitting a run."""
        from fantasy_football.acquisition_candidates import (
            AcquisitionCandidateError,
            ImmediateAcquisitionSearchConfiguration,
            enumerate_immediate_acquisition_candidates,
        )
        from fantasy_football.evolving_state import TransactionStateError

        request = check.analysis
        selection = request.candidate_search
        drops = selection.eligible_drop_player_ids
        if (
            not selection.exact_standalone_acquisition
            or selection.action_families != ("acquisition",)
            or selection.action_orderings != ("standalone_acquisition",)
            or len(selection.acquisition_player_ids) != 1
            or drops is None or len(drops) > 1
            or selection.protected_player_ids
            or request.simulation.use_observed_current_week_lineup
        ):
            raise ApplicationServiceError(
                "focused_acquisition_scope_unsupported", "unsupported_configuration",
                "Check one standalone acquisition with at most one nominated drop.",
            )
        loaded = self._load(request.snapshot)
        snapshot = loaded.snapshot
        digest = loaded.metadata.canonical_sha256
        latest = self.dependencies.store.newest_metadata(snapshot.league_id, snapshot.season)
        if digest != check.canonical_sha256:
            raise ApplicationServiceError(
                "snapshot_identity_mismatch", "invalid_request",
                "The saved roster does not match this acquisition draft.",
            )
        if latest is None or (latest.snapshot_id, latest.canonical_sha256) != (snapshot.snapshot_id, digest):
            raise ApplicationServiceError(
                "focused_acquisition_source_stale", "unsupported_configuration",
                "This draft uses earlier saved evidence. Select the latest saved snapshot and check the move again.",
            )
        live = snapshot.live_scoring
        if live is not None and (
            live.partial_week_simulation_required
            or live.supported_simulation_week != snapshot.first_simulation_week
            or not has_safe_v1_boundary(
                live, authoritative_current_matchup_period_scoring_weeks=(
                    authoritative_current_matchup_period_scoring_weeks(snapshot)
                ),
            )
        ):
            raise ApplicationServiceError(
                "partial_week_action_search_unsupported", "unsupported_configuration",
                "Acquisition analysis requires a supported full-week start for this snapshot.",
            )
        add = selection.acquisition_player_ids[0]
        try:
            state, _ = self._action_search_state(loaded, request)
            enumeration = enumerate_immediate_acquisition_candidates(
                snapshot, state, ImmediateAcquisitionSearchConfiguration(
                    selection.requesting_team_id, (add,), drops,
                    include_add_only=not drops,
                    include_drop_and_add=bool(drops),
                    acquisition_status_filter=(
                        None if selection.acquisition_status_filter is None else tuple(
                            AcquisitionAvailability(item) for item in selection.acquisition_status_filter
                        )
                    ),
                    waiver_boundary=WaiverBoundaryPolicy(selection.waiver_boundary),
                ),
            )
        except (AcquisitionCandidateError, TransactionStateError) as exc:
            # ApplicationServiceError is also a ValueError, so catch only
            # the named state and enumeration failures here.
            raise ApplicationServiceError(
                "focused_acquisition_unsupported", "unsupported_configuration", str(exc),
            ) from exc
        options = tuple(
            FocusedAcquisitionOption(
                dropped_player_id=item.dropped_player_id,
                destination_slot_id=item.destination_slot_id,
                disposition=item.disposition.value,
                reason=item.rejection_reason,
                assumptions=(*item.required_assumptions, *item.unresolved_evidence, *item.execution_caveats),
            ) for item in enumeration.candidates
        )
        if not options:
            options = tuple(
                FocusedAcquisitionOption(
                    dropped_player_id=drop, destination_slot_id=None,
                    disposition="unresolved",
                    reason=(
                        enumeration.coverage.player_exclusions[0].reason
                        if enumeration.coverage.player_exclusions
                        else "The saved evidence contains no supported destination for this selection."
                    ),
                ) for drop in (drops or (None,))
            )
        return FocusedAcquisitionCheck(
            snapshot=SnapshotSelector(snapshot_id=snapshot.snapshot_id, league_id=snapshot.league_id, season=snapshot.season),
            canonical_sha256=digest, requesting_team_id=selection.requesting_team_id,
            acquired_player_id=add,
            request_sha256=hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest(),
            build=self.build, options=options,
        )

    def run_action_search(
        self,
        request: ActionSearchRequest,
        *,
        enforce_synchronous_policy: bool = True,
        progress_observer=None,
        stop_requested=None,
        candidate_observer=None,
    ) -> ActionSearchResult:
        if enforce_synchronous_policy:
            self._validate_synchronous_search_resources(request)
        loaded = self._load(request.snapshot)
        from fantasy_football.observed_overflow import overflow_scoring_scope

        state, overflow_teams = self._action_search_state(loaded, request)
        candidate = request.candidate_search
        candidate_config = UnifiedActionSearchConfiguration(
            requesting_team_id=candidate.requesting_team_id,
            action_families=tuple(ActionFamily(item) for item in candidate.action_families),
            action_orderings=tuple(ActionOrdering(item) for item in candidate.action_orderings),
            counterparty_team_ids=candidate.counterparty_team_ids,
            tradeable_player_ids=candidate.tradeable_player_ids,
            acquisition_player_ids=candidate.acquisition_player_ids,
            eligible_drop_player_ids=candidate.eligible_drop_player_ids,
            trade_shapes=tuple(TradeShape(item.outgoing_count, item.incoming_count)
                               for item in candidate.trade_shapes),
            minimum_trade_chain_length=candidate.minimum_trade_chain_length,
            maximum_trade_chain_length=candidate.maximum_trade_chain_length,
            maximum_total_action_count=candidate.maximum_total_action_count,
            acquisition_status_filter=None if candidate.acquisition_status_filter is None else tuple(
                AcquisitionAvailability(item) for item in candidate.acquisition_status_filter
            ),
            waiver_boundary=WaiverBoundaryPolicy(candidate.waiver_boundary),
            protected_player_ids=candidate.protected_player_ids,
            exact_standalone_acquisition=candidate.exact_standalone_acquisition,
        )
        sampling = request.sampling
        search_config = SearchOrchestrationConfiguration(
            candidate_search=candidate_config,
            evaluation_mode=SearchEvaluationMode(request.evaluation_mode),
            sampling=ProgressiveSamplingConfiguration(
                sampling.confidence_level,
                sampling.target_paired_half_width_probability_points,
                sampling.initial_paths,
                sampling.refinement_batch_paths,
                sampling.maximum_paths_per_state,
                sampling.minimum_finalist_states,
                sampling.unique_state_evaluation_budget,
            ),
            resources=SearchResourceConfiguration(
                execution_mode=SearchExecutionMode(request.resources.execution_mode),
                worker_count=request.resources.worker_count,
                maximum_in_flight_states=request.resources.maximum_in_flight_states,
                paths_per_worker_task=request.resources.paths_per_worker_task,
                queue_capacity=request.resources.queue_capacity,
                candidate_limit=request.resources.candidate_limit,
                evaluation_state_limit=request.resources.evaluation_state_limit,
                simulation_path_budget=request.resources.simulation_path_budget,
                wall_clock_seconds=request.resources.wall_clock_seconds,
                index_page_size=request.resources.index_page_size,
            ),
            preflight=SearchPreflightConfiguration(enabled=False),
        )
        simulation = self._simulation(
            request.simulation, loaded=loaded, initial_state=state if overflow_teams else None,
        )
        try:
            # Parent-side lineup explanations also read the verified initial rows.
            with overflow_scoring_scope(loaded.snapshot, overflow_teams):
                result = execute_search_orchestration(
                    loaded.snapshot, state, search_config, simulation,
                    self._model(request.outcome_model),
                    progress_observer=progress_observer,
                    stop_requested=stop_requested,
                )
        except PartialWeekInitialRosterError as exc:
            raise ApplicationServiceError(
                "partial_week_action_search_unsupported",
                "unsupported_configuration",
                "Opportunity Explorer evaluates completed actions as starting roster edits, "
                "which this partial-week simulation cannot use. Use Trade Lab for a specific "
                "trade with verified timing, or use a snapshot with a supported full-week "
                "simulation start for Opportunity Explorer.",
            ) from exc
        try:
            coverage = result.enumeration.coverage
            if candidate_observer is not None:
                raw_by_id = (
                    {item.candidate_id: item for item in result.enumeration.candidates}
                    if result.result_index is None else None
                )
                for item in result.iter_candidates():
                    raw = (
                        raw_by_id[item.candidate_id]
                        if raw_by_id is not None
                        else result.result_index.get_candidate(item.candidate_id)
                    )
                    candidate_observer(item, raw, result)
            returned = tuple(islice(result.iter_candidates(), request.response_candidate_limit))
            provenance = self._provenance(
                loaded, _SyntheticBatch(simulation, self._model(request.outcome_model), loaded),
                request, result.run_sha256,
            )
            return ActionSearchResult(
                provenance=provenance,
                search_run_sha256=result.run_sha256,
                candidate_configuration_sha256=result.enumeration.configuration_sha256,
                stop_reason=result.stop_reason.value,
                coverage=SearchCoverageResult(
                    generated_candidates=coverage.generated_path_count,
                    retained_candidates=coverage.retained_path_count,
                    unique_completed_states=coverage.unique_completed_state_count,
                    returned_candidates=len(returned),
                    response_truncated=coverage.retained_path_count > len(returned),
                    candidate_coverage_complete=result.candidate_coverage_complete,
                    evaluation_coverage_complete=result.evaluation_coverage_complete,
                    statistical_precision_complete=result.statistical_precision_complete,
                    ranking_resolved=result.ranking_resolved,
                ),
                candidates=tuple(CandidateSummary(
                    candidate_id=item.candidate_id,
                    completed_state_sha256=item.completed_state_sha256,
                    ordering=str(item.ordering),
                    transaction_authorization=str(item.execution_status),
                    acquisition_condition=str(item.acquisition_status),
                    evaluated_paths=item.evaluated_paths,
                    requester_championship_difference_probability_points=(
                        item.requester_championship_difference
                    ),
                    statistically_competitive=item.statistically_competitive,
                    precision_reached=item.precision_reached,
                    caveats=item.execution_caveats,
                ) for item in returned),
                wall_clock_overrun_seconds=result.wall_clock_overrun_seconds,
            )
        finally:
            result.close()


class _SyntheticBatch:
    """Identity-only adapter for a valid zero-candidate search result."""

    def __init__(self, simulation, model, loaded):
        from fantasy_football.monte_carlo import (
            monte_carlo_run_identity,
            simulation_configuration_fingerprint,
        )
        self.simulation_config_sha256 = simulation_configuration_fingerprint(
            loaded.snapshot, simulation, model
        )
        self.run_identity_sha256 = monte_carlo_run_identity(loaded.snapshot, simulation, model)
        self.model_id = model.model_id
        self.model_parameters = model.parameters
        self.master_seed = simulation.master_seed
        self.path_indices = simulation.path_indices
        self.requested_paths = simulation.path_count

def _saved_championship_structure(snapshot: LeagueSnapshot) -> SavedChampionshipStructure | None:
    """Expose the imported calendar and supported fixed routing without seeding teams."""
    from fantasy_football.canonical.model import MatchupPhase
    from fantasy_football.postseason import PostseasonError, generate_championship_graph

    rules = snapshot.rules.championship
    if not rules.enabled:
        return None
    from fantasy_football.canonical.lifecycle import championship_calendar
    calendar, configured = championship_calendar(snapshot)
    periods = {
        period.matchup_period_id: period.scoring_weeks
        for period in calendar
        if period.phase is MatchupPhase.POSTSEASON
    }
    rounds = sorted(configured, key=lambda row: row.round_number)
    graph = None
    if (
        rules.reseed is False
        and rules.qualifier_count >= 2
        and [row.round_number for row in rounds] == list(range(1, len(rounds) + 1))
        and len({row.matchup_period_id for row in rounds}) == len(rounds)
        and all(periods.get(row.matchup_period_id) for row in rounds)
    ):
        try:
            graph = generate_championship_graph(
                tuple(range(1, rules.qualifier_count + 1)), len(rounds),
            )
        except PostseasonError:
            # A valid imported league can have a bracket shape the fixed graph does not support.
            pass
    return SavedChampionshipStructure(
        routing="fixed" if graph is not None else "unavailable",
        rounds=tuple(
            ProjectedChampionshipRound(
                round_number=row.round_number, matchup_period_id=row.matchup_period_id,
                scoring_weeks=periods.get(row.matchup_period_id, ()),
                nodes=tuple(node for node in graph.nodes if node.round_number == row.round_number)
                if graph is not None else (),
            )
            for row in rounds
        ),
    )
