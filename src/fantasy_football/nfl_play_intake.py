"""Pinned local NFL research inputs. No fetching, fitting or protected evaluation."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
from math import isfinite
import re

from fantasy_football.nfl_drive_history import PBP, prepare_game

RECEIPT = "2559d37ea3eeb22409db20540c4866fdb02a0c88bcf1cca8c76fdebf0d7df7dd"
PARTICIPATION = {
    2020: "dbabfbef30c7e1657d566cad44dd1a9db434ae6aab1321b38b6a87f0fd963dba",
    2021: "bc16b14c7043e780f995f914331e2f7ebd6661d024e61a2c892d560af04d9af1",
    2022: "5f8d349316bf68de487ee0eb926706e65f5a8e37078c1faa37cb07cda2bf9e5e",
    2023: "b157736972248e6f71e0c5ad6c1010b71375a500a63944dc4956c65de263e5a6",
}
PART_FIELDS = (
    "nflverse_game_id",
    "play_id",
    "possession_team",
    "offense_players",
    "defense_players",
    "n_offense",
    "n_defense",
)
PLAY_FIELDS = (
    "season",
    "season_type",
    "week",
    "game_id",
    "play_id",
    "home_team",
    "away_team",
    "posteam",
    "defteam",
    "fixed_drive",
    "drive_time_of_possession",
    "play_type",
    "sack",
    "complete_pass",
    "passing_yards",
    "rushing_yards",
    "interception",
    "fumble_lost",
    "pass_touchdown",
    "rush_touchdown",
)


def _verified(path, expected, cap):
    path = Path(path)
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap or sha256(data).hexdigest() != expected:
        raise ValueError(f"Unapproved bytes or size for {path.name}")
    return data


def checked_rows(folder, season, *, family, extra_fields=()):
    """Read a pinned asset once, project reviewed fields, reject truncation."""
    if (
        type(season) is not int
        or family not in ("participation", "pbp")
        or season not in PARTICIPATION
    ):
        raise ValueError("Unsupported NFL research partition or family")
    folder = Path(folder)
    if family == "participation":
        _verified(folder / "receipt.json", RECEIPT, 16384)
        name, expected, fields = (
            f"pbp_participation_{season}.parquet",
            PARTICIPATION[season],
            PART_FIELDS,
        )
    else:
        name, expected, fields = (
            f"play_by_play_{season}.parquet",
            PBP[season],
            PLAY_FIELDS + ("field_goal_result",),
        )
    fields += extra_fields
    data = _verified(folder / name, expected, 32 * 1024**2)
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except (ImportError, OSError) as exc:
        raise RuntimeError(
            "Approved PyArrow 27.0.0 Parquet runtime unavailable"
        ) from exc
    if pa.__version__ != "27.0.0":
        raise RuntimeError("Unreviewed PyArrow version")
    with pq.ParquetFile(pa.BufferReader(data)) as source:
        names = source.schema_arrow.names
        if len(names) != len(set(names)) or not set(fields) <= set(names):
            raise ValueError(
                f"Missing or ambiguous {family} columns {season}: {sorted(set(fields) - set(names))}"
            )
        rows = []
        count = 0
        for batch in source.iter_batches(
            batch_size=1024, columns=list(fields), use_threads=False
        ):
            count += batch.num_rows
            if count > 100000:
                raise ValueError(f"Excess rows {name}")
            rows.extend(batch.to_pylist())
        if len(rows) != count or not count or count != source.metadata.num_rows:
            raise ValueError(f"Incomplete {name}: {count}/{source.metadata.num_rows}")

    return rows


def _integer(value, field, game):
    if (
        type(value) not in (int, float)
        or not isfinite(value)
        or int(value) != value
        or value < 0
    ):
        raise ValueError(f"Invalid {field} for {game}")
    return int(value)


def audit_participation(rows, *, season, expected):
    """expected maps every independently inventoried (game, play) to offense and defense ID pools."""
    if type(season) is not int or season not in PARTICIPATION or not expected:
        raise ValueError("Expected reviewed participation population")
    seen = set()
    counts = Counter()
    for row in rows:
        if not set(PART_FIELDS) <= row.keys():
            raise ValueError(f"Missing participation fields {season}")
        game = row["nflverse_game_id"]
        key = (game, _integer(row["play_id"], "play_id", game))
        if (
            not isinstance(game, str)
            or not game.startswith(f"{season}_")
            or key in seen
            or key not in expected
        ):
            raise ValueError(f"Unexpected or duplicate participation play {key}")
        seen.add(key)
        team, offense, defense = expected[key]
        if not team or team != row["possession_team"] or set(offense) & set(defense):
            raise ValueError(f"Inconsistent team assignment {key}")
        for side, pool in (("offense", offense), ("defense", defense)):
            raw = row[side + "_players"]
            players = raw.split(";") if isinstance(raw, str) else []
            if (
                not players
                or any(not re.fullmatch(r"\d{2}-\d{7}", p) for p in players)
                or len(set(players)) != len(players)
                or not set(players) <= set(pool)
                or len(players) != _integer(row["n_" + side], side, key)
            ):
                raise ValueError(f"Invalid {side} population {key}")
            counts[side] += len(players)
    if seen != set(expected):
        raise ValueError(
            f"Missing participation plays for {season}: {len(expected) - len(seen)}"
        )
    return dict(
        season=season,
        plays=len(seen),
        games=len({g for g, _ in seen}),
        appearances=dict(counts),
    )


def reviewed_game(rows, *, all_plays, **game):
    """Restrict one complete reviewed game to an independent eligibility inventory."""
    key = game["game"]
    if game["season"] not in (2020, 2021, 2022):
        raise ValueError(f"Development games only {key}")
    seen = set()
    selected = []
    for row in rows:
        if (
            not set(PLAY_FIELDS) <= row.keys()
            or row.get("game_id") != key
            or row["season_type"] != "REG"
            or (row["season"], row["week"]) != (game["season"], game["week"])
            or (row["home_team"], row["away_team"]) != game["teams"]
        ):
            raise ValueError(f"Schedule or schema mismatch {key}")
        pid = _integer(row["play_id"], "play_id", key)
        if pid in seen or pid not in all_plays:
            raise ValueError(f"Unexpected play {key}/{pid}")
        seen.add(pid)
        if pid in game["expected_plays"]:
            if row["play_type"] == "field_goal" and "field_goal_result" not in row:
                raise ValueError(f"Missing kick result {key}/{pid}")
            selected.append(
                dict(
                    row,
                    play_id=pid,
                    fixed_drive=_integer(row["fixed_drive"], "fixed_drive", key),
                )
            )
    if seen != set(all_plays) or len(seen) != len(all_plays):
        raise ValueError(f"Incomplete raw population {key}")
    return prepare_game(selected, **game)
