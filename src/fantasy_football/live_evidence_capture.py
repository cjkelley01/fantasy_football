"""Collect one scoring week's ESPN evidence without publishing a snapshot."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import zlib
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fantasy_football.config import load_settings
from fantasy_football.espn_adapter import (
    LEAGUE_VIEWS,
    PRO_SCHEDULE_VIEW,
    League,
    _raw_json_bytes,
    _retrieve_nfl_scoreboard,
    _retrieve_player_pages,
    capture_response,
    request_with_retries,
)


def collect_week(settings, week: int) -> dict:
    started = datetime.now(timezone.utc)
    credentials = settings.credentials
    request = League(
        league_id=settings.league_id, year=settings.season, fetch_league=False,
        espn_s2=credentials.espn_s2 if credentials else None,
        swid=credentials.swid if credentials else None,
    ).espn_request

    def collect(get, source_id, request_type, endpoint, view):
        return capture_response(
            request_with_retries(get, context=request_type, max_retries=1),
            source_id=source_id, request_type=request_type, endpoint=endpoint,
            view=view, parameters=(),
        )

    views = ",".join(LEAGUE_VIEWS)
    initial = collect(request.get_league, "league-initial", "league_initial", request.LEAGUE_ENDPOINT, views)
    periods = initial.payload["settings"]["scheduleSettings"]["matchupPeriods"]
    matches = [period for period, weeks in periods.items() if week in weeks]
    if len(matches) != 1:
        raise ValueError("Target scoring week does not identify one configured fantasy matchup period.")
    pages = _retrieve_player_pages(request, week=week, role="evidence", page_size=250, max_retries=1)
    schedule = collect(request.get_pro_schedule, "nfl-schedule", "nfl_schedule", request.ENDPOINT, PRO_SCHEDULE_VIEW)
    scoreboard = _retrieve_nfl_scoreboard(
        season=settings.season, week=week, max_retries=1, source_id="nfl-scoreboard",
    )
    final = collect(request.get_league, "league-reconciliation", "league_reconciliation", request.LEAGUE_ENDPOINT, views)
    sources = [initial, *(page.response for page in pages), schedule, scoreboard, final]
    return {
        "schema": "war_room_live_evidence_v1",
        "league_id": settings.league_id,
        "season": settings.season,
        "target_scoring_week": week,
        "target_matchup_period": matches[0],
        "current_scoring_week_at_start": initial.payload.get("scoringPeriodId"),
        "current_scoring_week_at_finish": final.payload.get("scoringPeriodId"),
        "retrieval_started_at_utc": started.isoformat(),
        "retrieval_finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": [
            dict(asdict(source), retrieved_at_utc=source.retrieved_at_utc.isoformat())
            for source in sources
        ],
    }


def write_capture(evidence: dict, output_root: Path) -> Path:
    private_root = (Path.cwd() / "outputs").resolve()
    output_root = output_root.resolve()
    if output_root == private_root or not output_root.is_relative_to(private_root):
        raise ValueError("Capture directory must be a child of the ignored outputs directory.")
    output_root.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output_root, prefix=".capture-", suffix=".partial", delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(gzip.compress(_raw_json_bytes(evidence)))
        except BaseException:
            file.close()
            temporary.unlink(missing_ok=True)
            raise
    destination = output_root / (temporary.name.removeprefix(".") + ".json.gz")
    os.replace(temporary, destination)
    return destination


def verify_capture(record: dict) -> tuple[datetime, datetime]:
    """Verify the saved capture's observation interval, required roles and payload integrity."""
    if record["schema"] != "war_room_live_evidence_v1":
        raise ValueError("Unsupported capture schema.")
    required = {"league_initial", "league_reconciliation", "player_pool_evidence", "nfl_schedule", "nfl_scoreboard"}
    started = datetime.fromisoformat(record["retrieval_started_at_utc"])
    finished = datetime.fromisoformat(record["retrieval_finished_at_utc"])
    sources = record["sources"]
    if (
        started.tzinfo is None or finished.tzinfo is None or started > finished
        or not required <= {source["request_type"] for source in sources}
        or len({source["source_id"] for source in sources}) != len(sources)
    ):
        raise ValueError("Capture interval, required source roles or source IDs are invalid.")
    for source in sources:
        observed = datetime.fromisoformat(source["retrieved_at_utc"])
        digest = hashlib.sha256(_raw_json_bytes(source["payload"])).hexdigest()
        if not started <= observed <= finished or digest != source["payload_sha256"]:
            raise ValueError("Capture source time or payload digest did not verify.")
    return started, finished


def check_captures(output_root: Path, week: int, expected: list[datetime], now: datetime) -> int:
    """Report each scheduled window and reject unreadable or incomplete files."""
    starts = set()
    invalid = 0
    for file in output_root.glob("capture-*.partial.json.gz"):
        try:
            with gzip.open(file, "rt", encoding="utf-8") as stream:
                record = json.load(stream)
            if record["schema"] != "war_room_live_evidence_v1":
                raise ValueError
            if record["target_scoring_week"] != week:
                continue
            started, _ = verify_capture(record)
            starts.add(started)
        except (OSError, EOFError, ValueError, TypeError, KeyError, zlib.error):
            invalid += 1

    missed = 0
    window = timedelta(minutes=5)
    for trigger in sorted(expected):
        if any(trigger <= started < trigger + window for started in starts):
            status = "complete"
        elif now < trigger + window:
            status = "pending"
        else:
            status = "missing or failed"
            missed += 1
        print(f"{trigger.isoformat()}: {status}")
    if invalid:
        print(f"{invalid} unreadable or incomplete capture file(s).")
    return int(bool(missed or invalid))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", type=int, required=True)
    parser.add_argument("--output", type=Path, default=Path("outputs/live-evidence"))
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--check", type=datetime.fromisoformat, nargs="+", metavar="TRIGGER")
    args = parser.parse_args(argv)
    if args.week < 1:
        parser.error("scoring week must be positive")
    if args.check:
        if any(trigger.tzinfo is None for trigger in args.check):
            parser.error("trigger times must include UTC offsets")
        return check_captures(args.output, args.week, args.check, datetime.now(timezone.utc))
    try:
        write_capture(collect_week(load_settings(env_file=args.env_file), args.week), args.output)
    except Exception as exc:
        parser.exit(1, f"Evidence capture failed ({type(exc).__name__}).\n")
    print("Private ESPN evidence capture saved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
