import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from fantasy_football import live_evidence_capture as capture
from fantasy_football.espn_adapter import PlayerPage, capture_response


def test_capture_is_private_and_complete(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    evidence = {"target_scoring_week": 14, "sources": [{"payload": {"actual": 0, "missing": None}}]}
    output = capture.write_capture(evidence, Path("outputs/live-evidence"))
    assert json.loads(gzip.decompress(output.read_bytes())) == evidence
    assert list(output.parent.iterdir()) == [output]
    assert capture.write_capture(evidence, output.parent) != output
    with pytest.raises(ValueError, match="ignored outputs"):
        capture.write_capture(evidence, Path("public"))


def test_capture_pins_player_pages_and_scoreboard_to_target_week_across_rollover(monkeypatch, tmp_path, capsys):
    calls = []
    payloads = iter({"scoringPeriodId": week, "settings": {"scheduleSettings": {
        "matchupPeriods": {"14": [14], "15": [15]},
    }}} for week in (14, 15))
    request = SimpleNamespace(LEAGUE_ENDPOINT="fixture/league", ENDPOINT="fixture/nfl",
                              get_league=lambda: next(payloads), get_pro_schedule=lambda: {})

    def source(name, role):
        return capture_response({"score": 0}, source_id=name, request_type=role,
                                endpoint="fixture", view=name, parameters=())

    def player_pages(_request, *, week, **kwargs):
        calls.append(("players", week))
        return (PlayerPage(week, 0, 250, source("player-page", "player_pool_evidence")),)

    def scoreboard(*, week, **kwargs):
        calls.append(("scoreboard", week))
        return source("scoreboard", "nfl_scoreboard")

    monkeypatch.setattr(capture, "League", lambda **kwargs: SimpleNamespace(espn_request=request))
    monkeypatch.setattr(capture, "_retrieve_player_pages", player_pages)
    monkeypatch.setattr(capture, "_retrieve_nfl_scoreboard", scoreboard)
    evidence = capture.collect_week(SimpleNamespace(league_id=42, season=2026, credentials=None), 14)
    assert calls == [("players", 14), ("scoreboard", 14)]
    assert evidence["target_matchup_period"] == "14"
    assert evidence["current_scoring_week_at_start"] == 14
    assert evidence["current_scoring_week_at_finish"] == 15
    assert len(evidence["sources"]) == 5
    assert evidence["sources"][1]["payload"] == {"score": 0}
    assert evidence["sources"][1]["payload_sha256"] == source("player-page", "player_pool_evidence").payload_sha256

    monkeypatch.chdir(tmp_path)
    directory = Path("outputs/live-evidence")
    capture.write_capture(evidence, directory)
    trigger = datetime.fromisoformat(evidence["retrieval_started_at_utc"]) - timedelta(seconds=1)
    now = trigger + timedelta(minutes=6)
    future = now + timedelta(hours=1)
    assert capture.check_captures(directory, 14, [trigger, future], now) == 0
    assert "complete" in capsys.readouterr().out
    assert capture.check_captures(directory, 14, [trigger - timedelta(hours=1)], now) == 1
    assert "missing or failed" in capsys.readouterr().out

    evidence["sources"][1]["payload"]["score"] = 1
    capture.write_capture(evidence, directory)
    (directory / "capture-corrupt.partial.json.gz").write_bytes(b"not a gzip capture")
    assert capture.check_captures(directory, 14, [trigger], datetime.now(timezone.utc)) == 1
    assert "2 unreadable or incomplete" in capsys.readouterr().out
