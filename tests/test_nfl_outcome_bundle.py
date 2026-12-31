import json
from dataclasses import replace
from hashlib import sha256

import pytest

from fantasy_football.canonical.model import ScoringRule
from fantasy_football.canonical.serialization import snapshot_to_json
from fantasy_football.nfl_game_forecast import STATS
from fantasy_football.nfl_outcome_bundle import (
    ForecastIdentity,
    LeagueScoringBinding,
    require_paired,
    score_bundle,
    seal_bundle,
)
from tests.canonical_fixtures import canonical_snapshot


def fixture():
    a = canonical_snapshot()
    configs = (("game", "a" * 64),)
    config = sha256(
        json.dumps(configs, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    identity = ForecastIdentity(
        a.season,
        15,
        ("game",),
        "2026-10-16T00:00:00+00:00",
        "b" * 64,
        "drive-v1",
        config,
        configs,
        "c" * 64,
        9,
        tuple(("game", str(p.player_id), "A") for p in a.players),
        (("game", "A", "B"),),
        tuple(("game", i, str(i) * 64) for i in (7, 8)),
    )
    paths = []
    for i in (7, 8):
        players = {
            str(p.player_id): {
                "team": "A",
                "participated": True,
                "stats": {
                    **dict.fromkeys(STATS, 0),
                    "passing_yards": 10 + i,
                    "receiving_yards": 10 + i,
                    "passing_interceptions": 1,
                    "attempts": 2,
                    "targets": 2,
                    "completions": 1,
                    "receptions": 1,
                },
            }
            for p in a.players
        }
        totals = {
            k: sum(p["stats"][k] for p in players.values())
            for k in next(iter(players.values()))["stats"]
        }
        totals["plays"] = totals["attempts"]
        zero = dict.fromkeys(totals, 0)
        paths.append(
            {
                "model": "drive-v1",
                "forecast_identity": {
                    "season": a.season,
                    "week": 15,
                    "game_id": "game",
                    "cutoff_utc": identity.cutoff_utc,
                    "source_sha256": identity.source_sha256,
                    "model_id": identity.model_id,
                    "configuration_sha256": "a" * 64,
                    "build_sha256": identity.build_sha256,
                    "seed": identity.seed,
                },
                "game_id": "game",
                "path_index": i,
                "remaining_seconds": 0,
                "scenario_sha256": str(i) * 64,
                "teams": {"A": totals, "B": zero},
                "players": players,
                "remainder": {"A": dict(zero, plays=totals["plays"]), "B": zero},
            }
        )

    def binding(s):
        return LeagueScoringBinding(
            s.league_id,
            s.season,
            sha256(snapshot_to_json(s).encode()).hexdigest(),
            ((1, "passing_yards"), (2, "passing_interceptions")),
            tuple((p.player_id, str(p.player_id)) for p in s.players),
            "synthetic independently mapped scoring",
        )

    return a, identity, paths, binding


def test_same_nfl_paths_across_leagues_different_scores_and_exact_paired_replay():
    a, identity, paths, binding = fixture()
    bundle = seal_bundle(identity, 7, 2, paths)
    assert seal_bundle(identity, 7, 2, reversed(paths)) == bundle
    b = replace(
        a,
        league_id=78,
        snapshot_id="separate",
        rules=replace(a.rules, scoring=(ScoringRule(1, 0.1), ScoringRule(2, -1))),
    )
    left = score_bundle(bundle, identity, a, binding(a))
    right = score_bundle(bundle, identity, b, binding(b))
    assert left[0].scores[0].points != right[0].scores[0].points
    assert left[0].scenario_sha256 == right[0].scenario_sha256
    assert require_paired(left, score_bundle(bundle, identity, a, binding(a)))[0] == (
        left[0],
        left[0],
    )
    with pytest.raises(ValueError, match="Incompatible paired"):
        require_paired(left, right)
    with pytest.raises(ValueError, match="League scoring identity mismatch"):
        score_bundle(bundle, identity, b, binding(a))
    with pytest.raises(ValueError, match="Forecast identity mismatch"):
        score_bundle(bundle, replace(identity, seed=10), a, binding(a))


def test_reject_duplicate_missing_and_identity_mismatch():
    _, identity, paths, _ = fixture()
    with pytest.raises(ValueError, match="Duplicate"):
        seal_bundle(identity, 7, 2, [paths[0], paths[0]])
    with pytest.raises(ValueError, match="Incomplete"):
        seal_bundle(identity, 7, 2, paths[:1])
    with pytest.raises(ValueError, match="budget"):
        seal_bundle(identity, 0, 129, [])
    bad = {
        **paths[0],
        "forecast_identity": {**paths[0]["forecast_identity"], "seed": 10},
    }
    with pytest.raises(ValueError, match="identity mismatch"):
        seal_bundle(identity, 7, 2, [bad, paths[1]])


def test_private_bundle_round_trip_rejects_changed_bytes():
    from fantasy_football.nfl_outcome_bundle import encode_bundle, reopen_bundle

    _, identity, paths, _ = fixture()
    bundle = seal_bundle(identity, 7, 2, paths)
    raw = encode_bundle(bundle)
    assert reopen_bundle(raw, bundle.bundle_sha256) == bundle
    with pytest.raises(ValueError, match="identity mismatch"):
        reopen_bundle(raw + b" ", bundle.bundle_sha256)
    with pytest.raises(ValueError, match="identity mismatch"):
        reopen_bundle(raw, "f" * 64)


def test_scenario_schema_and_support():
    a, f, paths, binding = fixture()
    with pytest.raises(ValueError, match="scenario"):
        seal_bundle(f, 7, 2, [dict(paths[0], scenario_sha256="f" * 64), paths[1]])
    with pytest.raises(ValueError, match="mapping"):
        score_bundle(
            seal_bundle(f, 7, 2, paths),
            f,
            a,
            replace(
                binding(a), stat_mapping=((1, "points"), (2, "receiving_fumbles_lost"))
            ),
        )
    paths[0]["teams"]["A"].pop("targets")
    with pytest.raises(ValueError, match="statistical"):
        seal_bundle(f, 7, 2, paths)


def test_exact_complete_scenario_and_player_accounting():
    _, f, paths, _ = fixture()
    with pytest.raises(ValueError, match="regulation game schema"):
        seal_bundle(f, 7, 2, [dict(paths[0], remaining_seconds=4), paths[1]])
    with pytest.raises(ValueError, match="forecast identity"):
        replace(f, scenarios=(("game", 7, "a" * 64), ("game", 8, "a" * 64)))
    # Team conservation can hold despite impossible attribution to players.
    left, right, *_ = paths[0]["players"].values()
    left["stats"]["receptions"] += 1
    right["stats"]["receptions"] -= 1
    with pytest.raises(ValueError, match="contradictory statistical"):
        seal_bundle(f, 7, 2, paths)


@pytest.mark.parametrize("td,extra", [(0, 1), (1, 0), (1, 1)])
def test_try_accounting_even_when_every_total_reconciles(td, extra):
    _, identity, paths, _ = fixture()
    path = paths[0]
    for row in (path["teams"]["A"], path["remainder"]["A"]):
        row.update(
            passing_tds=td,
            receiving_tds=td,
            extra_points_made=extra,
            points=6 * td + extra,
        )
        if td:
            row.update(
                attempts=row["attempts"] + 1,
                targets=row["targets"] + 1,
                completions=row["completions"] + 1,
                receptions=row["receptions"] + 1,
                plays=row["plays"] + 1,
            )
    if td == extra:
        seal_bundle(identity, 7, 2, paths)
    else:
        with pytest.raises(ValueError, match="extra points.*team A"):
            seal_bundle(identity, 7, 2, paths)
