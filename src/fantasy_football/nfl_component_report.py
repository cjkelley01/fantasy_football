"""Annual, pooled and matched component errors with week-clustered uncertainty."""

import csv
import sys
from collections import defaultdict
from pathlib import Path


def write(folder, name, rows):
    with (folder / (name + ".csv")).open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def report(source, folder):
    import numpy as np
    import pyarrow.parquet as pq

    table = pq.read_table(source / "matched.parquet")
    groups = defaultdict(list)
    for i, key in enumerate(
        zip(
            *(table[k].to_pylist() for k in ("position", "cohort", "component")),
            strict=True,
        )
    ):
        groups[key].append(i)
    weeks = np.array(
        [int(g[:4]) * 100 + int(g[5:7]) for g in table["game"].to_pylist()]
    )
    if weeks.min() < 201601 or weeks.max() >= 202300:
        raise ValueError("Unexpected development year")
    cols = {
        k: table[k].to_numpy()
        for k in (
            "actual",
            "historical",
            "rolling",
            "ridge",
            "trees",
            "component_model",
            "product",
            "naive",
        )
    }
    scores = []
    paired = []
    calibration = []
    for (pos, cohort, component), indices in sorted(groups.items()):
        binary = component == "participates"
        idx = np.asarray(indices)
        years = weeks[idx] // 100
        for year in ["pooled", *np.unique(years)]:
            subset = idx if year == "pooled" else idx[years == year]
            actual = cols["actual"][subset]
            key = {
                "position": pos,
                "cohort": cohort,
                "component": component,
                "season": year,
                "n": len(actual),
                "loss": "brier" if binary else "mae",
            }
            losses = {}
            for name, values in cols.items():
                if name == "actual" or (
                    name in ("product", "naive") and np.isnan(values[subset]).all()
                ):
                    continue
                pred = values[subset]
                if not np.isfinite(pred).all() or not np.isfinite(actual).all():
                    raise ValueError(f"Incomplete matched predictions {key}/{name}")
                error = pred - actual
                losses[name] = error**2 if binary else abs(error)
                slope = (
                    np.mean((pred - pred.mean()) * (actual - actual.mean()))
                    / pred.var()
                    if pred.var() > 1e-12
                    else None
                )
                scores.append(
                    {
                        **key,
                        "model": name,
                        "score": losses[name].mean(),
                        "bias": error.mean(),
                        "rmse": np.sqrt(np.mean(error**2)),
                        "observed": actual.mean(),
                        "forecast": pred.mean(),
                        "slope": slope,
                    }
                )
                if year == "pooled":
                    edges = (
                        np.arange(1, 10) / 10
                        if binary
                        else np.unique(np.quantile(pred, np.arange(1, 10) / 10))
                    )
                    bins = np.searchsorted(edges, pred, side="right")
                    for b in np.unique(bins):
                        use = bins == b
                        calibration.append(
                            {
                                **key,
                                "model": name,
                                "bin": b,
                                "bin_n": use.sum(),
                                "forecast": pred[use].mean(),
                                "observed": actual[use].mean(),
                            }
                        )
            _, blocks = np.unique(weeks[subset], return_inverse=True)
            for name in ("component_model", "product", "naive"):
                if name not in losses:
                    continue
                for baseline in (
                    "historical",
                    "rolling",
                    "ridge",
                    "trees",
                    "product",
                    "naive",
                ):
                    if name == baseline or baseline not in losses:
                        continue
                    delta = losses[name] - losses[baseline]
                    totals = np.bincount(blocks, weights=delta - delta.mean())
                    se = (
                        np.linalg.norm(totals)
                        * np.sqrt(len(totals) / (len(totals) - 1))
                        / len(delta)
                    )
                    paired.append(
                        {
                            **key,
                            "model": name,
                            "baseline": baseline,
                            "delta": delta.mean(),
                            "week_se": se,
                        }
                    )
    folder.mkdir()
    write(folder, "scores", scores)
    write(folder, "paired", paired)
    write(folder, "calibration", calibration)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
