"""Summarize matched annual and pooled recency losses against #359."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from nfl_direct import TASKS
from nfl_windows import MODELS, WINDOWS


def summarize(dest):
    import numpy as np
    import pyarrow.parquet as pq

    with (dest / "folds.csv").open() as stream:
        folds = list(csv.DictReader(stream))
    counts = defaultdict(dict)
    for row in folds:
        key = row["position"], row["task"], row["cohort"], int(row["season"])
        counts[key][row["window"]] = int(row["test"])
    if len(counts) != 117 or len(folds) != 117 * len(WINDOWS):
        raise ValueError("Incomplete development coverage")
    stats = defaultdict(list)
    for (pos, task, cohort, y), sizes in counts.items():
        if set(sizes) != set(WINDOWS) or len(set(sizes.values())) != 1:
            raise ValueError(f"Unmatched fold {pos}/{task}/{cohort}/{y}")
        table = pq.ParquetFile(dest / f"{pos}-{task}-{cohort}-{y}.parquet").read()
        data = {
            k: table[k].to_numpy()
            for k in table.column_names
            if k not in ("game", "team", "subject")
        }
        if len(table) != sizes["expanding"] * len(TASKS[task]) or not np.all(
            data["season"] == y
        ):
            raise ValueError(f"Invalid forecast table {pos}/{task}/{cohort}/{y}")
        for field in TASKS[task]:
            mask = data["component"] == field
            if mask.sum() != sizes["expanding"]:
                raise ValueError(f"Missing component {field}/{y}")
            stats[pos, cohort, field].append({k: v[mask] for k, v in data.items()})
    output = []
    for (pos, cohort, field), parts in sorted(stats.items()):
        data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
        binary = field in ("available", "participates")
        years = sorted(set(data["season"]))
        for period in [*years, "all"] + ([] if field == "available" else ["full5"]):
            if period == "full5":
                use = data["season"] >= 2021
            elif period == "all":
                use = np.ones(len(data["season"]), dtype=bool)
            else:
                use = data["season"] == period
            actual = data["actual"][use]
            _, block = np.unique(
                data["season"][use] * 100 + data["week"][use], return_inverse=True
            )
            for model in MODELS:
                for window in WINDOWS:
                    error = data[window + "_" + model][use] - actual
                    loss = error**2 if binary else np.abs(error)
                    if window == "expanding":
                        reference = loss
                    diff = loss - reference
                    totals = np.bincount(block, weights=diff - diff.mean())
                    se = (
                        np.linalg.norm(totals)
                        * np.sqrt(len(totals) / (len(totals) - 1))
                        / len(diff)
                    )
                    output.append(
                        [
                            pos,
                            cohort,
                            field,
                            period,
                            model,
                            window,
                            len(actual),
                            "brier" if binary else "mae",
                            loss.mean(),
                            error.mean(),
                            np.sqrt(np.mean(error**2)),
                            diff.mean(),
                            se,
                        ]
                    )
    with (dest / "sensitivity.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "position",
                "cohort",
                "component",
                "season",
                "model",
                "window",
                "n",
                "loss",
                "score",
                "bias",
                "rmse",
                "delta_vs_expanding",
                "week_se",
            ]
        )
        writer.writerows(output)


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
