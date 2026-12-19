"""Read-only compatibility checks. Retained results here are synthetic receipts."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from fantasy_football.app.add_drop_compatibility import (
    CompatibilityDisposition as D,
)
from fantasy_football.app.add_drop_compatibility import (
    RetainedAddDrop,
    _validate_move,
    assess_add_drop,
)
from fantasy_football.app.background import BackgroundRunStore
from fantasy_football.app.contracts import (
    ActionSearchRequest,
    ActionSearchResult,
    CandidateSummary,
)
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    _SyntheticBatch,
)
from tests.test_settlement import _settled_bundle
from tests.test_settlement_lifecycle import _change, _shift
from tests.test_source_changes import _page_change, _publish, _roster_changes, _store
from tests.test_source_game_states import _GAME, _STARTED, _states


@pytest.fixture(autouse=True)
def _reject_analytical_execution(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Compatibility assessment must not start analytical work.")

    for entry in ("run_action_search", "run_baseline", "run_manual_scenario"):
        monkeypatch.setattr(ApplicationService, entry, forbidden)


def _request(snapshot_id, *, acquisition=5, drop=3):
    return ActionSearchRequest.model_validate(
        {
            "snapshot": {"snapshot_id": snapshot_id, "league_id": 77, "season": 2026},
            "simulation": {
                "master_seed": 7,
                "path_count": 8,
                "ir_policy": "projection_based",
                "waiver_boundary": "unresolved",
            },
            "outcome_model": {"base_stddev_points": 4.0, "projection_scale": 0.2},
            "candidate_search": {
                "requesting_team_id": 3,
                "action_families": ["acquisition"],
                "action_orderings": ["standalone_acquisition"],
                "acquisition_player_ids": [acquisition],
                "eligible_drop_player_ids": [drop],
                "acquisition_status_filter": ["free_agent"],
            },
            "evaluation_mode": "fixed",
            "sampling": {
                "confidence_level": 0.95,
                "target_paired_half_width_probability_points": 0.5,
                "initial_paths": 8,
                "refinement_batch_paths": 8,
                "maximum_paths_per_state": 8,
                "minimum_finalist_states": 1,
            },
        }
    )


def _setup(tmp_path, bundle=None):
    bundle = bundle or _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    service = ApplicationService(
        ApplicationDependencies(lifecycle.store, build_revision="synthetic-r5a")
    )
    request = _request(lifecycle.store.newest_metadata(77, 2026).snapshot_id)
    return bundle, lifecycle, service, request


def _on_receipt(lifecycle, request, receipt):
    snapshot_id = lifecycle.get(receipt).published_snapshot_id
    return request.model_copy(
        update={
            "snapshot": request.snapshot.model_copy(update={"snapshot_id": snapshot_id})
        }
    )


def _retained(tmp_path, service, request, *, precision=True, actual_drop=3):
    loaded = service._load(request.snapshot)
    prepared, failure = _validate_move(service, loaded, request, (3, 5, 3))
    assert failure is None
    _, simulation, immediate_ids = prepared
    immediate_id = min(immediate_ids)
    digest = "a" * 64
    provenance = service._provenance(
        loaded,
        _SyntheticBatch(simulation, service._model(request.outcome_model), loaded),
        request,
        digest,
    )
    run_id, candidate_id = "fixture-run", "fixture-candidate"
    candidate = CandidateSummary(
        candidate_id=candidate_id,
        completed_state_sha256="b" * 64,
        ordering="standalone_acquisition",
        transaction_authorization="transaction_authorized",
        acquisition_condition="immediate_free_agent",
        evaluated_paths=8,
        requester_championship_difference_probability_points=0.0,
        statistically_competitive=True,
        precision_reached=precision,
        caveats=(),
    )
    result = ActionSearchResult(
        provenance=provenance,
        search_run_sha256=digest,
        candidate_configuration_sha256="c" * 64,
        stop_reason="maximum_paths_reached",
        wall_clock_overrun_seconds=0.0,
        candidates=(candidate,),
        coverage={
            "generated_candidates": 1,
            "retained_candidates": 1,
            "unique_completed_states": 1,
            "returned_candidates": 1,
            "response_truncated": False,
            "candidate_coverage_complete": True,
            "evaluation_coverage_complete": True,
            "statistical_precision_complete": precision,
            "ranking_resolved": precision,
        },
    )
    action = SimpleNamespace(
        action_index=0,
        action_type="acquisition",
        team_id=3,
        counterparty_team_id=None,
        outgoing_player_ids=(),
        incoming_player_ids=(),
        acquired_player_id=5,
        dropped_player_id=actual_drop,
        source_candidate_id=immediate_id,
        conditional=False,
    )
    store = BackgroundRunStore(tmp_path / "runs.sqlite")
    store.create(
        run_id,
        "action_search",
        request.model_dump_json(),
        request.snapshot.snapshot_id,
        service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )
    assert store.transition_running(run_id)
    store.add_candidate(
        run_id,
        SimpleNamespace(
            candidate_id=candidate_id,
            completed_state_sha256=candidate.completed_state_sha256,
            ordering=candidate.ordering,
            execution_status=candidate.transaction_authorization,
            acquisition_status=candidate.acquisition_condition,
            evaluated_paths=8,
            requester_championship_difference=0.0,
            statistically_competitive=True,
            precision_reached=precision,
            execution_caveats=(),
        ),
        SimpleNamespace(
            actions=(action,),
            required_assumptions=(),
            structural_intermediate_only=False,
        ),
    )
    assert store.finish(run_id, "completed", result_json=result.model_dump_json())
    return RetainedAddDrop(store, run_id, candidate_id)


@pytest.mark.parametrize(
    ("precision", "drop", "expected"),
    [
        (True, 3, D.EXACT_REUSE_ELIGIBLE),
        (False, 3, D.INSUFFICIENT),
        (True, 4, D.INSUFFICIENT),
    ],
)
def test_exact_identity_and_retention(tmp_path, precision, drop, expected):
    _, _, service, request = _setup(tmp_path)
    assert assess_add_drop(service, request, request).exact_request_identity
    evidence = _retained(
        tmp_path, service, request, precision=precision, actual_drop=drop
    )
    before = evidence.store.result(evidence.run_id)
    result = assess_add_drop(service, request, evidence)
    assert result.disposition == expected, result
    assert result.same_source and result.exact_request_identity
    assert result.retained_source_relation == "same_source"
    assert result.retained_precision_reached is (precision if drop == 3 else None)
    assert assess_add_drop(service, request, evidence) == result
    assert evidence.store.result(evidence.run_id) == before
    evidence.store.release_lease()


def test_changed_players_configuration_paths_and_precision(tmp_path):
    base = _roster_changes(
        _settled_bundle(), {4: (3, 20, "ONTEAM"), 2: (0, None, "FREEAGENT")}
    )
    _, _, service, request = _setup(tmp_path, base)
    additions = (
        (
            _request(request.snapshot.snapshot_id, acquisition=2),
            "acquisition_player_changed",
        ),
        (_request(request.snapshot.snapshot_id, drop=4), "drop_player_changed"),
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
                    "simulation": request.simulation.model_copy(
                        update={"master_seed": 8, "first_path_index": 5}
                    )
                }
            ),
            "seed_or_path_identity_changed",
        ),
        (
            request.model_copy(
                update={
                    "sampling": request.sampling.model_copy(
                        update={"confidence_level": 0.99}
                    )
                }
            ),
            "precision_or_coverage_requirements_changed",
        ),
    )
    for candidate, reason in additions:
        result = assess_add_drop(service, candidate, request)
        assert result.disposition == D.CHANGED_INPUTS and reason in result.reasons, (
            result
        )


@pytest.mark.parametrize(
    ("changes", "expected", "reason"),
    [
        (
            {5: (4, 20, "ONTEAM")},
            D.INVALID_TRANSACTION,
            "acquisition_player_already_owned",
        ),
        ({3: (4, 20, "ONTEAM")}, D.INVALID_TRANSACTION, "drop_player_not_owned"),
        ({5: (0, None, "WAIVERS")}, D.INVALID_TRANSACTION, "add_drop_not_eligible"),
        ({4: (3, 20, "ONTEAM")}, D.CHANGED_INPUTS, "requesting_roster_changed"),
        ({4: (2, 20, "ONTEAM")}, D.CHANGED_INPUTS, "other_manager_roster_changed"),
        ({4: (4, 21, "ONTEAM")}, D.CHANGED_INPUTS, "ir_assignment_changed"),
    ],
)
def test_roster_ownership_waiver_and_ir_dependencies(
    tmp_path, changes, expected, reason
):
    base, lifecycle, service, request = _setup(tmp_path)
    receipt = _publish(lifecycle, _roster_changes(_shift(base, 2), changes))
    current = _on_receipt(lifecycle, request, receipt)
    result = assess_add_drop(service, current, request, observation_id=receipt)
    assert result.disposition == expected and reason in result.reasons, result


def test_projection_injury_and_waiver_priority_are_league_wide(tmp_path):
    base, lifecycle, service, request = _setup(tmp_path)

    def priority(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    changed = _change(_shift(base, 2), priority)

    def update(row):
        if row["id"] == 4:
            row["player"]["injuryStatus"] = "OUT"
            if row["player"]["stats"]:
                row["player"]["stats"][0]["appliedTotal"] = 22

    changed = replace(
        changed,
        current_player_pages=tuple(
            _page_change(page, update) for page in changed.current_player_pages
        ),
        future_player_pages=tuple(
            _page_change(page, update) for page in changed.future_player_pages
        ),
    )
    receipt = _publish(lifecycle, changed)
    result = assess_add_drop(
        service,
        _on_receipt(lifecycle, request, receipt),
        request,
        observation_id=receipt,
    )
    assert result.disposition is D.CHANGED_INPUTS
    assert {
        "projection_changed",
        "injury_designation_changed",
        "waiver_priority_changed",
    } <= set(result.reasons)


def test_empty_events_are_not_compatibility_and_lineage_and_partial_week_fail_closed(
    tmp_path,
):
    base, lifecycle, service, request = _setup(tmp_path)
    receipt = _publish(lifecycle, _shift(base, 2))
    current = _on_receipt(lifecycle, request, receipt)
    assert assess_add_drop(service, current, request).reasons == (
        "verified_publication_lineage_required",
    )
    assert (
        assess_add_drop(service, current, request, observation_id=9999).disposition
        is D.INSUFFICIENT
    )
    same_values = assess_add_drop(service, current, request, observation_id=receipt)
    assert same_values.disposition is D.POTENTIAL_IMPACT, same_values
    assert not same_values.same_source and not same_values.exact_request_identity
    later = _publish(lifecycle, _states(_shift(base, 4), {_GAME: _STARTED}))
    result = assess_add_drop(
        service, _on_receipt(lifecycle, current, later), current, observation_id=later
    )
    assert result.disposition is D.UNSUPPORTED


def test_revised_score_differs_even_without_a_scoring_event(tmp_path):
    base, lifecycle, service, request = _setup(tmp_path)

    def revise(raw):
        raw["schedule"][0]["home"]["totalPoints"] += 1
        raw["teams"][0]["record"]["overall"]["pointsFor"] += 1
        raw["teams"][1]["record"]["overall"]["pointsAgainst"] += 1

    receipt = _publish(lifecycle, _change(_shift(base, 2), revise))
    result = assess_add_drop(
        service,
        _on_receipt(lifecycle, request, receipt),
        request,
        observation_id=receipt,
    )
    assert result.disposition is D.CHANGED_INPUTS
    assert "schedule_scoring_or_standings_changed" in result.reasons


def test_earlier_precise_result_remains_earlier_and_cannot_be_reused(tmp_path):
    base, lifecycle, service, reference = _setup(tmp_path)
    retained = _retained(tmp_path, service, reference)
    try:
        receipt = _publish(lifecycle, _shift(base, 2))
        current = _on_receipt(lifecycle, reference, receipt)
        result = assess_add_drop(service, current, retained, observation_id=receipt)
        assert result.disposition is D.POTENTIAL_IMPACT
        assert result.retained_precision_reached is True
        assert result.retained_source_relation == "earlier_source"
        assert result.reference_snapshot_id == reference.snapshot.snapshot_id
        assert (
            retained.store.result(retained.run_id).run.snapshot_id
            == reference.snapshot.snapshot_id
        )
    finally:
        retained.store.release_lease()


def test_changed_rules_and_missing_evidence_do_not_bypass_publication_gate(
    tmp_path, monkeypatch
):
    base, lifecycle, service, reference = _setup(tmp_path)
    changed = _change(
        _shift(base, 2),
        lambda raw: raw["settings"]["acquisitionSettings"].update(waiverHours=48),
    )
    receipt = _publish(lifecycle, changed)
    current = _on_receipt(lifecycle, reference, receipt)
    result = assess_add_drop(service, current, reference, observation_id=receipt)
    assert result.disposition is D.INSUFFICIENT
    assert "league_rules_differ" in result.reasons

    load = lifecycle.store.load

    def incomplete(snapshot_id):
        if snapshot_id == current.snapshot.snapshot_id:
            from fantasy_football.snapshot_store import SnapshotIntegrityError

            raise SnapshotIntegrityError("fixture source checksum missing")
        return load(snapshot_id)

    monkeypatch.setattr(lifecycle.store, "load", incomplete)
    result = assess_add_drop(service, current, reference, observation_id=receipt)
    assert result.reasons == ("snapshot_identity_or_evidence_unverified",)


def test_apparently_unrelated_percent_owned_is_consumed_by_manager_policy(tmp_path):
    base, lifecycle, service, reference = _setup(tmp_path)
    shifted = _shift(base, 2)

    def ownership(row):
        if row["id"] == 4:
            row["player"]["ownership"] = {"percentOwned": 75.0}

    changed = replace(
        shifted,
        current_player_pages=tuple(
            _page_change(page, ownership) for page in shifted.current_player_pages
        ),
        future_player_pages=tuple(
            _page_change(page, ownership) for page in shifted.future_player_pages
        ),
    )
    receipt = _publish(lifecycle, changed)
    result = assess_add_drop(
        service,
        _on_receipt(lifecycle, reference, receipt),
        reference,
        observation_id=receipt,
    )
    assert result.disposition is D.CHANGED_INPUTS
    assert result.reasons == ("automatic_manager_percent_owned_changed",)
