"""Development-only forecast-time share estimates on the #362 candidate pool."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from nfl_components import league_rates, load_stats, player_rates, reconcile
from nfl_context_panel import checked
from nfl_direct import VOLUME, YEARS, inputs, samples
from nfl_panel import records, team, unique
from nfl_research_catalog import SIGNED_SCORING

PINS = {
    "components-r2/matched": "bb21f62fe74a08c99c88340aeae45d0fceec3e76f1a6b32a7dd1bdba0f6ee6d5",
    "components-r2/teams": "3b09e4ee0e1b2c1d1b70291a459643a937304ef12d7ed386015c325df1e072af",
    "component-observed": "27f5b353ae6054ed898e233dc662bd4e5027f6a365bc4c2082819495fd38f38b",
    "component-opportunities": "7d361152b64c641f16f4324e366b1389b8423c19f269f1215103701c2076eec8",
}


def frozen(root, name):
    import pyarrow.parquet as pq

    path = root / (name + ".parquet")
    checked(path, PINS[name])
    return pq.read_table(path)


def season(game):
    year = int(game[:4])
    if year not in YEARS:
        raise ValueError(f"Non-development game {game}")
    return year


def scoring(row):
    return sum(float(weight) * float(row[k]) for k, weight in SIGNED_SCORING.items())


def offensive_points(row):
    return (
        sum(
            float(weight) * row[k]
            for k, weight in SIGNED_SCORING.items()
            if k
            in (
                "passing_yards",
                "rushing_yards",
                "receiving_yards",
                "passing_tds",
                "rushing_tds",
                "receiving_tds",
                "receptions",
            )
        )
        - 2 * row["turnovers"]
    )


def ppr_labels(manifest, candidates):
    assets = json.loads(manifest.read_text())["assets"]
    out = {}
    for y in YEARS:
        for r in records(assets, "stats_player_week", y):
            k = r["game_id"], team(r["team"]), r["player_id"]
            if k not in candidates:
                continue
            actual = scoring(r)
            if abs(actual - float(r["fantasy_points_ppr"])) > 1e-5:
                raise ValueError(f"Scoring mismatch {k}")
            unique(out, k, actual)
    return out


def team_anchor(old, direct):
    out = {**old, **direct}
    out["targets"] = min(out["targets"], out["attempts"])
    out["sacks_suffered"] = out["plays"] - out["attempts"] - out["carries"]
    out["receiving_yards"] = out["passing_yards"]
    out["receiving_tds"] = out["passing_tds"]
    out["yards"] = out["passing_yards"] + out["rushing_yards"]
    out["tds"] = out["passing_tds"] + out["rushing_tds"]
    if (
        out["sacks_suffered"] < 0
        or out["receptions"] > out["targets"]
        or out["receptions"] + out["interceptions"] > out["attempts"]
    ):
        raise ValueError(f"Infeasible direct allocation {old['game']}/{old['team']}")
    return out


def share_inputs(candidates, obs, features):
    by_team = defaultdict(list)
    for key, r in candidates.items():
        by_team[key[:2]].append(r)
    rows = []
    for key, r in candidates.items():
        p = features[key]
        x = {
            "position": r["position"],
            "participation": r["participates"],
            "observability": obs[key],
        }
        for field in (
            "prior_status",
            "prior_depth",
            "prior_report",
            "prior_snaps",
            "prior_attributed",
            *VOLUME,
        ):
            x["lag_" + field] = p[field] if p[field] is not None else "missing"
        for k in VOLUME:
            x[k] = r[k]
            x["others_" + k] = sum(
                a[k] * a["participates"] * obs[key[0], key[1], a["player"]]
                for a in by_team[key[:2]]
                if a["player"] != r["player"]
            )
        rows.append(x)
    return rows


def shares(keys, features, stats, players):
    import numpy as np
    from sklearn.ensemble import ExtraTreesRegressor
    from sklearn.feature_extraction import DictVectorizer

    years = np.array([season(k[0]) for k in keys])
    # Numerator is recorded named mass only. Keep the weekly outcome panel separate.
    mass = np.array(
        [
            [players[k][v] / stats[k[:2]][v] if k in players else 0.0 for v in VOLUME]
            for k in keys
        ]
    )
    out = {}
    for y in range(2019, 2023):
        train = np.flatnonzero(years < y)
        test = np.flatnonzero(years == y)
        vec = DictVectorizer(sparse=False)
        x = vec.fit_transform(features[i] for i in train)
        model = ExtraTreesRegressor(
            n_estimators=48,
            min_samples_leaf=12,
            max_depth=12,
            max_features=0.8,
            random_state=19019,
            n_jobs=1,
        )
        model.fit(x, mass[train], sample_weight=2.0 ** ((years[train] - y + 1) / 2))
        pred = model.predict(vec.transform(features[i] for i in test))
        for i, p in zip(test, pred, strict=True):
            out[keys[i]] = dict(zip(VOLUME, p, strict=True))
    return out


def concentration(year, forecasts, rosters, records, anchors, reserves):
    if year == 2019:
        return dict.fromkeys(VOLUME, 1.0)
    losses = {k: defaultdict(float) for k in VOLUME}
    for (g, t), ids in rosters.items():
        if season(g) >= year:
            continue
        for k in VOLUME:
            total = anchors[g, t][k] * (1 - reserves[season(g)][1][k])
            for power in (1.0, 1.15, 1.3, 1.5):
                mass = [forecasts[g, t, p][k] ** power for p in ids]
                denom = sum(mass)
                if denom:
                    for p, v in zip(ids, mass, strict=True):
                        entry = records.get((g, t, p), {}).get(k)
                        if entry:
                            losses[k][power] += (
                                v * total / denom - entry["actual"]
                            ) ** 2
    return {k: min(scores, key=scores.get) for k, scores in losses.items()}


def run(root, dest):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    manifest = root / "nfl-history/sources.json"
    data = inputs(root / "nfl-panel-r1", manifest)
    tables, days = data[:2]
    teams = tables["team_features"]
    stats, players, _, named = load_stats(manifest, samples(*data))
    candidates = {}
    obs = {}
    for row in frozen(root, "component-opportunities").to_pylist():
        unique(candidates, (row["game"], row["team"], row["player"]), row)
    for row in (
        frozen(root, "component-observed")
        .select(["game", "team", "player", "probability"])
        .to_pylist()
    ):
        unique(obs, (row["game"], row["team"], row["player"]), row["probability"])
    labels = ppr_labels(manifest, candidates)
    if candidates.keys() != obs.keys():
        raise ValueError("Candidate probability mismatch")
    with threadpool_limits(limits=1):
        forecasts = shares(
            list(candidates),
            share_inputs(candidates, obs, tables["player_features"]),
            stats,
            players,
        )
    original = frozen(root, "components-r2/matched")
    team_direct = defaultdict(dict)
    rows = defaultdict(dict)
    for batch in original.to_batches(max_chunksize=8192):
        for row in batch.to_pylist():
            g, t, p = row["game"], row["team"], row["subject"]
            if row["cohort"] != "unconditional":
                continue
            if row["position"] == "team":
                unique(team_direct[g, t], row["component"], row["trees"])
            elif (g, t, p) in forecasts:
                unique(rows[g, t, p], row["component"], row)
    by_team = defaultdict(list)
    for g, t, p in forecasts:
        by_team[g, t].append(p)
    history = defaultdict(list)
    for (g, t, p), line in players.items():
        f = teams[g, t, None]
        history[p].append(((f["season"], f["week"]), days[g], line))
    for entries in history.values():
        entries.sort(key=lambda x: x[1])
    rates = {y: league_rates(y, stats, named, teams) for y in range(2019, 2023)}
    anchors_by_key = {
        (r["game"], r["team"]): team_anchor(r, team_direct[r["game"], r["team"]])
        for r in frozen(root, "components-r2/teams").to_pylist()
        if season(r["game"]) >= 2019
    }
    powers = {
        y: concentration(y, forecasts, by_team, rows, anchors_by_key, rates)
        for y in rates
    }
    print(powers)
    allocations = []
    anchors = []
    for (g, t), anchor in anchors_by_key.items():
        y = season(g)
        f = teams[g, t, None]
        opponent = anchors_by_key[g, f["opponent"]]
        anchor["def_sacks"] = opponent["sacks_suffered"]
        anchor["def_interceptions"] = opponent["interceptions"]
        league, reserve = rates[y]
        pool = []
        for p in by_team[g, t]:
            recent = [
                r
                for week, d, r in history[p]
                if week < (y, f["week"]) and d < f["cutoff"]
            ][-4:]
            pool.append((forecasts[g, t, p], player_rates(recent, league)))
        initial = reconcile(anchor, pool, reserve, league)
        sharpened = [
            ({k: v ** powers[y][k] for k, v in volume.items()}, eff)
            for volume, eff in pool
        ]
        result = reconcile(anchor, sharpened, reserve, league)
        anchors.append(anchor)
        for p, line, base_line in zip(
            [*by_team[g, t], "REMAINDER"], result, initial, strict=True
        ):
            allocations.append({"game": g, "team": t, "player": p, **line})
            for k, r in rows.get((g, t, p), {}).items():
                r["initial"] = base_line[k] if k != "participates" else r["trees"]
                r["revised"] = line[k] if k != "participates" else r["trees"]
    extras = defaultdict(list)
    for key, points in labels.items():
        pos = candidates[key]["position"]
        line = players[key]
        residual = points - offensive_points(
            {
                **line,
                "turnovers": sum(
                    line[n]
                    for n in (
                        "interceptions",
                        "sack_losses",
                        "rush_losses",
                        "catch_losses",
                    )
                ),
            }
        )
        extras[pos].append((season(key[0]), residual))
    adjustment = {
        (pos, y): sum(x for year, x in lines if year < y)
        / sum(year < y for year, _ in lines)
        for pos, lines in extras.items()
        for y in range(2019, 2023)
    }
    matched = []
    for key, fields in rows.items():
        if "turnovers" in fields:
            if (
                key not in labels
                and data[3].get(
                    (season(key[0]), teams[*key[:2], None]["week"], key[1], key[2])
                )
                != "INA"
            ):
                raise ValueError(f"Unresolved scoring identity {key}")
            template = fields["turnovers"]
            fantasy = {**template, "component": "ppr", "actual": labels.get(key, 0.0)}
            for col in (
                "trees",
                "component_model",
                "product",
                "revised",
                "initial",
                "rolling",
                "historical",
                "ridge",
                "naive",
            ):
                fantasy[col] = (
                    offensive_points({k: r[col] for k, r in fields.items()})
                    + adjustment[template["position"], season(key[0])]
                    * candidates[key]["participates"]
                )
            fields["ppr"] = fantasy
        matched.extend(fields.values())
    dest.mkdir()
    (dest / "powers.json").write_text(json.dumps(powers))
    for name, items in (
        ("players", allocations),
        ("teams", anchors),
        ("matched", matched),
    ):
        pq.write_table(pa.Table.from_pylist(items), dest / f"{name}.parquet")
        print(name, len(items))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
