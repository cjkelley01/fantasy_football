"""Read-only R5B checks using saved-shape source fixtures and synthetic receipts."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from fantasy_football.app.add_drop_compatibility import CompatibilityDisposition as D
from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.contracts import ManualScenarioRequest, ManualScenarioResult
from fantasy_football.app.retained_transaction_freshness import (
    assess_retained_transaction,
)
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    _SyntheticBatch,
)
from fantasy_football.app.timed_trade_compatibility import (
    _preflight,
    _timed_trade,
    assess_timed_trade,
)
from fantasy_football.monte_carlo import (
    monte_carlo_run_identity,
    simulation_configuration_fingerprint,
)
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from fantasy_football.scenario_evaluator import effective_trade_scenario_digest
from fantasy_football.settlement import SettlementCycle
from tests.test_current_week import _bundle
from tests.test_settlement import _candidate
from tests.test_settlement_lifecycle import _change, _shift
from tests.test_source_changes import _page_change, _publish, _store
from tests.test_source_game_states import _source_with_payload

CYCLE = SettlementCycle(77, 2026, 2)


@pytest.fixture(autouse=True)
def _reject_execution(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Trade compatibility attempted analytical execution.")

    for entry in ("run_manual_scenario", "run_action_search", "run_baseline"):
        monkeypatch.setattr(ApplicationService, entry, forbidden)


def _live_bundle():
    bundle = _bundle()
    for reading in (bundle.league_initial, bundle.league_reconciliation):
        reading.payload["settings"]["tradeSettings"]["deadlineDate"] = 1798000000000
        reading.payload["settings"]["scheduleSettings"]["consolationLadderDisabled"] = (
            True
        )
    return replace(
        bundle,
        nfl_scoreboard=_candidate().nfl_scoreboard,
        pro_schedule=_source_with_payload(
            bundle.pro_schedule, bundle.pro_schedule.payload
        ),
        league_initial=_source_with_payload(
            bundle.league_initial, bundle.league_initial.payload
        ),
        league_reconciliation=_source_with_payload(
            bundle.league_reconciliation, bundle.league_reconciliation.payload
        ),
        current_player_pages=tuple(
            _page_change(page, lambda row: None) for page in bundle.current_player_pages
        ),
        future_player_pages=tuple(
            _page_change(page, lambda row: None) for page in bundle.future_player_pages
        ),
    )


def _request(snapshot_id, *, week=3, players=((2, 2, 4), (4, 4, 2))):
    moves = [
        {"player_id": player, "from_team_id": owner, "to_team_id": recipient}
        for player, owner, recipient in players
    ]
    return ManualScenarioRequest.model_validate(
        {
            "snapshot": {"snapshot_id": snapshot_id, "league_id": 77, "season": 2026},
            "simulation": {
                "master_seed": 7,
                "path_count": 8,
                "ir_policy": "projection_based",
                "waiver_boundary": "unresolved",
            },
            "precision": {
                "family_confidence_level": 0.95,
                "target_half_width_probability": 0.5,
                "minimum_paths": 8,
                "maximum_paths": 8,
                "evaluation_interval_paths": 8,
            },
            "outcome_model": {"base_stddev_points": 4.0, "projection_scale": 0.2},
            "scenario": {
                "scenario_id": "explicit-trade",
                "changes": moves,
                "effective_trades": [{"selected_week": week, "transfers": moves}],
            },
        }
    )


def _setup(tmp_path):
    bundle = _live_bundle()
    lifecycle = _store(tmp_path, bundle)
    service = ApplicationService(
        ApplicationDependencies(lifecycle.store, build_revision="synthetic-r5b")
    )
    reference = _request(lifecycle.store.newest_metadata(77, 2026).snapshot_id)
    return bundle, lifecycle, service, reference


def _next(lifecycle, request, bundle):
    receipt = _publish(lifecycle, bundle, CYCLE)
    snapshot_id = lifecycle.get(receipt).published_snapshot_id
    return receipt, request.model_copy(
        update={
            "snapshot": request.snapshot.model_copy(update={"snapshot_id": snapshot_id})
        }
    )


def test_valid_exact_trade_and_request_changes(tmp_path):
    _, _, service, request = _setup(tmp_path)
    exact = assess_timed_trade(service, request, request)
    assert exact.same_source and exact.exact_request_identity
    assert exact.reasons == ("exact_request_matches_no_retained_result",)
    changed = _request(request.snapshot.snapshot_id, players=((2, 2, 3), (3, 3, 2)))
    assert (
        "trade_participants_changed"
        in assess_timed_trade(service, changed, request).reasons
    )
    altered_leg = _request(request.snapshot.snapshot_id, players=((2, 2, 4),))
    assert (
        "trade_legs_changed"
        in assess_timed_trade(service, altered_leg, request).reasons
    )
    movable = ((-101, 1, 4), (4, 4, 1))
    before = _request(request.snapshot.snapshot_id, players=movable, week=2)
    after = _request(request.snapshot.snapshot_id, players=movable, week=3)
    assert (
        "trade_effective_week_changed"
        in assess_timed_trade(service, after, before).reasons
    )

    for current, reason in (
        (
            request.model_copy(
                update={
                    "simulation": request.simulation.model_copy(
                        update={"master_seed": 8, "first_path_index": 3}
                    )
                }
            ),
            "seed_or_path_identity_changed",
        ),
        (
            request.model_copy(
                update={
                    "outcome_model": request.outcome_model.model_copy(
                        update={"projection_scale": 0.3}
                    )
                }
            ),
            "analytical_configuration_changed",
        ),
        (
            request.model_copy(
                update={
                    "precision": request.precision.model_copy(
                        update={"family_confidence_level": 0.99}
                    )
                }
            ),
            "precision_or_coverage_requirements_changed",
        ),
    ):
        assessed = assess_timed_trade(service, current, request)
        assert assessed.disposition is D.CHANGED_INPUTS and reason in assessed.reasons


def test_trade_legality_and_unsupported_scope(tmp_path):
    _, _, service, reference = _setup(tmp_path)
    for request, disposition, reason in (
        (
            _request(reference.snapshot.snapshot_id, week=None),
            D.UNSUPPORTED,
            "single_explicit_two_team_timed_trade_required",
        ),
        (
            _request(reference.snapshot.snapshot_id, week=2),
            D.INVALID_TRANSACTION,
            "trade_week_no_longer_eligible",
        ),
        (
            _request(reference.snapshot.snapshot_id, players=((2, 3, 4), (4, 4, 3))),
            D.INVALID_TRANSACTION,
            "trade_ownership_or_legs_invalid",
        ),
    ):
        result = assess_timed_trade(service, request, reference)
        assert (result.disposition, result.reasons) == (disposition, (reason,))
    duplicate_intent = reference.scenario.model_copy(update={"changes": ()})
    invalid = assess_timed_trade(
        service, reference.model_copy(update={"scenario": duplicate_intent}), reference
    )
    assert invalid.reasons == ("trade_roster_or_explicit_intent_invalid",)


def test_source_dependencies_and_no_cross_snapshot_reuse(tmp_path):
    base, lifecycle, service, reference = _setup(tmp_path)
    receipt, current = _next(lifecycle, reference, _shift(base, 2))
    assert (
        assess_timed_trade(
            service, current, reference, observation_id=receipt
        ).disposition
        is D.POTENTIAL_IMPACT
    )
    assert assess_timed_trade(service, current, reference).reasons == (
        "verified_publication_lineage_required",
    )

    def update(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1
        roster = raw["teams"][0]["roster"]["entries"]
        roster[0]["lineupSlotId"] = 20
        raw["schedule"][2]["home"]["rosterForCurrentScoringPeriod"]["entries"] = (
            deepcopy(roster)
        )

    def player(row):
        if row["id"] == -101:
            row["player"]["ownership"] = {"percentOwned": 72.0}
            row["player"]["injuryStatus"] = "OUT"
            for stat in row["player"]["stats"]:
                if stat["statSourceId"] == 1:
                    stat["appliedTotal"] = 6.0

    changed = _change(_shift(base, 4), update)
    changed = replace(
        changed,
        current_player_pages=tuple(
            _page_change(page, player) for page in changed.current_player_pages
        ),
        future_player_pages=tuple(
            _page_change(page, player) for page in changed.future_player_pages
        ),
    )
    receipt, later = _next(lifecycle, current, changed)
    comparison = assess_timed_trade(service, later, current, observation_id=receipt)
    assert comparison.disposition is D.CHANGED_INPUTS, comparison
    assert {
        "projection_changed",
        "injury_designation_changed",
        "waiver_priority_changed",
        "other_manager_roster_changed",
        "automatic_manager_percent_owned_changed",
    } <= set(comparison.reasons)


@pytest.mark.parametrize(
    ("mutation", "reason", "disposition"),
    [
        (
            lambda raw: raw["settings"]["tradeSettings"].update(
                deadlineDate=1780000000000
            ),
            "trade_disabled_or_deadline_passed",
            D.INVALID_TRANSACTION,
        ),
        (
            lambda raw: raw["teams"][1]["roster"]["entries"][0][
                "playerPoolEntry"
            ].update(tradeLocked=True),
            "trade_player_eligibility_unverified",
            D.INSUFFICIENT,
        ),
        (
            lambda raw: raw["schedule"][2]["home"]["pointsByScoringPeriod"].update(
                {"2": 500}
            ),
            "current_week_evidence_unresolved",
            D.UNSUPPORTED,
        ),
    ],
)
def test_rules_locks_and_scoring_authority(tmp_path, mutation, reason, disposition):
    base, lifecycle, service, reference = _setup(tmp_path)
    receipt, current = _next(lifecycle, reference, _change(_shift(base, 2), mutation))
    report = assess_timed_trade(service, current, reference, observation_id=receipt)
    assert (report.disposition, report.reasons) == (disposition, (reason,))


@pytest.mark.parametrize("wrong_identity", [False, True])
def test_retained_exact_trade_separates_identity_coverage_and_precision(
    tmp_path, wrong_identity
):
    _, lifecycle, service, request = _setup(tmp_path)
    loaded = service._load(request.snapshot)
    prepared, failure = _preflight(service, loaded, request, _timed_trade(request)[0])
    assert not failure
    _, baseline, hypothetical, precision = prepared
    model = service._model(request.outcome_model)
    synthetic = {
        "baseline_probability": 0.5,
        "scenario_probability": 0.5,
        "difference_probability_points": 0.0,
        "improved_paths": 0,
        "worsened_paths": 0,
        "unchanged_paths": 8,
        "interval_lower_probability_points": -20.0,
        "interval_upper_probability_points": 20.0,
    }
    teams = [
        {
            "team_id": team.team_id,
            "championship": synthetic,
            "playoff_qualification": synthetic,
            "final_placements": [(place, synthetic) for place in range(1, 5)],
        }
        for team in loaded.snapshot.teams
    ]
    result = ManualScenarioResult(
        provenance=service._provenance(
            loaded, _SyntheticBatch(hypothetical, model, loaded), request, "fixture"
        ),
        scenario_id=request.scenario.scenario_id,
        scenario_sha256=(
            "invalid"
            if wrong_identity
            else effective_trade_scenario_digest(
                loaded.snapshot, hypothetical.effective_trades
            )
        ),
        precision_config_sha256=precision_configuration_fingerprint(precision),
        baseline_simulation_config_sha256=simulation_configuration_fingerprint(
            loaded.snapshot, baseline, model
        ),
        hypothetical_simulation_config_sha256=simulation_configuration_fingerprint(
            loaded.snapshot, hypothetical, model
        ),
        baseline_engine_run_identity_sha256=monte_carlo_run_identity(
            loaded.snapshot, baseline, model
        ),
        hypothetical_engine_run_identity_sha256=monte_carlo_run_identity(
            loaded.snapshot, hypothetical, model
        ),
        matched_path_count=8,
        affected_team_ids=(2, 4),
        forced_drop_player_ids=(),
        automatic_addition_player_ids=(),
        teams=tuple(teams),
        lineup_explanations=(),
        assumptions=(),
    )
    store = BackgroundRunStore(tmp_path / "runs.sqlite")
    store.create(
        "trade",
        "manual_scenario",
        request.model_dump_json(),
        request.snapshot.snapshot_id,
        service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )
    assert store.transition_running("trade")
    assert store.finish("trade", "completed", result_json=result.model_dump_json())
    before = store.result("trade")
    assessment = assess_timed_trade(service, request, "trade", retained_store=store)
    assert assessment.exact_request_identity and assessment.same_source
    assert assessment.disposition is D.INSUFFICIENT
    assert assessment.reasons == (
        (
            "retained_trade_identity_mismatch"
            if wrong_identity
            else "retained_trade_achieved_precision_unverified"
        ),
    )
    assert assessment.retained_coverage_complete is (None if wrong_identity else True)
    assert assessment.retained_precision_reached is None
    assert assessment.retained_identity_verified is not wrong_identity
    assert (
        store.result("trade") == before and len(lifecycle.store.list_snapshots()) == 1
    )
    coordinator = BackgroundRunCoordinator(service, store)
    try:
        freshness = assess_retained_transaction(coordinator, "trade", None)
        assert freshness.freshness == "current"
        assert freshness.original_assessment == assessment
        assert freshness.latest_assessment == assessment
        assert freshness.original_assessment.retained_precision_reached is None
        assert freshness.original_assessment.retained_coverage_complete is (None if wrong_identity else True)
    finally:
        coordinator.close()


def test_capacity_revision_can_revoke_a_previously_legal_trade(tmp_path):
    base, lifecycle, service, reference = _setup(tmp_path)
    reference = _request(reference.snapshot.snapshot_id, players=((2, 2, 4),))
    assert assess_timed_trade(service, reference, reference).reasons == (
        "exact_request_matches_no_retained_result",
    )
    move = _change(
        _shift(base, 2),
        lambda raw: raw["settings"]["rosterSettings"]["lineupSlotCounts"].update(
            {"20": 0}
        ),
    )
    receipt, current = _next(lifecycle, reference, move)
    assessment = assess_timed_trade(service, current, reference, observation_id=receipt)
    assert (assessment.disposition, assessment.reasons) == (
        D.INVALID_TRANSACTION,
        ("trade_roster_or_explicit_intent_invalid",),
    )


def test_coherent_score_revision_is_a_dependency_without_a_transaction_claim(tmp_path):
    base, lifecycle, service, reference = _setup(tmp_path)

    def revise(raw):
        raw["schedule"][0]["home"]["totalPoints"] += 1
        raw["teams"][0]["record"]["overall"]["pointsFor"] += 1
        raw["teams"][1]["record"]["overall"]["pointsAgainst"] += 1

    receipt, current = _next(lifecycle, reference, _change(_shift(base, 2), revise))
    assessment = assess_timed_trade(service, current, reference, observation_id=receipt)
    assert assessment.disposition is D.CHANGED_INPUTS
    assert "schedule_scoring_or_standings_changed" in assessment.reasons
