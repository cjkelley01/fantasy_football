"""Offline typed audit catalog for pinned public NFL research assets."""

import argparse
import csv
import gzip
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from hashlib import file_digest
from pathlib import Path
from time import monotonic

SEASON_ASSETS = {
    "stats_player": ("stats_player_week_", "player_game"),
    "stats_team": ("stats_team_week_", "team_game"),
    "weekly_rosters": ("roster_weekly_", "roster_week"),
    "snap_counts": ("snap_counts_", "snaps"),
}
SIGNED_SCORING = {
    "passing_yards": ".04",
    "passing_tds": "4",
    "passing_interceptions": "-2",
    "rushing_yards": ".1",
    "receiving_yards": ".1",
    "rushing_tds": "6",
    "receiving_tds": "6",
    "special_teams_tds": "6",
    "receptions": "1",
    "passing_2pt_conversions": "2",
    "rushing_2pt_conversions": "2",
    "receiving_2pt_conversions": "2",
    "sack_fumbles_lost": "-2",
    "rushing_fumbles_lost": "-2",
    "receiving_fumbles_lost": "-2",
}
SCORING_ID = "nflfastr-ppr-component-audit-v1"
OPPORTUNITY = (
    "attempts",
    "carries",
    "targets",
    "completions",
    "passing_air_yards",
    "receiving_air_yards",
)
GAME_FIELDS = (
    "game_id",
    "season",
    "week",
    "game_type",
    "gameday",
    "gametime",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "stadium_id",
    "roof",
    "surface",
    "espn",
    "pfr",
)
PLAYER_FIELDS = ("gsis_id", "espn_id", "pfr_id", "position")
STATS_FIELDS = (
    "game_id",
    "season",
    "week",
    "season_type",
    "team",
    "opponent_team",
    *OPPORTUNITY,
)
ROSTER_FIELDS = (
    "season",
    "week",
    "game_type",
    "team",
    "gsis_id",
    "espn_id",
    "pfr_id",
    "position",
    "status",
)
SNAP_FIELDS = (
    "game_id",
    "season",
    "week",
    "game_type",
    "team",
    "opponent",
    "pfr_player_id",
    "position",
    "offense_snaps",
    "defense_snaps",
    "st_snaps",
    "offense_pct",
    "defense_pct",
    "st_pct",
)
TABLES = {
    "games": GAME_FIELDS,
    "players": PLAYER_FIELDS,
    "player_game": (
        *STATS_FIELDS,
        "player_id",
        "position",
        *SIGNED_SCORING,
        "fantasy_points_ppr",
    ),
    "team_game": (*STATS_FIELDS, *SIGNED_SCORING),
    "roster_week": ROSTER_FIELDS,
    "snaps": SNAP_FIELDS,
}
TEXT_FIELDS = {
    "game_id",
    "game_type",
    "season_type",
    "gameday",
    "gametime",
    "home_team",
    "away_team",
    "stadium_id",
    "roof",
    "surface",
    "espn",
    "pfr",
    "gsis_id",
    "espn_id",
    "pfr_id",
    "position",
    "team",
    "opponent_team",
    "opponent",
    "pfr_player_id",
    "status",
    "player_id",
}
REAL_FIELDS = {"fantasy_points_ppr", "offense_pct", "defense_pct", "st_pct"}
KEYS = {
    "games": ("game_id",),
    "players": ("gsis_id",),
    "player_game": ("game_id", "player_id"),
    "team_game": ("game_id", "team"),
    "snaps": ("game_id", "team", "pfr_player_id"),
    "roster_week": ("season", "week", "game_type", "team", "gsis_id"),
}


def _value(name, value):
    if value in (None, "", "NA"):
        return None
    if name in TEXT_FIELDS:
        return value
    number = float(value) if name in REAL_FIELDS else int(value)
    if not math.isfinite(number):
        raise ValueError(f"Nonfinite value in {name}")
    return number


