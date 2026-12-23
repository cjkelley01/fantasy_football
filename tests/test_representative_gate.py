import json
import sqlite3
from hashlib import sha256

import pytest

from fantasy_football.app import (
    acquisition_outlook,
    representative_gate,
    transaction_plan,
)
from fantasy_football.app.contracts import TransactionPlanAction
from fantasy_football.app.representative_gate import (
    GateManifest,
    GateRejected,
    ReadOnlySnapshotStore,
)
from fantasy_football.espn_adapter import translate_bundle
from fantasy_football.snapshot_store import SnapshotStore
from tests import test_trade_discovery, test_transaction_plan
from tests.adapter_fixtures import source_bundle
from tests.test_snapshot_store import ID_1, PUBLISHED

source_fixture = test_trade_discovery.trade_fixture
fixture = test_transaction_plan.fixture


@pytest.fixture
def pinned(fixture, monkeypatch, sealed_database):
    client, _ = fixture
    service = client.app.state.application_service
    store = service.dependencies.store
    reader = ReadOnlySnapshotStore(sealed_database)
    monkeypatch.setattr(store, "verify_seal", reader.verify_seal, raising=False)
    monkeypatch.setattr(store, "check_seal", reader.check_seal, raising=False)
    loaded = store.loaded
    monkeypatch.setattr(
        acquisition_outlook,
        "build_current_week_input",
        transaction_plan.build_current_week_input,
    )
    monkeypatch.setattr(
        acquisition_outlook,
        "_pregame_projections",
        transaction_plan._pregame_projections,
    )
    original_lineup = service._weekly_lineup_from_loaded

    def weekly(loaded, team, **kwargs):
        original_lineup(loaded, team, **kwargs)
        from fantasy_football.app.contracts import WeeklyLineupDecision

        return WeeklyLineupDecision(
            snapshot_id=loaded.snapshot.snapshot_id,
            canonical_sha256=loaded.metadata.canonical_sha256,
            team_id=team,
            scoring_week=loaded.snapshot.first_simulation_week,
            matchup_period_id=15,
            retrieval_finished_at_utc=loaded.snapshot.retrieval_finished_at_utc,
            saved_starters=(),
            projected_starters=(),
            saved_projected_points=10,
            optimized_projected_points=12,
        )

    monkeypatch.setattr(service, "_weekly_lineup_from_loaded", weekly)
    monkeypatch.setattr(representative_gate, "datetime", transaction_plan.datetime)
    service.build = service.build.model_copy(update={"build_revision": "a" * 40})
    manifest = GateManifest(
        snapshot_id=loaded.snapshot.snapshot_id,
        league_id=loaded.snapshot.league_id,
        season=loaded.snapshot.season,
        canonical_sha256=loaded.metadata.canonical_sha256,
        build_revision=service.build.build_revision,
        requesting_team_id=1,
        ordered_actions=(
            TransactionPlanAction.model_validate(test_transaction_plan.TRADE),
            TransactionPlanAction(kind="add", player_id=-101, drop_id=15, slot_id=4),
        ),
    )
    return service, manifest, client


def test_gate_requires_receipt_and_replays_exact_no_draw_values(pinned):
    service, manifest, client = pinned
    output = []
    assert (
        representative_gate.run_gate(service, manifest, emit=output.append)
        == "preflight_only"
    )
    receipt = next(r for r in output if r["stage"] == "preflight")
    assert all(row["suitable"] for row in receipt["suitability"].values())
    assert not any(row["stage"] == "observation" for row in output)
    assert (
        representative_gate.run_gate(
            service, manifest, accepted="0" * 64, emit=output.append
        )
        == "rejected"
    )
    assert not any(row["stage"] == "observation" for row in output)
    assert (
        representative_gate.run_gate(
            service, manifest, accepted=receipt["acceptance_sha256"], emit=output.append
        )
        == "complete"
    )
    rows = [r for r in output if r["stage"] == "observation"]
    assert len(rows) == 8
    assert [r["result_sha256"] for r in rows[:4]] == [
        r["result_sha256"] for r in rows[4:]
    ]
    assert client.get("/api/v1/runs").json() == []
    assert output[-1]["simulation_paths"] == 0
    assert output[-1]["analytical_submissions"] == 0
    print(
        "REPRESENTATIVE_GATE "
        + json.dumps(
            {
                "session": output[-1],
                "observations": len(rows),
                "diagnostics": [
                    {"workflow": row["workflow"], "wall_ns": row["total_wall_ns"]}
                    for row in output
                    if row["stage"] == "diagnostic"
                ],
            },
            sort_keys=True,
        )
    )


def test_gate_rejects_source_or_unsupported_boundary_and_cancels(pinned, monkeypatch):
    service, manifest, _ = pinned
    output = []
    altered = manifest.model_copy(update={"canonical_sha256": "0" * 64})
    assert (
        representative_gate.run_gate(service, altered, emit=output.append) == "rejected"
    )
    unsupported = manifest.model_copy(
        update={
            "ordered_actions": (
                manifest.ordered_actions[0].model_copy(update={"effective_week": 99}),
                manifest.ordered_actions[1],
            )
        }
    )
    representative_gate.run_gate(service, unsupported, emit=output.append)
    receipt = [r for r in output if r["stage"] == "preflight"][-1]
    assert not receipt["suitability"]["mixed_plan"]["suitable"]
    assert (
        representative_gate.run_gate(
            service,
            unsupported,
            accepted=receipt["acceptance_sha256"],
            emit=output.append,
        )
        == "rejected"
    )
    assert (
        representative_gate.run_gate(
            service, manifest, emit=output.append, stop=lambda: True
        )
        == "stopped"
    )
    monkeypatch.setattr(representative_gate, "MAX_SECONDS", 0)
    assert (
        representative_gate.run_gate(service, manifest, emit=output.append) == "stopped"
    )
    assert not any(r["stage"] == "observation" for r in output)


