"""Full season evidence and derived execution windows. No source access."""

from dataclasses import dataclass, replace

from ..live_scoring import NFLGameStatus, ScoringPeriodStatus
from .model import (
    InterpretationStatus,
    JsonArray,
    JsonObject,
    MatchupPeriod,
    MatchupPhase,
    PostseasonRound,
)


def season_periods(period_map, regular_end):
    return tuple(
        MatchupPeriod(
            pid,
            weeks,
            MatchupPhase.REGULAR if pid <= regular_end else MatchupPhase.POSTSEASON,
        )
        for pid, weeks in sorted(period_map.items())
    )


def execution_periods(periods, first, final):
    return tuple(
        replace(period, scoring_weeks=weeks)
        for period in periods
        if (weeks := tuple(w for w in period.scoring_weeks if first <= w <= final))
    )


def execution_rules(rules, periods):
    retained = {p.matchup_period_id for p in periods}

    def project(group):
        return replace(
            group,
            rounds=tuple(r for r in group.rounds if r.matchup_period_id in retained),
        )

    return replace(
        rules,
        championship=project(rules.championship),
        consolation=project(rules.consolation),
    )


def complete_periods(snapshot):
    """Legacy snapshots lack the phase boundary. Never infer one from retained rounds."""
    records = {i.rule_id: i for i in snapshot.rules.interpretations}
    boundary = records.get("regular_period_count")
    durations = records.get("playoff_round_lengths")
    if boundary is None and durations is None:
        return None
    mapping = records.get("matchup_period_configuration")
    for item, field in (
        (mapping, "matchupPeriods"),
        (boundary, "matchupPeriodCount"),
        (durations, "playoffMatchupPeriodLengthByRound"),
    ):
        if (
            item is durations
            and item is not None
            and item.status == InterpretationStatus.MISSING
            and item.raw_value is None
            and item.normalized_value is None
            and mapping
            and item.source_id == mapping.source_id
            and item.raw_field == "settings.scheduleSettings." + field
        ):
            continue
        if (
            item is None
            or item.raw_field != "settings.scheduleSettings." + field
            or item.status != InterpretationStatus.UNDERSTOOD
            or item.source_id != mapping.source_id
            or item.raw_value != item.normalized_value
        ):
            raise ValueError(f"inconsistent full-season evidence for {field}")
    if (
        type(boundary.raw_value) != int
        or boundary.raw_value < 1
        or not isinstance(mapping.raw_value, JsonObject)
        or (
            durations.raw_value is not None
            and not isinstance(durations.raw_value, JsonObject)
        )
    ):
        raise ValueError("invalid season schedule evidence types")
    period_map = {}
    seen = set()
    for key, values in mapping.raw_value.items:
        if (
            not key.isascii()
            or not key.isdecimal()
            or str(int(key)) != key
            or int(key) < 1
            or not isinstance(values, JsonArray)
        ):
            raise ValueError("invalid season period identifier or array")
        weeks = values.values
        if (
            not weeks
            or any(type(w) != int or w < 1 for w in weeks)
            or tuple(sorted(set(weeks))) != weeks
            or seen.intersection(weeks)
        ):
            raise ValueError(f"invalid season weeks for period {key}")
        seen.update(weeks)
        period_map[int(key)] = weeks
    if (
        not seen
        or max(seen) != snapshot.final_simulation_week
        or len(seen) != max(seen) - min(seen) + 1
    ):
        raise ValueError("incomplete full-season week coverage")
    if sum(pid <= boundary.raw_value for pid in period_map) != boundary.raw_value:
        raise ValueError("regular period population disagrees with matchupPeriodCount")
    full = season_periods(period_map, boundary.raw_value)
    if [w for p in full for w in p.scoring_weeks] != sorted(seen):
        raise ValueError("out-of-order full-season periods")
    if execution_periods(
        full, snapshot.first_simulation_week, snapshot.final_simulation_week
    ) != tuple(sorted(snapshot.matchup_periods, key=lambda p: p.matchup_period_id)):
        raise ValueError("execution periods disagree with full season")
    post = {
        p.matchup_period_id: p.scoring_weeks
        for p in full
        if p.phase == MatchupPhase.POSTSEASON
    }
    lengths = {} if durations.raw_value is None else dict(durations.raw_value.items)
    if lengths and (
        len(lengths) != len(post)
        or any(
            type(lengths.get(str(i))) != int or lengths[str(i)] != len(weeks)
            for i, weeks in enumerate(post.values(), 1)
        )
    ):
        raise ValueError("championship round durations disagree with full season")

    def verify_rounds(group, ids):
        if any(type(pid) != int or pid not in post for pid in ids) or any(
            max(post[a]) >= min(post[b]) for a, b in zip(ids, ids[1:])
        ):
            raise ValueError("invalid full-season postseason sequence")
        expected = tuple(
            PostseasonRound(i, pid)
            for i, pid in enumerate(ids, 1)
            if max(post[pid]) >= snapshot.first_simulation_week
        )
        if tuple(sorted(group.rounds, key=lambda r: r.round_number)) != expected:
            raise ValueError("execution rounds disagree with full season")

    verify_rounds(snapshot.rules.championship, tuple(post) if lengths else ())
    confirmation = records.get("consolation_structure")
    if (
        confirmation
        and confirmation.manual_config_key
        and isinstance(confirmation.normalized_value, JsonObject)
    ):
        ids = dict(confirmation.normalized_value.items).get("round_matchup_period_ids")
        if ids is not None:
            if not isinstance(ids, JsonArray) or not ids.values:
                raise ValueError("invalid confirmed postseason periods")
            verify_rounds(snapshot.rules.consolation, ids.values)
    return full


