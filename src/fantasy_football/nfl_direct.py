"""WR-019 development replay. Only reads frozen panel and development supplements."""

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import fmean

PINS = {
    "team_features": "ecf6a1b0909d3fc61453644541c1c97482afe2015b7a9ec31fba78eab34c25a7",
    "team_labels": "0380b004b43017f966926e21e6a61d09c938a330bbd2afbf44786d7c0c304d5a",
    "player_features": "b17303729578d612edb0b1f888147861df8af9ea161225f2a60edf65ad40ed17",
    "player_labels": "e6ff06e5d0db1f9dad86738164de6be2d7e3f2bfb83f35b1dc0210df84212ddd",
}
YEARS = range(2016, 2023)
VOLUME = ("attempts", "targets", "carries")
PRODUCTION = (
    "receptions",
    "passing_yards",
    "rushing_yards",
    "receiving_yards",
    "passing_tds",
    "rushing_tds",
    "receiving_tds",
    "turnovers",
)
TEAM = (
    "plays",
    "attempts",
    "carries",
    "passing_yards",
    "rushing_yards",
    "yards",
    "passing_tds",
    "rushing_tds",
    "tds",
)
GROUPS = ("history", "matchup", "personnel", "coaching", "environment")


def inputs(panel, manifest):
    import pyarrow.parquet as pq
    from nfl_panel import ARCHIVE_SHA256, records, team, unique

    assets = json.loads(manifest.read_text())["assets"]
    pins = {name: item["sha256"] for name, item in assets.items()}
    if (
        hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
        != ARCHIVE_SHA256
    ):
        raise ValueError("Unrecognized source revision")
    supplements = {"games.csv.gz"} | {
        f"{prefix}_{year}.csv.gz"
        for year in YEARS
        for prefix in ("stats_player_week", "roster_weekly")
    }
    for name in supplements:
        if (
            hashlib.sha256(Path(assets[name]["path"]).read_bytes()).hexdigest()
            != pins[name]
        ):
            raise ValueError(f"Source mismatch {name}")
    days = {
        r["game_id"]: date.fromisoformat(r["gameday"])
        for r in records(assets, "games")
        if int(r["season"]) in YEARS and r["game_type"] == "REG"
    }
    tables = {}
    for name, pin in PINS.items():
        path = panel / (name + ".parquet")
        if hashlib.sha256(path.read_bytes()).hexdigest() != pin:
            raise ValueError(f"Panel mismatch {name}")
        table = {}
        for row in pq.read_table(path, use_threads=False).to_pylist():
            gid = row["game_id"]
            if gid not in days:
                raise ValueError(f"Unexpected game {gid}")
            unique(table, (gid, row["team"], row.get("gsis_id")), row)
        tables[name] = table
    for level in ("team", "player"):
        if tables[level + "_features"].keys() != tables[level + "_labels"].keys():
            raise ValueError(f"Unmatched {level} labels")
    turnovers = {}
    roster = {}
    for year in YEARS:
        for r in records(assets, "stats_player_week", year):
            value = sum(
                int(r[k])
                for k in (
                    "passing_interceptions",
                    "sack_fumbles_lost",
                    "rushing_fumbles_lost",
                    "receiving_fumbles_lost",
                )
            )
            unique(turnovers, (r["game_id"], team(r["team"]), r["player_id"]), value)
        if year >= 2019:
            for r in records(assets, "roster_weekly", year):
                k = (year, int(r["week"]), team(r["team"]), r["gsis_id"])
                roster[k] = r["status"] if k not in roster else None
    return tables, days, turnovers, roster


def player_targets(row, status, turnovers):
    exposed = row["state"] == "offense_exposed"
    inactive = status == "INA"
    if inactive and (exposed or row["attempts"] is not None):
        raise ValueError(f"Conflicting inactivity {row['game_id']}/{row['gsis_id']}")
    targets = {}
    if status in ("ACT", "INA"):
        targets["available"] = (float(not inactive),)
    if not (inactive or exposed or row["state"] == "zero_offense_snaps"):
        return targets
    targets["participates"] = (float(exposed),)
    if row["attempts"] is not None:
        if turnovers is None:
            raise ValueError(f"Missing turnovers {row['game_id']}/{row['gsis_id']}")
        targets["volume"] = tuple(row[k] for k in VOLUME)
        targets["production"] = tuple(row[k] for k in PRODUCTION[:-1]) + (turnovers,)
    elif inactive:
        targets["volume"] = (0,) * len(VOLUME)
        targets["production"] = (0,) * len(PRODUCTION)
    elif row["attributed"] == 0 or row["state"] == "zero_offense_snaps":
        targets["volume"] = (0,) * len(VOLUME)
    return targets


