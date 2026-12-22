"""Read-only evidence boundary for the proposed fixed-lineup weekly matchup forecast."""

from dataclasses import dataclass
from datetime import UTC, datetime

from ..canonical.model import (
    LeagueSnapshot,
    MatchupPhase,
    ProjectionClass,
    SlotKind,
)
from ..current_week import build_current_week_input
from ..monte_carlo import (
    MonteCarloPartialWeekInput,
    _partial_week_draws,
    _scenario_digest,
    _validate_partial_week_sampling,
)
from ..partial_week import compose_partial_week_scores
from ..snapshot_store import LoadedSnapshot
from ..season_simulator import (
    DeterministicScoreScenario,
    _partial_week_lineups,
    _validate_scenario,
)
from ..weekly_engine import (
    MatchupOutcome,
    WeeklyEngineError,
    _allow_tied_matchup,
    _regular_matchups,
    initialize_standings,
    resolve_regular_season_week,
)
from .contracts import SnapshotSelector, WeeklyStarter
from .service import ApplicationService, ApplicationServiceError


@dataclass(frozen=True, slots=True)
class WeeklyMatchupEvidence:
    snapshot_id: str
    canonical_sha256: str
    league_id: int
    season: int
    scoring_week: int
    matchup_period_id: int
    matchup_id: int
    home_team_id: int
    away_team_id: int
    home_starters: tuple[WeeklyStarter, ...]
    away_starters: tuple[WeeklyStarter, ...]
    retrieved_at_utc: datetime
    as_of_utc: datetime
    first_starter_kickoff_utc: datetime


def assess_weekly_matchup(
    service: ApplicationService,
    selector: SnapshotSelector,
    *,
    matchup_period_id: int,
    matchup_id: int,
    as_of_utc: datetime,
) -> WeeklyMatchupEvidence:
    """Verify the proposed pregame envelope without drawing paths or committing a result."""
    return _assess_loaded_weekly_matchup(
        service, service._load(selector), matchup_period_id=matchup_period_id,
        matchup_id=matchup_id, as_of_utc=as_of_utc,
    )


def _assess_loaded_weekly_matchup(
    service: ApplicationService,
    loaded: LoadedSnapshot,
    *,
    matchup_period_id: int,
    matchup_id: int,
    as_of_utc: datetime,
) -> WeeklyMatchupEvidence:
    def unavailable(reason: str, message: str) -> ApplicationServiceError:
        return ApplicationServiceError(
            reason,
            "unsupported_configuration",
            message,
            snapshot_id=loaded.metadata.snapshot_id,
            matchup_period_id=matchup_period_id,
            matchup_id=matchup_id,
        )

    snapshot = loaded.snapshot
    week = snapshot.first_simulation_week
    if as_of_utc.utcoffset() is None or as_of_utc < snapshot.retrieval_finished_at_utc:
        raise unavailable(
            "weekly_matchup_cutoff_unverified",
            "The forecast cutoff must be timezone-aware and no earlier than source retrieval.",
        )
    period = next(
        (
            row
            for row in snapshot.matchup_periods
            if row.matchup_period_id == matchup_period_id
        ),
        None,
    )
    if (
        period is None
        or period.phase is not MatchupPhase.REGULAR
        or period.scoring_weeks != (week,)
    ):
        raise unavailable(
            "weekly_matchup_period_unsupported",
            "Only the saved single-week regular-season matchup period is supported.",
        )
    try:
        period_matchups = _regular_matchups(snapshot, week)
    except WeeklyEngineError as exc:
        raise unavailable("weekly_matchup_pairing_unverified", str(exc)) from exc
    participants = tuple(
        team_id
        for row in period_matchups
        for team_id in (row.home_team_id, row.away_team_id)
    )
    matches_by_id = {row.matchup_id: row for row in period_matchups}
    if len(matches_by_id) != len(period_matchups) or len(set(participants)) != len(
        participants
    ):
        raise unavailable(
            "weekly_matchup_pairing_unverified",
            "The saved period repeats a matchup ID or assigns a team more than once.",
        )
    matchup = matches_by_id.get(matchup_id)
    if matchup is None or matchup.home_team_id is None or matchup.away_team_id is None:
        raise unavailable(
            "weekly_matchup_pairing_unverified",
            "The saved period does not identify one scheduled pairing with two participants.",
        )
    home, away = matchup.home_team_id, matchup.away_team_id
    try:
        _allow_tied_matchup(snapshot)
    except WeeklyEngineError as exc:
        raise unavailable("weekly_matchup_tie_rule_unsupported", str(exc)) from exc

    home_lineup, away_lineup = (
        service._weekly_lineup_from_loaded(loaded, team_id) for team_id in (home, away)
    )
    slots = sum(
        rule.capacity
        for rule in snapshot.rules.lineup_slots
        if rule.kind is SlotKind.STARTER
    )
    player_weeks = {
        row.player_id: row for row in snapshot.player_weeks if row.scoring_week == week
    }
    kickoffs = []
    for team_id, lineup in ((home, home_lineup), (away, away_lineup)):
        if (
            lineup.snapshot_id != loaded.metadata.snapshot_id
            or lineup.canonical_sha256 != loaded.metadata.canonical_sha256
            or lineup.team_id != team_id
            or lineup.scoring_week != week
            or lineup.matchup_period_id != matchup_period_id
            or lineup.retrieval_finished_at_utc != snapshot.retrieval_finished_at_utc
        ):
            raise unavailable(
                "weekly_matchup_lineup_identity_unverified",
                "Verified lineup identity does not match the pairing.",
            )
        if not slots or len(lineup.saved_starters) != slots:
            raise unavailable(
                "weekly_matchup_saved_starters_incomplete",
                "Both saved lineups must fill every starting slot.",
            )
        contexts = {row.player_id: row for row in lineup.player_context}
        for starter in lineup.saved_starters:
            source = player_weeks.get(starter.player_id)
            if source is None or source.projection_class is ProjectionClass.MISSING:
                raise unavailable(
                    "weekly_matchup_starter_projection_unavailable",
                    "A saved starter lacks a supported raw projection.",
                )
            context = contexts.get(starter.player_id)
            kickoff = context.kickoff_utc if context else None
            if kickoff is None:
                raise unavailable(
                    "weekly_matchup_starter_kickoff_unavailable",
                    "A saved starter has no verified scheduled kickoff.",
                )
            kickoffs.append(kickoff)
    first_kickoff = min(kickoffs)
    if as_of_utc >= first_kickoff:
        raise unavailable(
            "weekly_matchup_pregame_cutoff_passed",
            "The saved starter pregame window has closed.",
        )
    return WeeklyMatchupEvidence(
        loaded.metadata.snapshot_id,
        loaded.metadata.canonical_sha256,
        snapshot.league_id,
        snapshot.season,
        week,
        matchup_period_id,
        matchup_id,
        home,
        away,
        home_lineup.saved_starters,
        away_lineup.saved_starters,
        snapshot.retrieval_finished_at_utc,
        as_of_utc.astimezone(UTC),
        first_kickoff,
    )


