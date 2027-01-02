"""Prior-season stacking and discrete joint predictive distributions."""

import sys
from collections import defaultdict
from pathlib import Path

from nfl_component_report import write
from nfl_direct import PRODUCTION, VOLUME
from nfl_workload import season

METHODS = ("trees", "product", "component_model", "initial", "revised")
EFF = {
    "yards_per_attempt": ("passing_yards", "attempts"),
    "yards_per_carry": ("rushing_yards", "carries"),
    "yards_per_target": ("receiving_yards", "targets"),
    "catch_rate": ("receptions", "targets"),
}


def prior_masks(years, year):
    if year not in (2020, 2021, 2022) or min(years) < 2019 or max(years) > 2022:
        raise ValueError(f"Invalid development fold {year}")
    return years < year, years == year


def point_predictions(data, actual, train, test, field):
    import numpy as np
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    predictions = {k: v[test] for k, v in data.items()}
    x = np.column_stack([data[k] for k in METHODS])
    scaler = StandardScaler().fit(x[train])
    fit = Ridge(alpha=0.02 * train.sum(), positive=True).fit(
        scaler.transform(x[train]), actual[train]
    )
    blend = fit.predict(scaler.transform(x[test]))
    predictions["blend"] = (
        blend if field.endswith("yards") or field == "ppr" else np.maximum(0, blend)
    )
    return predictions


