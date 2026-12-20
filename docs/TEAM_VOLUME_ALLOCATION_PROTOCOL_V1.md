# Team volume and player allocation protocol v1

Status: Proposed frozen design for independent review. No evaluator, fit, or
execution authorization. Upstream f8f15ecf65712081d82594cc4eb7241affac53d1.
Pinned catalog SHA-256
7fb3998ad6f67b723eef9c5e754e364911ded74e63d6633559dc3fbfe24fa38f.

Scope: NFL regular-season team-game attempts, carries and targets, evaluated
independently. At the player level evaluate QB attempts, RB carries, and RB
targets. Use audited catalog schedule, team and player statistics and uniquely
mapped GSIS identities only. Require unique team and opponent roles, a final
reconciled game and explicit nonnegative target counts for scoring. Missing
labels exclude the scoring row and are counted, never assigned zero.

Information boundary: cutoff is the earliest verified scheduled date in the
target week. A historical input must be from a strictly earlier NFL week and
have game date strictly earlier than cutoff minus seven days. Use prior
settled regular-season games across season boundaries within 2020-2023 only.
Require exactly the latest four eligible games of the current team and
opponent for the team experiment. Do not backfill missing selected results.
Use target schedule/team roles as retrospective context. No realized
target-game stats, snaps, participation, results, or team totals in forecasts.

Common team cohort: for each target category, require four complete prior
team totals and four complete prior opposing-team totals faced, plus the
explicit current team label only at scoring. The baseline is the mean of
the current team's four totals. The challenger averages that baseline and
the opponent's mean volume faced. Use exact rational arithmetic. Preserve
explicit zero totals. Do not tune the one-half blend.

Common player evaluation: freeze predicted player-team membership before
reading any target-game player rows. A player must have the same relevant
position and actual affiliation with this team in their latest four
eligible observed player-stat games, and a unique explicit same-position
count row for every one of the team's selected four games. Establish the
assignment from prior-only observations, not the target player's team
label. Require a unique latest recorded player-team across league-wide
eligible evidence; conflicting ties are withheld. Unknown transfers,
role changes, short histories, and absent selected stats remain unmodeled.
Only score a forecast if the final player label explicitly matches the
frozen game, team, position and player. Report exclusions and target rows
missing a forecast, including confirmed participants without stat rows.
This is observed-stat conditional evaluation and does not certify a complete
cutoff-time player pool or unconditional pregame accuracy.

Allocation: for each team/category, compute modeled player shares as the
sum of each player's explicit counts in the four team games divided by
the sum of those exact team totals. Require source reconciliation and
a summed modeled share from zero through one. Assign one minus that sum
to the remainder. For each forecast team total multiply by those shares
and the remainder, and assert exact conservation and nonnegativity before
scoring. A zero share produces zero; if the team historical denominator
is zero, withhold the player allocation and report it while still scoring
the team forecast. Never normalize only over observed target-game players.
The incumbent player forecast is equal-weight mean over the same four
approved player games. Compare it with challenger team volume times the
frozen share and report baseline team volume times that same share as an
attribution control. In this fixed-window design the control is algebraically
the rolling incumbent; require exact equality as an internal check. Score
no outcome assigned to the remainder itself unless independent completeness
supports it; always report remainder mass and forecast conservation.

Temporal scoring: 2020-2022 development diagnostics and 2023 reused
validation. No tuning, 2024-2025 scoring or final holdout opening. Historical
publication vintages are unverified. Separately sealed prospective evaluation
and an accepted cutoff-time player pool are required for wider claims.

Continuation screens on 2023 matched rows: team MAE must improve at least
0.50 opportunities and 2% relative for each candidate target, RMSE may
worsen at most 2%, and paired weekly MAE must be strictly lower in at least
two-thirds of comparable weeks. The player screen uses the same relative,
RMSE and weekly rules, with minimum absolute gains of 0.50 QB attempts,
0.25 RB carries and 0.15 RB targets. A target advances only if both
corresponding screens and coverage requirements pass. Report MAE, RMSE,
bias, paired absolute-error change, weekly windows, explicit zero/positive
groups, remainder mass, and coverage by target and exclusion reason. Require
at least 12 comparable validation weeks, at least 90% eligible team-game
coverage and at least 50% match coverage of otherwise rolling-eligible
same-position player validation rows per category; report raw denominators.
Failing coverage is a no-go for wider study, not a reason to change the cohort.

Proposed maximum: one offline session, one worker, five minutes,
512 MiB peak working memory, 40,000 unique labeled player-games plus team
aggregates, and 100 MiB additional private artifacts. Before execution
pin exact code/dependency/runtime identity, full feature/label cohort
digests, coverage assertions and exclusive start receipt. Synthetic tests
must prove conservation, transfer withholding, zeros, missing/ambiguous
joins and invariance of predictors to all target outcome mutations. Stop
on mismatch or exceeded limits, retain the failure receipt, no retry.
