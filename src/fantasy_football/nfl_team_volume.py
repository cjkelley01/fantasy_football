"""Freeze and evaluate protocol v1 without fitting a model."""

import argparse
import json
import platform
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import monotonic

from fantasy_football import nfl_ppr_baseline, nfl_ppr_components, nfl_usage_research
from fantasy_football.nfl_ppr_baseline import _digest, _windows_peak
from fantasy_football.nfl_ppr_components import _metrics
from fantasy_football.nfl_usage_research import valid_count

CATALOG_SHA = "7fb3998ad6f67b723eef9c5e754e364911ded74e63d6633559dc3fbfe24fa38f"
PROTOCOL_SHA = "08fe3206cbb81f22a4c4b7f3b9b0b21515bd261a04a250f78d37b612004df466"
CATEGORIES = ("attempts", "carries", "targets")
POSITIONS = ("QB", "RB", "RB")
PLAYER_THRESHOLDS = (Fraction(1, 2), Fraction(1, 4), Fraction(3, 20))
LIMITS = {
    "seconds": 300,
    "peak_bytes": 512 * 1024**2,
    "players": 40000,
    "artifacts": 100 * 1024**2,
    "workers": 1,
}


@dataclass(frozen=True)
class Fixture:
    game: str
    season: int
    week: int
    day: date
    home: str
    away: str


@dataclass(frozen=True)
class PlayerLine:
    game: Fixture
    team: str
    player: str
    position: str
    counts: tuple
    settled: bool = True


@dataclass(frozen=True)
class Allocation:
    player: str
    share: Fraction
    incumbent: Fraction
    challenger: Fraction


@dataclass(frozen=True)
class Forecast:
    game: str
    team: str
    category: int
    baseline: Fraction
    challenger: Fraction
    team_games: tuple[str, ...]
    opponent_games: tuple[str, ...]
    players: tuple[Allocation, ...]
    remainder_share: Fraction
    baseline_remainder: Fraction
    challenger_remainder: Fraction
    allocation_state: str


def _fixture(line):
    return line if isinstance(line, Fixture) else line.game


def prior_four(lines, target, cutoff):
    eligible = [
        line
        for line in lines
        if ((game := _fixture(line)).season, game.week) < (target.season, target.week)
        and game.day < cutoff - timedelta(days=7)
    ]
    return tuple(
        sorted(
            eligible,
            key=lambda line: (_fixture(line).day, _fixture(line).game),
            reverse=True,
        )[:4]
    )


def original_roster(
    team,
    team_games,
    position,
    index,
    target,
    cutoff,
    roster_by_game,
    player_lines,
    reasons,
):
    selected_ids = {g.game for g in team_games}
    first = roster_by_game.get((team_games[0].game, team), {})
    admitted = []
    for player, appearance in sorted(first.items()):
        if appearance.position != position:
            continue
        history = prior_four(player_lines[player], target, cutoff)
        if len(history) < 4:
            reasons["short_player_history"] += 1
            continue
        dates = [entry.game.day for entry in history]
        if len(set(dates)) != len(dates):
            reasons["ambiguous_player_chronology"] += 1
            continue
        if any(entry.team != team or entry.position != position for entry in history):
            reasons["transfer_or_position_change"] += 1
            continue
        if {entry.game.game for entry in history} != selected_ids:
            reasons["player_history_not_complete_for_team_window"] += 1
            continue
        if any(not e.settled or not valid_count(e.counts[index]) for e in history):
            reasons["missing_historical_player_count"] += 1
            continue
        admitted.append((player, sum(e.counts[index] for e in history)))
    return admitted


def allocate(game, team, category, own, faced, team_ids, opponent_ids, players):
    if (
        len(own) != 4
        or len(faced) != 4
        or not all(valid_count(c) for c in (*own, *faced))
    ):
        raise ValueError(
            "Four explicit historical counts are required per team window."
        )
    total = sum(own)
    baseline = Fraction(total, 4)
    challenger = (baseline + Fraction(sum(faced), 4)) / 2
    if len({player for player, _ in players}) != len(players):
        raise ValueError("Duplicate modeled player.")
    if (
        any(not valid_count(count) for _, count in players)
        or sum(count for _, count in players) > total
    ):
        raise ValueError("Player opportunities exceed the historical team total.")
    allocations = []
    if total:
        for player, count in players:
            share = Fraction(count, total)
            incumbent = Fraction(count, 4)
            if baseline * share != incumbent:
                raise ValueError(
                    "Team baseline allocation differs from the rolling incumbent."
                )
            allocations.append(Allocation(player, share, incumbent, challenger * share))
    remainder = 1 - sum((p.share for p in allocations), Fraction())
    for forecast, modeled in (
        (baseline, [a.incumbent for a in allocations]),
        (challenger, [a.challenger for a in allocations]),
    ):
        if (
            remainder < 0
            or any(x < 0 for x in modeled)
            or sum(modeled) + forecast * remainder != forecast
        ):
            raise ValueError("Opportunity allocation failed exact conservation.")
    state = (
        "zero_team_denominator"
        if not total
        else "no_eligible_modeled_player"
        if not allocations
        else "allocated"
    )
    return Forecast(
        game,
        team,
        category,
        baseline,
        challenger,
        tuple(team_ids),
        tuple(opponent_ids),
        tuple(allocations),
        remainder,
        baseline * remainder,
        challenger * remainder,
        state,
    )


