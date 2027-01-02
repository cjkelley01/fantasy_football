"""Direct development component forecasts and team accounting."""

import json
import sys
from collections import Counter, defaultdict
from math import isclose, isfinite
from pathlib import Path

from nfl_context_fit import populate
from nfl_context_panel import checked
from nfl_direct import VOLUME, YEARS, inputs, predict, samples, task_rows
from nfl_panel import records, team, unique
from nfl_windows import season_weights

KICK = ("fg_att", "fg_made", "pat_att", "pat_made")
DST = ("def_sacks", "def_interceptions")
EXTRA = (*KICK, *DST, "receptions", "targets")
RATES = {
    "passing_yards": ("attempts", 30),
    "passing_tds": ("attempts", 30),
    "interceptions": ("attempts", 30),
    "sack_losses": ("attempts", 30),
    "rushing_yards": ("carries", 12),
    "rushing_tds": ("carries", 12),
    "rush_losses": ("carries", 12),
    "receptions": ("targets", 8),
    "receiving_yards": ("receptions", 5),
    "receiving_tds": ("receptions", 5),
    "catch_losses": ("receptions", 5),
}
SOURCE = {
    "interceptions": "passing_interceptions",
    "sack_losses": "sack_fumbles_lost",
    "rush_losses": "rushing_fumbles_lost",
    "catch_losses": "receiving_fumbles_lost",
}


def opportunity(value):
    if not isfinite(value) or value < -1e-12:
        raise ValueError(f"Invalid expected opportunity {value}")
    return max(0.0, value)


def allocate(total, weights):
    mass = sum(weights)
    if total < 0 or min(weights) < 0 or not mass or not isfinite(total + mass):
        raise ValueError(f"Invalid allocation total={total}, mass={mass}")
    return [total * v / mass for v in weights]


def bounded(total, weights, caps):
    """Proportional allocation subject to a tighter upstream opportunity cap."""
    if (
        len(weights) != len(caps)
        or min(caps) < 0
        or min(weights) < 0
        or total < 0
        or total > sum(caps) + 1e-8
    ):
        raise ValueError(f"Infeasible allocation {total}/{sum(caps)}")
    result = [0.0] * len(caps)
    remaining = total
    free = [i for i, c in enumerate(caps) if c > 0]
    while remaining > 1e-10 and free:
        proposed = allocate(remaining, [weights[i] for i in free])
        saturated = [i for i, v in zip(free, proposed, strict=True) if v > caps[i]]
        if not saturated:
            for i, v in zip(free, proposed, strict=True):
                result[i] = v
            break
        for i in saturated:
            result[i] = caps[i]
            remaining -= caps[i]
            free.remove(i)
    if not isclose(sum(result), total, abs_tol=1e-8):
        raise ValueError("Unallocated opportunities")
    return result


def product(volume, rate):
    out = volume.copy()
    for stat, (den, _) in RATES.items():
        out[stat] = out[den] * rate[stat]
    out["turnovers"] = sum(out[k] for k in SOURCE)
    return out


def reconcile(totals, players, reserve, league):
    """Final row owns all non-candidate production. Never reallocate observed labels."""
    rates = [rate for _, rate in players] + [league]
    out = [{} for _ in rates]

    def put(name, values):
        for row, value in zip(out, values, strict=True):
            row[name] = value

    def column(name):
        return [r[name] for r in out]

    def scores(name, den):
        return [r[den] * rate[name] for r, rate in zip(out, rates, strict=True)]

    for k in VOLUME:
        weights = [p[k] for p, _ in players]
        share = reserve[k] if sum(weights) > 0 else 1.0
        named = (
            allocate(totals[k] * (1 - share), weights)
            if share < 1
            else [0.0] * len(weights)
        )
        put(k, [*named, totals[k] * share])
    put(
        "receptions",
        bounded(
            totals["receptions"], scores("receptions", "targets"), column("targets")
        ),
    )
    for name, (den, _) in RATES.items():
        if name == "receptions":
            continue
        projected = scores(name, den)
        if name.endswith("yards"):
            # Signed yards can be negative. Distribute the residual per opportunity.
            diff = totals[name] - sum(projected)
            values = [
                v + diff * n / totals[den]
                for v, n in zip(projected, column(den), strict=True)
            ]
        else:
            caps = column(den)
            if name == "passing_tds":
                caps = [n * totals["receptions"] / totals["attempts"] for n in caps]
            if name == "interceptions":
                caps = [
                    n * (1 - totals["receptions"] / totals["attempts"]) for n in caps
                ]
            values = bounded(totals[name], projected, caps)
        put(name, values)
    for r in out:
        r["turnovers"] = sum(r[k] for k in SOURCE)
    for name in out[0]:
        if not isclose(sum(column(name)), totals[name], abs_tol=1e-8):
            raise ValueError(f"Unreconciled {name}")
    return out


