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
from fantasy_football.prospective_commitment import TrustedAuthority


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
    def __init__(
        self,
        root: Path,
        *,
        private_root: Path,
        authority: TrustedAuthority | None = None,
    ):
        self.authority = authority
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

    def _check_registration(self, proof, forecast, registration):
        """The operator pins the signed series independently of any forecast."""
        authority = self.authority
        series = proof.get("registration")
        if authority is None or not isinstance(series, dict):
            raise ValueError("Independently pinned signed series required")
        digest, raw = identity(series)
        expected = {
            "version": "evaluation-series-v1",
            "authority_id": authority.authority_id,
            "series_id": authority.series_id,
            "registered_at_utc": authority.registered_at_utc,
            "selection_policy": authority.selection_policy,
            "league_id": forecast["league_id"],
            "season": forecast["season"],
            "provider": forecast["provider"],
            "horizon": forecast["horizon"],
            "scope": registration["scope"],
            "population_protocol_sha256": series.get("population_protocol_sha256"),
        }
        statement = proof["statement"]
        if (
            raw != identity(expected)[1]
            or digest != authority.registration_sha256
            or not digest_text(series.get("population_protocol_sha256"))
            or statement.get("registration_sha256") != digest
            or not utc(authority.registered_at_utc)
            < utc(forecast["frozen_at_utc"])
            <= utc(statement["verified_at_utc"])
            <= utc(statement["observed_at_utc"])
            < utc(registration["cutoff_utc"])
        ):
            raise ValueError(
                "Series differs from independently pinned pre-cutoff registration"
            )
        authority.verify(raw, proof.get("registration_signature"))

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
        commitment=None,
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
        if self.authority is None or commitment is None:
            raise ValueError("Trusted pre-cutoff commitment required")
        statement = commitment["statement"]
        review = commitment["source_verification"]
        if review != {
            "capture_sha256": capture_sha,
            "enrollment_sha256": enrollment_sha,
            "canonical_sha256": forecast["canonical_sha256"],
            "rules_sha256": forecast["rules_sha256"],
            "population_verified": True,
            "raw_sources_verified": True,
        } or identity(review)[0] != statement.get("source_verification_sha256"):
            raise ValueError(
                "Independent source verification does not match forecast evidence"
            )
        slot_identity = {
            "league_id": forecast["league_id"],
            "season": forecast["season"],
            "week": forecast["week"],
            "scope": registration["scope"],
            "game_ids": sorted(registration["game_ids"]),
            "provider": forecast["provider"],
            "series_id": self.authority.series_id,
        }
        slot, _ = identity(slot_identity)
        expected_statement = {
            "authority_id": self.authority.authority_id,
            "version": "prospective-final-commitment-v2",
            "registration_sha256": self.authority.registration_sha256,
            "selection_policy": self.authority.selection_policy,
            "registered_at_utc": self.authority.registered_at_utc,
            "slot_sha256": slot,
            "series_id": self.authority.series_id,
            "checkpoint_sha256": key,
            "capture_sha256": capture_sha,
            "enrollment_sha256": enrollment_sha,
            "forecast_sha256": identity(forecast)[0],
            "canonical_sha256": forecast["canonical_sha256"],
            "rules_sha256": forecast["rules_sha256"],
            "model_sha256": forecast["model_sha256"],
            "build_sha256": forecast["build_sha256"],
            "source_verification_sha256": statement.get("source_verification_sha256"),
            "verified_at_utc": statement.get("verified_at_utc"),
            "observed_at_utc": statement.get("observed_at_utc"),
        }
        if (
            statement != expected_statement
            or not statement.get("series_id")
            or self.authority.selection_policy != "single_final_pre_cutoff_commitment"
            or utc(self.authority.registered_at_utc) >= utc(forecast["frozen_at_utc"])
            or not digest_text(statement.get("source_verification_sha256"))
            or not utc(forecast["frozen_at_utc"])
            <= utc(statement["verified_at_utc"])
            <= utc(statement["observed_at_utc"])
            < cutoff
        ):
            raise ValueError(
                "Commitment does not bind the exact reviewed pre-cutoff evidence"
            )
        self._check_registration(commitment, forecast, registration)
        self.authority.verify(identity(statement)[1], commitment["signature"])
        commitment_sha, commitment_raw = identity(commitment)
        # A trusted authority attests to the unique final selection. Local repeats
        # are idempotent; competing signed commitments suspend protected readout.
        self._store("pregame/commitments", commitment_raw)
        selection = {
            "slot_sha256": slot,
            "commitment_sha256": commitment_sha,
            "forecast_sha256": identity(forecast)[0],
        }
        self._claim_slot(slot, selection)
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
            "slot_sha256": slot,
            "commitment_sha256": commitment_sha,
        }
        return self._store("pregame/receipts", identity(receipt)[1])

    def _claim_slot(self, slot, value):
        directory = self.root / "pregame/slots"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / slot
        _, raw = identity(value)
        with NamedTemporaryFile(dir=directory, delete=False) as file:
            temporary = Path(file.name)
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        try:
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != raw:
                    self._store(f"pregame/conflicts/{slot[:16]}", raw)
                    raise ValueError("Conflicting final forecast commitment")
        finally:
            temporary.unlink(missing_ok=True)
        if (self.root / "pregame/conflicts" / slot[:16]).exists():
            raise ValueError("Unresolved forecast commitment conflict")

    def _require_committed(self, receipt):
        if not digest_text(receipt.get("slot_sha256")) or not digest_text(
            receipt.get("commitment_sha256")
        ):
            raise ValueError("Unverified imported prospective receipt")
        slot = receipt["slot_sha256"]
        if (self.root / "pregame/conflicts" / slot[:16]).exists():
            raise ValueError("Unresolved forecast commitment conflict")
        selection = json.loads((self.root / "pregame/slots" / slot).read_bytes())
        if selection != {
            "slot_sha256": slot,
            "commitment_sha256": receipt["commitment_sha256"],
            "forecast_sha256": receipt["forecast_sha256"],
        }:
            raise ValueError("Forecast selection differs from committed slot")
        if self.authority is None:
            raise ValueError("Trusted authority required")
        proof = self._read("pregame/commitments", receipt["commitment_sha256"])
        statement = proof["statement"]
        if (
            statement.get("version") != "prospective-final-commitment-v2"
            or statement.get("authority_id") != self.authority.authority_id
            or statement.get("series_id") != self.authority.series_id
            or statement.get("registered_at_utc") != self.authority.registered_at_utc
            or statement.get("selection_policy") != self.authority.selection_policy
            or self.authority.selection_policy != "single_final_pre_cutoff_commitment"
            or any(
                statement.get(field) != receipt.get(field)
                for field in (
                    "slot_sha256",
                    "checkpoint_sha256",
                    "capture_sha256",
                    "enrollment_sha256",
                    "forecast_sha256",
                )
            )
            or identity(proof["source_verification"])[0]
            != statement.get("source_verification_sha256")
        ):
            raise ValueError("Committed evidence identity mismatch")
        self._check_registration(
            proof,
            self._read("pregame/forecasts", receipt["forecast_sha256"]),
            self._read("pregame/registrations", receipt["checkpoint_sha256"]),
        )
        self.authority.verify(identity(statement)[1], proof["signature"])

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
        self._require_committed(receipt)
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
            if row["state"] in ("inactive", "dressed_unused") and (
                (stats is not None and any(v not in (None, 0) for v in stats.values()))
                or points not in (None, 0)
            ):
                raise ValueError("Nonparticipation contradicts production evidence")
            if row["state"] == "unresolved" and (
                stats is not None or points is not None
            ):
                raise ValueError("Unresolved outcome cannot imply production")
        previous = outcome.get("previous_sha256")
        if previous is not None:
            old = self._read("protected/outcomes", previous)
            if (
                old["forecast_receipt_sha256"] != forecast_receipt_sha
                or utc(old["observed_at_utc"]) >= observed
            ):
                raise ValueError("Invalid outcome revision lineage")
        self._store("protected/raw", outcome_bytes)
        sha = self._store("protected/outcomes", identity(outcome)[1])
        self._store(
            f"protected/lineage/{forecast_receipt_sha[:16]}",
            identity(
                {
                    "forecast_receipt_sha256": forecast_receipt_sha,
                    "sha256": sha,
                    "previous_sha256": previous,
                }
            )[1],
        )
        return sha

    def read_protected(self, sha, *, authorization):
        if authorization != {
            "scope": "reviewed_protected_readout",
            "outcome_sha256": sha,
        }:
            raise ValueError("Protected readout requires separate authorization")
        outcome = self._read("protected/outcomes", sha)
        receipt_sha = outcome["forecast_receipt_sha256"]
        receipt = self._read("pregame/receipts", receipt_sha)
        self._require_committed(receipt)
        path = self.root / "protected/lineage" / receipt_sha[:16]
        links = [
            self._read(f"protected/lineage/{receipt_sha[:16]}", p.name)
            for p in path.iterdir()
            if digest_text(p.name)
        ]
        links = [r for r in links if r.get("forecast_receipt_sha256") == receipt_sha]
        identities = {r["sha256"] for r in links}
        parents = [r["previous_sha256"] for r in links]
        heads = identities - set(parents)
        if (
            parents.count(None) != 1
            or len(links) != len(identities)
            or not set(parents) <= identities | {None}
            or len(parents) != len(set(parents))
            or heads != {sha}
        ):
            raise ValueError("Unresolved settlement conflict or nonterminal revision")
        cursor = sha
        chain = {link["sha256"]: link["previous_sha256"] for link in links}
        while cursor is not None:
            if cursor not in chain:
                raise ValueError("Broken settlement revision chain")
            parent = chain.pop(cursor)
            record = self._read("protected/outcomes", cursor)
            if (
                record.get("previous_sha256") != parent
                or record["forecast_receipt_sha256"] != receipt_sha
            ):
                raise ValueError("Broken settlement revision chain")
            cursor = parent
        if chain:
            raise ValueError("Disconnected settlement revision chain")
        return outcome


def main():
    """Offline saved-evidence entry point; never contacts a source or schedules work."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trust-config", type=Path, required=True)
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
        "commitment",
    ):
        admit.add_argument("--" + label, type=Path, required=True)
    settle = sub.add_parser("retain-settlement")
    settle.add_argument("--forecast-receipt", required=True)
    for label in ("outcome", "outcome-source", "authorization"):
        settle.add_argument("--" + label, type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.trust_config.read_bytes())
    authority = TrustedAuthority(
        config["authority_id"],
        Path(config["public_key"]),
        config["public_key_sha256"],
        Path(config["openssl"]),
        config["openssl_sha256"],
        config["series_id"],
        config["selection_policy"],
        config["registered_at_utc"],
        config["registration_sha256"],
    )
    ledger = ResearchLedger(
        args.output, private_root=Path.cwd() / "outputs", authority=authority
    )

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
            commitment=read(args.commitment),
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
