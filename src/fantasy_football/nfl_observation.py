"""Estimate label observability for allocation, separately from participation."""

import sys
from pathlib import Path

from nfl_context_fit import populate
from nfl_direct import inputs, predict, samples, task_rows
from nfl_windows import season_weights


def run(panel, manifest, context, dest):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    pools = samples(*inputs(panel, manifest))
    populate(pools, context)
    rows = []
    with threadpool_limits(limits=1):
        for pos, pool in sorted(pools.items()):
            if pos == "team":
                continue
            for row in pool:
                row[-1]["observed"] = (float("participates" in row[-1]),)
            features = list(task_rows(pool, "observed", False))
            for year in range(2018, 2023):
                test, models = predict(
                    features,
                    year,
                    True,
                    ablate=False,
                    models=("trees",),
                    weight_by_season=season_weights(year, 2016, "exponential"),
                )
                for row, pred in zip(test, models["trees"], strict=True):
                    rows.append(
                        {
                            "game": row[2],
                            "team": row[3],
                            "player": row[4],
                            "position": pos,
                            "observed": row[6][0],
                            "probability": float(pred[0]),
                        }
                    )
            print(pos, flush=True)
    if dest.exists():
        raise FileExistsError(dest)
    pq.write_table(pa.Table.from_pylist(rows), dest)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
