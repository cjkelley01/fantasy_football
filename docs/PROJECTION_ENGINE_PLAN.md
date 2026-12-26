# Projection Engine Plan

This supporting research roadmap details [Intelligence & Reliability Package 3](INTELLIGENCE_RELIABILITY_PLAN.md#3-projection-engine) and implements the research direction in the [Master Plan](MASTER_PLAN.md#forecasts-simulation-and-research). [WR-019](BACKLOG.md#outcome-calibration-and-scientific-promotion) owns actionable status and authorization. [DATA](DATA.md#research-source-trust) owns temporal/source trust, [METHODOLOGY](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns analytical policy, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) owns executable identity and [VALIDATION](VALIDATION.md#empirical-validity) owns evidence and promotion. No collection, production model change, new dependency, or paid service is authorized by this roadmap.

## July 2027 projection dispositions

Maximize forecasting accuracy and decision usefulness. Compare ESPN, permitted
external consensus, enhanced external forecasts, independent models and
hybrid/ensemble candidates on matched tasks where justified. Independent
forecasts are a desirable research and development target. A fully independent
engine is not required for launch. Preserve modular interfaces and validate
methods separately by position, horizon and predictive component; one method
need not dominate all tasks. Favor generalizable NFL evidence and population
assumptions, with league-specific scoring and rules applied through verified
contracts. Manager-specific behavioral adjustments require separate evidence
of incremental value and protection against overfitting scarce league history.
Investigate access, licensing, cost, cutoff/vintage, scoring, identity and
coverage for external sources before acquisition; no new data acquisition is
authorized here. Keep implementation completeness, scientific acceptance,
operational integration and default-provider selection distinct. At May 31
freeze record scientific readiness, supported horizons, CGL scoring
compatibility, operational reliability and fallback behavior for each
candidate. ESPN remains the accepted incumbent and fallback. Record the
accepted provider and scope at freeze; an ESPN-based release remains eligible
subject to independent scientific, operational and release gates. Do not promote a model based on retrospective
conditional or reused validation evidence. Weekly evidence does not establish
preseason prediction or authenticated publication timing.

Track A requires a reviewed dataset, digest, stage review and execution
authorization. The original private artifact remains unresolved; qualifying
a distinct retained 2026 cohort is the preferred next evidence increment. B1 preserves the six-game pilot and 2027 prospective
strategy while permitted cutoff-time evidence remains blocked. B2 #314
merged the bounded contextual comparison, which did not meet its continuation
screen. Rolling remains the research incumbent for that comparison; merge is
not scientific promotion. Preserve the earlier experiments, negative result
and research incumbents. No automatic empirical reruns or final holdout
opening. Scope a follow-up only for a concrete evidence-backed hypothesis
under a reviewed protocol and execution grant.

See the [launch milestones](MASTER_PLAN.md#delivery-sequence-and-release).

## Historical-first feasibility

Use the existing historical projection audit, dataset materialization, trust gates, and calibration tooling. The prior bounded ESPN study found 5,000 structural weekly forecast/actual pairs and zero authenticated-pregame pairs. [Retained evidence](VALIDATION.md#what-the-retained-evidence-supports) distinguishes what was retrieved from what can be claimed at a particular cutoff.

Start the weekly benchmark with the [approved ESPN game-time assumption](DATA.md#research-source-trust), existing historical evidence and a preregistered cohort, scoring signature and evaluation protocol. Authenticated pregame collection is optional for claims requiring actual publication time and does not block weekly modeling or backtesting. Verify pagination, missingness, scoring components, signed values, explicit zeros, source/split identities, versions and revisions. Keep provider availability, forecast generation, collection and target times separate. Use chronological training, validation and sealed-test partitions. Enforce our feature timestamps at the prediction cutoff and exclude target or post-cutoff data. The ESPN game-time comparator belongs to comparable game-time weekly tasks. Its use as an earlier-week, ROS or preseason feature requires separate as-of evidence. Propose additional collection only for a demonstrated independent requirement.

## Research gates

| Phase | Question and exit evidence |
|---|---|
| P0 Feasibility | First resolve historical ESPN coverage, component/split mapping, cutoff, population and scoring (F01–F04, F07). For an approved follow-up, investigate nflverse coverage and identity (F05–F06), as-of availability/usage (F08), optional weather, market and rankings data (F09–F10), compute/storage and permitted use (F11–F12), historical extended horizons (F13), repository compatibility (F14), and prospective gap/cost analysis (F15). Report a bounded go/no-go. |
| P1 Historical foundation | Reproducible permitted data, league-agnostic player/game identities, audited cross-provider joins, dated context, source versions, scoring reconciliation and as-of inputs. Select storage after workload evidence. |
| P2 ESPN benchmark | Evaluate eligible player-games using the approved ESPN game-time assumption. Report coverage, missingness, timing limitations and our models' feature cutoffs. Freeze the comparator, cohorts and held-out scoring protocol before evaluation. |
| P3 Outcome calibration | Compare the existing provisional Normal with residual, distributional and pooled candidates. Evaluate proper scores, coverage, sharpness, tails, decision sensitivity and runtime. Preserve policy-imputed-zero identity and exclude imputation from raw projection pairs. |
| P4-P5 Hybrid and independent models | Begin with a bounded hybrid against a simple chronological baseline, then evaluate independent inputs and models with proven feature cutoffs. Add specialization or ensembles only with measured incremental value and reliability. |
| P6–P8 Components, horizons and dependence | Validate position-specific components, weekly/future-week/ROS/preseason horizons and any within-game or cross-week dependence independently. Keep conditional live remainder research under WR-015. |
| P9 Promotion | Require approved versioned artifacts, reproducibility, protected holdout, leakage controls, calibration, decision and operational acceptance, monitoring and rollback. Keep training, forecast generation and promotion separate. |

Use free, permitted data first. Verify each source’s access, retention, training and sharing terms before adoption. Avoid name-only joins and holdout reuse. Report negative results and sampling, model and data limitations. CGL replay and simulated outcomes do not establish observed championship calibration. Keep fair comparisons on common populations and cutoffs while making missing coverage visible. No source must replace ESPN for 2027.

## First saved ESPN benchmark protocol

**Input and scope.** Use the retained schema-2 materialization from the
2024 and 2025 study and its reviewed receipt. Require the pinned dataset
digest, selected weeks 1, 8, 14 and 17 in each season, one scoring signature,
and consistent weekly source-1/split-1 projections and source-0/split-1 actuals.
Inventory coverage, missing pairs, genuine zeros, policy-imputed values and
positions. Keep signed forecasts and scores. Reconcile the scoring signature
to the archived settings and inspect component agreement where saved evidence
supports it. Do not mix scoring formats or treat the returned historical
configuration as independent proof of game-date rules.

Historical ESPN weekly projections are treated as game-time projections for modeling and evaluation, although their exact pregame publication timestamps cannot be independently verified.

Run the offline, read-only coverage preflight against the approved private
artifact. Use the digest from the reviewed receipt, not a value copied from an
unverified file. The preflight parses at most 64 MiB, checks dataset identity,
ordered nonoverlapping windows and source scope, and emits aggregate counts.
It neither scores candidates nor authorizes evaluation.

```powershell
python -m fantasy_football.espn_benchmark_preflight <saved-dataset.json> --dataset-sha256 <reviewed-dataset-digest>
```

**Temporal protocol.** Train on the four selected 2024 weeks. Use 2025 weeks
1 and 8 for validation. Freeze configurations and any selected candidate
before opening the 2025 weeks 14 and 17 final readout. Those weeks already
contributed to the prior study's aggregate evaluation. Keep this readout
restricted during this run and label it a repeat benchmark, with no claim
to a scientifically untouched holdout. Promotion requires a new, genuinely
unseen chronological holdout approved before opening it. No features other
than the eligible game-time projection and verified group identifiers enter
this first comparison. Actuals are labels only. Check that no validation or
restricted-final rows enter fitting or pooling.

**Predeclared methods.** Point comparator: raw ESPN weekly projection.
Distribution comparator: current provisional Normal, mean equal to the
supported raw projection and scale equal to 4.0 plus 0.2 times its absolute
value, on this raw-pair cohort. Report the actual production numerical
contract and any deterministic quadrature approximation. Candidates:
projection-band empirical residuals and position-by-projection empirical
partial pooling from the existing research library. Fix bin edges 5 and 15,
a group floor of 100, shrinkage strength 100, density bandwidth floor 0.25,
and 101 quadrature points where applicable. Distinguish the existing fitted
Normal residual candidate from the production comparator. The offline [game-time evaluator](../src/fantasy_football/espn_game_time_evaluation.py)
reuses the existing research candidate and score helpers. Both stages fit
only 2024. The fixed production Normal comparator uses its exact analytic
distribution for CRPS, log score, PIT and quantiles; it does not fit a
Normal residual model or use quadrature. The existing public exploratory
modes are unchanged. Review the validation result, subgroup and tail
diagnostics and frozen candidate before invoking the separate final stage
against the same pinned dataset digest. If no candidate passes or reviewers
withhold approval, there is no candidate final evaluation. The enclosing
operator session must enforce the approved time, worker and no-retry budget.
The restricted-final function is an operator-controlled primitive. It
checks the dataset digest and candidate ID, but does not establish that the
caller-supplied review came from validation or that anyone approved it.
Before stage two, the operator must independently verify the saved
validation receipt and record approval of the exact frozen candidate.
The ten-minute, one-worker, no-retry limit remains externally enforced.
No evaluator is wired into an application route, scheduler or retrieval
workflow.

**Decision and budget for approval.** No execution has been authorized.
Request one serial offline local session capped at ten minutes, one CPU
worker, one validation pass over the two candidates and one restricted-final
pass for the selected candidate and comparator, no retries or season paths.
Stop on a missing pinned artifact, ambiguous scoring or source identity,
overlapping time partitions, fewer than 500 eligible pairs per partition,
or exceeded time or resource budget. These counts are adequacy screens,
not scientific power claims. Report paired MAE, RMSE, bias and CRPS, interval
coverage and width (50/80/90%), PIT, zero-outcome and tail diagnostics,
position and projection-band support and runtime. Show decision sensitivity
only as an offline diagnostic on groups with verified comparable inputs:
record whether candidate means reverse same-week within-position pair
ordering and compare those disagreements with realized order, counting ties
separately. This is not evidence about legal lineup or season decision value.

Advance a candidate to genuinely held-out research only if validation shows
an improvement in mean CRPS on the paired cohort, with no more than a
proposed 5-percentage-point increase in absolute 80% or 90% coverage error
and no material unexplained sign, zero, tail or position deterioration.
Confirm the direction on the restricted final readout. Display week-level
variation and sparse strata; a weak, contradictory or underpowered result
is inconclusive or a no-go. These thresholds require approval before
evaluation and cannot promote a model. Independent scientific promotion also
requires untouched evidence, decision impact and runtime assessment, an
approved model identity, and a tested rollback.

### Calibration reporting and 2026 evidence disposition

The staged evaluator now reports per-position MAE, RMSE, signed mean error,
CRPS and interval coverage/width from the same forecast calculations.
Paired CRPS differences are challenger minus incumbent on identical ordered
rows; absolute improvement reverses that sign and relative improvement
divides by incumbent mean CRPS (null for zero denominator). Weekly paired
summaries retain their actual denominators. Preflight reports mutually
exclusive missing-only and missing-both counts by partition and position.
Monotonic elapsed times are observations, excluded from candidate selection.
Two weeks cannot establish robust week-clustered uncertainty. The evaluator
accepts an optional externally verified player-week to NFL game mapping for
descriptive leave-one-game-out sensitivity, with a digest of matched
membership. It requires complete mapping and at least two games; missing
or incomplete mapping is unavailable or inconclusive. The schema-2 artifact
does not authenticate game membership. The operator must independently pin
and review the mapping before use. These ranges are not confidence
intervals. The numeric continuation screen and frozen candidates are unchanged.

A read-only local inventory (aggregate evidence only) found 19 distinct
2026 canonical documents across 90 readable snapshot stores, with one
canonical scoring-configuration signature and no observed digest mismatch
in the canonical documents or 790 inspected player-information payloads.
For current-week rows with a unique NFL game and saved retrieval completion
strictly before its listed kickoff, selecting the latest such observation
per player-week gave:

| Week | Population | Raw projection | Unique observed raw actual | Structural pair |
| --- | ---: | ---: | ---: | ---: |
| 10 | 644 | 560 | 0 | 0 |
| 11 | 603 | 522 | 0 | 0 |
| 12 | 734 | 646 | 709 | 622 |
| 13 | 646 | 568 | 598 | 527 |
| 14 | 693 | 607 | 0 | 0 |

The candidate matched weeks have the following raw ESPN position-ID
coverage (population / projection / unique actual / structural pair).

| Position ID | Week 12 | Week 13 |
| --- | --- | --- |
| 1 (QB) | 100 / 80 / 95 / 75 | 87 / 69 / 81 / 64 |
| 2 (RB) | 165 / 152 / 158 / 145 | 146 / 133 / 132 / 120 |
| 3 (WR) | 249 / 220 / 244 / 216 | 220 / 195 / 205 / 183 |
| 4 (TE) | 151 / 126 / 147 / 122 | 132 / 111 / 123 / 104 |
| 5 (K) | 37 / 36 / 36 / 35 | 33 / 32 / 31 / 30 |
| 16 (D/ST) | 32 / 32 / 29 / 29 | 28 / 28 / 26 / 26 |

The historical backfill structural pair counts by week 1?10 are 561, 571,
588, 596, 568, 537, 542, 542, 599 and 43; later weeks contain no matched
actuals in that retained artifact. The registered Week 15 evidence
directory was not accessible as a local saved bundle in this inventory;
task metadata access was denied. No task was changed or executed.

The structural joins use the same canonical scoring configuration and
unique raw weekly source-0/split-1 totals; 18 conflicting actual keys across
the inspected pool are unresolved. This inventory does not authenticate
historical clock authority, final settlement, population completeness,
cross-snapshot player affiliation, scoring source equivalence or previously
unseen outcomes. Later-week projections are excluded from this current-week
inventory. The prior retrospective backfill has 2026 rows for all 18 weeks,
structural pairs in weeks 1?10 only (5,104 across weeks 1?9 and 43 in week
10), and explicitly unverified retrospective projection timing. Its
earlier screened report contains 43 week-10 pairs, already exposed to
evaluation. Treat all retained 2026 evidence as previously inspected or
exposure unresolved. No protected holdout is declared.

Original 2024/2025 materialization recovery remains desirable, but is
not a dependency for future predictive development. Recover original
raw player pages, scoring responses, manifest, exact retrieval times and
dataset/report identities where available. Offline reconstruction from
those original inputs can preserve identity only if all original source
and build inputs reconcile. The existing networked historical workflow
both retrieves and evaluates: new historical retrieval needs separate
authorization, a new digest and review, with retrospective timing disclosed.
A distinct 2026 dataset would require source-bound projection/outcome joins,
settlement and identity verification, a predeclared population and cutoff,
scoring reconciliation, and new partition review. Weeks 12?13 are the
strongest currently identified candidate for timestamped evidence feasibility;
they are not admitted evaluation rows or a sufficient protected cohort.
No empirical scoring occurred in this inventory.

For 2027, reuse immutable snapshot/raw-source storage, saved UTC retrieval
times, NFL game identity and source-specific game-state evidence, scoring
configuration, snapshot digests, and the existing stopped-service backup
procedure. Before prospective enrollment, implement or independently
verify a registered cutoff per game/week, trustworthy capture clock and
kickoff revisions, complete enrolled-population ledger with missing and
availability states, verified affiliation/participation and final corrected
outcome reconciliation, immutable candidate/build/partition freeze, and
controlled protected readout. Keep game/week grouping and original
scoring/identity evidence. Use the intended host and existing authorized
capture workflow after supervised recovery acceptance; schedule changes,
new collection and unattended activation remain separate approvals.
Track B next prioritizes participation and changing player roles with
a complete pregame pool, explicit unused/inactive/zero/missing distinctions
and remainder accounting. The rolling benchmark and ESPN incumbent stay
in force.

**Later data foundation.** Inventory eligible NFL source terms, versioned
player and game IDs, schedules, components, scoring reproduction and dated
roster/usage/injury context before requesting any acquisition. Confirm
cross-provider joins and as-of provenance before using features. First
calibrate outcomes, then evaluate hybrid and independent predictions.
Future-week, ROS and preseason forecasts need true horizon vintages;
dependence needs joint player/game data and separate validation. No ingestion
or paid service is part of this protocol.

## Track B private NFL catalog pilot

Track B starts independently of the approved saved ESPN outcome research.
The audited 2024-2025 pilot uses only weekly player and team statistics,
weekly roster rows, PFR snap counts, schedules and one nflverse player
identity asset. The release-specific source inventory is kept with the
private copies. Attribute nflverse and the upstream provider. The pilot
assets use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
recheck each asset before a new intake. Keep raw payloads, manifests,
catalogs and receipts under ignored private output paths.

The [offline catalog builder](../src/fantasy_football/nfl_research_catalog.py)
verifies the pinned length and SHA-256 of each compressed asset before
creating a fresh SQLite database. Use `python -m
fantasy_football.nfl_research_catalog <private-source-dir> <new-private-db>`.
It writes strict typed player-game, team-game, schedule, roster-week,
snap-count and identity tables with exact source file and row references.
It never downloads, modifies raw assets or opens the fantasy snapshot store.
Each rebuild binds the source revision, schema and versioned scoring transform.
Changed source bytes need a new manifest and output database. Missing values
stay null. Audit missing keys and joins before using a table. GSIS joins to
ESPN or PFR only when both sides of the mapping are unique. Preserve
unmapped identities and flag disagreements without name-only fallback.
Scoring reconciliation checks exact decimal component weights against
published nflfastR PPR. It does not establish CGL custom, defense or kicker
scoring equivalence.

The catalog stores the source game date and listed time, HTTP asset revision
metadata where pinned and local observation time separately. For the pilot
temporal audit, an earlier game date is eligible only as a retrospective
candidate. The separately reported byte-observation check compares recorded
availability against a UTC cutoff. The currently returned historical files
do not establish pregame availability. Production features will require
actual point-in-time evidence or an independently accepted retrospective
availability policy. No date conversion invents a historical publish time.

For a separately approved expansion, start with 2020 onward and check
coverage and schema continuity before broadening. Keep older seasons only
where they improve validation or support sparse populations. Establish
simple rolling and recency baselines, then opportunity and efficiency,
team/opponent context, time-bound role/availability, position distributions,
and justified regression or machine learning. Compare independent and
ESPN hybrid inputs on the same cohort and forecast cutoff. Treat player
and game dependence, ROS and preseason horizons as distinct research
questions. This pilot authorizes no model fitting or forecast promotion.

### Track B offensive full-PPR baseline

The 2020–2025 expansion is the accepted private catalog and reproducibility
milestone. Its 112,319 nflfastR PPR comparisons agreed. CGL label admission
is separate under [source trust](DATA.md#research-source-trust) and
[WR-019](BACKLOG.md#outcome-calibration-and-scientific-promotion).
The saved 2026 CGL settings agree on one signature across 19 captures.
The 2024–2025 aggregate actuals do not carry the corresponding archived
scoring rules or raw stat components. Comparing weeks 1, 8, 14 and 17 in those
two seasons yielded 2,642 agreements, 12 differences and 2,023 unmatched
ESPN player-week keys. These are scoring diagnostics, not admitted labels.

For historical CGL reconciliation where evidence exists, require the league's verified scoring settings
including stat IDs, signed points and overrides, settled ESPN actual stat
components and total, a unique ESPN-to-GSIS join, and a unique final NFL
game in that scoring week. Record asset digests, exact source rows and rule
applicability by position. A missing component is unavailable even if the
total would agree under zero substitution. Require exact decimal component
agreement and allow at most 0.000001 points of serialization difference
against the independent total. Withhold ambiguous joins, unsupported
overrides and unresolved discrepancies. The
[offline primitives](../src/fantasy_football/nfl_offensive_research.py)
require the caller to establish the signature, effective weights and complete
applicable-rule list before comparing a joined settled record. They do not
interpret raw ESPN overrides or confer source authority.

Track B's standalone historical experiment uses the independently audited
nflfastR full-PPR transform. Historical CGL reconciliation and current
league-scoring compatibility for deployment are separate gates. Preserve
direct points as the initial target. Later research may forecast opportunities,
yards, catches, touchdowns and turnovers, then apply verified league-specific
scoring. The baseline establishes neither ESPN nor CGL scoring equivalence.

Target QB, RB, WR and TE regular-season player-games. Kicking requires
made, missed and blocked attempts at the league's scoring distance
granularity and PAT outcomes. D/ST requires team identity and authoritative
points-allowed attribution, defensive events and return events specified by
the league rules. Neither enters the offensive cohort.

For the retrospective protocol, freeze a target-week cutoff at the earliest
verified scheduled game date. Admit only earlier regular-season weeks and
prior game dates strictly before cutoff minus seven days. Require a final
schedule match, complete prior nflfastR full-PPR labels and explicit prior opportunities.
Reject duplicate player-game identities and do not backfill around incomplete
games in the selected window. Use one unique player-game per target. Split
four- and eight-game windows into separate cohorts. For each window, freeze
one common population across candidates, including a positive total prior
opportunity count. Exclude future and same-week games, unresolved schedule
rows, current roster or injury information and other unverified availability
features. Revised source records support retrospective analysis only. They
cannot establish genuinely available pregame inputs or authenticated
historical publication vintages.

For prior games indexed from most to least recent, predeclare these three
comparators for each window length N:

| Candidate | Frozen calculation |
|---|---|
| Rolling mean | Sum prior signed full-PPR scores and divide by N. |
| Fixed recency mean | Weight scores by N, N-1, ..., 1 and divide by the weight sum. |
| Opportunity times efficiency | Forecast opportunities as the same fixed recency-weighted mean of past volume. Multiply by the pooled prior signed full-PPR points divided by total prior opportunities. Define opportunities as pass attempts + carries + targets at every included position. |

Do not clip signed predictions. Zero component or opportunity counts are valid
when explicitly present, but an all-zero volume window is excluded uniformly.
Report counts and exclusions by season, position and window. Primary metric
is MAE, with RMSE and signed mean error (forecast minus actual) secondary.
Report paired absolute error differences on the same rows and show per-week
variation, including sparse cohorts. Do not infer promotion from a point
estimate or rank a candidate on a different denominator.

Use 2020–2022 as development history and 2023 as protocol validation once
label coverage is accepted. Earlier admitted history may seed later weeks
without granting access to any future outcomes. Use 2024–2025 as previously
inspected coverage and reconciliation evidence. Reserve a separately
controlled untouched evaluation cohort before inspecting its labels.
Use a previously sealed 2026 cohort only if independence is demonstrable
for this task, otherwise reserve a prospective 2027 cohort.

Proposed first empirical comparison ceiling is one offline execution with
one local worker, five minutes wall time, 512 MiB working memory, up to
40,000 labeled player-games and 100 MiB additional private artifacts. Pin
the catalog, ESPN evidence, rule and cohort manifest, candidate definitions
and code revision. Abort on identity, coverage or resource violations and
retain the failure receipt. Exclude any final holdout. The initial full-PPR run is authorized subject to preflight. Further
empirical runs, production compatibility and final evaluation require their
applicable separate approvals. Use the offline `nfl_ppr_baseline` module with
`freeze` and then `evaluate`, passing the pinned catalog path, SHA-256 and an
existing ignored receipt directory. Freeze performs no forecasting. Evaluate
requires the same cohort and code digests and writes an exclusive start receipt
before computing metrics. Resource measurement for this bounded runner uses
Windows process peak working set.

### Track B component comparison

The first bounded retrospective comparison in PR #311 found no consistently
better alternative to direct rolling full-PPR points. Rolling stays the
research incumbent. Its private execution receipts and reviewed source
establish local reproducibility only. Historical CGL reconciliation and
current league-specific scoring compatibility remain separate gates.

The independently accepted follow-up compares the same direct rolling mean
against one component challenger, separately on identical four- and
eight-game cohorts. The [offline runner](../src/fantasy_football/nfl_ppr_components.py)
uses exact rational arithmetic. Observed signed full-PPR points are the sum
of modeled volume-driven points, explicit event points and a residual.
Each scoring field contributes once. For QB, volume-driven production is
passing yards on positive attempts and rushing yards on positive carries.
For RB, WR and TE, it is rushing yards on positive carries, receptions on
positive targets, and receiving yards on positive receptions and targets.
The residual retains the signed contribution of all remaining non-event
production, including nonzero yardage with a zero denominator and
cross-position production outside the modeled channels.

Forecast attempts, carries and targets with fixed most-recent-first weights
N through 1. Use pooled yards per attempt, yards per carry, receptions per
target and yards per reception as applicable. Pool numerators only on rows
with positive corresponding denominators. Forecast receiving yards from
projected receptions. A zero pooled denominator gives zero forecast for
that channel. Equal-weight historical means forecast the explicit event
components (all touchdowns including special teams, interceptions, lost
fumbles and two-point conversions) and the independently partitioned
residual. No signed points are clipped.

The runner takes the latest N prior regular-season player-games after a
strict earlier-week and seven-day date embargo from the target week's
earliest game. It excludes incomplete and position-mixed selected windows
without backfill, all-zero modeled-volume histories and unresolved targets.
Contradictory joins, duplicate identities and scoring disagreement stop
execution. The embargo is retrospective and does not authenticate source
revision availability. The common cohort excludes players without observed
target-season player-game evidence, so results do not measure availability.

Use 2020-2022 for development and 2023 as reused validation. Report pooled
and weekly MAE, RMSE, signed error and paired absolute-error changes by
position/window, with volume, event and residual diagnostics. Additional
research requires all three thresholds: MAE improvement of at least 0.10
points and 2 percent, RMSE deterioration no greater than 2 percent and
lower weekly MAE in at least two-thirds of comparable 2023 weeks.
These gates do not justify promotion. Keep 2024-2025 as previously inspected
evidence and preserve an independently controlled final cohort.

Run the component module with the same positional command structure as
the baseline runner. Freeze before scoring and verify its exact reproduction
before evaluating. The receipt records catalog and cohort digests,
scoring and implementation hashes, policy and Python/SQLite versions.
One offline evaluation is authorized with one worker, five minutes,
512 MiB peak working set, 40,000 unique labeled player-games and 100 MiB
of new private artifacts. Keep raw evidence and receipts out of Git.

### Track B conditional usage comparison

PR #312 did not establish a challenger to rolling full-PPR. This separate
scoring-independent study compares equal-weight prior usage with fixed
newest-first weights N through 1, retaining fractional expected counts.
Evaluate QB pass attempts, RB carries and RB targets separately on common
four- and eight-game histories. Keep explicit zero counts, including
all-zero histories. Exclude short, position-mixed, unresolved or incomplete
selected histories without backfill. Preserve stable player identity
across teams and seasons. Use recorded regular-season stat rows and
settled team/game identity. The cutoff is the earliest scheduled date of
the target week with a strict seven-day embargo and earlier-week requirement.

The [offline runner](../src/fantasy_football/nfl_usage_research.py) reconciles
full player totals to recorded team opportunities and counts positive
offensive snaps without a matching player-stat row. An unmatched stat row
does not supply a zero label. The cohort conditions on explicit observed
player statistics. Historical source vintages remain unverified. A genuine
pregame population requires independently retained cutoff-time roster and
availability evidence and complete postgame participation and opportunity
labels. Point forecasts do not estimate a probability of zero usage.

Use 2020-2022 development and 2023 reused validation. Exclude 2024-2025 and
the independently controlled final cohort. Report MAE, RMSE, signed bias,
paired error change, week-level wins, realized-count and signed-error
histograms, and separate zero and positive outcomes. Each continuation
screen requires at least 2 percent relative validation MAE gain and an
absolute gain of 0.50 attempts (QB), 0.25 carries (RB) or 0.15 targets (RB).
RMSE may worsen by at most 2 percent and weekly MAE must be strictly lower
in at least two-thirds of comparable weeks. The screen does not authorize
promotion or another empirical run.

Use module mode freeze and then evaluate with the pinned catalog path,
SHA-256 and an ignored receipt directory. Pin exact cohort, source modules,
formula, environment and execution limits before scoring. One worker,
five minutes, 512 MiB peak working set, 40,000 unique labeled player-games
and 100 MiB of new private artifacts bound the authorized comparison.

### Track B2 contextual usage comparison

The [offline contextual runner](../src/fantasy_football/nfl_context_usage.py)
reuses the observed-stat population and opportunity definitions from the
conditional usage experiment. Compare equal-weight rolling counts, fixed
linear recency, and one ridge challenger on the same admitted player-games
and histories for QB attempts, RB carries and RB targets. Eight-game windows
are primary. Four-game windows are sensitivity analyses, with a four-only
history subgroup. The broader rolling population remains visible through
the base cohort and coverage counts.

Use nine frozen features: mean prior offensive snap share, pooled player
share of corresponding original team-game opportunities, most recent two
snap shares minus the remaining historical mean, changed team since the
most recent eligible game, current team's mean target-specific volume,
current team's pooled attempts divided by attempts plus carries, opponent's
mean target-specific volume faced, home indicator, and elapsed days between
the target-week first game date and the current team's latest eligible
game. The last feature measures information age under the embargo. Team
and opponent windows take the latest four regular-season games across
season boundaries. Apply the earlier-week and seven-day embargo to all
histories. Retain explicit zero usage. Reject incomplete chosen histories
and undefined denominators without imputation or backfill. No target-game
realized values become predictors. This remains retrospective.

Fit realized usage minus the rolling mean. Center and scale by the
population standard deviation of training features, dropping constant
columns, with an unpenalized intercept and a 0.10 penalty on the sum of
squared standardized coefficients in the mean squared training loss.
Use binary64 Cholesky on the standardized ridge normal equations. Floor
the combined forecast at zero and retain fractions of an opportunity.
Fit the final estimator on 2020-2022. Report those rows as in-sample and
score 2021 and 2022 separately with fits and preprocessing using only
earlier seasons. Treat 2023 as reused validation. Withhold 2024-2025
and the final cohort.

Use the same continuation screens as the conditional usage protocol,
applied only to eight-game results. Report paired contextual-minus-rolling
MAE uncertainty as descriptive 95 percent percentile intervals from 2,000
paired whole-week bootstrap draws, seed 53173, resampling the observed
2023 weeks with replacement. Recompute row-weighted MAE changes per draw.
Report weekly results, zero/positive usage, team changes, sparse history,
pre-floor counts, standardized coefficients and feature correlations.
Coefficients are descriptive and are not evidence for causal effects.

Use freeze and then evaluate with the pinned catalog SHA-256 and ignored
receipt directory. The freeze records exact admitted rows, features and
prior joins through ordered digests, source and runtime identity, and
coverage. Run one worker, five minutes, 512 MiB peak working set, at most
40,000 unique labeled player-games and 100 MiB of new private artifacts.
B1 prospective acquisition and the 2027 pilot retain separate approval.

### Team-volume allocation evaluator

The [frozen protocol v1](TEAM_VOLUME_ALLOCATION_PROTOCOL_V1.md) owns
the formulas, cohort, scope and continuation thresholds. The
offline evaluator is `fantasy_football.nfl_team_volume`. The challenger
changes team volume only. Allocation shares are identical across the
incumbent/control and challenger, with an explicit unmodeled remainder.
The incumbent is the equal-weight player mean over the four shared team
games. The evaluator checks exact equality with baseline team volume times
the frozen share and checks conservation for both allocations.

Game schedules establish the cutoff independently of final scores. Each
week's forecasts, team/player joins, shares and remainder are hashed before
reading its team/player outcome rows. Prior-only player histories include
position changes. Ambiguous identity or contradictory source joins halt
the preflight. Missing historical team evidence withholds the selected
window without replacement. A zero historical team denominator preserves
the team forecast and withholds player allocation. Player labels and postgame
participation are only matching and diagnostic evidence, never membership
inputs. Coverage denominators are computed before filtering target labels:
scheduled team roles with four eligible prior own-team games, and observed
same-position player identities with four otherwise eligible rolling games.

Use `python -m fantasy_football.nfl_team_volume freeze <catalog> <private-receipt-dir>`
to pin inputs and cohorts without calculating performance metrics. Use the
original frozen protocol bytes and existing catalog digest. Keep all
receipts private. A separately approved historical comparison requires a
reviewed freeze and an independently provided authorization receipt naming
scope `one_protocol_v1_historical_comparison` and the exact `freeze_sha256`.
The runner verifies the receipt and recomputes the freeze before creating
one exclusive execution-start marker. The file is an execution precondition,
not a grant of approval by itself. The evaluator does not fit a model.
No 2024-2025 or final holdout is admitted. Report failed coverage without
changing the cohort. Stop and preserve the failure receipt on violations.

### Preseason forecasting horizon

Preseason season-total forecasting is a distinct research horizon. Compare
external, enhanced external, independent and hybrid methods on comparable
preseason cutoff vintages, scoring and populations with declared regular-season
coverage. Require historical preseason forecast artifacts, offseason team
and role changes known at the cutoff, rookie and prior-history missingness
policies, participation and opportunity exposure, reconciled season-long
outcomes and league-scoring compatibility. Preserve missing/nonparticipating
labels separately. Use season-ordered training, validation and an independently
protected final season or cohort; weekly benchmark results do not establish
preseason accuracy. Evaluate point and distribution scores, position and rookie
coverage, rank/decision sensitivity and operational cost before any promotion.
The draft research workspace accepts explicitly supplied season-total sources
without assuming their method; static draft roster comparisons are a separate
contract. The retained 2026 Track A qualification and Track B participation
research remain independently gated. No preseason fitting, acquisition or
evaluation is authorized by this planning section.
