import gzip
import hashlib
import json

import pytest

from fantasy_football.espn_adapter import _raw_json_bytes
from fantasy_football.prospective_research_ledger import (
    ResearchLedger,
    checkpoint,
    identity,
)


def fixture():
    schedule_bytes = b"reviewed schedule"
    enrollment_bytes = b"reviewed enrollment"
    h = lambda b: hashlib.sha256(b).hexdigest()
    schedule = {
        "season": 2027,
        "week": 1,
        "source_sha256": h(schedule_bytes),
        "review_reference": "synthetic review",
        "rights_reference": "fixture rights",
        "observed_at_utc": "2027-09-09T21:00:00+00:00",
        "games": [
            {
                "game_id": "g",
                "home": "A",
                "away": "B",
                "kickoff_utc": "2027-09-10T00:00:00+00:00",
            }
        ],
    }
    registration = checkpoint(schedule, "weekly")
    key = identity(registration)[0]
    start = "2027-09-09T22:00:00+00:00"
    finish = "2027-09-09T22:05:00+00:00"
    source = {
        "payload": {},
        "payload_sha256": h(_raw_json_bytes({})),
        "retrieved_at_utc": start,
    }
    capture = {
        "schema": "war_room_live_evidence_v1",
        "league_id": 1,
        "season": 2027,
        "target_scoring_week": 1,
        "retrieval_started_at_utc": start,
        "retrieval_finished_at_utc": finish,
        "sources": [
            {**source, "request_type": role, "source_id": role}
            for role in (
                "league_initial",
                "league_reconciliation",
                "player_pool_evidence",
                "nfl_schedule",
                "nfl_scoreboard",
            )
        ],
    }
    capture_bytes = gzip.compress(json.dumps(capture).encode())
    members = [
        {"game_id": "g", "player_id": p, "team": t, "position": "QB"}
        for p, t in (("p1", "A"), ("p2", "B"))
    ]
    enrollment = {
        "checkpoint_sha256": key,
        "rights_reference": "fixture permission",
        "review_reference": "fixture review",
        "source_sha256": h(enrollment_bytes),
        "observed_at_utc": start,
        "complete_game_teams": [["g", "A"], ["g", "B"]],
        "members": members,
    }
    forecast = {
        "checkpoint_sha256": key,
        "enrollment_sha256": identity(enrollment)[0],
        "capture_sha256": h(capture_bytes),
        "league_id": 1,
        "season": 2027,
        "week": 1,
        "capture_population_reviewed": True,
        "provider": "ESPN",
        "horizon": "weekly",
        "review_reference": "fixture review",
        "canonical_sha256": "a" * 64,
        "rules_sha256": "b" * 64,
        "model_sha256": "c" * 64,
        "build_sha256": "d" * 64,
        "frozen_at_utc": finish,
        "predictions": [
            {
                "game_id": "g",
                "player_id": "p1",
                "disposition": "present",
                "projection": 0,
            },
            {
                "game_id": "g",
                "player_id": "p2",
                "disposition": "missing",
                "projection": None,
            },
        ],
    }
    authorization = {
        "scope": "one_saved_prospective_checkpoint",
        "checkpoint_sha256": key,
        "capture_sha256": h(capture_bytes),
        "enrollment_sha256": identity(enrollment)[0],
        "forecast_sha256": identity(forecast)[0],
    }
    return (
        registration,
        capture_bytes,
        enrollment,
        forecast,
        {
            "schedule_bytes": schedule_bytes,
            "enrollment_bytes": enrollment_bytes,
            "authorization": authorization,
        },
    )


