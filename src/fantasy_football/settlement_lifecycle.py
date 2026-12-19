"""Opt-in offline settlement journal, colocated with authoritative snapshot storage."""

import gzip
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from .canonical.serialization import snapshot_to_json
from .espn_adapter import EspnSourceBundle, _raw_json_bytes, translate_bundle
from .settlement import (
    SettlementCycle,
    SettlementObservation,
    SettlementStatus,
    classify_settlement,
)
from .snapshot_store import (
    SnapshotMetadata,
    SnapshotStore,
    SnapshotStoreError,
    _utc_text,
)

_CREATE = """
CREATE TABLE IF NOT EXISTS settlement_observations_v1 (
    observation_id INTEGER PRIMARY KEY,
    league_id INTEGER NOT NULL,
    season INTEGER NOT NULL,
    scoring_week INTEGER NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    observation_sha256 TEXT,
    payloads_sha256 TEXT,
    observed_week INTEGER,
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    previous_snapshot_id TEXT REFERENCES snapshots(snapshot_id),
    candidate_sha256 TEXT,
    candidate_key TEXT,
    published_snapshot_id TEXT REFERENCES snapshots(snapshot_id)
)
"""
_CURSOR = ("unchanged", "unsettled", "reconciled_rollover", "eligible_for_publication")


