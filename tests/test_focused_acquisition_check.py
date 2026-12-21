import sqlite3
from dataclasses import replace
from unittest.mock import Mock
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.background import BackgroundRunCoordinator, BackgroundRunStore
from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.unified_actions import enumerate_unified_action_candidates
from tests.canonical_fixtures import canonical_snapshot
from tests.test_app_service import FixtureStore, _action_request


@pytest.fixture
def acquisition_check(monkeypatch, tmp_path):
    snapshot = canonical_snapshot()
    store = FixtureStore(snapshot)
    monkeypatch.setattr(
        store, "newest_metadata", lambda *_: store.loaded.metadata, raising=False
    )
    store.path = tmp_path / "source.sqlite3"
    monkeypatch.setattr(store, "_connect", lambda: sqlite3.connect(store.path), raising=False)
    service = ApplicationService(
        ApplicationDependencies(store, build_revision="waiver-check-fixture")
    )

    def unexpected(*args, **kwargs):
        pytest.fail("Eligibility check started analytical work.")

    monkeypatch.setattr("fantasy_football.app.service.execute_search_orchestration", unexpected)
    request = _action_request(snapshot)
    candidate = request.candidate_search.model_copy(
        update={
            "exact_standalone_acquisition": True,
            "action_families": ("acquisition",),
            "action_orderings": ("standalone_acquisition",),
            "acquisition_player_ids": (3,),
            "eligible_drop_player_ids": (-101,),
        }
    )
    request = request.model_copy(update={"candidate_search": candidate})
    coordinator = BackgroundRunCoordinator(service, BackgroundRunStore(tmp_path / "runs.sqlite3"))
    monkeypatch.setattr(coordinator, "_execute", Mock())
    with TestClient(create_app(service, background_coordinator=coordinator)) as client:
        yield client, store, request


def check(client, store, request, digest=None):
    return client.post(
        "/api/v1/analyses/acquisition-check",
        json={
            "canonical_sha256": digest or store.loaded.metadata.canonical_sha256,
            "analysis": request.model_dump(mode="json"),
        },
    )


def test_focused_check_reuses_legal_destination_and_rejection_evidence(
    acquisition_check,
):
    client, store, request = acquisition_check
    result = check(client, store, request)
    assert result.status_code == 200, result.text
    evidence = result.json()
    assert (
        evidence["request_sha256"]
        == sha256(request.model_dump_json().encode()).hexdigest()
    )
    assert evidence["canonical_sha256"] == store.loaded.metadata.canonical_sha256
    assert evidence["build"]["build_revision"] == "waiver-check-fixture"
    assert evidence["requesting_team_id"] == 1 and evidence["acquired_player_id"] == 3
    assert {o["dropped_player_id"] for o in evidence["options"]} == {-101}
    assert any(o["disposition"] == "authorized_immediate" for o in evidence["options"])
    assert any(
        o["disposition"] == "authorized_immediate" and o["dropped_player_id"] == -101
        for o in evidence["options"]
    )
    protected = request.model_copy(
        update={
            "candidate_search": request.candidate_search.model_copy(
                update={"eligible_drop_player_ids": (1,)}
            )
        }
    )
    rejection = check(client, store, protected).json()
    assert any(
        o["disposition"] == "prohibited" and o["dropped_player_id"] == 1 and o["reason"]
        for o in rejection["options"]
    )


def test_focused_check_withholds_stale_and_wrong_source(acquisition_check, monkeypatch):
    client, store, request = acquisition_check
    wrong = check(client, store, request, "a" * 64)
    assert wrong.json()["error"]["code"] == "snapshot_identity_mismatch"
    monkeypatch.setattr(
        store,
        "newest_metadata",
        lambda *_: replace(store.loaded.metadata, snapshot_id="newer"),
    )
    stale = check(client, store, request)
    assert stale.json()["error"]["code"] == "focused_acquisition_source_stale"


def test_focused_check_rejects_broad_search(acquisition_check):
    client, store, request = acquisition_check
    broad = request.model_copy(
        update={
            "candidate_search": request.candidate_search.model_copy(
                update={"acquisition_player_ids": (3, 4)}
            )
        }
    )
    assert (
        check(client, store, broad).json()["error"]["code"]
        == "focused_acquisition_scope_unsupported"
    )


def _with_candidate(request, **fields):
    return request.model_copy(update={
        "candidate_search": request.candidate_search.model_copy(update=fields),
    })


def _submission(client, request, evidence):
    return client.post("/api/v1/runs/focused-acquisition", json={
        "analysis": request.model_dump(mode="json"),
        **{key: evidence[key] for key in ("canonical_sha256", "request_sha256", "build")},
    })


