"""Explicit offline admission of prospective research checkpoints and revisions.

The capture service remains disabled by default. External evidence review and
operator authorization are inputs, never inferred from a local record.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from fantasy_football.live_evidence_capture import verify_capture


def identity(value):
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return hashlib.sha256(raw).hexdigest(), raw


def utc(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError("UTC timestamp required")
    return parsed


def digest_text(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value)
    )


def checkpoint(schedule, scope, game_id=None):
    """Exact reviewed schedule revision and predeclared weekly/game cutoff."""
    if (
        scope not in ("weekly", "game")
        or not isinstance(schedule.get("season"), int)
        or schedule["season"] < 2027
        or not isinstance(schedule.get("week"), int)
        or not 1 <= schedule["week"] <= 18
        or not digest_text(schedule.get("source_sha256"))
        or not schedule.get("review_reference")
    ):
        raise ValueError("Unreviewed schedule or unsupported checkpoint")
    games = schedule.get("games", [])
    if not games or len({g["game_id"] for g in games}) != len(games):
        raise ValueError("Missing or duplicate scheduled game")
    if any(
        not g["game_id"] or not g["home"] or not g["away"] or g["home"] == g["away"]
        for g in games
    ):
        raise ValueError("Invalid game affiliation")
    if scope == "weekly" and game_id is not None:
        raise ValueError("Weekly checkpoint cannot name a single game")
    selected = (
        games if scope == "weekly" else [g for g in games if g["game_id"] == game_id]
    )
    if not selected:
        raise ValueError("Unknown game")
    kickoff = min(utc(g["kickoff_utc"]) for g in selected)
    cutoff = kickoff - timedelta(minutes=60 if scope == "weekly" else 30)
    if utc(schedule["observed_at_utc"]) >= cutoff or not schedule.get(
        "rights_reference"
    ):
        raise ValueError("Late or unreviewed schedule vintage")
    return {
        "version": "prospective-checkpoint-v1",
        "schedule": schedule,
        "scope": scope,
        "game_ids": [g["game_id"] for g in selected],
        "cutoff_utc": cutoff.isoformat(),
    }


class ResearchLedger:
    def __init__(self, root: Path, *, private_root: Path):
        self.root = root.resolve()
        private = private_root.resolve()
        if self.root == private or not self.root.is_relative_to(private):
            raise ValueError("Ledger requires an isolated private output directory")

    def _store(self, kind, raw):
        sha = hashlib.sha256(raw).hexdigest()
        directory = self.root / kind
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / sha
        if path.exists():
            if path.read_bytes() != raw:
                raise ValueError("Immutable evidence digest mismatch")
            return sha
        with NamedTemporaryFile(dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != raw:
                    raise ValueError("Immutable evidence digest mismatch")
        finally:
            temporary.unlink(missing_ok=True)
        return sha

    def _read(self, kind, sha):
        if not digest_text(sha):
            raise ValueError("Invalid evidence digest")
        raw = (self.root / kind / sha).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("Stored evidence changed")
        return json.loads(raw)

    def admit_forecast(
        self,
        registration,
        capture_bytes: bytes,
        enrollment,
        forecast,
        *,
        schedule_bytes: bytes,
        enrollment_bytes: bytes,
        authorization,
    ):
        """Persist only an explicitly authorized, complete externally reviewed checkpoint."""
        key, _ = identity(registration)
        if authorization != {
            "scope": "one_saved_prospective_checkpoint",
            "checkpoint_sha256": key,
            "capture_sha256": hashlib.sha256(capture_bytes).hexdigest(),
            "enrollment_sha256": identity(enrollment)[0],
            "forecast_sha256": identity(forecast)[0],
        }:
            raise ValueError("Explicit checkpoint authorization required")
        expected = checkpoint(
            registration["schedule"],
            registration["scope"],
            registration["game_ids"][0] if registration["scope"] == "game" else None,
        )
        if registration != expected:
            raise ValueError("Registration identity differs")
        if hashlib.sha256(schedule_bytes).hexdigest() != registration["schedule"][
            "source_sha256"
        ] or hashlib.sha256(enrollment_bytes).hexdigest() != enrollment.get(
            "source_sha256"
        ):
            raise ValueError("Raw reviewed evidence digest mismatch")
        capture = json.loads(
            gzip.decompress(capture_bytes)
            if capture_bytes[:2] == b"\x1f\x8b"
            else capture_bytes
        )
        started, finished = verify_capture(capture)
        cutoff = utc(registration["cutoff_utc"])
        if (
            finished >= cutoff
            or started >= cutoff
            or capture["season"] != registration["schedule"]["season"]
            or capture["target_scoring_week"] != registration["schedule"]["week"]
        ):
            raise ValueError("Late or mismatched capture")
        capture_sha = hashlib.sha256(capture_bytes).hexdigest()
        if (
            not enrollment.get("rights_reference")
            or not enrollment.get("review_reference")
            or not digest_text(enrollment.get("source_sha256"))
            or utc(enrollment["observed_at_utc"]) >= cutoff
            or enrollment.get("checkpoint_sha256") != key
        ):
            raise ValueError("Unreviewed or late enrollment")
        selected = {
            g["game_id"]: g
            for g in registration["schedule"]["games"]
            if g["game_id"] in registration["game_ids"]
        }
        expected_teams = {
            (gid, g[side]) for gid, g in selected.items() for side in ("home", "away")
        }
        declared = [tuple(t) for t in enrollment["complete_game_teams"]]
        members = enrollment["members"]
        if len(declared) != len(set(declared)) or set(declared) != expected_teams:
            raise ValueError("Incomplete team enrollment declaration")
        keys = [(r["game_id"], r["player_id"]) for r in members]
        if (
            len(keys) != len(set(keys))
            or {(r["game_id"], r["team"]) for r in members} != expected_teams
            or any(not r["player_id"] or not r.get("position") for r in members)
        ):
            raise ValueError("Conflicting or incomplete player enrollment")
        enrollment_sha, _ = identity(enrollment)
        if (
            forecast.get("capture_sha256") != capture_sha
            or forecast.get("enrollment_sha256") != enrollment_sha
            or forecast.get("checkpoint_sha256") != key
            or forecast.get("league_id") != capture["league_id"]
            or forecast.get("season") != capture["season"]
            or forecast.get("week") != capture["target_scoring_week"]
            or forecast.get("horizon") != registration["scope"]
            or not forecast.get("provider")
            or forecast.get("capture_population_reviewed") is not True
            or not forecast.get("review_reference")
            or not digest_text(forecast.get("canonical_sha256"))
            or not digest_text(forecast.get("rules_sha256"))
            or not digest_text(forecast.get("model_sha256"))
            or not digest_text(forecast.get("build_sha256"))
            or utc(forecast["frozen_at_utc"]) >= cutoff
            or utc(forecast["frozen_at_utc"])
            < max(finished, utc(enrollment["observed_at_utc"]))
        ):
            raise ValueError("Unreviewed forecast provenance or cutoff")
        predictions = forecast["predictions"]
        pkeys = [(r["game_id"], r["player_id"]) for r in predictions]
        if (
            len(pkeys) != len(set(pkeys))
            or set(pkeys) != set(keys)
            or any(
                r.get("disposition") not in ("present", "missing", "unsupported")
                or (r["disposition"] == "present") != (r.get("projection") is not None)
                or (
                    r["disposition"] == "present"
                    and (
                        type(r["projection"]) not in (int, float)
                        or not math.isfinite(r["projection"])
                    )
                )
                for r in predictions
            )
        ):
            raise ValueError("Forecast population or missingness mismatch")
        # Raw and derived records are immutable; only the final receipt establishes admission.
        self._store("pregame/raw", capture_bytes)
        self._store("pregame/raw", schedule_bytes)
        self._store("pregame/raw", enrollment_bytes)
        for kind, value in (
            ("pregame/registrations", registration),
            ("pregame/enrollment", enrollment),
            ("pregame/forecasts", forecast),
        ):
            self._store(kind, identity(value)[1])
        receipt = {
            "checkpoint_sha256": key,
            "capture_sha256": capture_sha,
            "enrollment_sha256": enrollment_sha,
            "forecast_sha256": identity(forecast)[0],
            "population": len(keys),
            "authorization": authorization,
        }
        return self._store("pregame/receipts", identity(receipt)[1])

    def retain_settlement(
        self, forecast_receipt_sha, outcome, *, outcome_bytes: bytes, authorization
    ):
        if authorization != {
            "scope": "one_protected_settlement_revision",
            "forecast_receipt_sha256": forecast_receipt_sha,
            "outcome_sha256": identity(outcome)[0],
        }:
            raise ValueError("Explicit settlement authorization required")
        receipt = self._read("pregame/receipts", forecast_receipt_sha)
        enrollment = self._read("pregame/enrollment", receipt["enrollment_sha256"])
        registration = self._read("pregame/registrations", receipt["checkpoint_sha256"])
        forecast = self._read("pregame/forecasts", receipt["forecast_sha256"])
        if (
            outcome.get("forecast_receipt_sha256") != forecast_receipt_sha
            or outcome.get("rules_sha256") != forecast["rules_sha256"]
            or not outcome.get("review_reference")
            or not digest_text(outcome.get("source_sha256"))
            or hashlib.sha256(outcome_bytes).hexdigest() != outcome.get("source_sha256")
        ):
            raise ValueError("Unreviewed outcome identity")
        cutoff = utc(registration["cutoff_utc"])
        observed = utc(outcome["observed_at_utc"])
        kickoffs = outcome["actual_kickoffs_utc"]
        settled = outcome["settled_at_utc"]
        if set(settled) != set(kickoffs) or any(
            not utc(kickoffs[g]) < utc(settled[g]) <= observed for g in kickoffs
        ):
            raise ValueError("Final settlement observation required")
        if set(kickoffs) != set(registration["game_ids"]) or any(
            utc(v) <= cutoff or utc(v) >= observed for v in kickoffs.values()
        ):
            raise ValueError(
                "Rescheduled kickoff or settlement timing invalidates checkpoint"
            )
        expected = {
            (r["game_id"], r["player_id"], r["team"]) for r in enrollment["members"]
        }
        rows = outcome["labels"]
        actual = [(r["game_id"], r["player_id"], r["team"]) for r in rows]
        if (
            len(actual) != len(set(actual))
            or set(actual) != expected
            or any(
                r.get("state")
                not in ("played", "inactive", "dressed_unused", "unresolved")
                for r in rows
            )
        ):
            raise ValueError("Settlement enrollment mismatch")
        if any(
            r.get("state") == "unresolved" and r.get("opportunities") is not None
            for r in rows
        ):
            raise ValueError("Unresolved outcome cannot imply opportunities")
        for r in rows:
            counts = r.get("opportunities")
            if counts is not None and (
                not isinstance(counts, list)
                or len(counts) != 3
                or any(type(v) is not int or v < 0 for v in counts)
                or (r["state"] in ("inactive", "dressed_unused") and any(counts))
            ):
                raise ValueError("Invalid explicit opportunity evidence")
        for row in rows:
            stats = row.get("stat_components")
            points = row.get("actual_fantasy_points")
            if stats is not None and (
                not isinstance(stats, dict)
                or any(
                    not isinstance(name, str)
                    or not name
                    or (value is not None and type(value) is not int)
                    for name, value in stats.items()
                )
            ):
                raise ValueError("Invalid explicit statistical components")
            if points is not None and (
                type(points) not in (int, float) or not math.isfinite(points)
            ):
                raise ValueError("Invalid settled fantasy score")
            if row["state"] == "unresolved" and (
                stats is not None or points is not None
            ):
                raise ValueError("Unresolved outcome cannot imply production")
        previous = outcome.get("previous_sha256")
        if previous:
            old = self._read("protected/outcomes", previous)
            if (
                old["forecast_receipt_sha256"] != forecast_receipt_sha
                or utc(old["observed_at_utc"]) >= observed
            ):
                raise ValueError("Invalid outcome revision lineage")
        self._store("protected/raw", outcome_bytes)
        return self._store("protected/outcomes", identity(outcome)[1])

    def read_protected(self, sha, *, authorization):
        if authorization != {
            "scope": "reviewed_protected_readout",
            "outcome_sha256": sha,
        }:
            raise ValueError("Protected readout requires separate authorization")
        return self._read("protected/outcomes", sha)


def main():
    """Offline saved-evidence entry point; never contacts a source or schedules work."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    sub = parser.add_subparsers(dest="mode", required=True)
    admit = sub.add_parser("admit-saved")
    for label in (
        "registration",
        "capture",
        "schedule-source",
        "enrollment",
        "enrollment-source",
        "forecast",
        "authorization",
    ):
        admit.add_argument("--" + label, type=Path, required=True)
    settle = sub.add_parser("retain-settlement")
    settle.add_argument("--forecast-receipt", required=True)
    for label in ("outcome", "outcome-source", "authorization"):
        settle.add_argument("--" + label, type=Path, required=True)
    args = parser.parse_args()
    ledger = ResearchLedger(args.output, private_root=Path.cwd() / "outputs")

    def read(p):
        return json.loads(p.read_bytes())

    if args.mode == "admit-saved":
        result = ledger.admit_forecast(
            read(args.registration),
            args.capture.read_bytes(),
            read(args.enrollment),
            read(args.forecast),
            schedule_bytes=args.schedule_source.read_bytes(),
            enrollment_bytes=args.enrollment_source.read_bytes(),
            authorization=read(args.authorization),
        )
    else:
        result = ledger.retain_settlement(
            args.forecast_receipt,
            read(args.outcome),
            outcome_bytes=args.outcome_source.read_bytes(),
            authorization=read(args.authorization),
        )
    print(result)


if __name__ == "__main__":
    main()