def covariates(t, p, personnel):
    groups = {g: {} for g in GROUPS}
    for name, value in t.items():
        if name.endswith(("coach", "dropback_rate", "early_dropback")):
            group = "coaching"
        elif name in ("rest", "home", "location", "venue") or name.endswith(
            ("venue_km", "sack_rate", "qb_hits")
        ):
            group = "environment"
        elif name.endswith(("epa", "epa_per_play", "plays", "games")):
            group = "matchup"
        else:
            continue
        groups[group][name] = value
    groups["personnel"].update(personnel)
    if p:
        for name in (*VOLUME, *PRODUCTION[:-1], "prior_attributed", "prior_snaps"):
            groups["history"][name] = p[name]
        for name in ("prior_depth", "prior_report", "prior_status"):
            groups["personnel"][name] = p[name]
    return groups


def samples(tables, days, turnovers, roster):
    pools = defaultdict(list)
    counts = defaultdict(Counter)
    for (gid, t, _), p in tables["player_features"].items():
        c = counts[gid, t]
        c["pool_" + p["position"]] += 1
        if p["prior_report"] == "Out":
            c["reported_out"] += 1
        if p["prior_depth"] == "1":
            c["first_" + p["position"]] += 1
    for level in ("team", "player"):
        for key, p in tables[level + "_features"].items():
            gid, t, pid = key
            f = tables["team_features"][gid, t, None]
            y, w = f["season"], f["week"]
            label = tables[level + "_labels"][key]
            if level == "team":
                pos = "team"
                label["plays"] = (
                    label["attempts"] + label["sacks_suffered"] + label["carries"]
                )
                for stat in ("yards", "tds"):
                    label[stat] = label["passing_" + stat] + label["rushing_" + stat]
                targets = {"team": tuple(label[k] for k in TEAM)}
            else:
                pos = p["position"]
                targets = player_targets(
                    label, roster.get((y, w, t, pid)), turnovers.get(key)
                )
            personnel = (
                {
                    k: counts[gid, t][k]
                    for k in (
                        "reported_out",
                        "pool_QB",
                        "pool_WR",
                        "pool_RB",
                        "pool_TE",
                        "first_QB",
                        "first_RB",
                        "first_WR",
                        "first_TE",
                    )
                }
                if (gid, t) in counts
                else {}
            )
            groups = covariates(f, p if pid else None, personnel)
            pools[pos].append(
                (y, w, days[gid], f["cutoff"], gid, t, pid or t, groups, targets)
            )
    return pools


def task_rows(pool, task, conditional, *, include_unlabelled=False):
    history = defaultdict(list)
    for row in sorted(pool, key=lambda r: (r[0], r[1], r[2], r[4], r[6])):
        y, w, day, cutoff, gid, t, subject, features, targets = row
        eligible = task in targets and (
            not conditional or targets.get("participates") == (1.0,)
        )
        if not eligible and not include_unlabelled:
            continue
        past = [v for d, week, v in history[subject] if d < cutoff and week < (y, w)]
        value = targets[task] if eligible else None
        if eligible:
            history[subject].append((day, (y, w), value))
        expanding = tuple(map(fmean, zip(*past, strict=True))) if past else None
        rolling = tuple(map(fmean, zip(*past[-4:], strict=True))) if past else None
        x = {}
        for group, fields in features.items():
            for k, v in fields.items():
                if v is None:
                    x[group + "." + k + ".missing"] = 1
                else:
                    x[group + "." + k] = v
        x["history.observations"] = len(past)
        if past:
            for i, (a, b) in enumerate(zip(expanding, rolling, strict=True)):
                x[f"history.mean{i}"] = a
                x[f"history.roll{i}"] = b
        yield y, w, gid, t, subject, x, value, expanding, rolling


TASKS = {
    "team": TEAM,
    "available": ("available",),
    "participates": ("participates",),
    "volume": VOLUME,
    "production": PRODUCTION,
}


