import csv
import gzip
import hashlib
import json
import sqlite3
from contextlib import closing

import pytest

from fantasy_football.nfl_research_catalog import (
    SIGNED_SCORING,
    TABLES,
    audit_ppr,
    build_catalog,
    observed_by,
    prior_game_candidate,
)


def test_cutoff_and_availability_are_independent():
    assert prior_game_candidate("2025-09-07", "2025-09-14")
    assert not prior_game_candidate("2025-09-14", "2025-09-14")
    assert not prior_game_candidate("2025-09-15", "2025-09-14")
    assert not observed_by("2026-12-20T12:00Z", "2025-09-14T00:00Z")
    with pytest.raises(ValueError, match="UTC offsets"):
        observed_by("2025-09-10T00:00", "2025-09-14T00:00Z")


def test_scoring_preserves_missing_and_signed_components():
    components = dict.fromkeys(SIGNED_SCORING, 0)
    assert (
        audit_ppr({**components, "rushing_yards": -10, "passing_interceptions": 1})
        == -3
    )
    assert audit_ppr({**components, "passing_tds": None}) is None


def test_private_catalog_rebuild_and_digest_rejection(tmp_path):
    source = tmp_path / "raw"
    source.mkdir()
    pins = []
    assets = (
        ("players", "players.csv.gz", "players"),
        ("schedules", "games.csv.gz", "games"),
        ("stats_team", "stats_team_week_2024.csv.gz", "team_game"),
        ("stats_player", "stats_player_week_2024.csv.gz", "player_game"),
        ("weekly_rosters", "roster_weekly_2024.csv.gz", "roster_week"),
        ("snap_counts", "snap_counts_2024.csv.gz", "snaps"),
    )
    common = {
        "game_id": "test-game",
        "season": 2024,
        "week": 1,
        "game_type": "REG",
        "gameday": "2024-09-08",
        "home_team": "AAA",
        "away_team": "BBB",
        "team": "AAA",
        "opponent": "BBB",
        "opponent_team": "BBB",
        "player_id": "test-1",
        "pfr_player_id": "pfr-1",
        "gsis_id": "test-1",
        "pfr_id": "pfr-1",
        "espn_id": "01",
        "fantasy_points_ppr": 8.0,
        "receptions": 2,
        "receiving_yards": 60,
    }
    for tag, name, table in assets:
        path = source / name
        fields = TABLES[table]
        row = {
            field: common.get(field, 0 if field in SIGNED_SCORING else None)
            for field in fields
        }
        with gzip.open(path, "wt", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerow(row)
            if table == "roster_week":
                writer.writerow({**row, "gsis_id": None})
            if table == "team_game":
                writer.writerow({**row, "team": "BBB", "opponent_team": "AAA"})
        pins.append(
            {
                "tag": tag,
                "name": name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": "synthetic",
                "rights_source": "fixture",
                "local_write_completed_utc": "2026-12-20T12:00Z",
            }
        )
    (source / "manifest.json").write_text(
        json.dumps({"schema": 1, "assets": pins}), encoding="utf-8"
    )
    first, second = tmp_path / "one.db", tmp_path / "two.db"
    audit = build_catalog(source, first)
    assert build_catalog(source, second) == audit
    assert first.read_bytes() == second.read_bytes()
    assert audit["coverage"]["roster_week"]["missing_key_rows"] == 1
    assert audit["identity"]["espn_mapped_player_game_rows"] == 1
    assert audit["scoring"]["agrees"] == 1
    assert not audit["historical_publication_verified"]
    with closing(sqlite3.connect(first)) as db:
        assert db.execute("SELECT espn_id FROM espn_crosswalk").fetchone() == ("01",)
    (source / "players.csv.gz").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="Source bytes differ"):
        build_catalog(source, tmp_path / "bad.db")
    assert not (tmp_path / "bad.db").exists()
