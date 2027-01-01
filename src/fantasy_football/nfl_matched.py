"""Offline WR-019 matched development replay."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from statistics import fmean

from fantasy_football import nfl_game_forecast as game
from fantasy_football.nfl_play_intake import (
    PARTICIPATION,
    PBP,
    _verified,
    checked_rows,
    reviewed_game,
)

SCHEDULE = "3bb2461ce59ed3000201778d12af54017f13e2c2bf054211cd1b546ac7752d57"
ROSTERS = {
    2020: "d40e7b032154327cc422fc0fee386a27a59832796620cddffc80d814e3f6f65a",
    2021: "e0adecac6831b7a85426053922a77dd8a6028e018f2c1850e0dbc03483197a2c",
    2022: "ea82d4463637b3cb8de7c966797447f085e00b828467832d79ba8e8acc521048",
}
FIELDS = ("attempts", "targets", "carries", "field_goals_attempted")
EXTRA = ("game_date", "two_point_attempt", *(c + "_player_id" for c in game.CHANNELS))
SEED = 19022
PATHS = 16


def records(path, pin):
    data = _verified(path, pin, 8 * 1024**2)
    return csv.DictReader(gzip.decompress(data).decode("utf-8-sig").splitlines())


def inventory(year, pbp, parts, catalog):
    schedule = {
        r["game_id"]: r
        for r in records(catalog / "nflverse-pilot-2024-2025/games.csv.gz", SCHEDULE)
        if r["season"] == str(year) and r["game_type"] == "REG"
    }
    positions = defaultdict(set)
    for r in records(
        catalog / f"nflverse-expanded-2020-2025/roster_weekly_{year}.csv.gz",
        ROSTERS[year],
    ):
        if r["game_type"] == "REG":
            positions[int(r["week"]), r["team"], r["gsis_id"]].add(r["position"])
    participation = checked_rows(parts, year, family="participation")
    index = {(r["nflverse_game_id"], r["play_id"]): r for r in participation}
    rows = checked_rows(pbp, year, family="pbp", extra_fields=EXTRA)
    rows = [r for r in rows if r["season_type"] == "REG"]
    raw = {(r["game_id"], r["play_id"]) for r in rows}
    if (
        len(raw) != len(rows)
        or len(index) != len(participation)
        or raw - index.keys()
        or {g for g, _ in raw} != schedule.keys()
        or not schedule.keys() <= {g for g, _ in index}
    ):
        raise ValueError(f"Game inventory or duplicate play {year}")
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["game_id"]].append(r)
    counts = Counter(
        raw=len(raw),
        games=len(schedule),
        participation=len(index),
        pbp_only=len(raw - index.keys()),
        part_only_reg=sum(g in schedule for g, _ in index.keys() - raw),
        outside=sum(g not in schedule for g, _ in index),
    )
    fixtures = {}
    history = []
    outcomes = {}
    for key, source in grouped.items():
        meta = schedule[key]
        week = int(meta["week"])
        teams = meta["home_team"], meta["away_team"]
        eligible = []
        if any(
            (r["season"], r["week"], r["home_team"], r["away_team"])
            != (year, week, *teams)
            for r in source
        ):
            raise ValueError(f"Schedule mismatch {key}")
        if not meta["home_score"] or not meta["away_score"]:
            raise ValueError(f"Unsettled {key}")
        for r in source:
            if r["game_date"] != meta["gameday"]:
                raise ValueError(f"Date mismatch {key}")
            if (
                r["play_type"] in ("pass", "run", "field_goal")
                and r["two_point_attempt"] == 0
            ):
                if {r["posteam"], r["defteam"]} != set(teams):
                    raise ValueError(f"Invalid possession {key}/{r['play_id']}")
                eligible.append(r)
        durations = defaultdict(set)
        for r in eligible:
            durations[r["fixed_drive"]].add(
                (r["posteam"], r["drive_time_of_possession"])
            )
        counts["no_attempt"] += sum(
            not any(
                r["posteam"] == team and r["play_type"] == "field_goal"
                for r in eligible
            )
            for team in teams
        )
        fixtures[key] = (year, week, date.fromisoformat(meta["gameday"]), teams)
        if any(len(v) != 1 for v in durations.values()):
            counts["conflicts"] += 1
        else:
            detail, obs = reviewed_game(
                source,
                all_plays=[r["play_id"] for r in source],
                expected_plays=[r["play_id"] for r in eligible],
                season=year,
                week=week,
                game=key,
                played_on=date.fromisoformat(meta["gameday"]),
                teams=teams,
                source_sha256=PBP[year],
            )
            history.extend(obs)
            counts["drives"] += len(detail)
            counts["zero_fg"] += sum(o.offense.field_goal_accuracy is None for o in obs)
        for team in teams:
            stats = Counter()
            players = defaultdict(Counter)
            for r in eligible:
                if r["posteam"] != team:
                    continue
                k = key, r["play_id"]
                part = index[k]
                sides = []
                for side in ("offense", "defense"):
                    ids = set(part[side + "_players"].split(";"))
                    if "" in ids or len(ids) != part["n_" + side]:
                        raise ValueError(f"Invalid {side} {k}")
                    sides.append(ids)
                if part["possession_team"] != team or sides[0] & sides[1]:
                    raise ValueError(f"Side mismatch {k}")
                counts["matched"] += 1
                for pid in sides[0]:
                    players[pid]["snaps"] += 1
                kind = r["play_type"]
                stats["plays"] += kind != "field_goal"
                stats["yards"] += (
                    r["passing_yards"]
                    if r["complete_pass"]
                    else r["rushing_yards"]
                    if kind == "run"
                    else 0
                )
                stats["td"] += r["pass_touchdown"] + r["rush_touchdown"]
                channels = (
                    (0, 1)
                    if kind == "pass" and not r["sack"]
                    else (2,)
                    if kind == "run"
                    else (3,)
                    if kind == "field_goal"
                    else ()
                )
                for i in channels:
                    pid = r[EXTRA[i + 2]]
                    if pid:
                        if pid not in sides[0]:
                            raise ValueError(f"Unexpected participant {k}/{pid}")
                        players[pid][FIELDS[i]] += 1
                    else:
                        if i != 1:
                            raise ValueError(f"Missing {FIELDS[i]} participant {k}")
                        stats["unattributed_targets"] += 1
                        counts["unattributed_targets"] += 1
            labels = {
                p: next(iter(pos))
                for p in players
                if len(pos := positions[week, team, p]) == 1
            }
            counts["exposed"] += sum(bool(v["snaps"]) for v in players.values())
            counts["zero"] += sum(
                bool(v["snaps"]) and not any(v[f] for f in FIELDS)
                for v in players.values()
            )
            outcomes[key, team] = stats, dict(players), labels
    print(year, counts, flush=True)
    counts["anti_join"] = sorted((g, p) for g, p in index.keys() - raw if g in schedule)
    counts["conflict_games"] = sorted(set(fixtures) - {o.game_id for o in history})
    return history, outcomes, dict(counts), fixtures


def bindings(team, window, outcomes):
    if len(set(window)) != 4 or len(window) != 4:
        raise ValueError(f"Expected four distinct games for {team}")
    evidence = ",".join(window)
    games = [outcomes[key, team] for key in window]
    roles = []
    remainder = [1] * 4
    remainder[1] += sum(stats["unattributed_targets"] for stats, _, _ in games)
    for pid in sorted(set().union(*(players for _, players, _ in games))):
        exposed = [players[pid] for _, players, _ in games if pid in players]
        position = next(
            (labels.get(pid) for _, players, labels in games if pid in players), None
        )
        weights = tuple(sum(v[f] for v in exposed) for f in FIELDS)
        if position in ("QB", "RB", "WR", "TE", "K"):
            roles.append(
                game.PlayerRole(
                    pid, team, position, len(exposed) / 4, weights, evidence=evidence
                )
            )
        else:
            for i, w in enumerate(weights):
                remainder[i] += w
    return roles, tuple(remainder)


def freeze(data):
    observations = {(o.game_id, o.team): o for history, *_ in data for o in history}
    outcomes = {k: v for _, result, _, _ in data for k, v in result.items()}
    fixtures = {k: v for *_, schedule in data for k, v in schedule.items()}
    build = sha256(
        b"".join(
            Path(__file__).with_name(f"nfl_{name}.py").read_bytes()
            for name in (
                "matched",
                "play_intake",
                "game_forecast",
                "drive_history",
                "role_ridge",
            )
        )
    ).hexdigest()
    source = sha256(
        str(
            (
                SCHEDULE,
                ROSTERS,
                [PBP[y] for y in ROSTERS],
                [PARTICIPATION[y] for y in ROSTERS],
            )
        ).encode()
    ).hexdigest()
    examples = []
    forecasts = {}
    excluded = {}
    for key, (year, week, day, teams) in sorted(fixtures.items()):
        first = min(d for y, w, d, _ in fixtures.values() if (y, w) == (year, week))
        cutoff = first - timedelta(days=7)
        req = game.GameRequest(
            key,
            year,
            week,
            *teams,
            first,
            cutoff.isoformat() + "T00:00:00Z",
            source,
            "0" * 64,
            build,
            SEED,
        )
        windows = {
            team: [
                g
                for _, g in sorted(
                    (
                        (d, g)
                        for g, (y, w, d, pair) in fixtures.items()
                        if team in pair and (y, w) < (year, week) and d < cutoff
                    ),
                    reverse=True,
                )[:4]
            ]
            for team in teams
        }
        if any(len(v) < 4 for v in windows.values()):
            excluded[key] = "warmup"
            continue
        if any((g, t) not in observations for t in teams for g in [key, *windows[t]]):
            excluded[key] = "drive conflict"
            continue
        history = [observations[g, t] for t in teams for g in windows[t]]
        try:
            features = {t: game.context_features(req, history, t) for t in teams}
        except ValueError as exc:
            if not str(exc).startswith("No exposed"):
                raise
            excluded[key] = str(exc)
            continue
        examples.extend(
            game.ContextExample(key, t, year, features[t], observations[key, t].offense)
            for t in teams
        )
        if year == 2020:
            excluded[key] = "training"
            continue
        roles = []
        remainder = {}
        for t in teams:
            bound, remainder[t] = bindings(t, windows[t], outcomes)
            roles.extend(bound)
        if len({r.player_id for r in roles}) != len(roles):
            excluded[key] = "ambiguous team"
            continue
        forecasts[key] = (req, roles, remainder, features, windows)
    models = {
        y: game.fit_context(
            [
                e
                for e in examples
                if e.season < y
                and fixtures[e.game_id][2]
                < min(d for yr, _, d, _ in fixtures.values() if yr == y)
                - timedelta(days=7)
            ]
        )
        for y in (2021, 2022)
    }
    frozen = {}
    for key, (req, roles, remainder, features, windows) in forecasts.items():
        profiles = {
            "history": {
                t: game.TeamProfile(*x[: len(game.PARAMETERS)])
                for t, x in features.items()
            }
        }
        try:
            profiles["ridge"] = {
                t: game.context_prediction(models[req.season], x)
                for t, x in features.items()
            }
        except ValueError as exc:
            if str(exc) not in (
                "Unsupported team profile",
                "Incompatible passing event probabilities",
            ):
                raise
            excluded[key] = str(exc)
            continue
        frozen[key] = {
            "request": asdict(req),
            "roles": [asdict(r) for r in roles],
            "remainder": remainder,
            "windows": windows,
            "profiles": {
                label: {t: asdict(p) for t, p in pair.items()}
                for label, pair in profiles.items()
            },
        }
    print(len(frozen), Counter(excluded.values()), flush=True)
    return {
        "paths": PATHS,
        "protocol": "matched-v1: team plays yards td, exposed prior-positive channels, paired week jackknife",
        "inventory": [row[2] for row in data],
        "excluded": excluded,
        "games": frozen,
    }, outcomes


def losses(values, actual):
    n = len(values)
    error = fmean(values) - actual
    spread = sum((2 * i + 1 - n) * v for i, v in enumerate(sorted(values))) / n**2
    return error, abs(error), error**2, fmean(abs(v - actual) for v in values) - spread


def scores(frozen, outcomes):
    from dataclasses import replace

    for key, item in frozen["games"].items():
        request = item["request"].copy()
        request["earliest_week_day"] = date.fromisoformat(request["earliest_week_day"])
        req = game.GameRequest(**request)
        roles = [game.PlayerRole(**r) for r in item["roles"]]
        remainder = item["remainder"]
        for label, pair in item["profiles"].items():
            profiles = {t: game.TeamProfile(**p) for t, p in pair.items()}
            for family in ("aggregate-v1", "drive-v1"):
                bound = replace(
                    req,
                    configuration_sha256=game.configuration_digest(
                        profiles, roles, remainder, family
                    ),
                )
                paths = [
                    game.sample_game(
                        bound, profiles, roles, remainder, i, family=family
                    )
                    for i in range(frozen["paths"])
                ]
                for team in pair:
                    actual, players, _ = outcomes[key, team]
                    sims = [p["teams"][team] for p in paths]
                    for name, fields in (
                        ("plays", ("plays",)),
                        ("yards", ("passing_yards", "rushing_yards")),
                        ("td", ("passing_tds", "rushing_tds")),
                    ):
                        yield (
                            key,
                            label,
                            family,
                            "team",
                            team,
                            name,
                            *losses(
                                [sum(s[f] for f in fields) for s in sims], actual[name]
                            ),
                        )
                    for role in roles:
                        pid = role.player_id
                        if role.team != team or pid not in players:
                            continue
                        for channel, field in enumerate(FIELDS):
                            if not role.shares[channel]:
                                continue
                            yield (
                                key,
                                label,
                                family,
                                role.position,
                                pid,
                                field,
                                *losses(
                                    [p["players"][pid]["stats"][field] for p in paths],
                                    players[pid][field],
                                ),
                            )


def main(pbp, catalog, folder):
    data = [
        inventory(y, pbp, catalog / "participation-intake-2020-2023", catalog)
        for y in ROSTERS
    ]
    frozen, outcomes = freeze(data)
    folder.mkdir()
    path = folder / "freeze.json"
    path.write_text(json.dumps(frozen, sort_keys=True, default=date.isoformat))
    with (folder / "losses.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "game",
                "profile",
                "family",
                "position",
                "subject",
                "component",
                "bias",
                "absolute",
                "squared",
                "crps",
            ]
        )
        writer.writerows(scores(json.loads(path.read_text()), outcomes))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