def _encode(data):
    def encode(value):
        if isinstance(value, Fraction):
            return [value.numerator, value.denominator]
        if isinstance(value, date):
            return value.isoformat()
        raise TypeError(type(value).__name__)

    return json.dumps(data, default=encode, sort_keys=True, allow_nan=False).encode()


@dataclass(frozen=True)
class Pair:
    season: int
    week: int
    category: int
    kind: str
    actual: int
    baseline: Fraction
    challenger: Fraction


def _game_rows(db):
    weeks = defaultdict(list)
    games = {}
    for g in db.execute("""
        SELECT game_id,season,week,gameday,home_team,away_team FROM games
        WHERE game_type='REG' AND season BETWEEN 2020 AND 2023
        ORDER BY season,week,gameday,game_id
    """):
        gid, season, week, day, home, away = g
        if not day or not gid or gid in games or not home or not away or home == away:
            raise ValueError("Ambiguous or incomplete schedule identity.")
        game = Fixture(gid, season, week, date.fromisoformat(day), home, away)
        weeks[season, week].append(game)
        games[gid] = game
    return weeks, games


def _read_week(db, season, week, games):
    settled = {
        gid
        for (gid,) in db.execute(
            """
            SELECT game_id FROM games WHERE season=? AND week=? AND game_type='REG'
            AND home_score IS NOT NULL AND away_score IS NOT NULL
        """,
            (season, week),
        )
    }
    totals = {}
    for gid, team, opponent, *counts in db.execute(
        """
        SELECT game_id,team,opponent_team,attempts,carries,targets FROM team_game
        WHERE season=? AND week=? AND season_type='REG'
    """,
        (season, week),
    ):
        _verify_join(games, gid, team, opponent, season, week)
        if (gid, team) in totals:
            raise ValueError("Duplicate team-game count row.")
        totals[gid, team] = tuple(counts)

    reconciled = set()
    for gid, team, a, c, t, n, na, nc, nt in db.execute(
        """
        SELECT game_id,team,sum(attempts),sum(carries),sum(targets),
               count(*),count(attempts),count(carries),count(targets)
        FROM player_game WHERE season=? AND week=? AND season_type='REG'
        GROUP BY game_id,team
    """,
        (season, week),
    ):
        if gid not in games or team not in (games[gid].home, games[gid].away):
            raise ValueError("Player totals have no scheduled team role.")
        for index, (count, non_null) in enumerate(
            zip((a, c, t), (na, nc, nt), strict=True)
        ):
            team_count = totals.get((gid, team), (None,) * 3)[index]
            if valid_count(team_count) and non_null == n:
                if not valid_count(count) or count != team_count:
                    raise ValueError("Team/player opportunity counts disagree.")
                if gid in settled:
                    reconciled.add((gid, team, index))

    players = {}
    for gid, team, opponent, player, position, *counts in db.execute(
        """
        SELECT p.game_id,p.team,p.opponent_team,p.player_id,p.position,
               CASE WHEN p.position='QB' THEN p.attempts END,
               CASE WHEN p.position='RB' THEN p.carries END,
               CASE WHEN p.position='RB' THEN p.targets END,
               (SELECT count(*) FROM players x WHERE x.gsis_id=p.player_id)
        FROM player_game p
        WHERE p.season=? AND p.week=? AND p.season_type='REG'
        ORDER BY p.game_id,p.player_id
    """,
        (season, week),
    ):
        _verify_join(games, gid, team, opponent, season, week)
        *counts, identity_count = counts
        if not player or identity_count != 1 or (gid, player) in players:
            raise ValueError("Duplicate, missing or ambiguous player-game identity.")
        players[gid, player] = PlayerLine(
            games[gid], team, player, position, tuple(counts), gid in settled
        )
    return totals, reconciled, players


