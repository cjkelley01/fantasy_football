"""Acquire development-only nflverse supplements from cached release listings."""

import hashlib
import json
import sys
from pathlib import Path

from nfl_archive import cached


def acquire(cache, dest):
    dest.mkdir(exist_ok=True)
    result = {}
    for tag, stem, first, ext in (
        ("snap_counts", "snap_counts_new", 2016, "csv.gz"),
        ("pfr_advstats", "advstats_week_pass", 2018, "csv"),
    ):
        assets = {
            r["name"]: r
            for r in json.loads((cache / (tag + ".json")).read_text())["assets"]
        }
        for year in range(first, 2023):
            name = f"{stem}_{year}.{ext}"
            asset = assets[name]
            url = f"https://github.com/nflverse/nflverse-data/releases/download/{tag}/{name}"
            data = cached(dest / name, url)
            digest = hashlib.sha256(data).hexdigest()
            if len(data) != asset["size"] or asset.get("digest") not in (
                None,
                "sha256:" + digest,
            ):
                raise ValueError(f"Release mismatch {name}")
            result[name] = {
                "url": url,
                "sha256": digest,
                "bytes": len(data),
                "release_asset": asset["id"],
            }
    receipt = dest / "receipt.json"
    if receipt.exists():
        if json.loads(receipt.read_text()) != result:
            raise ValueError("Changed supplements")
    else:
        with receipt.open("x") as stream:
            json.dump(result, stream, sort_keys=True)
    print(
        len(result),
        sum(r["bytes"] for r in result.values()),
        hashlib.sha256(receipt.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    acquire(*map(Path, sys.argv[1:]))
