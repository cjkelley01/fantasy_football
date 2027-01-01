"""Paired development loss summary with delete-one-week uncertainty."""

import csv
import json
import sys
from collections import defaultdict
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev


def summarize(folder):
    frozen = json.loads((folder / "freeze.json").read_text())
    pairs = defaultdict(dict)
    with (folder / "losses.csv").open() as stream:
        for row in csv.DictReader(stream):
            key = tuple(
                row[k] for k in ("game", "profile", "position", "subject", "component")
            )
            family = row["family"]
            if family in pairs[key] or key[0] not in frozen["games"]:
                raise ValueError(f"Unexpected or duplicate score {key}")
            pairs[key][family] = tuple(
                float(row[k]) for k in ("bias", "absolute", "squared", "crps")
            )
    groups = defaultdict(list)
    for (gid, profile, pos, _, component), pair in pairs.items():
        if set(pair) != {"aggregate-v1", "drive-v1"}:
            raise ValueError(f"Incomplete pair {gid}")
        for season in ("all", gid[:4]):
            for position in [pos] if pos == "team" else [pos, "players"]:
                groups[season, profile, position, component].append(
                    (gid[:7], pair["aggregate-v1"], pair["drive-v1"])
                )
    for profile in ("history", "ridge"):
        for component in ("plays", "yards", "td"):
            if len(groups["all", profile, "team", component]) != 2 * len(
                frozen["games"]
            ):
                raise ValueError(f"Incomplete {profile}/{component}")
    with (folder / "summary.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "season",
                "profile",
                "position",
                "component",
                "n",
                "metric",
                "aggregate",
                "drive",
                "delta",
                "week_se",
            ]
        )
        for key, rows in sorted(groups.items()):
            for i, name in enumerate(("bias", "mae", "rmse", "crps")):
                blocks = defaultdict(list)
                for week, a, b in rows:
                    blocks[week].append((a[i], b[i]))

                def estimate(values, metric=name):
                    mean = fmean(values)
                    return sqrt(max(mean, 0)) if metric == "rmse" else mean

                left, right = zip(
                    *(pair for block in blocks.values() for pair in block), strict=True
                )
                a, b = estimate(left), estimate(right)
                deleted = []
                if len(blocks) > 1:
                    for omit in blocks:
                        x, y = zip(
                            *(
                                pair
                                for w, block in blocks.items()
                                if w != omit
                                for pair in block
                            ),
                            strict=True,
                        )
                        deleted.append(estimate(y) - estimate(x))
                se = (
                    stdev(deleted) * (len(deleted) - 1) / sqrt(len(deleted))
                    if deleted
                    else None
                )
                writer.writerow([*key, len(rows), name, a, b, b - a, se])


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
