"""Audit evidence behind the fixed participation cohort, without relabeling."""

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from nfl_direct import YEARS, inputs, player_targets
from nfl_panel import records, team


def audit(panel, manifest, dest):
    tables, _, turnovers, roster = inputs(panel, manifest)
    assets = json.loads(manifest.read_text())["assets"]
    players = assets["players.csv.gz"]
    if (
        hashlib.sha256(Path(players["path"]).read_bytes()).hexdigest()
        != players["sha256"]
    ):
        raise ValueError("Player crosswalk mismatch")
    bridge = defaultdict(set)
    for r in records(assets, "players"):
        if r["pfr_id"] and r["gsis_id"]:
            bridge[r["pfr_id"]].add(r["gsis_id"])
    prior = {}
    statuses = {}
    for y in YEARS:
        for r in records(assets, "roster_weekly", y):
            k = (y, int(r["week"]), team(r["team"]), r["gsis_id"])
            prior[k] = r["pfr_id"] if k not in prior else None
            statuses[k] = r["status"] if k not in statuses else "ambiguous"
    # The panel audit contains quarantined game/team pairs only.
    log = json.loads((panel / "audit.json").read_text())
    quarantined = {tuple(pair) for y in YEARS for pair in log[f"quarantined_{y}"]}
    counts = Counter()
    for key, p in tables["player_features"].items():
        g, t, pid = key
        game = tables["team_features"][g, t, None]
        y = game["season"]
        status_key = (y, game["week"], t, pid)
        label = tables["player_labels"][key]
        known = "participates" in player_targets(
            label, roster.get(status_key), turnovers.get(key)
        )
        last = tables["team_features"][p["prior_game"], t, None]
        pfr = prior[last["season"], last["week"], t, pid]
        snap = (
            "observed"
            if label["offense_snaps"] is not None
            else "no_record"
            if pfr and bridge[pfr] == {pid}
            else "unresolved_id"
        )
        participation = (
            "quarantined"
            if (g, t) in quarantined
            else "observed"
            if label["attributed"] is not None
            else "no_evidence"
        )
        counts[
            y,
            p["position"],
            statuses.get(status_key, "absent"),
            snap,
            participation,
            label["state"],
            known,
        ] += 1
    with dest.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "season",
                "position",
                "weekly_status",
                "snaps",
                "participation",
                "state",
                "known",
                "n",
            ]
        )
        writer.writerows([*k, n] for k, n in sorted(counts.items()))


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
