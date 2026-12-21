from dataclasses import replace
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from tests.canonical_fixtures import canonical_snapshot
from tests.test_app_service import FixtureStore, _action_request


@pytest.fixture
def acquisition_check(monkeypatch):
    snapshot = canonical_snapshot()
    store = FixtureStore(snapshot)
    monkeypatch.setattr(
        store, "newest_metadata", lambda *_: store.loaded.metadata, raising=False
    )
    service = ApplicationService(
        ApplicationDependencies(store, build_revision="waiver-check-fixture")
    )

    def unexpected(*args, **kwargs):
        pytest.fail("Eligibility check started analytical work.")

    monkeypatch.setattr(service, "run_action_search", unexpected)
    request = _action_request(snapshot)
    candidate = request.candidate_search.model_copy(
        update={
            "action_families": ("acquisition",),
            "action_orderings": ("standalone_acquisition",),
            "acquisition_player_ids": (3,),
            "eligible_drop_player_ids": (-101,),
        }
    )
    request = request.model_copy(update={"candidate_search": candidate})
    with TestClient(create_app(service)) as client:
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