def team_components(row):
    attempts, carries, sacks, targets, catches, py, ry, pt, rt, ints, fg, pat = row
    plays = attempts + sacks + carries
    return (
        plays,
        (attempts + sacks) / plays,
        sacks / (attempts + sacks),
        targets / attempts,
        catches / targets,
        py / catches,
        ry / carries,
        pt / catches,
        rt / carries,
        ints / (attempts - catches),
        fg / plays,
        pat / plays,
    )


def resolve(pred, league):
    (
        plays,
        pass_share,
        sack_rate,
        target_rate,
        catch_rate,
        ypc,
        ypcarry,
        pt,
        rt,
        int_rate,
        fg,
        pat,
    ) = pred
    drop = plays * pass_share
    attempts = drop * (1 - sack_rate)
    carries = plays - drop
    targets = attempts * target_rate
    catches = targets * catch_rate
    out = {
        "plays": plays,
        "attempts": attempts,
        "carries": carries,
        "targets": targets,
        "receptions": catches,
        "sacks_suffered": drop - attempts,
        "passing_yards": catches * ypc,
        "rushing_yards": carries * ypcarry,
        "passing_tds": catches * pt,
        "rushing_tds": carries * rt,
        "interceptions": (attempts - catches) * int_rate,
        "fg_att": plays * fg,
        "pat_att": plays * pat,
    }
    for k in ("fg", "pat"):
        out[k + "_made"] = out[k + "_att"] * league[k + "_made"]
    out["receiving_yards"] = out["passing_yards"]
    out["receiving_tds"] = out["passing_tds"]
    out["yards"] = out["passing_yards"] + out["rushing_yards"]
    out["tds"] = out["passing_tds"] + out["rushing_tds"]
    for k in ("rush_losses", "catch_losses", "sack_losses"):
        out[k] = out[RATES[k][0]] * league[k]
    out["turnovers"] = sum(out[k] for k in SOURCE)
    return out


def load_stats(manifest, pools):
    assets = json.loads(manifest.read_text())["assets"]
    candidates = {
        (r[4], r[5], r[6]) for pos, pool in pools.items() if pos != "team" for r in pool
    }
    stats = {}
    by_player = {}
    kickers = defaultdict(list)
    named = defaultdict(Counter)
    fields = {*VOLUME, *RATES, *KICK, "sacks_suffered", *DST}
    for year in YEARS:
        name = f"stats_team_week_{year}.csv.gz"
        checked(Path(assets[name]["path"]), assets[name]["sha256"])
        for family in ("team", "player"):
            for r in records(assets, "stats_" + family + "_week", year):
                key = r["game_id"], team(r["team"])
                obs = {k: float(r[SOURCE.get(k, k)]) for k in fields}
                if family == "team":
                    unique(stats, key, obs)
                    continue
                pid = r["player_id"]
                unique(by_player, (*key, pid), obs)
                if r["position"] == "K":
                    kickers[key].append(pid)
                if (*key, pid) in candidates:
                    named[key].update({k: obs[k] for k in VOLUME})
    return stats, by_player, kickers, named


def league_rates(year, stats, named, teams):
    sums = Counter()
    residual = Counter()
    base = Counter()
    for key, obs in stats.items():
        y = teams[*key, None]["season"]
        if y >= year:
            continue
        w = 2 ** ((y - year + 1) / 2)
        sums.update({k: v * w for k, v in obs.items()})
        if teams[*key, None]["own_games"]:
            for k in VOLUME:
                if named[key][k] > obs[k]:
                    raise ValueError(f"Excess {k} for {key}")
                residual[k] += w * (obs[k] - named[key][k])
                base[k] += w * obs[k]
    league = {k: sums[k] / sums[den] for k, (den, _) in RATES.items()}
    for k in ("fg", "pat"):
        league[k + "_made"] = sums[k + "_made"] / sums[k + "_att"]
    return league, {k: residual[k] / base[k] for k in VOLUME}