def audit_ppr(components):
    """Rescore the cited nflfastR PPR components in exact decimal arithmetic."""
    if any(components[field] is None for field in SIGNED_SCORING):
        return None
    return sum(
        Decimal(weight) * components[field] for field, weight in SIGNED_SCORING.items()
    )


def prior_game_candidate(event_date: str, target_date: str) -> bool:
    """Conservative retrospective date boundary; does not assert availability."""
    return date.fromisoformat(event_date) < date.fromisoformat(target_date)


def observed_by(retrieved_at: str, forecast_cutoff: str) -> bool:
    """Whether these exact bytes were locally observed by the proposed cutoff."""
    retrieved = datetime.fromisoformat(retrieved_at)
    cutoff = datetime.fromisoformat(forecast_cutoff)
    if retrieved.utcoffset() is None or cutoff.utcoffset() is None:
        raise ValueError("Observation and cutoff require UTC offsets.")
    return retrieved <= cutoff


def _asset_table(tag, name):
    if (tag, name) == ("players", "players.csv.gz"):
        return "players", None
    if (tag, name) == ("schedules", "games.csv.gz"):
        return "games", None
    if tag not in SEASON_ASSETS:
        raise ValueError("Unrecognized NFL asset family.")
    prefix, table = SEASON_ASSETS[tag]
    match = re.fullmatch(re.escape(prefix) + r"(20\d\d)\.csv\.gz", name)
    if match is None:
        raise ValueError("Unrecognized season asset filename.")
    return table, int(match[1])


