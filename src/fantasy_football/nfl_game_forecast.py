"""Offline NFL game forecasting reference architecture (provisional research only)."""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from statistics import fmean

from fantasy_football.nfl_role_ridge import solve

STATS = (
    "plays",
    "drives",
    "red_zone_entries",
    "first_downs",
    "attempts",
    "completions",
    "targets",
    "passing_yards",
    "receiving_yards",
    "receptions",
    "carries",
    "rushing_yards",
    "passing_tds",
    "receiving_tds",
    "rushing_tds",
    "passing_interceptions",
    "sacks",
    "sack_fumbles_lost",
    "rushing_fumbles_lost",
    "receiving_fumbles_lost",
    "field_goals_made",
    "field_goals_attempted",
    "extra_points_made",
    "points",
)
CHANNELS = ("passer", "receiver", "rusher", "kicker")
PARAMETERS = (
    "plays_per_drive",
    "seconds_per_play",
    "pass_rate",
    "completion_rate",
    "pass_yards_per_completion",
    "rush_yards_per_carry",
    "sack_rate",
    "interception_rate",
    "rush_fumble_rate",
    "pass_td_rate",
    "rush_td_rate",
    "field_goal_rate",
    "field_goal_accuracy",
)


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True)
class TeamProfile:
    plays_per_drive: float
    seconds_per_play: float
    pass_rate: float
    completion_rate: float
    pass_yards_per_completion: float
    rush_yards_per_carry: float
    sack_rate: float
    interception_rate: float
    rush_fumble_rate: float
    pass_td_rate: float
    rush_td_rate: float
    field_goal_rate: float
    field_goal_accuracy: float | None

    def __post_init__(self):
        values = asdict(self)
        if self.field_goal_accuracy is None and self.field_goal_rate == 0:
            del values["field_goal_accuracy"]
        if (
            any(not _finite(x) for x in values.values())
            or not 1 <= self.plays_per_drive <= 20
            or not 10 <= self.seconds_per_play <= 60
            or not -10 <= self.pass_yards_per_completion <= 40
            or not -10 <= self.rush_yards_per_carry <= 30
            or any(
                not 0 <= values[k] <= 1
                for k in values
                if k.endswith("rate") or k == "field_goal_accuracy"
            )
        ):
            raise ValueError("Unsupported team profile")
        if (
            self.interception_rate + self.completion_rate > 1
            or self.pass_td_rate > self.completion_rate
        ):
            raise ValueError("Incompatible passing event probabilities")


@dataclass(frozen=True)
class TeamGameObservation:
    game_id: str
    season: int
    week: int
    played_on: date
    team: str
    opponent: str
    offense: TeamProfile
    defense_faced: TeamProfile
    settled: bool
    source_sha256: str


@dataclass(frozen=True)
class PlayerRole:
    player_id: str
    team: str
    position: str
    participation_probability: float
    shares: tuple[float, float, float, float]
    efficiency: float = 1.0
    unavailable_team_multiplier: float = 1.0
    evidence: str = ""

    def __post_init__(self):
        if (
            not self.player_id
            or not self.team
            or not self.position
            or not self.evidence
            or not _finite(self.participation_probability)
            or not 0 <= self.participation_probability <= 1
            or len(self.shares) != 4
            or any(not _finite(x) or x < 0 for x in self.shares)
            or not _finite(self.efficiency)
            or not 0 <= self.efficiency <= 2
            or not _finite(self.unavailable_team_multiplier)
            or not 0.5 <= self.unavailable_team_multiplier <= 1
        ):
            raise ValueError("Unresolved player role evidence")


@dataclass(frozen=True)
class GameRequest:
    game_id: str
    season: int
    week: int
    home: str
    away: str
    earliest_week_day: date
    forecast_cutoff_utc: str
    source_sha256: str
    configuration_sha256: str
    build_sha256: str
    seed: int

    def __post_init__(self):
        from datetime import datetime

        if (
            not self.game_id
            or not self.home
            or not self.away
            or self.home == self.away
            or not 1 <= self.week <= 18
            or type(self.seed) is not int
            or any(
                len(h) != 64 or any(c not in "0123456789abcdef" for c in h)
                for h in (
                    self.source_sha256,
                    self.configuration_sha256,
                    self.build_sha256,
                )
            )
            or datetime.fromisoformat(self.forecast_cutoff_utc).utcoffset()
            != timedelta(0)
        ):
            raise ValueError("Invalid forecast identity")


