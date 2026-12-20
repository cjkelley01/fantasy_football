"""Create and verify stopped-service SQLite recovery pairs for private local use."""

import argparse
import json
import shutil
import sqlite3
from contextlib import closing
from hashlib import file_digest
from pathlib import Path

_FILES = ("fantasy_football.sqlite3", "fantasy_football.runs.sqlite3")
_MANIFEST = "recovery-manifest.json"
_REQUIRED_TABLES = (
    {"snapshots", "canonical_documents", "raw_responses"},
    {"runs", "application_lease"},
)


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _reader(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(
        f"{path.resolve(strict=True).as_uri()}?mode=ro", uri=True, timeout=0
    )


def _check_store(connection: sqlite3.Connection, index: int) -> None:
    tables = {
        name
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_schema WHERE type='table'"
        )
    }
    if not _REQUIRED_TABLES[index] <= tables:
        raise ValueError(f"{_FILES[index]} does not have the expected store schema.")
    if index == 1 and (
        connection.execute("SELECT 1 FROM application_lease LIMIT 1").fetchone()
        or connection.execute(
            "SELECT 1 FROM runs WHERE status IN ('queued','running','cancel_requested') LIMIT 1"
        ).fetchone()
    ):
        raise ValueError(
            "Run store has a lease or unfinished work. Verify supervised shutdown first."
        )


def _check_pair(snapshots: sqlite3.Connection, runs: sqlite3.Connection) -> None:
    source_ids = {
        row[0] for row in snapshots.execute("SELECT snapshot_id FROM snapshots")
    }
    run_sources = {
        row[0] for row in runs.execute("SELECT DISTINCT snapshot_id FROM runs")
    }
    if not run_sources <= source_ids:
        raise ValueError("The run store refers to snapshots outside the supplied pair.")


def _verify_file(path: Path, index: int) -> None:
    if path.is_symlink() or any(
        Path(f"{path}{suffix}").exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError(f"{path.name} is not a standalone recovery file.")
    with closing(_reader(path)) as connection:
        _check_store(connection, index)
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError(f"{path.name} failed SQLite integrity verification.")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError(f"{path.name} failed foreign key verification.")


def _seal(dest: Path, digests: dict[str, str]) -> None:
    with (dest / _MANIFEST).open("x", encoding="utf-8") as stream:
        json.dump({"version": 1, "sha256": digests}, stream, indent=2)


def prepare_backup(snapshot: Path, runs: Path, dest: Path) -> None:
    """Copy a stopped service's complete SQLite stores into a new directory."""
    if snapshot.samefile(runs):
        raise ValueError("Snapshot and run stores must be separate files.")
    with closing(_reader(snapshot)) as snapshots, closing(_reader(runs)) as run_db:
        for index, source in enumerate((snapshots, run_db)):
            source.execute("BEGIN")
            _check_store(source, index)
        _check_pair(snapshots, run_db)
        dest.mkdir()
        digests = {}
        for index, source in enumerate((snapshots, run_db)):
            target = dest / _FILES[index]
            with closing(sqlite3.connect(target, timeout=0)) as copy:
                source.backup(copy, pages=256, progress=_check_backup_step)
                if copy.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                    raise ValueError(f"{target.name} could not be made standalone.")
            _verify_file(target, index)
            digests[target.name] = _digest(target)
        _seal(dest, digests)


def _check_backup_step(status: int, _remaining: int, _total: int) -> None:
    if status not in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE):
        raise ValueError(f"SQLite backup did not complete cleanly (status {status}).")


def verify_backup(backup: Path) -> dict[str, str]:
    record = json.loads((backup / _MANIFEST).read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("version") != 1:
        raise ValueError("Unsupported recovery manifest.")
    digests = record.get("sha256")
    if not isinstance(digests, dict) or set(digests) != set(_FILES):
        raise ValueError("Recovery manifest does not identify the complete store pair.")
    for index, name in enumerate(_FILES):
        _verify_file(backup / name, index)
        if _digest(backup / name) != digests[name]:
            raise ValueError(f"{name} does not match the recovery manifest.")
    with (
        closing(_reader(backup / _FILES[0])) as snapshots,
        closing(_reader(backup / _FILES[1])) as runs,
    ):
        _check_pair(snapshots, runs)
    return digests


def stage_restore(backup: Path, dest: Path) -> None:
    """Restore to a new isolated directory and leave the original stores intact."""
    digests = verify_backup(backup)
    dest.mkdir()
    for index, name in enumerate(_FILES):
        target = dest / name
        with (backup / name).open("rb") as source, target.open("xb") as copy:
            shutil.copyfileobj(source, copy)
        _verify_file(target, index)
        if _digest(target) != digests[name]:
            raise ValueError(f"{name} changed during staging.")
    _seal(dest, digests)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    backup = commands.add_parser("backup")
    backup.add_argument("snapshot", type=Path)
    backup.add_argument("runs", type=Path)
    backup.add_argument("destination", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("backup", type=Path)
    restore = commands.add_parser("stage-restore")
    restore.add_argument("backup", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.operation == "backup":
            prepare_backup(args.snapshot, args.runs, args.destination)
        elif args.operation == "verify":
            verify_backup(args.backup)
        else:
            stage_restore(args.backup, args.destination)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Recovery check failed: {exc}\n")
    print(f"Local recovery {args.operation} completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