@dataclass(frozen=True, slots=True)
class FixedLineupOutcomeEvidence:
    matchup: WeeklyMatchupEvidence
    scenario_id: str
    scenario_sha256: str
    home_points: float
    away_points: float
    outcome: MatchupOutcome


def compare_fixed_lineup_scenario(
    service: ApplicationService,
    selector: SnapshotSelector,
    *,
    matchup_period_id: int,
    matchup_id: int,
    as_of_utc: datetime,
    scenario: DeterministicScoreScenario,
) -> FixedLineupOutcomeEvidence:
    """Compare one supplied realization through the existing regular-week scorer.

    This does not attest its draw model or path identity, or admit or publish work.
    """
    evidence = assess_weekly_matchup(
        service,
        selector,
        matchup_period_id=matchup_period_id,
        matchup_id=matchup_id,
        as_of_utc=as_of_utc,
    )
    snapshot, fixed = prepare_fixed_week(service, selector, evidence)
    return score_fixed_week(snapshot, fixed, evidence, scenario)


def prepare_fixed_week(
    service: ApplicationService,
    selector: SnapshotSelector,
    evidence: WeeklyMatchupEvidence,
) -> tuple[LeagueSnapshot, MonteCarloPartialWeekInput]:
    loaded = service._load(selector)
    if loaded.metadata.canonical_sha256 != evidence.canonical_sha256:
        raise WeeklyEngineError(
            "Fixed lineup source changed before scenario evaluation."
        )
    snapshot = loaded.snapshot
    partial = build_current_week_input(
        snapshot, tuple(row.response for row in loaded.raw_sources)
    )
    fixed = MonteCarloPartialWeekInput(partial.evidence, partial.lineup)
    _validate_partial_week_sampling(snapshot, fixed)
    return snapshot, fixed


def score_fixed_week(
    snapshot: LeagueSnapshot,
    fixed: MonteCarloPartialWeekInput,
    evidence: WeeklyMatchupEvidence,
    scenario: DeterministicScoreScenario,
) -> FixedLineupOutcomeEvidence:
    _validate_scenario(snapshot, scenario)
    _, input_values = _partial_week_draws(snapshot, fixed, scenario)
    composition = compose_partial_week_scores(
        snapshot, fixed.evidence, fixed.lineup, input_values.values
    )
    weeks = {row.team_id: row for row in composition.teams}
    for team_id, lineup in (
        (evidence.home_team_id, evidence.home_starters),
        (evidence.away_team_id, evidence.away_starters),
    ):
        if {(row.player_id, row.lineup_slot_id) for row in weeks[team_id].starters} != {
            (row.player_id, row.lineup_slot_id) for row in lineup
        }:
            raise WeeklyEngineError(
                "Composed starters differ from the verified saved lineup."
            )
    lineups, _, scores = _partial_week_lineups(snapshot, composition, tuple(weeks))
    result = resolve_regular_season_week(
        snapshot,
        evidence.scoring_week,
        initialize_standings(snapshot),
        lineups,
        scores,
        require_projected_availability=False,
    )
    (match,) = (
        row for row in result.matchup_results if row.matchup_id == evidence.matchup_id
    )
    return FixedLineupOutcomeEvidence(
        evidence,
        scenario.scenario_id,
        _scenario_digest(scenario),
        match.home_score,
        match.away_score,
        match.outcome,
    )
