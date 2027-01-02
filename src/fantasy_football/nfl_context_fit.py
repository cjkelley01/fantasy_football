"""Compare feature changes on the original labelled cohorts."""

import csv
import sys
from pathlib import Path

from nfl_context_panel import GROUPS, checked
from nfl_direct import TASKS, inputs, predict, samples, task_rows
from nfl_windows import season_weights


def populate(pools, context):
    import pyarrow.parquet as pq

    pins = {
        "teams": "acc73f22f46375e25ba4bd61ec5d50a098a30635c133400363ce3d852d15edad",
        "players": "0921b86e1adfbd9f5f3c8edcfc5214f3b5fb4ccc3d392ada94f8f44dd1be7e53",
    }
    for name, digest in pins.items():
        checked(context / (name + ".parquet"), digest)
        table = pq.read_table(context / (name + ".parquet"))
        index = {}
        for row in table.to_pylist():
            key = (row.pop("game"), row.pop("team"), row.pop("player", None))
            if key in index:
                raise ValueError(f"Duplicate context {key}")
            index[key] = row
        for pos, pool in pools.items():
            for _, _, _, _, gid, team, subject, features, _ in pool:
                if pos == "team" and name == "players":
                    continue
                key = (gid, team, subject if name == "players" else None)
                for field, value in index[key].items():
                    group, variable = field.split(".")
                    features.setdefault("new_" + group, {})[variable] = value


def fit(panel, manifest, context, reference, dest):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    pools = samples(*inputs(panel, manifest))
    populate(pools, context)
    dest.mkdir()
    logs = []
    with threadpool_limits(limits=1):
        for pos, pool in sorted(pools.items()):
            for task, fields in TASKS.items():
                if (pos == "team") != (task == "team"):
                    continue
                for conditioned in (
                    [False, True] if task in ("volume", "production") else [False]
                ):
                    cohort = "conditioned" if conditioned else "unconditional"
                    rows = list(task_rows(pool, task, conditioned))
                    for year in range(2020 if task == "available" else 2018, 2023):
                        first = min(r[0] for r in rows)
                        file = f"{pos}-{task}-{cohort}-{year}.parquet"
                        binary = task in ("available", "participates")
                        old = pq.read_table(reference / file)
                        test = [r for r in rows if r[0] == year]
                        columns = [
                            "season",
                            "week",
                            "game",
                            "team",
                            "subject",
                            "component",
                            "actual",
                        ]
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
                        for field, values in zip(columns, expected, strict=True):
                            if not np.array_equal(values, out[field]):
                                raise ValueError(f"Unmatched {file}/{field}")
                        for method in ("historical", "rolling", "ridge", "trees"):
                            window = "exponential" if method == "trees" else "expanding"
                            out[method] = old[window + "_" + method].to_numpy()
                        _, ridge = predict(
                            rows,
                            year,
                            binary,
                            groups=tuple("new_" + g for g in GROUPS),
                            models=("ridge",),
                        )
                        _, trees = predict(
                            rows,
                            year,
                            binary,
                            weight_by_season=season_weights(year, first, "exponential"),
                            ablate=False,
                            models=("trees",),
                        )
                        out["expanded_trees"] = trees["trees"].ravel()
                        for k, value in ridge.items():
                            if k.startswith("ridge"):
                                out["expanded_" + k] = value.ravel()
                        if not all(
                            np.isfinite(out[k]).all() for k in out if k not in columns
                        ):
                            raise ValueError(f"Nonfinite predictions {file}")
                        pq.write_table(pa.table(out), dest / file)
                        logs.append((pos, task, cohort, year, len(test)))
                    print(pos, task, cohort, flush=True)
    with (dest / "folds.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["position", "task", "cohort", "season", "n"])
        writer.writerows(logs)


if __name__ == "__main__":
    fit(*map(Path, sys.argv[1:]))
