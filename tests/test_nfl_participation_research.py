import sqlite3
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from hashlib import file_digest

import pytest

from fantasy_football.nfl_participation_audit import audit
from fantasy_football.nfl_participation_research import (
    SCORING_FIELDS,
    ConditionalOutcome,
    Enrollment,
    Evidence,
    Game,
    Label,
    Member,
    Prior,
    TeamHistory,
    allocate_opportunities,
    compose_distribution,
    prepare_features,
    prepare_team_context,
    reconcile_population,
)


def components(**values):
    return tuple(values.get(field, 0) for field in SCORING_FIELDS)


def at(day):
    return datetime.combine(day, time(), UTC)


def game(week, home="A", away="B"):
    day = date(2023, 9, 4) + timedelta(days=7 * (week - 1))
    return Game(f"g{week}-{home}-{away}", 2023, week, day, home, away, day)


def evidence(day, retrospective=False):
    return Evidence(
        "fixture",
        "a" * 64,
        at(day),
        "retrospective" if retrospective else "reviewed",
        None if retrospective else "Synthetic source review",
    )


def enrollment(week, team="A", other="B", retrospective=False, complete=True):
    target = game(week, team, other)
    return Enrollment(
        target,
        at(target.day - timedelta(days=1)),
        (Member("p", team, "RB"), Member("other", other, "K")),
        (team, other) if complete else (team,),
        evidence(target.day - timedelta(days=2), retrospective),
    )


def prior(week, state="played", counts=(0, 0, 0), team="A", points=None):
    enrolled = enrollment(week, team=team, other="C" if team == "B" else "B")
    label = Label(
        enrolled.game,
        enrolled.members[0],
        state,
        True,
        counts,
        components() if points is None else points,
        Fraction(1, 2) if state == "played" else Fraction(0),
        evidence(enrolled.game.day + timedelta(days=1)),
    )
    return Prior(
        enrolled,
        enrolled.members[0],
        label,
        TeamHistory(enrolled.game, team, (30, 20, 20), True, label.evidence),
    )


def test_enrollment_denominator_distinguishes_missing_inactive_unused_and_zero_played():
    g = game(8)
    members = (
        Member("p", "A", "QB"),
        Member("q", "A", "RB"),
        Member("z", "B", "WR"),
        Member("u", "B", "TE"),
    )
    pool = Enrollment(
        g,
        at(g.day - timedelta(days=1)),
        members,
        ("A", "B"),
        evidence(g.day - timedelta(days=2)),
    )
    labels = tuple(
        Label(
            g,
            m,
            state,
            True,
            (0, 0, 0),
            components(),
            Fraction(0),
            evidence(g.day + timedelta(days=1)),
        )
        for m, state in zip(
            members, ("inactive", "dressed_unused", "played"), strict=False
        )
    )
    report = reconcile_population(pool, labels)
    assert report["coverage"]["enrolled"] == 4
    assert report["coverage"]["unresolved_participation"] == 1
    assert report["coverage"]["inactive"] == 1
    assert report["coverage"]["dressed_unused"] == 1
    assert report["coverage"]["played_zero_opportunities"] == 1
    assert not report["eligible_reviewed_participation"]
    with pytest.raises(ValueError, match="conflicts"):
        reconcile_population(pool, (replace(labels[0], member=Member("p", "B", "QB")),))
    with pytest.raises(ValueError, match="Duplicate"):
        reconcile_population(pool, (labels[0], labels[0]))
    with pytest.raises(ValueError, match="Nonparticipation"):
        replace(labels[0], counts=(1, 0, 0))


def test_chronological_features_keep_zero_and_nonparticipation_and_transfers():
    target = enrollment(8)
    history = (
        prior(1, "played", (0, 19, 0)),
        prior(2, "played", (0, 18, 0)),
        prior(
            3,
            "played",
            (0, 4, 2),
            points=components(rushing_yards=20, receiving_yards=15, receptions=1),
        ),
        prior(4, "inactive"),
        prior(5, "dressed_unused"),
        prior(6, "played", team="B"),
        prior(7, "played", (0, 17, 0)),
        prior(8, "played", (0, 16, 0)),
    )
    status, f = prepare_features(
        target, target.members[0], history, window=4, retrospective=False
    )
    assert status == "prepared"
    assert f.history == ("g6-B-C", "g5-A-B", "g4-A-B", "g3-A-B")
    assert f.participation == Fraction(1, 2)
    assert f.conditional_opportunities == (0, 2, 1)
    assert f.conditional_shares == (0, Fraction(1, 10), Fraction(1, 20))
    assert f.conditional_yards_per_opportunity == (None, 5, Fraction(15, 2))
    assert f.conditional_receptions_per_target == Fraction(1, 2)
    assert f.conditional_yards_per_reception == 15
    assert f.changed_team and f.same_team_games == 3
    assert f.recent_participations == 1
    assert f.recent_snap_delta == 0


