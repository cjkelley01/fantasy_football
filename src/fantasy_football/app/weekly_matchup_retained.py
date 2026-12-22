"""Private retained weekly results over the existing Normal generator and scorer."""

import json
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from hashlib import sha256
from math import log, sqrt
from time import monotonic
from typing import Annotated, Literal

from pydantic import Field

from ..monte_carlo import MonteCarloCancelled
from ..weekly_engine import MatchupOutcome
from .contracts import (
    BuildProvenance,
    ContractModel,
    NonnegativeInt,
    NormalOutcomeModelConfiguration,
    SnapshotSelector,
)
from .service import ApplicationService, ApplicationServiceError
from .weekly_matchup_evidence import (
    WeeklyMatchupEvidence,
    _assess_loaded_weekly_matchup,
    prepare_fixed_week,
    score_fixed_week,
)

WEEKLY_RUN_KIND = "weekly_matchup_evidence"
MAX_WEEKLY_PATHS = 128
MAX_WEEKLY_SECONDS = 30.0
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class WeeklyEvidenceRequest(ContractModel):
    contract_version: Literal["private_fixed_lineup_weekly_v1"] = (
        "private_fixed_lineup_weekly_v1"
    )
    snapshot: SnapshotSelector
    matchup: WeeklyMatchupEvidence
    rules_sha256: Digest
    build: BuildProvenance
    outcome_model: NormalOutcomeModelConfiguration
    master_seed: Annotated[int, Field(strict=True)]
    first_path_index: NonnegativeInt
    path_count: Annotated[int, Field(strict=True, ge=1, le=MAX_WEEKLY_PATHS)]


class WeeklyPath(ContractModel):
    path_index: NonnegativeInt
    scenario_id: str
    scenario_sha256: Digest
    home_points: Annotated[float, Field(allow_inf_nan=False)]
    away_points: Annotated[float, Field(allow_inf_nan=False)]
    outcome: MatchupOutcome


class WeeklyCounts(ContractModel):
    home_win: NonnegativeInt
    away_win: NonnegativeInt
    tie: NonnegativeInt


class WeeklyEvidenceResult(ContractModel):
    request_sha256: Digest
    model_id: str
    denominator: Annotated[int, Field(strict=True, ge=1, le=MAX_WEEKLY_PATHS)]
    counts: WeeklyCounts
    paths: tuple[WeeklyPath, ...]
    # Analytical review has not accepted a production interval or display rule.
    precision_status: Literal["pending_independent_review"] = (
        "pending_independent_review"
    )


class PrivateWeeklyDelivery(ContractModel):
    """Exact-request metadata for a private consumer, without odds."""

    request_sha256: Digest
    state: Literal[
        "current", "stale", "superseded", "expired", "unsupported",
        "unavailable", "pending", "unverified",
    ]
    reason: str
    run_id: str | None = None
    expires_at_utc: datetime | None = None
    completed_paths: NonnegativeInt | None = None
    precision_status: Literal["pending_independent_review"] | None = None


class SealedWeeklyEvidence(ContractModel):
    content_sha256: Digest
    result: WeeklyEvidenceResult


def _digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _error(code: str, message: str) -> ApplicationServiceError:
    return ApplicationServiceError(code, "unsupported_configuration", message)


def build_weekly_request(
    service: ApplicationService,
    selector: SnapshotSelector,
    *,
    matchup_period_id: int,
    matchup_id: int,
    as_of_utc: datetime,
    outcome_model: NormalOutcomeModelConfiguration,
    master_seed: int,
    first_path_index: int,
    path_count: int,
) -> WeeklyEvidenceRequest:
    loaded = service._load(selector)
    evidence = _assess_loaded_weekly_matchup(
        service,
        loaded,
        matchup_period_id=matchup_period_id,
        matchup_id=matchup_id,
        as_of_utc=as_of_utc,
    )
    selector = SnapshotSelector(
        snapshot_id=evidence.snapshot_id,
        league_id=evidence.league_id,
        season=evidence.season,
    )
    if loaded.metadata.canonical_sha256 != evidence.canonical_sha256:
        raise _error(
            "weekly_source_changed",
            "The weekly evidence source changed during preparation.",
        )
    rules = json.dumps(
        json.loads(loaded.canonical_json)["rules"],
        sort_keys=True,
        separators=(",", ":"),
    )
    return WeeklyEvidenceRequest(
        snapshot=selector,
        matchup=evidence,
        rules_sha256=_digest(rules),
        build=service.build,
        outcome_model=outcome_model,
        master_seed=master_seed,
        first_path_index=first_path_index,
        path_count=path_count,
    )


def require_weekly_current(
    service: ApplicationService, request: WeeklyEvidenceRequest, now: datetime
) -> None:
    match = request.matchup
    if (
        now.utcoffset() is None
        or not match.as_of_utc <= now < match.first_starter_kickoff_utc
    ):
        raise _error(
            "weekly_pregame_window_unavailable",
            "The weekly result is outside the authorized pregame window.",
        )
    latest = service.dependencies.store.newest_metadata(match.league_id, match.season)
    if latest is None or (latest.snapshot_id, latest.canonical_sha256) != (
        match.snapshot_id,
        match.canonical_sha256,
    ):
        raise _error(
            "weekly_source_superseded",
            "The weekly matchup source is no longer the latest saved snapshot.",
        )


