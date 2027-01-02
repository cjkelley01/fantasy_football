# Projection Engine Plan

This supporting research roadmap details [Intelligence & Reliability Package 3](INTELLIGENCE_RELIABILITY_PLAN.md#3-projection-engine) and implements the research direction in the [Master Plan](MASTER_PLAN.md#forecasts-simulation-and-research). [WR-019](BACKLOG.md#outcome-calibration-and-scientific-promotion) owns actionable status and authorization. [DATA](DATA.md#research-source-trust) owns temporal/source trust, [METHODOLOGY](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns analytical policy, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) owns executable identity and [VALIDATION](VALIDATION.md#empirical-validity) owns evidence and promotion. No collection, production model change, new dependency, or paid service is authorized by this roadmap.

## Predictive calibration v1

WR-019, private development only. With the #362 shards and direct research
environment, use fresh destinations:

```powershell
python src/fantasy_football/nfl_workload.py outputs outputs/workload-r3
python src/fantasy_football/nfl_predictive.py outputs/workload-r3 outputs/predictive-r2
```

The first stage verifies pinned inputs and fits named workload shares on
earlier #362 forecasts starting in 2018. A recorded-mass share is the named
stat divided by the team total. An absent player line contributes no recorded
mass and remains unknown for outcome scoring. Extra Trees (48 trees, depth
12, leaf 12, feature fraction .8, seed 19019, two-season decay) uses lagged
roles, projected volume, peers, observability and participation. Allocate
direct team attempts, targets and carries, limiting targets to attempts.
Infer sacks from play balance. Mirror sacks and interceptions on defense.
Share passing yards and TDs with receivers. Reuse component efficiency,
remaining event estimates, prior residual fractions and capped allocation.
Reject infeasible anchors. Compare initial shares and powers 1, 1.15, 1.3,
1.5 minimizing earlier observed workload squared error per channel. The
2019 initialization uses unit powers. Keep all remainder rows.

Score 2020-22 annually using earlier out-of-fold records from 2019 onward.
Keep 2023-25 sealed. Full research PPR uses the catalog SIGNED_SCORING
weights, checked against weekly labels. Include explicit INA zeros. Add the
prior position mean of residual conversion and special-team points times
forecast participation to component sums. Fit positive Ridge with intercept
and penalty .02 times training size on standardized direct, product, #362,
initial and revised estimates. Floor negative counts. Blend outputs are
marginal forecasts. Only allocated estimates must sum to team totals.

For each position and task, reuse 100 nearest earlier player-games in
standardized forecast space. Match on participation, adding direct and
revised workload for volume, then direct and product PPR for production.
Draw complete observed vectors with equal mass within each task. Preserve
zeros, empirical variance and joint scoring events. Conditional rates require
positive opportunities and at least 100 historical donors. Donor IDs in
Parquet retain the joint scenarios. These are task-specific player
distributions without cross-player or team-path dependence.
Compare participation with prior-only logistic calibration of direct logits
(probabilities clipped to 1e-6 and 1 minus 1e-6 for that transform).

scores.csv and paired.csv report point errors, calibration and season-week
uncertainty. distribution.csv reports empirical CRPS, prior position CRPS,
quantiles, pinball loss, inclusive central intervals and prior 90th percentile
exceedances. reliability.csv bins event probabilities. tails.csv distinguishes
high predicted workload (prior forecast 80th percentile) from large realized
outcomes (above prior outcome 90th percentile). The latter is diagnostic only.

Development v1 reconciled 2,110 team rows within 6e-13. On 19,895 PPR
rows the blend improved #362 RMSE from 6.54 to 6.37 and bias from -0.98
to -0.13 but increased MAE from 4.49 to 4.54. Revised allocation alone
still underpredicted and RMSE was 6.55. Analog PPR CRPS was 3.16 vs
4.05 for historical position distributions. Nominal 80% coverage was 84.9%.
Direct participation beat logistic and analog Brier at every position.
Retain development reuse, selective coverage, changing inactive codes,
high-outcome misses and sparse-rate limitations. No promotion.

## Component forecasts v1

WR-019 offline development only. Use the historical context environment,
panel and matched shards below. Keep 2023-25 sealed. Run from the checkout
with fresh output paths. The first two commands are independent.

```powershell
python src/fantasy_football/nfl_opportunities.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/context-r2 outputs/context-fit-r1 outputs/component-opportunities.parquet
python src/fantasy_football/nfl_observation.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/context-r2 outputs/component-observed.parquet
python src/fantasy_football/nfl_components.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/context-r2 outputs/context-fit-r1 outputs/component-opportunities.parquet outputs/component-observed.parquet outputs/components-r2
python src/fantasy_football/nfl_component_report.py outputs/components-r2 outputs/component-scores-r2
```

Use #361 features, annual earlier-season fits, two-season decay and seven-day
embargo. Predict plays, dropback share, sacks per dropback, targets per
attempt, catches per target, yards per catch/carry, TDs per catch/carry,
interceptions per incompletion and FG/PAT attempts per play jointly with
Extra Trees. Multiply along that chain. Mirror opposing sacks and interceptions
for D/ST. Kicking makes use weighted earlier-season league makes/attempts.
Score team kicks including zero attempts. Score the team forecast for a
unique prior-game K only where that incumbent has a recorded K line.
Assume all kicking duty for that comparison. Fit auxiliary direct models with
matching team features and subject histories. Exclude return scores and
fantasy scoring. Preserve Indianapolis's 144 passing vs 143 receiving yards
in 2022 week 16 as observed. Forecast one common yardage and TD total.

For every lagged candidate, reproduce #361 participation and active volume
forests, including predictions on unlabelled cases. Only labelled histories
train the models. Retain observed zero opportunities. Score active-only
products separately. Estimate per-opportunity rates from the last four
eligible recorded stat lines, adding earlier league rates at fixed strengths
of 30 throws, 12 carries, 8 targets or 5 catches. Omit zero denominators.
Sum interceptions and lost sack, rushing and receiving fumbles. Model sack
losses per pass attempt. Multiply active volume by participation probability
for the raw unconditional product. Normalize negative volume roundoff within
1e-12 to zero. Larger negatives, key mismatches and infeasible caps fail.

Allocate team volume in proportion to player products after reserving prior
weighted noncandidate shares. A channel without candidate mass stays in
the remainder. Cap downstream events at upstream opportunities and
redistribute excess proportionally. Allocate signed yardage residuals per
opportunity. Account for the remainder in every player total. The initial
allocation overassigned volume to stale candidates. An exploratory revision
weights candidate volumes by forecast probability of observing a participation
label before normalization. This models record coverage separately from
inactivity. Both allocations remain in matched.parquet.

Compare annual and pooled MAE, RMSE, bias, calibration slopes, bins and
season-week paired differences. Reuse participation Brier scores. Development
v1 reproduced scored inputs and reconciled 2,622 team rows within 4e-13.
Raw products improved 29/44 unconditional player MAEs versus direct trees,
adjusted allocation 42/44 but only 11/44 RMSEs. QB passing-yard bias was
-25.95. Active-only products improved 21/44 MAEs. Direct trees won 10/11
team MAEs. Treat adjustment and sparse-event wins as exploratory. Preserve
selective coverage, uncertainty and negative findings.

## Historical context and exposure v1

WR-019 uses #359 panel pins and #360 forecast shards. Run the following
standalone steps in the same research environment with fresh destinations.

```powershell
python src/fantasy_football/nfl_context_sources.py outputs/nfl-history outputs/context-sources
python src/fantasy_football/nfl_context_panel.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/context-sources outputs/context-r2
python src/fantasy_football/nfl_context_fit.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/context-r2 outputs/windows-r1 outputs/context-fit-r1
python src/fantasy_football/nfl_context_report.py outputs/context-r2 outputs/context-fit-r1 outputs/context-results
```

Use nflverse [revised snaps](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts)
2016-22 and [PFR passer pressures](https://github.com/nflverse/nflverse-data/releases/tag/pfr_advstats)
2018-22. The receipt pins 12 files. Reject changed bytes and mismatched
forecast keys or outcomes. Keep 2023-25 sealed. Current-week roster, injury,
stats and snap reconciliation lives in evidence.parquet. Require agreement
on game, team, GSIS and roster PFR identity to recover missing snap evidence.
Flag contradictory positive versus zero snap counts. Weekly INA denotes
reported inactivity. Neither an Out report nor a missing snap proves it.
For a roster-linked player, record scrimmage absence only when all eligible
non-conversion run/pass rows match participation with eleven distinct
offensive IDs, possession and credited actors. This narrower outcome
excludes special teams and other play types. Preserve missing weekly stats
and unresolved IDs. labels.csv summarizes overlapping diagnostics.

Use the prior four embargo-eligible games, with shorter histories flagged by
counts. Add line snap concentration, personnel overlap and pressure counts,
opponent component and position means, active peer workloads, prior reports
dated before cutoff, roster overlap, depth and snap movement, coaching
turnover and pass mix shifts. Include rest differential, venue timezone
change, roof class, altitude, year transition, sample depth and pace spread.
Use observed rows for means. Roster counts reflect recorded entries.
These historical proxies lack authenticated pregame vintages, actual trip
logs, individual blocking grades and forecast weather. Exclude observed
weather and betting lines. features.csv records non-null coverage.

Score frozen cohorts on expanding Ridge and two-season decay Extra Trees.
scores.csv gives annual and pooled MAE or binary Brier loss with expanded
minus original paired differences. ridge_groups.csv gives loss after
removing each new group minus full Ridge loss. Positive values favor the
group. Treat overlapping features and multiple comparisons as exploratory.

Development v1 results across 72,658 evaluation candidates found one
additional verified zero-snap row and five conflicting participation flags.
28,931 previously unknown candidates had no recorded eligible scrimmage
appearance under the narrower census. 34,356 rows still lack broad evidence
and 2,058 lack snap identity. No inference of game inactivity follows.
Pressures cover 2018-22 with 2,558 eligible prior histories. Full context
improved 36/61 unconditional tree tasks and 11/61 Ridge tasks. Tree MAE
fell from 3.455 to 3.424 RB carries and 2.105 to 2.096 WR targets but rose
from 59.65 to 59.90 team passing yards. Season features helped all eight
binary Ridge tasks. Component defense helped just one of 61 Ridge tasks.
Keep the original benchmarks and reserve 2023-25.

## Direct forecast window sensitivity

Use the #359 environment and frozen panel described below. Keep the original
prediction shards in direct-r1. From the source root run:

```powershell
python src/fantasy_football/nfl_windows.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/direct-r1 outputs/windows-r1
python src/fantasy_football/nfl_window_report.py outputs/windows-r1
python src/fantasy_football/nfl_label_gaps.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/window-labels.csv
```

Match every evaluation identity, component and outcome to the expanding
forecast files. Reject differences, unsupported seasons, invalid weights and
nonfinite predictions. Use a fresh destination. folds.csv marks completed
fitting. The gap audit runs independently. Keep 2023-25 sealed.

Cap training at the preceding one, three or five seasons, using available
history at early origins. Reuse expanding forecasts for identical fits.
Weight the fourth alternative by 2^(-age/2) with age zero for the latest
completed season. Normalize to mean one for fitting and weighted scaling.
Center constant inputs before weighted variance calculation. Keep features,
hyperparameters, cohort membership and within-season updates fixed. The
learned models test training depth, not a cap on information in each
feature. Subject means apply the same cap or decay to eligible history,
including the target season through the embargo. For the rolling benchmark
use the last four such rows. Use the fold population mean at cold start.

sensitivity.csv reports annual and pooled row-weighted scores, bias, RMSE,
loss minus expanding and paired season-week clustered SE. full5 restricts
to 2021-22, with only 2022 distinguishing five years from expanding.
Availability has at most three training years. Do not rank tied histories
as independent evidence. Gap counts use the full candidate pool and the
same prior-roster PFR crosswalk, status and observation rules as the panel.
A missing snap row cannot determine inactivity. Source diagnostics overlap.

Development v1 on the #359 pins reproduced all 2,488 expanding scores.
Across 61 unconditional tasks, two-season decay improved Extra Trees
on 43 and Ridge on 28. One year improved 22 tree and zero Ridge tasks.
For 2021-22 alone decay improved 27/57 tree tasks. Weighted tree QB
passing yards MAE fell from 69.52 to 69.12, RB carries from 3.479 to
3.455. One-year WR target MAE fell from 2.117 to 2.095. Team yards
improved only 0.159 with decay (paired week SE 0.122). Treat these
as sensitivity results with multiple comparisons, not window selection.

Of 72,658 candidates in 2018-22, 36,415 lack participation labels.
34,357 lack a snap row despite a resolved crosswalk and 2,058 lack a
usable ID. Only 40 gaps overlap quarantined participation. DEV, CUT and
RES account for 25,787 gaps. Explicit INA starts in 2019. Both the roster
mix and evidence coverage vary by season. Preserve unknowns.

## Direct statistical forecasts v1

WR-019 research replay uses the pinned historical panel, plus development
schedule dates, weekly roster labels and player turnovers under the same
source manifest. Use CPython 3.12, PyArrow 27, NumPy 2.2.6, SciPy 1.15.3,
scikit-learn 1.6.1, joblib 1.5.1 and threadpoolctl 3.6.0. Keep ML wheels in
a separate research directory on PYTHONPATH. Run from a checkout with the
private inputs below. Each run needs a fresh destination. A complete run
writes coverage.csv last. Reporting can run independently after fitting.

```powershell
python src/fantasy_football/nfl_direct.py outputs/nfl-panel-r1 outputs/nfl-history/sources.json outputs/direct-r1
python src/fantasy_football/nfl_direct_report.py outputs/direct-r1
```

Require exact panel hashes, source pins, unique matched identities and
finite observations. Hold 2023-25 sealed. Fit on expanding earlier seasons
from 2016 and predict each 2018-22 season once. Refresh subject histories
weekly using earlier weeks played strictly before the seven-day cutoff.
Availability starts training in 2019 when explicit INA records appear,
scoring 2020-22. ACT versus INA measures weekly roster status. A reported
Out designation alone cannot determine game inactivity. Participation
measures offensive exposure among recorded positive or zero offensive
snaps and explicit inactives. Exclude other unknowns. Treat INA as
structural zero and reject contrary exposure or recorded stats.

Team plays equal attempts plus sacks suffered plus carries. Combine gross
passing and rushing yards or TDs for totals. For QB/RB/WR/TE, score
attempts, targets and carries from weekly stats or verified zero attribution
or zero offense snaps. For receptions, pass/rush/receiving yards and TDs,
and turnovers (interceptions thrown plus lost sack, rushing and receiving
fumbles), require weekly stats or explicit inactivity. Missing weekly lines
remain unscored for these production tasks even if attribution is zero.
Unconditional means across known labels including nonparticipants.
Conditioned fits and scores restrict to observed exposure. Cohorts have
different denominators. Neither estimates performance on unknown outcomes.

Compare expanding subject means and last four eligible observations
(using all available up to four, training population mean at cold start).
Fit separate task and position models. Standardize inputs and each response
within training. Ridge penalty is 0.01 times training rows. Extra Trees uses
32 trees, minimum leaf 20, depth 10, feature fraction 0.7 and seed 19019.
Use one-hot categories and explicit missing indicators for null fields.
Clip binary estimates to [0,1]. Keep raw statistical means including possible
negative ridge predictions. Refit each model dropping one group at a time:

- History includes subject means, count, prior player stats, snaps and attribution.
- Matchup includes historical team and opponent pace, efficiency and games.
- Personnel includes prior depth, roster status, injury report and team pool counts.
- Coaching includes last coaches and dropback tendencies.
- Environment includes protection, QB hits, rest, venue, location, travel and home side.

Private Parquet files hold paired row predictions. coverage.csv includes
candidate, scored and cold-start counts. metrics.csv reports seasonal and pooled
MAE, RMSE, forecast minus observed bias, binary Brier loss and calibration
slope (observed on forecast with intercept, blank if effectively constant).
calibration.csv uses probability tenths or empirical forecast quantiles.
comparisons.csv reports benchmark minus model loss. ablation.csv gives
removed minus full MAE or Brier. Both use season-week clustered
standard errors of paired differences. Overlapping features, repeated subjects,
sparse outcomes and multiple comparisons limit inference. Preserve standalone
development evidence. No simulator, live provider, promotion or validation use.

Development v1 results across 2,622 team rows: historical / rolling / ridge /
Extra Trees MAE was 6.76 / 7.43 / 7.00 / 6.72 plays, 64.49 / 68.46 /
67.63 / 63.72 yards and 1.122 / 1.174 / 1.178 / 1.113 TDs. Trees improved
7/9 team losses over both benchmarks, with exceptions for rushing yards
and passing TDs. The plays improvement over historical was 0.036 (week SE
0.030). Among 72,658 candidates only 36,243 had participation labels,
36,057 volume and 31,279 production labels. Conditioned volume covered
30,127/30,313 exposed rows. Availability covered 24,381/40,891 in 2020-22.
Trees improved 34/52 unconditional position-component losses over both
benchmarks, including all eight binary tasks. Participation probabilities
averaged 2.8-4.9 percentage points too high. Removing history increased
tree MAE by 1.478 RB carries and 0.337 WR targets. Removing personnel
increased QB attempts MAE by 0.493. Other groups varied by outcome.
The first QB volume fold reproduced all fourteen variants exactly with
fixed inputs after perturbing evaluation labels. Use the pinned panel
and source hashes above and the v1 script revision for replay.

## Historical forecast panel

WR-019 prioritizes direct forecasts of upcoming team and player statistics.
Pause possession sampler refinement. Both #357 arms simulate possessions,
so their poor touchdown forecasts leave direct game-total models untested.

From the checkout with the qualified decoder and retained private directories,
run either entry point independently. The second requires an existing manifest
and a new destination. Keep the cache and panels private.

```powershell
python src/fantasy_football/nfl_archive.py outputs/nfl-history .fantasyos-nflverse-catalog/outputs outputs/nfl-decoder-20270101/assets
outputs/nfl-decoder-20270101/venv/Scripts/python.exe src/fantasy_football/nfl_panel.py outputs/nfl-history/sources.json outputs/nfl-panel-r1
```

The archive combines 33 retained and 58 newly acquired files. Use cached
[nflverse releases](https://github.com/nflverse/nflverse-data/releases)
and the [stadium coordinate table](https://github.com/greerreNFL/Stadiums).
Release metadata supplies sizes and digests where published. The builder
checks the full name-to-hash set and every file. Changed releases need a
separate revision. The manifest uses absolute local paths. Weekly team and
player stats, rosters, snaps, play-by-play, participation, injury reports and
depth charts have files for 2016-25. Weekly PFR defense covers 2018-25.
These are asset years. The [provider schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
documents participation and depth changes. Preserve NGS and FTN attribution
and participation-specific terms below. PFR defense remains staged.
2023-25 outcomes stay sealed.

Development only, 2016-22 regular season. Join on game, team and GSIS where
applicable. Normalize SD to LAC and OAK to LV. Require unique PFR linkage
for snap counts. Reject duplicate stat keys. Exclude ambiguous roster rows
and multi-team player weeks. Exclude the entire team-game from attributed
counts on missing or inconsistent participation. Count non-sack passers,
named receivers and rushers on pass/run plays excluding conversions.
A participant can have zero attributed opportunities with null weekly stats.
Separate reported Out, observed snaps, zero offensive snaps and unknown.
Out is a report, not authenticated inactivity.

Join team_features to team_labels on game_id and team, adding gsis_id for
player_features and player_labels. Predict points, passing, rushing and
receiving components. The player pool uses QB/RB/WR/TE in the most recent
eligible team roster. Its stats, depth, reported status and snaps are lagged
one eligible game. Exclude injury updates dated on or after cutoff.
Use at most four games in earlier weeks strictly before the first week date
minus seven days. Average game-level EPA, volume, dropback and sack rates
for both offenses and defenses. Dropbacks in weekly stats equal attempts
plus sacks. Early-down tendencies use first and second down play flags.
Sacks and QB hits proxy line performance. Last coach and great-circle km
between eligible and scheduled venues proxy continuity and travel.
Schedule, venue and rest are retrospective proxies. No archived pregame
vintage, confirmed lineup, actual itinerary or individual blocking grade.
Keep spread, total and observed temperature/wind in context_only because
their pregame availability is unproven. Never join labels into predictors.

Revision pinned by nfl_panel.ARCHIVE_SHA256. The private audit records
implementation and manifest hashes. Two builds reproduced five tables byte
for byte. Across 1,823 games and 228,144 scrimmage plays, 238 problematic
plays quarantined 62 team-games. Of 96,605 player candidates, 4,838 have
observed zero opportunities without weekly stats. Sparse candidates include
inactive and stale roster entries. No fitted model or validation claim.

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

## Supervised execution proposal for the pinned intake

Pending review and separate authorization. Pin the [PBP release](https://github.com/nflverse/nflverse-data/releases/tag/pbp) assets at https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_YEAR.parquet and existing pbp_participation_YEAR.parquet by SHA-256. Require exact receipt 2559d37ea3eeb22409db20540c4866fdb02a0c88bcf1cca8c76fdebf0d7df7dd.

| Year | PBP | Participation |
|---|---|---|
|2020|05542194fdf3eed4b99d52847bba784bea3bea77448efa3b3acd6b640b5ab554|dbabfbef30c7e1657d566cad44dd1a9db434ae6aab1321b38b6a87f0fd963dba|
|2021|4fa691f7e5db3c4ddb61b244f221e993779380166ed6cd20da7673a5bf3cc176|bc16b14c7043e780f995f914331e2f7ebd6661d024e61a2c892d560af04d9af1|
|2022|0016adff5a7aa07463042cabea026fd2e002d2fa013f54ee7a4650b90181e59f|5f8d349316bf68de487ee0eb926706e65f5a8e37078c1faa37cb07cda2bf9e5e|
|2023|9e829a9dc15d240de5254e4c1dc965507a980bc30db59ec80293505c09c0005f|b157736972248e6f71e0c5ad6c1010b71375a500a63944dc4956c65de263e5a6|

[nflverse terms](https://github.com/nflverse) indicate general CC BY 4.0 coverage subject to exceptions. Verify release-specific notices before acquisition. Apply [participation-specific terms](https://nflreadr.nflverse.com/reference/load_participation.html) CC BY-SA 4.0, NFL NextGenStats via nflverse through 2022 and FTN Data via nflverse for 2023. Keep provenance and changes with outputs. Private analysis only, no redistribution or commercial clearance implied.

Windows Code Integrity events 3077 and 3033 rejected the CPython 3.12 x64 Parquet extension with SHA-256 da487af1b078df512b4a642cad5597189bf6cfe324867b55117199e354b40818. The project venv lacks PyArrow. Use an administrator-approved environment with the reviewed build and a successful isolated import. Relocation alone cannot establish signing approval. An isolated research VM requires independent authorization for environment and private inputs. A different wheel requires a new dependency review and fixture parity. Never change enforcement. Keep the role-ridge environment separate.

Command templates after authorization only. Use absolute approved executables and directories, the #350 source installed in the decoder environment, and an offline wheelhouse containing the preverified wheel. The supervisor must enforce cumulative bytes, elapsed time and process-tree limits externally. No shell command below provides those controls.

```powershell
& $DecoderPython -I -m pip install --no-index --no-deps --require-hashes --find-links $Wheelhouse -r .\research-decoder.lock
if ($LASTEXITCODE) { throw 'Decoder install failed' }
& $DecoderPython -I -B -c "import pyarrow as p, pyarrow.parquet as q, sys; print(sys.executable,p.__version__,q.__file__); assert p.__version__=='27.0.0'"
if ($LASTEXITCODE) { throw 'Decoder unavailable' }
& $DecoderPython -I -B -c "from fantasy_football.nfl_play_intake import checked_rows; import sys; print(len(checked_rows(sys.argv[1],int(sys.argv[2]),family=sys.argv[3])))" $AssetDir $AuthorizedYear $Family
if ($LASTEXITCODE) { throw 'Intake failed' }
```

### WR-019 matched development replay v1

With the qualified PyArrow 27 interpreter and package dependencies, run
`python -m fantasy_football.nfl_matched PBP CATALOG NEW_DIRECTORY` then
`python -m fantasy_football.nfl_matched_report NEW_DIRECTORY`.
PBP holds pinned parquet files. CATALOG holds the retained participation-intake-2020-2023,
nflverse-expanded-2020-2025 weekly rosters and nflverse-pilot-2024-2025 schedule.
Read only 2020-22 regular-season observations. Keep freeze.json, losses.csv and
summary.csv private. Require a fresh destination. Verify source pins, schedule,
unique keys, sides and participant counts before scoring. Preserve participation-only
keys. Exclude two-point tries. Reject conflicting fixed-drive ownership or duration
for both targets and exact four-game windows without backfilling.

Use the latest four team games in earlier weeks strictly before the first date of
the target week minus seven days. Fit standardized context ridge (0.1, free
intercept) once per forecast season on earlier seasons. Use equal game means
for history. Zero-attempt games contribute zero kick frequency and undefined
accuracy. Average accuracy over exposed games and fit its ridge response only
on exposed rows using common feature scaling. Withhold empty windows and
infeasible predictions. Reject a fit without exposed targets.

Freeze QB/RB/WR/TE/K from the latest observed prior offensive appearance
and that week's roster. Appearance probability is eligible games with snaps
divided by four. Weights are four-game counts of non-sack attempts, attributed
targets, carries and field-goal attempts. Reserve one weight per channel plus
unbound counts and receiverless attempts for the remainder. Withhold dual-team
bindings. Score player channels with prior positive weight and observed target
snaps, including zero opportunities. This conditions on exposure and misses
debuts. Historical files cannot establish pregame roster vintages.

Seed 19022, paths 0-15 per family and profile. Pair by game, subject and
component. Report mean error, MAE, RMSE and empirical CRPS (mean absolute
path error less half mean pairwise distance), drive minus aggregate and
delete-one-season-week jackknife SE at the single forecast horizon.
Team yards combine gross passing and rushing. TDs count pass and rush scores.

Development build 56dd99e03add225a13d67fe0c75dfa13817a063adf31bb0407bd11a2dfadf9bd
matched 140,214 regular plays across 799 games, with 2,235 additional regular
participation keys. Of 37,263 exposed offensive player-games, 19,913 had no
attributed opportunity. 195 team-games had no FG attempt. Fourteen games
had conflicting drives. With 2020 for training, 413/543 games scored
(174 in 2021 and 239 in 2022). Exclusions comprised 86 infeasible profiles,
28 drive conflicts including history, 15 team ambiguities and one unexposed
window. Historical aggregate/drive MAE was 11.64/11.75 plays, 79.23/79.25
yards and 2.29/2.24 TDs. Both underpredicted TDs by over two per team-game.
Both arms simulate alternating possessions, downs, field position and clock.
The aggregate arm uses a rounded play cap per possession. The drive arm
adds cap jitter and late-game score effects. Family-specific seeds pair
indices, not random draws. This tests those changes within one simulator.
It cannot rank direct game-total forecasting against drive simulation.
Ridge MAE moved from 11.29 to 11.44 plays, 78.97 to 79.92 yards and 2.32
to 2.28 TDs. Historical target MAE moved from 1.981 to 1.987 on 7,208
exposed rows. Selective coverage and 16 paths limit inference. Pause simulator
refinement. Retain as independently reviewed negative development evidence. Keep 2023 reserved and preserve earlier negative findings.

Role ridge is a separate single attempt. Pin [freeze](evidence/conditional-role-ridge-freeze-v1.json) 65b07ab91389332b864b8bbc52c7f94666649a3b7234992fe3b014195e4baf40 and cohort a940721f28545e899d466deb131c0e8636003fff3253fc78770253908497f0ce. Verify all five source hashes and Windows 11 build 26300, Python 3.12.10 and SQLite 3.49.1. Use a fresh supervisor-owned receipt directory with exact freeze.json and separately issued authorization.json. Preserve the closed attempt. The following is the evaluator child command only, never launch directly.

```powershell
& $RidgePython -I -B -m fantasy_football.nfl_role_ridge evaluate $Catalog 7fb3998ad6f67b723eef9c5e754e364911ded74e63d6633559dc3fbfe24fa38f $ReceiptDir
```

Enforce the probe process hierarchy, 600 s, 512 MiB, 40,000 games and 100 MiB artifacts. Require exclusive execution-start.json and results.json or failure.json plus an independent supervision receipt. Stop without retry on any discrepancy.

Budget assessment across all phases: approximately 84 MB compressed PBP fits 128 MiB if release sizes agree. Four 32 MiB maxima exhaust that allowance, so count all transfers and reject oversized inputs before writes. Existing participation and wheelhouse must be local. Of 2 GiB working storage reserve 128 MiB for PBP, 100 MiB ridge artifacts, 512 MiB manifests and matched outputs and 1,308 MiB scratch. Process one file at a time. Python objects and native decoder buffers expand compressed input. A 4 GiB tree and two hours on one worker are ceilings, not proven sufficient. Proposed time split is 10 minutes ridge, 30 intake, 70 matched comparisons and 10 closeout. Require an authorized development-only resource pilot before freezing the full workload. Stop on projected excess, digest or permission drift, missing evidence, leakage or unsupported semantics. Retain counts, hashes, exclusions, timings, peak tree memory and partial coverage. Never report a partial comparison as qualified.

## Historical-first feasibility

Use the existing historical projection audit, dataset materialization, trust gates, and calibration tooling. The prior bounded ESPN study found 5,000 structural weekly forecast/actual pairs and zero authenticated-pregame pairs. [Retained evidence](VALIDATION.md#what-the-retained-evidence-supports) distinguishes what was retrieved from what can be claimed at a particular cutoff.

Start the weekly benchmark with the [approved ESPN game-time assumption](DATA.md#research-source-trust), existing historical evidence and a preregistered cohort, scoring signature and evaluation protocol. Authenticated pregame collection is optional for claims requiring actual publication time and does not block weekly modeling or backtesting. Verify pagination, missingness, scoring components, signed values, explicit zeros, source/split identities, versions and revisions. Keep provider availability, forecast generation, collection and target times separate. Use chronological training, validation and sealed-test partitions. Enforce our feature timestamps at the prediction cutoff and exclude target or post-cutoff data. The ESPN game-time comparator belongs to comparable game-time weekly tasks. Its use as an earlier-week, ROS or preseason feature requires separate as-of evidence. Propose additional collection only for a demonstrated independent requirement.

## Consolidated authorization request for evidence collection

Pending approval. Require independent rights and protocol review before
execution. Request one private retrieval each of play_by_play_2020.parquet,
play_by_play_2021.parquet, play_by_play_2022.parquet and
play_by_play_2023.parquet under
https://github.com/nflverse/nflverse-data/releases/download/pbp/
with exact SHA-256 pins in nfl_drive_history.PBP. Confirm release identities,
upstream terms, attribution and permitted private use before downloading.
Participation permission does not establish PBP rights. Exclude injury data.
Proposed combined ceilings are 128 MiB download, 2 GiB private scratch and
outputs, 4 GiB working memory, one worker and two hours total. Honor tighter
frozen limits. Preserve receipts and stop on any excess.

Request a supervised participation and play census, then a single preregistered
regular-season comparison after decoder, inventory and eligibility review.
Use 2020-22 as reused development, 2023 as validation only under its frozen
scope, strict prior weeks and seven-day embargo. Exclude 2024-25 and all final
partitions. Compare historical versus contextual ridge profiles crossed with
aggregate-v1 and drive-v1 on matched paths. Freeze keys, targets, seed, path
count, exclusions and uncertainty procedure before any evaluation. Retain
the prior negative team-volume and #314 findings. Compare ESPN, independent
and frozen hybrid estimates only where timestamps, scoring and population
align. Historical structural matches cannot authenticate pregame capture.
Keep exposed 2026 weeks and disputed actuals out of fresh qualification.

Request one separately supervised conditional role-ridge retry under
[evidence freeze](evidence/conditional-role-ridge-freeze-v1.json) after
matching the no-data probe hierarchy in VALIDATION. Preserve the closed
attempt. No automatic retries. Stop for unexpected processes, digest drift,
leakage, ambiguous semantics, missing keys, inconsistent totals or resource
breaches. Deliver immutable manifests, population reconciliation, matched
loss reports and supervisor receipts under the VALIDATION comparison gate.
No forecast promotion, publication or protected evaluation is included.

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

### Participation-conditioned independent forecasting preparation

Track B now separates enrollment, settled participation, conditional
opportunities, conditional production and unconditional outcome distribution.
The [offline preparation primitives](../src/fantasy_football/nfl_participation_research.py)
accept independently reviewed cutoff population and later label evidence;
source IDs and review references remain externally verified inputs. No
model fitting or evaluation entry point is provided. The separate
[metadata audit](../src/fantasy_football/nfl_participation_audit.py) reads
only roster and snap identity metadata for 2020?2023. Its pinned catalog
SHA-256 is 7fb3998ad6f67b723eef9c5e754e364911ded74e63d6633559dc3fbfe24fa38f,
matching the accepted Protocol v1 freeze. The 2024?2025 outcome rows and
protected final evaluation remain unopened.

| Season | QB roster rows | RB | WR | TE |
| --- | ---: | ---: | ---: | ---: |
| 2020 | 1859 | 3289 | 5233 | 2832 |
| 2021 | 1916 | 3499 | 5401 | 3109 |
| 2022 | 1844 | 3383 | 5502 | 2878 |
| 2023 | 1812 | 3249 | 5413 | 2930 |

Of these 54,149 roster-week rows, 42 lack GSIS identities (18 TE,
2 RB and 22 WR). No duplicate identified player-week key was found in
this position scope. All 2,698 QB, 6,680 RB, 11,075 WR and 6,569 TE
snap records in scope map through the existing PFR crosswalk. These
are records and identity joins, not confirmed complete pregame player
pools or participation labels. Roster statuses include active, inactive,
practice/development, reserves and released players; the revised weekly
status field has no historical cutoff timestamp or complete dress/unused
label. Snap row presence cannot prove inactive versus dressed-unused
for absent rows. The catalog contains historical attempts, carries,
targets, production/scoring components, team totals, schedules, rosters
and snaps but not authenticated historical membership/availability
vintages. No eligible prospective cohort is established.

**Preparation contract.** Enroll each scheduled team-game's complete
cutoff player pool before reading its labels, using stable game/player/team
identity, explicit affiliation and position, and reviewed source identity
and UTC observation time. Both teams must have complete independently
reviewed source populations for prospective evaluation. Date-only
schedule evidence permits only a conservative earlier-UTC-day cutoff
before the first game date. Same-day kickoff forecasting needs verified
UTC schedules and a new reviewed cutoff contract. A retrospective source
can support explicitly labeled feature research, never prospective
authentication. A player is enrolled independently of appearance/outcome.
QB, RB, WR and TE are modeled; other enrolled players remain counted as
unmodeled. Settled labels distinguish inactive, dressed unused, played
(including played with explicit zero opportunities) and unresolved.
Played means any game snap, not positive offensive usage. Require
postgame source evidence, consistent affiliation and separate explicit
counts/components; absent rows, incomplete labels and unknown values
remain unresolved. A zero conditional denominator withholds efficiency
or shares; signed production is preserved. Explicit nonparticipation
may have independently observed zero production, never inferred from
a missing stat row. Counts precede filtering: enrolled supported players,
missing/unresolved participation, independently reviewed labels, played,
inactive, dressed unused, played-zero-usage, missing counts/components,
unsupported positions. Audit completely disjoint player identities and
team opportunity conservation.

Select latest eight prior enrolled same-position games, four-game
sensitivity, strictly earlier season/week and dates earlier than first
target-week date minus seven days. Validate selected rows after
selection; do not backfill missing labels. Use only bytes observed by
prediction cutoff in reviewed-vintage mode; retrospective feature mode
discloses the revision limitation. Record prior identities, played
frequency, conditional channel means (attempts/carries/targets), pooled
conditional team shares where team totals are time-valid, conditional
yards per opportunity, receptions per target, receiving yards per
reception, non-yard scoring component means and snap-share features.
Separate missing denominators. The last two enrolled game snap means
minus older mean measure role change, requiring explicit snap shares
including known nonparticipation zeros. Track most recent team change
and same-team history count; position-mixed history is withheld. Team
context uses last four own and opponent games with the same embargo,
including opponent-familiar faced totals joined to the other team in
that prior game; no realized target team volume. This preserves feature
and label separation.

**Proposed staged comparison, not authorized for scoring.** Pin the
complete enrollment and label artifacts, exact code/catalog/metadata
digests, source review, feature and cohort identities, environment and
exclusive session receipt before any scored study. Use 2020?2022 for
development and 2023 as reused validation only if a reviewed historical
retrospective population and complete settled labels can actually be
established; no pregame claim follows. If unavailable, use a new
prospectively collected cohort under a separately approved 2027 enrollment
and protected evaluation design. No 2024?2025 or final holdout scoring.

1. Participation incumbent: equal-weight played fraction over selected
   enrolled histories. Report Brier, log score with explicitly predeclared
   boundary treatment (unbounded log loss for impossible realized events),
   reliability, zero/positive participation, position and weekly counts,
   and common cohort coverage. A proposed challenger is L2-penalized
   logistic regression with intercept unpenalized and penalty 0.10 on
   standardized coefficients under mean negative log likelihood, using
   only participation fraction, last-two played count, mean snap share,
   recent snap delta, team change and same-team count. Fit scaling on
   training only, drop constant features, exclude missing on a common
   predeclared feature cohort. Separate continuation decision: at least
   0.005 absolute and 2% relative validation Brier improvement, no more than 0.02 increase in row-weighted absolute reliability error
   or 0.05 increase in absolute populated-bin error using fixed width-0.1
   probability bins (minimum 50 matched rows per bin), and lower weekly
   Brier in at least two-thirds of comparable weeks. Thresholds require
   independent approval before scoring.
2. Opportunity incumbent: direct equal-weight prior usage mean on
   complete enrolled histories (explicit zeros), with the existing
   observed-participation rolling benchmark separately reported on its
   matched conditional cohort. Compare played-state opportunity means
   and team-linked conditional shares times participation probability.
   Team-volume control is prior four-game own mean; no new opponent
   volume challenger is implied by Protocol v1. Allocate each team
   channel by unconditional expected shares (p times conditional share),
   require nonnegative values and exact conservation with remainder.
   If modeled shares exceed one, withhold allocation and count failure;
   no silent normalization or removal based on outcomes. Report all
   attempted team/player coverage and remainder. Primary channels:
   QB attempts/carries, RB carries/targets, WR and TE targets/carries;
   other channels retained explicitly for accounting. A later bounded
   challenger may use ridge residuals over the existing rolling usage
   incumbent, context, snap change, role and affiliation, fixed 0.10
   regularization under mean squared loss with training-only standardized
   features and unpenalized intercept. Nonnegative count output and
   conservation require a reviewed exact constraint rule before execution.
   Score unconditional and played-only opportunity errors independently: MAE,
   RMSE, bias, zero/positive, paired row/week variation. Proposed screen
   0.50 attempts, 0.25 carries or 0.15 targets absolute and 2% relative
   MAE gain by position/channel, at most 2% RMSE loss and lower weekly
   MAE in at least two-thirds of comparable weeks. Coverage must not
   decline through target-dependent exclusion.
3. Only after opportunity continuation, propose component production and
   distribution evaluation. The initial reference is equal-weight rolling
   full-PPR points; a played-state distribution may use complete joint
   prior opportunity/production atoms, with a separate nonparticipation
   zero atom. The implemented composer uses exact rational weights and
   the audited signed full-PPR transform, preserving explicit events and
   unusual production; it does not fit or sample a distribution. Compare
   MAE, signed error, CRPS, zero calibration, tails and coverage/width
   separately from opportunity accuracy. Production and dependence
   candidate definitions require their own review.

Use paired comparison on identical admitted rows within each stage and
position/window, and report coverage before target filtering. Use
whole-week dependence-aware diagnostics; reused 2023 outcomes cannot
establish superiority. Proposed minimum per position/window is 500 common validation rows, with
at least 50 played and 50 nonplayed rows for participation, and at least
12 comparable validation week groups with 20 common rows per group for a
weekly continuation claim. Sparse bins or inadequate exposure are
inconclusive, not a reason to change the cohort. Adequacy and power must
be independently reviewed using frozen counts before scoring; insufficient
coverage is a no-go.
Propose at most one supervised attempt per separately approved stage,
one worker, five minutes, 512 MiB recorded peak working memory, 40,000
unique labeled player-games, 100 MiB new private artifacts, no retries
or network acquisition. A separate final prospective cohort, source and
league scoring reconciliation, distributional/decision and operational
acceptance, versioned promotion and rollback remain necessary before
production use. No model fitting or comparison is authorized by this
preparation increment. ESPN and equal-weight research incumbents remain
in force; Track A qualification is independent.

### Conditional role and opportunity comparison v1

This independently reviewable proposal separates played-only historical
research from the unresolved complete enrollment study. The sealed
[aggregate freeze receipt](evidence/conditional-role-ridge-freeze-v1.json)
SHA-256 is `65b07ab91389332b864b8bbc52c7f94666649a3b7234992fe3b014195e4baf40`;
cohort SHA-256 is `a940721f28545e899d466deb131c0e8636003fff3253fc78770253908497f0ce`.
Only the already accepted 2020-2023 catalog is an input. The new participation
assets are outside the frozen model cohort. The catalog's immutable union of
stat and mapped snap identities retains missing joins as unresolved. Positive
recorded snaps establish the conditional population. A missing stat row is
not zero; a missing snap row does not establish nonparticipation. Other
positions remain in player history. Reject inconsistent team/game identity,
position changes, incomplete windows and zero pooled team denominators. Complete
historical pregame enrollment and source revision availability remain unverified.

Use 2020-2022 development, reused 2023 diagnostic validation, and protected
2024-2025 outcomes. Targets are QB attempts, RB carries/targets and WR/TE
targets. Four-game primary and eight-game sensitivity select the latest
observed positive or unresolved history entries strictly earlier in scoring
week and strictly before the earliest target-week game date minus seven days.
Check all selected rows after selection, never backfill incomplete entries.
Prior own-team and opponent-faced context uses exactly four scheduled games
under the same cutoff, settled with exact team totals. Affiliation is the
retrospectively corroborated game team; its historical cutoff vintage is not
established. This is conditional on actual participation and does not model
missing or inactive players.

For each target/window, the incumbent is the equal-weight count mean over the
selected history. The challenger predicts a residual from these seven features:
rolling count mean, sum of player counts divided by sum of exact team counts,
mean offensive snap fraction (catalog units 0-1), mean of latest two snaps
minus mean of the older selected snaps, mean prior four own-team counts,
mean prior four opponent-faced counts, fraction of selected games on the target
team. Standardize each feature with development mean and population SD (constant
column scale 1). Minimize mean squared residual loss plus 0.10 times the sum
of squared standardized coefficients, excluding the intercept. Solve the small
normal equation deterministically; clip predicted count at zero. No tuning or
rounding. Candidate/position/window fits are separate; no team conservation or
unconditional odds claim follows from this single-player count experiment.

Use common paired validation rows. Require at least 500 training and 500
validation rows and 12 weeks with at least 20 common rows each. Score MAE, RMSE,
bias, paired MAE gain, zero/positive and weekly differences. Continuation requires
absolute MAE gain of 0.50 attempts, 0.25 carries or 0.15 targets; at least 2%
relative MAE gain; at most 2% RMSE deterioration; strictly better weekly MAE in
at least two-thirds of qualified weeks. All validation rows contribute to
primary metrics. Inadequate slices are inconclusive before fitting. No
promotion or claim of independent superiority follows from reused validation.
Efficiency, participation and dependency models retain their own gates.

Frozen 2023 rows (4/8): QB 559/484, RB 1113/963 for each target, WR 1826/1566,
TE 650/479. All have 18 weeks at the minimum weekly count; QB and TE eight-game
results are inconclusive. The union contains 28,010 player-game identities;
2,142 team-games reconcile. The freeze hashes source dependencies, Python,
SQLite, platform, cohort, operating policy and all coverage denominators.

Proposed one-session authorization receipt must contain scope
`one_conditional_role_ridge_v1_comparison` and the exact accepted freeze hash.
Run `python -m fantasy_football.nfl_role_ridge evaluate <sealed-catalog>
<catalog-sha256> <private-receipt-dir>` under explicit supervision only after
independent acceptance and separate authorization. One worker, ten minutes,
512 MiB peak working set, 40,000 player-games, 100 MiB private artifacts, no
retry. The runner binds the exact frozen receipt and uses an exclusive start
marker before reconstructing the cohort. External deadline/memory supervision
remains required. No evaluation or fitting was performed on the private data.

### Prospective 2027 research evidence specification (proposed)

Register separate weekly and individual-game checkpoints before enrollment:
weekly cutoff 60 minutes before the earliest scheduled NFL kickoff and game
cutoff 30 minutes before the selected game's scheduled kickoff, both UTC.
Pin the schedule revision and reconcile rescheduling against actual kickoff.
Capture must finish strictly before both registered cutoff and kickoff; late,
partial, incoherent or unverified captures are excluded. Do not switch cutoffs
based on outcomes. Separate checkpoint cohorts and label their information sets.

Reuse `live_evidence_capture` with initial and reconciliation league responses
(`mTeam`, `mRoster`, `mMatchup`, `mSettings`, `mStandings`), complete paginated
`kona_player_info` for the exact scoring week, `proTeamSchedules_wl`, and NFL
scoreboard. Preserve page offsets/limits/pool scope and raw response digests,
source retrieval times, capture start/end and canonical validation receipt.
Verify league/scoring identity, current period, all eligible player IDs,
lineups and locks, NFL team and game IDs; ESPN fantasy pool completeness alone
does not establish an NFL team-game enrollment population. Record both actual
retrieval time and source publication time when verified; never manufacture
historical availability. Independently supplied league-scored forecasts must
bind same player/game/period/scoring identities, model/build/config, inputs,
cutoff and output digest before outcomes. Freeze membership before labels.

For NFL enrollment and availability, require an approved rights-cleared
complete team/game roster source (e.g. licensed game-roster feed with inactive,
dressed-unused and played statuses), timestamped injury/designation revisions,
transactions and GSIS/ESPN crosswalk review. The public weekly roster and
injury families support supplementary context only until their exact cutoff
vintages and completeness qualify. Preserve active roster, practice squad,
reserve, inactive, ambiguous transfer and missing states distinctly. A final
postgame game-roster receipt plus settled player and team statistics and
positive-snap evidence should reconcile identities and explicit zeros. Capture
settlement after official finalization and again after correction review;
retain immutable original and revised source bytes, never overwrite.

Keep raw data, manifests and canonical receipts under ignored private outputs
and existing backup/recovery controls. Register independently reviewed 2027
predictions and eligibility populations before any labels are opened. Partition
by scoring week/game, preserve all missing/excluded rows in denominators and
protect final outcome bytes from exploratory candidate access. Freeze comparator,
model, cohort, metrics and publication permissions before readout. No new
collection, schedule changes, host action or model promotion follows from this
specification. Host operator, rights-cleared enrollment source and separately
approved capture cadence are outstanding.

### Conditional production and event research proposal

The authorized conditional role-ridge attempt was stopped by the external
supervisor during interpreter startup (0.438 seconds; 40,370,176 bytes peak
sampled combined working set). Windows conhost.exe was counted as an unexpected
third descendant alongside the venv launcher and actual interpreter. No
execution-start marker, candidate results or evaluator output exists. The
one-attempt grant is closed; no retry or threshold change is permitted. Private
supervision receipt SHA-256 `f59c254cdeaa9e1c5cd1e0bb13aa7a7f11c4d49a163bac4e51a11754ea589c5d`;
authorization receipt `ac47c703e3cdd8e91e9ae298bf5407f6f0e28ceda38d57600f3dd35883b76779`.
The frozen cohort and eight eligible/two inconclusive slices remain unchanged.
No empirical disposition of the ridge challenger follows. A future explicitly
approved attempt must first verify the launcher, interpreter and console helper
in a no-data supervisor probe; count all process-tree working sets while
separately counting analytical workers. The rolling incumbent remains in force.

The next conditional production proposal uses the existing independently
corroborated played-state catalog, separate from unresolved complete enrollment.
`nfl_conditional_production` prepares a four-game primary and eight-game
sensitivity history using the exact prior-week/seven-day embargo. The complete
union ledger must retain missing/other-position rows; no incomplete history
backfill. Require exact player/game/team identity, positive snap evidence,
settled opportunities and signed full-PPR components. Development 2020-2022,
reused 2023 diagnostic validation; protected 2024-2025 and final cohort remain
unopened. Missing source rows remain unknown. No new fitting is authorized.

The unchanged opportunity forecast is the arithmetic mean of attempts,
carries and targets in the complete selected window. QB efficiency compares
passing yards/attempt and rushing yards/carry; RB/WR/TE compare rushing yards/carry,
receptions/target and receiving yards/target. For each channel, compare the
mean of the per-game ratios on historical positive denominators against pooled
production divided by pooled opportunities. An empty positive denominator
withholds the rate. For point forecasts multiply each rate by the same rolling
opportunity mean. Include exact equal-weight historical event count means for
all signed touchdown, turnover and conversion fields. Preserve unusual and
zero-denominator production in the signed residual after subtracting all
modeled channel/event contributions. Pooling and equal-weight volume means
algebraically reproduce the direct rolling point mean; this is an exact
accounting check, not a new competitive candidate. Equal-game efficiency
provides a genuinely different challenger. Retain exact joint prior-game
atoms as the conditional full-PPR distribution reference: each atom weight
1/N and participation mass one because the research population is played-only.
No independence between component channels is imposed.

Rare event occurrence comparison uses the same played history: raw probability
k/N versus fixed Jeffreys half-count smoothing `(k+0.5)/(N+1)`, separately for
each event and position. This compares occurrence calibration only; do not
convert smoothed event probabilities into independently sampled fantasy scores.
Report explicit zero and positive counts, event count means and point incidence.
The joint raw-atom forecast is scored with exact finite-distribution CRPS and
zero-event Brier; comparison to alternative full distributions requires separate
review. No claim of unconditional participation or production accuracy is made.

Before empirical admission freeze exact common cohort identities, feature/source
hashes, target-specific positive-denominator and event comparison denominators,
counts per season/position/week, runtime and environment. Proposed first
comparison uses all paired 2023 target rows with at least 500 development and
500 validation rows and 12 weeks of at least 20 paired rows. Require 50 positive
and 50 negative labels for a rare-event occurrence comparison; otherwise
inconclusive. Point-estimate continuation: at least 0.10 PPR and 2% relative MAE
improvement, at most 2% RMSE deterioration and strictly lower MAE in at least
2/3 qualified weeks. Efficiency continuation: at least 0.05 yards per
denominator (0.01 receptions per target) and 2% relative MAE improvement with
the same RMSE/week gates. Event Brier continuation: at least 0.002 absolute and
2% relative improvement, lower Brier in 2/3 qualified weeks; inspect event
reliability and rare-event coverage separately. These thresholds require
independent acceptance before execution. Use paired week-level differences,
report exposure and descriptive variability; reused 2023 cannot establish
predictive superiority. One proposed session, one worker, ten minutes,
512 MiB peak working set, 40,000 labeled player-games and 100 MiB private outputs
subject to exact freeze and separate grant. No additional private comparison
or protected outcome read occurred.


### Joint NFL game forecasting research

The independent NFL statistical architecture is a primary development objective.
ESPN remains the production projection incumbent. Equal-weight historical means
remain research comparators. The reference implementation in
`nfl_game_forecast` supports three research families: rolling historical team
profiles, a regularized context profile, and a bounded drive generator; the
aggregate generator is a structural ablation. See
[Technical Reference](TECHNICAL_REFERENCE.md#joint-nfl-game-research-interface).
No authentic model fitting, promotion or new collection is implied.

The next consolidated comparison requires an approved complete game schedule,
paired settled offense/defense profiles, player affiliation and participation,
explicit opportunity shares and remainder, and settled component outcomes.
Existing 2020?2023 weekly statistics, rosters, snaps and schedules can support
retrospective game totals and conditional player history; they cannot prove
complete cutoff-time player enrollment or historical source vintages. Drive
features require play-by-play and validated drive/possession joins. Review
[nflverse source catalog](https://nflverse.com/data.html),
[update schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
and [opportunity dictionary](https://nflreadr.nflverse.com/articles/dictionary_ff_opportunity.html)
before any acquisition. A proposed first intake is four revision-pinned 2020?2023
play-by-play assets, private and checksum verified, subject to dataset-specific
rights, release metadata and a separately approved size/runtime budget.
Depth charts, injuries, NGS and expected opportunity are subsequent evidence
families; revised retrospective records cannot authenticate pregame availability.
No new paid service is necessary for this design.

Freeze identical game/team and matched player cohorts before evaluating the
rolling 4/8-game profile, fixed ridge context and drive/aggregate alternatives.
Use 2020?2022 development and reused 2023 validation, with seven-day embargo
and earliest game-day cutoffs from a complete verified schedule; keep 2024?2025
and final evaluation protected. Compare team volume, efficiency and scoreboard
component MAE/RMSE/bias; player component MAE, CRPS, event Brier, reliability,
interval width/coverage, participation coverage and unallocated remainder.
Report week/game-grouped paired differences, uncertainty and resource usage.
Conservation and complete path replay are mandatory. Preregister numeric
continuation thresholds, exposure, pinned data/implementation and resource
limits before requesting a single empirical session. No outcome evaluation
is authorized by this architecture. Individual historical source availability,
rare events, role changes and external projection interfaces remain research
dependencies.


### Development possession preparation

nfl_drive_history.prepare_game consumes independently verified settled 2020-22 regular-season pass, run and field-goal rows with exact eligible play IDs. Group fixed_drive by possession team and count each drive duration once. Rates use dropbacks for sacks, attempts for completions, interceptions and passing TDs, runs for fumbles and rushing TDs, drives for field goals. Zero kick exposure leaves conditional accuracy undefined. Other empty denominators fail. Opposing offense supplies defense allowed. compare crosses four-game history and context ridge with both v1 samplers. See WR-019 matched development replay v1 above for development evidence.

[Release metadata](https://github.com/nflverse/nflverse-data/releases/expanded_assets/pbp) identifies play_by_play_2020.parquet through play_by_play_2023.parquet under releases/download/pbp/. SHA-256 pins in nfl_drive_history.PBP cover about 83.7 MB total. Reserve 2023 for validation. Require schedule and game dates, reviewed possession and play eligibility, player identifiers, roles and time-appropriate availability. Development pins verified for 2020-22.
