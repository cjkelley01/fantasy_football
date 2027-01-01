"""Private public-source acquisition for the historical research panel."""

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

SOURCES = {
    "stats_player": "stats_player_week",
    "stats_team": "stats_team_week",
    "weekly_rosters": "roster_weekly",
    "snap_counts": "snap_counts",
    "injuries": "injuries",
    "depth_charts": "depth_charts",
    "pbp_participation": "pbp_participation",
    "pbp": "play_by_play",
    "pfr_advstats": "advstats_week_def",
}


def fetch(url, limit):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                data = response.read(limit + 1)
                if len(data) > limit or len(data) != int(
                    response.headers.get("Content-Length", len(data))
                ):
                    raise ValueError(f"Invalid byte count {url}")
                return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def cached(path, url):
    if not path.exists():
        data = fetch(url, 64 * 1024**2)
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(data)
        tmp.rename(path)
    return path.read_bytes()


def acquire(root, catalog, pbp):
    root.mkdir(exist_ok=True, parents=True)
    expanded = catalog / "nflverse-expanded-2020-2025"
    paths = [expanded / "games.csv.gz", expanded / "players.csv.gz"]
    stadiums = root / "stadiums.csv"
    cached(
        stadiums,
        "https://raw.githubusercontent.com/greerreNFL/Stadiums/main/data/stadiums.csv",
    )
    paths.append(stadiums)
    missing = []
    for tag, prefix in SOURCES.items():
        release = cached(
            root / f"{tag}.json",
            f"https://api.github.com/repos/nflverse/nflverse-data/releases/tags/{tag}",
        )
        assets = {a["name"]: a for a in json.loads(release)["assets"]}

        for year in range(2016, 2026):
            ext = "parquet" if tag in ("pbp", "pbp_participation") else "csv.gz"
            name = f"{prefix}_{year}.{ext}"
            retained = [
                p / name
                for p in (expanded, catalog / "participation-intake-2020-2023", pbp)
                if (p / name).exists()
            ]
            if retained:
                paths.append(retained[0])
                continue
            if name not in assets and ext == "csv.gz":
                name = f"{prefix}_{year}.csv"
            if name not in assets:
                missing.append(name)
                continue
            asset = assets[name]
            url = f"https://github.com/nflverse/nflverse-data/releases/download/{tag}/{name}"
            path = root / name
            data = cached(path, url)
            digest = "sha256:" + hashlib.sha256(data).hexdigest()
            if len(data) != asset["size"] or asset.get("digest") not in (None, digest):
                raise ValueError(f"Release mismatch {name}")
            paths.append(path)

    manifest = {
        p.name: {
            "path": str(p.resolve()),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "bytes": p.stat().st_size,
        }
        for p in paths
    }
    print("Unavailable", missing)
    dest = root / "sources.json"
    if dest.exists():
        if json.loads(dest.read_text()) != {"assets": manifest, "missing": missing}:
            raise ValueError("Archive changed")
        return
    with dest.open("x") as stream:
        json.dump({"assets": manifest, "missing": missing}, stream, indent=2)


if __name__ == "__main__":
    acquire(*map(Path, sys.argv[1:]))
