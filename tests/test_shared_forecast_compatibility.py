"""Synthetic publication and retained-result checks without executing any paths."""

from datetime import UTC, datetime, timedelta

import pytest

from fantasy_football.app.automatic_baseline import automatic_baseline_request
from fantasy_football.app.background import BackgroundRunStore
from fantasy_football.app.contracts import BaselineAnalysisResult
from fantasy_football.app.service import (
    ApplicationDependencies,
    ApplicationService,
    _SyntheticBatch,
)
from fantasy_football.app.shared_forecast_compatibility import (
    SharedForecastDisposition as D,
)
from fantasy_football.app.shared_forecast_compatibility import assess_shared_forecast
from fantasy_football.monte_carlo_precision import precision_configuration_fingerprint
from tests.test_settlement import _settled_bundle
from tests.test_settlement_lifecycle import _change, _shift
from tests.test_source_changes import _publish, _store


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    bundle = _settled_bundle()
    lifecycle = _store(tmp_path, bundle)
    service = ApplicationService(
        ApplicationDependencies(lifecycle.store, build_revision="synthetic-r5d")
    )
    request = automatic_baseline_request(lifecycle.store.newest_metadata(77, 2026))
    loaded = service._load(request.snapshot)
    simulation = service._simulation(request.simulation, loaded=loaded)
    result = BaselineAnalysisResult(
        provenance=service._provenance(
            loaded,
            _SyntheticBatch(simulation, service._model(request.outcome_model), loaded),
            request,
            "fixture",
        ),
        precision_config_sha256=precision_configuration_fingerprint(
            service._precision(request.precision)
        ),
        stopping_reason="path_budget_exhausted",
        league_wide_precision_reached=False,
        requested_paths=1000,
        completed_paths=1000,
        incomplete_paths=0,
        teams=(),
        incomplete_capabilities=(),
        limitations=(),
    )
    store = BackgroundRunStore(tmp_path / "forecasts.sqlite")
    store.create(
        "exact",
        "baseline",
        request.model_dump_json(),
        loaded.metadata.snapshot_id,
        service.build,
        datetime.now(UTC) + timedelta(hours=1),
    )
    assert store.transition_running("exact")
    assert store.finish("exact", "completed", result_json=result.model_dump_json())

    def forbidden(*args, **kwargs):
        pytest.fail(
            "Advisory assessment attempted simulation, publication or a run-store write."
        )

    monkeypatch.setattr(service, "run_baseline", forbidden)
    for name in ("create", "finish", "transition_running"):
        monkeypatch.setattr(store, name, forbidden)
    try:
        yield bundle, lifecycle, service, store, request.snapshot, result
    finally:
        store.release_lease()


def _target(lifecycle, original):
    return original.model_copy(
        update={"snapshot_id": lifecycle.store.newest_metadata(77, 2026).snapshot_id}
    )


def test_current_preserves_exact_result_and_unmet_precision(evidence):
    _, _, service, store, selector, result = evidence
    answer = assess_shared_forecast(service, store, selector, run_id="exact")
    assert answer.disposition is D.EXACT_CURRENT, answer
    assert answer.forecast.result == result
    assert answer.forecast.run.run_id == "exact"
    assert not answer.forecast.result.league_wide_precision_reached
    assert assess_shared_forecast(service, store, selector, run_id="exact") == answer
    assert (
        assess_shared_forecast(service, store, selector, run_id="missing").forecast
        is None
    )
    assert len(store.list()) == 1


@pytest.mark.parametrize("changed", [False, True])
def test_earlier_result_preserves_provenance_and_checks_lineage(evidence, changed):
    bundle, lifecycle, service, store, original, result = evidence
    later = _shift(bundle, 2)
    if changed:

        def swap_priority(raw):
            raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

        later = _change(later, swap_priority)
    receipt = _publish(lifecycle, later)
    target = _target(lifecycle, original)
    withheld = assess_shared_forecast(service, store, target, run_id="exact")
    assert withheld.reason == "verified_publication_lineage_required", withheld
    invalid = assess_shared_forecast(
        service, store, target, run_id="exact", observation_id=999
    )
    assert invalid.disposition is D.INSUFFICIENT
    answer = assess_shared_forecast(
        service, store, target, run_id="exact", observation_id=receipt
    )
    assert answer.reason == "cross_snapshot_reuse_unapproved", answer
    assert answer.disposition is (D.CHANGED if changed else D.EARLIER), answer
    assert answer.forecast.result == result
    assert answer.forecast.snapshot.snapshot_id == original.snapshot_id
    assert answer.publication_receipt_identity
    assert (
        assess_shared_forecast(
            service, store, target, run_id="exact", observation_id=receipt
        )
        == answer
    )
    assert (
        assess_shared_forecast(service, store, original, run_id="exact").reason
        == "target_is_not_latest_publication"
    )


@pytest.mark.parametrize("boundary", ["scoring", "postseason"])
def test_unsupported_boundary_keeps_original_result(evidence, monkeypatch, boundary):
    _, _, service, store, selector, result = evidence
    if boundary == "scoring":
        validate = service.validate_baseline_scoring_boundary
        calls = 0

        def refuse_target(request, snapshot):
            nonlocal calls
            calls += 1
            if calls > 1:
                from fantasy_football.app.service import ApplicationServiceError

                raise ApplicationServiceError(
                    "baseline_scoring_boundary_unavailable",
                    "unsupported_configuration",
                    "Unsupported scoring fixture.",
                )
            return validate(request, snapshot)

        monkeypatch.setattr(
            service, "validate_baseline_scoring_boundary", refuse_target
        )
    else:
        from fantasy_football.app import shared_forecast_compatibility as module

        monkeypatch.setattr(
            module, "_saved_championship_structure", lambda snapshot: None
        )
    answer = assess_shared_forecast(service, store, selector, run_id="exact")
    assert answer.disposition is D.UNSUPPORTED, answer
    assert answer.forecast.result == result


def test_superseded_pair_cannot_supply_current_lineage(evidence):
    bundle, lifecycle, service, store, original, result = evidence
    previous_receipt = _publish(lifecycle, _shift(bundle, 2))

    def swap_priority(raw):
        raw["teams"][0]["waiverRank"], raw["teams"][1]["waiverRank"] = 2, 1

    _publish(lifecycle, _change(_shift(bundle, 4), swap_priority))
    answer = assess_shared_forecast(
        service,
        store,
        _target(lifecycle, original),
        run_id="exact",
        observation_id=previous_receipt,
    )
    assert answer.disposition is D.INSUFFICIENT
    assert answer.reason == "publication_pair_mismatch"
    assert answer.forecast.result == result


def test_corrupt_retained_identity_is_withheld(evidence):
    _, _, service, store, target, result = evidence
    wrong = result.model_copy(update={"precision_config_sha256": "incorrect"})
    with store._connection() as connection:
        connection.execute(
            "UPDATE runs SET result_json=? WHERE run_id=?",
            (wrong.model_dump_json(), "exact"),
        )
    answer = assess_shared_forecast(service, store, target, run_id="exact")
    assert answer.disposition is D.INSUFFICIENT
    assert answer.reason == "retained_forecast_identity_mismatch"
    assert answer.forecast is None
