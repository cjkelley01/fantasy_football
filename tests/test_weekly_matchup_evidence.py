from copy import deepcopy
from dataclasses import replace
from datetime import timedelta, timezone

import pytest

from fantasy_football.app.contracts import SnapshotSelector
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from fantasy_football.app.weekly_matchup_evidence import (
    assess_weekly_matchup,
    compare_fixed_lineup_scenario,
)
from fantasy_football.monte_carlo import MonteCarloError
from fantasy_football.season_simulator import (
    DeterministicScoreScenario,
    SeasonSimulationError,
)
from fantasy_football.snapshot_store import SnapshotStore
from fantasy_football.weekly_engine import MatchupOutcome, RealizedPlayerScore
from tests.test_current_week import _bundle, _publish
from tests.test_weekly_lineup import _pregame_bundle


@pytest.mark.parametrize(
    "case,reason",
    [
        ("eligible", None),
        ("partial", "weekly_lineup_unavailable"),
        ("wrong-period", "weekly_matchup_period_unsupported"),
        ("wrong-pairing", "weekly_matchup_pairing_unverified"),
        ("unsupported-tie", "weekly_matchup_tie_rule_unsupported"),
        ("kickoff-cutoff", "weekly_matchup_pregame_cutoff_passed"),
        ("ambiguous-lineup", "weekly_matchup_lineup_identity_unverified"),
        ("duplicate-id", "weekly_matchup_pairing_unverified"),
        ("conflicting-team", "weekly_matchup_pairing_unverified"),
    ],
)
def test_proposed_probability_evidence_is_read_only(
    tmp_path, monkeypatch, case, reason
):
    bundle = _bundle() if case == "partial" else _pregame_bundle()
    if case == "unsupported-tie":
        bundle.league_initial.payload["settings"]["scoringSettings"][
            "matchupTieRule"
        ] = "HOME"
        bundle.league_reconciliation.payload.update(
            deepcopy(bundle.league_initial.payload)
        )
    snapshot, _ = _publish(tmp_path, bundle)
    store = SnapshotStore(tmp_path / "snapshots.sqlite3")
    service = ApplicationService(ApplicationDependencies(store))
    pairing = next(
        row
        for row in snapshot.fantasy_matchups
        if row.matchup_period_id == 2 and {row.home_team_id, row.away_team_id} == {3, 4}
    )
    if case == "ambiguous-lineup":
        original = service._weekly_lineup_from_loaded

        def conflicting_lineup(*args):
            return original(*args).model_copy(update={"matchup_period_id": 99})

        monkeypatch.setattr(service, "_weekly_lineup_from_loaded", conflicting_lineup)
    if case in {"duplicate-id", "conflicting-team"}:
        loaded = service._load(SnapshotSelector(snapshot_id=snapshot.snapshot_id))
        other_pairing = next(
            row
            for row in snapshot.fantasy_matchups
            if row.matchup_period_id == 2 and row != pairing
        )
        extra = (
            replace(other_pairing, home_team_id=pairing.home_team_id)
            if case == "conflicting-team"
            else other_pairing
        )
        # Inject malformed canonical input without weakening the store validator.
        malformed = replace(
            snapshot, fantasy_matchups=(*snapshot.fantasy_matchups, extra)
        )
        monkeypatch.setattr(
            service, "_load", lambda _selector: replace(loaded, snapshot=malformed)
        )
    originals = store.list_snapshots()
    cutoff = (
        snapshot.retrieval_finished_at_utc + timedelta(days=100)
        if case == "kickoff-cutoff"
        else snapshot.retrieval_finished_at_utc
    )
    args = {
        "matchup_period_id": 1 if case == "wrong-period" else 2,
        "matchup_id": -1 if case == "wrong-pairing" else pairing.matchup_id,
        "as_of_utc": cutoff,
    }
    selector = SnapshotSelector(snapshot_id=snapshot.snapshot_id)
    if reason is not None:
        with pytest.raises(ApplicationServiceError) as exc:
            assess_weekly_matchup(service, selector, **args)
        assert exc.value.code == reason
    else:
        evidence = assess_weekly_matchup(service, selector, **args)
        assert evidence.snapshot_id == snapshot.snapshot_id
        assert (
            evidence.canonical_sha256
            == store.verify(snapshot.snapshot_id).canonical_sha256
        )
        assert evidence.scoring_week == 2
        assert evidence.matchup_period_id == 2
        assert {
            evidence.home_starters[0].player_id,
            evidence.away_starters[0].player_id,
        } == {3, 4}
        assert evidence.first_starter_kickoff_utc > cutoff
        assert evidence.as_of_utc == cutoff
        assert (
            assess_weekly_matchup(
                service,
                selector,
                **{
                    **args,
                    "as_of_utc": cutoff.astimezone(timezone(timedelta(hours=-5))),
                },
            )
            == evidence
        )
        later = assess_weekly_matchup(
            service,
            selector,
            **{
                **args,
                "as_of_utc": cutoff + timedelta(seconds=1),
            },
        )
        assert later != evidence
        assert later == replace(evidence, as_of_utc=cutoff + timedelta(seconds=1))
        with pytest.raises(ApplicationServiceError) as exc:
            assess_weekly_matchup(
                service,
                selector,
                **{
                    **args,
                    "as_of_utc": evidence.first_starter_kickoff_utc,
                },
            )
        assert exc.value.code == "weekly_matchup_pregame_cutoff_passed"
    assert store.list_snapshots() == originals