def test_checkpoint_identity_and_immutable_protected_revisions(tmp_path):
    ledger = ResearchLedger(tmp_path / "ledger", private_root=tmp_path)
    registration, capture, enrollment, forecast, kwargs = fixture()
    assert registration["cutoff_utc"] == "2027-09-09T23:00:00+00:00"
    assert (
        checkpoint(registration["schedule"], "game", "g")["cutoff_utc"]
        == "2027-09-09T23:30:00+00:00"
    )
    receipt = ledger.admit_forecast(
        registration, capture, enrollment, forecast, **kwargs
    )
    assert (
        ledger.admit_forecast(registration, capture, enrollment, forecast, **kwargs)
        == receipt
    )
    raw = b"settled source"
    outcome = {
        "forecast_receipt_sha256": receipt,
        "rules_sha256": "b" * 64,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "review_reference": "fixture review",
        "observed_at_utc": "2027-09-10T10:00:00+00:00",
        "actual_kickoffs_utc": {"g": "2027-09-10T00:00:00+00:00"},
        "settled_at_utc": {"g": "2027-09-10T04:00:00+00:00"},
        "labels": [
            {
                "game_id": "g",
                "player_id": "p1",
                "team": "A",
                "state": "played",
                "opportunities": [0, 0, 0],
            },
            {
                "game_id": "g",
                "player_id": "p2",
                "team": "B",
                "state": "unresolved",
                "opportunities": None,
            },
        ],
    }

    def store(value):
        return ledger.retain_settlement(
            receipt,
            value,
            outcome_bytes=raw,
            authorization={
                "scope": "one_protected_settlement_revision",
                "forecast_receipt_sha256": receipt,
                "outcome_sha256": identity(value)[0],
            },
        )

    first = store(outcome)
    with pytest.raises(ValueError, match="Protected readout"):
        ledger.read_protected(first, authorization={})
    assert (
        ledger.read_protected(
            first,
            authorization={
                "scope": "reviewed_protected_readout",
                "outcome_sha256": first,
            },
        )
        == outcome
    )
    corrected = {
        **outcome,
        "previous_sha256": first,
        "observed_at_utc": "2027-09-11T10:00:00+00:00",
    }
    assert store(corrected) != first
    with pytest.raises(ValueError, match="revision lineage"):
        store({**corrected, "observed_at_utc": outcome["observed_at_utc"]})
    with pytest.raises(ValueError, match="invalidates checkpoint"):
        store({**outcome, "actual_kickoffs_utc": {"g": "2027-09-09T22:45:00+00:00"}})


def test_no_admission_without_exact_authorization_or_complete_enrollment(tmp_path):
    ledger = ResearchLedger(tmp_path / "ledger", private_root=tmp_path)
    registration, capture, enrollment, forecast, kwargs = fixture()
    with pytest.raises(ValueError, match="authorization"):
        ledger.admit_forecast(
            registration,
            capture,
            enrollment,
            forecast,
            **{**kwargs, "authorization": {}},
        )
    assert not ledger.root.exists()
    bad = {**enrollment, "members": enrollment["members"][:1]}
    auth = {**kwargs["authorization"], "enrollment_sha256": identity(bad)[0]}
    with pytest.raises(ValueError, match="incomplete player enrollment"):
        ledger.admit_forecast(
            registration, capture, bad, forecast, **{**kwargs, "authorization": auth}
        )
    assert not ledger.root.exists()


def test_raw_vintage_and_late_forecast_fail_before_writes(tmp_path):
    ledger = ResearchLedger(tmp_path / "ledger", private_root=tmp_path)
    registration, capture, enrollment, forecast, kwargs = fixture()
    with pytest.raises(ValueError, match="Raw reviewed evidence digest mismatch"):
        ledger.admit_forecast(
            registration,
            capture,
            enrollment,
            forecast,
            **{**kwargs, "schedule_bytes": b"tampered"},
        )
    assert not ledger.root.exists()
    late = {**forecast, "frozen_at_utc": registration["cutoff_utc"]}
    auth = {**kwargs["authorization"], "forecast_sha256": identity(late)[0]}
    with pytest.raises(ValueError, match="provenance or cutoff"):
        ledger.admit_forecast(
            registration, capture, enrollment, late, **{**kwargs, "authorization": auth}
        )
    assert not ledger.root.exists()
