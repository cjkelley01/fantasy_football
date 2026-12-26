"""Read-only admission checks for the first saved ESPN game-time benchmark."""

import argparse
import json
from collections import Counter
from datetime import datetime
from hashlib import sha256
from math import isfinite
from pathlib import Path

from .historical_dataset import (
    DATASET_SCHEMA_VERSION,
    ProjectionTemporalProvenance,
    ProjectionValueKind,
    SourceKind,
    _json_bytes,
)

# The first retained study observed aggregate results over all 2025 weeks.
# A restricted replay is a useful final readout, never an untouched holdout.
PARTITIONS = {
    "training": ((2024, 1), (2024, 8), (2024, 14), (2024, 17)),
    "validation": ((2025, 1), (2025, 8)),
    "restricted_final": ((2025, 14), (2025, 17)),
}
CORE_KEYS = (
    "schema_version",
    "selected_samples",
    "scoring_signature",
    "sources",
    "validated_pregame_captures",
    "rows",
)
MAX_BYTES = 64 * 1024 * 1024


def _time(value: str) -> datetime:
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None:
        raise ValueError("Dataset observation or retrieval time has no UTC offset.")
    return time


def inventory_saved_benchmark(dataset: dict, expected_digest: str) -> dict:
    """Check the frozen artifact and report coverage without scoring a candidate."""
    core = {key: dataset[key] for key in CORE_KEYS}
    digest = sha256(_json_bytes(core)).hexdigest()
    if (
        dataset["schema_version"] != DATASET_SCHEMA_VERSION
        or digest != expected_digest
        or dataset["dataset_sha256"] != digest
    ):
        raise ValueError(
            "Dataset identity does not match the pinned research artifact."
        )
    splits = {
        period: name for name, periods in PARTITIONS.items() for period in periods
    }
    if tuple(map(tuple, dataset["selected_samples"])) != tuple(sorted(splits)):
        raise ValueError("Dataset season/week population does not match the benchmark.")
    if not dataset["scoring_signature"]:
        raise ValueError("Dataset scoring signature is unavailable.")
    sources = {source["source_id"]: source for source in dataset["sources"]}
    if len(sources) != len(dataset["sources"]):
        raise ValueError("Dataset source identities are ambiguous.")
    coverage = {name: Counter() for name in PARTITIONS}
    positions: dict[str, Counter] = {name: Counter() for name in PARTITIONS}
    population_positions = {name: {} for name in PARTITIONS}
    source_roles: Counter = Counter()
    windows = {}
    seen = set()
    for row in dataset["rows"]:
        sample = (row["season"], row["scoring_week"])
        key = (*sample, row["player_id"])
        if (
            sample not in splits
            or key in seen
            or row["scoring_signature"] != dataset["scoring_signature"]
        ):
            raise ValueError(
                "Dataset contains an unexpected or duplicated player-week or scoring signature."
            )
        seen.add(key)
        start = _time(row["observation_period_start_utc"])
        end = _time(row["observation_period_end_utc"])
        if start >= end or windows.setdefault(sample, (start, end)) != (start, end):
            raise ValueError("Dataset contains inconsistent observation windows.")
        roles = {
            "projection": sources[row["projection_source_id"]],
            "actual": sources[row["actual_source_id"]],
            "scoring": sources[row["scoring_source_id"]],
        }
        for role, source in roles.items():
            if (
                role not in source["roles"]
                or source["target_season"] != sample[0]
                or (role != "scoring" and source["target_week"] != sample[1])
                or source["kind"] != SourceKind.ESPN_HISTORICAL_RESPONSE
            ):
                raise ValueError(
                    "Dataset evidence role or source scope does not match the benchmark."
                )
            source_roles[role] += 1
        if _time(roles["actual"]["retrieved_at_utc"]) < end:
            raise ValueError(
                "Actual evidence predates the end of its observation period."
            )
        projection = row["raw_projection"]
        actual = row["actual_score"]
        if any(
            value is not None
            and (type(value) not in (int, float) or not isfinite(value))
            for value in (projection, actual)
        ):
            raise ValueError(
                "Dataset contains a nonfinite or invalid projection or actual."
            )
        counts = coverage[splits[sample]]
        position_counts = population_positions[splits[sample]].setdefault(
            row["position_id"], Counter()
        )
        for population in (counts, position_counts):
            population["population"] += 1
            population["pairs"] += 0
            population["missing_both"] += projection is None and actual is None
            population["missing_projection_only"] += (
                projection is None and actual is not None
            )
            population["missing_actual_only"] += (
                projection is not None and actual is None
            )
        counts["rows"] += 1
        counts["missing_projection"] += projection is None
        counts["missing_actual"] += actual is None
        counts["explicit_zero"] += (
            row["projection_value_kind"] == ProjectionValueKind.ESPN_EXPLICIT_ZERO
        )
        counts["policy_imputed"] += row["policy_imputed_projection"] is not None
        if projection is None or actual is None:
            continue
        if (
            row["policy_imputed_projection"] is not None
            or not row["eligible_unverified_exploratory_pair"]
            or row["projection_value_kind"]
            not in (
                ProjectionValueKind.ESPN_VALUE,
                ProjectionValueKind.ESPN_EXPLICIT_ZERO,
            )
            or row["projection_temporal_provenance"]
            != ProjectionTemporalProvenance.HISTORICAL_PREGAME_UNVERIFIED
        ):
            raise ValueError(
                "A pair falls outside the historical ESPN game-time evidence contract."
            )
        counts["pairs"] += 1
        position_counts["pairs"] += 1
        positions[splits[sample]][row["position_id"]] += 1

    if set(windows) != set(splits) or any(
        windows[a][1] > windows[b][0]
        for a, b in zip(sorted(windows), sorted(windows)[1:])
    ):
        raise ValueError("Dataset observation windows are incomplete or overlap.")
    return {
        "dataset_sha256": digest,
        "scoring_signature": dataset["scoring_signature"],
        "partitions": PARTITIONS,
        "coverage": coverage,
        "paired_positions": positions,
        "population_by_position": population_positions,
        "source_role_rows": source_roles,
        "passes_proposed_pair_floor": all(
            count["pairs"] >= 500 for count in coverage.values()
        ),
        "promotion_holdout": False,
        "evaluation_executed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument(
        "--dataset-sha256",
        required=True,
        help="Expected dataset identity from the reviewed receipt.",
    )
    args = parser.parse_args()
    try:
        with args.dataset.open("rb") as source:
            payload = source.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise ValueError("Dataset exceeds the saved benchmark input limit.")
        result = inventory_saved_benchmark(json.loads(payload), args.dataset_sha256)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        parser.exit(1, f"Benchmark preflight failed: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
