from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest

from fantasy_football.espn_benchmark_preflight import (
    CORE_KEYS,
    PARTITIONS,
    inventory_saved_benchmark,
)
from fantasy_football.historical_dataset import (
    DATASET_SCHEMA_VERSION,
    ProjectionTemporalProvenance,
    ProjectionValueKind,
    SourceKind,
    _json_bytes,
)


def _pin(dataset):
    digest = sha256(_json_bytes({key: dataset[key] for key in CORE_KEYS})).hexdigest()
    dataset["dataset_sha256"] = digest
    return digest


def _fixture():
    periods = sorted(period for group in PARTITIONS.values() for period in group)
    rows, sources = [], []
    for season, week in periods:
        start = datetime(season, 9, 1, tzinfo=UTC) + timedelta(weeks=week)
        end = start + timedelta(days=6)
        source_id = f"test-{season}-{week}"
        sources.append(
            {
                "source_id": source_id,
                "kind": SourceKind.ESPN_HISTORICAL_RESPONSE,
                "roles": ["projection", "actual", "scoring"],
                "target_season": season,
                "target_week": week,
                "retrieved_at_utc": end.isoformat(),
            }
        )
        rows.append(
            {
                "season": season,
                "scoring_week": week,
                "player_id": 1,
                "position_id": 1,
                "scoring_signature": "synthetic",
                "projection_source_id": source_id,
                "actual_source_id": source_id,
                "scoring_source_id": source_id,
                "observation_period_start_utc": start.isoformat(),
                "observation_period_end_utc": end.isoformat(),
                "projection_temporal_provenance": ProjectionTemporalProvenance.HISTORICAL_PREGAME_UNVERIFIED,
                "projection_value_kind": ProjectionValueKind.ESPN_EXPLICIT_ZERO,
                "raw_projection": 0.0,
                "actual_score": -1.0,
                "policy_imputed_projection": None,
                "eligible_unverified_exploratory_pair": True,
            }
        )
    rows.append(
        {
            **rows[0],
            "player_id": 2,
            "raw_projection": None,
            "policy_imputed_projection": 0,
            "projection_value_kind": ProjectionValueKind.MODEL_POLICY_IMPUTED_ZERO,
            "eligible_unverified_exploratory_pair": False,
        }
    )
    return {
        "schema_version": DATASET_SCHEMA_VERSION,
        "selected_samples": periods,
        "scoring_signature": "synthetic",
        "sources": sources,
        "rows": rows,
        "validated_pregame_captures": [],
    }


def test_preflight_counts_explicit_zeros_without_admitting_imputation_as_a_pair():
    dataset = _fixture()
    result = inventory_saved_benchmark(dataset, _pin(dataset))
    assert result["coverage"]["training"] == {
        "rows": 5,
        "population": 5,
        "missing_both": 0,
        "missing_projection_only": 1,
        "missing_actual_only": 0,
        "pairs": 4,
        "explicit_zero": 4,
        "policy_imputed": 1,
        "missing_projection": 1,
        "missing_actual": 0,
    }
    for partition, groups in result["population_by_position"].items():
        assert (
            sum(group["population"] for group in groups.values())
            == result["coverage"][partition]["rows"]
        )
        for group in groups.values():
            assert group["population"] == sum(
                group[key]
                for key in (
                    "pairs",
                    "missing_both",
                    "missing_projection_only",
                    "missing_actual_only",
                )
            )
    assert result["coverage"]["validation"]["pairs"] == 2
    assert result["coverage"]["restricted_final"]["pairs"] == 2
    assert result["passes_proposed_pair_floor"] is False
    assert result["promotion_holdout"] is False
    assert result["evaluation_executed"] is False


@pytest.mark.parametrize(
    "failure", ["digest", "duplicate", "scoring", "source", "leakage"]
)
def test_preflight_rejects_unverified_identity_and_leakage(failure):
    dataset = _fixture()
    if failure == "digest":
        match = "identity"
    elif failure == "duplicate":
        dataset["rows"].append(dataset["rows"][0].copy())
        match = "duplicated"
    elif failure == "scoring":
        dataset["rows"][0]["scoring_signature"] = "other"
        match = "scoring signature"
    elif failure == "source":
        dataset["sources"][0]["target_week"] = 2
        match = "source scope"
    else:
        dataset["sources"][0]["retrieved_at_utc"] = dataset["rows"][0][
            "observation_period_start_utc"
        ]
        match = "predates"
    pinned = _pin(dataset)
    with pytest.raises(ValueError, match=match):
        inventory_saved_benchmark(dataset, "wrong" if failure == "digest" else pinned)
