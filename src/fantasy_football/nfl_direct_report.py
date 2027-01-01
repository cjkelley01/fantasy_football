"""Summarize matched forecasts, calibration and paired group ablations."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from nfl_direct import GROUPS, TASKS


def summarize(folder):
    import numpy as np
    import pyarrow.parquet as pq

    with (folder / "coverage.csv").open() as stream:
        counts = {
            (r["position"], r["task"], r["cohort"], int(r["season"])): int(r["scored"])
            for r in csv.DictReader(stream)
        }
    files = defaultdict(list)
    for pos, task, cohort, year in counts:
        files[pos, task, cohort].append(year)
    if len(files) != 25:
        raise ValueError("Incomplete position/task coverage")
    metrics = []
    calibration = []
    ablations = []
    comparisons = []
    for (pos, task, cohort), years in sorted(files.items()):
        binary = task in ("participates", "available")
        if sorted(years) != list(range(2020 if task == "available" else 2018, 2023)):
            raise ValueError(f"Incomplete years {pos}/{task}")
        parts = []
        for y in years:
            table = pq.ParquetFile(folder / f"{pos}-{task}-{cohort}-{y}.parquet").read()
            if len(table) != counts[pos, task, cohort, y] * len(TASKS[task]):
                raise ValueError(f"Row count mismatch {pos}/{task}/{y}")
            identities = set()
            for row in table.select(
                ["season", "game", "team", "subject", "component"]
            ).to_pylist():
                key = (row["game"], row["team"], row["subject"], row["component"])
                if (
                    row["season"] != y
                    or not row["game"].startswith(f"{y}_")
                    or key in identities
                    or row["component"] not in TASKS[task]
                ):
                    raise ValueError(f"Invalid forecast key {key} for {y}")
                identities.add(key)
            if len({k[:3] for k in identities}) != counts[pos, task, cohort, y]:
                raise ValueError(f"Incomplete component pairing {pos}/{task}/{y}")
            parts.append(table)
        values = {
            k: np.concatenate([part[k].to_numpy() for part in parts])
            for k in parts[0].column_names
            if k not in ("game", "team", "subject")
        }
        for component in TASKS[task]:
            mask = values["component"] == component
            data = {k: v[mask] for k, v in values.items()}
            actual = data["actual"]
            week = data["season"] * 100 + data["week"]
            _, blocks = np.unique(week, return_inverse=True)
            for name in ("historical", "rolling", "ridge", "trees"):
                pred = data[name]
                error = pred - actual
                for year in ("all", *years):
                    use = (
                        data["season"] == year
                        if year != "all"
                        else np.ones(len(pred), bool)
                    )
                    x, y, e = pred[use], actual[use], error[use]
                    slope = (
                        np.mean((x - x.mean()) * (y - y.mean())) / x.var()
                        if x.var() > 1e-12
                        else None
                    )
                    metrics.append(
                        [
                            pos,
                            cohort,
                            component,
                            name,
                            year,
                            len(y),
                            y.mean(),
                            x.mean(),
                            e.mean(),
                            np.abs(e).mean(),
                            np.sqrt(np.mean(e**2)),
                            np.mean(e**2) if binary else None,
                            slope,
                        ]
                    )
                edges = (
                    np.arange(1, 10) / 10
                    if binary
                    else np.unique(np.quantile(pred, np.arange(1, 10) / 10))
                )
                bins = np.searchsorted(edges, pred, side="right")
                for b in np.unique(bins):
                    use = bins == b
                    calibration.append(
                        [
                            pos,
                            cohort,
                            component,
                            name,
                            b,
                            use.sum(),
                            pred[use].mean(),
                            actual[use].mean(),
                        ]
                    )
                if name in ("ridge", "trees"):
                    for group in (*GROUPS, "historical", "rolling"):
                        comparison = group in ("historical", "rolling")
                        other = group if comparison else name + "_without_" + group
                        removed = data[other] - actual
                        diff = (
                            removed**2 - error**2
                            if binary
                            else np.abs(removed) - np.abs(error)
                        )
                        totals = np.bincount(blocks, weights=diff - diff.mean())
                        se = (
                            np.linalg.norm(totals)
                            * np.sqrt(len(totals) / (len(totals) - 1))
                            / len(diff)
                        )
                        output = comparisons if comparison else ablations
                        output.append(
                            [
                                pos,
                                cohort,
                                component,
                                name,
                                group,
                                "brier" if binary else "mae",
                                len(diff),
                                diff.mean(),
                                se,
                            ]
                        )
    for file, columns, rows in (
        (
            "metrics",
            "position cohort component model season n actual prediction bias mae rmse brier calibration_slope",
            metrics,
        ),
        (
            "calibration",
            "position cohort component model bin n prediction actual",
            calibration,
        ),
        (
            "comparisons",
            "position cohort component model benchmark loss n loss_reduction week_se",
            comparisons,
        ),
        (
            "ablation",
            "position cohort component model removed loss n loss_increase week_se",
            ablations,
        ),
    ):
        with (folder / (file + ".csv")).open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns.split())
            writer.writerows(rows)


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