@pytest.mark.parametrize(
    "home,away,outcome",
    [
        (2.0, -1.0, MatchupOutcome.HOME_WIN),
        (0.0, 1.0, MatchupOutcome.AWAY_WIN),
        (-1.0, -1.0, MatchupOutcome.TIE),
    ],
)
def test_fixed_lineup_scenario_uses_authoritative_score_and_tie(
    tmp_path, home, away, outcome
):
    snapshot, _ = _publish(tmp_path, _pregame_bundle())
    service = ApplicationService(
        ApplicationDependencies(SnapshotStore(tmp_path / "snapshots.sqlite3"))
    )
    pairing = next(
        row
        for row in snapshot.fantasy_matchups
        if row.matchup_period_id == 2 and {row.home_team_id, row.away_team_id} == {3, 4}
    )
    points = {pairing.home_team_id: home, pairing.away_team_id: away}
    scenario = DeterministicScoreScenario(
        "synthetic-fixed-lineup",
        tuple(
            RealizedPlayerScore(
                row.player_id, snapshot.season, 2, points.get(row.player_id, 0.0)
            )
            for row in snapshot.players
        ),
    )
    selector = SnapshotSelector(snapshot_id=snapshot.snapshot_id)
    context = {
        "matchup_period_id": 2,
        "matchup_id": pairing.matchup_id,
        "as_of_utc": snapshot.retrieval_finished_at_utc,
    }
    result = compare_fixed_lineup_scenario(
        service, selector, scenario=scenario, **context
    )
    assert result.matchup.as_of_utc == snapshot.retrieval_finished_at_utc
    assert (result.home_points, result.away_points, result.outcome) == (
        home,
        away,
        outcome,
    )
    assert result == compare_fixed_lineup_scenario(
        service, selector, scenario=scenario, **context
    )
    malformed = replace(scenario, scores=scenario.scores + (scenario.scores[0],))
    with pytest.raises(SeasonSimulationError, match="duplicate realized score"):
        compare_fixed_lineup_scenario(service, selector, scenario=malformed, **context)
    incomplete = replace(
        scenario, scores=tuple(row for row in scenario.scores if row.player_id != 3)
    )
    with pytest.raises(MonteCarloError, match="lack generated current-week draws"):
        compare_fixed_lineup_scenario(service, selector, scenario=incomplete, **context)
