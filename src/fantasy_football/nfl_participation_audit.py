"""Read-only Track B participation-source metadata audit (no outcome scoring)."""

import argparse
import json
import sqlite3
from contextlib import closing
from hashlib import file_digest
from pathlib import Path


def audit(catalog: Path, expected_sha256: str) -> dict:
    path = catalog.resolve(strict=True)
    if any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Use a sealed catalog without journal sidecars.")
    before = path.stat()
    with path.open("rb") as source:
        actual = file_digest(source, "sha256").hexdigest()
    if actual != expected_sha256:
        raise ValueError("Catalog digest mismatch.")
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        db.execute("PRAGMA query_only=ON")
        # Only historical enrollment/identity metadata, never target outcome values.
        rosters = db.execute("""
            SELECT season,position,count(*),count(gsis_id) FROM roster_week
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            AND position IN ('QB','RB','WR','TE')
            GROUP BY season,position ORDER BY season,position
        """).fetchall()
        duplicates = db.execute("""
            SELECT count(*) FROM (
                SELECT season,week,gsis_id FROM roster_week
                WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
                AND position IN ('QB','RB','WR','TE') AND gsis_id IS NOT NULL
                GROUP BY season,week,gsis_id HAVING count(*)>1
            )
        """).fetchone()[0]
        status = db.execute("""
            SELECT status,count(*) FROM roster_week
            WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            AND position IN ('QB','RB','WR','TE') GROUP BY status ORDER BY status
        """).fetchall()
        snaps = db.execute("""
            SELECT s.position,count(*),count(x.gsis_id) FROM snaps s
            LEFT JOIN pfr_crosswalk x ON x.pfr_id=s.pfr_player_id
            WHERE s.season BETWEEN 2020 AND 2023 AND s.game_type='REG'
            AND s.position IN ('QB','RB','WR','TE') GROUP BY s.position ORDER BY s.position
        """).fetchall()
        # Candidate roster rows only: a join establishes metadata compatibility,
        # never completeness, participation, or cutoff-time enrollment.
        candidate_games = db.execute("""
            WITH schedule AS (
                SELECT season,week,game_id,home_team AS team FROM games
                WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
                UNION ALL
                SELECT season,week,game_id,away_team FROM games
                WHERE season BETWEEN 2020 AND 2023 AND game_type='REG'
            ), joined AS (
                SELECT r.source_name,r.source_line,r.season,r.position,r.gsis_id,
                       count(s.game_id) AS matched_games
                FROM roster_week r LEFT JOIN schedule s
                  ON s.season=r.season AND s.week=r.week AND s.team=r.team
                WHERE r.season BETWEEN 2020 AND 2023 AND r.game_type='REG'
                  AND r.position IN ('QB','RB','WR','TE')
                GROUP BY r.source_name,r.source_line,r.season,r.position,r.gsis_id
            )
            SELECT season,position,count(*),sum(gsis_id IS NULL),
                   sum(matched_games=0),sum(matched_games>1),
                   sum(gsis_id IS NOT NULL AND matched_games=1)
            FROM joined GROUP BY season,position ORDER BY season,position
        """).fetchall()
        roster_fields = [row[1] for row in db.execute("PRAGMA table_info(roster_week)")]
    with path.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != actual:
            raise ValueError("Catalog content changed during metadata audit.")
    if any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Catalog journal appeared during metadata audit.")
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    ):
        raise ValueError("Catalog changed during metadata audit.")
    return {
        "contract": "participation-source-metadata-v2",
        "catalog_sha256": actual,
        "seasons": [2020, 2021, 2022, 2023],
        "roster_coverage": rosters,
        "duplicate_roster_player_week_keys": duplicates,
        "roster_status_counts": status,
        "snap_identity_coverage": snaps,
        "roster_fields": roster_fields,
        "candidate_game_columns": [
            "season",
            "position",
            "roster_rows",
            "missing_identity",
            "no_game",
            "ambiguous_game",
            "identified_unique_game",
        ],
        "candidate_game_coverage": candidate_games,
        "qualified_validation_weeks": 0,
        "qualified_evaluation_rows": 0,
        "pregame_population_established": False,
        "settled_participation_labels_established": False,
        "outcome_values_read": False,
        "empirical_evaluation_executed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--catalog-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.catalog, args.catalog_sha256), indent=2))


if __name__ == "__main__":
    main()
