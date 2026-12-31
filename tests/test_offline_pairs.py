from dataclasses import replace
from datetime import date
import pytest
from tests.test_season_simulator import _snapshot
from tests.test_nfl_game_forecast import refs
from tests.test_redraft_market import market
from fantasy_football.nfl_game_forecast import (
    PlayerRole,
    configuration_digest,
    sample_game,
)
from fantasy_football.nfl_outcome_bundle import (
    ForecastIdentity,
    game_manifest,
    seal_bundle,
    LeagueScoringBinding,
    _sha,
    _canonical,
)
from fantasy_football.canonical.serialization import snapshot_to_json
from fantasy_football.evolving_state import initialize_evolving_state, IRPolicy
from fantasy_football.redraft_market import Claim, MarketKind
from fantasy_football.offline_pairs import paired_season, reopen_pair


def test_two_leagues(tmp_path):
    a = _snapshot()
    base, profile, _ = refs()
    profiles = {t: profile for t in "AB"}
    rest = {t: (1, 1, 1, 1) for t in "AB"}
    roles = tuple(
        PlayerRole(
            str(i), "AB"[i % 2], "QB", 1, (1, 0, 1, 0), evidence="synthetic only"
        )
        for i in (-101, 1, 2, 3, 4, 5)
    )
    h = configuration_digest(profiles, roles, rest, "drive-v1")
    weekly = []
    for w in (15, 16, 17):
        g = str(w)
        req = replace(
            base,
            game_id=g,
            season=a.season,
            week=w,
            earliest_week_day=date(2026, 12, w),
            configuration_sha256=h,
        )
        configs = ((g, h),)
        f = ForecastIdentity(
            a.season,
            w,
            (g,),
            req.forecast_cutoff_utc,
            req.source_sha256,
            "drive-v1",
            _sha(_canonical(configs)),
            configs,
            req.build_sha256,
            req.seed,
            *game_manifest(req, profiles, roles, rest, "drive-v1", [0]),
        )
        weekly.append(
            (seal_bundle(f, 0, 1, [sample_game(req, profiles, roles, rest, 0)]), f)
        )
    records = []
    for n, kind in enumerate((MarketKind.TRADITIONAL, MarketKind.FAAB)):
        template, state = market(kind)
        s = replace(
            a,
            league_id=100 + n,
            snapshot_id=f"league{n}",
            players=a.players
            + (replace(a.players[-1], player_id=5, acquisition_status="WAIVERS"),),
            player_weeks=a.player_weeks
            + tuple(
                replace(p, player_id=5) for p in a.player_weeks if p.player_id == 4
            ),
            rules=replace(
                a.rules,
                scoring=(
                    replace(a.rules.scoring[0], points=0.04 + n * 0.01),
                    a.rules.scoring[1],
                ),
                acquisition=replace(
                    template.rules.acquisition, waiver_order_resets=False
                ),
            ),
        )
        state = replace(
            state,
            roster=initialize_evolving_state(
                s, scoring_week=15, ir_policy=IRPolicy.PROJECTION_BASED
            ),
        )
        binding = LeagueScoringBinding(
            s.league_id,
            s.season,
            _sha(snapshot_to_json(s).encode()),
            ((1, "passing_yards"), (2, "passing_interceptions")),
            tuple((p.player_id, str(p.player_id)) for p in s.players),
            "synthetic",
        )
        with pytest.raises(ValueError, match="Exact one-path weekly series"):
            paired_season(s, state, [(b, f, binding) for b, f in weekly[:-1]], None)
        raw, digest = paired_season(
            s,
            state,
            [(b, f, binding) for b, f in weekly],
            Claim(1, 5, 20, None, 0, n * 3),
        )
        from fantasy_football.offline_pairs import retain_pair

        file = retain_pair(tmp_path, raw, digest)
        assert retain_pair(tmp_path, raw, digest) == file
        record = reopen_pair(file.read_bytes(), digest)
        records.append(record)
        with pytest.raises(ValueError, match="digest"):
            reopen_pair(raw + b" ", digest)
    assert records[0]["baseline"]["weekly"] != records[1]["baseline"]["weekly"]
    assert records[1]["changed"]["balances"][0] == [1, 7]
    assert records[1]["baseline"]["balances"][0] == [1, 10]
    assert records[0]["changed"]["weekly"] != records[0]["baseline"]["weekly"]

    for left, right in zip(records[0]["exposure"], records[1]["exposure"], strict=True):
        for field in ("bundle_sha256", "absolute_path", "scenario_sha256"):
            assert left[field] == right[field]
        for field in ("league_id", "snapshot_sha256", "scoring_binding_sha256"):
            assert left[field] != right[field]