def _scenario_id(request: WeeklyEvidenceRequest, model_id: str, index: int) -> str:
    return f"mc:{model_id}:seed={request.master_seed}:path={index}"


def account_paths(
    request: WeeklyEvidenceRequest, model_id: str, paths: tuple[WeeklyPath, ...]
) -> WeeklyEvidenceResult:
    indices = range(
        request.first_path_index, request.first_path_index + request.path_count
    )
    if tuple(path.path_index for path in paths) != tuple(indices) or len(
        {path.scenario_id for path in paths}
    ) != len(paths):
        raise _error(
            "weekly_paths_incomplete",
            "Weekly paths must exactly cover the ordered requested indices.",
        )
    counts = Counter()
    for path in paths:
        if path.scenario_id != _scenario_id(request, model_id, path.path_index):
            raise _error(
                "weekly_scenario_identity_mismatch",
                "The scenario identity does not match the weekly path.",
            )
        expected = (
            MatchupOutcome.HOME_WIN
            if path.home_points > path.away_points
            else MatchupOutcome.AWAY_WIN
            if path.home_points < path.away_points
            else MatchupOutcome.TIE
        )
        if path.outcome is not expected:
            raise _error(
                "weekly_outcome_unverified",
                "The weekly outcome disagrees with the authoritative scores.",
            )
        counts[path.outcome] += 1
    return WeeklyEvidenceResult(
        request_sha256=_digest(request.model_dump_json()),
        model_id=model_id,
        denominator=request.path_count,
        paths=paths,
        counts=WeeklyCounts(
            home_win=counts[MatchupOutcome.HOME_WIN],
            away_win=counts[MatchupOutcome.AWAY_WIN],
            tie=counts[MatchupOutcome.TIE],
        ),
    )


def verify_weekly_request(
    service: ApplicationService, request: WeeklyEvidenceRequest
) -> None:
    match = request.matchup
    if request != build_weekly_request(
        service,
        request.snapshot,
        matchup_period_id=match.matchup_period_id,
        matchup_id=match.matchup_id,
        as_of_utc=match.as_of_utc,
        outcome_model=request.outcome_model,
        master_seed=request.master_seed,
        first_path_index=request.first_path_index,
        path_count=request.path_count,
    ):
        raise _error(
            "weekly_request_unverified",
            "The frozen weekly request does not match verified source and build.",
        )


def execute_weekly_evidence(
    service: ApplicationService,
    request: WeeklyEvidenceRequest,
    *,
    now: Callable[[], datetime],
    stop_requested: Callable[[], bool],
    time_budget: float,
) -> SealedWeeklyEvidence:
    deadline = monotonic() + time_budget

    def check() -> None:
        if stop_requested():
            raise MonteCarloCancelled("Weekly analysis cancelled.")
        if monotonic() >= deadline:
            raise _error(
                "weekly_budget_exhausted",
                "Weekly evidence exceeded its cooperative time budget.",
            )

    check()
    require_weekly_current(service, request, now())
    verify_weekly_request(service, request)
    match = request.matchup
    snapshot, fixed = prepare_fixed_week(service, request.snapshot, match)
    model = service._model(request.outcome_model)
    paths = []
    for index in range(
        request.first_path_index, request.first_path_index + request.path_count
    ):
        check()
        scenario = model.generate_scenario(
            snapshot, master_seed=request.master_seed, path_index=index
        )
        if scenario.scenario_id != _scenario_id(request, model.model_id, index):
            raise _error(
                "weekly_scenario_identity_mismatch",
                "The generated scenario does not match the requested path.",
            )
        outcome = score_fixed_week(snapshot, fixed, match, scenario)
        paths.append(
            WeeklyPath(
                path_index=index,
                scenario_id=outcome.scenario_id,
                scenario_sha256=outcome.scenario_sha256,
                home_points=outcome.home_points,
                away_points=outcome.away_points,
                outcome=outcome.outcome,
            )
        )
    check()
    require_weekly_current(service, request, now())
    result = account_paths(request, model.model_id, tuple(paths))
    return SealedWeeklyEvidence(
        content_sha256=_digest(result.model_dump_json()), result=result
    )


def verify_weekly_result(
    service: ApplicationService,
    request: WeeklyEvidenceRequest,
    artifact: SealedWeeklyEvidence,
) -> WeeklyEvidenceResult:
    result = artifact.result
    if artifact.content_sha256 != _digest(
        result.model_dump_json()
    ) or result != account_paths(
        request, service._model(request.outcome_model).model_id, result.paths
    ):
        raise _error(
            "weekly_result_unverified",
            "The exact weekly result does not match its retained request and artifact.",
        )
    return result


def proposed_event_intervals(
    counts: WeeklyCounts, denominator: int
) -> tuple[tuple[float, float], ...]:
    """Review-only Bonferroni/Hoeffding bounds in home, away, tie order."""
    values = (counts.home_win, counts.away_win, counts.tie)
    if type(denominator) is not int or denominator < 1 or sum(values) != denominator:
        raise ValueError("A complete fixed-budget denominator is required.")
    radius = sqrt(log(2 * len(values) / 0.05) / (2 * denominator))
    return tuple(
        (max(0.0, count / denominator - radius), min(1.0, count / denominator + radius))
        for count in values
    )