def player_rates(history, league):
    rate = {}
    for k, (den, strength) in RATES.items():
        eligible = [r for r in history if r[den] > 0]
        rate[k] = (strength * league[k] + sum(r[k] for r in eligible)) / (
            strength + sum(r[den] for r in eligible)
        )
    return rate


def prepare_teams(pool, stats, kickers, by_player, tables):
    kicker_pool = []
    for year, week, day, cut, g, t, subject, features, targets in pool:
        obs = stats[g, t]
        fields = (
            "attempts",
            "carries",
            "sacks_suffered",
            "targets",
            "receptions",
            "passing_yards",
            "rushing_yards",
            "passing_tds",
            "rushing_tds",
            "interceptions",
            "fg_att",
            "pat_att",
        )
        targets["factors"] = team_components([obs[k] for k in fields])
        targets["aux"] = tuple(obs[k] for k in EXTRA)
        last = tables[g, t, None]["own_last_game"]
        prior = kickers.get((last, t), [])
        if len(prior) != 1:
            continue
        pid = prior[0]
        actual = by_player.get((g, t, pid))
        target = (
            {"kicker": tuple(actual[k] for k in KICK)}
            if actual and pid in kickers[g, t]
            else {}
        )
        kicker_pool.append((year, week, day, cut, g, t, pid, features, target))
    return kicker_pool


def forecast_team(pool, kickers, leagues):
    totals = {}
    scores = []
    for task, fields in (("factors", ()), ("aux", EXTRA), ("kicker", KICK)):
        rows = list(task_rows(kickers if task == "kicker" else pool, task, False))
        for year in range(2018, 2023):
            test, models = predict(
                rows,
                year,
                False,
                weight_by_season=season_weights(year, 2016, "exponential"),
                ablate=False,
            )
            for i, row in enumerate(test):
                key = row[2:4]
                if task == "factors":
                    totals[key] = resolve(models["trees"][i], leagues[year][0])
                    continue
                for j, field in enumerate(fields):
                    pos = (
                        "K"
                        if task == "kicker"
                        else "DST"
                        if field in DST
                        else "kicking_unit"
                        if field in KICK
                        else "team"
                    )
                    scores.append(
                        dict(
                            game=row[2],
                            team=row[3],
                            subject=row[4],
                            position=pos,
                            cohort="recorded_incumbent"
                            if task == "kicker"
                            else "unconditional",
                            component=field,
                            actual=row[6][j],
                            **{k: v[i, j] for k, v in models.items()},
                        )
                    )
    return totals, scores


def forecast_players(
    opportunities, observation, totals, leagues, by_player, tables, days
):
    import pyarrow.parquet as pq

    past = defaultdict(list)
    for (g, t, pid), stats in by_player.items():
        f = tables[g, t, None]
        past[pid].append(((f["season"], f["week"]), days[g], stats))
    for games in past.values():
        games.sort(key=lambda r: r[1])
    observed = {}
    for row in pq.read_table(
        observation, columns=["game", "team", "player", "probability"]
    ).to_pylist():
        if not 0 <= row["probability"] <= 1:
            raise ValueError("Invalid observability forecast")
        unique(observed, (row["game"], row["team"], row["player"]), row["probability"])
    groups = defaultdict(dict)
    for r in pq.read_table(opportunities).to_pylist():
        unique(groups[r["game"], r["team"]], r["player"], r)
    raw = {}
    conditional = {}
    final = {}
    naive = {}
    for (g, t), out in totals.items():
        f = tables[g, t, None]
        year = f["season"]
        league, reserve = leagues[year]
        players = []
        adjusted = []
        ids = []
        for pid, row in groups[g, t].items():
            recent = [
                stats
                for week, d, stats in past[pid]
                if week < (year, f["week"]) and d < f["cutoff"]
            ][-4:]
            rates = player_rates(recent, league)
            active = {k: opportunity(row[k]) for k in VOLUME}
            volume = {k: v * row["participates"] for k, v in active.items()}
            conditional[g, t, pid] = product(active, rates)
            raw[g, t, pid] = product(volume, rates)
            players.append((volume, rates))
            probability = observed.pop((g, t, pid))
            adjusted.append(({k: v * probability for k, v in volume.items()}, rates))
            ids.append(pid)
        for pid, stats in zip(
            [*ids, "REMAINDER"], reconcile(out, players, reserve, league), strict=True
        ):
            naive[g, t, pid] = stats
        reconciled = reconcile(out, adjusted, reserve, league)
        for pid, stats in zip([*ids, "REMAINDER"], reconciled, strict=True):
            final[g, t, pid] = stats
    if observed:
        raise ValueError("Unmatched observation rows")
    return raw, conditional, final, naive


