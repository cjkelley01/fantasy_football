from pathlib import Path

import pytest


@pytest.fixture
def context(monkeypatch):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "src" / "fantasy_football")
    )
    import nfl_context_panel

    return nfl_context_panel


def test_missing_is_not_inactive(context):
    label = {"state": "reported_out", "game_id": "g", "gsis_id": "p"}
    classify = context.participation_state
    assert classify("ACT", label, False, False, None, True) == "missing_evidence"
    assert (
        classify(None, label, False, False, None, False) == "unresolved_snap_identity"
    )
    assert classify("INA", label, False, False, None, True) == "weekly_inactive"
    assert classify("ACT", label, False, True, 0, True) == "zero_offense_snaps"
    assert classify("ACT", label, True, False, 1, True) == "conflicting_snap_sources"
    with pytest.raises(ValueError, match="Inactive with observed offense g/p"):
        classify("INA", label, False, True, 1, True)


def test_line_continuity_and_missing_pressure(context):
    assert context.compare_sets({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert context.compare_sets(set(), {"b"}) is None
    assert context.mean([None, None]) is None
    assert context.mean([0, None, 4]) == 2


def test_changed_supplement(context, tmp_path):
    p = tmp_path / "receipt.json"
    p.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="Source drift receipt.json"):
        context.checked(p, context.RECEIPT)
