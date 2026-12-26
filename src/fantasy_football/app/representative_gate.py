"""Operator-only, read-only deterministic decision performance gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from typing import Annotated

from pydantic import Field, ValidationError
from pydantic_core import to_jsonable_python

from ..observed_overflow import observed_bench_overflow_teams
from ..snapshot_store import SnapshotStore, SnapshotStoreError
from .acquisition_outlook import (
    ATTEMPT_LIMIT,
    COOPERATIVE_SECONDS,
    DISPLAY_LIMIT,
    VALUATION_LIMIT,
    discover_acquisitions,
)
from .contracts import (
    AcquisitionOutlookRequest,
    ContractModel,
    SnapshotSelector,
    TradeDiscoveryRequest,
    TransactionPlanAction,
    TransactionPlanRequest,
)
from .decision_performance import (
    annotate,
    capture,
    checkpoint,
    cooperative_stop,
    measured,
    observed,
)
from .service import (
    ApplicationDependencies,
    ApplicationService,
    ApplicationServiceError,
)
from .trade_discovery import discover_trades
from .transaction_plan import _prepare_plan, inspect_plan

CONTRACT = "fantasyos.no-draw-gate.v2"
MAX_SECONDS = 60
MAX_MANIFEST_BYTES = 16_384


class GateRejected(ValueError):
    """An operator admission invariant could not be verified."""


class GateStopped(RuntimeError):
    """The bounded session did not complete."""


class GateManifest(ContractModel):
    snapshot_id: str = Field(min_length=1)
    league_id: Annotated[int, Field(strict=True, gt=0)]
    season: Annotated[int, Field(strict=True, ge=2000)]
    canonical_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    build_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    requesting_team_id: Annotated[int, Field(strict=True, gt=0)]
    acquisition_position_id: int | None = Field(default=None, strict=True)
    trade_partner_id: int | None = Field(default=None, strict=True)
    include_multi_player_trades: bool = False
    ordered_actions: tuple[TransactionPlanAction, ...] = Field(
        min_length=1, max_length=3
    )


class ReadOnlySnapshotStore(SnapshotStore):
    """Accept only a sealed stopped-service copy with no journal sidecars."""

    def __init__(self, path: Path):
        super().__init__(path.resolve())
        self._sealed_identity = self._file_identity()

    def _file_identity(self):
        try:
            stat = self.path.stat()
        except OSError as exc:
            raise GateRejected(
                "The sealed snapshot database copy is unavailable."
            ) from exc
        return self._stat_identity(stat)

    @staticmethod
    def _stat_identity(stat):
        return (
            stat.st_dev,
            stat.st_ino,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        )

    def check_seal(self):
        if not self.path.is_file() or any(
            Path(str(self.path) + suffix).exists()
            for suffix in ("-wal", "-shm", "-journal")
        ):
            raise GateRejected(
                "Use an existing sealed snapshot database copy with no SQLite sidecars."
            )
        if self._file_identity() != self._sealed_identity:
            raise GateRejected(
                "The sealed snapshot database changed during the session."
            )

    def verify_seal(self):
        self.check_seal()
        digest = hashlib.sha256()
        try:
            with self.path.open("rb") as source:
                opened_identity = self._stat_identity(os.fstat(source.fileno()))
                # Windows may report creation time via stat and change time via fstat.
                if opened_identity[:4] != self._sealed_identity[:4]:
                    raise GateRejected("The sealed snapshot database was substituted.")
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    checkpoint()
                    digest.update(chunk)
                if self._stat_identity(os.fstat(source.fileno())) != opened_identity:
                    raise GateRejected(
                        "The sealed snapshot database changed while hashing."
                    )
        except OSError as exc:
            raise GateRejected(
                "The sealed snapshot database could not be hashed."
            ) from exc
        self.check_seal()
        return {"resolved_path": str(self.path), "sha256": digest.hexdigest()}

    def _connect(self, *, create: bool = False) -> sqlite3.Connection:
        if create:
            raise GateRejected(
                "The sealed snapshot database cannot be created by the gate."
            )
        self.check_seal()
        connection = sqlite3.connect(
            self.path.as_uri() + "?mode=ro&immutable=1", uri=True
        )
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA query_only=ON")
            connection.execute("PRAGMA foreign_keys=ON")
            self.check_seal()
        except BaseException:
            connection.close()
            raise
        return connection


def _emit(value):
    print(json.dumps(value, sort_keys=True, allow_nan=False), flush=True)


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _inputs(manifest):
    selector = SnapshotSelector(
        snapshot_id=manifest.snapshot_id,
        league_id=manifest.league_id,
        season=manifest.season,
    )
    common = {
        "snapshot": selector,
        "canonical_sha256": manifest.canonical_sha256,
        "requesting_team_id": manifest.requesting_team_id,
    }
    return (
        AcquisitionOutlookRequest(
            **common, position_id=manifest.acquisition_position_id
        ),
        TradeDiscoveryRequest(
            **common,
            counterparty_team_id=manifest.trade_partner_id,
            include_multi_player=manifest.include_multi_player_trades,
        ),
        TransactionPlanRequest(
            **common, actions=manifest.ordered_actions, discover=False
        ),
    )


def _resources():
    if sys.platform == "win32":
        from ..nfl_ppr_baseline import _windows_peak

        try:
            peak = _windows_peak()
        except (OSError, RuntimeError):
            peak = None
        return {"process_peak_rss_bytes": peak, "child_process_peak_rss_bytes": None}
    try:
        import resource
    except ImportError:
        return {"process_peak_rss_bytes": None, "child_process_peak_rss_bytes": None}
    scale = 1 if sys.platform == "darwin" else 1024
    if sys.platform not in {"darwin", "linux"}:
        return {"process_peak_rss_bytes": None, "child_process_peak_rss_bytes": None}
    return {
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * scale,
        # This runner launches no child engines. RUSAGE_CHILDREN is not process-tree peak.
        "child_process_peak_rss_bytes": None,
    }


@observed("gate_preflight", "operator_read_only")
def preflight(service, manifest, *, database_seal):
    acquire, trade, plan = _inputs(manifest)
    loaded = service._load(acquire.snapshot)
    snapshot = loaded.snapshot
    if (
        loaded.metadata.canonical_sha256 != manifest.canonical_sha256
        or service.build.build_revision != manifest.build_revision
    ):
        raise GateRejected("Pinned source digest or build revision disagrees.")
    if observed_bench_overflow_teams(snapshot):
        raise GateRejected("Observed roster overflow is outside the gate.")
    state, _, timing, _, verify = measure_preparation(service, plan, loaded)
    verify()
    week = state.scoring_week
    from ..weekly_engine import WeeklyEngineError, _regular_matchups

    try:
        pairings = _regular_matchups(snapshot, week)
    except WeeklyEngineError:
        pairings = ()
    manager = manifest.requesting_team_id
    teams = {row.team_id for row in snapshot.teams}
    eligible_trade_teams = teams - {manager}
    rules = snapshot.rules.trades
    trade_open = (
        rules.enabled
        and rules.trade_limit is None
        and (
            rules.deadline_utc is None
            or max(datetime.now(UTC), snapshot.retrieval_finished_at_utc)
            <= rules.deadline_utc
        )
    )
    # Discovering without a verified trade pool would measure unresolved
    # hypotheses instead of representative supported counterparties.
    if not timing[0]:
        from ..effective_trades import EffectiveTradeError, inspect_trade_timing

        try:
            timing = inspect_trade_timing(
                snapshot, tuple(item.response for item in loaded.raw_sources)
            )
        except EffectiveTradeError:
            timing = (), {}
    active_owners = {
        row.team_id for row in state.roster_entries if row.player_id in timing[1]
    }
    selected_partners = (
        eligible_trade_teams
        if trade.counterparty_team_id is None
        else {trade.counterparty_team_id}
    )
    trade_suitable = (
        bool(selected_partners & active_owners)
        and selected_partners <= eligible_trade_teams
        and bool(timing[0])
        and manager in active_owners
        and trade_open
    )
    from ..canonical.model import SlotKind
    from ..evolving_state import AcquisitionAvailability

    available = {
        row.player_id
        for row in state.availability
        if row.status
        in (AcquisitionAvailability.FREE_AGENT, AcquisitionAvailability.WAIVERS)
    }
    acquisition_suitable = (
        sum(manager in (row.home_team_id, row.away_team_id) for row in pairings) == 1
        and any(
            row.player_id in available
            and (
                acquire.position_id is None
                or row.default_position_id == acquire.position_id
            )
            for row in snapshot.players
        )
        and any(
            row.kind is SlotKind.BENCH or row.kind is SlotKind.STARTER
            for row in snapshot.rules.lineup_slots
        )
        and week < snapshot.final_simulation_week
    )
    kinds = {action.kind for action in plan.actions}
    plan_suitable = (
        bool(kinds & {"add", "waiver"})
        and "trade" in kinds
        and week < snapshot.final_simulation_week
        and all(
            action.kind != "trade"
            or (
                trade_open
                and week in timing[0]
                and action.effective_week in (None, week)
                and bool(action.outgoing and action.incoming)
                and all(
                    timing[1].get(pid) == week
                    for pid in (*action.outgoing, *action.incoming)
                )
            )
            for action in plan.actions
        )
    )
    suitability = {
        "acquisition": {
            "suitable": acquisition_suitable,
            "requires": "Unique regular pairing, admitted acquisition pool and future weeks.",
        },
        "trade": {
            "suitable": trade_suitable,
            "requires": "Open rules and verified locks for requester and a selected partner.",
        },
        "mixed_plan": {
            "suitable": plan_suitable,
            "requires": "A trade and acquisition at one supported boundary. Sequential legality is checked during replay.",
        },
        "weekly_lineup": {
            "suitable": True,
            "requires": "Existing verified pregame lineup.",
        },
    }
    pin = {
        "contract": CONTRACT,
        "manifest": manifest.model_dump(mode="json"),
        "database_seal": database_seal,
        "boundary": week,
        "suitability": suitability,
        "limits": limits(),
    }
    annotate(simulation_paths=0)
    return {
        "stage": "preflight",
        **pin,
        "acceptance_sha256": _digest(pin),
        "resources": {
            "calling_thread_cpu": True,
            "process_cpu": True,
            "whole_session_peak_rss": _resources()["process_peak_rss_bytes"]
            is not None,
            "child_process_peak_rss": False,
        },
        "operations": [
            "source readback",
            "weekly lineup",
            "acquisition discovery",
            "trade discovery",
            "ordered plan replay",
        ],
        "unsupported": [
            "simulation",
            "live retrieval",
            "postseason or partial-week lineup",
            "later-week mixed plan",
            "automatic admission",
        ],
    }


@measured("input_preparation")
def measure_preparation(service, plan, loaded):
    return _prepare_plan(service, plan, loaded)


def limits():
    return {
        "outer_seconds": MAX_SECONDS,
        "pairs": 1,
        "workflow_cooperative_seconds": COOPERATIVE_SECONDS,
        "acquisition_destination_attempts_per_pass": ATTEMPT_LIMIT,
        "acquisition_unique_valuations_per_objective_per_pass": VALUATION_LIMIT,
        "trade_attempts_per_pass": VALUATION_LIMIT,
        "display_per_objective": DISPLAY_LIMIT,
        "mixed_plan_actions_per_pass": 3,
        "mixed_plan_recommendation_search": False,
        "engine_workers": 0,
        "simulations": 0,
    }


@observed("gate_weekly_lineup", "operator_read_only")
@measured("current_week_valuation")
def _lineup(service, selector, team):
    return service.weekly_lineup(selector, team)


def run_gate(service, manifest, *, accepted=None, emit=_emit, stop=None):
    started = perf_counter_ns()
    cpu = process_time_ns()
    records = []

    def check():
        if (
            stop is not None and stop()
        ) or perf_counter_ns() - started >= MAX_SECONDS * 1_000_000_000:
            raise GateStopped("Operator cancellation or session deadline reached.")

    def flush_records():
        while records:
            emit({"stage": "diagnostic", **records.pop(0)})

    status = "preflight_only"
    try:
        with capture(records.append), cooperative_stop(check):
            check()
            store = service.dependencies.store
            database_seal = store.verify_seal()
            report = preflight(service, manifest, database_seal=database_seal)
            store.check_seal()
            flush_records()
            emit(report)
            if accepted is None:
                return status
            if report["acceptance_sha256"] != accepted:
                raise GateRejected(
                    "The provided preflight receipt does not match this exact configuration and source."
                )
            if not all(item["suitable"] for item in report["suitability"].values()):
                raise GateRejected(
                    "At least one requested workflow is unsupported by this pinned source."
                )
            acquire, trade, plan = _inputs(manifest)
            first = {}
            operations = (
                (
                    "weekly_lineup",
                    _lineup,
                    (service, acquire.snapshot, acquire.requesting_team_id),
                ),
                ("acquisition", discover_acquisitions, (service, acquire)),
                ("trade", discover_trades, (service, trade)),
                ("mixed_plan", inspect_plan, (service, plan)),
            )
            for pass_name in ("first_after_preflight", "same_process_repeat"):
                for name, call, args in operations:
                    check()
                    if service.dependencies.store is not store:
                        raise GateRejected(
                            "The executing snapshot store was substituted."
                        )
                    store.check_seal()
                    result = call(*args)
                    store.check_seal()
                    check()
                    payload = to_jsonable_python(result)
                    digest = _digest(payload)
                    incomplete = (
                        payload.get("stop_reason", "complete") != "complete"
                        or payload.get("complete") is False
                    )
                    expected = first.setdefault(name, digest)
                    flush_records()
                    emit(
                        {
                            "contract": CONTRACT,
                            "stage": "observation",
                            "pass": pass_name,
                            "workflow": name,
                            "result_sha256": digest,
                            "incomplete": incomplete,
                            "cache_scope": "existing request-local behavior; no cross-request cache introduced",
                            "result": payload,
                        }
                    )
                    if expected != digest:
                        raise GateStopped(
                            f"Exact comparison diverged at {name}; inspect both observations."
                        )
                    if (
                        payload.get("stop_reason") == "time_limit"
                        or payload.get("complete") is False
                    ):
                        raise GateStopped(
                            f"{name} ran out of time or was blocked; the pair is incomplete."
                        )
            status = "complete"
    except KeyboardInterrupt:
        status = "cancelled"
    except GateStopped as exc:
        status = "stopped"
        emit({"contract": CONTRACT, "stage": "stop", "reason": str(exc)})
    except (
        GateRejected,
        ApplicationServiceError,
        SnapshotStoreError,
        sqlite3.Error,
    ) as exc:
        status = "rejected"
        emit({"contract": CONTRACT, "stage": "rejection", "reason": str(exc)})
    except (ValueError, OSError) as exc:
        status = "failed"
        emit({"contract": CONTRACT, "stage": "failure", "reason": str(exc)})
    finally:
        flush_records()
        emit(
            {
                "contract": CONTRACT,
                "stage": "session",
                "status": status,
                "simulation_paths": 0,
                "analytical_submissions": 0,
                "wall_ns": perf_counter_ns() - started,
                "process_cpu_ns": process_time_ns() - cpu,
                **_resources(),
            }
        )
    return status


def _read_manifest(path):
    with path.open("rb") as stream:
        content = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(content) > MAX_MANIFEST_BYTES:
        raise GateRejected("Manifest exceeds the input ceiling.")
    return GateManifest.model_validate_json(content)


def _verify_build(expected):
    root = Path(__file__).resolve().parents[3]
    common = ["git", "--no-optional-locks", "-C", str(root)]
    try:
        revision = subprocess.check_output(
            [*common, "rev-parse", "HEAD"], text=True, timeout=5
        ).strip()
        dirty = subprocess.check_output(
            [
                *common,
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                "src",
                "pyproject.toml",
            ],
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GateRejected("Could not verify the local Git revision.") from exc
    if revision != expected or dirty:
        raise GateRejected("Use the exact clean revision from the manifest.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--store",
        type=Path,
        required=True,
        help="Sealed read-only snapshot database copy.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Private pinned configuration JSON.",
    )
    parser.add_argument(
        "--execute", action="store_true", help="Explicitly execute one paired session."
    )
    parser.add_argument(
        "--accept-preflight", help="Exact SHA-256 from the preflight-only output."
    )
    parser.add_argument(
        "--cancel-file", type=Path, help="Stop cooperatively when this path exists."
    )
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.execute != bool(args.accept_preflight):
        parser.error("Use --execute and --accept-preflight together.")
    if args.worker and os.environ.get("FANTASYOS_GATE_SUPERVISED") != "1":
        parser.error("The worker requires the supervised launcher.")
    try:
        manifest = _read_manifest(args.manifest)
        if args.worker:
            service = ApplicationService(
                ApplicationDependencies(
                    ReadOnlySnapshotStore(args.store),
                    build_revision=manifest.build_revision,
                )
            )
            status = run_gate(
                service,
                manifest,
                accepted=args.accept_preflight,
                stop=args.cancel_file.exists if args.cancel_file else None,
            )
            return 0 if status in ("complete", "preflight_only") else 2
        _verify_build(manifest.build_revision)
        command = [
            sys.executable,
            "-u",
            "-m",
            __name__
            if __name__ != "__main__"
            else "fantasy_football.app.representative_gate",
            *(sys.argv[1:] if argv is None else argv),
            "--worker",
        ]
        with subprocess.Popen(
            command, env={**os.environ, "FANTASYOS_GATE_SUPERVISED": "1"}
        ) as worker:
            try:
                return worker.wait(timeout=MAX_SECONDS)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                worker.kill()
                worker.wait()
                _emit(
                    {
                        "contract": CONTRACT,
                        "stage": "supervisor",
                        "status": "deadline"
                        if isinstance(exc, subprocess.TimeoutExpired)
                        else "interrupted",
                        "worker_terminated": True,
                        "coverage": "incomplete",
                        "simulation_paths": 0,
                        "analytical_submissions": 0,
                    }
                )
                return 2
    except (GateRejected, ValidationError, OSError) as exc:
        _emit({"contract": CONTRACT, "stage": "launcher_rejection", "reason": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
