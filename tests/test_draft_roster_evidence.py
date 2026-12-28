from datetime import timedelta

from fastapi.testclient import TestClient

from fantasy_football.app.http import create_app
from fantasy_football.app.service import ApplicationDependencies, ApplicationService
from fantasy_football.espn_adapter import translate_bundle
from fantasy_football.snapshot_store import SnapshotStore
from tests.adapter_fixtures import source_bundle
from tests.test_snapshot_store import ID_1, ID_2, PUBLISHED


def test_draft_roster_evidence_reads_verified_source_and_latest_status(tmp_path):
    store = SnapshotStore(tmp_path / "snapshots.sqlite3")
    store.initialize()
    result = translate_bundle(source_bundle())
    first = store.publish(result, snapshot_id=ID_1, published_at_utc=PUBLISHED)
    client = TestClient(create_app(ApplicationService(ApplicationDependencies(store))))
    url = f"/api/v1/snapshots/{ID_1}/draft-roster-evidence"
    response = client.get(url)
    assert response.status_code == 200
    payload = response.json()
    assert payload["canonical_sha256"] == first.canonical_sha256
    assert payload["latest_saved"] is True
    assert payload["scoring_identity"].startswith("sha256:")
    assert len(payload["roster_source_ids"]) == 2
    assert len(payload["owners"]) == len(result.snapshot.roster_entries)
    store.publish(result, snapshot_id=ID_2, published_at_utc=PUBLISHED + timedelta(seconds=1))
    stale = client.get(url).json()
    assert stale["latest_saved"] is False
    assert stale["owners"] == payload["owners"]
    assert len(store.list_snapshots()) == 2