class CandidateEnumerationCaptured(Exception):
    pass


@pytest.mark.parametrize(("drops", "exact", "expected"), [
    ((-101,), True, {-101}),
    ((), True, {None}),
    ((-101,), False, {None, -101}),
])
def test_generated_acquisition_shapes(acquisition_check, monkeypatch, drops, exact, expected):
    client, store, request = acquisition_check
    request = _with_candidate(request, eligible_drop_player_ids=drops, exact_standalone_acquisition=exact)
    assert ("exact_standalone_acquisition" in request.candidate_search.model_dump()) is exact
    service = client.app.state.application_service

    def capture(snapshot, state, config, *_args, **_kwargs):
        generated = enumerate_unified_action_candidates(snapshot, state, config.candidate_search)
        assert generated.candidates
        assert {
            (action.acquired_player_id, action.dropped_player_id)
            for candidate in generated.candidates for action in candidate.actions
        } == {(3, drop) for drop in expected}
        assert all(len(candidate.actions) == 1 for candidate in generated.candidates)
        if exact:
            eligibility = check(client, store, request).json()
            assert {option["dropped_player_id"] for option in eligibility["options"]} == expected
            assert len(eligibility["options"]) >= len(generated.candidates)
        raise CandidateEnumerationCaptured

    monkeypatch.setattr("fantasy_football.app.service.execute_search_orchestration", capture)
    with pytest.raises(CandidateEnumerationCaptured):
        service.run_action_search(request, enforce_synchronous_policy=False)


def test_accepts_exact_request_under_source_write_fence(acquisition_check, monkeypatch):
    client, store, request = acquisition_check
    evidence = check(client, store, request).json()
    assert client.get("/api/v1/runs").json() == []
    coordinator = client.app.state.background_coordinator
    create = coordinator.store.create

    def verify_fence(*args, **kwargs):
        with pytest.raises(sqlite3.OperationalError, match="database is locked"):
            with sqlite3.connect(store.path, timeout=0) as writer:
                writer.execute("BEGIN IMMEDIATE")
        return create(*args, **kwargs)

    monkeypatch.setattr(coordinator.store, "create", verify_fence)
    response = _submission(client, request, evidence)
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    assert coordinator.store.get(run_id).request_sha256 == evidence["request_sha256"]
    assert coordinator.store._row(run_id)["request_json"] == request.model_dump_json()
    coordinator._execute.assert_called_once()
    assert coordinator._execute.call_args.args[2] == request


@pytest.mark.parametrize("change", ["newer", "manager", "source", "add", "drop", "digest", "build"])
def test_changed_check_does_not_admit_run(acquisition_check, monkeypatch, change):
    client, store, request = acquisition_check
    evidence = check(client, store, request).json()
    if change == "newer":
        monkeypatch.setattr(store, "newest_metadata", lambda *_: replace(
            store.loaded.metadata, snapshot_id="published-after-check",
        ))
    elif change == "manager":
        request = _with_candidate(request, requesting_team_id=2)
    elif change == "source":
        request = request.model_copy(update={
            "snapshot": request.snapshot.model_copy(update={"snapshot_id": "different-source"}),
        })
    elif change == "add":
        request = _with_candidate(request, acquisition_player_ids=(4,))
    elif change == "drop":
        request = _with_candidate(request, eligible_drop_player_ids=())
    elif change == "digest":
        evidence["canonical_sha256"] = "a" * 64
    else:
        evidence["build"]["build_revision"] = "different-build"
    refused = _submission(client, request, evidence)
    assert refused.status_code >= 400, refused.text
    if change == "newer":
        assert refused.json()["error"]["code"] == "focused_acquisition_source_stale"
    assert client.get("/api/v1/runs").json() == []
    client.app.state.background_coordinator._execute.assert_not_called()


def test_focused_scope_cannot_use_unchecked_submission(acquisition_check):
    client, _, request = acquisition_check
    for path in ("/api/v1/runs/action-search", "/api/v1/analyses/action-search"):
        response = client.post(path, json=request.model_dump(mode="json"))
        assert response.json()["error"]["code"] == "focused_acquisition_check_required"
    assert client.get("/api/v1/runs").json() == []


def test_ineligible_check_cannot_be_submitted(acquisition_check):
    client, store, request = acquisition_check
    request = _with_candidate(request, eligible_drop_player_ids=(1,))
    evidence = check(client, store, request).json()
    response = _submission(client, request, evidence)
    assert response.json()["error"]["code"] == "focused_acquisition_ineligible"
    assert client.get("/api/v1/runs").json() == []
