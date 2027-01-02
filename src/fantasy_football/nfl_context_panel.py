"""WR-019 development context and participation evidence, separate from frozen scores."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, pstdev

from nfl_direct import inputs, player_targets
from nfl_panel import YEARS, number, prior_games, ratio, records, schedule, team, unique

RECEIPT = "44e46cdbd1f1cb912ababc2bc18b88f3a9d63648ffb162e085a0c179b52228be"
GROUPS = ("line", "defense", "competition", "role", "coach", "travel", "season")


def checked(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source drift {path.name}")


def sources(manifest, extra):
    assets = json.loads(manifest.read_text())["assets"]
    for name, item in assets.items():
        if name in ("stadiums.csv", "players.csv.gz") or any(
            f"_{y}." in name for y in YEARS
        ):
            checked(Path(item["path"]), item["sha256"])
    receipt = extra / "receipt.json"
    checked(receipt, RECEIPT)
    for name, item in json.loads(receipt.read_text()).items():
        checked(extra / name, item["sha256"])
        assets[name] = {"path": str(extra / name)}
    return assets


def census(assets, y):
    import pyarrow.parquet as pq

    if y not in YEARS:
        raise ValueError(f"Reserved year {y}")

    def read(stem, cols):
        return pq.read_table(
            assets[f"{stem}_{y}.parquet"]["path"], columns=cols, use_threads=False
        ).to_pylist()

    index = {}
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
        unique(index, (r["nflverse_game_id"], r["play_id"]), r)
    counts = Counter()
    bad = set()
    fields = [
        "season_type",
        "game_id",
        "play_id",
        "posteam",
        "play_type",
        "two_point_attempt",
        "sack",
        "passer_player_id",
        "receiver_player_id",
        "rusher_player_id",
    ]
    for r in read("play_by_play", fields):
        if (
            r["season_type"] != "REG"
            or r["play_type"] not in ("pass", "run")
            or r["two_point_attempt"] != 0
        ):
            continue
        g, t = r["game_id"], team(r["posteam"])
        counts[g, t] += 1
        p = index.get((g, r["play_id"]))
        ids = (p["offense_players"] or "").split(";") if p else []
        actors = (
            [r["rusher_player_id"]]
            if r["play_type"] == "run"
            else []
            if r["sack"]
            else [r["passer_player_id"]]
        )
        if r["receiver_player_id"] and r["play_type"] == "pass":
            actors.append(r["receiver_player_id"])
        if (
            not p
            or p["n_offense"] != 11
            or len(ids) != 11
            or len(set(ids)) != 11
            or "" in ids
            or team(p["possession_team"]) != t
            or not set(actors) <= set(ids)
        ):
            bad.add((g, t))
    return set(counts) - bad


def collect(assets):
    roster = defaultdict(dict)
    depth = defaultdict(set)
    reports = defaultdict(list)
    pressure = Counter()
    lines = defaultdict(dict)
    snaps = {}
    complete = set()
    defense = defaultdict(Counter)
    workload = {}
    for y in YEARS:
        complete.update(census(assets, y))
        for r in records(assets, "roster_weekly", y):
            k = (y, int(r["week"]), team(r["team"]))
            pid = r["gsis_id"]
            if pid:
                roster[k][pid] = (
                    (r["status"], r["position"], r["pfr_id"])
                    if pid not in roster[k]
                    else None
                )
        for r in records(assets, "depth_charts", y):
            if r["formation"] == "Offense" and r["depth_team"] and r["gsis_id"]:
                depth[y, int(r["week"]), team(r["club_code"]), r["gsis_id"]].add(
                    int(r["depth_team"])
                )
        for r in records(assets, "injuries", y):
            if r["gsis_id"] and r["date_modified"]:
                reports[y, int(r["week"]), team(r["team"]), r["gsis_id"]].append(
                    (r["date_modified"][:10], r["report_status"])
                )
        for r in records(assets, "snap_counts_new", y):
            k = (r["game_id"], team(r["team"]))
            pid = r["gsis_id"]
            n = int(r["offense_snaps"])
            unique(snaps, (*k, pid), (n, r["pfr_player_id"]))
            if r["position"] in ("C", "G", "T", "OT", "OG", "OL") and n > 0:
                lines[k][pid] = n
        if y >= 2018:
            for r in records(assets, "advstats_week_pass", y):
                pressure[r["game_id"], team(r["team"])] += int(r["times_pressured"])
        for r in records(assets, "stats_player_week", y):
            k = (r["game_id"], team(r["team"]), r["player_id"])
            workload[k] = sum(int(r[f]) for f in ("attempts", "targets", "carries"))
            if r["position"] in ("QB", "RB", "TE", "WR"):
                d = defense[r["game_id"], team(r["opponent_team"]), r["position"]]
                for field in (
                    "targets",
                    "receptions",
                    "receiving_yards",
                    "carries",
                    "rushing_yards",
                    "receiving_tds",
                ):
                    d[field] += int(r[field])
    return roster, depth, reports, pressure, lines, snaps, complete, defense, workload


def mean(values):
    known = [x for x in values if x is not None]
    return fmean(known) if known else None


def compare_sets(a, b):
    return len(a & b) / len(a | b) if a and b else None


def participation_state(status, label, conflict, recovered, new_count, identity_ok):
    if conflict:
        return "conflicting_snap_sources"
    if status == "INA":
        if label["state"] == "offense_exposed" or (
            new_count is not None and new_count > 0
        ):
            raise ValueError(
                f"Inactive with observed offense {label['game_id']}/{label['gsis_id']}"
            )
        return "weekly_inactive"
    if label["state"] == "offense_exposed" or (recovered and new_count > 0):
        return "exposed"
    if label["state"] == "zero_offense_snaps" or (recovered and new_count == 0):
        return "zero_offense_snaps"
    return "missing_evidence" if identity_ok else "unresolved_snap_identity"


def make(panel, manifest, extra, dest):
    import pyarrow as pa
    import pyarrow.parquet as pq

    tables, _, turnovers, status = inputs(panel, manifest)
    assets = sources(manifest, extra)
    games, _, calendar = schedule(assets)
    stadium = {r["stadium_id"]: r for r in records(assets, "stadiums")}
    roster, depth, reports, pressure, lines, snaps, complete, defense, workload = (
        collect(assets)
    )
    labels = tables["team_labels"]
    teams = tables["team_features"]
    candidates = defaultdict(list)
    for key, row in tables["player_features"].items():
        candidates[key[:2]].append((key[2], row))
    bridge = defaultdict(set)
    for row in records(assets, "players"):
        if row["gsis_id"] and row["pfr_id"]:
            bridge[row["pfr_id"]].add(row["gsis_id"])
    evidence = []
    team_rows = []
    player_rows = []

    def week(g, t):
        r = teams[g, t, None]
        return r["season"], r["week"], t

    def rank(g, t, pid):
        values = depth.get((*week(g, t), pid), set())
        return next(iter(values)) if len(values) == 1 else None

    for (g, t, _), r in teams.items():
        y, w, _ = week(g, t)
        opp = r["opponent"]
        cutoff = r["cutoff"]

        def recent(club, cutoff=cutoff, y=y, w=w):
            return [game for _, _, game in prior_games(calendar[club], cutoff, (y, w))]

        own = recent(t)
        other = recent(opp)
        venue = stadium[r["venue"]]
        rest = teams[g, opp, None]["rest"]
        f = {
            "game": g,
            "team": t,
            "travel.rest_edge": r["rest"] - rest,
            "travel.short_week": r["rest"] < 7,
            "travel.roof_type": venue["roof_type"],
            "travel.altitude": number(venue["altitude"]),
            "season.week": w,
            "season.current": sum(week(h, t)[0] == y for h in own),
        }
        if own:
            last = own[-1]
            old = teams[last, t, None]
            previous = stadium[old["venue"]]
            f["travel.cross_zone"] = previous["tz"] != venue["tz"]
            f["travel.consecutive_away"] = not r["home"] and not old["home"]
            f["season.lag_days"] = (cutoff - games_day(games, last)).days
            f["season.transition"] = old["season"] != y
            f["season.pace_sd"] = pstdev(
                [
                    labels[h, t, None]["attempts"] + labels[h, t, None]["carries"]
                    for h in own
                ]
            )
            linemen = lines[last, t]
            if linemen:
                f["line.count"] = len(linemen)
                f["line.top5_share"] = sum(sorted(linemen.values())[-5:]) / sum(
                    linemen.values()
                )
            f["line.pressures"] = mean([pressure.get((h, t)) for h in own])
            f["line.opponent_hits"] = mean(
                [labels[h, opp, None]["def_qb_hits"] for h in other]
            )
            if len(own) > 1:
                prior = own[-2]
                f["line.continuity"] = compare_sets(set(linemen), set(lines[prior, t]))
                for name, club in (("own", t), ("opponent", opp)):
                    past = own if club == t else other
                    if len(past) >= 2:
                        coaches = [
                            games[h][
                                "home_coach"
                                if teams[h, club, None]["home"]
                                else "away_coach"
                            ]
                            for h in past
                        ]
                        f["coach." + name + "_change"] = coaches[-1] != coaches[-2]
                ratios = [
                    ratio(
                        labels[h, t, None]["attempts"],
                        labels[h, t, None]["attempts"] + labels[h, t, None]["carries"],
                    )
                    for h in own
                ]
                f["coach.pass_shift"] = ratios[-1] - fmean(ratios[:-1])
                f["coach.volatility"] = pstdev(ratios)
            for k in (
                "passing_yards",
                "rushing_yards",
                "passing_tds",
                "rushing_tds",
                "attempts",
                "carries",
                "sacks_suffered",
            ):
                f["defense.allowed_" + k] = mean(
                    [labels[h, teams[h, opp, None]["opponent"], None][k] for h in other]
                )
            previous_rosters = [
                {
                    p
                    for p, v in roster[week(h, t)].items()
                    if v and v[0] == "ACT" and v[1] in ("QB", "WR", "RB", "TE")
                }
                for h in own
            ]
            if len(own) > 1:
                f["competition.retained"] = compare_sets(
                    previous_rosters[-1], previous_rosters[-2]
                )
            active = previous_rosters[-1]
            f["competition.active"] = len(active)
            f["competition.qb_work"] = max(
                (
                    workload[last, t, p]
                    for p in active
                    if roster[week(last, t)][p][1] == "QB" and (last, t, p) in workload
                ),
                default=None,
            )
            depths = (
                [(rank(last, t, p), rank(own[-2], t, p)) for p in active]
                if len(own) > 1
                else []
            )
            f["role.promotions"] = mean([int(a < b) for a, b in depths if a and b])
        team_rows.append(f)
        for pid, p in candidates[g, t]:
            if not own or last != p["prior_game"]:
                raise ValueError(f"Prior mismatch {g}/{t}/{pid}")
            pos = p["position"]
            key = g, t, pid
            label = tables["player_labels"][key]
            current = roster[y, w, t].get(pid)
            revised = snaps.get(key)
            orig = label["offense_snaps"]
            known = "participates" in player_targets(
                label, status.get((y, w, t, pid)), turnovers.get(key)
            )
            linked = bool(
                current and current[2] and revised and revised[1] == current[2]
            )
            conflict = bool(
                revised and orig is not None and (orig > 0) != (revised[0] > 0)
            )
            closed = (g, t) in complete
            recovered = not known and linked and not conflict
            pfr = roster[week(last, t)][pid][2]
            identity_ok = bool(pfr and bridge[pfr] == {pid}) or linked
            state = participation_state(
                status.get((y, w, t, pid)),
                label,
                conflict,
                recovered,
                revised[0] if revised else None,
                identity_ok,
            )
            evidence.append(
                {
                    "game": g,
                    "team": t,
                    "player": pid,
                    "position": pos,
                    "season": y,
                    "known": known,
                    "panel_state": label["state"],
                    "reconciled": state,
                    "snap_identity": identity_ok,
                    "weekly_stats": label["attempts"] is not None,
                    "zero_attributed": label["attributed"] == 0
                    if label["attributed"] is not None
                    else None,
                    "reported_out": any(
                        s == "Out" for _, s in reports.get((y, w, t, pid), [])
                    ),
                    "status": current[0] if current else None,
                    "old_snaps": orig,
                    "new_snaps": revised[0] if revised else None,
                    "conflict": conflict,
                    "linked": linked,
                    "recovered": recovered,
                    "attributed": label["attributed"],
                    "complete": closed,
                    "scrimmage": (label["attributed"] is not None)
                    if closed and current
                    else None,
                }
            )
            x = {"game": g, "team": t, "player": pid}
            peers = [
                q for q in active if q != pid and roster[week(last, t)][q][1] == pos
            ]
            x["competition.peers"] = len(peers)
            loads = [workload[last, t, q] for q in peers if (last, t, q) in workload]
            x["competition.peer_work"] = sum(loads) if loads else None
            x["competition.max_peer"] = max(loads, default=None)
            reported = [
                s
                for q in peers
                for stamp, s in reports.get((*week(last, t), q), [])
                if stamp < cutoff.isoformat() and s
            ]
            x["competition.peer_reports"] = len(reported)
            x["competition.peer_out"] = reported.count("Out")
            ranks = [rank(h, t, pid) for h in own]
            x["role.rank_change"] = (
                ranks[-2] - ranks[-1]
                if len(ranks) > 1 and ranks[-1] and ranks[-2]
                else None
            )
            x["role.ranked_games"] = sum(a is not None for a in ranks)
            usage = [snaps[h, t, pid][0] if (h, t, pid) in snaps else None for h in own]
            earlier = mean(usage[:-1])
            x["role.snap_shift"] = (
                usage[-1] - earlier
                if earlier is not None and usage[-1] is not None
                else None
            )
            x["role.observed_games"] = sum(n is not None for n in usage)
            x["role.recent_work"] = mean([workload.get((h, t, pid)) for h in own])
            x["season.current_exposure"] = sum(
                v is not None and v > 0 and week(h, t)[0] == y
                for h, v in zip(own, usage, strict=True)
            )
            x["competition.new_to_pool"] = (
                pid not in previous_rosters[-2] if len(own) > 1 else None
            )
            for stat in (
                "targets",
                "receptions",
                "receiving_yards",
                "carries",
                "rushing_yards",
                "receiving_tds",
            ):
                x["defense.position_" + stat] = mean(
                    [
                        defense[h, opp, pos][stat]
                        for h in other
                        if (h, opp, pos) in defense
                    ]
                )
            player_rows.append(x)
    dest.mkdir()
    for name, rows in (
        ("teams", team_rows),
        ("players", player_rows),
        ("evidence", evidence),
    ):
        table = pa.table(
            {k: [r.get(k) for r in rows] for k in sorted({k for r in rows for k in r})}
        )
        pq.write_table(table, dest / (name + ".parquet"))
        print(name, len(rows))


def games_day(games, key):
    from datetime import date

    return date.fromisoformat(games[key]["gameday"])


if __name__ == "__main__":
    make(*map(Path, sys.argv[1:]))