def predict(
    rows,
    year,
    binary,
    *,
    weight_by_season=None,
    ablate=True,
    groups=GROUPS,
    models=("ridge", "trees"),
):
    import numpy as np
    from sklearn.ensemble import ExtraTreesRegressor
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    train = [r for r in rows if r[0] < year and r[6] is not None]
    test = [r for r in rows if r[0] == year]
    vec = DictVectorizer(sparse=False)
    x = vec.fit_transform([r[5] for r in train])
    z = vec.transform([r[5] for r in test])
    y = np.asarray([r[6] for r in train], dtype=float)
    if not np.isfinite(y).all():
        raise ValueError(f"Nonfinite train outcome {year}")
    weights = None
    if weight_by_season is not None:
        weights = np.array([weight_by_season[r[0]] for r in train], dtype=float)
        if not np.isfinite(weights).all() or np.any(weights <= 0):
            raise ValueError(f"Invalid training weights for {year}")
        weights /= weights.mean()
        # Center exact constants before weighted variance estimation to avoid
        # negative roundoff on constant history counts in availability folds.
        constants = np.ptp(x, axis=0) == 0
        z[:, constants] -= x[0, constants]
        x[:, constants] = 0
    scale = StandardScaler().fit(y, sample_weight=weights)
    target = scale.transform(y)
    if target.shape[1] == 1:
        target = target.ravel()
    predictions = {}
    for k, i in (("historical", 7), ("rolling", 8)):
        predictions[k] = np.array(
            [r[i] if r[i] is not None else scale.mean_ for r in test]
        )
    for omit in (None, *groups) if ablate else (None,):
        mask = [not name.startswith(str(omit) + ".") for name in vec.feature_names_]
        scaler = StandardScaler().fit(x[:, mask], sample_weight=weights)
        a, b = scaler.transform(x[:, mask]), scaler.transform(z[:, mask])
        for name, model in (
            ("ridge", Ridge(alpha=0.01 * len(train))),
            (
                "trees",
                ExtraTreesRegressor(
                    n_estimators=32,
                    min_samples_leaf=20,
                    max_features=0.7,
                    max_depth=10,
                    random_state=19019,
                    n_jobs=1,
                ),
            ),
        ):
            if name not in models:
                continue
            result = (
                model.fit(a, target, sample_weight=weights)
                .predict(b)
                .reshape(len(test), -1)
            )
            pred = scale.inverse_transform(result)
            if binary:
                pred = pred.clip(0, 1)
            predictions[name + ("_without_" + omit if omit else "")] = pred
    return test, predictions


def run(panel, manifest, dest):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    pools = samples(*inputs(panel, manifest))
    dest.mkdir()
    coverage = []
    with threadpool_limits(limits=1):
        for pos, pool in sorted(pools.items()):
            for task, fields in TASKS.items():
                if (task == "team") != (pos == "team"):
                    continue
                for conditional in (
                    [False, True] if task in ("volume", "production") else [False]
                ):
                    cohort = "conditioned" if conditional else "unconditional"
                    rows = list(task_rows(pool, task, conditional))
                    for year in range(2020 if task == "available" else 2018, 2023):
                        test, forecasts = predict(
                            rows, year, task in ("participates", "available")
                        )
                        candidates = sum(
                            r[0] == year
                            and (not conditional or r[8].get("participates") == (1.0,))
                            for r in pool
                        )
                        coverage.append(
                            [
                                pos,
                                task,
                                cohort,
                                year,
                                candidates,
                                len(test),
                                sum(r[7] is None for r in test),
                            ]
                        )
                        data = {
                            k: np.repeat([r[i] for r in test], len(fields))
                            for i, k in enumerate(
                                ("season", "week", "game", "team", "subject")
                            )
                        }
                        data["component"] = np.tile(fields, len(test))
                        data["actual"] = np.asarray(
                            [r[6] for r in test], dtype=float
                        ).ravel()
                        for name, values in forecasts.items():
                            data[name] = values.ravel()
                        if not all(
                            np.isfinite(data[k]).all() for k in ("actual", *forecasts)
                        ):
                            raise ValueError(f"Invalid prediction {pos}/{task}/{year}")
                        pq.write_table(
                            pa.table(data),
                            dest / f"{pos}-{task}-{cohort}-{year}.parquet",
                        )
                    print(pos, task, cohort, flush=True)
    with (dest / "coverage.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "position",
                "task",
                "cohort",
                "season",
                "candidates",
                "scored",
                "cold_start",
            ]
        )
        writer.writerows(coverage)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
