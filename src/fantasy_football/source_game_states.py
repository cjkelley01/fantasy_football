"""Verify directly observed game states against saved canonical and raw evidence."""

from dataclasses import dataclass

from .espn_adapter import (
    CapturedResponse,
    EspnAdapterError,
    _game_status,
    _scoreboard_statuses,
)
from .live_scoring import NFLGameStatus
from .snapshot_store import LoadedSnapshot


@dataclass(frozen=True, slots=True)
class VerifiedGameState:
    status: NFLGameStatus | None
    sources: tuple[CapturedResponse, ...] = ()
    issue: str | None = None


def verified_game_states(
    loaded: LoadedSnapshot, weeks: set[int]
) -> dict[tuple[int, str], VerifiedGameState]:
    """Require an explicit source status. Scores, kickoff and statsOfficial alone do not qualify."""
    snapshot = loaded.snapshot
    games = {
        (game.scoring_week, game.game_id): game
        for game in snapshot.nfl_games
        if game.scoring_week in weeks
    }
    raw = [row.response for row in loaded.raw_sources]
    valid = {
        row.source_id
        for row in raw
        if snapshot.retrieval_started_at_utc
        <= row.retrieved_at_utc
        <= snapshot.retrieval_finished_at_utc
    }
    schedules = [row for row in raw if row.request_type == "nfl_schedule"]
    if len(schedules) != 1 or schedules[0].source_id not in valid:
        return dict.fromkeys(
            games, VerifiedGameState(None, issue="schedule_source_unverified")
        )
    schedule = schedules[0]
    explicit_schedule = {}
    try:
        for team in schedule.payload["settings"]["proTeams"]:
            for week in weeks:
                for raw_game in team["proGamesByScoringPeriod"].get(str(week), ()):
                    key = week, str(raw_game["id"])
                    game = games.get(key)
                    if game is None:
                        continue
                    if (
                        raw_game["scoringPeriodId"],
                        raw_game["homeProTeamId"],
                        raw_game["awayProTeamId"],
                    ) != (week, game.home_nfl_team_id, game.away_nfl_team_id):
                        explicit_schedule[key] = NFLGameStatus.UNKNOWN
                        continue
                    if "status" in raw_game:
                        interpreted = _game_status(raw_game, game_id=game.game_id)
                        if (
                            explicit_schedule.setdefault(key, interpreted)
                            != interpreted
                        ):
                            explicit_schedule[key] = NFLGameStatus.UNKNOWN
    except (KeyError, TypeError, AttributeError, EspnAdapterError):
        return dict.fromkeys(
            games, VerifiedGameState(None, issue="schedule_status_unverified")
        )

    scoreboards = {}
    for source in raw:
        if source.request_type != "nfl_scoreboard":
            continue
        parameters = dict(source.parameters)
        week = parameters.get("week")
        if type(week) is not int or week not in weeks:
            continue
        if (
            week in scoreboards
            or source.source_id not in valid
            or parameters.get("dates") != snapshot.season
            or parameters.get("seasontype") != 2
        ):
            scoreboards[week] = None
            continue
        try:
            scoreboards[week] = source, _scoreboard_statuses(source)
        except EspnAdapterError:
            scoreboards[week] = None

    states = {}
    for key, game in games.items():
        week, game_id = key
        if week in scoreboards and scoreboards[week] is None:
            states[key] = VerifiedGameState(None, issue="scoreboard_status_unverified")
            continue
        evidence = {}
        if key in explicit_schedule:
            evidence[schedule.source_id] = (explicit_schedule[key], schedule)
        if week in scoreboards:
            source, statuses = scoreboards[week]
            if game_id in statuses:
                evidence[source.source_id] = (statuses[game_id], source)
        if not evidence:
            states[key] = VerifiedGameState(None, issue="explicit_game_status_missing")
        elif any(status != game.status for status, _ in evidence.values()):
            states[key] = VerifiedGameState(
                None, issue="game_status_conflicts_with_source"
            )
        elif (
            game.status_source_id not in evidence
            or game.status is NFLGameStatus.UNKNOWN
        ):
            states[key] = VerifiedGameState(
                None, issue="canonical_game_status_authority_unverified"
            )
        else:
            states[key] = VerifiedGameState(
                game.status, tuple(row for _, row in evidence.values())
            )
    return states
