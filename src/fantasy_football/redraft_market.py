"""Explicit simulated redraft market policies over the existing roster ledger.

No live transaction execution or automatic coordinator admission is provided.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import isfinite

from fantasy_football.canonical.model import (
    InterpretationStatus,
    ProjectionClass,
    SlotKind,
)
from fantasy_football.canonical.validation import validate_snapshot
from fantasy_football.evolving_state import (
    AcquisitionAvailability,
    EvolvingLeagueState,
    TransactionPhase,
    TransactionStateError,
    add_player,
    apply_successful_waiver_priority,
    replace_player,
    validate_evolving_state,
)
from fantasy_football.exact_scores import score_units
from fantasy_football.lineup_optimizer import optimize_starting_lineup
from fantasy_football.roster_value import value_roster_for_ordering


class MarketKind(StrEnum):
    TRADITIONAL = "traditional"
    FAAB = "faab"
    FREE_AGENCY = "free_agency"


@dataclass(frozen=True)
class MarketPolicy:
    kind: MarketKind
    raw_acquisition_type: str
    review_reference: str
    waiver_processing: bool
    faab_tiebreak: str | None = None

    def __post_init__(self):
        if (
            not isinstance(self.kind, MarketKind)
            or not self.raw_acquisition_type
            or not self.review_reference
            or type(self.waiver_processing) is not bool
        ):
            raise ValueError("Explicit reviewed market policy required")
        if self.kind == MarketKind.FAAB and self.faab_tiebreak not in (
            "fixed_priority",
            "rolling_priority",
        ):
            raise ValueError("Explicit FAAB tiebreak required")
        if self.kind != MarketKind.FAAB and self.faab_tiebreak is not None:
            raise ValueError("FAAB tiebreak applies only to FAAB")


def validate_policy(snapshot, policy):
    validate_snapshot(snapshot)
    actual = snapshot.rules.acquisition
    if actual.acquisition_type != policy.raw_acquisition_type or actual.uses_budget != (
        policy.kind == MarketKind.FAAB
    ):
        raise ValueError("Market policy differs from saved league settings")
    if (actual.acquisition_type == "WAIVERS_TRADITIONAL") != (
        policy.kind == MarketKind.TRADITIONAL
    ):
        raise ValueError("Traditional mode cannot be silently reinterpreted")


@dataclass(frozen=True)
class MarketState:
    roster: EvolvingLeagueState
    policy: MarketPolicy
    balances: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class Claim:
    team_id: int
    player_id: int
    destination: int
    drop_id: int | None
    sequence: int
    bid: int = 0


@dataclass(frozen=True)
class Decision:
    claim: Claim
    disposition: str
    reason: str | None = None
    spend: int = 0


@dataclass(frozen=True)
class MarketResult:
    state: MarketState
    decisions: tuple[Decision, ...]


def _validate_market(snapshot, state):
    validate_policy(snapshot, state.policy)
    validate_evolving_state(state.roster, snapshot)
    teams = {t.team_id for t in snapshot.teams}
    balances = dict(state.balances)
    if state.policy.kind == MarketKind.FAAB:
        if (
            len(balances) != len(state.balances)
            or set(balances) != teams
            or any(type(v) is not int or v < 0 for v in balances.values())
        ):
            raise ValueError(
                "Explicit complete nonnegative modeled budget ledger required"
            )
    elif state.balances:
        raise ValueError("Nonbudget market cannot carry balances")


def _transition(snapshot, roster, claim, phase):
    if claim.drop_id is None:
        return add_player(
            roster,
            snapshot,
            team_id=claim.team_id,
            player_id=claim.player_id,
            lineup_slot_id=claim.destination,
            phase=phase,
        )
    return replace_player(
        roster,
        snapshot,
        team_id=claim.team_id,
        drop_player_id=claim.drop_id,
        add_player_id=claim.player_id,
        lineup_slot_id=claim.destination,
        phase=phase,
    )


def resolve_market(
    snapshot,
    state: MarketState,
    claims: tuple[Claim, ...],
    player_order: tuple[int, ...],
):
    """Sequential explicit market clear; only successful legal claims spend budget.

    The supplied player order and arrival sequence are modeled assumptions. This
    does not assume ESPN-specific timing or rival behavior.
    """
    _validate_market(snapshot, state)
    roster = state.roster
    policy = state.policy
    balances = dict(state.balances)
    if (
        len(set(player_order)) != len(player_order)
        or set(player_order) != {c.player_id for c in claims}
        or len({c.sequence for c in claims}) != len(claims)
        or len({(c.team_id, c.player_id) for c in claims}) != len(claims)
    ):
        raise ValueError("Exact unique claim ordering required")
    if any(
        type(c.bid) is not int
        or c.bid < 0
        or type(c.sequence) is not int
        or c.sequence < 0
        or c.team_id not in roster.current_waiver_priority
        or (policy.kind != MarketKind.FAAB and c.bid)
        for c in claims
    ):
        raise ValueError("Invalid modeled claim")
    decisions = []
    free = {
        a.player_id
        for a in roster.availability
        if a.status == AcquisitionAvailability.FREE_AGENT
    }
    groups = [
        (pid, [c for c in claims if c.player_id == pid])
        for pid in player_order
        if pid not in free
    ]
    groups.extend(
        (c.player_id, [c])
        for c in sorted(claims, key=lambda c: c.sequence)
        if c.player_id in free
    )
    acquired = set()
    for player, contenders in groups:
        if player in acquired:
            decisions.extend(Decision(c, "lost_competition") for c in contenders)
            continue
        availability = next(
            (a.status for a in roster.availability if a.player_id == player), None
        )
        if availability == AcquisitionAvailability.WAIVERS:
            if not policy.waiver_processing or policy.kind == MarketKind.FREE_AGENCY:
                decisions.extend(
                    Decision(
                        c,
                        "withheld",
                        "Unresolved waiver boundary or free-agent-only policy",
                    )
                    for c in contenders
                )
                continue
            phase = TransactionPhase.WAIVER
            rank = {team: i for i, team in enumerate(roster.current_waiver_priority)}
            contenders.sort(
                key=lambda c: (
                    -c.bid if policy.kind == MarketKind.FAAB else 0,
                    rank[c.team_id],
                    c.sequence,
                )
            )
        elif availability == AcquisitionAvailability.FREE_AGENT:
            phase = TransactionPhase.FREE_AGENT
            contenders.sort(key=lambda c: c.sequence)
        else:
            decisions.extend(
                Decision(
                    c, "withheld", "Player ownership or availability is unresolved"
                )
                for c in contenders
            )
            continue
        winner = False
        for claim in contenders:
            if winner:
                decisions.append(Decision(claim, "lost_competition"))
                continue
            spend = (
                claim.bid
                if phase == TransactionPhase.WAIVER and policy.kind == MarketKind.FAAB
                else 0
            )
            if (phase == TransactionPhase.FREE_AGENT and claim.bid) or (
                policy.kind == MarketKind.FAAB and spend > balances[claim.team_id]
            ):
                decisions.append(
                    Decision(
                        claim,
                        "rejected",
                        "Invalid free-agent bid or insufficient modeled budget",
                    )
                )
                continue
            try:
                candidate = _transition(snapshot, roster, claim, phase)
            except TransactionStateError as error:
                decisions.append(Decision(claim, "rejected", str(error)))
                continue
            if phase == TransactionPhase.WAIVER and (
                policy.kind == MarketKind.TRADITIONAL
                or policy.faab_tiebreak == "rolling_priority"
            ):
                candidate = apply_successful_waiver_priority(
                    candidate,
                    snapshot,
                    team_id=claim.team_id,
                    assumption_id="modeled_faab_rolling_tiebreak_v1"
                    if policy.kind == MarketKind.FAAB
                    else "successful_traditional_claim_moves_to_last",
                )
            if policy.kind == MarketKind.FAAB:
                balances[claim.team_id] -= spend
            roster = candidate
            acquired.add(player)
            winner = True
            decisions.append(Decision(claim, "acquired", spend=spend))
    result = MarketState(roster, policy, tuple(sorted(balances.items())))
    _validate_market(snapshot, result)
    return MarketResult(result, tuple(decisions))


def evaluate_choice(snapshot, state, claim):
    """Legal hypothetical roster effect with independent weekly and future objectives."""
    _validate_market(snapshot, state)
    # Isolated candidate clear uses the same market contract and budget checks.
    result = resolve_market(snapshot, state, (claim,), (claim.player_id,))
    if result.decisions[0].disposition != "acquired":
        return {
            "disposition": result.decisions[0].disposition,
            "reason": result.decisions[0].reason,
        }
    before = state.roster
    after = result.state.roster
    team = claim.team_id
    week = before.scoring_week
    left = optimize_starting_lineup(
        snapshot, team, week, roster_entries=before.roster_entries
    )
    right = optimize_starting_lineup(
        snapshot, team, week, roster_entries=after.roster_entries
    )
    # Existing missing-as-zero convention cannot establish complete ranking evidence.
    involved = {
        r.player_id
        for r in (*before.roster_entries, *after.roster_entries)
        if r.team_id == team
    }
    projections = {(r.player_id, r.scoring_week): r for r in snapshot.player_weeks}

    def complete(first, final):
        return all(
            (p, w) in projections
            and projections[p, w].projection_class != ProjectionClass.MISSING
            for p in involved
            for w in range(first, final + 1)
        )

    def objective_units(lineup):
        return sum(score_units(a.effective_projection) for a in lineup.assignments)

    weekly = (
        right.total_projected_points - left.total_projected_points
        if complete(week, week)
        else None
    )
    future = None
    if week < snapshot.final_simulation_week and complete(
        week + 1, snapshot.final_simulation_week
    ):
        a, x = value_roster_for_ordering(
            snapshot, before, team, first_scoring_week=week + 1
        )
        b, y = value_roster_for_ordering(
            snapshot, after, team, first_scoring_week=week + 1
        )
        if a.is_complete and b.is_complete:
            future = {
                "delta": b.total_value - a.total_value,
                "exact_ordering_delta": y - x,
            }
    return {
        "disposition": "modeled_legal",
        "weekly_delta": weekly,
        "weekly_ordering_delta": (
            objective_units(right) - objective_units(left) if weekly is not None else None
        ),
        "future": future,
        "conditional": True,
        "before_vacancies": left.vacancy_count,
        "weekly_lineup_complete": left.is_complete and right.is_complete,
        "after_vacancies": right.vacancy_count,
        "spend": result.decisions[0].spend,
    }


def league_capabilities(snapshot):
    validate_snapshot(snapshot)
    rules = snapshot.rules
    return {
        "league_id": snapshot.league_id,
        "season": snapshot.season,
        "team_count": rules.team_count,
        "slots": tuple(
            (s.slot_id, s.capacity, s.kind.value, s.label) for s in rules.lineup_slots
        ),
        "ordinary_capacity": sum(
            s.capacity for s in rules.lineup_slots if s.kind != SlotKind.RESERVE
        ),
        "scoring_stat_ids": tuple(s.stat_id for s in rules.scoring),
        "scoring_overrides": tuple(s.stat_id for s in rules.scoring if s.overrides),
        "acquisition_type": rules.acquisition.acquisition_type,
        "uses_budget": rules.acquisition.uses_budget,
        "trade_enabled": rules.trades.enabled,
        "division_ids": tuple(
            sorted({t.division_id for t in snapshot.teams if t.division_id is not None})
        ),
        "playoff_qualifiers": rules.championship.qualifier_count,
        "reseed": rules.championship.reseed,
        "period_lengths": tuple(
            (p.matchup_period_id, len(p.scoring_weeks))
            for p in snapshot.matchup_periods
        ),
        "unresolved_rules": tuple(
            r.rule_id
            for r in rules.interpretations
            if r.status != InterpretationStatus.UNDERSTOOD
        ),
        "production_market_supported": rules.acquisition.acquisition_type
        == "WAIVERS_TRADITIONAL"
        and not rules.acquisition.uses_budget,
    }


def score_stat_components(snapshot, stat_components, stat_mapping):
    """Explicit reviewed linear stat-ID mapping; no guessed scoring override."""
    validate_snapshot(snapshot)
    rules = snapshot.rules.scoring
    if (
        any(r.overrides for r in rules)
        or set(stat_mapping) != {r.stat_id for r in rules}
        or len(set(stat_mapping.values())) != len(stat_mapping)
    ):
        raise ValueError("Unsupported or incomplete scoring mapping")
    if any(
        name not in stat_components
        or type(stat_components[name]) not in (int, float)
        or not isfinite(stat_components[name])
        for name in stat_mapping.values()
    ):
        raise ValueError("Missing or invalid statistical component")
    return sum(
        (
            Fraction(str(r.points))
            * Fraction(str(stat_components[stat_mapping[r.stat_id]]))
            for r in rules
        ),
        Fraction(0),
    )


def nominate_manager_claim(
    snapshot, state, team_id, choices, *, maximum_candidates, objective
):
    """Interactive ranking retains the cooperative resource limit."""
    from time import monotonic

    return _rank_manager_claim(
        snapshot,
        state,
        team_id,
        choices,
        maximum_candidates=maximum_candidates,
        objective=objective,
        deadline=monotonic() + 5,
    )


def _rank_manager_claim(
    snapshot, state, team_id, choices, *, maximum_candidates, objective, deadline
):
    from time import monotonic

    if (
        type(maximum_candidates) is not int
        or not 1 <= maximum_candidates <= 64
        or objective not in ("vacancy_then_weekly", "vacancy_then_future")
        or any(c.team_id != team_id for c in choices)
        or len(set(choices)) != len(choices)
        or len({c.sequence for c in choices}) != len(choices)
    ):
        raise ValueError("Explicit bounded manager objective required")
    reports = []
    for choice in choices[:maximum_candidates]:
        if deadline is not None and monotonic() >= deadline:
            break
        reports.append((choice, evaluate_choice(snapshot, state, choice)))
    complete = len(reports) == len(choices) and (
        deadline is None or monotonic() < deadline
    )
    ranked = []
    unresolved = 0
    for claim, report in reports:
        if report["disposition"] == "withheld":
            unresolved += 1
        if report["disposition"] != "modeled_legal":
            continue
        vacancy = report["before_vacancies"] - report["after_vacancies"]
        weekly = report["weekly_ordering_delta"]
        future = report["future"]
        if weekly is None or (objective == "vacancy_then_future" and future is None):
            unresolved += 1
            continue
        if vacancy < 0:
            continue
        value = (
            weekly
            if objective == "vacancy_then_weekly"
            else future["exact_ordering_delta"]
        )
        if vacancy > 0 or value > 0:
            ranked.append((vacancy, value, weekly, claim))
    ranked.sort(key=lambda row: (-row[0], -row[1], -row[2], row[3].sequence))
    return {
        "attempted": len(reports),
        "declared": len(choices),
        "unresolved": unresolved,
        "coverage_complete": complete,
        "selected": ranked[0][3] if complete and not unresolved and ranked else None,
        "reports": tuple(reports),
    }


def simulate_windows(snapshot, state, windows):
    """Each window supplies week, explicit player precedence and manager menus."""
    from dataclasses import replace

    from fantasy_football.evolving_state import advance_cycle

    history = []
    for week, order, menus in windows:
        if history or week != state.roster.scoring_week:
            state = replace(
                state,
                roster=advance_cycle(
                    state.roster,
                    snapshot,
                    cycle_id=state.roster.cycle_id + 1,
                    scoring_week=week,
                ),
            )
        if len(set(order)) != len(order) or set(order) != {
            c.player_id for choices, _ in menus.values() for c in choices
        }:
            raise ValueError(f"Invalid declared market population week {week}")
        sequences = [c.sequence for choices, _ in menus.values() for c in choices]
        if len(sequences) != len(set(sequences)):
            raise ValueError(f"Duplicate claim sequence in week {week}")
        reports = {
            team: _rank_manager_claim(
                snapshot,
                state,
                team,
                choices,
                maximum_candidates=64,
                deadline=None,
                objective=objective,
            )
            for team, (choices, objective) in sorted(menus.items())
        }
        if any(r["unresolved"] or not r["coverage_complete"] for r in reports.values()):
            raise ValueError(f"Unresolved market window week {week}: {reports}")
        claims = tuple(r["selected"] for r in reports.values() if r["selected"])
        result = resolve_market(
            snapshot,
            state,
            claims,
            tuple(pid for pid in order if any(c.player_id == pid for c in claims)),
        )
        state = result.state
        history.append((reports, result))
    return tuple(history)


@dataclass(frozen=True)
class MarketWeek:
    result: MarketResult
    reports: dict


@dataclass(frozen=True)
class MarketPlan:
    initial: MarketState
    windows: tuple

    def validate(self, snapshot):
        _validate_market(snapshot, self.initial)
        if snapshot.rules.acquisition.waiver_order_resets is not False:
            raise ValueError("Explicit persistent priority required")
        weeks = tuple(
            range(snapshot.first_simulation_week, snapshot.final_simulation_week + 1)
        )
        if (
            tuple(w for w, _, _ in self.windows) != weeks
            or self.initial.roster.scoring_week != weeks[0]
        ):
            raise ValueError("Exact chronological season windows required")

    def identity(self):
        import hashlib
        import json
        from dataclasses import asdict

        return hashlib.sha256(
            json.dumps(
                asdict(self), sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()


def market_season(snapshot, state, windows, scenario):
    """Project the canonical deterministic season trace onto the offline market interface."""
    from fantasy_football import season_simulator as engine

    season = engine.simulate_deterministic_season(
        snapshot,
        scenario,
        ir_policy=state.roster.ir_policy,
        transaction_policy=engine.WeeklyTransactionPolicy(),
        initial_evolving_state=state.roster,
        _market_plan=MarketPlan(state, tuple(windows)),
    )
    if season.status != engine.SeasonCompletionStatus.COMPLETE:
        raise ValueError(
            f"Incomplete modeled market season: {season.unresolved_capabilities}"
        )
    return tuple(
        (
            w.transaction_result.result,
            w.frozen_team_weeks,
            w.regular_transition.standings
            if w.regular_transition
            else season.final_regular_standings,
            w.postseason_state,
            w.transaction_result.reports,
        )
        for w in season.weeks
    )


def experimental_seeds(order, divisions, qualifiers):
    """Reviewed total order, one champion per division, remaining wild cards."""
    if (
        not order
        or len(set(order)) != len(order)
        or set(order) != set(divisions)
        or None in divisions.values()
        or type(qualifiers) is not int
        or not len(set(divisions.values())) <= qualifiers <= len(order)
    ):
        raise ValueError("Incomplete qualification configuration")
    winners = {}
    for team in order:
        winners.setdefault(divisions[team], team)
    return (*winners.values(), *(t for t in order if t not in winners.values()))[
        :qualifiers
    ]


def reseed_round(seeds, survivors):
    if (
        not survivors
        or len(survivors) % 2
        or len(set(seeds)) != len(seeds)
        or len(set(survivors)) != len(survivors)
        or set(survivors) - set(seeds)
    ):
        raise ValueError("Expected unique even surviving field")
    field = [t for t in seeds if t in survivors]
    return tuple((field[i], field[-1 - i]) for i in range(len(field) // 2))
