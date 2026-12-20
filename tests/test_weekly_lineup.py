from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from fantasy_football.app.http import create_app
from tests.test_current_week import _bundle, _publish


def _pregame_bundle():
    bundle = _bundle()
    root = bundle.league_initial.payload
    del root["settings"]["rosterSettings"]["lineupSlotCounts"]["16"]
    root["teams"][0]["roster"]["entries"][0]["lineupSlotId"] = 20
    for page in bundle.current_player_pages + bundle.future_player_pages:
        for player in page.response.payload["players"]:
            player["lineupLocked"] = False
            player["player"]["stats"][:] = [
                stat for stat in player["player"]["stats"] if stat["statSourceId"] != 0
            ]
            if player["id"] == 5:
                player.update(status="ONTEAM", onTeamId=2)
                for stat in player["player"]["stats"]:
                    stat["appliedTotal"] = 42.0
                if (
                    page.scoring_week == 2
                    and len(root["teams"][1]["roster"]["entries"]) == 1
                ):
                    root["teams"][1]["roster"]["entries"].append(
                        {
                            "playerId": 5,
                            "lineupSlotId": 20,
                            "playerPoolEntry": deepcopy(player),
                        }
                    )
    for team in root["teams"]:
        for entry in team["roster"]["entries"]:
            entry["playerPoolEntry"]["lineupLocked"] = False
    for team in bundle.pro_schedule.payload["settings"]["proTeams"]:
        for game in team.get("proGamesByScoringPeriod", {}).get("2", []):
            game["status"] = "STATUS_SCHEDULED"
    for game in root["schedule"][2:]:
        for side in ("home", "away"):
            data = game[side]
            team = next(t for t in root["teams"] if t["id"] == data["teamId"])
            data["pointsByScoringPeriod"] = {"2": 0.0}
            data["rosterForCurrentScoringPeriod"] = {
                "entries": deepcopy(team["roster"]["entries"]),
                "appliedStatTotal": 0.0,
            }
    bundle.league_reconciliation.payload.update(deepcopy(root))
    return bundle


@pytest.mark.parametrize("case", ["pregame", "partial_week", "missing_lock"])
def test_weekly_lineup_for_saved_snapshot(tmp_path, case):
    bundle = _bundle() if case == "partial_week" else _pregame_bundle()
    if case == "missing_lock":
        for page in bundle.current_player_pages + bundle.future_player_pages:
            if page.scoring_week == 2:
                for player in page.response.payload["players"]:
                    if player["id"] == 5:
                        player.pop("lineupLocked", None)
    snapshot, _ = _publish(tmp_path, bundle)
    with TestClient(create_app(database_path=tmp_path / "snapshots.sqlite3")) as client:
        response = client.get(
            f"/api/v1/snapshots/{snapshot.snapshot_id}/teams/2/weekly-lineup"
        )
    body = response.json()
    if case != "pregame":
        assert response.status_code == 422
        assert body["error"]["code"] == "weekly_lineup_unavailable"
        assert (
            "verified pregame start"
            if case == "partial_week"
            else "lineup-lock evidence"
        ) in body["error"]["message"]
        assert "projected_starters" not in body
        return
    assert response.status_code == 200, body
    assert body["snapshot_id"] == snapshot.snapshot_id
    assert body["scoring_week"] == snapshot.first_simulation_week
    assert [row["player_id"] for row in body["saved_starters"]] == [2]
    assert body["projected_starters"] == [
        {"player_id": 5, "lineup_slot_id": 0, "projected_points": 42.0},
    ]
    assert body["saved_bench"] == [
        {"player_id": 5, "lineup_slot_id": 20, "projected_points": 42.0}
    ]
    assert {row["player_id"] for row in body["player_context"]} == {2, 5}
    assert body["optimized_projected_points"] > body["saved_projected_points"]
    assert body["matchup_period_id"] == 2
    assert body["bench_alternatives"] == [
        {
            "bench_player_id": 5,
            "starter_player_id": 2,
            "starter_slot_id": 0,
            "projected_points": 42.0,
        }
    ]


def test_ineligible_bench_player_does_not_produce_a_direct_exchange(tmp_path):
    bundle = _pregame_bundle()
    for page in bundle.current_player_pages + bundle.future_player_pages:
        for entry in page.response.payload["players"]:
            if entry["id"] == 5:
                entry["player"]["eligibleSlots"] = [20]
    root = bundle.league_initial.payload
    bench = root["teams"][1]["roster"]["entries"][1]
    bench["playerPoolEntry"]["player"]["eligibleSlots"] = [20]
    for game in root["schedule"][2:]:
        for side in ("home", "away"):
            for entry in game[side]["rosterForCurrentScoringPeriod"]["entries"]:
                if entry["playerId"] == 5:
                    entry["playerPoolEntry"]["player"]["eligibleSlots"] = [20]
    bundle.league_reconciliation.payload.update(deepcopy(root))
    snapshot, _ = _publish(tmp_path, bundle)
    with TestClient(create_app(database_path=tmp_path / "snapshots.sqlite3")) as client:
        response = client.get(
            f"/api/v1/snapshots/{snapshot.snapshot_id}/teams/2/weekly-lineup"
        )
    body = response.json()
    assert response.status_code == 200, body
    assert body["bench_alternatives"] == []
    assert body["projected_starters"] == body["saved_starters"]