def test_missing_selected_history_is_not_backfilled_and_retrospective_cannot_authenticate():
    target = enrollment(8)
    rows = tuple(prior(i) for i in range(1, 7))
    broken = (*rows[:-1], replace(rows[-1], label=None))
    assert prepare_features(
        target, target.members[0], broken, window=4, retrospective=False
    ) == ("incomplete_or_unavailable_history", None)
    retrospective = enrollment(8, retrospective=True)
    assert prepare_features(
        retrospective, retrospective.members[0], rows, window=4, retrospective=False
    ) == ("unverified_target_population", None)
    status, prepared = prepare_features(
        retrospective, retrospective.members[0], rows, window=4, retrospective=True
    )
    assert status == "prepared" and prepared.retrospective
    assert not reconcile_population(retrospective, ())[
        "prospective_population_verified"
    ]
    # A label revised only after target cutoff must not enter a verified feature.
    delayed = replace(
        rows[-1].label, evidence=evidence(target.game.day + timedelta(days=1))
    )
    assert (
        prepare_features(
            target,
            target.members[0],
            (*rows[:-1], replace(rows[-1], label=delayed)),
            window=4,
            retrospective=False,
        )[1]
        is None
    )
    with pytest.raises(ValueError, match="Duplicate historical"):
        prepare_features(
            target, target.members[0], (*rows, rows[-1]), window=4, retrospective=False
        )


@pytest.mark.parametrize("position", ["QB", "RB", "WR", "TE"])
def test_exact_conditional_mixture_and_remainder(position):
    member = Member("p", "A", position)
    assert member.position == position
    atoms = (
        ConditionalOutcome(Fraction(1, 2), (1, 0, 0), components(passing_yards=-25)),
        ConditionalOutcome(
            Fraction(1, 2), (0, 0, 2), components(receiving_yards=20, receptions=2)
        ),
    )
    result = compose_distribution(Fraction(1, 2), atoms)
    assert result["distribution"] == (
        (-1, Fraction(1, 4)),
        (0, Fraction(1, 2)),
        (4, Fraction(1, 4)),
    )
    assert result["expected_points"] == Fraction(3, 4)
    assert result["expected_opportunities"] == (Fraction(1, 4), 0, Fraction(1, 2))
    allocations, remainder = allocate_opportunities(
        Fraction(30), {"p": Fraction(1, 3), "q": Fraction(1, 6)}
    )
    assert sum(allocations.values()) + remainder == 30
    assert remainder == 15
    with pytest.raises(ValueError, match="exceed"):
        allocate_opportunities(Fraction(30), {"p": Fraction(3, 4), "q": Fraction(1, 2)})


def test_team_context_joins_opponent_faced_prior_totals_and_rejects_future_vintage():
    target = enrollment(8)
    history = []
    for week in range(1, 7):
        for home, away, counts in (("A", "C", (30, 20, 10)), ("B", "D", (40, 10, 20))):
            prior_game = game(week, home, away)
            ev = evidence(prior_game.day + timedelta(days=1))
            history.extend(
                (
                    TeamHistory(prior_game, home, counts, True, ev),
                    TeamHistory(prior_game, away, (25, 15, 5), True, ev),
                )
            )
    context = prepare_team_context(target, "A", tuple(history), retrospective=False)
    assert context["own_volume"] == (30, 20, 10)
    assert context["opponent_volume_faced"] == (25, 15, 5)
    assert context["own_games"] == ("g6-A-C", "g5-A-C", "g4-A-C", "g3-A-C")
    assert (
        prepare_team_context(target, "A", tuple(history[:-1]), retrospective=False)
        is None
    )


