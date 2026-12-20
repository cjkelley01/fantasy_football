# Projection Engine Plan

This supporting research roadmap details [Intelligence & Reliability Package 3](INTELLIGENCE_RELIABILITY_PLAN.md#3-projection-engine) and implements the research direction in the [Master Plan](MASTER_PLAN.md#forecasts-simulation-and-research). [WR-019](BACKLOG.md#outcome-calibration-and-scientific-promotion) owns actionable status and authorization. [DATA](DATA.md#research-source-trust) owns temporal/source trust, [METHODOLOGY](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns analytical policy, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) owns executable identity and [VALIDATION](VALIDATION.md#empirical-validity) owns evidence and promotion. No collection, production model change, new dependency, or paid service is authorized by this roadmap.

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
