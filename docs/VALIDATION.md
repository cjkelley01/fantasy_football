# War Room validation

**V0–V5: assurance and acceptance.** This reference owns bounded implementation/numerical/empirical/decision evidence and promotion/release obligations. [METHODOLOGY](METHODOLOGY.md) owns analytical meaning, [DATA](DATA.md) source trust, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) executable contracts and [CONTRIBUTING](../CONTRIBUTING.md) developer procedures. [Authority and precedence](../AGENTS.md#authority-and-precedence) applies; [BACKLOG](BACKLOG.md) retains exact outstanding criteria and reviewer dispositions. Passing tests or adopting documentation is not scientific promotion or release approval.

- [Assurance scope and evidence status](#assurance-scope-and-evidence-status)
- [Implementation correctness](#implementation-correctness)
- [Numerical correctness and reproducibility](#numerical-correctness-and-reproducibility)
- [Empirical validity](#empirical-validity)
- [Decision validity and model promotion](#decision-validity-and-model-promotion)
- [Operational validation and release limitations](#operational-validation-and-release-limitations)

## Assurance scope and evidence status

Assurance answers five different questions. Correctly executing a provisional model establishes neither calibrated forecasts nor useful decisions nor a release-ready application. Current [capabilities](../README.md#current-capabilities) and the following evidence map describe bounded support, not certification.

| Question | Evidence that can establish a bounded claim | What it cannot establish |
|---|---|---|
| Implementation correctness | Independent finite-universe references, invariants, adversarial inputs and cross-layer consistency (V1) | Rules not independently sourced, every finite-float extreme, or optimality outside the covered universe |
| Numerical/statistical correctness | Reconciled path counts, frozen draws/goldens, estimator/interval references, worker/recovery parity (V2) | Exact sequential coverage merely from reproducibility, or empirical football calibration |
| Empirical validity | Authentic temporally isolated forecast/actual evidence and support/calibration diagnostics (V3) | Promotion from retrospective pairs alone, synthetic fixtures or low Monte Carlo error |
| Decision validity | Covered candidate universe, paired championship comparisons, proxy/full-path validation and robust selection (V4) | Offer acceptance, waiver success or a global optimum after screening/caps |
| Operational readiness | Representative repeated workload, storage/security/lifecycle evidence and independent release disposition (V5) | Clean-machine/browser/process/live behavior inferred from injected worker fixtures |

Use [D2's evidence vocabulary](DATA.md#evidence-vocabulary) exactly: **Verified live** is a bounded authorized observation; **Verified by tests** is synthetic/sanitized code evidence; **Unverified** needs evidence; **Unsupported** is unavailable/unsafe in the investigated source or consumer. A rule interpretation, source label, schema/hash, approved assumption or passed test is not interchangeable with live semantic verification. No live verification is performed by this document.

| Current identity / policy | Evidence status and limitation |
|---|---|
| Normal default `provisional-independent-normal-v1:missing-projection-zero-v1`, public `missing_projection_outcome="deterministic-zero-v1"` | Accepted Missing-Projection Numerical Compatibility policy/compatibility, **Verified by tests**; dispersion remains provisional, not authenticated pregame calibration. Custom versions remain supported. [Identity owner](TECHNICAL_REFERENCE.md#normal-private-draw-bytes-and-public-policy-identity). |
| Empirical default `provisional-projection-empirical-residual-v1` | Internal versioned engine input; fitted evidence/parameters determine identity. Provisional, not an approved calibrated replacement; public API exposes Normal only. [Model owner](METHODOLOGY.md#internal-empirical-residual-outcomes). |
| Projected-optimal starters, equal-week V(R), mandatory sequential transactions | Current model policies, not empirical claims of championship-optimal decisions. [Mechanics](METHODOLOGY.md#season-simulation-and-lineup-optimization), [transactions](METHODOLOGY.md#roster-evolution-and-transaction-rules); Exact Finite-Score Objective Ordering; Incomplete-Valuation Transaction Selection limitations below. |
| `all_league_teams_v1` postseason acquisitions | Named `approved_v1_assumption`, not verified ESPN permission. Validated configuration is a distinct supported authority; unresolved permission fails at the dependent boundary. [Participation owner](METHODOLOGY.md#operational-essential-acquisitions). |
| `wilson_score_bonferroni_familywise_v1` and `paired_discordance_wilson_bonferroni_familywise_v1` | Implemented approximations with specified allocations, not universal exact finite-sample/sequential guarantees. Progressive Inference Coverage remains open. [Inference owner](METHODOLOGY.md#absolute-precision-and-stopping). |
| M0 evidence-role contract 3 | Seven exact roles bind DATA/METHODOLOGY/VALIDATION/TECHNICAL_REFERENCE sections and implementation definitions. Offline checks record historical identity, **not historical byte authentication**, live compatibility or release acceptance. [Register](DATA.md#m0-consumer-dependency), [adversarial tests](../tests/test_m0_verification.py). |

Outstanding Live Scoring and Lineup-Lock Evidence; Standings Cutoff and Matchup Carry Evidence live source/settlement authority, Partial-Season History and Multiweek Support unsupported multiweek regular behavior, League Rules and Transaction Timing Evidence league semantics, Outcome Calibration and Scientific Promotion scientific evidence, Release Acceptance release/output/provenance, Exact Finite-Score Objective Ordering; Incomplete-Valuation Transaction Selection mechanics, and Progressive Inference Coverage inference remain explicit. An incomplete capability must suppress the dependent success/probability claim; it must not be replaced by a guessed rule, zero or complete-only denominator. Approval of a future investigation is not approval of its method or a new feature.

## Private Serve acceptance

For BACKLOG private host operation and TECHNICAL_REFERENCE private Serve
ingress v1, test_private_access covers invalid configuration, real loopback
socket separation, owner changes, forged and duplicate headers, foreign
origins, typed writes, denial of operator routes, both allowed identities
and a shared synthetic baseline. The TCP fixture substitutes a process ID
for the Windows service. App.test checks shared startup without administrative
fetches. These tests cannot establish live Tailscale behavior. Require a
separate security review and the USER_GUIDE two-client and negative access
matrix on the intended host, including restart, revocation and rollback.

## Proposed minimum pull request checks

The six integration heads reported no automated statuses or check runs.
For future releases propose one read-only pull request workflow on a pinned
Windows runner with locked dependencies, no deployment secrets and no live
league requests. Run offline repository and wire-contract tests, synthetic
calendar, admission, publication and recovery fixtures, frontend typecheck
and focused affected components. Report the tested commit, skipped cases,
failure logs and exit status. Reject stale results after head changes.
Keep expensive numerical, host and empirical gates separate. No CI workflow
or branch protection change is enabled by this proposal.

## Roster evolution evaluation

Proposed authorization in two stages. First inventory approved, pseudonymized historical league snapshots, chronological rosters, lineups, transaction logs, eligibility, waiver calendars, availability, balances, priority and scoring vintages. Request separate consent for additional leagues stratified by rostered fraction of the eligible pool, competition size and market type. CGL can establish local counts and realized turnover where covered. A season-end roster cannot recover unsuccessful bids, historical availability, locked lineups or manager intent. A single league cannot identify cross-format effects. Record missing fields and deny affected comparisons. No acquisition or replay granted.

Then freeze league-season splits, rolling forecast origins immediately before each decision window, source availability timestamps, eligible population, objective, paired path seeds, loss margins and reporting thresholds before observing holdouts. Fit only earlier seasons and leave whole leagues out for transfer. Keep settlement corrections separate. Preserve forecast vintage and exclude any origin with unknown prior information. First compare A and B, then C on compatible aggregate targets and D or hybrid only where exact scoring is preserved.

Measure acquisitions and spend per eligible team-window, unfilled starts, active managers, turnover, available legal replacements by position, budget/priority paths, and net incremental starter points after foregone drop value against frozen hold lineups. Label observational differences as associations. Compare team points by MAE and distributional CRPS, outcomes by Brier loss and reliability curves with tie handling, and playoff/title calibration at common horizons. Report coverage, paired loss deltas, recommendation reversals, objective regret on tractable exact fixtures, and uncertainty clustered by league-season with week blocks. Paths reduce numerical error only. Few independent title outcomes mean inconclusive calibration. Retain simpler methods unless reviewed noninferiority, transfer, subgroup, cost and decision gates pass.

### Retained synthetic comparisons and canonical benchmark

Local research revision 2324f1932cf9d2b86b52ec92d100ee2dbca5d2bc ran 256 paired four-team seasons. C moved from -24 to +120 net titles solely on reversing allocation order. D and E retained equal slot coverage and projected totals but disagreed on 29 hold champions and 17 paired effects. Investigate both without promotion. Observed ADD records and transaction counters cannot reconstruct unmet demand.

The separate canonical matrix at 5d577835a62c1eb16492c3a89097d69dfe53bbd9 retained 129,881 of 140,760 path records across 42 full and three capped cells, with exact overlap agreement. Audit f99efc67a1236dec1caaad73d1f9be44babe17b5 records 68-69% of optimized single-worker season and paired loop time in outcome generation. No title changes were observed for the benchmark team. This does not establish decision precision or equivalence between different policy models. Preserve limits and evidence. No rerun authorized.

Vary one factor at a time. Compare shared NFL reuse, event skips with unchanged state, batch size, vectorization, compatible caches and common random numbers. Require path parity for optimizations, identical results after interruption/resume, safe cancellation and stale-key rejection. Record paired variance and covariance. Use exact deterministic enumeration for small finite cases. Predeclare fixed looks or simultaneous sequential bounds for adaptive allocation. Do not stop on a favorable sign. Compare worst and typical precision against a fixed reference budget and disclose incomplete convergence. Repeated runs measure system noise, not forecast skill.

## Implementation correctness

The invariant comes from its current owner; the reference establishes only its declared input universe/objective. The [independent reference contracts](METHODOLOGY.md#independent-correctness-and-remaining-obligations) distinguish exhaustive allocation, bounded correction sequences, feasible histories and the mandatory sequential policy. Agreement among helpers sharing arithmetic or transitions is not independent proof of all invariants.

| Area / accepted invariant | Current owner | Implementation and independent/adversarial evidence | Established scope / remaining gate |
|---|---|---|---|
| I1: Lineup uses configured capacities/eligibility, each player once, maximum projected total then stable ties; missing/zero/negative unavailable | [Season](METHODOLOGY.md#exact-projected-lineup-objective-and-ties) | [lineup_optimizer.py](../src/fantasy_football/lineup_optimizer.py); independent enumeration `_reference()` and seeded FLEX/slot/tie/ownership cases in [lineup tests](../tests/test_lineup_optimizer.py) | Declared deterministic objective on fixtures. Exact Finite-Score Objective Ordering uses a Fraction oracle that checks exact stored-float ordering and stable ties on ordinary, extreme and subnormal fixtures. |
| I2: Ownership, holds, IR permission and essential-only improvements remain legal after every effect; all legal corrections observable | [Transactions](METHODOLOGY.md#independent-correctness-and-remaining-obligations) | [weekly_transactions.py](../src/fantasy_football/weekly_transactions.py), [evolving_state.py](../src/fantasy_football/evolving_state.py); `_exhaustive_small_correction_oracle()` in [weekly tests](../tests/test_weekly_transactions.py), [state tests](../tests/test_evolving_state.py) | Independent bounded legal correction sequences include compound IR, simultaneous vacancies and protection. No voluntary upgrade is authorized; do not make a second required drop unreachable to satisfy an assertion. Incomplete-Valuation Transaction Selection remains. |
| I3: Shared replacements cannot fill two teams; conservative opposing allocation preserves target-adverse ties and residual pool | [Replacement/reference contracts](METHODOLOGY.md#independent-correctness-and-remaining-obligations) | [roster_value.py](../src/fantasy_football/roster_value.py), `exhaustive_allocation_oracle()`; seeded complete-leaf and QB/FLEX 29-point regression in [valuation tests](../tests/test_roster_value.py) | Oracle allocates unused/opponent leaves before lineup evaluation, without production allocation transitions/pruning. Dominance enabled **and disabled** must match effect sets/objective ties; no arbitrary pool cutoff or approximate fallback. Arithmetic and decision-validity limits remain. |
| I4: Full feasible histories and prescribed sequential choices remain distinct; current shared state/priority updates after each turn | [Reference contracts](METHODOLOGY.md#independent-correctness-and-remaining-obligations) | [transaction_cycle.py](../src/fantasy_football/transaction_cycle.py): `enumerate_feasible_cycles()`, `execute_sequential_policy_reference()`, `validate_operational_policy_equivalence()`; [cycle tests](../tests/test_transaction_cycle.py) | Tree branches pass/all authorized plans; it is not a global league optimizer. Unresolved legal branches stay reachable with value None. Separate legal-enumeration and terminal-valuation completeness; interrupted enumeration returns no exhaustive result. Policy equivalence needs determinate choices and full traces/final states, not feasible-tree hindsight. |
| I5: Freeze projected starters before realized scores; reconcile W/L/T/PF, distinct ties, seeds, championship/consolation rounds, carry and final placements | [Season](METHODOLOGY.md#frozen-scoring-and-standings) | [weekly_engine.py](../src/fantasy_football/weekly_engine.py), [postseason.py](../src/fantasy_football/postseason.py), [season_simulator.py](../src/fantasy_football/season_simulator.py); hand-checkable [weekly](../tests/test_weekly_engine.py), [postseason](../tests/test_postseason.py), [season tests](../tests/test_season_simulator.py) | Multiple configured leagues, signed points, aggregate reversals/byes and independent bracket rounds are fixture evidence. No guessed consolation/unsupported tie/reseed semantics. Partial-Season History and Multiweek Support: partial execution rejects multiweek regular periods; ordinary execution lacks aggregate reconciliation or equivalent explicit guard, so do not assert it fails closed for that format. |
| I6: Observed assignments match temporally authoritative canonical slots/capacities; independent locks, actuals, full period, cutoff/carry reconcile once | [Partial Week](TECHNICAL_REFERENCE.md#permission-and-realization-interfaces), [Current-week temporal evidence and permissions](DATA.md#current-week-temporal-evidence-and-permissions) | [partial_week.py](../src/fantasy_football/partial_week.py); forged eligible slots, overcapacity, unreliable timing, membership/cutoff/carry failures in [evidence](../tests/test_partial_week.py), [partial-season](../tests/test_partial_season.py), [live-boundary tests](../tests/test_live_scoring.py) | Legal hypothetical assignments cannot rewrite observed evidence or fixed points. Schema/digest/elapsed time is not permission. Deterministic supplied remainder is not a calibrated in-game model; automatic live translation remains unavailable. |
| I7: Engine/service/background/HTTP preserve configuration, identities, units/nulls, coverage/ranking/errors; frontend displays backend meaning | [Application](TECHNICAL_REFERENCE.md#validation-nulls-and-compatibility), [Interface](INTERFACE.md) | [service.py](../src/fantasy_football/app/service.py), [HTTP](../src/fantasy_football/app/http.py); [service tests](../tests/test_app_service.py), [cross-layer tests](../tests/test_backend_validation.py); [App](../frontend/src/App.test.tsx), [Overview](../frontend/src/LeagueOverview.test.tsx), [Opportunity](../frontend/src/OpportunityExplorer.test.tsx), [Trade Lab](../frontend/src/TradeLab.test.tsx), [Simulation Center](../frontend/src/SimulationCenter.test.tsx) | Synthetic API/DOM fixtures establish bounded parity/races, not actual browser accessibility or ESPN operation. Preserve legacy probability-points field pass-through; Interface and Action UX owns compatibility review. No UI analytical engine or public partial-week support implied. |

### Exactness and unresolved mechanics

**Exact Finite-Score Objective Ordering** addresses the synthetic Decimal-context and rounded-valuation counterexamples. At Decimal precision 28 the prior solver could misorder the 1e30 + 1.0 and 1e30 + 2.0 assignments. The corrected two-slot example selects (1,3), matching the rational oracle. The acquisition regression selects the exact higher-value roster even when the two alternatives report the same float total. The reviewed production correction and policy identity follow-up merged in [PR #241](https://github.com/tdkelley2001/fantasy_football/pull/241). Representative CGL execution and release acceptance remain separate.

**Incomplete-Valuation Transaction Selection** stops before executing a plan if another eligible legal effect has incomplete V(R). The mixed-valuation regression exercises a complete alternative alongside the incomplete branch. Production and the independent sequential reference retain the same state, while the reference reports `determination_complete=False`. The season stops before scoring and Monte Carlo records an incomplete path or rejects strict completion, with no zero substitution. This is synthetic verification. The correction merged after independent review in [PR #235](https://github.com/tdkelley2001/fantasy_football/pull/235).

## Numerical correctness and reproducibility

The WR-023 lineup oracle enumerates assignments and independently sums
stored floats as Fractions. The allocation oracle enumerates small opponent
pools and uses Fraction objectives for improvement and target-adverse ordering.
Production uses exact integer units. The simulation configuration binds the new
ordering semantics so old and new checkpoints cannot mix. Outcome draw keys
and float result formats retain their existing contracts.

The [numerical standards](../CONTRIBUTING.md#numerical-verification-standards) require path-level/reference equality before aggregate comparison. Match snapshot, model/ordered parameters, policies, seed and exact path indices. Fixed-path equivalence differs from adaptive stopping: a different look schedule may execute a different prefix. Checkpoint execution-policy compatibility can be stricter than mathematical draw equivalence.

| Area / accepted invariant | Current owner | Implementation and reference evidence | Established scope / remaining gate |
|---|---|---|---|
| N1: Each complete path reconciles one champion, qualification and placements; probabilities use requested paths, incomplete paths do not disappear | [MC aggregation](METHODOLOGY.md#complete-path-estimators-and-reconciliation) | [monte_carlo.py](../src/fantasy_football/monte_carlo.py), independent prescribed outcomes/counts in [MC tests](../tests/test_monte_carlo.py), [precision tests](../tests/test_monte_carlo_precision.py) | Hand-counted counts/denominators, signed/zero values and incomplete suppression. Current compact counts do not deliver all Release Acceptance bye/seed/advancement/final W/L/T outputs. |
| N2: Baseline Wilson metric/look family and paired discordance calculations match independent references | [Precision](METHODOLOGY.md#absolute-precision-and-stopping), [paired inference](METHODOLOGY.md#paired-comparisons-and-probability-units) | [monte_carlo_precision.py](../src/fantasy_football/monte_carlo_precision.py), [scenario_evaluator.py](../src/fantasy_football/scenario_evaluator.py); known toy/boundary/planned-look checks in [precision tests](../tests/test_monte_carlo_precision.py), independent paired counts in [scenario tests](../tests/test_scenario_evaluator.py) | Arithmetic references establish implemented approximations/allocations, not exact nominal coverage. Missing pairs reject; paired intervals are not differences of standalone endpoints. Progressive Inference Coverage remains unresolved below. |
| N3: Draw identity excludes ownership/order/workers; matched scenarios use shared path indices, no resampling after actions | [Outcome identity](TECHNICAL_REFERENCE.md#normal-private-draw-bytes-and-public-policy-identity), [MC identity](TECHNICAL_REFERENCE.md#configuration-run-and-evaluation-scopes) | [player_outcomes.py](../src/fantasy_football/player_outcomes.py), [frozen historical oracle](../tests/legacy_normal_reference.py); [outcome tests](../tests/test_m33_player_outcomes.py), [missing-policy tests](../tests/test_missing_projection_zero.py), [paired scenario tests](../tests/test_scenario_evaluator.py) | Missing draws exactly zero; nonmissing positive/negative/explicit-zero draws preserve historical version/three-parameter private keys. Corrected public parameters include the policy discriminator even for colliding custom version strings; historical golden constants are not rewritten. |
| N4: Same path ranges reconcile across batch partitions, generation order, worker counts and seed-bound reusable executors | [Workers](TECHNICAL_REFERENCE.md#process-workers-and-resource-policies) | [monte_carlo_parallel.py](../src/fantasy_football/monte_carlo_parallel.py); [parallel tests](../tests/test_monte_carlo_parallel.py), [MC tests](../tests/test_monte_carlo.py) | Synthetic real numerical workers prove supported path equality; they do not validate launcher-owned process recovery or current hardware throughput. Different seeds cannot share an executor. |
| N5: Atomic checkpoint bytes/prefix/history/configuration validate; resume loses/duplicates no committed paths | [Recovery](TECHNICAL_REFERENCE.md#numerical-execution-workers-and-checkpoints) | [monte_carlo_execution.py](../src/fantasy_football/monte_carlo_execution.py); cancelled/resumed, corrupt/forged-history/duplicate-prefix tests in [execution tests](../tests/test_monte_carlo_execution.py), old-policy rejection in [missing-policy tests](../tests/test_missing_projection_zero.py) | Compatible resumed/uninterrupted/parallel paths agree. Old corrected-policy-incompatible checkpoints reject without rewriting stored bytes. Automatic HTTP restart/resume and successful/abandoned checkpoint cleanup are not implemented; Release Acceptance retains both lifecycle gates. |
| N6: Fully unstarted partial execution uses one first-week draw set and reproduces equivalent V1 paths | [Partial MC subset](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence) | [partial MC tests](../tests/test_partial_monte_carlo.py), [deterministic integration](../tests/test_partial_season.py) | Compare scores, standings, postseason, aggregates, worker/batch/resume and fingerprints. Equivalence requires identical observed versus V1 optimized lineups, no first-week acquisitions changing the roster, and identical model/policies/outcomes. Different legal observed lineups may differ. Completed players retain verified actuals; explicit NFL byes may contribute zero. Unverified in-progress states, missing starter contributions and unresolved permissions reject before sampling. [In-progress fixtures](../tests/test_in_progress_monte_carlo.py) verify sampled finals below observed totals, same-seed replay, delayed-trade ownership and deterministic projection preservation. These tests establish execution behavior without measuring live calibration. Missing nonstarters remain unavailable and cannot be promoted. |

### Precision claims and Progressive Inference Coverage

The governing target remains **95% family confidence and at most 0.5 probability-point half-width** (`C=0.95`, `h=0.005`), subject to representative benchmarking/calibration and minimum/budget controls. All-team absolute baseline targets and paired championship-delta targets are distinct. Editable quick/detailed h=0.03/0.01 presets do not replace that requirement. Path/time caps must disclose exposure, unmet targets and incompleteness. No preset is a convergence guarantee.

Baseline planned looks allocate over `M=T*(T+2)` metrics and `L=1+ceil((n_max-n_min)/d)` looks; Wilson remains an approximation. Progressive candidate-versus-leader contrasts allocate over unordered selected-state pairs and planned looks. **Progressive Inference Coverage:** repeated all-team paired precision/display calls use the one-comparison `comparison_count=T*(T+2)` and two-direction Wilson allocation, with **no planned-look/across-state factor**. The selection-contrast allocation cannot certify that repeated precision/stopping family. [The exact outstanding requirement](VALIDATION.md#precision-claims-and-progressive-inference-coverage) retains family definition, theoretical and seeded known-probability/optional-stopping evidence, equal initial exposure, exact prefixes, finalist safeguards and independent review. No empirical undercoverage incident or replacement method is asserted. Any approved change must version altered interval/stopping/identity compatibility rather than rewrite historical goldens.

### Experimental group-sequential ranking reference

[Adaptive coordinator regressions](../tests/test_experimental_adaptive_ranking.py) cover a Make no move winner through actual Monte Carlo season execution, changed provisional leaders, unequal authorized prefixes, seeded admissions and feasibility influence, failures, budget exhaustion and cooperative interruption. Controlled cases exercise the allocation rules. They do not establish better regret, search coverage, trade acceptance or runtime on real league workloads. Production integration would require comparative fixed/progressive/adaptive evidence at matched work and time budgets, provenance review, and continued independent statistical review under WR-025.

[Monte Carlo bridge regressions](../tests/test_group_sequential_monte_carlo.py) exercise actual deterministic season paths through the existing Monte Carlo executor and independently compare returned requester indicators with batch final placements. Adversarial cases cover incompatible run evidence, duplicate indices, mismatched draws, incomplete outcomes, authorized looks, cancellation, failed work and reservation exhaustion. Replay tests cover dispatch order and shared baseline accounting. This is credential-free integration evidence. It establishes neither adaptive allocation effectiveness nor production readiness, and WR-025 remains open.

The isolated [reference](../src/fantasy_football/group_sequential_reference.py) implements [requester-only group-sequential inference](METHODOLOGY.md#progressive-selection-multiplicity-and-unresolved-validity) under `experimental-group-sequential-sign-cp-v1`. Its family identity binds caller-verified search provenance, frozen state IDs, baseline, starting path index, look grid and confidence split. Callers must attest compatible snapshot, requester, model, seed, state and simulation policies before constructing prefixes. The reference verifies family membership, contiguous indices and matched draw digests. It has no production callers and supplies no production stopping, admissibility, resumption or all-team interval guarantees.

[Oracle tests](../tests/test_group_sequential_reference.py) independently sum binomial probabilities with rational arithmetic, verify decision thresholds and outward probability/lift endpoints, and exercise invalid identities, mismatched draws and unequal exposure. The [synthetic experiment](../benchmarks/benchmark_group_sequential_reference.py) runs with `python benchmarks/benchmark_group_sequential_reference.py` in the installed developer environment. It draws independent joint paths from a known mixture of shared and independent uniforms, uses four authorized looks (16, 32, 64, 128), and caps actual analytical exposure across baseline and candidate states. The harness extends a provisional leader and its strongest observed unbeaten challenger, with seeded admission where the cap permits. It is a test driver, separate from production allocation.

At total error 5%, 100 replications per case and ranking share gave these results:

| Synthetic case | Unique best, 60% / 80% share | Median charged paths when resolved |
| --- | --- | --- |
| Clear winner, 4 states | 100 / 100 | 128 / 128 |
| Rare changes, 4 states | 0 / 0 | — |
| Tied, 4 states | 0 / 0 | — |
| Admission cap, 6 states | 0 / 0 | — |

No false directions, false unique-best declarations, probability misses or lift misses occurred at inspected looks. Zero events in 100 trials gives a one-sided 95% binomial upper bound of approximately 2.95% per case and share. The two shares reuse draws and should not be pooled as independent trials. All 100 clear cases resolved with either share, corresponding to a one-sided lower bound of about 97.05% in that fixture. The buried best state was admitted in 41/100 capped trials and two rivals remained unevaluated. Rare and tied cases had 90 and 84 leader-changing runs per share. These bounded experiments exercise the implementation and do not establish coverage by simulation, select a default confidence split or set a practical league path budget. Exact integer inversion is intended as a reference; production-scale latency and memory remain unmeasured. A future integration needs verified provenance, work accounting, independent statistical acceptance and representative decision-quality evidence. Progressive Inference Coverage remains open.

### Adaptive allocation research closeout

The [statistical reference](https://github.com/tdkelley2001/fantasy_football/pull/175), [Monte Carlo bridge and ledger](https://github.com/tdkelley2001/fantasy_football/pull/176), and [adaptive coordinator](https://github.com/tdkelley2001/fantasy_football/pull/177) remain available for research. The offline workflow comparison and requester-only allocation study used coordinator revision `2a5d5e0` and the [14-team synthetic season fixture](../benchmarks/benchmark_integrated_season.py) with synthetic projections in the canonical ESPN representation. The original local records include `package6c-probe.jsonl`, `package6c-contention.jsonl`, and the separate `package6d-paths.jsonl`, `package6d-wall.jsonl`, and `package6d-reference.jsonl`. These records remain unchanged and provide controlled research evidence on the tested workloads.

- **Workflow comparison with existing reporting.** At 64 simulated paths across 32 states, adaptive took 22.04 seconds and evaluated 19 states. Fixed took 30.46 seconds and progressive 50.44 seconds, each evaluating all 32. The existing workflows also prepared all-team comparisons and lineup explanations, so those timings combine allocation and reporting costs. On the contending fixture, all three methods selected the same plausible trade; the independent reference could not separate it from the adverse trade with the highest point estimate.
- **Controlled requester-only comparison.** Across three matched seeds, adaptive mean estimated regret was 6.04 probability points at 24 paths and 11.46 at 48, compared with 8.33 and 2.92 for fixed and requester-only progressive. Under an eight-second target, adaptive was between fixed and progressive on estimated regret. Adaptive missed the independent reference point leader in two of three runs at both 24 paths and the time limit, and admitted the deliberately buried near-leader in one of three runs with or without feasibility metadata. Feasibility labels redirected paths away from adverse trades in the buried-candidate control without increasing the plausible trade's exposure or demonstrating better decisions or acceptance. The fresh reference used 160 matched draws per state, with only 43 discordances between its top two states and seven states still in its reference-best set. The wide paired uncertainty and three allocation seeds leave comparative superiority and equivalence unresolved.

The research phase is concluded and production adoption is deferred. Reconsideration requires representative league contention workloads, independent references powered for the observed discordance, and better regret or discovery at comparable simulation and wall-time cost. Any claim of better actionable prioritization also needs external feasibility evidence. Independent verification of coverage and stopping behavior remains necessary under [WR-025](BACKLOG.md#progressive-inference-coverage). These conditions define what would justify reconsideration and add no implementation commitments.

### Retained historical benchmarks and integrity

Historical Normal reference provenance is separate from accepting corrected public policy identities. The independent [LegacyNormalReference](../tests/legacy_normal_reference.py) preserves the pre-correction algorithm. Accepted `432a85f` configuration and batch-result golden constants remain literal in [partial Monte Carlo tests](../tests/test_partial_monte_carlo.py); [missing-policy tests](../tests/test_missing_projection_zero.py) independently protect the corrected compatibility boundary; corrected nonmissing draws are compared against the oracle, not new replacement goldens. The [immutable compatibility record](https://github.com/tdkelley2001/fantasy_football/blob/06b408f818d3debd52c6a86793f21dfd697f50f8/docs/MISSING_PROJECTION_ZERO_CORRECTION.md) preserves their origin and transition evidence. [Normal private draw bytes and public policy identity](TECHNICAL_REFERENCE.md#normal-private-draw-bytes-and-public-policy-identity) owns private/public byte identities: all pre-correction Normal checkpoints reject current-policy resume without rewriting bytes, even for all-nonmissing inputs; exact historical replay requires the prior implementation, not a production legacy switch.

The six retained benchmark/reference files record the pre-correction Normal policy on Windows/Python 3.12.10 four-/fourteen-team synthetic fixtures, with repeated 100/500/1000-path sequential/two-worker runs. They remain independent compatibility/reference evidence, **not a current-model replay or runtime guarantee**. Small pools, host noise, overlapping profiler time and sampled RSS limit generalization.

Keep all six files unchanged:

- [Four-team timing](../benchmarks/results/lw23a_baseline_four.json) and [fourteen-team timing](../benchmarks/results/lw23a_baseline_fourteen.json).
- [Four-team reference](../benchmarks/results/lw23a_verify_four_team_reference.json) and [retained comparison](../benchmarks/results/lw23a_verify_four_team_retained.json).
- [Fourteen-team reference](../benchmarks/results/lw23a_verify_fourteen_team_reference.json) and [retained comparison](../benchmarks/results/lw23a_verify_fourteen_team_retained.json).

[Canonical-LF integrity tests](../tests/test_domain_authority.py) hash bytes after **only CRLF-to-LF normalization**, against hashes computed from accepted C13 `14fd6dba46cfe5827c0b3da110bfefa4a683b647` Git blobs. No arbitrary whitespace normalization, JSON parsing/reserialization, reformatting or regenerated artifacts are allowed. LF/CRLF must agree; substantive/other-byte changes must fail. Historical identity preservation is separate from accepting a changed model's outputs. Never update frozen constants merely to make tests pass.

### Execution benchmark and scope

[benchmark_season_execution.py](../benchmarks/benchmark_season_execution.py) runs an isolated simulation process on synthetic 14-team, 1,050-player, 224-rostered, nine-starter/eight-week inputs, including championship byes, a two-week final and consolation. The baseline has projected roster coverage. The active condition stresses simultaneous K/TE/DST absences, joint IR correction, forced drops, future release and path-dependent waiver competition: 42 acquisitions and 94 IR transitions per path. All 8,400 player-weeks are nonmissing, including explicit zeros. This intentionally draw-heavy stress fixture is not an empirical NFL population or typical-manager frequency estimate.

Representative current measurements on Windows 11 build 26300 / Python 3.12.10 x64:

| Condition / paths | Actual workers | Total seconds | Paths/sec | Peak process-tree MiB |
|---|---:|---:|---:|---:|
| Baseline / 200 | 1 | 12.23 | 16.35 | 63.6 |
| Baseline / 200 | 2 | 11.33 | 17.65 | 153.3 |
| Active / 50 | 1 | 41.38 | 1.21 | 137.5 |
| Active / 50 | 2 | 29.06 | 1.72 | 249.2 |

These observations cover input/import preparation, full-universe generation, transactions, lineups, season/postseason progression and aggregation. Baseline preparation/first path were 0.83/0.35 seconds, active 0.88/4.13; steady throughput excluding cold path and aggregation was 18.31/1.36 paths/sec. Sequential generation/digest/transaction times were 6.79/1.53/0.53 seconds for baseline and 2.73/0.51/34.51 for active. Parallel component times are not worker-inclusive measurements and are not reported. Benchmark-only psutil 7.2.2 samples simulation-process plus descendant RSS every 10ms; shared pages count per process. RSS is not exact private memory or an enforced ceiling. Timings vary materially with host load; no universal speed or precision/runtime guarantee follows.

Reproduce from the repository root with `.venv\Scripts\python.exe -m benchmarks.benchmark_season_execution --condition baseline --paths 200 --workers 1`; use `--condition active --paths 50` for transaction stress and `--workers 2` for worker parity. Use the same snapshot, model, seed, policies and path range when comparing. The benchmark reports configuration/full-path digests, cold/steady times and process-tree memory. [Reference-equivalence tests](../tests/test_prepared_execution.py), independent numerical goldens and worker/checkpoint tests protect exact draws, scores, final states, standings and postseason; retained artifacts stay unchanged. Current measurement revision and raw comparison results are in [PR #161](https://github.com/tdkelley2001/fantasy_football/pull/161), for reproducibility.

The aspirational 10,000 complete paths/60-second target (ten-second stretch) is **not achieved**; a 10,000-path run was not justified at measured throughput. Complete-universe outcomes dominate baseline cost; exact full-horizon valuation/state preparation dominate active cost. No shorter horizon, reduced player universe, altered model or permission bypass is authorized to meet a timing goal. Evidence is **Verified by tests** synthetic execution; no live ESPN, real-league, browser, clean-machine or release validation is claimed.

Future performance acceptance requires repeated wall/CPU throughput, peak parent and aggregate-child memory, startup/JIT/serialization, worker scaling, polling/query latency and logical versus physical SQLite/WAL storage on representative pools, rosters, horizons and contested transactions. Profile generation/legality, completion/V(R), simulation and result transfer separately. Any cache/compiled/vectorized optimization must preserve standalone validation, complete snapshot/companion/lineup/lock/cutoff/carry/source-time/path-realization binding and exact reference sequences, states, objectives/ties, paths and worker/batch/resume parity. Existing small-fixture timings cannot select an arbitrary league's resource policy.

#### Package 2 consolidated checkpoint

Accepted as measured performance engineering for the frozen Week 13 CGL scope.
The comparison used pre-Package 2 revision
`402aca04ad20f30d866cf725a6650bc64cf7c9cf` and integrated revision
`481be0c83fa3d52c720906403f5625de02106115` ([PR #280](https://github.com/tdkelley2001/fantasy_football/pull/280)).
Earlier individual profiles and synthetic measurements remain separate evidence.

All eight jobs used an authorized copy of the saved December 2, 2026 pregame
Week 13 snapshot, with 14 teams, 1,064 players and a Weeks 13-18 horizon. For
each workload, the execution order was before, integrated, integrated, before.
Jobs ran sequentially with fresh local Windows processes and separate
disposable retained-result stores. They used the same interpreter, CPU affinity,
power plan, frozen built-in Normal parameters, seed, absolute path indices and
applicable resource limits across revisions. Current machine load could vary.
Preflight reconciled the canonical source, typed request and effective engine
identities and reused existing source, scenario, worker and checkpoint
compatibility evidence. No live ESPN retrieval occurred.

- **Forecast.** One shared-compatible projection-aligned baseline per job with
  1,000 paths at indices 0-999, two spawned workers, ten paths per task and
  one final precision look.
- **Add/drop.** The same previously verified legal standalone move per job,
  with one eligible completed state, one serial worker and 25 matched paths
  at indices 0-24 in each arm. The saved 30-second action-search request
  limit stayed in force. Each job evaluated 50 arm paths.

| Workload and revision | Submit to first path | Steady path window | Engine | Submit to retained | Peak tree RSS | Completed throughput |
|---|---:|---:|---:|---:|---:|---:|
| Forecast, before | 4.72-4.99 s | 36.25-37.75 s | 39.10-41.04 s | 42.77-44.61 s | 807-809 MiB | 24.37-25.58 paths/s |
| Forecast, integrated | 4.61-4.65 s | 33.35-34.85 s | 36.17-37.71 s | 39.87-41.36 s | 809-810 MiB | 26.52-27.65 paths/s |
| Add/drop, before | 3.96-3.97 s | 5.68-5.83 s | 8.38-8.46 s | 12.87-12.91 s | 599-600 MiB | 2.95-2.98 pairs/s |
| Add/drop, integrated | 3.95-4.09 s | 5.65-6.31 s | 8.37-9.51 s | 12.94-14.47 s | 601 MiB | 2.63-2.99 pairs/s |

These ranges are two observed wall-time readings per workload and revision.
The steady window begins with the earliest subsequent path and ends at the
last path finish, including scheduling gaps or worker overlap. Initial path
time is measured separately per forecast worker or search arm. Engine time
includes its setup and aggregation. Submit-to-retained includes local
application handling and terminal polling. The timings include identical
receipt logging and 100 ms memory sampling, with no profiler. The forecast
engine improved **11.9% and 3.6%** in the two orderings. Submit-to-retained
improved **10.6% and 3.3%**. The add/drop engine was slower in one pair and
nearly flat in the other. No latency gain was established for that workload.

All ordered scenario digests, path indices and statuses, team outcomes,
retained acquisition and completed-state evidence, coverage and precision
outputs matched exactly. Run IDs, timestamps and build-specific execution
identity were checked separately. Each forecast finished all 1,000 paths
with zero incomplete paths. Zero of 224 intervals met the target, and the
widest half-width was 5.794 percentage points. Each add/drop finished 25
matched paths per arm with complete coverage for the declared move, unresolved
ranking and unmet precision. Its widest observed playoff/title half-width
was 39.656 percentage points. No stop guard triggered, and the copied snapshot
database bytes were unchanged.

The private receipt directory is the ignored `outputs/package2-checkpoint/`
under the local score-index worktree. `preflight-complete.json` and the
per-workload preflight and run receipts preserve the exact published snapshot
ID, canonical source digest, copied-file digest, frozen request and
configuration bindings. `checkpoint-summary.json` indexes the timings and
parity hashes. Retained outputs, ordered path records and memory samples remain
local. No private source bytes, identity values or result payloads are
committed here.

The comparison establishes scoped parity and an observed forecast gain. The
sample is insufficient for representative p95, unattended operation,
production readiness or formal precision acceptance. Neither the 10,000-path
120-second first milestone nor the 60-second engineering objective was tested
here. WR-008 workload, health and resource evidence, WR-025 inference coverage
and the existing operational and release gates remain open. The separate
[exact season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md#phases-and-promotion-gates)
treats this checkpoint as one completed phase, with remaining performance
targets and workload authorization separately gated.

#### Saved CGL WR-008 measurements

The IR activation occupancy scan experiment in [PR #273](https://github.com/tdkelley2001/fantasy_football/pull/273) was closed without merging. On the frozen Week 13 snapshot, one unprofiled two-worker, 16-path baseline per revision at `402aca0` and the reviewed head produced identical ordered paths and retained analytical results with precision unmet. Engine time was 4.227 and 4.779 seconds, respectively, and submit-to-observed-retention time was 7.588 and 8.470 seconds. Peak process-tree RSS was approximately 1,145 and 1,143 MiB. One fixed-order pair cannot separate process startup, polling and host noise from the change. The isolated scan microbenchmark did not establish end-to-end benefit. Revisit this approach only if a representative workload shows the scan materially limits throughput.

The December 2, 2026 pregame CGL snapshot had 14 teams, 1,064 players,
232 roster entries and 6,384 player-weeks. The fixed-prefix runs covered
Weeks 13–18 on Windows build 26300 and Python 3.12.10. They used the current
automatic baseline model and roster settings, seed 20261030, first path index 0 and one final
precision look per path budget. The target was a 0.5 percentage-point
half-width at 95% simultaneous family confidence. The application ran from
the tree of `d028bcf` with read-only snapshot access and disposable run stores.
No ESPN refresh occurred.

| Complete paths | Numerical children allowed | Engine seconds | Submit to retained result seconds | Peak parent / aggregate child / simultaneous tree RSS, MiB | Intervals meeting target | Widest half-width, percentage points |
|---:|---:|---:|---:|---|---:|---:|
| 1,000 | 1 | 59.99 | 63.04 | 887.3 / 188.3 / 988.6 | 0 / 224 | 5.794 |
| 1,000 | 2 | 32.72 | 35.82 | 888.9 / 375.3 / 1,177.2 | 0 / 224 | 5.794 |
| 5,000 | 2 | 154.39 | 157.77 | 886.5 / 375.5 / 1,181.7 | 91 / 224 | 2.605 |
| 10,000 | 2 | 297.90 | 301.23 | 889.8 / 375.4 / 1,192.8 | 104 / 224 | 1.843 |

Engine time covers numerical execution including startup, the final precision
look and aggregation. Submit-to-result was measured locally through application
HTTP handlers and includes result persistence and polling. RSS was sampled
every 100 ms; the harness parent also held snapshot inspection data. These are
single observations. All requested paths completed, and league-wide precision
remained unmet. The two 1,000-path retained results matched after application
provenance was removed. A separate 128-path comparison against `9b569d9`
matched every path summary and aggregate field after excluding the two
intentionally versioned WR-023 identity fields.

A bounded 12-path serial profile attributed 1.61 of 2.68 profiled season
seconds to weekly transaction handling, including 0.76 seconds of one-time
ownership source preparation. IR reconciliation, acquisition planning and
lineup solves contributed to recurring path work. Use the wall times in the
table for throughput. The path engine accounts for most end-to-end time at 1,000 paths
and above. This supports a targeted follow-up profile of recurring roster
and lineup costs before selecting another optimization.

A separate Week 14 measurement used the [overflow acquisition branch](https://github.com/tdkelley2001/fantasy_football/pull/242)
at `c35c685`. One standalone free-agent add/drop completed with 64 matched
paths in each arm. The search engine took 11.49 seconds, and submit to retained
result took 15.64 seconds. Candidate and evaluation coverage were complete for
the one declared option. The paired precision target was unmet and ranking
remained unresolved.

WR-008 baseline checkpoint comparison against `52ba480` used the same local saved snapshot, Normal parameters, seed, modeled weekly waiver policy, and single-worker application service. Full precision-result digests matched for both comparisons. The 25-path request with one checkpoint took 9.72 seconds before and 10.36 seconds after. The 100-path request with 16 checkpoints took 41.97 seconds before and 28.95 seconds after. These are single Windows wall-time observations excluding browser, queue and result persistence. Memory and 1,000-plus paths were outside this comparison.
On the separate four-worker benchmark branch, the following comparisons
measured the roster changes.

The compact IR trial change was compared against `dc64256` through Simulation
Center with four workers, the same saved snapshot, and a fixed 5,000-path
request. Submit to Open results took 168.46 seconds before and 154.80 seconds
after. Backend running time was 163.91 and 150.20 seconds respectively. Peak
sampled process-tree RSS was about 1.28 GiB in both runs. Both completed all
paths with identical retained analytical results. The timings are single
observations and do not establish throughput across league snapshots.
Separate four-worker service runs produced identical full precision-result
digests, including all 5,000 ordered path summaries. Their wall times are
excluded from the comparison because the two runs shared the host concurrently.

The scoped player-index change used the same fixed 5,000-path request and
four-worker saved-snapshot browser workflow as the compact IR trial. Against
`64cb764`, Submit to Open results took 154.80 seconds before and 141.95
seconds after. Peak sampled process-tree RSS stayed near 1.28 GiB. The retained
analytical result and full precision-result digest matched, including all 5,000
ordered path summaries. These are single observations on the same local host.
The first fixed 10,000-path browser run on the scoped-index version completed
all 10,000 paths in 267.48 seconds from Submit to Open results, with 263.07
seconds in the backend running state and about 1.30 GiB peak process-tree RSS.
It met the submitted 5-percentage-point half-width target. This run establishes
a timing for this snapshot and configuration, without a 10,000-path
before/after comparison.

Required diagnostic work includes aggregate essential-transaction frequencies/counts, roster turnover, unfillable slots and named-player retention/drop probability and weeks held, including whether traded-in players survive or are replaced. Define reproducible representative and analytically interesting path-history sampling, with selection bias, exact coverage/identity, memory/storage/privacy bounds and per-team reconciliation; compact summaries or one selected ledger do not establish that protocol.

An optional pre-run estimate must sample bounded current-engine/snapshot/worker/hardware work, separately measure generation/legality, completion/V(R) and paired simulation, estimate a finite universe where combinatorially possible and sample screen survival where needed. Report runtime ranges, bottlenecks, startup/nonlinear/adaptive uncertainty, ceilings and revised measured progress. If skipped, provide no estimate; do not substitute saved timing histories. Report benchmark/preflight cost and exposure separately. Scope and evidence review are required before adding this functionality.

## Intake and comparison gate

The pinned participation assets and receipt passed byte checks. Windows
Application Control blocked the Parquet extension before row inspection.
Use an approved compatible research environment. No policy exception is
assumed. Synthetic tests in test_nfl_drive_history verify complete versus
truncated games, bad receipt, protected season rejection, side assignment and
duplicate keys. No authentic population or empirical win is established.

For each frozen task retain source and protocol hashes, cutoff, horizon,
scoring signature, exact eligible and excluded keys with reasons, provider
coverage and matched predictions and outcomes. Reject duplicate or inconsistent
settlements. Report mean signed error, MAE and RMSE on identical keys by
position, component, horizon and week, distributional CRPS where defined,
and paired loss differences with week-level uncertainty. Preserve zeroes,
missingness and negative results. Report unmatched coverage separately.
Do not promote from reused development evidence.

### Development possession preparation

Synthetic reference checks only. See TECHNICAL_REFERENCE, Development possession preparation. Scientific, private-host and release gates remain open.

## Empirical validity

The question is whether a method predicts or supports decisions on authentic, representative future cases. A synthetic oracle can prove that code implements an equation or preserves path identity; it cannot prove that an ESPN forecast existed before kickoff, that its error distribution is calibrated, or that a decision proxy improves championships. [Player outcome generation and assumptions](METHODOLOGY.md#player-outcome-generation-and-assumptions), [Monte Carlo simulation and estimators](METHODOLOGY.md#monte-carlo-simulation-and-estimators) and [Statistical inference, precision and uncertainty](METHODOLOGY.md#statistical-inference-precision-and-uncertainty) describe the mathematical experiment. Monte Carlo sampling uncertainty conditional on a model is separate from empirical model/data uncertainty.

### Evidence admissibility before evaluation

The [approved historical ESPN game-time assumption](DATA.md#research-source-trust) permits weekly modeling and backtesting without independently authenticated publication timestamps or additional pregame collection. Disclose the assumption in benchmark artifacts. Authenticated-time claims still require exact capture evidence. Zero/coverage rules, chronological evaluation, leakage controls, calibration, decision validity, reproducibility and independent promotion remain binding.

Start with [D2 source trust](DATA.md#source-trust-coverage-and-research-data). A usable projection/error pair needs a raw forecast and an actual, matching player/season/week and scoring context. Missing and policy-imputed-zero projections are excluded; explicit ESPN zero and signed projections remain observations. An actual zero is an outcome, not proof of nonparticipation. Historical universe completeness and point-in-time player/scoring context remain uncertain even when a pair exists.

For authenticated pregame evidence, [research evidence’s gate](DATA.md#research-source-trust) requires an independently provisioned trusted manifest digest, exact payload bytes and capture strictly before the observation period. The accepted parser reparses those bytes; dataset construction binds every row's player, season/week, projection, position and NFL team, plus identical source metadata and period boundary. An invented player or modified projection cannot inherit authentication from a legitimate source ID. Actuals require a separate source retrieved at or after period end. [Research source and dataset interfaces](TECHNICAL_REFERENCE.md#research-source-and-dataset-interfaces) describes schemas and validation interfaces.

The validator tests structural authentication, not who really provisioned a hash. Hashing one's own untrusted manifest does not establish independent trust. Operational evidence needs an independently controlled registry/review record and retained private bytes. No authenticated live capture program is established by these documentation chapters.

A hand-checkable dataset example (one selected period, unverified historical sources, distinct players) illustrates eligibility rather than calibration:

| Player | Raw projection | Policy imputation | Actual | ProjectionValueKind | Exploratory pair |
|---|---:|---:|---:|---|---|
| 1 | null | null | 4 | missing | no |
| 2 | null | 0 | 3 | model_policy_imputed_zero | no |
| 3 | 0 | null | 0 | espn_explicit_zero | yes |
| 4 | -2 | null | -1 | espn_value | yes |

There are four rows, two raw forecasts, four actuals, two pairs, two missing forecasts (including one disclosed imputation), one explicit forecast zero and zero authenticated pairs. No completion/participation or promotion conclusion follows. Changing player 3's actual to missing removes its pair; substituting a policy zero for either missing raw forecast cannot restore it.

### What the retained evidence supports

The [dated evidence record](VALIDATION.md#evidence-admissibility-before-evaluation) reports 8,760 selected 2024/2025 player-weeks, 7,489 projections, 5,214 actuals and 5,000 structural pairs. The later authorized schema-2 materialization divided the pairs into 2,638 training and 2,362 evaluation rows, with **zero authenticated-pregame pairs**. Availability was **Verified live** in those particular historical retrievals; parser/guard behavior is **Verified by tests**. Pregame timing remains **Unverified**; forecast vintages/revision sequences and horizon labels are **Unsupported** by the investigated source.

The projection-band empirical candidate's exploratory CRPS 2.0294 versus projection-band Normal 2.0544 is not a promotion decision: `recommended_candidate_id` remained null. Retrospective response coherence does not establish forecast vintage. Revisions, changed scoring/position/team wrappers, missingness and selected seasons/weeks may bias the comparison. There is no independently known complete historical denominator. These are retained findings, not new retrieval or recalculation.

### Temporal evaluation and support

The implemented [research interface](VALIDATION.md#temporal-evaluation-and-support) validates dataset identity and uses one explicit chronological boundary `(evaluation_start_season, evaluation_start_week)`: earlier periods train, boundary-or-later periods evaluate. There is no random player-week split. **This is not a sealed final-test process or automated protection against repeated tuning.** The governing promotion program still requires temporal training/validation/sealed-test separation and tuning isolation, with prospective/held-out evidence where feasible.

The shipped `AUTHENTICATED_ONLY` mode includes exact-row-bound pregame pairs. The shipped `INCLUDE_UNVERIFIED_EXPLORATORY` mode permits exploratory comparisons but cannot produce a calibrated-model recommendation. These mode contracts and evidence labels remain unchanged. Package 3 must specify and review an explicit versioned game-time evaluation policy before adding support beyond current research modes. Its permitted comparisons can inform candidate selection and independent promotion review under the disclosed assumption. They provide no automatic promotion or publication-time certification. Missing/insufficient materialized data yields an insufficiency report, not fabricated scores. Configured minimum counts are execution gates, not universal scientific sufficiency thresholds.

Nine default candidates compare empirical and zero-mass Normal residuals across pooled, position, projection-band and joint conditioning, plus joint empirical hybrid partial pooling. Actual zero mass is separate; nonzero residuals translate to the target projection without flooring signed support. Normal research forecasts use deterministic quantile quadrature, not a change to production draws. Empirical/Normal sparse groups use pooled-only fallback. Hybrid empty groups use pooled-only; nonempty sparse groups retain shrunk local evidence and increment `sparse_partially_pooled_rows`, not `fallback_rows`. Audit coverage bands are not automatically model strata, and research pooling is not a missing-forecast production substitute. Mathematical outcome treatment remains in M2 and its current owner.

### Diagnostics and recommendation boundaries

The [metric contract](VALIDATION.md#diagnostics-and-recommendation-boundaries) requires more than an average error or one winning score:

| Question | Implemented report / required interpretation |
|---|---|
| Distributional accuracy | Mean CRPS orders candidates; kernel negative log score uses an explicit bandwidth floor. Ties use negative log score then stable candidate ID. |
| Bias and scale | Forecast-mean error and RMSE; relative-error count/mean only for nonzero projections. No ratio at zero. |
| Zero and signed support | Zero-outcome Brier score; explicit zeros, negative projections and negative outcomes retained. Missing imputation cannot manufacture pairs. |
| Calibration and sharpness | 50/80/90% interval coverage and mean width, lower-10/upper-90% exceedance, ten-bin deterministic mid-PIT. Narrow intervals alone are not good calibration. |
| Adequacy and sensitivity | Training/evaluation counts by evidence, season/week, position and configured band; pooled fallback versus sparse-partially-pooled counts. Dataset coverage also discloses missing/imputed/explicit-zero counts. |

Inspect support, tails, zeros, bias, sparse-group/shrinkage sensitivity, representative scoring contexts and sampling cost alongside baseline/alternative comparisons. Retain reproducible dataset/report identities and configuration. The current report does not supply authentic lead-time vintages, a sealed-test protocol, player-specific/correlation/injury evidence or universal thresholds. Apparent source metadata and additional Monte Carlo paths cannot repair these gaps.

### Independent component-specific promotion

Promotion requires a chronological training/validation/sealed final-test protocol with tuning isolation, representative position/projection/scoring coverage, selection/missingness/revision controls and independently trusted as-of evidence. Compare absolute residuals, safely defined relative/ratio errors and empirical/parametric/hybrid candidates, conditioning on position and projected magnitude including interactions. Ratios at zero are undefined; near-zero ratios can be unstable. Diagnose zeros/near-zero mass, asymmetric downside/upside, tails, bias, lawful signed support, position-specific impossibility/granularity, calibration/coverage/sharpness and sparse fallback/partial-pooling sensitivity. Report sample/effective counts, sampling cost and championship-decision sensitivity against incumbent/alternatives; no universal group threshold, family, proportional error or monotone horizon curve is selected.

Conditional remaining-performance research additionally needs immutable intragame vintages, clock/context-conditioned proper scores and calibration, signed/zero/downside tails, game-script/dependence/injury limitations and temporally isolated decision sensitivity. Final rows cannot reconstruct those vintages or justify projection-minus-actual sampling.

A separately approved conditional bias correction must shrink toward no correction according to effective evidence, season/group instability and held-out results, not a fixed percentage or raw bucket mean. Preserve immutable raw ESPN lineup/waiver/completion/V(R) inputs; apply the versioned correction exactly once in sampled outcomes and distinguish raw/calibrated expectations and provenance. Current decision proxies may intentionally continue using raw projections. Joint dependence needs genuine joint player/game evidence, regularized covariance/factor calibration, efficient simulation and held-out decision benefit. Player-specific volatility/bias needs authentic multi-season role/team/usage/injury histories, minimum effective evidence, hierarchical shrinkage and temporal distribution/decision improvement. Both remain separately gated post-V1 proposals. Horizon effects require real older as-of vintages; an injury/return component must not double-count existing zero/downside risk. No fabricated execution probability, third-party mean fallback or model promotion follows from research scope.

Authenticated-only sample sufficiency can produce a **research recommendation pending independent review**. Exploratory mode can name `exploratory_best_candidate_id`; neither mode installs a production model. Even an authenticated recommendation does not satisfy all promotion obligations automatically.

Keep the [component-specific gate](VALIDATION.md#independent-component-specific-promotion): uncertainty distributions need calibration/zero/support/tail evidence; V(R) needs sampled decision-quality evidence; waiver/mechanics policies need source-rule fidelity; pruning needs coverage/decision evidence; numerical optimization needs exact reference equivalence plus runtime/memory evidence. Compare against the incumbent approved version, accounting for selection bias and runtime regression. No single score promotes all components. Experimental selectors are supported only where implemented; the latest-approved-official-combination design obligation does not mean all selectors or official calibrated families exist today.

[Outcome Calibration and Scientific Promotion](BACKLOG.md#outcome-calibration-and-scientific-promotion) retains independent review, honest temporal evidence and scientific promotion duties. Other live-week, inference, mechanics and release obligations remain with BACKLOG/current domain owners; empirical validation does not substitute for implementation, numerical, decision or release assurance. It does not approve new correlations, injury models, horizon factors or third-party means.

### Verification and retained interfaces

[Dataset/provenance tests](../tests/test_historical_dataset.py) exercise exact-row binding, forged trust and modified values; [research tests](../tests/test_outcome_distribution_research.py) exercise temporal exclusion, insufficiency, perfect-forecast CRPS, signed/zero support and sparse thresholds. [Historical parser tests](../tests/test_historical_projection_audit.py) and [workflow tests](../tests/test_historical_research_workflow.py) check source parsing/materialization, not live semantics. [Focused documentation tests](../tests/test_data_documentation.py) bind the documented schemas/examples and inventory boundaries to those interfaces. None is empirical calibration.

The [developer research procedure](../CONTRIBUTING.md#reproducing-research-evaluations) records in-memory evaluation and separately authorized network materialization/private artifacts. The historical-projection M0 role binds substantive DATA/V3/T2 evidence under [contract 3](DATA.md#m0-consumer-dependency); it does not authenticate historical content or execute network commands. Dated findings and empirical limitations above remain bounded to their recorded sources.

## Decision validity and model promotion

An exact optimizer for V(R) answers its declared projected replacement-aware objective. It does not prove that its selected roster, drop or acquisition maximizes championship probability. The requesting manager's expected championship-probability change is the final hypothetical decision objective; report all-team effects and uncertainty using [Decision evaluation, ranking and limitations](METHODOLOGY.md#decision-evaluation-ranking-and-limitations) and the existing paired estimators, not a second selection score.

| Accepted requirement / current owner | Evidence and its scope | Remaining decision/promotion gate |
|---|---|---|
| Proxy ordering and selected drops/additions; [Transactions review](VALIDATION.md#exactness-and-unresolved-mechanics) | [Allocation/cycle references](#implementation-correctness) certify declared deterministic universes and objectives, subject to the exact-ordering review and incomplete-valuation boundaries. They do not compare championship utility. | [Simulation Performance Evaluation](BACKLOG.md#simulation-performance-evaluation) requires sampled-state V(R) ordering/actions versus higher-fidelity paired full-season decisions, plus predicted replacement access/pool quality versus realized simulator replacements; record assumptions, sensitivity, misranking/decision error and cost. Agree bounded benchmark design before implementation; do not nest season Monte Carlo inside each production waiver/drop. |
| Candidate/state coverage; [search contract](METHODOLOGY.md#decision-evaluation-ranking-and-limitations) | [unified-action tests](../tests/test_unified_actions.py), [screening tests](../tests/test_trade_screening.py), [orchestration tests](../tests/test_search_orchestration.py) check finite grammar, filters, distinct structural paths and exact completed-state reuse. | Optional V(R) screens are proxy selection, not championship evaluation. Disclose lost candidates under configured screens/caps; completeness-preserving reductions must prove the same universe. Candidate coverage, state evaluation coverage, numerical precision and ranking resolution are four separate claims. A leading evaluated candidate is not a defensible best over an uncovered universe. |
| Matched evaluation/refinement/finalists; [progressive inference](METHODOLOGY.md#progressive-selection-multiplicity-and-unresolved-validity) | [trade-search tests](../tests/test_trade_search.py), [scenario tests](../tests/test_scenario_evaluator.py) check common prefixes, equal initial exposure, paired contrasts, all-team effects and unresolved finalists. | Defensible best requires fully covered finite scope and supported ranking inference. Selected-state versus leader contrasts differ from repeated all-team precision; Progressive Inference Coverage remains. Independent final-selection/optional-stopping evidence cannot be replaced by a noisy lead or narrow displayed interval. |
| Robustness, relevance and cost; [research promotion](VALIDATION.md#independent-component-specific-promotion) | Current synthetic deterministic and sampling tests establish implementation, not realistic policy value. [Simulation Performance Evaluation; Outcome Calibration and Scientific Promotion](VALIDATION.md#exactness-and-unresolved-mechanics) retains higher-fidelity evidence. | Compare incumbent/alternatives on representative states, uncertainty/support/scoring contexts, replacement competition, temporal/selection sensitivity, runtime and parent/aggregate-child memory. Improve a materially misranking proxy only after independent method approval; no arbitrary discount, insurance premium or persistence model is implied. |
| Independent component-specific promotion; [research evidence](VALIDATION.md#independent-component-specific-promotion), [outcome owner](VALIDATION.md#independent-component-specific-promotion) | V3 supplies the empirical design/limits, not automatic installation. Exact/reference tests and CRPS rankings answer different questions. | Outcomes need authentic calibration/zero/support/tail evidence; valuation needs decision quality; mechanics/waiver policy needs source-rule fidelity; pruning needs coverage/decision evidence; numerical optimization needs exact reference parity and runtime/memory. Compare against incumbent, record reproducible evidence and independent acceptance. No universal threshold, CRPS-only or synthetic-test-based promotion. |

Legal hypothetical completion/trades/claims are not ESPN execution, counterparty agreement or claim success. No fabricated execution probabilities are allowed. Current equal-week projected V(R), observable essential demand, no speculative turnover and no independent injury process remain model boundaries. Forecast/parameter uncertainty, finite candidate coverage and selection uncertainty remain distinct from Monte Carlo sampling precision. Proposed player-specific, joint-dependence or conditional models remain separately evidence/approval-gated under Outcome Calibration and Scientific Promotion and relevant live-week items; none is approved by passing implementation tests.

Finalist validation must compare recall against broad/full evaluation, retaining the user-selected minimum plus every statistically competitive state. Proposed competitiveness/tolerance/optional maximum controls need explicit scope; a cap dropping contenders leaves ranking unresolved. Keep candidate coverage, paired precision/display and selected-state ranking families distinct under Progressive Inference Coverage. Future manager attentiveness, offer acceptance, waiver propensity, discretionary trades/streaming, extra projection sources, expanded league profiles, autonomous harvesting and advanced dashboards are proposals requiring separate evidence and approval, not V1 prerequisites.

## Late-season publication regression

At fd3b4ba43e9a7578694e06ff86c6050da0173758 the synthetic week-17 adapter
rejected approved consolation periods 15, 16, 17 with "matchup period 15 is
not a canonical postseason period". tests/test_season_lifecycle.py preserves
the failure input and checks publication across weeks 14 through 18 including
final NFL games, the two-week championship, retained identities, malformed
configuration, phase, duration and numbering errors and legacy evidence.
tests/test_snapshot_refresh.py covers offline refresh. This validates the
schema-4 projection only. Confirm source shape, final settlement semantics and
operational publication independently before deployment.

### Season lifecycle review gate

WR-027 snapshot freshness and Release Acceptance remain open. Exercise
test_season_lifecycle and test_snapshot_refresh on schema 4 fixtures through
the two-week final, including earlier completed contests, opening byes,
blocked advancement with usable weekly lineups, and final games without
official settlement. Reject period 19 before pagination and independently at
translation and live scoring. LeagueOverview checks the full three-round
bracket at Week 18, App checks weekly matchup projections during a season
block, and SimulationCenter checks submission gating. Synthetic fixtures
leave authentic provider rollover and host acceptance open.

## Operational validation and release limitations

Operational evidence must identify revision/working tree, environment, workload dimensions, policies, paths/workers, sample method, repeated-run counts, commands/results, exclusions and independent disposition. [CONTRIBUTING](../CONTRIBUTING.md#tier-4-release-verification) owns procedures and [integration selection](../CONTRIBUTING.md#tier-5-explicitly-authorized-integration); [application contracts](TECHNICAL_REFERENCE.md#http-api-dtos-and-evolution) owns runtime/API/storage behavior. This chapter states acceptance and evidence limits, not new developer commands, runtime defaults or integration authorization.

### CGL weekly manager functional acceptance

The saved December 2, 2026 Week 13 pregame snapshot supported the bounded
private-beta workflow. An authentic immediate free-agent add/drop was evaluated
and retained with eight matched paths and reopened from Prior analyses. The
existing shared forecast selected an eligible baseline with all eight paths
complete and zero incomplete paths. Home labeled it as an earlier snapshot
forecast when viewing Week 14 and opened the exact retained run and source
snapshot in Playoff Race, including after reload. My Team, Transactions and
Season Archive carried the same manager perspective. Reload restored the latest
workspace snapshot. The saved Week 14 lineup check separately verified legal
pregame starter changes.

This evidence establishes functional integration. Both runs missed their precision
targets. Current-snapshot capacity and forecast compatibility, representative
performance, and formal release acceptance retain their separate gates.

### Background baseline Windows probe

The December 9, 2026 local CGL Week 14 acceptance run evaluated the saved
observed lineup. It completed 1,000 of 1,000 paths with zero incomplete paths,
in 43.55 seconds from start to completion. The run reached its path cap. Of
224 reported intervals, 204 met the five-percentage-point half-width target
at the configured 95% simultaneous family confidence. The widest half-width
was 5.76 percentage points, and league-wide precision was unmet. The
pregame observed-lineup run is retained analytical evidence. The existing
shared-forecast eligibility rule excludes it. The unplayed snapshot and
original run records were copied to ignored local evidence storage. The
capture establishes the saved pregame context, with active-game transition
and fantasy settlement evidence still outstanding.

A disposable Windows HTTP server used a copied saved CGL snapshot, with ESPN
refresh disabled, to compare fixed 25-path baselines under one- and two-worker
policies. Retained results matched exactly apart from application-execution
provenance. A 200-path automatic request reached cancellation in 1.89 seconds
after the request, with its children exited and no retained result. A separate
40-path manual run exercised bounded shutdown. Teardown reported pending
while children and the lease were still live. The process tree exited in
3.00 seconds and restart preserved the completed result and both cancellation
records. Both SQLite stores passed integrity checks.

| Observed phase | Server peak RSS | Child-tree peak RSS | Simultaneous tree peak RSS | Health / progress p95 |
|---|---:|---:|---:|---:|
| One-worker parity run | 466.2 MiB | 7.8 MiB | 473.9 MiB | 215.82 / 266.08 ms (25 each) |
| Two-worker session, including cancellation and shutdown trials | 544.8 MiB | 318.4 MiB | 762.7 MiB | 166.16 / 31.75 ms during the parity run (64 each) |

Peaks are sampled RSS maxima and may occur at different times. Health and
progress use nearest-rank p95 from local HTTP round trips. The one-host,
single-run result did not meet the health target under either policy. It
establishes process behavior and numerical parity for this probe only.
The responsiveness and broader release gates remain open.

#### Responsiveness follow-up

On the same copied snapshot, separate fixed 40-path runs sampled idle and
loaded requests. Idle health p95 was 2.13 ms or less and retained-run progress
p95 was 3.32 ms or less (40 samples per phase). The instrumented loaded runs
measured health/progress p95 at 243.05/230.93 ms with serial execution (29
samples each) and 176.45/30.37 ms with two workers (94 each).

Slow serial requests coincided with in-process path execution. Slow parallel
health requests clustered around parent-side run preparation and finalization,
including snapshot reload, observed-week work, executor startup, and path
aggregation. The trace showed no health samples above 90 ms between the last
child spawn and the start of aggregation. A trial removing the health
handler's threadpool hop still measured loaded health p95 at 183.43 ms serial
and 178.21 ms parallel, so the trial was removed. The 100 ms gate remains open.
These are disposable one-host measurements and do not establish a release
guarantee.

More granular Windows traces on the same 40-path workload measured loaded
health/progress p95 of 204.49/200.39 ms in serial (28 requests each) and
167.64/30.03 ms with two workers (96 each). A two-worker repeat with
configuration fingerprint timing measured 183.03/42.07 ms (96 each).
Retained-run idle p95 stayed at or below 2.26/3.58 ms (40 each).

Across the two new parallel traces, seven of the 15 health samples at or
above 90 ms intersected the pre-spawn configuration/identity checks. In the
fingerprint trace, four configuration digest calculations consumed 1.15 s
wall time and about 1.14 s of parent thread CPU before the first spawn.
Three more digest calculations consumed about 0.76 s during aggregation
and immediately afterward. Three of the seven slow health samples in that
trace overlapped those final calculations. Worker startup took 1.46 s wall
time with about 0.03 s of initiating-thread CPU across both spawn calls.
Neither new trace recorded a health sample at or above 90 ms during spawn
or the child-only computation phase. Snapshot execution reload spent about
0.89 s, and preparation consumed about 1.33 s of thread CPU, split between
automatic roster policy construction and current-week evidence composition.
Those preparation stages also produced individual outliers. The dominant
repeated source in these samples was configuration hashing around dispatch
and aggregation. The evidence supports evaluating reuse within a single
execution with identical inputs and hashes. The responsiveness gate remains
open, including the separate serial in-process contention.

The execution-scoped fingerprint experiment was measured with the same
fixed 40-path Windows probe. CPU is total server-parent process CPU. Wall
time runs from submission to observed terminal status. Latencies use
nearest-rank p95 from the indicated number of paired requests.

| Workers and variant | Parent CPU (s) | Wall (s) | Health p95 (ms) | Progress p95 (ms) | Samples per endpoint |
| --- | ---: | ---: | ---: | ---: | ---: |
| Serial before | 8.55 | 8.50 | 209.58 | 273.13 | 30 |
| Serial after | 8.09 | 8.01 | 174.30 | 255.34 | 26 |
| Serial after repeat | 8.08 | 8.00 | 217.18 | 212.22 | 26 |
| Two workers before | 6.00 | 9.65 | 177.28 | 42.87 | 96 |
| Two workers after | 4.56 | 7.98 | 44.98 | 31.85 | 87 |
| Two workers after repeat | 4.66 | 8.56 | 48.23 | 60.03 | 96 |

The complete precision results, including ordered paths, precision
checkpoints, simulation configuration digest and engine run digest, compared
exactly across variants and worker counts. The HTTP result compared exactly
after omitting the application execution identity envelope. The two-worker
measurements fall below 100 ms for both endpoints on this workload. Serial
fallback still exceeds the gate, with slow requests concentrated during
in-process path computation. These measurements cover one saved snapshot and
one Windows host.

A follow-up serial-only trial added a diagnostic 1 ms scheduler yield after
each completed path on the same Windows workload. The control measured health
and progress p95 at 196/291 ms (28 samples per endpoint), 8.69 s of parent CPU
and 8.51 s from submission to observed terminal status. The trial measured
214/216 ms (30 samples), 8.28 s of parent CPU and 8.14 s to observed completion.
All 40 paths, the complete precision result and both engine digests matched.
A yield at the existing path boundary left both endpoints above 100 ms and
did not reduce health p95. The diagnostic was not adopted. The serial fallback
still runs CPU-heavy paths in the HTTP process. The active gate continues to
cover that fallback.

#### Serial process isolation

The remaining blocker is CPU contention between in-process path computation
and HTTP handling. The smallest process-isolation candidate is to reuse the
existing spawn executor for one numerical child when a background baseline
has a budget of one. The child would run the same ordered paths sequentially.
The parent would retain admission, evidence preparation, progress, path
reconciliation, precision decisions, checkpoint contracts and durable result
publication. The child would have no run-store lease or publication authority.

One child must consume the existing one-worker allowance and count against
the same global budget. Preserve the current in-process fallback where a
child cannot be admitted and keep that case visible against the latency gate.
Reuse the automatic run's cooperative cancellation signal, bounded dispatch
and child-exit barrier. Manual-run shutdown must retain its existing
semantics, and the parent must keep the lease until the child exits. Startup
and child failures must follow the existing truthful run-state and recovery
contracts, including preservation of previously retained results. No implicit
retry or checkpoint resume is part of this proposal.

The bounded implementation reuses that executor. The 40-path Windows probe
measured the following, with identical full precision results, ordered paths
and engine fingerprints across all three modes.

| Execution | Parent CPU (s) | Wall (s) | Health p95 (ms) | Progress p95 (ms) | Samples per endpoint |
| --- | ---: | ---: | ---: | ---: | ---: |
| In-process reference | 8.27 | 8.12 | 217.01 | 324.89 | 28 |
| One child | 4.59 | 8.64 | 44.87 | 31.36 | 99 |
| Two children | 4.56 | 8.08 | 45.82 | 31.24 | 90 |

A separate 25-path reference/one-child parity and lifecycle probe observed
496/606 MiB sampled peak aggregate RSS. Automatic cancellation became
terminal in 1.67 s with the child already exited. Manual shutdown took 2.84 s,
reported pending while the child was alive and retained the lease until
quiescence. Restart preserved the completed result, exposed no cancelled
result and passed both SQLite integrity checks. Startup-only phase samples
still included health and progress p95 above 100 ms during parent preparation.
An explicit budget with no child allowance retains the in-process behavior
and its documented latency limitation.

One bounded follow-up on the same 40-path, one-child workload measured
51.33/33.07 ms loaded health/progress p95 (104 requests per endpoint). The
startup health outlier was 114.02 ms during parent-side preparation of
automatic roster evidence. The 1.48 s of parent-thread preparation included
0.66 s preparing automatic roster evidence and 0.81 s binding current-week
sources, where the parent re-serializes and hashes the captured payloads.
Worker spawn took 0.68 s wall time and 0.03 s of parent-thread CPU. Another
health sample reached 112.09 ms during result finalization. These measurements
support focusing on repeated source serialization rather than worker
admission or spawn tuning.

Keeping verified source bytes through one execution could eliminate repeated
encoding if the consumers still bind those exact bytes and their parsed
payloads to the canonical source digests. The current consumer contract
verifies parsed payload content and accepts mutable containers. Reusing
earlier bytes without that binding would weaken verification. This follow-up
made no execution change. Exact worker parity and the representative
full-run p95 checks pass on this fixture, as do the recorded lifecycle
checks. Startup responsiveness and the unisolated no-child-budget case
remain open. The evidence is ready for integration review while release
acceptance remains pending.

### Operational evidence map

| Area / accepted requirement | Current authority and implementation/test evidence | Established scope / outstanding acceptance |
|---|---|---|
| O1: Representative throughput, latency, memory and resource disclosure | [Simulation Performance Evaluation](BACKLOG.md#simulation-performance-evaluation), [numerical standards](../CONTRIBUTING.md#numerical-verification-standards); [benchmark harness](../benchmarks/benchmark_app_backend.py), [backend fixtures](../tests/test_backend_validation.py), [historical MC measurements](VALIDATION.md#retained-historical-benchmarks-and-integrity) | Repeated small/full-pool/roster/horizon/contested-transaction evidence must distinguish startup/serialization/phase costs, wall/CPU throughput, parent **and aggregate-child** peak memory, worker scaling, logical versus physical SQLite/WAL and polling/query latency. Sampling can miss peaks/double-count pages; budgets/queue bounds are not enforced RSS/CPU ceilings or constant-memory proofs. Old or one-path live timings are not universal predictions. |
| O2: Responsive health/progress, bounded admission and truthful cancellation | [Release Acceptance quantitative obligations](VALIDATION.md#release-acceptance-remains-pending), [admission](TECHNICAL_REFERENCE.md#application-admission-and-resource-policies); [background.py](../src/fantasy_football/app/background.py), [background tests](../tests/test_background_runs.py), [backend tests](../tests/test_backend_validation.py) | **Health/progress p95 below 100 ms on the identified representative fixture**; **one active/at most eight pending jobs** under current admission policy; explicit queue rejection. No successful terminal overwrite after accepted cancellation. Acknowledgment is not cessation: exact calls/upstream I/O may continue to safe boundaries with measured overrun and leases retained until quiescence. Current policy values are defaults, not league constants or proof of measured acceptance. |
| O3: API/storage integrity, refresh compensation and immutable publication | [Application refresh](TECHNICAL_REFERENCE.md#commit-and-cancellation-boundaries), [D4 storage](DATA.md#immutable-storage); [refresh.py](../src/fantasy_football/app/refresh.py), [snapshot_store.py](../src/fantasy_football/snapshot_store.py); [refresh tests](../tests/test_snapshot_refresh.py), [storage tests](../tests/test_snapshot_store.py), [service tests](../tests/test_app_service.py) | Validate schema/units/identity/lease/terminal-commit races and persisted results. Pre-commit failure rolls back that attempt; post-commit verification failure preserves/reports immutable publication ID. Executor-submission compensation and truthful later inspection failures remain required where current gaps exist. Synthetic fixtures cannot establish live ESPN semantics or actual configured rule application. |
| O4: Temporary cleanup versus accepted retained history | [C13 ownership and lifecycle](TECHNICAL_REFERENCE.md#ownership-and-lifetime); [orchestration](../src/fantasy_football/search_orchestration.py), [orchestration tests](../tests/test_search_orchestration.py), [C13 guards](../tests/test_application_documentation.py) | **Zero transient coordinator references after terminal cleanup**, no unexplained monotonic parent/child/process/reference growth in repeated fixtures. Search Scratch Cleanup was accepted in [PR #158](https://github.com/tdkelley2001/fantasy_football/pull/158). Synthetic evaluation/progress/export fault injection verifies immediate database/sidecar cleanup and original exception propagation, preserving successful caller ownership. A filesystem close failure adds a note to the original exception; it is not a cleanup success. Broader fault/operational acceptance remains required; garbage collection is not acceptance. Durable bounded history is not scratch, and expiry/count-purge/checkpoint cleanup evidence remains Release Acceptance. |
| O5: Bounded shutdown, authenticated recovery and durable restart | [Process owner](TECHNICAL_REFERENCE.md#restart-leases-and-bounded-shutdown), [operations](USER_GUIDE.md#safe-shutdown-and-recovery); [local-runtime.ps1](../scripts/local-runtime.ps1), [backend/process definitions](../tests/test_backend_validation.py), [release selectors](../tests/test_release_verification.py) | **No orphan analytical child after shutdown**, SQLite integrity and durable completed results after restart. Injected liveness/lease tests and numerical spawn workers do not prove real Windows listener-loss recovery. Separately authorized disposable process evidence must verify PID/creation/executable/command/descendant authority, bounded waiting, leases and interrupted classification. No guessed PIDs, private stores, unsafe metadata deletion or automatic HTTP-job resume. P0 recovery disposition remains open under Release Acceptance. |
| O6: Real-league/manual-rule/configuration provenance | [Rules](DATA.md#rules-and-manual-authority), [configuration](USER_GUIDE.md#configure-your-espn-league); [adapter tests](../tests/test_espn_adapter.py), [config tests](../tests/test_config.py), [refresh tests](../tests/test_snapshot_refresh.py) | Supported retained real-league evidence is bounded to its revision/context, not a current run. Independent authorized refresh/selection must substantiate league/season, manual YAML expected/raw value, digest/approval/source, safe period and unresolved capabilities. Profile availability alone is not rule application; fixtures are not live proof. Manual-rule-loading follow-up and Node Toolchain Compatibility clean-toolchain/configuration disposition remain required. |
| O7: Local privacy/security and frontend boundary | [Local boundary](TECHNICAL_REFERENCE.md#local-request-and-static-file-boundary), [Interface](INTERFACE.md); [backend security cases](../tests/test_backend_validation.py), [repository security](../tests/test_repository_security.py), [frontend component tests](../frontend/src/App.test.tsx) | Loopback/Host/Origin/static confinement, strict DTOs, sanitized errors and no credentials/private league rows/databases/sidecars/reports in Git. Synthetic HTTP/DOM tests do not prove actual-browser keyboard/focus behavior, dependency audit, fresh install or remote-host security. Local trusted-machine operation is the supported boundary; public/multi-user hosting is unsupported. |

### Exact operational and retention obligations

The quantitative criteria above remain acceptance requirements, not measured operational guarantees. Retain explicit queue rejection, atomic cancellation/terminal semantics, zero transient coordinator references, no orphan analytical child, restart integrity/durability and no unexplained monotonic parent/child/process/reference growth. Report sample counts, percentile method and workload when testing p95; a fixture assertion or historical percentile alone is not current acceptance.

C13's accepted separation preserves ephemeral execution scratch, independently bounded application history, numerical recovery checkpoints, immutable snapshots and user-owned exports. No unbounded stale archive, abandoned scratch accumulation, silent new-search/cross-refresh reuse or deletion of user exports is authorized. Current history expiry is submission-time plus policy. Expired run lookup reports unavailable without deleting rows, and existing finalization purge handles cleanup, not a continuous sweeper; logical byte limits do not guarantee physical SQLite/WAL reclamation. Release Acceptance requires dedicated terminal-expiry/count-purge regression coverage and numerical-checkpoint cleanup/abandoned expiry evidence. Successful numerical checkpoint cleanup and abandoned-checkpoint expiration are **not implemented** by temporary-write-file cleanup: ownership/root, finalization, expiry and recoverability rules need separate approval. No C13 authority conflict remains. Release Acceptance retains operational evidence and the remaining cleanup obligations.

### July launch candidate evidence

The [May 31 freeze and June milestones](MASTER_PLAN.md#delivery-sequence-and-release)
require draft/preseason and single-manager validation. Pin a candidate and
complete two full live draft-board rehearsals, including a recovery exercise;
automated mock simulations are not required. Verify pick correction/replay,
roster handoff, applicable authenticated direct API isolation, private retained
links, rollback and draft/forecast contention. Record scientific and operational
dispositions for the considered provider modes. Verify security and privacy for
the actual approved single-manager access scope. Any broader access requires
the separately scoped multi-manager exercise, cross-manager/direct API privacy
checks and contention acceptance before additional invitations. Record the
explicit WR-030 applicability and release disposition; do not leave an applicable
P1 finding unresolved. The release gates below remain binding; scope selection
is not a release approval or a relaxation of the numerical, scientific, privacy
or lifecycle gates.

### Release acceptance remains pending

The following release checklist is authoritative and individually reviewable. [Release Acceptance](BACKLOG.md#release-acceptance) tracks its outstanding disposition. Each obligation needs an inspectable decision/evidence record: exact revision, working-tree state, environment, commands/results, exclusions and reviewer disposition. An unavailable check remains open; a dated pass is not a current pass.

| Required gate | Evidence / current limitation |
|---|---|
| Automated release verification | Complete credential-free Python except the disjoint process tier, compilation, Ruff E9/F63/F7/F82, pip check, complete frontend tests/typecheck/build, networked production npm audit at high threshold, working-tree and committed whitespace. Record failures/date; no audit-fix or policy relaxation. Procedures stay in [CONTRIBUTING](../CONTRIBUTING.md#tier-4-release-verification). |
| Clean supported Windows locked installation/build/import/start | Record Python/Node/npm and dependency/build/import evidence; Use the accepted Node Toolchain Compatibility policy and resolve or explicitly justify relevant Contributor Verification and CI blockers. Clean-machine evidence requires a fresh supported setup. |
| Authenticated local identity/static boundary | Launcher metadata, process/command/listener/health agreement and frontend/dist assets; loopback/Host/Origin/static confinement and no private data exposure. Synthetic transport checks alone are insufficient. |
| Refresh and snapshot evidence | Authorized sanitized publication/selection, immutable IDs/bytes/checksums, manual-rule profile/provenance and explicit unsupported capabilities. Live execution needs separate authorization. |
| Ordinary analytical workflow | Baseline, finite action search, manual scenario, retained history and restart smoke on an identified supported snapshot; paired results and honest incompleteness/warnings. No public exposure of unsupported engine-only partial input. |
| Shutdown, restart and recovery | Separately authorized disposable Windows process tier plus ordinary-workflow evidence: leases, bounded cooperative waiting, authenticated listener-loss recovery, completed-data preservation and interrupted jobs. Default/process tiers are disjoint; process tests run once when selected. |
| Findings and limitations | **No P0 or P1 finding remains open.** Explicitly reconcile the historical P0 shutdown/recovery and manual-rule configuration follow-ups with current evidence and reviewer disposition. Provisional models, unsupported league/live evidence and trust/recovery limitations remain disclosed; an old “none known” or conditional GO is not clearance. |
| Repository privacy | Reviewed revision contains no credentials/cookies/private league data, reports, databases/sidecars or sensitive generated artifacts; meaningful security/documentation checks. |
| Independent release decision | Agreed independent reviewer explicitly accepts/rejects the release and follow-up corrections with unresolved conditions recorded. Automation, historical M8.4 conditional GO, documentation acceptance or a merged PR cannot declare V1 released. |

Release Acceptance also retains the full all-manager output obligations (championship/runner-up, qualification, bye/seed, title/consolation-round advancement, exact placement distributions with uncertainty, projected final W/L/T/PF/rank), actual requested/completed/incomplete/invalid and evaluation coverage, and complete run provenance: league/season, snapshot/collection time, first week, component/model/official policy/configuration, seed/path definition, performance/precision, source completeness and code/build version. Current compact outputs and explicit-or-unknown outer build metadata do not prove every artifact meets them. Preserve unknown disclosure, historical bytes/identities and no complete-only renormalization; do not retrofit invented revisions. These are outstanding requirements, not claims that the current output subset implements them.

The complete P0/P1 review gate and Release Acceptance disposition remain open; this map does not demand every proposed enhancement before release or silently waive a currently outstanding finding. Live ESPN, private-store, browser, real-process and clean-machine evidence require [separately scoped authorization](../CONTRIBUTING.md#tier-5-explicitly-authorized-integration). Numerical worker fixtures and credential-free tests are distinct from those integration tiers and from independent scientific/release acceptance.

Current-week source reconciliation has a bounded real-league observation: the 20 November 2026 capture contained one completed NFL game and twelve scheduled games. Current-period scoring rosters, player-pool lock flags, exact-decimal starter actual totals and prior standings reconciled. A single application baseline path completed for all fourteen teams after individually correlating protected/unprotected raw flags with the maintainer's ESPN UI observations. This establishes retrieval and scoring execution for the completed and scheduled games in that capture. Active-game execution is verified by synthetic tests. Monte Carlo precision, empirical calibration, actual-browser certification and release readiness require their own evidence. Synthetic adversaries remain in [source translation tests](../tests/test_current_week.py) and [fixed-score Monte Carlo tests](../tests/test_partial_monte_carlo.py).

### Offline settlement classification R1

The focused [settlement tests](../tests/test_settlement.py) cover identical
input, duplicate and out-of-order observations, missing roles, contradictory
winners or standings, eligible in-week and rollover candidates, and unchanged
previous publication state. The optional local `FANTASYOS_R1_REPLAY` input
points to the private Week 14 captures. It verifies early unresolved states,
later reconciled rollover without a publication candidate, and byte integrity.
The positive new-week candidate is synthetic. No live ingestion, scheduling,
durable recovery, forecast admission or release acceptance follows from R1.
See [readiness and replay details](AUTOMATED_REFRESH_READINESS.md#r1-offline-implementation-and-evidence).

### Offline settlement lifecycle R2

[Disposable store tests](../tests/test_settlement_lifecycle.py) exercise
restart around classification, unresolved and reconciled evidence, staged
eligibility, failure after snapshot inserts before commit, lost acknowledgement
after commit, exact readback, simultaneous submissions, changed head, wrong
candidate, duplicate and out-of-order observations, coherent changes and
score revisions. The optional private Week 14 replay persists all three
authentic dispositions through restarts. Publication and fault cases use
synthetic candidates. These checks establish offline transaction behavior,
with no unattended or postseason release acceptance.
[Design and limits](AUTOMATED_REFRESH_READINESS.md#r2-durable-offline-publication-and-recovery)

### Supervised settlement service replay R3

[Service replay tests](../tests/test_settlement_replay.py) exercise explicit
clock eligibility, bounded waiting, scoped receipt lookup, failure status and
cutoff, plus the authentic Week 14 capture sequence without publication.
Synthetic tests use fresh Python processes with deliberate exit before
processing, after atomic publication before acknowledgement and during
reconciliation. Other fault injections run in process. They validate
receipt recovery, duplicate suppression, verified snapshot integrity and
legitimate later updates. This is an offline application service seam.
Production startup, scheduled tasks, live ingestion and analytics are outside
the demonstrated scope. [Readiness](AUTOMATED_REFRESH_READINESS.md#r3-supervised-desktop-service-replay)

### Settlement startup and monitoring

[Application integration tests](../tests/test_settlement_monitoring.py) use
the real FastAPI lifespan, default background and refresh coordinator wiring,
disposable stores and injected clocks. They cover default-off settings,
unfinished observations, candidate withholding, scope isolation, committed
receipt recovery, repeated startup, clean lease shutdown and no analytical
or live source requests. Authenticated scheduled capture results, unattended
refresh and postseason publication remain separate acceptance gates.

### Verified publication change detection R4A

[Offline change detection tests](../tests/test_source_changes.py) use
disposable verified snapshot stores and synthetic adjacent publication
receipts. They cover unchanged and repeated comparisons, ownership gains,
losses and transfers, grouped facts, waiver/availability, IR and lineup
changes, zero and missing projections, corroborated scoring revisions,
weekly rollover, unsupported source fields and rejected scope/order.
Authentic Week 14 observations exercise the refusal boundary for the absent
verified publication pair. Synthetic results establish code behavior only.
See the [R4A contract](AUTOMATED_REFRESH_READINESS.md#r4a-verified-source-change-comparison).

### Authentic publication and attribution assessment R4B

There was no eligible authentic publication pair in the inspected evidence.
The accepted Week 13 source passed raw digest and snapshot-side roster and
projection checks. Week 14 replay still withheld change detection without a
committed receipt. [Synthetic attribution guards](../tests/test_source_change_attribution.py)
verify observed ownership when unverified transaction rows are pending,
marked processed, repeated, partial, conflicting or later revised. No
positive transaction attribution is claimed. [Inventory and limits](AUTOMATED_REFRESH_READINESS.md#r4b-authentic-publication-and-attribution-assessment)

### Verified NFL game-state detection R4C

[Game-state tests](../tests/test_source_game_states.py) verify source-bound
synthetic publications for started, complete, simultaneous, postponed,
repeated and revised statuses, along with missing or contradictory evidence.
R4A still owns publication ordering and scope. Authentic Week 14 captures
contain 15 verified scoreboard finals in each window and no observed NFL
status transition or eligible authentic publication pair. No player lock,
actual-score, forecast or operational execution authority follows.
[Readiness and evidence](AUTOMATED_REFRESH_READINESS.md#r4c-verified-nfl-game-state-detection)

### Standalone add/drop compatibility R5A

[Disposable store tests](../tests/test_add_drop_compatibility.py) verify the
standalone move, exact retained identities, indirect manager dependencies,
precision and coverage, rules and scope limits, earlier result freshness
and the prohibition on cross-snapshot reuse. Retained envelopes and verified
publication pairs in the positive fixtures are synthetic. No simulations
are executed for these checks. The existing Week 13 evidence remains
source context, with no eligible authentic R5A publication comparison.
See [R5A scope](AUTOMATED_REFRESH_READINESS.md#r5a-explicit-standalone-adddrop-compatibility).

### Explicit timed-trade compatibility R5B

[Offline tests](../tests/test_timed_trade_compatibility.py) exercise the
existing timed-trade source and roster validators, participant and leg
changes, timing, league-wide counterexamples, custody, scoring and deadline
gates, revisions, empty events, and exact retained identity. Synthetic
retained manual results verify matched coverage independently of the
unavailable achieved-precision disposition. No simulation paths run in
these tests. [R5B scope](AUTOMATED_REFRESH_READINESS.md#r5b-compatibility-for-one-explicitly-timed-trade).

### Retained transaction freshness R5C

[Disposable-store checks](../tests/test_retained_transaction_freshness.py)
verify exact retained source and identity, earlier evidence and unavailable
latest evidence without analytical execution. [Timed-trade checks](../tests/test_timed_trade_compatibility.py)
verify that available coverage does not establish achieved precision.

### Advisory baseline admission R6A

[Disposable-store checks](../tests/test_baseline_admission_assessment.py)
verify exact source and request binding, matching active or queued work,
synthetic retained precision and coverage, resource deferral and
interrupted recovery. The tests reject execution at the service boundary.
A disposition is advisory and reserves no resources or execution authority.
See [R6A readiness](AUTOMATED_REFRESH_READINESS.md#r6a-advisory-baseline-admission).

### Shared forecast compatibility R5D

[Focused synthetic checks](../tests/test_shared_forecast_compatibility.py)
exercise exact current identity with unmet precision, earlier provenance,
material changes, missing and stale lineage, unsupported scoring and postseason
states, and rejection of mismatched precision identity. Checks use stored
synthetic results and no simulation paths. Authentic positive replay, wider
analytical compatibility, execution integration and production acceptance
remain separately gated.

### Durable baseline maintenance intent R6B

[Offline disposable-store checks](../tests/test_baseline_maintenance_intent.py)
cover explicit enablement, concurrent duplicate observations, equivalent
receipt aliases, exact request preservation, restart, observed manual and
retained runs, disablement, withdrawal, verified supersession, corrupted
evidence and SQLite insert/update rollback. Synthetic retained results are
reopened without executing paths. R6B acceptance is confined to intent
bookkeeping. Authentic publication replay, unattended operation and execution
admission remain separately gated.

### Supervised refresh-to-forecast integration R6C–R6F

Disposable SQLite fixtures and a stub analytical worker verify observation
classification, publication, duplicate intent consolidation, supersession,
deference to manual work, authorization withdrawal, exact retained delivery,
cancellation, rollback on failed run insertion and interruption after
durable admission before dispatch. Tests preserve exact snapshot and run
provenance and retain an unmet precision target. These checks establish the
supervised integration contract accepted in
[PR #304](https://github.com/tdkelley2001/fantasy_football/pull/304).
Application HTTP coverage reads the shared forecast and exact retained result,
checks that both preserve the stub run and original source, and rejects
substitution into the predecessor snapshot. Authentic positive publication
replay, a real admitted forecast and its retained delivery, production
scheduling and unattended recovery remain separate acceptance gates. Use the
[supervised rehearsal](AUTOMATED_REFRESH_READINESS.md#authentic-supervised-publication-and-forecast-delivery-rehearsal)
to gather each required evidence class separately.

### Supervised local recovery verification

Disposable snapshot and run stores with a synthetic publication and stub
forecast exercise paired backup, fresh-directory restore and exact source,
result and attempt reopening. Negative cases reject a live lease, unrelated
store pairing, modified backup and existing restore target. These are
local storage and application-contract checks. Observe pinned setup,
owned startup and shutdown, isolated restart, rollback and resource
behavior on the intended maintainer host before accepting February
supervised operation. Authentic publication and real forecast delivery
retain the separate supervised rehearsal gate.

### Weekly matchup probability evidence checkpoint

The proposed fixed-lineup pregame intake is verified against saved-shape
publication fixtures. It admits a supported regular-season pair and
withholds wrong period or pairing, unsupported tie handling, partial
scoring, a passed cutoff and conflicting lineup identity. It generates
no paths and emits no probabilities. Hand-checked supplied-score
fixtures exercise signed outcomes, wins in both directions, exact ties,
deterministic reopening, and missing and duplicate realized score
rejection through the established weekly engine. A supplied scenario
does not certify draw provenance, path indexing or a complete batch.
Still require exact ordered generated-path replay, exact-source result
retention, accepted joint event precision and held-out empirical matchup
evidence.
The current fixture checks do not support any empirical accuracy claim.

Track A reporting checks preserve frozen score calculations and selection
criteria while adding position-level metrics, paired week-level CRPS,
population exclusions, and monotonic elapsed time. Optional externally
reviewed game membership supports descriptive leave-one-game-out
sensitivity; incomplete grouping and two-week uncertainty remain
inconclusive. See the [2026 evidence disposition and prospective gates](PROJECTION_ENGINE_PLAN.md#calibration-reporting-and-2026-evidence-disposition).
No empirical execution or promotion follows from fixture verification.

The game-time ESPN evaluator has synthetic checks for exact Normal metrics
on signed and explicit-zero projections, separation of training and
validation/final periods, pinned artifact identity, failure on insufficient
paired rows, and reuse of the approved research candidate helpers. No
historical artifact was evaluated at this checkpoint. The restricted 2025
repeat readout is not untouched promotion evidence.

### Private retained weekly result acceptance evidence

Synthetic fixtures exercise absolute-index replay and suffix equivalence,
home/away/tie accounting, rejection of partial or incompatible path
records, exact coordinator reopening and restart, expiry, supersession,
private store isolation, cancellation without a result and time-budget
rejection. Raw proposal bounds are checked for exact exposure and extreme
counts. The serial fixed-budget checks do not establish formal statistical
promotion, supported worker-count invariance beyond serial, representative
latency, empirical calibration, or operational readiness. No manager-facing
probability has been published.


### Decision workflow performance replay

Use `python -m pytest -q -s tests/test_decision_performance.py` in the
isolated test environment. Build the frontend, then run
`node dev/decision-performance-replay.mjs` from the frontend directory.
The runner uses installed Edge by default, or the executable named by
`FANTASYOS_EDGE_PATH`. It serves synthetic fixture responses and built
assets on an ephemeral localhost port. Use the prefixed diagnostic
records for individual receipts.

One bounded Windows synthetic replay measured the following wall times.
Phase values are exclusive where reported for Python. These are
observations of small fixtures, with in-memory source materialization,
synthetic projections and mocked source-evidence boundaries.

| Workflow | Total | Dominant observed stages |
| --- | ---: | --- |
| League Overview initial app load | 109 ms | Eight browser resource windows totaled 30 ms of overlapping request time. |
| Home navigation | 19 ms | Three overlapping browser resource windows totaled 33 ms. |
| Acquisition discovery, 12 destinations | 13.3 ms | Remaining-season value 7.4 ms, combined candidate and feasibility work 4.5 ms. |
| Trade discovery, 27 attempts across partners | 118.0 ms | Remaining-season value 73.7 ms, combined candidate and feasibility work 29.0 ms, separate eligibility 10.8 ms. |
| Mixed-plan check with a conditional branch | 10.7 ms | Remaining-season value 3.8 ms, eligibility 3.4 ms. |
| Exact paired mixed-plan analysis, two matched paths | 10.7 ms admission, 34.1 ms worker, 2.6?2.7 ms retrieval | Worker baseline 4.6 ms, hypothetical 4.2 ms, retention 4.1 ms, queue dispatch 0.17 ms. |
| Baseline new run and compatible retained reuse | 5.8 ms new admission and 475.4 ms worker; 1.7 ms compatible reuse admission | New baseline phase 465.7 ms; the compatible reuse created no worker job. |

The paired comparison ran with one engine worker and recorded 31.25 ms
of calling-thread CPU. CPU readings from short scopes may be quantized.
Peak working set, child-process CPU and memory, startup decomposition and
real contention remain unmeasured. The cancellation fixture deliberately
interrupts a blocked baseline and demonstrates returned-count and phase
coverage semantics. Its elapsed time represents the controlled fault,
independent of cancellation latency on a running authentic simulation.

The data support prioritizing measurement of replacement-adjusted
valuation before considering an optimization. If an authorized
representative no-draw workload confirms the same ordering of costs,
test whether exactly equivalent trade-completion or valuation states can
reuse the existing request-local computation. Require exact paired
candidate coverage, scores and ordering, with comparative elapsed time
and process-tree resource measurements. No host-readiness, p95, cache
speedup or production throughput inference follows from this replay.


### Representative no-draw performance gate

Run the preflight and review its exact identity and suitability before
requesting authorization to execute on an authentic source. Use the
accepted clean checkout and a sealed, ignored, stopped-service snapshot
database copy. Store all JSON lines privately because they include exact
lineups, candidate scores and plan identities.

From the repository root using the existing Windows virtual environment:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
.venv/Scripts/python.exe -m fantasy_football.app.representative_gate --store outputs/private/representative/sealed.sqlite3 --manifest outputs/private/representative/gate.json
# Only after separate execution authorization for this exact receipt:
.venv/Scripts/python.exe -m fantasy_football.app.representative_gate --store outputs/private/representative/sealed.sqlite3 --manifest outputs/private/representative/gate.json --execute --accept-preflight <approved-sha256> --cancel-file outputs/private/representative/cancel.flag
```

The private JSON manifest fields are `snapshot_id`, integer `league_id`,
integer `season`, `canonical_sha256`, exact `build_revision`,
`requesting_team_id`, optional `acquisition_position_id`, optional
`trade_partner_id`, optional `include_multi_player_trades` and
`ordered_actions` using the existing transaction plan action fields.
Use a verified pregame source and nominate a legal current-boundary trade
and an acquisition with an explicit destination. Omitting the partner
uses the existing league-wide bounded scope. An optional linked drop
must be explicit. The preflight does not substitute fixtures or change the
clock. A closed deadline or an ineligible source needs a different,
separately authorized saved source.

The supervised worker runs at most eight deterministic operations across
two passes. Each pass allows 1,200 acquisition destinations, 64 distinct
valuations per acquisition objective, 64 trade attempts, and one
three-action plan with its conditional branches. Existing five-second
cooperative workflow limits and the 60-second outer deadline apply.
Create the cancellation sentinel to stop cooperatively. A hard stop leaves
partial receipts and authorizes no retry. Root working set and CPU are
distinct from child and process-tree data.

The focused synthetic test replays the same input on each pass and checks
exact agreement, stale and unsupported admission, cancellation and a
byte-preserving read-only SQLite boundary. It establishes neither authentic
performance nor mini-PC readiness. A separately authorized authentic pair
must establish the contribution of source preparation, feasibility,
lineup and replacement-adjusted valuation. Only if ROS is still dominant,
consider comparing a request-local cache of exact equivalent inputs against
the existing implementation. Require full equality of candidate coverage,
eligibility, completion, exact scores, order, source and analytical
identity. Review elapsed time, CPU and resource observations before
adopting changes.

### Synthetic draft guidance acceptance

Fixture coverage exercises the hand-checkable current versus completed
roster objective, shared flex, keeper eligibility, consecutive owned picks,
no subsequent owned pick, traded-pick conditional preference reversal,
blocked fixed selection, missing and tied ranks, zero/signed/missing
projections, partial second-pick bounds, cancellation and ledger/backup
preservation. The small two-slot exhaustive oracle enumerates remaining
legal next-player combinations and matches completed values.

Three repeated local built-browser observations on a synthetic 300-player,
12-team, 15-slot pool after 36 confirmed picks produced 242 assignments,
12,000 feasibility checks, 180 second-pick attempts, 12 completed preliminary
comparisons, 30 branches with observed values and 36 incomplete branches
with zero resolved unrestricted branches. All stopped at the feasibility
ceiling. Observed evaluation times were 233.3, 227.3 and 231.4 ms; these are
local fixture observations, not target-host acceptance or latency
percentiles. The synthetic browser journey verified cancellation,
stale-result suppression, restore/reload, explicit stage/pick/undo and
zero network writes. No analytical paths or authentic workload ran.
The provisional ceilings and all official rules, preseason, recommendation
validity, live draft/host recovery and release gates remain separate.

### Participation-conditioned research preparation

Synthetic checks cover independent population denominators, absent versus
inactive/dressed-unused/played-zero labels, exact membership/affiliation
joins, delayed and retrospective evidence, latest-window embargo without
backfill, role and snap context, explicit zero and missing channels,
conservative team/opponent joins and exact opportunity conservation and
signed full-PPR distribution composition. The metadata audit uses only
2020?2023 roster and snap identity fields; 2024?2025 outcomes are not
selected. These checks establish preparation semantics, not empirical
predictive performance or a complete prospective population. The
[staged comparison proposal](PROJECTION_ENGINE_PLAN.md#participation-conditioned-independent-forecasting-preparation)
requires reviewed enrollment/labels, frozen cohorts, separate execution
authorization and independently protected final evidence.


### Participation population qualification

The sealed catalog SHA-256 `7fb3998ad6f67b723eef9c5e754e364911ded74e63d6633559dc3fbfe24fa38f`
was audited with `nfl_participation_audit` contract v2. Candidate roster rows
and uniquely scheduled, identified rows respectively:

| Season | QB | RB | WR | TE |
| --- | ---: | ---: | ---: | ---: |
| 2020 | 1859 / 1844 | 3289 / 3262 | 5233 / 5196 | 2832 / 2811 |
| 2021 | 1916 / 1916 | 3499 / 3499 | 5401 / 5401 | 3109 / 3091 |
| 2022 | 1844 / 1838 | 3383 / 3370 | 5502 / 5462 | 2878 / 2868 |
| 2023 | 1812 / 1812 | 3249 / 3249 | 5413 / 5413 | 2930 / 2930 |

There are 42 missing GSIS identities, 145 roster rows without a scheduled
team-game and no ambiguous schedule joins. All 27,022 offensive-position
snap rows have a GSIS crosswalk; absence of a snap row does not establish
nonparticipation. Revised weekly rosters do not authenticate pregame
membership. Complete chronological histories cannot be certified before
complete enrollment and final participation labels exist. The 2023 calendar
has 18 regular-season weeks; admitted validation weeks and evaluation rows
are zero. The private aggregate receipt SHA-256 is
`4e09050c8ebfd545cb86ecdb9e3a0fabfb379ccbe4a804f7dfea46ed2571ee3e`.

Before admission, require reviewed retrospective game enrollment, settled
participation classifications (including inactive and dressed-unused),
identity reconciliation, and explicit opportunity labels; validate complete
prior windows against the enrollment ledger. Prior team totals require exact
settled game/team identity and postgame observation, plus the existing
reviewed-evidence cutoff check. Retrospective revision availability remains
unverified. Preserve the seven-day embargo and protected years.

NFL gamebooks are a candidate for official game-day participation and inactive
lists, subject to explicit retention rights, identity and completeness review.
[nflverse participation documentation](https://nflreadr.nflverse.com/reference/load_participation.html)
identifies NFL Next Gen Stats through 2022 and FTN from 2023, with FTN data
released after the postseason under CC BY-SA 4.0. Play-presence records
cannot alone supply complete enrollment or nonparticipation. No acquisition
or empirical comparison is authorized by this feasibility result.

### Conditional role research qualification

The [aggregate freeze receipt](evidence/conditional-role-ridge-freeze-v1.json)
records all coverage, cohort and dependency hashes without individual player
rows. The frozen 2023 QB and TE eight-game slices are below 500 common rows.
Synthetic tests independently exercise exact prior windows, unresolved history,
nonnegative ridge output, restricted training years, minimum exposure and an
analytic constant-residual challenger. Private historical candidates have not
been fitted or scored. Execution requires independent review and one specific
separate authorization. Preserve protected 2024-2025 outcomes and the incumbent.

### Participation evidence intake and remaining verification

Four separately authorized participation assets for 2020-2023 were downloaded
privately under the inspected nflverse participation CC BY-SA 4.0 terms.
Attribution: NFL Next Gen Stats via nflverse (2020-2022), FTN Data via nflverse
(2023). Their total size is 13,440,298 bytes. Release asset IDs, sizes and
revision timestamps were rechecked unchanged after transfer. All local hashes
and Parquet file/footer integrity checks passed. The publisher supplies a digest
for 2023 only, matched exactly. Private intake receipt SHA-256 is
`2559d37ea3eeb22409db20540c4866fdb02a0c88bcf1cca8c76fdebf0d7df7dd`.
The four injury assets were withheld because dataset-specific rights were not
established. No Parquet decoder is installed in the research environment;
row identity, coverage and completeness checks remain blocked pending approved
local decoder availability. No source row was interpreted as a settled label
or pregame vintage. The conditional ridge cohort uses the previously accepted
catalog only. New assets remain isolated and outside Git and production.

### Observed league-performance reporting

Reference fixtures exercise a four-team tie, exact all-play fractions, a
missing score, repeated team identity, unequal period lengths and a championship
bye. Source-bound historical and current read journeys preserve the existing
snapshot/season selectors. Scope is deterministic settled evidence; no simulation
or causal measure of deserved wins is implied. Authentic archive coverage and
broader cross-era comparison remain subject to the existing history gates.

### Conditional role attempt and production preparation

The single approved role-ridge attempt stopped before the evaluator created
its exclusive execution-start marker. The external supervisor discovered a
Windows console helper and conservatively stopped the process tree. There is
no historical comparison result and no retry authorization. Preserve the
original private authorization and supervision receipts. The synthetic
conditional production checks verify exact chronology, missing prior-history
rejection, signed full-PPR accounting and finite-distribution CRPS. No private
production candidate fitting or scoring occurred. The conditional research
protocol and independent evaluation gates remain open.

A separate no-data launcher identity probe subsequently completed in 1.312
seconds, with 42,414,080 bytes sampled combined peak. It observed the expected
venv launcher, Windows System32 console helper and base Python interpreter.
No catalog was opened and no candidate was evaluated. Private probe receipt
SHA-256 `06ad34c8204bac9f6d13435444c3d4ce417c92de643144da19f75104cef7a754`.
This establishes the corrected expected process hierarchy for a future separately
authorized supervisor session. The original one-attempt grant remains closed.

### League reporting suite verification

Hand-calculated fixtures cover reciprocal schedule transposition, a direct
meeting, ties, win-equivalent conservation, missing schedules, stage
separation, cumulative ranks, rolling averages and explicit source-bound
report export. Synthetic view checks cover report scope, deliberate selection
and zero passive analytical submissions. Authentic archive coverage and
intended-host acceptance remain separate; observed results do not validate
forecast accuracy.

### Prospective checkpoint ledger verification

Synthetic acceptance exercises both cutoff definitions, exact authorization,
compressed saved capture verification, complete two-team enrollment, explicit
zero and missing forecasts, immutable duplicate observation, protected readout,
postgame observation and correction lineage, and rescheduled kickoff rejection.
No capture, protected actual outcome, deployment or host operation ran. The
existing intended-host recovery drill remains blocked on actual host/operator
access, pinned paths and permissions. Publication-to-forecast rehearsal remains
separately gated on qualifying authentic publication and explicit forecast grant.


Synthetic authority signatures exercise missing, conflicting and changed
commitments and settlement revision handling. Synthetic NFL outcome bundles
exercise cross-league scoring, absolute path ordering, tamper rejection and
exact reopening. These checks do not provision a trusted external authority,
prove authentic prospective capture, validate an NFL model, demonstrate host
readiness or authorize cross-snapshot production reuse.

### Joint NFL game research evidence

Synthetic tests check team/player accounting, linked passing, explicit inactive
and remainder records, path replay across generation order and workers, and
protected-year rejection for the provisional context fit. These tests establish
implementation behavior only. No historical candidate evaluation, authentic
participation fit, distribution calibration, representative performance or
production promotion has occurred. See the
[research protocol](PROJECTION_ENGINE_PLAN.md#joint-nfl-game-forecasting-research).


### Pinned prospective series and NFL bundle v2

Synthetic signed commitments exercise an alternative signed population protocol, missing correction link, sibling revision and late series registration. Outcome checks reject nonterminal regulation, duplicate path identities and impossible individual events even when team totals balance. No authority or provider is operationally qualified.

Synthetic reference checks only. See TECHNICAL_REFERENCE, Pinned prospective series and NFL bundle v2. Scientific, private-host and release gates remain open.

### Configurable market reference verification

Synthetic fixtures exercise traditional priority, FAAB competition and budget
debits, ordered free agency, persistent ownership, separate leagues and custom
scoring, missing projections and flexible slots. Authentic nontraditional ESPN
semantics, generalized season integration and representative operating cost
remain separate acceptance gates.


### Experimental chronological markets

MarketPlan v1 synthetic tests compare frozen lineups, placements and final roster with the ordinary deterministic engine in a no-move fixture. Interleaved arrivals, clock independence, duplicate sequences and unresolved nomination are separate checks. Authentic policy qualification and coordinator admission remain open.

Synthetic reference checks only. See TECHNICAL_REFERENCE, Experimental chronological markets. Scientific, private-host and release gates remain open.

### Offline pairs v1

Test two synthetic leagues with three shared generated weeks, different scoring, traditional and FAAB clears, unchanged budget isolation, changed starters and byte tampering. Synthetic player mappings exercise plumbing only.