def test_catalog_metadata_audit_excludes_protected_years_and_never_selects_outcomes(
    tmp_path,
):
    path = tmp_path / "fixture.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE roster_week(season,week,game_type,position,gsis_id,status,source_name,source_line,team)"
        )
        db.execute(
            "INSERT INTO roster_week VALUES(2020,1,'REG','QB','p','ACT','r',1,'A'),(2024,1,'REG','QB','p','ACT','r',2,'A')"
        )
        db.execute(
            "CREATE TABLE games(season,week,game_id,home_team,away_team,game_type)"
        )
        db.execute(
            "INSERT INTO games VALUES(2020,1,'g','A','B','REG'),(2024,1,'protected','A','B','REG')"
        )
        db.execute("CREATE TABLE snaps(season,game_type,position,pfr_player_id)")
        db.execute("INSERT INTO snaps VALUES(2020,'REG','QB','pfr')")
        db.execute("CREATE TABLE pfr_crosswalk(pfr_id,gsis_id)")
        db.execute("INSERT INTO pfr_crosswalk VALUES('pfr','p')")
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    report = audit(path, digest)
    assert report["roster_coverage"] == [(2020, "QB", 1, 1)]
    assert report["candidate_game_coverage"] == [(2020, "QB", 1, 0, 0, 0, 1)]
    assert report["qualified_evaluation_rows"] == 0
    assert not report["outcome_values_read"]
    with pytest.raises(ValueError, match="digest"):
        audit(path, "0" * 64)


def test_zero_participation_and_missing_usage_remain_separate():
    target = enrollment(8)
    history = tuple(prior(i, "inactive") for i in range(1, 7))
    status, f = prepare_features(
        target, target.members[0], history, window=4, retrospective=False
    )
    assert (
        status == "prepared"
        and f.participation == 0
        and f.conditional_opportunities is None
    )
    assert compose_distribution(Fraction(0), ())["distribution"] == ((0, 1),)
    latest = prior(6, "played", (None, None, None))
    status, missing = prepare_features(
        target,
        target.members[0],
        (*history[:-1], latest),
        window=4,
        retrospective=False,
    )
    assert status == "prepared" and missing.participation == Fraction(1, 4)
    assert missing.conditional_opportunities is None


@pytest.mark.parametrize("position,index", [("QB", 0), ("RB", 1), ("WR", 2), ("TE", 2)])
def test_position_specific_features_retain_common_channel_units(position, index):
    original = enrollment(8)
    member = replace(original.members[0], position=position)
    target = replace(original, members=(member, original.members[1]))
    values = [0, 0, 0]
    values[index] = 4
    history = []
    for i in range(1, 7):
        row = prior(i, counts=tuple(values))
        previous_member = replace(row.member, position=position)
        previous_enrollment = replace(
            row.enrollment, members=(previous_member, row.enrollment.members[1])
        )
        previous_label = replace(row.label, member=previous_member)
        history.append(
            Prior(
                previous_enrollment,
                previous_member,
                previous_label,
                row.team_history,
            )
        )
    status, features = prepare_features(
        target, member, tuple(history), window=4, retrospective=False
    )
    assert status == "prepared"
    assert features.conditional_opportunities[index] == 4
    assert features.participation == 1


def test_prior_team_totals_require_exact_settled_game_and_team():
    row = prior(1, counts=(1, 2, 3))
    for bad in (
        replace(
            row.team_history,
            game=game(2),
            evidence=evidence(game(2).day + timedelta(days=1)),
        ),
        replace(row.team_history, team="B"),
        replace(row.team_history, settled=False),
    ):
        with pytest.raises(ValueError, match="Invalid joined prior identity"):
            replace(row, team_history=bad)
    with pytest.raises(ValueError, match="Invalid team-game opportunity evidence"):
        replace(row.team_history, evidence=evidence(row.enrollment.game.day))
    target = enrollment(8)
    history = tuple(prior(i) for i in range(1, 7))
    late = replace(
        history[-1],
        team_history=replace(
            history[-1].team_history, evidence=evidence(target.game.day)
        ),
    )
    status, features = prepare_features(
        target, target.members[0], (*history[:-1], late), window=4, retrospective=False
    )
    assert status == "prepared"
    assert features.conditional_shares is None