def run(panel, manifest, context, reference, opportunities, observation, dest):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from threadpoolctl import threadpool_limits

    data = inputs(panel, manifest)
    tables, days = data[:2]
    teams = tables["team_features"]
    pools = samples(*data)
    populate(pools, context)
    stats, by_player, kickers, named = load_stats(manifest, pools)
    incumbents = prepare_teams(pools["team"], stats, kickers, by_player, teams)
    leagues = {
        year: league_rates(year, stats, named, teams) for year in range(2018, 2023)
    }
    with threadpool_limits(limits=1):
        totals, scores = forecast_team(pools["team"], incumbents, leagues)
    for (g, t), out in totals.items():
        opponent = totals[g, teams[g, t, None]["opponent"]]
        out["def_sacks"] = opponent["sacks_suffered"]
        out["def_interceptions"] = opponent["interceptions"]
    raw, conditional, final, naive = forecast_players(
        opportunities, observation, totals, leagues, by_player, teams, days
    )
    for row in scores:
        row["component_model"] = totals[row["game"], row["team"]][row["component"]]
        row["product"] = None
        row["naive"] = None
    with (reference / "folds.csv").open() as stream:
        import csv

        folds = list(csv.DictReader(stream))
    if len(folds) != 117:
        raise ValueError("Expected complete development folds")
    for fold in folds:
        pos, task, cohort, year = [
            fold[k] for k in ("position", "task", "cohort", "season")
        ]
        if task == "available":
            continue
        if int(year) not in range(2018, 2023):
            raise ValueError(f"Reserved fold {year}")
        name = f"{pos}-{task}-{cohort}-{year}.parquet"
        cols = [
            "game",
            "team",
            "subject",
            "component",
            "actual",
            "historical",
            "rolling",
            "expanded_ridge",
            "expanded_trees",
        ]
        for row in pq.read_table(reference / name, columns=cols).to_pylist():
            g, t, pid, k = [row[field] for field in cols[:4]]
            product_value = None
            naive_value = None
            if pos == "team":
                value = totals[g, t][k]
            elif task == "participates":
                value = row["expanded_trees"]
            elif cohort == "conditioned":
                value = conditional[g, t, pid][k]
            else:
                product_value = raw[g, t, pid][k]
                naive_value = naive[g, t, pid][k]
                value = final[g, t, pid][k]
            row.update(
                position=pos,
                cohort=cohort,
                ridge=row.pop("expanded_ridge"),
                trees=row.pop("expanded_trees"),
                component_model=value,
                product=product_value,
                naive=naive_value,
            )
            scores.append(row)
    if len(final) != len(totals) + sum(
        1
        for g, t, p in tables["player_features"]
        if teams[g, t, None]["season"] >= 2018
    ):
        raise ValueError("Candidate inventory does not reconcile")
    dest.mkdir()
    pq.write_table(pa.Table.from_pylist(scores), dest / "matched.parquet")
    pq.write_table(
        pa.Table.from_pylist(
            [
                {"game": g, "team": t, "player": pid, **s}
                for (g, t, pid), s in final.items()
            ]
        ),
        dest / "players.parquet",
    )
    pq.write_table(
        pa.Table.from_pylist(
            [{"game": g, "team": t, **s} for (g, t), s in totals.items()]
        ),
        dest / "teams.parquet",
    )
    print(len(scores), len(totals), len(final))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
