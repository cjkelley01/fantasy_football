"""Offline preparation primitives for participation-conditioned NFL research.

No fitting, scoring of evaluation cohorts, acquisition or production integration.
Caller-provisioned reviewed evidence is an admission requirement, not an
authentication service. The historical catalog alone cannot establish enrollment.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from fantasy_football.nfl_research_catalog import SIGNED_SCORING, observed_by
from fantasy_football.nfl_usage_research import valid_count

POSITIONS = ("QB", "RB", "WR", "TE")
CHANNELS = ("attempts", "carries", "targets")
YARD_FIELDS = ("passing_yards", "rushing_yards", "receiving_yards")
SCORING_FIELDS = tuple(SIGNED_SCORING)
NON_YARD_FIELDS = tuple(field for field in SCORING_FIELDS if field not in YARD_FIELDS)
Counts = tuple[int | None, int | None, int | None]
State = Literal["inactive", "dressed_unused", "played", "unresolved"]


def valid_components(values: tuple[int | None, ...]) -> bool:
    return len(values) == len(SCORING_FIELDS) and all(
        value is None or (type(value) is int and (field in YARD_FIELDS or value >= 0))
        for field, value in zip(SCORING_FIELDS, values, strict=True)
    )


@dataclass(frozen=True)
class Evidence:
    source_id: str
    sha256: str
    observed_at: datetime
    disposition: Literal["reviewed", "retrospective"]
    review_reference: str | None = None

    def __post_init__(self):
        if (
            not self.source_id
            or len(self.sha256) != 64
            or any(c not in "0123456789abcdef" for c in self.sha256)
            or self.observed_at.utcoffset() is None
            or self.disposition not in ("reviewed", "retrospective")
            or self.disposition == "reviewed"
            and not self.review_reference
        ):
            raise ValueError("Invalid source evidence identity or review.")

    def available(self, cutoff: datetime, retrospective: bool) -> bool:
        if cutoff.utcoffset() is None:
            raise ValueError("Cutoff requires a timezone.")
        if self.disposition == "retrospective":
            return retrospective
        return observed_by(self.observed_at.isoformat(), cutoff.isoformat())


@dataclass(frozen=True)
class Game:
    game_id: str
    season: int
    week: int
    day: date
    home: str
    away: str
    first_week_day: date

    def __post_init__(self):
        if (
            not self.game_id
            or not self.home
            or not self.away
            or self.home == self.away
            or self.first_week_day > self.day
            or type(self.season) is not int
            or type(self.week) is not int
            or self.season < 2000
            or not 1 <= self.week <= 18
        ):
            raise ValueError("Invalid scheduled game identity.")


@dataclass(frozen=True)
class Member:
    player_id: str
    team: str
    position: str

    def __post_init__(self):
        if not self.player_id or not self.team or not self.position:
            raise ValueError("Incomplete player affiliation identity.")


@dataclass(frozen=True)
class Enrollment:
    game: Game
    cutoff: datetime
    members: tuple[Member, ...]
    complete_teams: tuple[str, ...]
    evidence: Evidence

    def __post_init__(self):
        if (
            self.cutoff.utcoffset() != timedelta(0)
            or self.cutoff.date() > self.game.first_week_day
        ):
            raise ValueError(
                "Enrollment cutoff must precede or fall on the first game date."
            )
        teams = {self.game.home, self.game.away}
        if (
            len(set(self.complete_teams)) != len(self.complete_teams)
            or not set(self.complete_teams) <= teams
            or len({m.player_id for m in self.members}) != len(self.members)
            or any(m.team not in teams for m in self.members)
            or any(
                not any(m.team == team for m in self.members)
                for team in self.complete_teams
            )
        ):
            raise ValueError("Conflicting or empty enrolled team population.")

    def prospective_population_verified(self) -> bool:
        # Date-only schedule context cannot authenticate a kickoff clock. Use a
        # strictly earlier-day reviewed population; same-day needs a future exact
        # schedule/UTC contract.
        return (
            set(self.complete_teams) == {self.game.home, self.game.away}
            and self.cutoff.date() < self.game.first_week_day
            and self.evidence.disposition == "reviewed"
            and self.evidence.available(self.cutoff, False)
        )


@dataclass(frozen=True)
class Label:
    game: Game
    member: Member
    state: State
    settled: bool
    counts: Counts
    scoring_components: tuple[int | None, ...]
    offense_share: Fraction | None
    evidence: Evidence

    def __post_init__(self):
        if (
            self.member.team not in (self.game.home, self.game.away)
            or self.state not in ("inactive", "dressed_unused", "played", "unresolved")
            or type(self.settled) is not bool
            or len(self.counts) != len(CHANNELS)
            or any(x is not None and not valid_count(x) for x in self.counts)
            or not valid_components(self.scoring_components)
            or self.offense_share is not None
            and (
                not isinstance(self.offense_share, Fraction)
                or not 0 <= self.offense_share <= 1
            )
        ):
            raise ValueError("Invalid settled label or explicit component.")
        receptions = self.scoring_components[SCORING_FIELDS.index("receptions")]
        if (
            receptions is not None
            and self.counts[2] is not None
            and receptions > self.counts[2]
        ):
            raise ValueError("Receptions exceed explicitly recorded targets.")
        if self.evidence.observed_at.astimezone(UTC).date() <= self.game.day:
            raise ValueError("Postgame label requires a later observation date.")
        if self.state in ("inactive", "dressed_unused") and (
            any(x not in (None, 0) for x in (*self.counts, *self.scoring_components))
            or self.offense_share not in (None, 0)
        ):
            raise ValueError("Nonparticipation conflicts with recorded production.")

    @property
    def participated(self) -> bool | None:
        if not self.settled or self.state == "unresolved":
            return None
        return self.state == "played"


def reconcile_population(enrollment: Enrollment, labels: tuple[Label, ...]):
    """Count eligibility before matching labels; absent rows never imply zero usage."""
    index = {label.member.player_id: label for label in labels}
    if len(index) != len(labels) or any(
        label.game != enrollment.game for label in labels
    ):
        raise ValueError("Duplicate or incompatible target game label.")
    members = {member.player_id: member for member in enrollment.members}
    if any(
        key not in members or item.member != members[key] for key, item in index.items()
    ):
        raise ValueError("Label conflicts with cutoff enrollment identity.")
    coverage: Counter = Counter()
    matched = []
    for member in enrollment.members:
        if member.position not in POSITIONS:
            coverage["unsupported_position"] += 1
            continue
        coverage["enrolled"] += 1
        label = index.get(member.player_id)
        if label is None or label.participated is None:
            coverage["unresolved_participation"] += 1
            coverage["missing_label" if label is None else "unresolved_label"] += 1
            continue
        coverage["unreviewed_label"] += label.evidence.disposition != "reviewed"
        coverage["played" if label.participated else label.state] += 1
        coverage["played_zero_opportunities"] += label.participated and all(
            x == 0 for x in label.counts
        )
        coverage["missing_opportunities"] += any(x is None for x in label.counts)
        coverage["missing_scoring_components"] += any(
            x is None for x in label.scoring_components
        )
        matched.append(label)
    return {
        "prospective_population_verified": enrollment.prospective_population_verified(),
        "coverage": dict(coverage),
        "matched": tuple(matched),
        "complete_participation_labels": len(matched) == coverage["enrolled"],
        "eligible_reviewed_participation": (
            enrollment.prospective_population_verified()
            and coverage["enrolled"] > 0
            and len(matched) == coverage["enrolled"]
            and all(label.evidence.disposition == "reviewed" for label in matched)
        ),
    }


@dataclass(frozen=True)
class Prior:
    """A prior independently enrolled player-game, with nullable postgame evidence."""

    enrollment: Enrollment
    member: Member
    label: Label | None
    team_history: TeamHistory | None = None

    def __post_init__(self):
        if (
            self.member not in self.enrollment.members
            or self.label is not None
            and (
                self.label.game != self.enrollment.game
                or self.label.member != self.member
            )
            or self.team_history is not None
            and (
                self.team_history.game != self.enrollment.game
                or self.team_history.team != self.member.team
                or not self.team_history.settled
            )
        ):
            raise ValueError("Invalid joined prior identity.")
        if (
            self.label is not None
            and self.team_history is not None
            and any(
                x is not None and total is not None and x > total
                for x, total in zip(
                    self.label.counts, self.team_history.counts, strict=True
                )
            )
        ):
            raise ValueError("Player opportunities exceed team total.")


@dataclass(frozen=True)
class Features:
    history: tuple[str, ...]
    participation: Fraction
    conditional_opportunities: tuple[Fraction, ...] | None
    conditional_shares: tuple[Fraction | None, ...] | None
    conditional_yards_per_opportunity: tuple[Fraction | None, ...] | None
    conditional_non_yard_means: tuple[Fraction, ...] | None
    conditional_receptions_per_target: Fraction | None
    conditional_yards_per_reception: Fraction | None
    mean_offense_share: Fraction | None
    recent_snap_delta: Fraction | None
    recent_participations: int
    changed_team: bool
    same_team_games: int
    retrospective: bool


def prepare_features(
    enrollment: Enrollment,
    member: Member,
    history: tuple[Prior, ...],
    *,
    window: int,
    retrospective: bool,
) -> tuple[str, Features | None]:
    """Select latest prior enrolled games, then validate evidence; never backfill."""
    if (
        member not in enrollment.members
        or member.position not in POSITIONS
        or window not in (4, 8)
    ):
        raise ValueError("Unsupported target or history window.")
    if not retrospective and not enrollment.prospective_population_verified():
        return "unverified_target_population", None
    if member.team not in enrollment.complete_teams:
        return "incomplete_target_population", None
    if not enrollment.evidence.available(enrollment.cutoff, retrospective):
        return "target_membership_unavailable", None
    if any(row.member.player_id != member.player_id for row in history):
        raise ValueError("History crosses player identity.")
    target = enrollment.game
    candidates = [
        p
        for p in history
        if (p.enrollment.game.season, p.enrollment.game.week)
        < (target.season, target.week)
        and p.enrollment.game.day < target.first_week_day - timedelta(days=7)
    ]
    if len({p.enrollment.game.game_id for p in candidates}) != len(candidates):
        raise ValueError("Duplicate historical player-game.")
    selected = sorted(
        candidates,
        key=lambda p: (p.enrollment.game.day, p.enrollment.game.game_id),
        reverse=True,
    )[:window]
    if len(selected) != window:
        return "short_history", None
    if len({p.enrollment.game.day for p in selected}) != window:
        return "ambiguous_history_dates", None
    if any(p.member.position != member.position for p in selected):
        return "position_change", None
    if any(
        p.member.team not in p.enrollment.complete_teams
        or (not retrospective and not p.enrollment.prospective_population_verified())
        or not p.enrollment.evidence.available(enrollment.cutoff, retrospective)
        or p.label is None
        or p.label.participated is None
        or not p.label.evidence.available(enrollment.cutoff, retrospective)
        for p in selected
    ):
        return "incomplete_or_unavailable_history", None
    played = [p for p in selected if p.label.participated]
    probability = Fraction(len(played), window)
    means = shares = efficiencies = events = snap = catch_rate = yards_per_reception = (
        None
    )
    if played:
        if all(all(x is not None for x in p.label.counts) for p in played):
            numerator = tuple(sum(p.label.counts[i] for p in played) for i in range(3))
            means = tuple(Fraction(n, len(played)) for n in numerator)
            if all(
                p.team_history is not None
                and all(x is not None for x in p.team_history.counts)
                and p.team_history.evidence.available(enrollment.cutoff, retrospective)
                for p in played
            ):
                denominator = tuple(
                    sum(p.team_history.counts[i] for p in played) for i in range(3)
                )
                shares = tuple(
                    Fraction(n, d) if d else None
                    for n, d in zip(numerator, denominator, strict=True)
                )
            yard_indices = tuple(SCORING_FIELDS.index(field) for field in YARD_FIELDS)
            efficiencies = tuple(
                Fraction(sum(p.label.scoring_components[index] for p in played), n)
                if n
                and all(p.label.scoring_components[index] is not None for p in played)
                else None
                for index, n in zip(yard_indices, numerator, strict=True)
            )
            reception_index = SCORING_FIELDS.index("receptions")
            receiving_index = SCORING_FIELDS.index("receiving_yards")
            if all(
                p.label.scoring_components[reception_index] is not None for p in played
            ):
                receptions = sum(
                    p.label.scoring_components[reception_index] for p in played
                )
                catch_rate = (
                    Fraction(receptions, numerator[2]) if numerator[2] else None
                )
                if receptions and all(
                    p.label.scoring_components[receiving_index] is not None
                    for p in played
                ):
                    yards_per_reception = Fraction(
                        sum(
                            p.label.scoring_components[receiving_index] for p in played
                        ),
                        receptions,
                    )
        if all(all(x is not None for x in p.label.scoring_components) for p in played):
            # All fields except the three volume-driven yard channels. Receptions,
            # touchdowns, turnovers and conversions remain distinct component means.
            event_indices = [SCORING_FIELDS.index(field) for field in NON_YARD_FIELDS]
            events = tuple(
                Fraction(
                    sum(p.label.scoring_components[i] for p in played), len(played)
                )
                for i in event_indices
            )
        if all(p.label.offense_share is not None for p in played):
            snap = sum((p.label.offense_share for p in played), Fraction(0)) / len(
                played
            )
    recent_snap_delta = None
    if all(p.label.offense_share is not None for p in selected):
        recent = sum((p.label.offense_share for p in selected[:2]), Fraction(0)) / 2
        older = sum((p.label.offense_share for p in selected[2:]), Fraction(0)) / (
            window - 2
        )
        recent_snap_delta = recent - older
    return "prepared", Features(
        tuple(p.enrollment.game.game_id for p in selected),
        probability,
        means,
        shares,
        efficiencies,
        events,
        catch_rate,
        yards_per_reception,
        snap,
        recent_snap_delta,
        sum(p.label.participated for p in selected[:2]),
        selected[0].member.team != member.team,
        sum(p.member.team == member.team for p in selected),
        retrospective,
    )


def allocate_opportunities(total: Fraction, expected_shares: dict[str, Fraction]):
    """Conserve a single team opportunity channel, retaining explicit remainder."""
    if (
        not isinstance(total, Fraction)
        or total < 0
        or any(
            not player or not isinstance(share, Fraction) or not 0 <= share <= 1
            for player, share in expected_shares.items()
        )
    ):
        raise ValueError("Invalid team forecast or unconditional share.")
    used = sum(expected_shares.values(), Fraction(0))
    if used > 1:
        raise ValueError(
            "Player shares exceed team opportunities; no silent normalization."
        )
    return {
        player: total * share for player, share in sorted(expected_shares.items())
    }, total * (1 - used)


@dataclass(frozen=True)
class ConditionalOutcome:
    """An externally supplied joint played-state atom; no distribution is fitted."""

    weight: Fraction
    counts: tuple[int, int, int]
    scoring_components: tuple[int, ...]


def compose_distribution(
    participation: Fraction, atoms: tuple[ConditionalOutcome, ...]
):
    """Exact mixture of supplied played-state atoms and explicit nonparticipation zero."""
    if not isinstance(participation, Fraction) or not 0 <= participation <= 1:
        raise ValueError("Invalid participation probability.")
    if (
        any(
            not isinstance(atom.weight, Fraction)
            or atom.weight <= 0
            or len(atom.counts) != len(CHANNELS)
            or any(not valid_count(x) for x in atom.counts)
            or len(atom.scoring_components) != len(SCORING_FIELDS)
            or not valid_components(atom.scoring_components)
            or any(x is None for x in atom.scoring_components)
            or atom.scoring_components[SCORING_FIELDS.index("receptions")]
            > atom.counts[2]
            for atom in atoms
        )
        or (atoms and sum(atom.weight for atom in atoms) != 1)
        or (participation > 0 and not atoms)
    ):
        raise ValueError("Incomplete or invalid conditional distribution.")
    distribution: dict[Fraction, Fraction] = {}
    if participation < 1:
        distribution[Fraction(0)] = 1 - participation
    for atom in atoms:
        if participation == 0:
            break
        score = sum(
            (
                Fraction(Decimal(weight)) * value
                for weight, value in zip(
                    SIGNED_SCORING.values(), atom.scoring_components, strict=True
                )
            ),
            Fraction(0),
        )
        distribution[score] = (
            distribution.get(score, Fraction(0)) + participation * atom.weight
        )
    return {
        "distribution": tuple(sorted(distribution.items())),
        "expected_points": sum(
            (score * weight for score, weight in distribution.items()), Fraction(0)
        ),
        "expected_opportunities": tuple(
            participation
            * sum((atom.weight * atom.counts[i] for atom in atoms), Fraction(0))
            for i in range(len(CHANNELS))
        ),
    }


@dataclass(frozen=True)
class TeamHistory:
    game: Game
    team: str
    counts: Counts
    settled: bool
    evidence: Evidence

    def __post_init__(self):
        if (
            self.team not in (self.game.home, self.game.away)
            or len(self.counts) != len(CHANNELS)
            or any(x is not None and not valid_count(x) for x in self.counts)
            or type(self.settled) is not bool
            or self.evidence.observed_at.astimezone(UTC).date() <= self.game.day
        ):
            raise ValueError("Invalid team-game opportunity evidence.")


def prepare_team_context(
    enrollment: Enrollment,
    team: str,
    history: tuple[TeamHistory, ...],
    *,
    retrospective: bool,
):
    """Four prior own-team volumes and four volumes faced by the next opponent.

    The faced volume uses the other team's row from each opponent historical
    game, never target-game totals. Missing selected rows withhold context.
    """
    target = enrollment.game
    if team not in (target.home, target.away):
        raise ValueError("Team is outside target game.")
    opponent = target.away if team == target.home else target.home
    if not retrospective and not enrollment.prospective_population_verified():
        return None
    index = {(row.game.game_id, row.team): row for row in history}
    if len(index) != len(history):
        raise ValueError("Duplicate team-game history.")
    prior = [
        row
        for row in history
        if (row.game.season, row.game.week) < (target.season, target.week)
        and row.game.day < target.first_week_day - timedelta(days=7)
    ]

    def choose(team_id):
        return sorted(
            (row for row in prior if row.team == team_id),
            key=lambda row: (row.game.day, row.game.game_id),
            reverse=True,
        )[:4]

    own = choose(team)
    opposing = choose(opponent)
    if len(own) != 4 or len(opposing) != 4:
        return None
    if any(
        len({row.game.day for row in selected}) != 4 for selected in (own, opposing)
    ):
        return None
    faced = [
        index.get(
            (
                row.game.game_id,
                row.game.away if row.team == row.game.home else row.game.home,
            )
        )
        for row in opposing
    ]
    if any(
        row is None or row.game != game.game
        for row, game in zip(faced, opposing, strict=True)
    ):
        return None
    if any(
        not row.settled
        or any(x is None for x in row.counts)
        or not row.evidence.available(enrollment.cutoff, retrospective)
        for row in (*own, *opposing, *faced)
    ):
        return None
    return {
        "own_games": tuple(row.game.game_id for row in own),
        "opponent_games": tuple(row.game.game_id for row in opposing),
        "own_volume": tuple(
            Fraction(sum(row.counts[i] for row in own), 4) for i in range(3)
        ),
        "opponent_volume_faced": tuple(
            Fraction(sum(row.counts[i] for row in faced), 4) for i in range(3)
        ),
        "retrospective": retrospective,
    }