@pytest.fixture
def sealed_database(tmp_path):
    path = tmp_path / "sealed.sqlite3"
    store = SnapshotStore(path)
    store.initialize()
    store.publish(
        translate_bundle(source_bundle()), snapshot_id=ID_1, published_at_utc=PUBLISHED
    )
    return path


def test_gate_rejects_changed_database_with_same_selected_snapshot(
    pinned, sealed_database, monkeypatch
):
    service, manifest, _ = pinned
    output = []
    assert (
        representative_gate.run_gate(service, manifest, emit=output.append)
        == "preflight_only"
    )
    receipt = next(row for row in output if row["stage"] == "preflight")
    original = ReadOnlySnapshotStore(sealed_database).load(ID_1).metadata
    assert receipt["database_seal"] == {
        "resolved_path": str(sealed_database.resolve()),
        "sha256": sha256(sealed_database.read_bytes()).hexdigest(),
    }

    replacement = sealed_database.with_name("replacement.sqlite3")
    replacement.write_bytes(sealed_database.read_bytes())
    with sqlite3.connect(replacement, autocommit=True) as connection:
        connection.execute("PRAGMA application_id=17")
    connection.close()
    replacement.replace(sealed_database)
    reader = ReadOnlySnapshotStore(sealed_database)
    replaced = reader.load(ID_1).metadata
    assert replaced.snapshot_id == original.snapshot_id
    assert replaced.canonical_sha256 == original.canonical_sha256
    assert reader.verify_seal()["sha256"] != receipt["database_seal"]["sha256"]
    monkeypatch.setattr(service.dependencies.store, "verify_seal", reader.verify_seal)
    monkeypatch.setattr(service.dependencies.store, "check_seal", reader.check_seal)
    operation_names = (
        "_lineup",
        "discover_acquisitions",
        "discover_trades",
        "inspect_plan",
    )

    def unexpected(*args):
        pytest.fail("A representative operation began before seal rejection.")

    for name in operation_names:
        monkeypatch.setattr(representative_gate, name, unexpected)
    assert (
        representative_gate.run_gate(
            service, manifest, accepted=receipt["acceptance_sha256"], emit=output.append
        )
        == "rejected"
    )
    assert any(
        row["stage"] == "rejection" and "receipt does not match" in row["reason"]
        for row in output
    )
    assert not any(row["stage"] == "observation" for row in output)


def test_gate_rejects_store_change_between_preflight_and_operations(
    pinned, sealed_database, monkeypatch
):
    service, manifest, _ = pinned
    output = []
    assert (
        representative_gate.run_gate(service, manifest, emit=output.append)
        == "preflight_only"
    )
    receipt = next(row for row in output if row["stage"] == "preflight")

    def emit(row):
        output.append(row)
        if row["stage"] == "preflight":
            sealed_database.rename(sealed_database.with_suffix(".moved"))

    def unexpected(*args):
        pytest.fail(
            "The gate began a representative operation after the seal disappeared."
        )

    monkeypatch.setattr(representative_gate, "_lineup", unexpected)
    assert (
        representative_gate.run_gate(
            service, manifest, accepted=receipt["acceptance_sha256"], emit=emit
        )
        == "rejected"
    )
    assert not any(row["stage"] == "observation" for row in output)


def test_stopped_service_copy_is_verified_without_writes(sealed_database):
    path = sealed_database
    before = sha256(path.read_bytes()).hexdigest()
    reader = ReadOnlySnapshotStore(path)
    assert reader.load(ID_1).metadata.snapshot_id == ID_1
    with (
        reader._connect() as connection,
        pytest.raises(sqlite3.OperationalError, match="readonly"),
    ):
        connection.execute("DELETE FROM snapshots")
    assert sha256(path.read_bytes()).hexdigest() == before
    with pytest.raises(GateRejected, match="sealed"):
        reader._connect(create=True)
    path.with_name(path.name + "-wal").touch()
    with pytest.raises(GateRejected, match="sidecars"):
        reader.load(ID_1)


def test_launcher_enforces_outer_deadline_without_retry(
    tmp_path, pinned, monkeypatch, capsys
):
    import subprocess

    _, manifest, _ = pinned
    pin_file = tmp_path / "manifest.json"
    pin_file.write_text(manifest.model_dump_json(), encoding="utf-8")
    commands = []

    class TimedWorker:
        killed = False

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def wait(self, timeout=None):
            if not self.killed:
                assert timeout == 60
                raise subprocess.TimeoutExpired("synthetic-worker", timeout)
            return 1

        def kill(self):
            self.killed = True

    worker = TimedWorker()

    def launch(command, **_):
        commands.append(command)
        return worker

    monkeypatch.setattr(representative_gate, "_verify_build", lambda _: None)
    monkeypatch.setattr(representative_gate.subprocess, "Popen", launch)
    assert (
        representative_gate.main(
            ["--store", "sealed.sqlite3", "--manifest", str(pin_file)]
        )
        == 2
    )
    assert len(commands) == 1 and worker.killed
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "deadline"
    assert receipt["coverage"] == "incomplete"
