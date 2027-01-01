"""Historical development-only as-of proxies. Outcomes are separate tables."""

import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import fmean

ARCHIVE_SHA256 = "d4ca17ed5bf8589890531fc2e875df41b750776591751ae2f739010d7307d384"

YEARS = range(2016, 2023)
PLAYER = (
    "attempts",
    "passing_yards",
    "passing_tds",
    "targets",
    "receptions",
    "receiving_yards",
    "receiving_tds",
    "carries",
    "rushing_yards",
    "rushing_tds",
)
TEAM = (
    "attempts",
    "passing_yards",
    "passing_tds",
    "carries",
    "rushing_yards",
    "rushing_tds",
    "sacks_suffered",
    "passing_epa",
    "rushing_epa",
    "def_qb_hits",
)


def team(value):
    return {"SD": "LAC", "OAK": "LV"}.get(value, value)


def number(value):
    if value in ("", "NA", None):
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Nonfinite value {value}")
    return result


def ratio(num, den):
    return num / den if den else None


def distance(a, b):
    lat, lon = map(math.radians, a)
    x, y = map(math.radians, b)
    hav = (
        math.sin((lat - x) / 2) ** 2
        + math.cos(lat) * math.cos(x) * math.sin((lon - y) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(hav))


def unique(index, key, value):
    if key in index:
        raise ValueError(f"Duplicate key {key}")
    index[key] = value


def records(assets, prefix, year=None):
    if (year is None and prefix not in ("games", "players", "stadiums")) or (
        year is not None and year not in YEARS
    ):
        raise ValueError(f"Reserved season {year}")
    stem = f"{prefix}_{year}" if year else prefix
    (name,) = [n for n in assets if n in (stem + ".csv", stem + ".csv.gz")]
    path = Path(assets[name]["path"])
    with (gzip.open if name.endswith(".gz") else open)(
        path, "rt", encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            if year is None or row.get("season_type", row.get("game_type")) == "REG":
                if year and int(row["season"]) != year:
                    raise ValueError(f"Season mismatch {name}")
                yield row


def schedule(assets):
    games = {}
    first = {}
    by_team = defaultdict(list)
    for r in records(assets, "games"):
        y = int(r["season"])
        if y not in YEARS or r["game_type"] != "REG":
            continue
        gid = r["game_id"]
        week = y, int(r["week"])
        day = date.fromisoformat(r["gameday"])
        first[week] = min(day, first.get(week, day))
        unique(games, gid, r)
        for side in ("away", "home"):
            by_team[team(r[side + "_team"])].append((day, week, gid))
    return games, first, by_team


def season_data(assets, year, games, audit):
    teams = {}
    players = {}
    roster = defaultdict(dict)
    snaps = {}
    injuries = defaultdict(list)
    depth = defaultdict(set)
    for prefix, table, fields in (
        ("stats_team_week", teams, TEAM),
        ("stats_player_week", players, PLAYER),
    ):
        for r in records(assets, prefix, year):
            gid, t = r["game_id"], team(r["team"])
            meta = games[gid]
            if (int(meta["season"]), meta["week"]) != (year, r["week"]) or {
                t,
                team(r["opponent_team"]),
            } != {team(meta["home_team"]), team(meta["away_team"])}:
                raise ValueError(f"Invalid team/week {gid}/{t}")
            key = (gid, t) if table is teams else (gid, t, r["player_id"])
            unique(table, key, {f: number(r[f]) for f in fields})
    for r in records(assets, "snap_counts", year):
        if (r["game_id"], team(r["team"])) not in teams:
            raise ValueError(f"Unmatched snap team {r['game_id']}/{r['team']}")
        unique(
            snaps,
            (r["game_id"], team(r["team"]), r["pfr_player_id"]),
            number(r["offense_snaps"]),
        )
    for r in records(assets, "roster_weekly", year):
        key = (int(r["week"]), team(r["team"]))
        pid = r["gsis_id"]
        if not pid:
            audit["missing_gsis"] += 1
            continue
        if pid in roster[key]:
            audit["duplicate_roster"] += 1
            roster[key][pid] = None
        else:
            roster[key][pid] = (r["position"], r["pfr_id"], r["status"])
    for r in records(assets, "injuries", year):
        if r["gsis_id"] and r["date_modified"]:
            stamp = datetime.fromisoformat(r["date_modified"])
            if stamp.utcoffset() is None:
                raise ValueError(f"Undated injury {year}/{r['gsis_id']}")
            injuries[int(r["week"]), team(r["team"]), r["gsis_id"]].append(
                (stamp, r["report_status"] or None)
            )
    for r in records(assets, "depth_charts", year):
        if r["formation"] == "Offense" and r["gsis_id"] and r["depth_team"]:
            depth[int(r["week"]), team(r["club_code"]), r["gsis_id"]].add(
                r["depth_team"]
            )
    audit.update(
        team_stats=len(teams),
        player_stats=len(players),
        snaps=len(snaps),
        injury_keys=len(injuries),
        depth_keys=len(depth),
    )
    return teams, players, roster, snaps, injuries, depth


def observed(stats, snap, report):
    if snap is not None and snap > 0:
        return "offense_exposed"
    if stats and any(stats[k] for k in ("attempts", "targets", "carries")):
        return "opportunity_recorded"
    if report == "Out":
        return "reported_out"
    return "zero_offense_snaps" if snap == 0 else "unknown"


def play_features(assets, year, games, audit):
    import pyarrow.parquet as pq

    if year not in YEARS:
        raise ValueError(f"Reserved season {year}")

    def read(prefix, fields):
        path = assets[f"{prefix}_{year}.parquet"]["path"]
        return pq.read_table(path, columns=fields, use_threads=False).to_pylist()

    participation = {}
    for r in read(
        "pbp_participation",
        [
            "nflverse_game_id",
            "play_id",
            "possession_team",
            "offense_players",
            "n_offense",
        ],
    ):
        unique(participation, (r["nflverse_game_id"], r["play_id"]), r)
    stats = defaultdict(Counter)
    events = defaultdict(Counter)
    fields = [
        "game_id",
        "season_type",
        "play_id",
        "play_type",
        "posteam",
        "down",
        "qb_dropback",
        "epa",
        "two_point_attempt",
        "sack",
        "passer_player_id",
        "rusher_player_id",
        "receiver_player_id",
    ]
    seen = set()
    rejected = set()
    for r in read("play_by_play", fields):
        if (
            r["season_type"] != "REG"
            or r["play_type"] not in ("run", "pass")
            or r["two_point_attempt"] != 0
        ):
            continue
        gid = r["game_id"]
        key = gid, r["play_id"]
        t = team(r["posteam"])
        meta = games[gid]
        if key in seen or t not in (team(meta["home_team"]), team(meta["away_team"])):
            raise ValueError(f"Invalid scrimmage key {key}")
        seen.add(key)
        if r["play_type"] == "run":
            actors = [r["rusher_player_id"]]
        elif not r["sack"]:
            actors = [r["passer_player_id"]]
            if r["receiver_player_id"]:
                actors.append(r["receiver_player_id"])
        else:
            actors = []
        s = stats[gid, t]
        s["plays"] += 1
        if r["epa"] is not None:
            s["epa"] += r["epa"]
            s["graded"] += 1
        if r["down"] in (1, 2) and r["qb_dropback"] in (0, 1):
            s["early"] += 1
            s["dropbacks"] += r["qb_dropback"]
        part = participation.get(key)
        ids = (part["offense_players"] or "").split(";") if part else []
        if (
            not part
            or len(ids) != part["n_offense"]
            or len(set(ids)) != len(ids)
            or "" in ids
            or t != team(part["possession_team"])
            or not set(actors) <= set(ids)
        ):
            rejected.add((gid, t))
            audit["invalid_participation_plays"] += 1
            continue
        for pid in ids:
            events[gid, t, pid]["snaps"] += 1
        for pid in actors:
            events[gid, t, pid]["opportunities"] += 1
    audit[f"quarantined_{year}"] = sorted(rejected)
    events = {k: v for k, v in events.items() if k[:2] not in rejected}
    audit["scrimmage_plays"] += len(seen)
    audit["observed_player_games"] += len(events)
    audit["zero_attributed"] += sum(v["opportunities"] == 0 for v in events.values())
    return dict(stats), dict(events)


def prior_games(calendar, cutoff, target):
    return sorted(
        (d, week, g) for d, week, g in calendar if d < cutoff and week < target
    )[-4:]


def build(manifest, dest):
    import pyarrow as pa
    import pyarrow.parquet as pq

    if dest.exists():
        raise FileExistsError(dest)
    if pa.__version__ != "27.0.0":
        raise ValueError("Requires qualified PyArrow 27.0.0")
    assets = json.loads(manifest.read_text())["assets"]
    pins = {name: item["sha256"] for name, item in assets.items()}
    if (
        hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
        != ARCHIVE_SHA256
    ):
        raise ValueError("Unrecognized archive revision")
    for name, item in assets.items():
        if (
            hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest()
            != item["sha256"]
        ):
            raise ValueError(f"Changed source {name}")
    games, first, calendar = schedule(assets)
    coords = {
        r["stadium_id"]: (float(r["lat"]), float(r["lon"]))
        for r in records(assets, "stadiums")
    }
    bridge = defaultdict(set)
    for r in records(assets, "players"):
        if r["gsis_id"] and r["pfr_id"]:
            bridge[r["pfr_id"]].add(r["gsis_id"])
    audit = Counter()
    team_stats = {}
    player_stats = {}
    rosters = {}
    snaps = {}
    reports = {}
    ranks = {}
    plays = {}
    events = {}
    for y in YEARS:
        scrimmage, participation = play_features(assets, y, games, audit)
        plays.update(scrimmage)
        events.update(participation)
        tables = season_data(assets, y, games, audit)
        for table, part in zip(
            (team_stats, player_stats, rosters, snaps, reports, ranks),
            tables,
            strict=True,
        ):
            table.update({(y, *k): v for k, v in part.items()})
    output = defaultdict(list)
    for gid, r in sorted(games.items()):
        y, w = int(r["season"]), int(r["week"])
        cutoff = first[y, w] - timedelta(days=7)
        output["context_only"].append(
            {
                "game_id": gid,
                **{
                    k: number(r[k])
                    for k in ("spread_line", "total_line", "temp", "wind")
                },
            }
        )
        for side, other in (("home", "away"), ("away", "home")):
            t, opp = team(r[side + "_team"]), team(r[other + "_team"])
            key = {"game_id": gid, "team": t}
            current = team_stats[y, gid, t]
            feature = dict(
                **key,
                season=y,
                week=w,
                cutoff=cutoff,
                opponent=opp,
                home=side == "home",
                location=r["location"],
                venue=r["stadium_id"],
                rest=number(r[side + "_rest"]),
            )
            output["team_labels"].append(
                {**key, **current, "points": number(r[side + "_score"])}
            )
            own_history = []
            for club, prefix in ((opp, "opponent_"), (t, "own_")):
                history = prior_games(calendar[club], cutoff, (y, w))
                if club == t:
                    own_history = history
                feature[prefix + "games"] = len(history)
                values = defaultdict(list)
                for _, (yr, _), g in history:
                    past = games[g]
                    home = team(past["home_team"]) == club
                    rival = team(past["away_team" if home else "home_team"])
                    offense = team_stats[yr, g, club]
                    defense = team_stats[yr, g, rival]
                    for label, club_id in (("off", club), ("allowed", rival)):
                        line = plays[g, club_id]
                        values[label + "_early_dropback"].append(
                            ratio(line["dropbacks"], line["early"])
                        )
                        values[label + "_scrimmage_epa"].append(
                            ratio(line["epa"], line["graded"])
                        )
                    for label, s in (("off", offense), ("allowed", defense)):
                        drop = s["attempts"] + s["sacks_suffered"]
                        volume = drop + s["carries"]
                        values[label + "_epa_per_play"].append(
                            ratio(s["passing_epa"] + s["rushing_epa"], volume)
                        )
                        values[label + "_sack_rate"].append(
                            ratio(s["sacks_suffered"], drop)
                        )
                        values[label + "_dropback_rate"].append(ratio(drop, volume))
                        values[label + "_plays"].append(volume)
                    values["qb_hits"].append(offense["def_qb_hits"])
                for name, series in values.items():
                    if None not in series:
                        feature[prefix + name] = fmean(series)
                if history:
                    feature[prefix + "last_game"] = g
                    feature[prefix + "coach"] = past[
                        "home_coach" if home else "away_coach"
                    ]
                    feature[prefix + "venue_km"] = distance(
                        coords[past["stadium_id"]], coords[r["stadium_id"]]
                    )
            output["team_features"].append(feature)
            if not own_history:
                continue
            _, (yr, wk), prior = own_history[-1]
            for pid, identity in rosters[yr, wk, t].items():
                if not identity or identity[0] not in ("QB", "RB", "WR", "TE"):
                    continue
                pos, pfr, status = identity
                if not pfr or bridge[pfr] != {pid}:
                    audit["unresolved_pfr"] += 1
                    pfr = None
                pk = {**key, "gsis_id": pid}
                prev = player_stats.get((yr, prior, t, pid))
                rank = ranks.get((yr, wk, t, pid), set())
                report = [
                    s
                    for stamp, s in reports.get((yr, wk, t, pid), [])
                    if stamp.date() < cutoff
                ]
                prior_snap = snaps.get((yr, prior, t, pfr))
                prior_events = events.get((prior, t, pid))
                output["player_features"].append(
                    {
                        **pk,
                        "prior_game": prior,
                        "position": pos,
                        "prior_status": status,
                        "prior_depth": next(iter(rank)) if len(rank) == 1 else None,
                        "prior_report": report[0] if len(report) == 1 else None,
                        "prior_snaps": prior_snap,
                        "prior_attributed": prior_events["opportunities"]
                        if prior_events
                        else None,
                        **{f: prev[f] if prev else None for f in PLAYER},
                    }
                )
                actual = player_stats.get((y, gid, t, pid))
                snap = snaps.get((y, gid, t, pfr))
                statuses = reports.get((y, w, t, pid), [])
                status = statuses[0][1] if len(statuses) == 1 else None
                target_events = events.get((gid, t, pid))
                state = (
                    "offense_exposed"
                    if target_events
                    else observed(actual, snap, status)
                )

                output["player_labels"].append(
                    {
                        **pk,
                        "offense_snaps": snap,
                        "attributed": target_events["opportunities"]
                        if target_events
                        else None,
                        "state": state,
                        **{f: actual[f] if actual else None for f in PLAYER},
                    }
                )
    # A traded player can appear in both lagged team pools for one target week.
    candidates = output["player_features"]

    def identity(row):
        game = games[row["game_id"]]
        return game["season"], game["week"], row["gsis_id"]

    counts = Counter(identity(row) for row in candidates)
    keep = [counts[identity(row)] == 1 for row in candidates]
    audit["ambiguous_candidates"] = keep.count(False)
    for name in ("player_features", "player_labels"):
        output[name] = [row for row, ok in zip(output[name], keep, strict=True) if ok]
    audit["label_states"] = dict(
        Counter(row["state"] for row in output["player_labels"])
    )
    audit["observed_zero_without_stats"] = sum(
        row["attributed"] == 0 and row["attempts"] is None
        for row in output["player_labels"]
    )
    dest_final = dest
    dest = dest.with_name(dest.name + ".partial")
    dest.mkdir()
    for name, rows in output.items():
        columns = sorted({col for row in rows for col in row})
        table = pa.table({col: [r.get(col) for r in rows] for col in columns})
        pq.write_table(table, dest / (name + ".parquet"))
        audit[name] = len(rows)
    audit["archive_sha256"] = ARCHIVE_SHA256
    audit["implementation_sha256"] = hashlib.sha256(
        Path(__file__).read_bytes()
    ).hexdigest()
    audit["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    (dest / "audit.json").write_text(json.dumps(audit, indent=2))
    dest.rename(dest_final)
    print({k: v for k, v in audit.items() if type(v) is int})


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