def _ordered_history(request, observations, team, window):
    if window not in (4, 8) or team not in (request.home, request.away):
        raise ValueError("Invalid historical window")
    candidates = [
        o
        for o in observations
        if o.team == team
        and (o.season, o.week) < (request.season, request.week)
        and o.played_on < request.earliest_week_day - timedelta(days=7)
    ]
    if len({o.game_id for o in candidates}) != len(candidates):
        raise ValueError("Duplicate team-game evidence")
    selected = sorted(candidates, key=lambda o: (o.played_on, o.game_id), reverse=True)[
        :window
    ]
    if (
        len(selected) != window
        or len({o.played_on for o in selected}) != window
        or any(
            not o.settled or not o.source_sha256 or o.team == o.opponent
            for o in selected
        )
    ):
        raise ValueError("Incomplete selected team-game window")
    return selected


def _mean_parameter(rows, side, name):
    exposed = [getattr(getattr(o, side), name) for o in rows]
    values = [v for v in exposed if v is not None]
    if not values:
        raise ValueError(f"No exposed {name} for {rows[0].team}/{side}")
    return fmean(values)


def historical_benchmark(request, observations, team, window=4):
    selected = _ordered_history(request, observations, team, window)
    return TeamProfile(
        **{key: _mean_parameter(selected, "offense", key) for key in PARAMETERS}
    )


def context_features(request, observations, team, window=4):
    opponent = request.away if team == request.home else request.home
    own = _ordered_history(request, observations, team, window)
    other = _ordered_history(request, observations, opponent, window)
    return tuple(
        _mean_parameter(rows, side, name)
        for rows, side in ((own, "offense"), (other, "defense_faced"))
        for name in PARAMETERS
    )


@dataclass(frozen=True)
class ContextExample:
    game_id: str
    team: str
    season: int
    features: tuple[float, ...]
    target: TeamProfile


@dataclass(frozen=True)
class ContextModel:
    centers: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[tuple[float, ...], ...]


def fit_context(examples):
    """Fixed ridge multi-output reference; caller must authorize actual fitting."""
    if (
        not examples
        or any(
            e.season not in (2020, 2021, 2022)
            or len(e.features) != 2 * len(PARAMETERS)
            or any(not _finite(v) for v in e.features)
            for e in examples
        )
        or len({(e.game_id, e.team) for e in examples}) != len(examples)
    ):
        raise ValueError("Development-only unique context examples required")
    cols = list(zip(*(e.features for e in examples), strict=True))
    centers = tuple(fmean(c) for c in cols)
    scales = tuple(
        math.sqrt(fmean((v - m) ** 2 for v in c)) or 1
        for c, m in zip(cols, centers, strict=True)
    )
    design = [
        (
            1.0,
            *((v - m) / s for v, m, s in zip(e.features, centers, scales, strict=True)),
        )
        for e in examples
    ]

    def normal_matrix(rows):
        n = len(rows)
        d = len(rows[0])
        return [
            [
                sum(row[i] * row[j] for row in rows) / n + (0.1 if i == j and i else 0)
                for j in range(d)
            ]
            for i in range(d)
        ]

    gram = normal_matrix(design)
    coefs = []
    for name in PARAMETERS:
        values = [getattr(e.target, name) for e in examples]
        exposed = [
            (row, v) for row, v in zip(design, values, strict=True) if v is not None
        ]
        if not exposed:
            raise ValueError(f"No exposed training target {name}")
        n = len(exposed)
        matrix = (
            gram if n == len(design) else normal_matrix([row for row, _ in exposed])
        )
        rhs = [sum(row[i] * v for row, v in exposed) / n for i in range(len(matrix))]
        coefs.append(solve(matrix, rhs))
    return ContextModel(centers, scales, tuple(coefs))


def context_prediction(model, features):
    x = (
        1.0,
        *(
            (v - m) / s
            for v, m, s in zip(features, model.centers, model.scales, strict=True)
        ),
    )
    # Constraint violations are explicitly withheld, never silently clamped.
    return TeamProfile(
        **{
            name: sum(a * b for a, b in zip(x, coef, strict=True))
            for name, coef in zip(PARAMETERS, model.coefficients, strict=True)
        }
    )


