"""Offline ESPN settlement evidence classification. No job or publication side effects."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from math import isfinite

from .current_week import CurrentWeekEvidenceError, reconcile_standings_prefix
from .espn_adapter import (
    EspnAdapterError,
    EspnSourceBundle,
    _parse_periods,
    _raw_json_bytes,
    _translate_teams,
    translate_bundle,
)
from .live_evidence_capture import verify_capture


class SettlementStatus(StrEnum):
    UNCHANGED = "unchanged"
    UNSETTLED = "unsettled"
    INCOMPLETE = "incomplete"
    CONTRADICTORY = "contradictory"
    DUPLICATE = "duplicate"
    OUT_OF_ORDER = "out_of_order"
    UNSUPPORTED = "unsupported"
    RECONCILED = "reconciled_rollover"
    ELIGIBLE = "eligible_for_publication"


@dataclass(frozen=True, slots=True)
class SettlementCycle:
    league_id: int
    season: int
    scoring_week: int


@dataclass(frozen=True, slots=True)
class SettlementObservation:
    cycle: SettlementCycle
    started_at: datetime
    finished_at: datetime
    observation_sha256: str
    payloads_sha256: str


@dataclass(frozen=True, slots=True)
class SettlementDecision:
    status: SettlementStatus
    reason: str
    observation: SettlementObservation | None = None
    observed_week: int | None = None
    candidate_sha256: str | None = None


def _digest(value):
    return sha256(_raw_json_bytes(value)).hexdigest()


def _check_standings(raw, period_map, regular_end, target_period):
    target = period_map[target_period]
    if target_period > regular_end or len(target) != 1:
        return SettlementStatus.UNSUPPORTED, "settlement_format_unsupported"
    prior_ids = {
        period for period, weeks in period_map.items() if max(weeks) <= target[0]
    }
    if any(len(period_map[period]) != 1 for period in prior_ids):
        return SettlementStatus.UNSUPPORTED, "standings_prefix_format_unsupported"
    games = [game for game in raw["schedule"] if game["matchupPeriodId"] in prior_ids]
    # The standings reader checks coverage and exact totals. Also verify that a
    # supported result agrees with its score and that game identity is unique.
    ids = [game["id"] for game in games]
    if len(set(ids)) != len(ids):
        return SettlementStatus.CONTRADICTORY, "duplicate_matchup_identity"
    for game in games:
        winner = game.get("winner")
        if winner not in {"HOME", "AWAY", "TIE"}:
            return SettlementStatus.INCOMPLETE, "prior_winners_unresolved"
        scores = tuple(
            game.get(side, {}).get("totalPoints") for side in ("home", "away")
        )
        if any(
            type(score) not in (int, float) or not isfinite(score) for score in scores
        ):
            return SettlementStatus.INCOMPLETE, "prior_scores_missing"
        home, away = scores
        if winner != ("HOME" if home > away else "AWAY" if away > home else "TIE"):
            return SettlementStatus.CONTRADICTORY, "winner_score_disagreement"
    teams = _translate_teams(raw, expected_count=raw["settings"]["size"])
    if len({team.team_id for team in teams}) != len(teams):
        return SettlementStatus.CONTRADICTORY, "duplicate_team_identity"
    covered = {
        (game["matchupPeriodId"], game[side]["teamId"])
        for game in games
        for side in ("home", "away")
    }
    if (
        not {(period, team.team_id) for period in prior_ids for team in teams}
        <= covered
    ):
        return SettlementStatus.INCOMPLETE, "standings_prefix_incomplete"
    try:
        reconcile_standings_prefix(teams, raw["schedule"], prior_ids, regular_end)
    except CurrentWeekEvidenceError:
        return SettlementStatus.CONTRADICTORY, "standings_prefix_disagreement"
    return SettlementStatus.RECONCILED, "settled_standings_verified"


def _candidate_digest(bundle, cycle, observed_week, league_reads):
    if (bundle.league_id, bundle.season, bundle.first_simulation_week) != (
        cycle.league_id,
        cycle.season,
        observed_week,
    ):
        return None
    for source, captured in zip(
        (bundle.league_initial, bundle.league_reconciliation), league_reads, strict=True
    ):
        if (
            source.payload_sha256 != captured["payload_sha256"]
            or source.payload != captured["payload"]
        ):
            return None
    if (
        bundle.nfl_scoreboard is None
        or bundle.nfl_scoreboard.request_type != "nfl_scoreboard"
        or dict(bundle.nfl_scoreboard.parameters).get("week") != observed_week
        or dict(bundle.nfl_scoreboard.parameters).get("dates") != cycle.season
        or any(
            page.scoring_week != observed_week for page in bundle.current_player_pages
        )
    ):
        return None
    sources = (
        bundle.league_initial,
        bundle.league_reconciliation,
        bundle.pro_schedule,
        bundle.nfl_scoreboard,
        *(
            page.response
            for page in (*bundle.current_player_pages, *bundle.future_player_pages)
        ),
    )
    if any(
        source is None
        or not bundle.retrieval_started_at_utc
        <= source.retrieved_at_utc
        <= bundle.retrieval_finished_at_utc
        or source.payload_sha256 != _digest(source.payload)
        for source in sources
    ):
        return None
    return translate_bundle(bundle).report.canonical_sha256


def classify_settlement(
    record: dict,
    cycle: SettlementCycle,
    *,
    prior: SettlementObservation | None = None,
    candidate: EspnSourceBundle | None = None,
) -> SettlementDecision:
    """Classify a verified capture for one explicit cycle.

    The optional candidate is translated by the existing adapter for the
    observed week. Eligibility is advisory and never publishes or authorizes a run.
    Store the prior observation separately from the last accepted snapshot.
    """
    if (
        not isinstance(record, dict)
        or record.get("schema") != "war_room_live_evidence_v1"
    ):
        return SettlementDecision(
            SettlementStatus.UNSUPPORTED, "capture_schema_unsupported"
        )
    try:
        started, finished = verify_capture(record)
        observation_digest = _digest(record)
    except (KeyError, TypeError, ValueError, OverflowError, EspnAdapterError):
        return SettlementDecision(
            SettlementStatus.INCOMPLETE, "capture_integrity_or_roles_unverified"
        )
    if (
        record.get("league_id"),
        record.get("season"),
        record.get("target_scoring_week"),
    ) != (cycle.league_id, cycle.season, cycle.scoring_week) or (
        prior is not None and prior.cycle != cycle
    ):
        return SettlementDecision(
            SettlementStatus.UNSUPPORTED, "capture_scope_mismatch"
        )
    sources = record["sources"]
    observation = SettlementObservation(
        cycle,
        started,
        finished,
        observation_digest,
        _digest(
            {
                "sources": sorted(
                    (item["source_id"], item["payload_sha256"]) for item in sources
                )
            }
        ),
    )
    if prior is not None:
        if prior.observation_sha256 == observation.observation_sha256:
            return SettlementDecision(
                SettlementStatus.DUPLICATE, "same_observation", observation
            )
        if started < prior.finished_at or started <= prior.started_at:
            return SettlementDecision(
                SettlementStatus.OUT_OF_ORDER,
                "observation_order_unverified",
                observation,
            )

    reads = [
        [item for item in sources if item["request_type"] == role]
        for role in ("league_initial", "league_reconciliation")
    ]
    if any(len(items) != 1 for items in reads):
        return SettlementDecision(
            SettlementStatus.CONTRADICTORY, "ambiguous_league_role", observation
        )
    league_reads = tuple(items[0] for items in reads)
    first, last = (item["payload"] for item in league_reads)
    observed_week = last.get("scoringPeriodId") if isinstance(last, dict) else None

    def decision(status, reason, digest=None):
        return SettlementDecision(status, reason, observation, observed_week, digest)

    try:
        if datetime.fromisoformat(
            league_reads[0]["retrieved_at_utc"]
        ) >= datetime.fromisoformat(league_reads[1]["retrieved_at_utc"]):
            return decision(
                SettlementStatus.CONTRADICTORY, "league_reread_order_disagrees"
            )
        if any(
            (raw["id"], raw["seasonId"]) != (cycle.league_id, cycle.season)
            for raw in (first, last)
        ):
            return decision(
                SettlementStatus.CONTRADICTORY, "league_identity_disagreement"
            )
        if (
            observed_week != first["scoringPeriodId"]
            or record["current_scoring_week_at_start"] != first["scoringPeriodId"]
            or record["current_scoring_week_at_finish"] != observed_week
        ):
            return decision(
                SettlementStatus.CONTRADICTORY, "league_scoring_week_disagreement"
            )
        if type(observed_week) is not int or observed_week not in (
            cycle.scoring_week,
            cycle.scoring_week + 1,
        ):
            return decision(SettlementStatus.UNSUPPORTED, "scoring_week_outside_cycle")
        _, regular_end, period_map = _parse_periods(
            first, first_week=cycle.scoring_week, final_week=observed_week
        )
        _, end_reread, map_reread = _parse_periods(
            last, first_week=cycle.scoring_week, final_week=observed_week
        )
        if (regular_end, period_map) != (end_reread, map_reread) or first[
            "settings"
        ] != last["settings"]:
            return decision(SettlementStatus.CONTRADICTORY, "league_rules_disagree")
        target_period = next(
            period
            for period, weeks in period_map.items()
            if cycle.scoring_week in weeks
        )
        if str(target_period) != record["target_matchup_period"]:
            return decision(SettlementStatus.CONTRADICTORY, "capture_period_disagrees")
        if observed_week > cycle.scoring_week:
            if observed_week in period_map[target_period]:
                return decision(
                    SettlementStatus.UNSUPPORTED, "multiweek_period_carry_unsupported"
                )
            statuses = [
                _check_standings(raw, period_map, regular_end, target_period)
                for raw in (first, last)
            ]
            if statuses[0] != statuses[1]:
                return decision(
                    SettlementStatus.CONTRADICTORY, "settlement_reread_disagrees"
                )
            if statuses[0][0] is not SettlementStatus.RECONCILED:
                return decision(*statuses[0])
            relevant = {
                period
                for period, weeks in period_map.items()
                if max(weeks) <= cycle.scoring_week
            }

            def results(raw):
                return {
                    game["id"]: (
                        game["matchupPeriodId"],
                        game["winner"],
                        *(
                            (game[side]["teamId"], game[side]["totalPoints"])
                            for side in ("home", "away")
                        ),
                    )
                    for game in raw["schedule"]
                    if game["matchupPeriodId"] in relevant
                }

            if results(first) != results(last):
                return decision(
                    SettlementStatus.CONTRADICTORY,
                    "settled_scores_changed_during_capture",
                )
        if candidate is not None:
            digest = _candidate_digest(candidate, cycle, observed_week, league_reads)
            if digest is None:
                return decision(
                    SettlementStatus.INCOMPLETE, "candidate_source_or_week_unverified"
                )
            return decision(
                SettlementStatus.ELIGIBLE, "candidate_validated_by_adapter", digest
            )
    except (
        KeyError,
        AttributeError,
        TypeError,
        ValueError,
        StopIteration,
        OverflowError,
        EspnAdapterError,
    ):
        return decision(
            SettlementStatus.INCOMPLETE,
            "required_source_or_candidate_validation_failed",
        )
    if prior is not None and observation.payloads_sha256 == prior.payloads_sha256:
        reason = (
            "same_verified_rollover_payloads"
            if observed_week > cycle.scoring_week
            else "same_verified_source_payloads"
        )
        return decision(SettlementStatus.UNCHANGED, reason)
    if observed_week == cycle.scoring_week:
        return decision(SettlementStatus.UNSETTLED, "rollover_not_verified")
    return decision(
        SettlementStatus.RECONCILED, "verified_rollover_awaits_next_week_candidate"
    )
