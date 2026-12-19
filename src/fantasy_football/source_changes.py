"""Deterministic, read-only comparison of verified settlement publications."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from hashlib import sha256

from .canonical.model import SCHEMA_VERSION, SlotKind
from .espn_adapter import (
    CapturedResponse,
    EspnAdapterError,
    PlayerPage,
    _ownership_reconciliation,
    _parse_periods,
    _parse_pool_pages,
    _player_projection,
    _projection_record,
    _raw_json_bytes,
    _translate_rosters,
)
from .live_scoring import NFLGameStatus
from .settlement import SettlementStatus
from .settlement_lifecycle import SettlementLifecycle
from .snapshot_store import LoadedSnapshot
from .source_game_states import verified_game_states


class SourceChangeError(ValueError):
    """The publication pair cannot establish the claimed comparison scope."""


class ChangeCategory(StrEnum):
    ROSTER_OWNERSHIP = "roster_ownership"
    ACQUISITION_STATUS = "acquisition_status"
    INJURY_DESIGNATION = "injury_designation"
    IR_ASSIGNMENT = "ir_assignment"
    LINEUP_ASSIGNMENT = "lineup_assignment"
    PROJECTION = "projection"
    NFL_GAME_STATE = "nfl_game_state"
    NFL_GAME_STATUS_REVISION = "nfl_game_status_revision"


@dataclass(frozen=True, slots=True)
class Evidence:
    source_id: str
    payload_sha256: str
    observed_at: datetime


@dataclass(frozen=True, slots=True)
class SourceChange:
    event_id: str
    category: ChangeCategory
    player_id: int | None
    scoring_week: int
    previous_team_id: int | None
    current_team_id: int | None
    previous_value: int | str | float | None
    current_value: int | str | float | None
    prior_evidence: tuple[Evidence, ...]
    current_evidence: tuple[Evidence, ...]
    observed_at: datetime
    effective_at: None = None
    observation_certainty: str = "direct_observation"
    transaction_attribution: str = "unsupported"
    game_id: str | None = None
    nfl_team_ids: tuple[int, int] | None = None


@dataclass(frozen=True, slots=True)
class GameStateIssue:
    scoring_week: int
    game_id: str
    previous_issue: str | None
    current_issue: str | None


@dataclass(frozen=True, slots=True)
class SourceChanges:
    publication_receipt_identity: str
    league_id: int
    season: int
    prior_snapshot_id: str
    current_snapshot_id: str
    prior_canonical_sha256: str
    current_canonical_sha256: str
    prior_scoring_week: int
    current_scoring_week: int
    events: tuple[SourceChange, ...]
    limitations: tuple[str, ...] = ()
    game_state_issues: tuple[GameStateIssue, ...] = ()


def _sha(value):
    return sha256(_raw_json_bytes(value)).hexdigest()


def _pages(responses, *, expected_week):
    pages = []
    for response in responses:
        params = dict(response.parameters)
        week, offset, limit = (
            params.get(name) for name in ("scoringPeriodId", "offset", "limit")
        )
        if (
            response.view != "kona_player_info"
            or any(type(value) is not int for value in (week, offset, limit))
            or week != expected_week
            or offset < 0
            or limit < 1
            or (pages and limit != pages[0].limit)
        ):
            raise SourceChangeError(
                "Player pool page scope or pagination metadata is unverified."
            )
        pages.append(PlayerPage(week, offset, limit, response))
    rows, _ = _parse_pool_pages(pages, label="snapshot comparison")
    by_player = {
        wrapper["id"]: page.response
        for page in pages
        for wrapper in page.response.payload["players"]
    }
    return pages, rows, by_player


@dataclass(frozen=True, slots=True)
class _VerifiedRoster:
    week: int
    periods: dict[int, tuple[int, ...]]
    league_reads: tuple[CapturedResponse, ...]
    player_sources: dict[int, CapturedResponse]


def _verify_roster(loaded: LoadedSnapshot) -> _VerifiedRoster:
    snapshot = loaded.snapshot
    raw = tuple(item.response for item in loaded.raw_sources)
    reads = tuple(
        tuple(source for source in raw if source.request_type == role)
        for role in ("league_initial", "league_reconciliation")
    )
    if any(len(group) != 1 for group in reads):
        raise SourceChangeError("Both authoritative league source roles are required.")
    league_reads = tuple(group[0] for group in reads)
    first, last = league_reads
    week = first.payload.get("scoringPeriodId")
    team_ids = {team.team_id for team in snapshot.teams}
    roster = tuple(
        sorted(
            snapshot.roster_entries, key=lambda entry: (entry.team_id, entry.player_id)
        )
    )
    if (
        type(week) is not int
        or week < 1
        or not snapshot.retrieval_started_at_utc
        <= first.retrieved_at_utc
        < last.retrieved_at_utc
        <= snapshot.retrieval_finished_at_utc
        or any(
            (
                source.payload.get("id"),
                source.payload.get("seasonId"),
                source.payload.get("scoringPeriodId"),
            )
            != (snapshot.league_id, snapshot.season, week)
            or {row["id"] for row in source.payload["teams"]} != team_ids
            or len(source.payload["teams"]) != len(team_ids)
            or _translate_rosters(source.payload) != roster
            for source in league_reads
        )
        or first.payload["settings"] != last.payload["settings"]
    ):
        raise SourceChangeError(
            "League reads do not corroborate scope, roster, rules or observed week."
        )
    pool = tuple(
        source for source in raw if source.request_type == "player_pool_current"
    )
    if any(
        not first.retrieved_at_utc <= source.retrieved_at_utc <= last.retrieved_at_utc
        for source in pool
    ):
        raise SourceChangeError(
            "Current player pool is outside the verified league observation."
        )
    pages, rows, by_player = _pages(pool, expected_week=week)
    _ownership_reconciliation(snapshot.players, roster, pages)
    if any(
        (
            rows[player.player_id].get("status"),
            rows[player.player_id]["player"].get("injuryStatus"),
        )
        != (player.acquisition_status, player.injury_status)
        for player in snapshot.players
    ):
        raise SourceChangeError("Player status differs from the current player pool.")
    _, _, periods = _parse_periods(first.payload, first_week=week, final_week=week)
    return _VerifiedRoster(week, periods, league_reads, by_player)


def _verified_projections(loaded: LoadedSnapshot, weeks):
    snapshot = loaded.snapshot
    players = {player.player_id for player in snapshot.players}
    items = {
        (record.player_id, record.scoring_week): record
        for record in snapshot.player_weeks
        if record.scoring_week in weeks
    }
    raw = tuple(item.response for item in loaded.raw_sources)
    verified = {}
    for week in weeks:
        _, rows, by_player = _pages(
            (
                source
                for source in raw
                if source.request_type == "player_pool_future"
                and dict(source.parameters).get("scoringPeriodId") == week
            ),
            expected_week=week,
        )
        if set(rows) != players:
            raise SourceChangeError(
                "Projection pool differs from the verified player universe."
            )
        for player_id, wrapper in rows.items():
            source = by_player[player_id]
            if (
                not snapshot.retrieval_started_at_utc
                <= source.retrieved_at_utc
                <= snapshot.retrieval_finished_at_utc
            ):
                raise SourceChangeError(
                    "Projection evidence is outside the verified snapshot observation."
                )
            value = _player_projection(
                wrapper, player_id=player_id, season=snapshot.season, week=week
            )
            if _projection_record(
                player_id, snapshot.season, week, value, source.source_id
            ) != items.get((player_id, week)):
                raise SourceChangeError(
                    "Projection value or coverage differs from its source page."
                )
            verified[player_id, week] = (value, source)
    return verified


def _evidence(sources):
    return tuple(
        Evidence(source.source_id, source.payload_sha256, source.retrieved_at_utc)
        for source in sorted(sources, key=lambda item: item.source_id)
    )


def compare_publication(
    lifecycle: SettlementLifecycle, observation_id: int
) -> SourceChanges:
    """Compare the verified prior/current pair of an actual committed journal receipt."""
    receipt = lifecycle.get(observation_id)
    if (
        receipt.status is not SettlementStatus.ELIGIBLE
        or not receipt.published_snapshot_id
    ):
        raise SourceChangeError(
            "Comparison requires a committed eligible publication receipt."
        )
    if not receipt.previous_snapshot_id:
        raise SourceChangeError("Publication has no previous snapshot to compare.")
    current = lifecycle.store.load(receipt.published_snapshot_id)
    prior = lifecycle.store.load(receipt.previous_snapshot_id)
    before, after = prior.snapshot, current.snapshot
    old, new = prior.metadata, current.metadata
    if (
        (before.league_id, before.season) != (after.league_id, after.season)
        or before.schema_version != SCHEMA_VERSION
        or after.schema_version != SCHEMA_VERSION
    ):
        raise SourceChangeError(
            "Snapshot league, season or canonical schema is incompatible."
        )
    identity = _sha(
        {
            "version": 1,
            "pair": (
                (old.snapshot_id, old.canonical_sha256),
                (new.snapshot_id, new.canonical_sha256),
            ),
        }
    )
    try:
        prior_roster, current_roster = _verify_roster(prior), _verify_roster(current)
        week_before, week = prior_roster.week, current_roster.week
        comparison = SourceChanges(
            identity,
            after.league_id,
            after.season,
            old.snapshot_id,
            new.snapshot_id,
            old.canonical_sha256,
            new.canonical_sha256,
            week_before,
            week,
            (),
        )
        if old.snapshot_id == new.snapshot_id:
            return comparison
        predecessor = lifecycle.store.publication_predecessor(new.snapshot_id)
        if (
            predecessor != old
            or old.published_at_utc >= new.published_at_utc
            or old.retrieval_finished_at_utc > new.retrieval_started_at_utc
            or week not in (week_before, week_before + 1)
        ):
            raise SourceChangeError(
                "Snapshots are not consecutive, ordered observations."
            )
        if (
            {team.team_id for team in before.teams}
            != {team.team_id for team in after.teams}
            or prior_roster.periods != current_roster.periods
            or before.rules.lineup_slots != after.rules.lineup_slots
            or before.rules.scoring != after.rules.scoring
            or before.rules.standings.scoring_type != after.rules.standings.scoring_type
            or before.rules.acquisition != after.rules.acquisition
        ):
            raise SourceChangeError(
                "Team identity, scoring periods, lineup, scoring or acquisition rules changed."
            )
        player_changes = _compare(
            comparison, prior, current, prior_roster, current_roster
        )
        return _compare_game_states(player_changes, prior, current)
    except (EspnAdapterError, KeyError, TypeError) as exc:
        raise SourceChangeError(
            "Required source fields or coverage could not be verified."
        ) from exc


def _compare(comparison, prior, current, prior_roster, current_roster):
    before, after = prior.snapshot, current.snapshot
    week_before, week = prior_roster.week, current_roster.week
    old_entries = {item.player_id: item for item in before.roster_entries}
    new_entries = {item.player_id: item for item in after.roster_entries}
    old_players = {item.player_id: item for item in before.players}
    new_players = {item.player_id: item for item in after.players}
    slots = {slot.slot_id: slot.kind for slot in after.rules.lineup_slots}
    old_weeks = set(
        range(max(week, before.first_simulation_week), before.final_simulation_week + 1)
    )
    new_weeks = set(
        range(max(week, after.first_simulation_week), after.final_simulation_week + 1)
    )
    weeks = sorted(old_weeks & new_weeks)
    old_score = _verified_projections(prior, weeks)
    new_score = _verified_projections(current, weeks)
    events = []
    limitations = set()
    if week_before != week:
        limitations.add("lineup_and_ir_comparison_withheld_at_rollover")
    if old_players.keys() != new_players.keys():
        limitations.add("nonoverlapping_player_pool_not_compared")
    if old_weeks != new_weeks or not weeks:
        limitations.add("nonoverlapping_projection_weeks_not_compared")

    for player_id in sorted(old_players.keys() & new_players.keys()):
        old_entry, new_entry = old_entries.get(player_id), new_entries.get(player_id)
        old_team = old_entry.team_id if old_entry else None
        new_team = new_entry.team_id if new_entry else None
        old_source = prior_roster.player_sources[player_id]
        new_source = current_roster.player_sources[player_id]

        def emit(
            category,
            scoring_week,
            old_value,
            new_value,
            old_sources,
            new_sources,
            *,
            player_id=player_id,
            old_team=old_team,
            new_team=new_team,
        ):
            if old_value == new_value:
                return
            key = _sha(
                {
                    "receipt": comparison.publication_receipt_identity,
                    "category": category,
                    "week": scoring_week,
                    "player": player_id,
                    "teams": (old_team, new_team),
                    "values": (old_value, new_value),
                }
            )
            events.append(
                SourceChange(
                    key,
                    category,
                    player_id,
                    scoring_week,
                    old_team,
                    new_team,
                    old_value,
                    new_value,
                    _evidence(old_sources),
                    _evidence(new_sources),
                    max(source.retrieved_at_utc for source in new_sources),
                )
            )

        emit(
            ChangeCategory.ROSTER_OWNERSHIP,
            week,
            old_team,
            new_team,
            (*prior_roster.league_reads, old_source),
            (*current_roster.league_reads, new_source),
        )
        old_player, new_player = old_players[player_id], new_players[player_id]
        if {old_player.acquisition_status, new_player.acquisition_status} <= {
            "ONTEAM",
            "FREEAGENT",
            "WAIVERS",
        }:
            emit(
                ChangeCategory.ACQUISITION_STATUS,
                week,
                old_player.acquisition_status,
                new_player.acquisition_status,
                (old_source,),
                (new_source,),
            )
        else:
            limitations.add("unsupported_acquisition_status_not_compared")
        if (
            old_player.injury_status is not None
            and new_player.injury_status is not None
        ):
            emit(
                ChangeCategory.INJURY_DESIGNATION,
                week,
                old_player.injury_status,
                new_player.injury_status,
                (old_source,),
                (new_source,),
            )
        elif old_player.injury_status != new_player.injury_status:
            limitations.add("missing_injury_designation_not_interpreted")
        if week_before == week and (old_entry or new_entry):
            old_slot = old_entry.lineup_slot_id if old_entry else None
            new_slot = new_entry.lineup_slot_id if new_entry else None
            kinds = {
                slots.get(slot) for slot in (old_slot, new_slot) if slot is not None
            }
            if kinds <= {SlotKind.STARTER, SlotKind.BENCH, SlotKind.RESERVE}:
                category = (
                    ChangeCategory.IR_ASSIGNMENT
                    if SlotKind.RESERVE in kinds
                    else ChangeCategory.LINEUP_ASSIGNMENT
                )
                emit(
                    category,
                    week,
                    old_slot,
                    new_slot,
                    prior_roster.league_reads,
                    current_roster.league_reads,
                )
            elif old_slot != new_slot:
                limitations.add("unsupported_slot_transition_not_compared")
        for score_week in weeks:
            old_value, old_page = old_score[player_id, score_week]
            new_value, new_page = new_score[player_id, score_week]
            emit(
                ChangeCategory.PROJECTION,
                score_week,
                old_value,
                new_value,
                (old_page,),
                (new_page,),
            )
    return replace(
        comparison, events=tuple(events), limitations=tuple(sorted(limitations))
    )


_NORMAL_GAME_PROGRESS = {
    (NFLGameStatus.SCHEDULED, NFLGameStatus.IN_PROGRESS),
    (NFLGameStatus.SCHEDULED, NFLGameStatus.COMPLETED),
    (NFLGameStatus.IN_PROGRESS, NFLGameStatus.COMPLETED),
    (NFLGameStatus.SCHEDULED, NFLGameStatus.POSTPONED),
    (NFLGameStatus.IN_PROGRESS, NFLGameStatus.POSTPONED),
    (NFLGameStatus.POSTPONED, NFLGameStatus.SCHEDULED),
    (NFLGameStatus.POSTPONED, NFLGameStatus.IN_PROGRESS),
    (NFLGameStatus.POSTPONED, NFLGameStatus.COMPLETED),
}


def _compare_game_states(comparison, prior, current):
    weeks = {comparison.prior_scoring_week, comparison.current_scoring_week}
    before, after = (verified_game_states(source, weeks) for source in (prior, current))
    old_games = {
        (game.scoring_week, game.game_id): game for game in prior.snapshot.nfl_games
    }
    new_games = {
        (game.scoring_week, game.game_id): game for game in current.snapshot.nfl_games
    }
    issues = []
    events = []
    for key in sorted(before.keys() | after.keys()):
        week, game_id = key
        old, new = before.get(key), after.get(key)
        if old is None or new is None or old.issue or new.issue:
            issues.append(
                GameStateIssue(
                    week,
                    game_id,
                    old.issue if old is not None else "game_scope_missing",
                    new.issue if new is not None else "game_scope_missing",
                )
            )
            continue
        old_game, new_game = old_games[key], new_games[key]
        teams = new_game.home_nfl_team_id, new_game.away_nfl_team_id
        if (old_game.home_nfl_team_id, old_game.away_nfl_team_id) != teams:
            issues.append(
                GameStateIssue(week, game_id, None, "game_participants_conflict")
            )
            continue
        if old.status == new.status:
            continue
        if NFLGameStatus.CANCELED in (old.status, new.status):
            issues.append(
                GameStateIssue(
                    week, game_id, None, "cancellation_transition_unsupported"
                )
            )
            continue
        category = (
            ChangeCategory.NFL_GAME_STATE
            if (old.status, new.status) in _NORMAL_GAME_PROGRESS
            else ChangeCategory.NFL_GAME_STATUS_REVISION
        )
        identifier = _sha(
            {
                "receipt": comparison.publication_receipt_identity,
                "category": category,
                "week": week,
                "game": game_id,
                "nfl_teams": teams,
                "values": (old.status, new.status),
            }
        )
        events.append(
            SourceChange(
                identifier,
                category,
                None,
                week,
                None,
                None,
                old.status,
                new.status,
                _evidence(old.sources),
                _evidence(new.sources),
                max(source.retrieved_at_utc for source in new.sources),
                transaction_attribution="not_applicable",
                game_id=game_id,
                nfl_team_ids=teams,
            )
        )
    return replace(
        comparison,
        events=comparison.events + tuple(events),
        game_state_issues=tuple(issues),
    )
