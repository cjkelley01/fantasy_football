"""Offline identical-path market counterfactuals, one absolute path per week."""

from dataclasses import asdict
import json
from fantasy_football.nfl_outcome_bundle import _canonical, _sha, score_bundle
from fantasy_football.redraft_market import market_season, resolve_market
from fantasy_football.season_simulator import DeterministicScoreScenario


def paired_season(snapshot, state, weekly, proposal):
    weeks = tuple(
        range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1)
    )
    if (
        tuple(f.week for b, f, m in weekly) != weeks
        or len({b.first_path for b, f, m in weekly}) != 1
        or any(b.path_count != 1 for b, f, m in weekly)
    ):
        raise ValueError("Exact one-path weekly series required")
    paths = [score_bundle(b, f, snapshot, m)[0] for b, f, m in weekly]
    exposure = [{k: v for k, v in asdict(p).items() if k != "scores"} for p in paths]
    scenario = DeterministicScoreScenario(
        _sha(_canonical(exposure)), tuple(s for p in paths for s in p.scores)
    )
    result = resolve_market(snapshot, state, (proposal,), (proposal.player_id,))
    if result.decisions[0].disposition != "acquired":
        raise ValueError(f"Proposal did not clear: {result.decisions}")

    def run(initial):
        rows = market_season(
            snapshot, initial, tuple((w, (), {}) for w in weeks), scenario
        )
        post = rows[-1][3]
        if not post or len(post.placements) != len(snapshot.teams):
            raise ValueError("Incomplete paired placements")
        return dict(
            balances=initial.balances,
            placements=[asdict(p) for p in post.placements],
            weekly=[
                [
                    (
                        f.team_id,
                        f.realized_points,
                        [a.player_id for a in f.lineup.assignments],
                    )
                    for f in frozen
                ]
                for _, frozen, _, _, _ in rows
            ],
        )

    raw = _canonical(
        dict(
            version="offline-pair-v1",
            exposure=exposure,
            proposal=asdict(proposal),
            policy=asdict(state.policy),
            initial_sha256=_sha(_canonical(asdict(state))),
            baseline=run(state),
            changed=run(result.state),
        )
    )
    return raw, _sha(raw)


def reopen_pair(raw, expected_digest):
    if _sha(raw) != expected_digest:
        raise ValueError("Paired evidence digest mismatch")
    result = json.loads(raw)
    if result["version"] != "offline-pair-v1" or _canonical(result) != raw:
        raise ValueError("Invalid paired artifact")
    return result


def retain_pair(private_root, raw, digest):
    """Publish complete bytes without replacing an existing league result."""
    from pathlib import Path
    from tempfile import NamedTemporaryFile

    result = reopen_pair(raw, digest)
    league = result["exposure"][0]["league_id"]
    if type(league) is not int or any(
        p["league_id"] != league for p in result["exposure"]
    ):
        raise ValueError("Mixed league result")
    root = Path(private_root).resolve(strict=True)
    folder = root / str(league)
    folder.mkdir(exist_ok=True)
    if folder.resolve() != folder:
        raise ValueError("Redirected league directory")
    target = folder / (digest + ".json")
    with NamedTemporaryFile(dir=folder, delete=False) as tmp:
        tmp.write(raw)
    staging = Path(tmp.name)
    try:
        try:
            target.hardlink_to(staging)
        except FileExistsError:
            if target.is_symlink() or target.read_bytes() != raw:
                raise ValueError("Conflicting retained result")
        return target
    finally:
        staging.unlink()
