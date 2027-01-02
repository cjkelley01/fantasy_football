"""Forecast every prior-roster candidate, including unscored candidates."""

import sys
from pathlib import Path

from nfl_context_fit import populate
from nfl_direct import VOLUME, inputs, predict, samples, task_rows
from nfl_windows import season_weights


def run(panel, manifest, context, reference, dest):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    pools = samples(*inputs(panel, manifest))
    populate(pools, context)
    forecasts = {}
    with threadpool_limits(limits=1):
        for pos, pool in sorted(pools.items()):
            if pos == "team":
                continue
            for task, conditional in (("participates", False), ("volume", True)):
                rows = list(task_rows(pool, task, conditional, include_unlabelled=True))
                cohort = "conditioned" if conditional else "unconditional"
                for year in range(2018, 2023):
                    test, models = predict(
                        rows,
                        year,
                        not conditional,
                        ablate=False,
                        models=("trees",),
                        weight_by_season=season_weights(year, 2016, "exponential"),
                    )
                    pred = models["trees"]
                    old = pq.read_table(
                        reference / f"{pos}-{task}-{cohort}-{year}.parquet",
                        columns=[
                            "game",
                            "team",
                            "subject",
                            "component",
                            "expanded_trees",
                        ],
                    )
                    observed = []
                    for row, values in zip(test, pred, strict=True):
                        key = row[2:5]
                        if key not in forecasts:
                            forecasts[key] = {
                                "game": row[2],
                                "team": row[3],
                                "player": row[4],
                                "position": pos,
                            }
                        for k, v in zip(
                            VOLUME if conditional else ("participates",),
                            values,
                            strict=True,
                        ):
                            forecasts[key][k] = float(v)
                            if row[6] is not None:
                                observed.append((*key, k, float(v)))
                    if len(observed) != len(old):
                        raise ValueError(f"Coverage changed {pos}/{task}/{year}")
                    for ref, current in zip(old.to_pylist(), observed, strict=True):
                        if tuple(
                            ref[k] for k in ("game", "team", "subject", "component")
                        ) != current[:4] or not np.isclose(
                            ref["expanded_trees"], current[-1], rtol=0, atol=1e-10
                        ):
                            raise ValueError(f"Prior forecast mismatch {current[:4]}")
                print(pos, task, flush=True)
    if dest.exists():
        raise FileExistsError(dest)
    pq.write_table(pa.Table.from_pylist(list(forecasts.values())), dest)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