def championship_calendar(snapshot):
    """Present the validated source rounds without expanding the execution view."""
    full = complete_periods(snapshot)
    rules = snapshot.rules.championship
    if full is None:
        return snapshot.matchup_periods, rules.rounds
    # Missing durations do not establish a championship calendar.
    declaration = next(
        r
        for r in snapshot.rules.interpretations
        if r.rule_id == "playoff_round_lengths"
    )
    if (
        not isinstance(declaration.raw_value, JsonObject)
        or not declaration.raw_value.items
    ):
        return full, ()
    ids = (p.matchup_period_id for p in full if p.phase == MatchupPhase.POSTSEASON)
    return full, tuple(PostseasonRound(n, pid) for n, pid in enumerate(ids, 1))


def final_schedule_complete(snapshot):
    """Require the last scoring period and a complete, final NFL game inventory."""
    live = snapshot.live_scoring
    if not live or live.current_scoring_period != snapshot.final_simulation_week:
        return False
    games = [
        g
        for g in snapshot.nfl_games
        if g.scoring_week == snapshot.final_simulation_week
    ]
    expected = {
        t.nfl_team_id
        for t in snapshot.nfl_teams
        if t.bye_week != snapshot.final_simulation_week
    }
    observed = {
        team for g in games for team in (g.home_nfl_team_id, g.away_nfl_team_id)
    }
    return (
        bool(games)
        and observed == expected
        and all(g.status == NFLGameStatus.COMPLETED for g in games)
    )


def season_blocker(snapshot):
    """Additional continuation gates. Passing here never authorizes simulation."""
    live = snapshot.live_scoring
    if live and live.current_scoring_period == snapshot.final_simulation_week:
        state = next(
            (
                w.status
                for w in live.weeks
                if w.scoring_week == live.current_scoring_period
            ),
            None,
        )
        if state == ScoringPeriodStatus.COMPLETED:
            return "Final scoring week completed. No future season simulation remains."
        if final_schedule_complete(snapshot):
            return "Final NFL games completed. Fantasy settlement is unverified. No future season simulation remains."
    full = complete_periods(snapshot)
    if full and any(
        p.phase == MatchupPhase.POSTSEASON
        and min(p.scoring_weeks) < snapshot.first_simulation_week
        for p in full
    ):
        return "Postseason continuation requires verified bracket advancement and any accumulated matchup scores."
    return None


@dataclass(frozen=True)
class RuleConfirmation:
    gap_id: str
    source_id: str
    capabilities: tuple[str, ...]
    status: str
    reason: str


def rule_confirmations(snapshot):
    """Read-only prompts. Approval still requires the audited manual rule contract."""
    approved = {
        r.audited_gap_id
        for r in snapshot.rules.interpretations
        if r.manual_config_approval and r.status == InterpretationStatus.UNDERSTOOD
    }
    return tuple(
        RuleConfirmation(
            g.gap_id,
            g.source_id,
            g.affected_capabilities,
            "confirmed"
            if g.gap_id in approved
            else "confirmation_required"
            if g.manual_configuration_permitted
            else "unsupported",
            g.reason,
        )
        for g in snapshot.rule_gaps
    )
