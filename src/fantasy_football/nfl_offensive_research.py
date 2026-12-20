"""Offline, fail-closed primitives for offensive label and history research."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

POSITIONS = frozenset(("QB", "RB", "WR", "TE"))
COMPONENTS = tuple[
    tuple[int, str, Decimal], ...
]  # ESPN stat ID, reviewed catalog field, effective weight


@dataclass(frozen=True)
class LabelCheck:
    disposition: str
    score: Decimal | None = None
    stat_ids: tuple[int, ...] = ()


def reconcile_label(
    *,
    position: str,
    expected_signature: str,
    observed_signature: str,
    required_stat_ids: frozenset[int],
    components: COMPONENTS,
    espn_stats: Mapping[int, Decimal],
    catalog_stats: Mapping[str, Decimal],
    espn_total: Decimal | None,
) -> LabelCheck:
    """Compare already joined settled evidence under one reviewed effective rule set.

    The caller must attest the authoritative season signature, identity join,
    and complete position-specific rule applicability, including overrides.
    A missing field is never interpreted as an explicit zero.
    """
    if position not in POSITIONS:
        return LabelCheck("unsupported_position")
    if not expected_signature or expected_signature != observed_signature:
        return LabelCheck("unverified_scoring_signature")
    ids = tuple(stat_id for stat_id, _, _ in components)
    if not ids or len(set(ids)) != len(ids) or set(ids) != required_stat_ids:
        return LabelCheck("unreviewed_rule_coverage")
    missing = tuple(
        stat_id
        for stat_id, field, weight in components
        if not all(
            isinstance(value, Decimal) and value.is_finite()
            for value in (weight, espn_stats.get(stat_id), catalog_stats.get(field))
        )
    )
    if missing or not isinstance(espn_total, Decimal) or not espn_total.is_finite():
        return LabelCheck("missing_or_invalid_evidence", stat_ids=missing)
    different = tuple(
        stat_id
        for stat_id, field, _ in components
        if espn_stats[stat_id] != catalog_stats[field]
    )
    if different:
        return LabelCheck("component_mismatch", stat_ids=different)
    total = sum(
        (catalog_stats[field] * weight for _, field, weight in components),
        Decimal(0),
    )
    if abs(total - espn_total) > Decimal("0.000001"):
        return LabelCheck("total_mismatch")
    return LabelCheck("agrees", total)


@dataclass(frozen=True)
class PriorGame:
    game_id: str
    player_id: str
    season: int
    week: int
    played_on: date
    settled: bool
    label: Decimal | None
    opportunity: int | None


def prior_history(
    games: Sequence[PriorGame],
    *,
    player_id: str,
    season: int,
    week: int,
    cutoff: date,
    window: int,
) -> tuple[PriorGame, ...]:
    """Return an exact common retrospective window or no eligible history.

    cutoff is the verified earliest regular-season game date for the target week.
    The caller supplies a schedule-reconciled player history. The seven-day
    embargo does not authenticate publication times.
    """
    if not player_id or week < 1 or window not in (4, 8):
        raise ValueError("Invalid player, week or retrospective window.")
    eligible = sorted(
        (
            game
            for game in games
            if game.player_id == player_id
            and (game.season, game.week) < (season, week)
            and game.played_on < cutoff - timedelta(days=7)
        ),
        key=lambda game: (game.played_on, game.game_id),
        reverse=True,
    )
    if len({game.game_id for game in eligible}) != len(eligible):
        raise ValueError("Duplicate prior player-game evidence.")
    selected = tuple(eligible[:window])
    if len(selected) != window or any(
        not game.settled
        or not isinstance(game.label, Decimal)
        or not game.label.is_finite()
        or type(game.opportunity) is not int
        or game.opportunity < 0
        for game in selected
    ):
        return ()
    if not sum(game.opportunity for game in selected):
        return ()
    return selected