def configuration_digest(profiles, roles, remainder, family):
    return hashlib.sha256(
        json.dumps(
            {
                "profiles": {k: asdict(v) for k, v in sorted(profiles.items())},
                "roles": [asdict(r) for r in sorted(roles, key=lambda r: r.player_id)],
                "remainder": remainder,
                "model": family,
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def _identity(request, profiles, roles, remainder, path_index, model):
    raw = json.dumps(
        {
            "request": asdict(request),
            "profiles": {k: asdict(v) for k, v in sorted(profiles.items())},
            "roles": [asdict(r) for r in sorted(roles, key=lambda r: r.player_id)],
            "remainder": remainder,
            "path_index": path_index,
            "model": model,
        },
        sort_keys=True,
        default=str,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def _empty():
    return dict.fromkeys(STATS, 0)


def sample_game(request, profiles, roles, remainder, path_index, *, family="drive-v1"):
    """Bounded correlated research path. All unallocated events retain a remainder."""
    if (
        family not in ("drive-v1", "aggregate-v1")
        or type(path_index) is not int
        or path_index < 0
        or set(profiles) != {request.home, request.away}
        or set(remainder) != set(profiles)
        or len({r.player_id for r in roles}) != len(roles)
        or any(r.team not in profiles for r in roles)
        or any(
            len(weights) != 4 or any(not _finite(x) or x <= 0 for x in weights)
            for weights in remainder.values()
        )
    ):
        raise ValueError("Invalid game path configuration")
    if request.configuration_sha256 != configuration_digest(
        profiles, roles, remainder, family
    ):
        raise ValueError("Game model configuration digest mismatch")
    digest = _identity(request, profiles, roles, remainder, path_index, family)
    rng = random.Random(int(digest, 16))
    roles = tuple(sorted(roles, key=lambda r: r.player_id))
    by_team = {t: tuple(r for r in roles if r.team == t) for t in profiles}
    active = {r.player_id: rng.random() < r.participation_probability for r in roles}
    records = {r.player_id: _empty() for r in roles}
    rest = {t: _empty() for t in profiles}
    teams = {t: _empty() for t in profiles}
    shared_tempo = 0.9 + 0.2 * rng.random()
    shared_efficiency = 0.85 + 0.3 * rng.random()

    def choose(team, channel):
        options = [
            r for r in by_team[team] if active[r.player_id] and r.shares[channel] > 0
        ]
        weights = [r.shares[channel] for r in options]
        return rng.choices(
            options + [None], weights=weights + [remainder[team][channel]], k=1
        )[0]

    def add(team, role, field, value):
        teams[team][field] += value
        (records[role.player_id] if role else rest[team])[field] += value

    def linked(team, passer, receiver, yards, td):
        add(team, passer, "completions", 1)
        add(team, passer, "passing_yards", yards)
        add(team, receiver, "receptions", 1)
        add(team, receiver, "receiving_yards", yards)
        if td:
            add(team, passer, "passing_tds", 1)
            add(team, receiver, "receiving_tds", 1)
            add(team, None, "points", 6)
            add(team, choose(team, 3), "extra_points_made", 1)
            add(team, None, "points", 1)

    clock = 3600
    turn = request.home if rng.random() < 0.5 else request.away
    drive_count = 0
    environments = {
        t: math.prod(
            r.unavailable_team_multiplier for r in by_team[t] if not active[r.player_id]
        )
        for t in profiles
    }
    while clock > 0 and drive_count < 120:
        team = turn
        opp = request.away if team == request.home else request.home
        profile = profiles[team]
        turn = opp
        drive_count += 1
        add(team, None, "drives", 1)
        if family == "drive-v1":
            max_plays = max(
                1,
                min(
                    20,
                    round(profile.plays_per_drive * shared_tempo + rng.uniform(-2, 2)),
                ),
            )
        else:
            max_plays = max(1, min(20, round(profile.plays_per_drive * shared_tempo)))
        ended = False
        field = 25
        first_down = 35
        downs = 0
        red_zone = False
        for _ in range(max_plays):
            if clock <= 0:
                break
            deficit = teams[opp]["points"] - teams[team]["points"]
            script = (
                (
                    0.12
                    if deficit > 7 and clock < 900
                    else -0.12
                    if deficit < -7 and clock < 900
                    else 0
                )
                if family == "drive-v1"
                else 0
            )
            pass_rate = min(1, max(0, profile.pass_rate + script))
            clock -= max(
                1,
                round(
                    profile.seconds_per_play
                    / shared_tempo
                    * (0.85 if script > 0 else 1.1 if script < 0 else 1)
                ),
            )
            add(team, None, "plays", 1)
            downs += 1
            gain = 0
            if rng.random() < pass_rate:
                passer = choose(team, 0)
                if rng.random() < profile.sack_rate:
                    add(team, passer, "sacks", 1)
                    field = max(1, field - 7)
                    if downs >= 4:
                        ended = True
                        break
                    continue
                receiver = choose(team, 1)
                add(team, passer, "attempts", 1)
                add(team, receiver, "targets", 1)
                draw = rng.random()
                if draw < profile.interception_rate:
                    add(team, passer, "passing_interceptions", 1)
                    ended = True
                    break
                if draw < profile.interception_rate + profile.completion_rate:
                    eff = (
                        shared_efficiency
                        * environments[team]
                        * (receiver.efficiency if receiver else 1)
                        * (passer.efficiency if passer else 1)
                    )
                    yards = round(
                        profile.pass_yards_per_completion * eff + rng.uniform(-5, 5)
                    )
                    yards = max(1 - field, min(100 - field, yards))
                    gain = yards
                    td = field + yards >= 100 or (
                        field >= 80
                        and draw
                        < profile.interception_rate
                        + profile.pass_td_rate * environments[team]
                    )
                    if td:
                        yards = 100 - field
                        gain = yards
                    linked(team, passer, receiver, yards, td)
                    if td:
                        ended = True
                        break
            else:
                runner = choose(team, 2)
                add(team, runner, "carries", 1)
                yards = round(
                    profile.rush_yards_per_carry
                    * shared_efficiency
                    * environments[team]
                    * (runner.efficiency if runner else 1)
                    + rng.uniform(-3, 3)
                )
                yards = max(1 - field, min(100 - field, yards))
                gain = yards
                fumble = rng.random() < profile.rush_fumble_rate
                touchdown = not fumble and (
                    field + yards >= 100
                    or (
                        field >= 80
                        and rng.random() < profile.rush_td_rate * environments[team]
                    )
                )
                if touchdown:
                    yards = 100 - field
                    gain = yards
                add(team, runner, "rushing_yards", yards)
                if fumble:
                    add(team, runner, "rushing_fumbles_lost", 1)
                    ended = True
                    break
                if touchdown:
                    add(team, runner, "rushing_tds", 1)
                    add(team, None, "points", 6)
                    add(team, choose(team, 3), "extra_points_made", 1)
                    add(team, None, "points", 1)
                    ended = True
                    break
            field = max(1, min(99, field + gain))
            if field >= 80 and not red_zone:
                add(team, None, "red_zone_entries", 1)
                red_zone = True
            if field >= first_down:
                add(team, None, "first_downs", 1)
                first_down = min(100, field + 10)
                downs = 0
            if downs >= 4:
                break
        if (
            not ended
            and clock > 0
            and field >= 60
            and rng.random() < profile.field_goal_rate
        ):
            kicker = choose(team, 3)
            add(team, kicker, "field_goals_attempted", 1)
            if rng.random() < profile.field_goal_accuracy:
                add(team, kicker, "field_goals_made", 1)
                add(team, None, "points", 3)
        clock -= min(35, max(0, clock))
    if clock > 0:
        raise ValueError("Incomplete drive budget")
    for team, total in teams.items():
        for field in STATS:
            if total[field] != rest[team][field] + sum(
                records[r.player_id][field] for r in by_team[team]
            ):
                raise ValueError("Team/player reconciliation failed")
        if (
            total["passing_yards"] != total["receiving_yards"]
            or total["completions"] != total["receptions"]
            or total["passing_tds"] != total["receiving_tds"]
            or total["attempts"] != total["targets"]
        ):
            raise ValueError("Passing/receiving reconciliation failed")
    return {
        "model": family,
        "forecast_identity": {
            "season": request.season,
            "week": request.week,
            "game_id": request.game_id,
            "cutoff_utc": request.forecast_cutoff_utc,
            "source_sha256": request.source_sha256,
            "model_id": family,
            "configuration_sha256": request.configuration_sha256,
            "build_sha256": request.build_sha256,
            "seed": request.seed,
        },
        "path_index": path_index,
        "scenario_sha256": digest,
        "game_id": request.game_id,
        "teams": teams,
        "players": {
            r.player_id: {
                "team": r.team,
                "participated": active[r.player_id],
                "stats": records[r.player_id],
            }
            for r in roles
        },
        "remainder": rest,
        "remaining_seconds": max(0, clock),
    }