class SettlementPublicationError(SnapshotStoreError):
    """A publication refusal that can be reported without exposing source data."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class CommittedPublicationUnverified(SettlementPublicationError):
    """The snapshot and receipt committed, but authoritative readback failed."""

    def __init__(self, observation_id: int, snapshot_id: str) -> None:
        self.observation_id = observation_id
        self.snapshot_id = snapshot_id
        super().__init__(
            "committed_snapshot_unverified",
            "Settlement publication committed, but snapshot verification failed.",
        )


@dataclass(frozen=True, slots=True)
class SettlementReceipt:
    observation_id: int
    status: SettlementStatus
    reason: str
    previous_snapshot_id: str | None
    candidate_sha256: str | None
    published_snapshot_id: str | None


@dataclass(frozen=True, slots=True)
class SettlementCycleReadback:
    latest: SettlementReceipt | None
    current: SettlementReceipt | None
    last_observed_at: datetime | None
    last_accepted_snapshot_id: str | None
    published_receipts: tuple[SettlementReceipt, ...]


def _receipt(row):
    return SettlementReceipt(
        row["observation_id"],
        SettlementStatus(row["status"]),
        row["reason"],
        row["previous_snapshot_id"],
        row["candidate_sha256"],
        row["published_snapshot_id"],
    )


def _head(connection, league_id, season):
    row = connection.execute(
        """SELECT snapshot_id FROM snapshots WHERE league_id=? AND season=?
           ORDER BY published_at_utc DESC, snapshot_id DESC LIMIT 1""",
        (league_id, season),
    ).fetchone()
    return row[0] if row else None


def _candidate_key(snapshot):
    # Coalesce observations with identical canonical inputs and raw source
    # identities. Ignore only observation times, never source payload digests.
    content = json.loads(snapshot_to_json(snapshot))
    for field in ("retrieval_started_at_utc", "retrieval_finished_at_utc"):
        del content[field]
    del content["validation"]["validated_at_utc"]
    for source in content["sources"]:
        del source["retrieved_at_utc"]
    return sha256(_raw_json_bytes(content)).hexdigest()


class SettlementLifecycle:
    """Persist advisory decisions and commit the exact admitted candidate on request."""

    def __init__(self, store: SnapshotStore) -> None:
        self.store = store

    def initialize(self) -> None:
        """Explicitly install the opt-in journal in an initialized snapshot store."""
        with closing(self.store._connect()) as connection, connection:
            self.store._verify_database_schema(connection)
            connection.execute(_CREATE)
            connection.execute(
                """CREATE INDEX IF NOT EXISTS settlement_cycle_v1
                   ON settlement_observations_v1(league_id, season, scoring_week, observation_id)"""
            )

    def publication_observation_id(
        self, previous_snapshot_id: str, published_snapshot_id: str
    ) -> int | None:
        """Find recorded publication lineage without initializing or writing the journal."""
        with closing(self.store._connect()) as connection:
            self.store._verify_database_schema(connection)
            if connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='settlement_observations_v1'"
            ).fetchone() is None:
                return None
            row = connection.execute(
                """SELECT observation_id FROM settlement_observations_v1
                   WHERE previous_snapshot_id=? AND published_snapshot_id=?
                   AND status='eligible_for_publication' ORDER BY observation_id LIMIT 1""",
                (previous_snapshot_id, published_snapshot_id),
            ).fetchone()
            return row["observation_id"] if row is not None else None

    def observe(
        self,
        record: dict,
        cycle: SettlementCycle,
        *,
        candidate: EspnSourceBundle | None = None,
    ) -> SettlementReceipt:
        scope = (cycle.league_id, cycle.season, cycle.scoring_week)
        with closing(self.store._connect()) as connection, connection:
            self.store._verify_database_schema(connection)
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """SELECT * FROM settlement_observations_v1
                   WHERE league_id=? AND season=? AND scoring_week=?
                   AND status IN (?, ?, ?, ?) ORDER BY observation_id DESC LIMIT 1""",
                (*scope, *_CURSOR),
            ).fetchone()
            prior = None
            if cursor:
                prior = SettlementObservation(
                    cycle,
                    datetime.fromisoformat(cursor["started_at"]),
                    datetime.fromisoformat(cursor["finished_at"]),
                    cursor["observation_sha256"],
                    cursor["payloads_sha256"],
                )
            decision = classify_settlement(
                record, cycle, prior=prior, candidate=candidate
            )
            if decision.status is SettlementStatus.DUPLICATE and candidate is not None:
                # A candidate can arrive after the latest observation was recorded.
                decision = classify_settlement(record, cycle, candidate=candidate)
            observation = decision.observation
            status, reason = decision.status, decision.reason
            key = None
            if observation is not None:
                replay = connection.execute(
                    """SELECT * FROM settlement_observations_v1
                       WHERE league_id=? AND season=? AND scoring_week=? AND observation_sha256=?
                       AND candidate_sha256 IS ? AND status=? ORDER BY observation_id LIMIT 1""",
                    (
                        *scope,
                        observation.observation_sha256,
                        decision.candidate_sha256,
                        status.value,
                    ),
                ).fetchone()
                if replay:
                    return _receipt(replay)
            if (
                cursor
                and decision.observed_week is not None
                and cursor["observed_week"] is not None
                and decision.observed_week < cursor["observed_week"]
                and status
                in {
                    SettlementStatus.ELIGIBLE,
                    SettlementStatus.UNSETTLED,
                    SettlementStatus.UNCHANGED,
                }
            ):
                status, reason = SettlementStatus.OUT_OF_ORDER, "scoring_week_regressed"
            candidate_sha = None
            if status is SettlementStatus.ELIGIBLE:
                result = translate_bundle(candidate)
                if result.report.canonical_sha256 != decision.candidate_sha256:
                    raise SnapshotStoreError(
                        "Settlement candidate changed during validation."
                    )
                candidate_sha = decision.candidate_sha256
                key = _candidate_key(result.snapshot)
            attempt = connection.execute(
                """INSERT INTO settlement_observations_v1
                   (league_id,season,scoring_week,started_at,finished_at,observation_sha256,
                    payloads_sha256,observed_week,status,reason,previous_snapshot_id,
                    candidate_sha256,candidate_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    *scope,
                    _utc_text(observation.started_at) if observation else None,
                    _utc_text(observation.finished_at) if observation else None,
                    observation.observation_sha256 if observation else None,
                    observation.payloads_sha256 if observation else None,
                    decision.observed_week,
                    status.value,
                    reason,
                    _head(connection, *scope[:2]),
                    candidate_sha,
                    key,
                ),
            ).lastrowid
            return self._receipt_for(connection, attempt)

    @staticmethod
    def _receipt_for(connection, observation_id):
        row = connection.execute(
            "SELECT * FROM settlement_observations_v1 WHERE observation_id=?",
            (observation_id,),
        ).fetchone()
        if row is None:
            raise SnapshotStoreError("Unknown settlement observation.")
        return _receipt(row)

    def get(
        self, observation_id: int, *, cycle: SettlementCycle | None = None
    ) -> SettlementReceipt:
        with closing(self.store._connect()) as connection:
            if cycle is not None:
                row = connection.execute(
                    """SELECT 1 FROM settlement_observations_v1
                       WHERE observation_id=? AND league_id=? AND season=? AND scoring_week=?""",
                    (observation_id, cycle.league_id, cycle.season, cycle.scoring_week),
                ).fetchone()
                if row is None:
                    raise SnapshotStoreError(
                        "Unknown settlement observation for the requested cycle."
                    )
            return self._receipt_for(connection, observation_id)

    def read_cycle(self, cycle: SettlementCycle) -> SettlementCycleReadback:
        """Read one coherent view of the durable scope without advancing it."""
        scope = (cycle.league_id, cycle.season, cycle.scoring_week)
        scope_sql = "league_id=? AND season=? AND scoring_week=?"
        with closing(self.store._connect()) as connection, connection:
            self.store._verify_database_schema(connection)
            connection.execute("BEGIN")
            latest = connection.execute(
                f"""SELECT * FROM settlement_observations_v1 WHERE {scope_sql}
                    ORDER BY observation_id DESC LIMIT 1""",
                scope,
            ).fetchone()
            current = connection.execute(
                f"""SELECT * FROM settlement_observations_v1 WHERE {scope_sql}
                    AND status IN (?, ?, ?, ?) ORDER BY observation_id DESC LIMIT 1""",
                (*scope, *_CURSOR),
            ).fetchone()
            published = connection.execute(
                """SELECT observation.* FROM settlement_observations_v1 AS observation
                    LEFT JOIN snapshots ON snapshots.snapshot_id=observation.published_snapshot_id
                    WHERE observation.league_id=? AND observation.season=? AND scoring_week=?
                    AND observation.published_snapshot_id IS NOT NULL
                    ORDER BY snapshots.published_at_utc DESC, snapshots.snapshot_id DESC,
                             observation.observation_id DESC""",
                scope,
            ).fetchall()
            return SettlementCycleReadback(
                latest=_receipt(latest) if latest else None,
                current=_receipt(current) if current else None,
                last_observed_at=datetime.fromisoformat(current["finished_at"])
                if current
                else None,
                last_accepted_snapshot_id=_head(connection, *scope[:2]),
                published_receipts=tuple(_receipt(row) for row in published),
            )

    def _commit_candidate(self, observation_id, result) -> str:
        with closing(self.store._connect()) as connection, connection:
            self.store._verify_database_schema(connection)
            connection.execute("BEGIN IMMEDIATE")
            receipt = self._receipt_for(connection, observation_id)
            if (
                receipt.status is not SettlementStatus.ELIGIBLE
                or receipt.candidate_sha256 != result.report.canonical_sha256
            ):
                raise SettlementPublicationError(
                    "candidate_not_eligible",
                    "Publication requires the exact eligible settlement candidate.",
                )
            prepared = self.store._prepare(
                result,
                snapshot_id=str(uuid4()),
                published_at_utc=datetime.now(UTC),
                compressor=lambda data: gzip.compress(data, compresslevel=9, mtime=0),
            )
            if receipt.published_snapshot_id:
                return receipt.published_snapshot_id
            scope = (result.snapshot.league_id, result.snapshot.season)
            head = _head(connection, *scope)
            key = _candidate_key(result.snapshot)
            same_head = (
                head
                and connection.execute(
                    """SELECT 1 FROM settlement_observations_v1
                   WHERE published_snapshot_id=? AND candidate_key=? LIMIT 1""",
                    (head, key),
                ).fetchone()
            )
            if same_head:
                snapshot_id = head
            else:
                if head != receipt.previous_snapshot_id:
                    raise SettlementPublicationError(
                        "snapshot_head_changed",
                        "Snapshot head changed after settlement validation.",
                    )
                if head:
                    head_finished = connection.execute(
                        "SELECT retrieval_finished_at_utc FROM snapshots WHERE snapshot_id=?",
                        (head,),
                    ).fetchone()[0]
                    if (
                        result.snapshot.retrieval_finished_at_utc
                        < datetime.fromisoformat(head_finished)
                    ):
                        raise SettlementPublicationError(
                            "candidate_evidence_stale",
                            "Settlement candidate predates the current snapshot evidence.",
                        )
                newer = connection.execute(
                    """SELECT 1 FROM settlement_observations_v1 AS later
                       JOIN settlement_observations_v1 AS current
                         ON current.observation_id=? AND later.league_id=current.league_id
                        AND later.season=current.season AND later.scoring_week=current.scoring_week
                       WHERE later.started_at > current.started_at
                       AND later.status IN (?, ?, ?, ?) LIMIT 1""",
                    (observation_id, *_CURSOR),
                ).fetchone()
                if newer:
                    raise SettlementPublicationError(
                        "candidate_superseded",
                        "A newer settlement observation superseded the candidate.",
                    )
                self.store._insert_prepared(connection, prepared)
                snapshot_id = prepared.metadata.snapshot_id
            connection.execute(
                "UPDATE settlement_observations_v1 SET published_snapshot_id=? WHERE observation_id=?",
                (snapshot_id, observation_id),
            )
            return snapshot_id

    def publish(
        self, observation_id: int, candidate: EspnSourceBundle
    ) -> SnapshotMetadata:
        """Atomically publish and link the receipt, then verify authoritative readback."""
        result = translate_bundle(candidate)
        snapshot_id = self._commit_candidate(observation_id, result)
        try:
            metadata = self.store.verify(snapshot_id)
            if (metadata.league_id, metadata.season) != (
                result.snapshot.league_id,
                result.snapshot.season,
            ):
                raise SnapshotStoreError(
                    "Committed snapshot does not match settlement scope."
                )
        except (SnapshotStoreError, sqlite3.Error, OSError) as exc:
            raise CommittedPublicationUnverified(observation_id, snapshot_id) from exc
        return metadata