def _verify_join(games, gid, team, opponent, season, week):
    g = games.get(gid)
    if (
        g is None
        or (g.season, g.week) != (season, week)
        or {team, opponent} != {g.home, g.away}
    ):
        raise ValueError("Count row disagrees with scheduled team/game identity.")


def freeze(db, guard):
    """Construct forecasts and label joins, without evaluating candidate error."""
    weeks, games = _game_rows(db)
    schedules = defaultdict(list)
    historical_totals = {}
    player_lines = defaultdict(list)
    roster_by_game = defaultdict(dict)
    coverage = defaultdict(Counter)
    features, labels = sha256(), sha256()
    pairs = []
    seen = 0
    remainder_mass = defaultdict(lambda: [0, Fraction(), Fraction(), Fraction()])
    for (season, week), fixtures in weeks.items():
        guard()
        cutoff = min(g.day for g in fixtures)
        forecasts = []
        for g in fixtures:
            for team, opponent in ((g.home, g.away), (g.away, g.home)):
                own = prior_four(schedules[team], g, cutoff)
                against = prior_four(schedules[opponent], g, cutoff)
                for index, category in enumerate(CATEGORIES):
                    diagnostic = coverage[f"{season}/{category}/team"]
                    player_diag = coverage[f"{season}/{category}/player"]
                    diagnostic["scheduled"] += 1
                    if len(own) < 4:
                        diagnostic["short_team_schedule"] += 1
                        continue
                    diagnostic["otherwise_eligible"] += 1
                    if len(against) < 4:
                        diagnostic["short_opponent_schedule"] += 1
                        continue
                    own_counts = tuple(
                        historical_totals.get((h.game, team, index)) for h in own
                    )
                    faced_counts = tuple(
                        historical_totals.get(
                            (h.game, h.away if h.home == opponent else h.home, index)
                        )
                        for h in against
                    )
                    if None in own_counts or None in faced_counts:
                        diagnostic["missing_selected_team_evidence"] += 1
                        continue
                    members = original_roster(
                        team,
                        own,
                        POSITIONS[index],
                        index,
                        g,
                        cutoff,
                        roster_by_game,
                        player_lines,
                        player_diag,
                    )
                    forecast = allocate(
                        g.game,
                        team,
                        index,
                        own_counts,
                        faced_counts,
                        [h.game for h in own],
                        [h.game for h in against],
                        members,
                    )
                    forecasts.append(forecast)
                    diagnostic["forecast"] += 1
                    player_diag[forecast.allocation_state] += 1
                    player_diag["forecast_player_slots"] += len(forecast.players)
                    mass = remainder_mass[f"{season}/{category}"]
                    mass[0] += 1
                    mass[1] += forecast.remainder_share
                    mass[2] += forecast.baseline_remainder
                    mass[3] += forecast.challenger_remainder
                    features.update(
                        _encode([season, week, cutoff, asdict(forecast)]) + b"\n"
                    )

        # The complete weekly forecast set is frozen before fetching this week's labels.
        totals, reconciled, players = _read_week(db, season, week, games)
        seen += sum(p.position in POSITIONS for p in players.values())
        if seen > LIMITS["players"]:
            raise ValueError("Scoped labeled player-game budget exceeded.")
        otherwise = [set() for _ in CATEGORIES]
        for line in players.values():
            for index, category in enumerate(CATEGORIES):
                if line.position != POSITIONS[index]:
                    continue
                d = coverage[f"{season}/{category}/player"]
                d["observed_position_rows"] += 1
                prior = prior_four(player_lines[line.player], line.game, cutoff)
                if (
                    len(prior) == 4
                    and len({p.game.day for p in prior}) == 4
                    and all(
                        p.position == line.position
                        and p.settled
                        and valid_count(p.counts[index])
                        for p in prior
                    )
                ):
                    d["otherwise_rolling_eligible"] += 1
                    otherwise[index].add((line.game.game, line.player))
        matched = [set() for _ in CATEGORIES]
        for f in forecasts:
            index, category = f.category, CATEGORIES[f.category]
            td = coverage[f"{season}/{category}/team"]
            pd = coverage[f"{season}/{category}/player"]
            team_verified = (f.game, f.team, index) in reconciled
            if team_verified:
                td["matched"] += 1
                pairs.append(
                    Pair(
                        season,
                        week,
                        index,
                        "team",
                        totals[f.game, f.team][index],
                        f.baseline,
                        f.challenger,
                    )
                )
            else:
                td["unresolved_target"] += 1
            for allocation in f.players:
                identity = (f.game, allocation.player)
                actual = players.get(identity)
                if actual is None:
                    pd["forecast_without_stat_row"] += 1
                elif actual.team != f.team or actual.position != POSITIONS[index]:
                    pd["target_affiliation_or_position_mismatch"] += 1
                elif identity not in otherwise[index]:
                    raise ValueError(
                        "Player forecast falls outside the independently defined rolling cohort."
                    )
                else:
                    pd["matched_identity_before_label_check"] += 1
                    if (
                        not team_verified
                        or not actual.settled
                        or not valid_count(actual.counts[index])
                    ):
                        pd["unresolved_target"] += 1
                        continue
                    matched[index].add(identity)
                    pd["matched"] += 1
                    pairs.append(
                        Pair(
                            season,
                            week,
                            index,
                            "player",
                            actual.counts[index],
                            allocation.incumbent,
                            allocation.challenger,
                        )
                    )
        for index, category in enumerate(CATEGORIES):
            d = coverage[f"{season}/{category}/player"]
            d["rolling_eligible_without_matched_label"] += len(
                otherwise[index] - matched[index]
            )

        labels.update(
            _encode(
                [
                    season,
                    week,
                    sorted(reconciled),
                    sorted((k, totals[k]) for k in totals),
                    [asdict(p) for p in players.values()],
                    [sorted(group) for group in otherwise],
                ]
            )
            + b"\n"
        )
        for g in fixtures:
            schedules[g.home].append(g)
            schedules[g.away].append(g)
        for gid, team, index in reconciled:
            historical_totals[gid, team, index] = totals[gid, team][index]
        for p in players.values():
            player_lines[p.player].append(p)
            roster_by_game[p.game.game, p.team][p.player] = p

    diagnostics = {
        f"{season}/{position}/{'mapped_missing_stat' if mapped else 'unmapped_snap'}": count
        for season, position, mapped, count in db.execute("""
            SELECT g.season,s.position,x.gsis_id IS NOT NULL,count(*)
            FROM snaps s JOIN games g USING(game_id)
            LEFT JOIN pfr_crosswalk x ON x.pfr_id=s.pfr_player_id
            LEFT JOIN player_game p ON p.game_id=s.game_id AND p.player_id=x.gsis_id
            WHERE g.season BETWEEN 2020 AND 2023 AND g.game_type='REG'
            AND g.home_score IS NOT NULL AND g.away_score IS NOT NULL
            AND s.offense_snaps>0 AND s.position IN ('QB','RB','FB') AND p.player_id IS NULL
            GROUP BY g.season,s.position,x.gsis_id IS NOT NULL
        """)
    }
    return {
        "feature_sha256": features.hexdigest(),
        "label_sha256": labels.hexdigest(),
        "paired_cohort_sha256": sha256(_encode([asdict(p) for p in pairs])).hexdigest(),
        "coverage": coverage,
        "remainder_mass": remainder_mass,
        "unique_scoped_player_games": seen,
        "positive_snaps_without_resolved_stat_row": diagnostics,
    }, pairs


