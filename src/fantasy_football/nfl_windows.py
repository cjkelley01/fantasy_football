"""Matched annual refits of WR-019 direct forecasts."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

WINDOWS = ("expanding", "five", "three", "one", "exponential")
MODELS = ("historical", "rolling", "ridge", "trees")


def season_weights(year, first, window):
    if not 2018 <= year <= 2022 or not 2016 <= first < year:
        raise ValueError(f"Invalid development fold {first}/{year}")
    depth = {
        "expanding": year - first,
        "five": 5,
        "three": 3,
        "one": 1,
        "exponential": year - first,
    }[window]
    return {
        y: 2 ** ((y - year + 1) / 2) if window == "exponential" else 1.0
        for y in range(max(first, year - depth), year)
    }


def subject_means(rows, year, weights, timing, exponential):
    import numpy as np

    train = [r for r in rows if r[0] in weights]
    cold = np.average(
        [r[6] for r in train], axis=0, weights=[weights[r[0]] for r in train]
    )
    histories = defaultdict(list)
    output = {"historical": [], "rolling": []}
    for y, w, g, _, subject, _, actual, *_ in rows:
        if y not in weights and y != year:
            continue
        day, cutoff = timing[g]
        history = histories[subject]
        if y == year:
            eligible = [
                (value, weight)
                for week, d, value, weight in history
                if week < (y, w) and d < cutoff
            ]
            for model, selected in (
                ("historical", eligible),
                ("rolling", eligible[-4:]),
            ):
                if selected:
                    values, mass = zip(*selected, strict=True)
                    result = np.average(values, axis=0, weights=mass)
                else:
                    result = cold
                output[model].append(result)
        weight = (2**0.5 if exponential else 1.0) if y == year else weights[y]
        history.append(((y, w), day, actual, weight))
    return {k: np.asarray(v) for k, v in output.items()}


def fit(panel, manifest, reference, dest):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from nfl_direct import TASKS, inputs, predict, samples, task_rows
    from threadpoolctl import threadpool_limits

    data = inputs(panel, manifest)
    pools = samples(*data)
    dest.mkdir()
    inventory = []
    with threadpool_limits(limits=1):
        for pos, pool in sorted(pools.items()):
            timing = {r[4]: (r[2], r[3]) for r in pool}
            for task, fields in TASKS.items():
                if (task == "team") != (pos == "team"):
                    continue
                for conditional in (
                    [False, True] if task in ("volume", "production") else [False]
                ):
                    cohort = "conditioned" if conditional else "unconditional"
                    rows = list(task_rows(pool, task, conditional))
                    first = min(r[0] for r in rows)
                    for year in range(2020 if task == "available" else 2018, 2023):
                        name = f"{pos}-{task}-{cohort}-{year}.parquet"
                        test = [r for r in rows if r[0] == year]
                        columns = (
                            "season",
                            "week",
                            "game",
                            "team",
                            "subject",
                            "component",
                            "actual",
                        )
                        old = pq.read_table(
                            reference / name, columns=[*columns, *MODELS]
                        )
                        out = {k: old[k].to_numpy() for k in columns}
                        expected = [
                            np.repeat([r[i] for r in test], len(fields))
                            for i in range(5)
                        ]
                        expected.extend(
                            [
                                np.tile(fields, len(test)),
                                np.array([r[6] for r in test]).ravel(),
                            ]
                        )
                        for k, values in zip(columns, expected, strict=True):
                            if not np.array_equal(values, out[k]):
                                raise ValueError(f"Unmatched {k} in {name}")
                        full = season_weights(year, first, "expanding")
                        for window in WINDOWS:
                            weights = season_weights(year, first, window)
                            train = [r for r in rows if r[0] in weights]
                            if weights == full:
                                preds = {k: old[k].to_numpy() for k in MODELS}
                            else:
                                _, preds = predict(
                                    train + test,
                                    year,
                                    task in ("available", "participates"),
                                    weight_by_season=weights
                                    if window == "exponential"
                                    else None,
                                    ablate=False,
                                )
                            if weights != full or window == "exponential":
                                preds.update(
                                    subject_means(
                                        rows,
                                        year,
                                        weights,
                                        timing,
                                        window == "exponential",
                                    )
                                )
                            for model in MODELS:
                                prediction = preds[model].ravel()
                                if not np.isfinite(prediction).all():
                                    raise ValueError(
                                        f"Nonfinite {name}/{window}/{model}"
                                    )
                                out[window + "_" + model] = prediction
                            inventory.append(
                                [
                                    pos,
                                    task,
                                    cohort,
                                    year,
                                    window,
                                    min(weights),
                                    len(train),
                                    len(test),
                                    first,
                                ]
                            )
                        pq.write_table(pa.table(out), dest / name)
                    print(pos, task, cohort, flush=True)
    with (dest / "folds.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "position",
                "task",
                "cohort",
                "season",
                "window",
                "start",
                "train",
                "test",
                "first",
            ]
        )
        writer.writerows(inventory)


if __name__ == "__main__":
    fit(*map(Path, sys.argv[1:]))