def _verified_assets(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != 1:
        raise ValueError("Unsupported NFL source manifest.")
    verified = {}
    for asset in manifest["assets"]:
        key = _asset_table(asset["tag"], asset["name"])
        if (
            key in verified
            or asset["license"] != "https://creativecommons.org/licenses/by/4.0/"
        ):
            raise ValueError("Duplicated asset scope or unresolved source terms.")
        if not asset["attribution"] or not asset["rights_source"]:
            raise ValueError("Asset attribution or terms reference is missing.")
        source = root / asset["name"]
        with source.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if digest != asset["sha256"] or source.stat().st_size != asset["bytes"]:
            raise ValueError(f"Source bytes differ from the pin: {source.name}")
        observed_by(
            asset["local_write_completed_utc"], asset["local_write_completed_utc"]
        )
        verified[key] = asset
    seasons = sorted({season for _, season in verified if season is not None})
    expected = {
        (table, season) for _, table in SEASON_ASSETS.values() for season in seasons
    }
    if not seasons or set(verified) != expected | {("players", None), ("games", None)}:
        raise ValueError(
            "The NFL manifest does not identify a complete catalog cohort."
        )
    return verified, seasons


def _read_rows(source, table, season, seasons):
    with gzip.open(source, "rt", newline="", encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        fields = TABLES[table]
        if (
            not rows.fieldnames
            or len(set(rows.fieldnames)) != len(rows.fieldnames)
            or not set(fields) <= set(rows.fieldnames)
        ):
            raise ValueError(f"Unexpected columns in {source.name}")
        for line, raw in enumerate(rows, start=2):
            if (
                len(raw) != len(rows.fieldnames)
                or None in raw
                or any(value is None for value in raw.values())
            ):
                raise ValueError(f"Malformed CSV record: {source.name}:{line}")
            if table == "games" and _value("season", raw["season"]) not in seasons:
                continue
            if season is not None and _value("season", raw["season"]) != season:
                raise ValueError(f"Unexpected season in {source.name}:{line}")
            yield (source.name, line, *(_value(field, raw[field]) for field in fields))


def _count(db, query):
    return db.execute(query).fetchone()[0]


def _coverage(db):
    details = {}
    for table, key in KEYS.items():
        group = ",".join(key)
        nulls = " OR ".join(f"{field} IS NULL" for field in key)
        details[table] = {
            "rows": _count(db, f"SELECT count(*) FROM {table}"),
            "missing_key_rows": _count(
                db, f"SELECT count(*) FROM {table} WHERE {nulls}"
            ),
            "duplicate_key_groups": _count(
                db,
                f"SELECT count(*) FROM (SELECT 1 FROM {table} WHERE NOT ({nulls}) GROUP BY {group} HAVING count(*)>1)",
            ),
        }
        if "season" in TABLES[table]:
            details[table]["by_season"] = dict(
                db.execute(f"SELECT season,count(*) FROM {table} GROUP BY season")
            )
        if "game_id" in TABLES[table] and table != "games":
            details[table]["orphan_games"] = _count(
                db,
                f"SELECT count(*) FROM {table} row LEFT JOIN games g USING(game_id) WHERE g.game_id IS NULL",
            )
    for table, opponent in (
        ("player_game", "opponent_team"),
        ("team_game", "opponent_team"),
        ("snaps", "opponent"),
    ):
        details[table]["game_context_conflicts"] = _count(
            db,
            f"""SELECT count(*) FROM {table} r JOIN games g USING(game_id)
                    WHERE r.season IS NOT g.season OR r.week IS NOT g.week OR NOT COALESCE((
                       (r.team=g.home_team AND r.{opponent}=g.away_team)
                       OR (r.team=g.away_team AND r.{opponent}=g.home_team)
                    ), 0)""",
        )
    details["team_game"]["games_without_exact_two_team_rows"] = _count(
        db,
        """SELECT count(*) FROM (
            SELECT g.game_id FROM games g LEFT JOIN team_game t USING(game_id)
            GROUP BY g.game_id HAVING count(DISTINCT t.team)!=2 OR count(t.team)!=2
        )""",
    )
    details["roster_week"]["multiple_team_groups"] = _count(
        db,
        """SELECT count(*) FROM (
            SELECT 1 FROM roster_week WHERE gsis_id IS NOT NULL
            GROUP BY season,week,game_type,gsis_id HAVING count(DISTINCT team)>1
        )""",
    )
    return details


def _identity_views(db):
    for namespace in ("espn", "pfr"):
        field = f"{namespace}_id"
        db.execute(f"""
            CREATE VIEW {namespace}_crosswalk AS
              SELECT gsis_id,{field} FROM players p
              WHERE gsis_id IS NOT NULL AND {field} IS NOT NULL
                AND (SELECT count(*) FROM players WHERE gsis_id=p.gsis_id)=1
                AND (SELECT count(*) FROM players WHERE {field}=p.{field})=1
        """)


def _identity_audit(db):
    return {
        "espn_mapped_player_game_rows": _count(
            db,
            "SELECT count(*) FROM player_game g JOIN espn_crosswalk x ON g.player_id=x.gsis_id",
        ),
        "snap_rows_mapped_to_gsis": _count(
            db,
            "SELECT count(*) FROM snaps s JOIN pfr_crosswalk x ON s.pfr_player_id=x.pfr_id",
        ),
        "roster_rows_crosswalk_disagreements": _count(
            db,
            "SELECT count(*) FROM roster_week r JOIN espn_crosswalk x USING(gsis_id) WHERE r.espn_id IS NOT NULL AND r.espn_id!=x.espn_id",
        ),
        "espn_mapping_by_season_position": [
            list(row)
            for row in db.execute("""
            SELECT season,g.position,count(*),count(x.espn_id) FROM player_game g
            LEFT JOIN espn_crosswalk x ON g.player_id=x.gsis_id
            GROUP BY season,g.position ORDER BY season,g.position
        """)
        ],
        "pfr_crosswalk_rows": _count(db, "SELECT count(*) FROM pfr_crosswalk"),
        "espn_crosswalk_rows": _count(db, "SELECT count(*) FROM espn_crosswalk"),
    }


def _temporal_audit(db):
    acceptance = {}
    for season, cutoff_date in db.execute(
        "SELECT season,max(gameday) FROM games WHERE game_type='REG' GROUP BY season ORDER BY season"
    ):
        # The second gate is a conservative UTC cutoff at the start of that
        # date. No game kickoff or historical release time is reconstructed.
        cutoff = f"{cutoff_date}T00:00:00+00:00"
        rows = tuple(
            db.execute(
                """SELECT g.gameday,s.manifest_json FROM player_game p
                   JOIN games g USING(game_id) JOIN source_assets s ON s.name=p.source_name
                   WHERE g.season=? AND g.game_type='REG'""",
                (season,),
            )
        )
        prior = [
            json.loads(asset_json)
            for event_date, asset_json in rows
            if prior_game_candidate(event_date, cutoff_date)
        ]
        acceptance[season] = {
            "target_date_eastern": cutoff_date,
            "earlier_game_rows": len(prior),
            "same_day_or_later_excluded": len(rows) - len(prior),
            "exact_observation_available_by_cutoff": sum(
                observed_by(asset["local_write_completed_utc"], cutoff)
                for asset in prior
            ),
        }
    return acceptance


def _scoring_audit(db):
    fields = ",".join(SIGNED_SCORING)
    counts = Counter()
    for row in db.execute(f"SELECT {fields},fantasy_points_ppr FROM player_game"):
        score = audit_ppr(dict(zip(SIGNED_SCORING, row[:-1], strict=True)))
        if score is None or row[-1] is None:
            counts["missing_components_or_reference"] += 1
        elif abs(score - Decimal(str(row[-1]))) <= Decimal("0.000001"):
            counts["agrees"] += 1
        else:
            counts["differs"] += 1
    return dict(counts)


def build_catalog(source_root: Path, destination: Path) -> dict:
    """Rebuild the typed tables offline. Source rows stay inspectable, including gaps."""
    start = monotonic()
    verified, seasons = _verified_assets(source_root)
    with destination.open("xb"):
        pass
    with closing(sqlite3.connect(destination)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            "CREATE TABLE source_assets (name TEXT PRIMARY KEY, manifest_json TEXT NOT NULL) STRICT"
        )
        db.execute(
            "CREATE TABLE scoring_transform (transform_id TEXT PRIMARY KEY, weights_json TEXT NOT NULL) STRICT"
        )
        db.execute(
            "INSERT INTO scoring_transform VALUES (?,?)",
            (SCORING_ID, json.dumps(SIGNED_SCORING, sort_keys=True)),
        )
        for table, fields in TABLES.items():
            typed = ",".join(
                f"{field} {'TEXT' if field in TEXT_FIELDS else 'REAL' if field in REAL_FIELDS else 'INTEGER'}"
                for field in fields
            )
            db.execute(
                f"CREATE TABLE {table} (source_name TEXT NOT NULL REFERENCES source_assets(name), source_line INTEGER NOT NULL,{typed}, PRIMARY KEY(source_name,source_line)) STRICT"
            )
        for (table, season), asset in verified.items():
            if monotonic() - start > 120:
                raise TimeoutError("Offline catalog time budget exhausted.")
            db.execute(
                "INSERT INTO source_assets VALUES (?,?)",
                (asset["name"], json.dumps(asset, sort_keys=True)),
            )
            placeholders = ",".join("?" for _ in range(len(TABLES[table]) + 2))
            db.executemany(
                f"INSERT INTO {table} VALUES ({placeholders})",
                _read_rows(source_root / asset["name"], table, season, seasons),
            )
        db.execute("CREATE INDEX player_gsis_lookup ON players(gsis_id)")
        db.execute("CREATE INDEX player_espn_lookup ON players(espn_id)")
        db.execute("CREATE INDEX player_pfr_lookup ON players(pfr_id)")
        db.execute("CREATE INDEX games_id_lookup ON games(game_id)")
        _identity_views(db)
        result = {
            "seasons": seasons,
            "coverage": _coverage(db),
            "identity": _identity_audit(db),
            "temporal": _temporal_audit(db),
            "scoring": {"transform_id": SCORING_ID, **_scoring_audit(db)},
            "historical_publication_verified": False,
        }
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("SQLite catalog integrity check failed.")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(build_catalog(args.source_root, args.destination), indent=2))


if __name__ == "__main__":
    main()