def summarize(rows):
    if not rows:
        return {"rows": 0}
    left = [p.baseline - p.actual for p in rows]
    right = [p.challenger - p.actual for p in rows]
    return {
        "rows": len(rows),
        "baseline": _metrics(left),
        "challenger": _metrics(right),
        "paired_mae_change": sum(
            abs(b) - abs(a) for a, b in zip(left, right, strict=True)
        )
        / len(rows),
    }


def evaluate(pairs, coverage, guard):
    groups = defaultdict(list)
    for p in pairs:
        if p.season not in range(2020, 2024):
            raise ValueError("Protected years are outside protocol v1.")
        groups[p.season, p.category, p.kind].append(p)
    report = {}
    for season in range(2020, 2024):
        for index, category in enumerate(CATEGORIES):
            for kind in ("team", "player"):
                guard()
                key = f"{season}/{category}/{kind}"
                rows = groups[season, index, kind]
                weeks = defaultdict(list)
                for p in rows:
                    weeks[p.week].append(p)
                d = coverage.get(key, {})
                denominator = d.get(
                    "otherwise_eligible"
                    if kind == "team"
                    else "otherwise_rolling_eligible",
                    0,
                )
                if d.get("matched", 0) != len(rows) or len(rows) > denominator:
                    raise ValueError(
                        "Paired cohort and independent coverage denominator disagree."
                    )
                ratio = Fraction(len(rows), denominator) if denominator else Fraction()
                result = summarize(rows)
                weekly = {week: summarize(items) for week, items in weeks.items()}
                result.update(
                    {
                        "coverage": ratio,
                        "pre_outcome_denominator": denominator,
                        "weekly": weekly,
                        "zero": summarize([p for p in rows if p.actual == 0]),
                        "positive": summarize([p for p in rows if p.actual > 0]),
                    }
                )
                if season == 2023:
                    improvement = -result.get("paired_mae_change", 0)
                    wins = sum(r["paired_mae_change"] < 0 for r in weekly.values())
                    left = [p.baseline - p.actual for p in rows]
                    right = [p.challenger - p.actual for p in rows]
                    result["checks"] = {
                        "coverage": ratio
                        >= (Fraction(9, 10) if kind == "team" else Fraction(1, 2)),
                        "weeks": len(weeks) >= 12,
                        "absolute_mae": improvement
                        >= (
                            Fraction(1, 2)
                            if kind == "team"
                            else PLAYER_THRESHOLDS[index]
                        ),
                        "relative_mae": bool(rows)
                        and improvement * len(rows) >= sum(map(abs, left)) / 50,
                        "rmse": bool(rows)
                        and sum(x * x for x in right)
                        <= Fraction(51, 50) ** 2 * sum(x * x for x in left),
                        "weekly_wins": bool(weeks) and 3 * wins >= 2 * len(weeks),
                    }
                    result["weeks_won"] = wins
                report[key] = result
    decisions = {
        category: all(
            all(report[f"2023/{category}/{kind}"]["checks"].values())
            for kind in ("team", "player")
        )
        for category in CATEGORIES
    }
    return report, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "evaluate"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("receipt_dir", type=Path)
    parser.add_argument("--authorization", type=Path)
    args = parser.parse_args()
    if args.mode == "evaluate" and args.authorization is None:
        parser.error(
            "Historical evaluation requires a separately granted execution receipt."
        )
    start = monotonic()

    def guard():
        if (
            monotonic() - start >= LIMITS["seconds"]
            or _windows_peak() > LIMITS["peak_bytes"]
        ):
            raise RuntimeError("Wall time or peak working-set limit exceeded.")

    def write(name, data):
        content = _encode(data) + b"\n"
        if (
            len(content)
            + sum(p.stat().st_size for p in args.receipt_dir.iterdir() if p.is_file())
            > LIMITS["artifacts"]
        ):
            raise RuntimeError("Private artifact limit exceeded.")
        with (args.receipt_dir / name).open("xb") as stream:
            stream.write(content)

    try:
        guard()
        path = Path(__file__).resolve()
        protocol = path.parents[2] / "docs" / "TEAM_VOLUME_ALLOCATION_PROTOCOL_V1.md"
        if _digest(args.catalog) != CATALOG_SHA or _digest(protocol) != PROTOCOL_SHA:
            raise ValueError(
                "Catalog or frozen protocol bytes differ from the accepted pin."
            )
        with closing(
            sqlite3.connect(
                args.catalog.resolve().as_uri() + "?mode=ro&immutable=1", uri=True
            )
        ) as db:
            cohort, pairs = freeze(db, guard)
        receipt = {
            **cohort,
            "catalog_sha256": CATALOG_SHA,
            "protocol_sha256": PROTOCOL_SHA,
            "limits": LIMITS,
            "years": {"development": [2020, 2021, 2022], "reused_validation": [2023]},
            "environment": {
                "python": platform.python_version(),
                "os": platform.platform(),
                "sqlite": sqlite3.sqlite_version,
            },
            "source_sha256": {
                Path(p).name: _digest(Path(p))
                for p in (
                    __file__,
                    nfl_ppr_baseline.__file__,
                    nfl_ppr_components.__file__,
                    nfl_usage_research.__file__,
                )
            },
        }
        guard()
        if args.mode == "freeze":
            write("freeze.json", receipt)
            return
        frozen = args.receipt_dir / "freeze.json"
        approval = json.loads(args.authorization.read_bytes())
        if _encode(receipt) != _encode(json.loads(frozen.read_bytes())) or approval != {
            "scope": "one_protocol_v1_historical_comparison",
            "freeze_sha256": _digest(frozen),
        }:
            raise ValueError(
                "Frozen cohort or separate execution receipt does not match."
            )
        write(
            "execution-start.json",
            {
                "freeze_sha256": _digest(frozen),
                "authorization_sha256": _digest(args.authorization),
            },
        )
        report, decisions = evaluate(pairs, cohort["coverage"], guard)
        guard()
        write(
            "results.json",
            {
                "report": report,
                "continuation": decisions,
                "freeze_sha256": _digest(frozen),
                "seconds": monotonic() - start,
                "peak_working_set_bytes": _windows_peak(),
            },
        )
    except Exception as error:
        write("failure.json", {"stage": args.mode, "reason": str(error)})
        raise


if __name__ == "__main__":
    main()
