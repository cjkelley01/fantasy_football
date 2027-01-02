"""Matched loss and source coverage report for the WR-019 context panel."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from nfl_context_panel import GROUPS
from nfl_direct import TASKS


def write(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def coverage(panel, folder):
    import pyarrow.parquet as pq

    groups = defaultdict(Counter)
    states = (
        "weekly_inactive",
        "exposed",
        "zero_offense_snaps",
        "conflicting_snap_sources",
        "missing_evidence",
        "unresolved_snap_identity",
    )
    for r in pq.read_table(panel / "evidence.parquet").to_pylist():
        for year in [r["season"], "pooled"] if r["season"] >= 2018 else [r["season"]]:
            for position in (r["position"], "all"):
                c = groups[year, position]
                c[r["reconciled"]] += 1
                c["candidates"] += 1
                c["prior_gap"] += not r["known"]
                c["recovered"] += r["recovered"]
                c["gap_no_scrimmage"] += not r["known"] and r["scrimmage"] is False
                c["zero_attributed"] += r["zero_attributed"] is True
                c["reported_out"] += r["reported_out"]
    fields = (
        "candidates",
        "prior_gap",
        "recovered",
        "gap_no_scrimmage",
        "zero_attributed",
        "reported_out",
        *states,
    )
    write(
        folder / "labels.csv",
        [
            {"season": y, "position": p, **{k: c[k] for k in fields}}
            for (y, p), c in groups.items()
        ],
    )
    stats = []
    for name in ("teams", "players"):
        t = pq.read_table(panel / (name + ".parquet"))
        for k in t.column_names:
            if "." in k:
                stats.append(
                    {
                        "unit": name,
                        "feature": k,
                        "observed": len(t) - t[k].null_count,
                        "rows": len(t),
                    }
                )
    write(folder / "features.csv", stats)


def summarize(folder, destination):
    import numpy as np
    import pyarrow.parquet as pq

    with (folder / "folds.csv").open() as stream:
        counts = {
            (r["position"], r["task"], r["cohort"], int(r["season"])): int(r["n"])
            for r in csv.DictReader(stream)
        }
    if len(counts) != 117:
        raise ValueError("Incomplete context run")
    parts = defaultdict(list)
    for (pos, task, cohort, year), n in counts.items():
        table = pq.read_table(folder / f"{pos}-{task}-{cohort}-{year}.parquet")
        if len(table) != n * len(TASKS[task]):
            raise ValueError(f"Unpaired fold {pos}/{task}/{year}")
        parts[pos, task, cohort].append(table)
    scores = []
    groups = []
    for (pos, task, cohort), tables in sorted(parts.items()):
        binary = task in ("available", "participates")
        data = {
            k: np.concatenate([table[k].to_numpy() for table in tables])
            for k in tables[0].column_names
            if k not in ("team", "game", "subject")
        }
        for component in TASKS[task]:
            subset = data["component"] == component
            for year in ["pooled", *np.unique(data["season"])]:
                use = subset if year == "pooled" else subset & (data["season"] == year)
                actual = data["actual"][use]
                _, blocks = np.unique(
                    data["season"][use] * 100 + data["week"][use], return_inverse=True
                )
                errors = {
                    k: data[k][use] - actual
                    for k in data
                    if k not in ("component", "season", "week", "actual")
                }
                loss = {k: v * v if binary else abs(v) for k, v in errors.items()}
                key = {
                    "position": pos,
                    "cohort": cohort,
                    "component": component,
                    "season": year,
                    "n": len(actual),
                    "loss": "brier" if binary else "mae",
                }
                row = {
                    **key,
                    "historical": loss["historical"].mean(),
                    "rolling": loss["rolling"].mean(),
                }
                effect = key.copy()
                for model in ("ridge", "trees"):
                    new = "expanded_" + model
                    diff = loss[new] - loss[model]
                    totals = np.bincount(blocks, weights=diff - diff.mean())
                    row[model] = loss[model].mean()
                    row[new] = loss[new].mean()
                    row[model + "_delta"] = diff.mean()
                    row[model + "_week_se"] = (
                        np.linalg.norm(totals)
                        * np.sqrt(len(totals) / (len(totals) - 1))
                        / len(diff)
                    )
                    row[new + "_bias"] = errors[new].mean()
                for group in GROUPS:
                    effect["omit_" + group] = (
                        loss["expanded_ridge_without_new_" + group]
                        - loss["expanded_ridge"]
                    ).mean()
                scores.append(row)
                groups.append(effect)
    write(destination / "scores.csv", scores)
    write(destination / "ridge_groups.csv", groups)


if __name__ == "__main__":
    context, forecasts, output = map(Path, sys.argv[1:])
    output.mkdir()
    summarize(forecasts, output)
    coverage(context, output)
