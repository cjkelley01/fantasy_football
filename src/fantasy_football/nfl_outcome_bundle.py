"""Versioned league-independent NFL outcome reuse and isolated scoring adapter.

Research-only boundary. No coordinator, source refresh or persisted result reuse
is activated by these functions.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from fractions import Fraction

from fantasy_football.canonical.serialization import snapshot_to_json
from fantasy_football.nfl_game_forecast import STATS, _identity, configuration_digest
from fantasy_football.weekly_engine import RealizedPlayerScore

UNSUPPORTED = {"sack_fumbles_lost", "receiving_fumbles_lost"}
PLAYER_STATS = (
    set(STATS)
    - UNSUPPORTED
    - {"points", "drives", "plays", "first_downs", "red_zone_entries"}
)


def _canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value)
    )


@dataclass(frozen=True)
class ForecastIdentity:
    season: int
    week: int
    game_ids: tuple[str, ...]
    cutoff_utc: str
    source_sha256: str
    model_id: str
    configuration_sha256: str
    game_configurations: tuple[tuple[str, str], ...]
    build_sha256: str
    seed: int
    populations: tuple[tuple[str, str, str], ...]
    teams: tuple[tuple[str, str, str], ...]
    scenarios: tuple[tuple[str, int, str], ...]

    def __post_init__(self):
        if (
            type(self.season) is not int
            or type(self.week) is not int
            or not 1 <= self.week <= 18
            or any(type(g) is not str or not g for g in self.game_ids)
            or not self.game_ids
            or not self.scenarios
            or len({h for _, _, h in self.scenarios}) != len(self.scenarios)
            or tuple(sorted(set(self.game_ids))) != self.game_ids
            or tuple(g for g, _ in self.game_configurations) != self.game_ids
            or any(not _digest(h) for _, h in self.game_configurations)
            or self.configuration_sha256 != _sha(_canonical(self.game_configurations))
            or self.model_id not in ("drive-v1", "aggregate-v1")
            or tuple(g for g, _, _ in self.teams) != self.game_ids
            or any(
                type(a) is not str or type(b) is not str or not a or not b or a >= b
                for _, a, b in self.teams
            )
            or len({p for _, p, _ in self.populations}) != len(self.populations)
            or {g for g, _, _ in self.populations} != set(self.game_ids)
            or any(
                type(p) is not str
                or not p
                or (g, t)
                not in {(id_, team) for id_, a, b in self.teams for team in (a, b)}
                for g, p, t in self.populations
            )
            or len({(g, i) for g, i, _ in self.scenarios}) != len(self.scenarios)
            or any(type(i) is not int or not _digest(h) for g, i, h in self.scenarios)
            or type(self.seed) is not int
            or datetime.fromisoformat(self.cutoff_utc).utcoffset() != timedelta(0)
            or any(
                not _digest(x)
                for x in (
                    self.source_sha256,
                    self.configuration_sha256,
                    self.build_sha256,
                )
            )
        ):
            raise ValueError("Invalid league-independent forecast identity")


@dataclass(frozen=True)
class OutcomeBundle:
    forecast: ForecastIdentity
    first_path: int
    path_count: int
    payloads: tuple[bytes, ...]
    bundle_sha256: str


def _valid_events(row):
    return (
        row["passing_tds"] <= row["completions"]
        and row["completions"] + row["passing_interceptions"] <= row["attempts"]
        and row["receiving_tds"] <= row["receptions"] <= row["targets"]
        and row["rushing_tds"] + row["rushing_fumbles_lost"] <= row["carries"]
        and row["field_goals_made"] <= row["field_goals_attempted"]
        and (row["completions"] or not row["passing_yards"])
        and (row["receptions"] or not row["receiving_yards"])
        and (row["carries"] or not row["rushing_yards"])
    )


def _validate_game(payload, game_id, index, forecast):
    if (
        set(payload)
        != {
            "game_id",
            "model",
            "forecast_identity",
            "scenario_sha256",
            "path_index",
            "teams",
            "players",
            "remainder",
            "remaining_seconds",
        }
        or type(payload["remaining_seconds"]) is not int
        or payload["remaining_seconds"] != 0
    ):
        raise ValueError("Expected complete regulation game schema")

    if (
        payload.get("game_id") != game_id
        or payload.get("path_index") != index
        or not _digest(payload.get("scenario_sha256"))
    ):
        raise ValueError("Incorrect absolute game/path identity")
    expected = {
        "season": forecast.season,
        "week": forecast.week,
        "game_id": game_id,
        "cutoff_utc": forecast.cutoff_utc,
        "source_sha256": forecast.source_sha256,
        "model_id": forecast.model_id,
        "configuration_sha256": dict(forecast.game_configurations).get(game_id),
        "build_sha256": forecast.build_sha256,
        "seed": forecast.seed,
    }
    if (
        _canonical(payload.get("forecast_identity")) != _canonical(expected)
        or payload.get("model") != forecast.model_id
    ):
        raise ValueError("Game forecast identity mismatch")
    if (
        type(index) is not int
        or (game_id, index, payload["scenario_sha256"]) not in forecast.scenarios
    ):
        raise ValueError("Unexpected deterministic scenario")
    teams = payload["teams"]
    players = payload["players"]
    remainder = payload["remainder"]
    if (
        any(
            not isinstance(p, dict) or set(p) != {"team", "participated", "stats"}
            for p in players.values()
        )
        or (game_id, *sorted(teams)) not in forecast.teams
        or {pid: p["team"] for pid, p in players.items()}
        != {pid: t for g, pid, t in forecast.populations if g == game_id}
        or len(teams) != 2
        or set(teams) != set(remainder)
        or any(
            p["team"] not in teams or type(p["participated"]) is not bool
            for p in players.values()
        )
    ):
        raise ValueError("Invalid outcome population")
    for team, counts in teams.items():
        members = [p for p in players.values() if p["team"] == team]
        records = [remainder[team], *(p["stats"] for p in members)]
        if (
            set(counts) != set(STATS)
            or any(
                set(row) != set(STATS) or any(type(v) is not int for v in row.values())
                for row in (counts, *records)
            )
            or any(not _valid_events(row) for row in (counts, *records))
            or any(counts[k] != 0 for k in UNSUPPORTED)
            or counts["attempts"] != counts["targets"]
            or counts["plays"]
            != counts["attempts"] + counts["sacks"] + counts["carries"]
            or counts["completions"] + counts["passing_interceptions"]
            > counts["attempts"]
            or counts["points"]
            != 6 * (counts["passing_tds"] + counts["rushing_tds"])
            + 3 * counts["field_goals_made"]
            + counts["extra_points_made"]
            or any(
                any(v < 0 for k, v in r.items() if not k.endswith("_yards"))
                for r in [counts, *records]
            )
            or any(
                any(p["stats"].get(k) for k in set(STATS) - PLAYER_STATS)
                for p in members
            )
            or any(any(p["stats"].values()) for p in members if not p["participated"])
        ):
            raise ValueError("Invalid or contradictory statistical outcome")
        # Both v1 samplers award one successful kick on every offensive touchdown.
        if counts["extra_points_made"] != counts["passing_tds"] + counts["rushing_tds"]:
            raise ValueError(
                f"Invalid extra points for game {game_id}, team {team}, path {payload['path_index']}"
            )
        if any(counts[name] != sum(r[name] for r in records) for name in counts):
            raise ValueError("Unreconciled NFL team totals")
        for left, right in (
            ("passing_yards", "receiving_yards"),
            ("completions", "receptions"),
            ("passing_tds", "receiving_tds"),
        ):
            if (left in counts or right in counts) and (
                left not in counts
                or right not in counts
                or counts[left] != counts[right]
            ):
                raise ValueError("Unreconciled linked passing production")


def seal_bundle(forecast, first_path, path_count, payloads):
    if (
        type(first_path) is not int
        or first_path < 0
        or type(path_count) is not int
        or not 1 <= path_count <= 128
    ):
        raise ValueError("Private weekly path budget exceeded")
    index = {}
    for value in payloads:
        key = (value["path_index"], value["game_id"])
        if key in index:
            raise ValueError("Duplicate absolute game path")
        _validate_game(value, key[1], key[0], forecast)
        index[key] = _canonical(value)
    keys = tuple(
        (i, g)
        for i in range(first_path, first_path + path_count)
        for g in forecast.game_ids
    )
    if set(index) != set(keys) or {(i, g) for g, i, _ in forecast.scenarios} != set(
        keys
    ):
        raise ValueError("Incomplete or extra absolute paths")
    raw = tuple(index[key] for key in keys)
    digest = _sha(
        _canonical(
            {
                "version": "nfl-outcome-bundle-v2",
                "forecast": asdict(forecast),
                "first_path": first_path,
                "path_count": path_count,
                "payload_sha256": [_sha(x) for x in raw],
            }
        )
    )
    return OutcomeBundle(forecast, first_path, path_count, raw, digest)


def encode_bundle(bundle: OutcomeBundle) -> bytes:
    """Portable canonical bytes for an independently pinned private artifact."""
    checked = seal_bundle(
        bundle.forecast,
        bundle.first_path,
        bundle.path_count,
        (json.loads(raw) for raw in bundle.payloads),
    )
    if checked != bundle:
        raise ValueError("Invalid sealed outcome bundle")
    return _canonical(
        {
            "version": "nfl-outcome-bundle-v2",
            "forecast": asdict(bundle.forecast),
            "first_path": bundle.first_path,
            "path_count": bundle.path_count,
            "payloads": [json.loads(raw) for raw in bundle.payloads],
            "bundle_sha256": bundle.bundle_sha256,
        }
    )


def reopen_bundle(raw: bytes, expected_sha256: str) -> OutcomeBundle:
    """Verify exact artifact bytes against the separately retained bundle identity."""
    value = json.loads(raw)
    if value["version"] != "nfl-outcome-bundle-v2":
        raise ValueError("Unsupported outcome bundle version")
    spec = value["forecast"]
    for key in ("teams", "populations", "scenarios"):
        spec[key] = tuple(map(tuple, spec[key]))
    spec["game_ids"] = tuple(spec["game_ids"])
    spec["game_configurations"] = tuple(tuple(x) for x in spec["game_configurations"])
    bundle = seal_bundle(
        ForecastIdentity(**spec),
        value["first_path"],
        value["path_count"],
        value["payloads"],
    )
    if bundle.bundle_sha256 != expected_sha256 or encode_bundle(bundle) != raw:
        raise ValueError("Outcome bundle identity mismatch")
    return bundle


@dataclass(frozen=True)
class LeagueScoringBinding:
    league_id: int
    season: int
    snapshot_sha256: str
    stat_mapping: tuple[tuple[int, str], ...]
    player_mapping: tuple[tuple[int, str], ...]
    review_reference: str


@dataclass(frozen=True)
class LeaguePathScores:
    league_id: int
    snapshot_sha256: str
    bundle_sha256: str
    absolute_path: int
    scenario_sha256: tuple[str, ...]
    scoring_binding_sha256: str
    scores: tuple[RealizedPlayerScore, ...]


def score_bundle(bundle, expected_forecast, snapshot, binding):
    """Apply explicit league scoring without mutating reusable NFL outcomes."""
    if bundle.forecast != expected_forecast:
        raise ValueError("Forecast identity mismatch")
    verified = seal_bundle(
        bundle.forecast,
        bundle.first_path,
        bundle.path_count,
        [json.loads(p) for p in bundle.payloads],
    )
    if verified != bundle:
        raise ValueError("Outcome seal mismatch")
    digest = _sha(snapshot_to_json(snapshot).encode())
    if (
        (binding.league_id, binding.season, binding.snapshot_sha256)
        != (snapshot.league_id, snapshot.season, digest)
        or snapshot.season != bundle.forecast.season
        or not snapshot.first_simulation_week
        <= bundle.forecast.week
        <= snapshot.final_simulation_week
        or not binding.review_reference
    ):
        raise ValueError("League scoring identity mismatch")
    stat_map = dict(binding.stat_mapping)
    players = dict(binding.player_mapping)
    rules = snapshot.rules.scoring
    if (
        not set(stat_map.values()) <= PLAYER_STATS
        or len(stat_map) != len(binding.stat_mapping)
        or set(stat_map) != {r.stat_id for r in rules}
        or len(set(stat_map.values())) != len(stat_map)
        or any(r.overrides for r in rules)
    ):
        raise ValueError("Unresolved scoring rule mapping")
    if (
        len(players) != len(binding.player_mapping)
        or set(players) != {p.player_id for p in snapshot.players}
        or len(set(players.values())) != len(players)
    ):
        raise ValueError("Unresolved fantasy player identity mapping")
    result = []
    signature = _sha(_canonical(asdict(binding)))
    for i in range(bundle.path_count):
        block = [
            json.loads(p)
            for p in bundle.payloads[
                i * len(bundle.forecast.game_ids) : (i + 1)
                * len(bundle.forecast.game_ids)
            ]
        ]
        actual = {}
        for game in block:
            for pid, p in game["players"].items():
                if pid in actual:
                    raise ValueError("Player duplicated across NFL games")
                actual[pid] = p["stats"]
        out = []
        for pid, nfl in sorted(players.items()):
            if nfl not in actual or any(
                name not in actual[nfl] for name in stat_map.values()
            ):
                raise ValueError("Missing NFL statistical evidence")
            points = sum(
                (
                    Fraction(str(r.points)) * actual[nfl][stat_map[r.stat_id]]
                    for r in rules
                ),
                Fraction(0),
            )
            out.append(
                RealizedPlayerScore(
                    pid, snapshot.season, bundle.forecast.week, float(points)
                )
            )
        result.append(
            LeaguePathScores(
                snapshot.league_id,
                digest,
                bundle.bundle_sha256,
                bundle.first_path + i,
                tuple(g["scenario_sha256"] for g in block),
                signature,
                tuple(out),
            )
        )
    return tuple(result)


def require_paired(left, right):
    """Pair only the same league scoring context and exact absolute NFL paths."""
    if len(left) != len(right) or not left:
        raise ValueError("Incomplete paired exposure")
    for a, b in zip(left, right, strict=True):
        if (
            a.league_id,
            a.snapshot_sha256,
            a.bundle_sha256,
            a.absolute_path,
            a.scenario_sha256,
            a.scoring_binding_sha256,
        ) != (
            b.league_id,
            b.snapshot_sha256,
            b.bundle_sha256,
            b.absolute_path,
            b.scenario_sha256,
            b.scoring_binding_sha256,
        ):
            raise ValueError("Incompatible paired NFL path identity")
    return tuple(zip(left, right, strict=True))


def game_manifest(request, profiles, roles, remainder, family, indices):
    """Derive independent expectations before generating any outcomes."""
    if (
        configuration_digest(profiles, roles, remainder, family)
        != request.configuration_sha256
    ):
        raise ValueError("Game configuration mismatch")
    g = request.game_id
    return (
        tuple(sorted((g, r.player_id, r.team) for r in roles)),
        ((g, *sorted(profiles)),),
        tuple(
            (g, i, _identity(request, profiles, roles, remainder, i, family))
            for i in indices
        ),
    )