def calibrate(probabilities, actual, train, test):
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    # Bound only the logit inputs to handle exact zero and one probabilities.
    p = np.clip(probabilities, 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    fit = LogisticRegression().fit(x[train], actual[train])
    return fit.predict_proba(x[test])[:, 1]


def distribution(actual, draws):
    import numpy as np

    ordered = np.sort(draws, axis=1)
    n = ordered.shape[1]
    forecast = ordered.mean(axis=1)
    output = {
        "mean": forecast,
        "variance": ordered.var(axis=1),
        "p_zero": (ordered == 0).mean(axis=1),
    }
    output["crps"] = abs(ordered - actual[:, None]).mean(axis=1) - ordered @ (
        (2 * np.arange(n) + 1 - n) / n**2
    )
    output["zero_brier"] = (output["p_zero"] - (actual == 0)) ** 2
    for percent in (5, 10, 25, 50, 75, 90, 95):
        q = ordered[:, int(np.ceil(n * percent / 100)) - 1]
        output[f"q{percent}"] = q
        output[f"pinball{percent}"] = np.maximum(
            (actual - q) * percent / 100, (q - actual) * (1 - percent / 100)
        )
    for width in (50, 80, 90):
        low = output[f"q{(100 - width) // 2}"]
        high = output[f"q{(100 + width) // 2}"]
        output[f"cover{width}"] = ((actual >= low) & (actual <= high)).astype(float)
        output[f"width{width}"] = high - low
    output["below90"] = (actual <= output["q90"]).astype(float)
    output["pit_mid"] = (
        (ordered < actual[:, None]).mean(axis=1)
        + (ordered <= actual[:, None]).mean(axis=1)
    ) / 2
    return output


def historical_crps(values, actual):
    import numpy as np

    ordered = np.sort(values)
    n = len(ordered)
    cumulative = np.r_[0.0, ordered.cumsum()]
    k = np.searchsorted(ordered, actual)
    return (actual * (2 * k - n) + cumulative[-1] - 2 * cumulative[k]) / n - ordered @ (
        (2 * np.arange(n) + 1 - n) / n**2
    )


def evaluate(folder, out):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from sklearn.neighbors import NearestNeighbors
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits

    records = defaultdict(dict)
    for batch in pq.read_table(folder / "matched.parquet").to_batches(
        max_chunksize=8192
    ):
        for r in batch.to_pylist():
            key = r["position"], r["game"], r["team"], r["subject"]
            if r["component"] in records[key]:
                raise ValueError(f"Repeated component {key}")
            records[key][r["component"]] = r
    out.mkdir()
    scores = []
    pairs = []
    probs = []
    bins = []
    diagnostics = []
    with threadpool_limits(limits=1):
        for pos in ("QB", "RB", "WR", "TE"):
            for task, fields in (
                ("participation", ("participates",)),
                ("workload", VOLUME),
                ("production", (*PRODUCTION, "ppr")),
                ("efficiency", tuple(EFF)),
            ):
                names = fields if task != "efficiency" else (*PRODUCTION, *VOLUME)
                keys = sorted(
                    k
                    for k, r in records.items()
                    if k[0] == pos and all(f in r for f in names)
                )
                years = np.asarray([season(k[1]) for k in keys])

                def column(field, model, keys=keys):
                    return np.asarray(
                        [records[k][field][model] for k in keys], dtype=float
                    )

                signals = [column("participates", "trees")]
                if task != "participation":
                    for field in VOLUME:
                        for model in ("trees", "revised"):
                            signals.append(column(field, model))
                if task in ("production", "efficiency"):
                    signals.extend([column("ppr", "trees"), column("ppr", "product")])
                x = np.column_stack(signals)
                for year in (2020, 2021, 2022):
                    train, test = prior_masks(years, year)
                    scaler = StandardScaler().fit(x[train])
                    neighbors = NearestNeighbors(
                        n_neighbors=100, algorithm="kd_tree", n_jobs=1
                    ).fit(scaler.transform(x[train]))
                    ix = np.flatnonzero(train)[
                        neighbors.kneighbors(
                            scaler.transform(x[test]), return_distance=False
                        )
                    ]
                    selected = np.flatnonzero(test)
                    if (years[ix] >= year).any():
                        raise ValueError("Future analog")
                    output = {
                        "game": [keys[i][1] for i in selected],
                        "team": [keys[i][2] for i in selected],
                        "subject": [keys[i][3] for i in selected],
                    }
                    output["donors"] = [
                        [keys[j][1] + "/" + keys[j][2] + "/" + keys[j][3] for j in row]
                        for row in ix
                    ]
                    for field in fields:
                        if task == "efficiency":
                            num, den = EFF[field]
                            valid = column(den, "actual") > 0
                            # Conditional rates exist only at positive exposure.
                            y = np.divide(
                                column(num, "actual"),
                                column(den, "actual"),
                                where=valid,
                                out=np.full(len(keys), np.nan),
                            )
                            good = train & valid
                            if good.sum() < 100:
                                continue
                            donors = NearestNeighbors(
                                n_neighbors=100, algorithm="kd_tree", n_jobs=1
                            ).fit(scaler.transform(x[good]))
                            ids = np.flatnonzero(good)[
                                donors.kneighbors(
                                    scaler.transform(x[test]), return_distance=False
                                )
                            ]
                            keep = valid[test]
                            if not keep.any():
                                continue
                            draws = y[ids[keep]]
                            actual = y[test][keep]
                            historical = y[good]
                            forecasts = {
                                "historical": np.full(len(actual), historical.mean())
                            }
                            output[field + "_donors"] = [
                                [
                                    keys[j][1] + "/" + keys[j][2] + "/" + keys[j][3]
                                    for j in row
                                ]
                                for row in ids
                            ]
                        else:
                            keep = np.ones(len(selected), bool)
                            y = column(field, "actual")
                            draws = y[ix]
                            actual = y[test]
                            historical = y[train]
                            if task == "participation":
                                forecasts = {
                                    "trees": column(field, "trees")[test],
                                    "calibrated": calibrate(
                                        column(field, "trees"), y, train, test
                                    ),
                                    "historical": column(field, "historical")[test],
                                }
                            else:
                                features = {
                                    k: column(field, k)
                                    for k in (*METHODS, "historical", "rolling")
                                }
                                forecasts = point_predictions(
                                    features, y, train, test, field
                                )
                        summary = distribution(actual, draws)
                        forecasts["analog"] = summary["mean"]
                        identity = {
                            "position": pos,
                            "component": field,
                            "season": year,
                            "n": len(actual),
                        }
                        if (
                            not np.isfinite(draws).all()
                            or not np.isfinite(actual).all()
                        ):
                            raise ValueError(f"Missing outcomes {identity}")
                        for name, values in {
                            "actual": actual,
                            **forecasts,
                            **summary,
                        }.items():
                            extended = np.full(len(selected), np.nan)
                            extended[keep] = values
                            output[field + "_" + name] = pa.array(extended, mask=~keep)
                        base_crps = historical_crps(historical, actual)
                        hi = np.quantile(historical, 0.9)
                        chance = (draws > hi).mean(axis=1)
                        probs.append(
                            {
                                **identity,
                                **{k: v.mean() for k, v in summary.items()},
                                "climate_crps": base_crps.mean(),
                                "tail_threshold": hi,
                                "tail_forecast": chance.mean(),
                                "tail_observed": (actual > hi).mean(),
                                "tail_brier": ((chance - (actual > hi)) ** 2).mean(),
                            }
                        )
                        events = [
                            ("zero", summary["p_zero"], actual == 0),
                            ("upper", chance, actual > hi),
                        ]
                        if task == "participation":
                            events.extend(
                                (name, values, actual)
                                for name, values in forecasts.items()
                            )
                        for event, prob, result in events:
                            bucket = np.minimum((prob * 10).astype(int), 9)
                            for i in np.unique(bucket):
                                subset = bucket == i
                                bins.append(
                                    {
                                        **identity,
                                        "event": event,
                                        "bin": i,
                                        "count": subset.sum(),
                                        "forecast": prob[subset].mean(),
                                        "observed": result[subset].mean(),
                                    }
                                )
                        weeks = np.array([int(keys[i][1][5:7]) for i in selected[keep]])
                        for model, v in forecasts.items():
                            e = v - actual
                            if not np.isfinite(e).all():
                                raise ValueError(f"Invalid forecast {identity}/{model}")
                            scores.append(
                                {
                                    **identity,
                                    "model": model,
                                    "actual": actual.mean(),
                                    "forecast": v.mean(),
                                    "bias": e.mean(),
                                    "mae": abs(e).mean(),
                                    "brier": (e**2).mean()
                                    if task == "participation"
                                    else None,
                                    "rmse": np.sqrt((e**2).mean()),
                                    "slope": np.mean(
                                        (v - v.mean()) * (actual - actual.mean())
                                    )
                                    / v.var()
                                    if v.var() > 1e-12
                                    else None,
                                }
                            )
                            if "trees" not in forecasts:
                                continue
                            ref = forecasts["trees"] - actual
                            loss = (
                                e**2 - ref**2
                                if task == "participation"
                                else abs(e) - abs(ref)
                            )
                            sums = np.bincount(weeks, weights=loss - loss.mean())
                            pairs.append(
                                {
                                    **identity,
                                    "model": model,
                                    "loss": "brier"
                                    if task == "participation"
                                    else "mae",
                                    "delta": loss.mean(),
                                    "week_se": np.linalg.norm(sums)
                                    * np.sqrt(
                                        len(np.unique(weeks))
                                        / (len(np.unique(weeks)) - 1)
                                    )
                                    / len(loss),
                                }
                            )
                            if task == "participation":
                                continue
                            for label, subset in (
                                (
                                    "high_prediction",
                                    forecasts["trees"]
                                    >= np.quantile(features["trees"][train], 0.8),
                                ),
                                ("high_actual", actual > hi),
                            ):
                                if subset.any():
                                    diagnostics.append(
                                        {
                                            **identity,
                                            "model": model,
                                            "subset": label,
                                            "count": subset.sum(),
                                            "observed": actual[subset].mean(),
                                            "bias": e[subset].mean(),
                                            "rmse": np.sqrt((e[subset] ** 2).mean()),
                                            "squared_error_share": (
                                                e[subset] ** 2
                                            ).sum()
                                            / (e**2).sum()
                                            if (e**2).sum() > 0
                                            else None,
                                        }
                                    )
                    pq.write_table(
                        pa.table(output), out / f"{pos}-{task}-{year}.parquet"
                    )
                print(pos, task, flush=True)
    for name, values in (
        ("scores", scores),
        ("paired", pairs),
        ("distribution", probs),
        ("reliability", bins),
        ("tails", diagnostics),
    ):
        write(out, name, values)


if __name__ == "__main__":
    evaluate(*map(Path, sys.argv[1:]))
