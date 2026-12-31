# FantasyOS Intelligence & Reliability initiative plan

Status: approved package roadmap. Applicable evidence and implementation approvals remain separate. Baseline: [Package 8 closeout at ac11a38](https://github.com/tdkelley2001/fantasy_football/tree/ac11a384b6226062968fb35783618b7ff881370a). The accepted eight-package redesign is the interface foundation. This initiative adds dependable inputs, practical analytical execution and decision support to those workspaces. Its intended outcome is a credible path to CGL's primary fantasy football management and decision platform for 2027.

The [Master Plan](MASTER_PLAN.md) owns strategy and [Backlog](BACKLOG.md) owns outstanding work and status. [DATA](DATA.md), [METHODOLOGY](METHODOLOGY.md), [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md), [VALIDATION](VALIDATION.md) and [INTERFACE](INTERFACE.md) continue to own source, analytical, executable, evidence and presentation contracts. This plan proposes sequencing and package acceptance. Individual analytical changes, independent promotion, protected live retrieval, spending and release retain their existing approvals. Public Record Book migration remains separate. Authorized single-manager hosting and final season readiness proceed on the launch schedule under their own gates. Broader access is optional and independently gated.

The [July launch roadmap](MASTER_PLAN.md#delivery-sequence-and-release) owns
dates and exit criteria. Keep Packages 1-7. Reuse the existing recoverable
offline board for live draft preparation and next-pick assistance; mock
simulation is stretch scope. Advance that work with separately gated science
and platform work, subject to staffing. Package 7 integrates the draft-to-season
handoff and single-manager weekly journey before June stabilization. Any wider
access retains its own review, privacy and measured-capacity acceptance.

## Delivery sequence

| Package | First usable increment | Dependency and safe overlap |
|---|---|---|
| 1. Data Reliability & Refresh | One trustworthy weekly snapshot and eligible retained forecast journey with visible source state | Start with saved CGL evidence. Package 2 can instrument frozen copies while Package 1 verifies refresh/publication. |
| 2. Simulation Engine Performance | Measured improvement in one representative slow path and bounded interactive analysis | Uses pinned workload contracts from 1. Exact optimizations can proceed while 3 builds offline research inputs. |
| 3. Projection Engine | Reproducible weekly ESPN benchmark and separately validated independent/hybrid candidate | Offline research can start with saved historical evidence. Promotion cannot precede scientific and operational gates. |
| 4. Weekly Matchup & Roster Intelligence | Verified pregame probabilities and useful legal lineup/roster context | Reuse existing approved outcomes when sufficient. New model inputs from 3 require promotion before product use. |
| 5. Waiver & Trade Intelligence | Manager-specific acquisition discovery, credible trade discovery and supported editable/mixed transaction plans | Reuses 1/2/4 evidence, roster and execution contracts. Start with settled rules and one explicit transaction, then extend via reviewed bounded discovery and scenario contracts. |
| 6. Playoff & League Intelligence | Source-bound seeding and scenario outputs plus factual and conditional rooting distinctions | Bracket and observed-league work can overlap 4/5. Probabilistic scenarios depend on validated joint execution and uncertainty. |
| 7. Integrated Intelligence Acceptance | Verified weekly manager journey on a pinned candidate and next-initiative decision | Reuse package evidence. Close only independently accepted scope with an explicit disposition for each unresolved gate. |

Work in one primary implementation package and, when useful, one bounded parallel evidence or research stream. Freeze stable interfaces before dependent work. Authorize coherent increments with a deliverable, stop condition and risk-based checks. Use targeted regression and one relevant end-to-end smoke for changed behavior, interactive review when a decision view changes materially and independent review for analytical, numerical, architecture, data-integrity or security changes. Reuse accepted evidence and perform comprehensive integration/release verification at the appropriate package exits; do not rerun unchanged suites merely to restate evidence. Keep routine work inside the approved package context. At package exit, record code/build/snapshot identity, available versus unsupported behavior, measured results and any residual risks in the governing documents or PR evidence. No package needs an audit-only cycle where existing evidence already answers the question.

## Provisional manager probability proposal

Separate review required. Experimental results stay private to research. Provisional estimates would be opt-in on private, supported surfaces only, with an explicit model-conditional label, origin, source age, assumptions, denominator, ties, paths, precision scope and unmet targets. Require independent numerical parity, complete compatible inputs, documented model limitations and a preapproved per-task precision and freshness gate. Suppress estimates on structural failures, drift, expired inputs or missed gates. Preserve access to deterministic comparisons. Qualified forecasts retain prospective calibration and release requirements.

Report path sampling uncertainty separately from model misspecification, empirical reliability and sensitivity to injuries, projection revisions and roster evidence. Compare action and hold on matched paths using the distribution of within-path differences. An interval crossing the material decision margin or a direction reversal under plausible input changes yields inconclusive advice. Keep the no-action baseline visible. No automatic recommendation from a provisional probability. Log policy and model versions, monitor prospective outcomes and withdraw on failed audit. Neither display nor a higher ceiling is enabled.

## Performance and evidence targets for approval

Targets below are provisional package objectives, measured on a pinned CGL Windows reference host plus a lower-resource supported profile. Existing [operational requirements](VALIDATION.md#exact-operational-and-retention-obligations), analytical precision and workload gates remain binding. Report cold and steady runs separately, with sample counts, percentiles, engine/queue/persistence/browser time, paths, precision, CPU and peak process-tree memory. A failed or inconclusive benchmark remains visible.

| Workflow | Proposed objective and interpretation |
|---|---|
| Read existing shared forecast | p95 at most 2 seconds from route entry to matching visible retained evidence across supported entry points. Separate cold startup, missing result and freshness lookup. Keep GET-only viewing and avoid stale or substituted identity. |
| Generate shared forecast | Run in a bounded background lane. First performance milestone: 10,000 complete representative paths in at most 120 seconds submit-to-retained, with meaningful replicated improvement against a same-policy baseline. Retain the Master Plan engineering target of 60 seconds and 5–10 second stretch. The historical two-worker 301.23-second run with unmet precision is a reference, not a promise. Report achieved interval width independently. |
| Interactive deterministic decisions | p95 at most 2 seconds for a verified lineup solve or bounded deterministic move preview on a loaded supported snapshot. Check legality/exact ordering against the existing references. |
| Interactive probabilistic decision | p95 at most 20 seconds to a retained single declared add/drop comparison on the same reference envelope as the historical 64 matched-path, 15.64-second sample. Return bounded progress and truthful sampling/coverage limitations. Treat heavier rankings and multi-option trades as explicit asynchronous jobs with visible limits and cancellation. Do not promise a decisive recommendation at that path count. |
| Service responsiveness | Keep the existing 100 ms health/progress responsiveness requirement and worker/resource limits. Report startup and no-child fallback separately. Confirm appropriate workload admission and service behavior under the existing lifecycle gates. |

Define the exact windows, repeat counts and host budget before running benchmarks. Compute p95 from a stated sample of comparable observations and show sample limitations. Never reduce roster scope, path definition, confidence, simultaneous precision or protected evidence to make a timing target. If an objective is infeasible, propose a bounded product decision using actual measurements.

## 1. Data Reliability & Refresh

**Scope and reuse.** Start with immutable ESPN snapshots, existing refresh/profile and source-check contracts, baseline ensure, saved forecast lookup, run retention, team-scoped overflow and the existing Settings, Home and Playoff Race. Use WR-009/010/011 to bound ordinary lock, completion and settlement handling. Distinguish source verification time, snapshot retrieval/publication, forecast eligibility, completed execution, precision, availability and expiry. Preserve ordinary transaction capacity, the separately gated deterministic ROS overflow decision and opt-in-only automation.

**Deliverables.** Write an explicit eligible/stale/earlier/incompatible/expired/failure matrix and one current CGL weekly evidence receipt. Define proposed material-change, exact reuse, retention and replacement behavior for approval before changing them. Close real defects demonstrated by authorized saved evidence first. Verify bounded automatic supersession and manual-run isolation under the existing policy. Any new scheduling or public data publication needs separate authorization.

**Acceptance and exit.** Exercise unchanged, changed, incomplete, failed and repeated source cases plus restart/expiry cases. Verify identical bytes/digests for immutable snapshots, explain rejected evidence or unavailable forecast, and reopen an eligible authentic forecast and transaction result on their exact source when authorized evidence exists. Confirm expiry or failed refresh preserves already accepted evidence according to policy, and passive navigation makes zero writes. Report unavailable authentic cases as open. Preserve a rollback and recovery path. Exit when the supported weekly refresh/publication workflow and accepted policy have verified evidence and next blockers have specific owners. Backlog: WR-006, WR-009–014, WR-018, WR-027, WR-021.

<a id="package-1-proposed-implementation-scope"></a>

### Proposed implementation scope for Package 1

**Objective.** Make one ordinary CGL refresh-to-forecast journey dependable and explain exactly where it stops when the evidence is stale, incompatible, failed or expired. Work from a dedicated branch based on the approved initiative merge at 7031f336fffb7064d1cc5a17986da2224f17e1db. Preserve the existing FantasyOS workspaces. This scope awaits product-owner review.

**Start with existing evidence.** Pin an authorized copied CGL publication, earlier snapshot, league/season, scoring period and canonical digest. Inventory any accessible retained forecast and transaction results with run ID, request digest, source snapshot, clock, expiry and precision/coverage. Prior Week 13 and 14 results are reference evidence. The copied Package 8 store had no eligible retained result. If an eligible authentic forecast or retained transaction result is unavailable, keep authentic parity open. Use fixtures to verify behavior and return for authorization with the minimum bounded fresh execution needed for the missing case. Identify availability of the previously collected live/settlement evidence under WR-009/010 separately from validating this local refresh path.

**Delivery.** Produce one reproducible reliability case and evidence matrix. Trace the existing manual confirmation through retrieval/check, canonical publication and selection, configured automatic admission if enabled, bounded background execution, and exact read-only results in Settings, Home, Playoff Race and Transactions. Separate refresh and run clocks, eligibility and achieved precision. Capture status, reason, revision, duration and IDs without private payloads. Reuse inputs from the closeout and pin sanitized negative fixtures only where authentic evidence cannot exercise the boundary. Fix only a demonstrated defect that can be corrected within the existing contracts. If behavior matches those contracts, retain it and deliver the evidence matrix and the next concrete blocked decision.

**Likely owners and touch points.** Reuse the [refresh coordinator](../src/fantasy_football/app/refresh.py), [snapshot store](../src/fantasy_football/snapshot_store.py), [opt-in automatic baseline coordinator](../src/fantasy_football/app/automatic_baseline.py), [background retain/admit flow](../src/fantasy_football/app/background.py) and [shared forecast selector](../src/fantasy_football/app/shared_forecast.py). Verify through the existing [HTTP entry points](../src/fantasy_football/app/http.py) and current frontend hooks in [LeagueRefresh](../frontend/src/LeagueRefresh.tsx) and [useSharedForecast](../frontend/src/useSharedForecast.ts). Change a component only if its contract is contradicted by a reproducible result. Keep POST refresh confirmation explicit and GET workspaces passive.

| Case | Expected result under the existing contract |
|---|---|
| Successful verification and publication | Publish a new immutable identity with matching league/season and verified digest. Keep check time, retrieval, publication and forecast source separately identifiable. The active workspace and reload resolve the published snapshot under existing rules. |
| Same canonical content in a repeated publication | Keep both immutable publication identities and prove identical canonical bytes. An exact request may reuse active or qualifying completed work for its own admitted identity. Equivalent content across publication IDs does not by itself authorize analytical reuse. |
| Incomplete, failed or cancelled retrieval | Withhold unverified publication. Preserve accepted prior evidence. Distinguish failure before publication from a later run failure. Keep failed and cancelled state visible with no invented freshness or standings. |
| Opt-in automation, rapid publication and denied admission | Default-off has zero automatic submissions. Under existing opt-in rules, only the latest pending publication is offered, with safe automatic supersession. A denied replacement remains visible in the evidence record. Manual work and reused manual runs remain isolated. Do not redesign the accepted supersession order in this package. |
| Shared current, earlier, incompatible and expired evidence | Home and Playoff Race show the same eligible run ID, snapshot and digest, with date, precision and coverage. Earlier compatible evidence is explicitly labeled. Incompatible, incomplete or expired runs fail closed. Lookup creates no runs or store deletes. |
| Exact transaction reopening, recovery and browser navigation | A valid retained run keeps its own source context through reload and history. Missing or wrong-context evidence cannot silently select another run. Restart a disposable profile only under separately authorized lifecycle scope. Observe zero writes from passive navigation. |

**Verification and stopping point.** Use targeted cases in [snapshot refresh](../tests/test_snapshot_refresh.py), [snapshot storage](../tests/test_snapshot_store.py), [admission, supersession and retained lookup](../tests/test_background_runs.py) and the applicable frontend regressions. Include a bounded read-only browser walkthrough, preferably using one copied CGL snapshot plus failing fixtures. Verify byte/digest agreement for original and copied evidence and confirm exact result/identity where available. Record the counts of planned cases passed, blocked or fixture-only and attribute any failure to source, publication, eligibility, execution, retention or display. Record observed timing separately from Package 2 performance acceptance. Package 1 completion requires a dependable weekly refresh-to-forecast workflow and exact reopening of an eligible authentic retained forecast and transaction result. A saved-evidence implementation increment can stop for review with unresolved rows, but fixture-only verification or an evidence inventory does not complete the package.

**Approval and exclusions.** Approve saved-evidence diagnostics and targeted corrections first. A new credentialed ESPN refresh, a fresh analytical run, a Windows process exercise or historical evidence capture needs separate authorization and its own workload/data bounds. If a gap warrants work, propose the minimum first, such as one identified read-only source check or one capped retained example on a copied supported snapshot, with an explicit budget before requesting approval. Keep automatic scheduling, new retention policy, cross-snapshot reuse, forecast policy changes, model changes, worker tuning, new outputs, hosting and Record Book replacement out of this slice. Any newly observed conflict with the existing policy becomes a separate decision.

### Package 1 accepted saved-evidence scope

Independent review accepted the saved-evidence scope at merged revision 8dc037a9a2894be9db5e9a7dd132696f5955a688 ([PR #271](https://github.com/tdkelley2001/fantasy_football/pull/271)). A copied verified Week 13 pregame snapshot yielded an eligible eight-path baseline and one legal standalone add/drop with eight matched paths per arm. Exact reopening, source isolation and zero passive browser writes were verified against the authentic results. The observation did not meet precision targets. The private receipt retains exact source, run, request, coverage and expiry data under the original retention policy.

This closes the approved saved-evidence increment. Live weekly refresh and repeated delivery, broader snapshot eligibility, lifecycle recovery, representative performance, statistical precision, and formal release acceptance remain open. The results are historical acceptance evidence after expiry. TTL remains unchanged, and the jobs do not need to be repeated for this acceptance.

The [automated refresh readiness assessment](AUTOMATED_REFRESH_READINESS.md)
records accepted offline R1 classification, R2 durable publication and R3
supervised replay and startup monitoring. Positive publication and interruption
fixtures are synthetic. Week 14 capture evidence establishes settlement
observations only. The five registered Week 15 captures remain scoped to
private observation. PR #304 accepted supervised saved-evidence R6C–R6F.
The next operational rehearsal pairs a verified saved-source publication with
one separately authorized real forecast through the existing coordinator and
exact retained delivery. See the
[supervised rehearsal](AUTOMATED_REFRESH_READINESS.md#authentic-supervised-publication-and-forecast-delivery-rehearsal).
Unattended delivery and Package 2C operational acceptance remain open.

### Package 1 scheduled settlement evidence

The three Tuesday, December 15, 2026 CGL captures were accepted as scheduled
source observations. All required source roles and all 27 payload digests
passed the capture checker. The original compressed captures remain private.

| Eastern window | Observed ESPN state |
| --- | --- |
| 12:20 a.m. | All 15 NFL games were final. ESPN still showed Week 14 and all seven fantasy matchups were undecided. |
| 2:30 a.m. | The 02:30:07 league reread still showed Week 14 and unsettled fantasy matchups. |
| 8:30 a.m. | The 08:30:03 league read showed Week 15, all seven Week 14 winners, and all 14 team records reconciled to the results. |

This brackets settlement after the 02:30:07 reread and by the 08:30:03 read.
The reported Tuesday 3:00 to 6:00 a.m. Eastern rollover window falls within
that interval. The observations establish neither the exact rollover time nor
the cause of the score changes between captures. Capture acceptance supplies
source evidence for WR-010. The unattended refresh-to-forecast lifecycle
remains open.

**Proposed operating window.** Start settlement checks on Tuesday at
3:00 a.m. Eastern and recheck every 30 minutes while settlement is unresolved.
At 8:00 a.m. report delayed data. Continue until the gate succeeds or the
noon Eastern check completes. After the cutoff, report that intervention or
a later refresh is needed. The start, interval, delayed threshold and cutoff
are configurable defaults. Interpret the schedule in America/New_York using
local calendar dates and daylight-saving rules. A missed invocation or restart
may resume the same cycle within its window without bypassing the gate.

**Proposed lifecycle.** Track polling, retrieval, canonical snapshot
publication, forecast execution and retained forecast publication separately.
Require ESPN fantasy settlement, reconciliation of scores and standings, and
verified new-week evidence. NFL finality or a changed week marker alone is
insufficient. Stop polling when settlement is verified and the new-week gate
succeeds. Retrieve and publish a validated snapshot, then admit the baseline
against its exact identity under existing eligibility and precision rules.
A snapshot can be published successfully while a forecast remains unavailable.

Persist the cycle identity and its verified input and stage status so restarts
can reconcile existing snapshots and jobs before issuing work. Repeated
observations of identical analytical inputs should reuse their specific
publication and eligible active or retained run. Do not rebind a run to a
different snapshot or collapse independent manual work. Preserve an eligible
previous forecast as earlier evidence, with its own snapshot and age, until a
replacement is eligible and retained. Keep expiry and incompatibility rules.
Surface source failures, failed jobs and overdue cycles separately. Recover
only within the configured policy. Future projection, waiver, roster, trade
and injury update triggers are outside this increment.

| Stage | Existing foundation | Implementation or validation gap |
| --- | --- | --- |
| Settlement polling | Private captures, source verification and standings reconciliation | Configurable durable Tuesday controller, settlement gate, delayed/cutoff status and missed-window recovery |
| Snapshot retrieval and publication | Refresh coordinator, canonical validation and immutable store | Verified settlement handoff, durable cycle linkage and prevention of duplicate scheduled publications |
| Baseline admission and retention | Opt-in automatic baseline offer, exact request identity, bounded coordinator and retained results | Durable admission reconciliation, recovery after a failed job or restart, and continuity of the prior eligible forecast until its replacement is retained |
| Manager views | Existing Home and Playoff Race shared forecast selector | Verify both reopen the same exact current retained run or label the same eligible earlier run during delay or failure |

**Smallest acceptance case.** Use a disposable profile and store with an
earlier eligible retained result. Replay the private Week 14 observations
through a controllable Eastern clock to demonstrate unresolved and delayed
states, followed by reconciled rollover. Use a verified saved Week 15 source
bundle if one is available and sufficient. The settlement captures provide
rollover evidence but target Week 14 player data, so they do not establish
complete Week 15 projections or snapshot admission. If necessary, separately
authorize one bounded new-week retrieval and one capped compatible baseline.
Verify exact snapshot and run IDs and digests through retention and both
manager views. Reissue the same trigger before and after an injected restart
and verify one publication and one eligible baseline. Replay incomplete or
inconsistent data and a failed job to check withholding, truthful status and
recovery without changing or duplicating the earlier eligible result. Use
fixtures for fault cases and disclose their scope. Keep statistical precision,
repeated live delivery and operational release gates separate.

## 2. Simulation Engine Performance

**Current priority.** Package 2 remains the active development priority.
Its diagnostics, exact implementation increments and consolidated Week 13
measurement are complete phases. The [phased season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md#phases-and-promotion-gates)
covers the remaining engine work. Three default-off indexed increments
established exactness without a demonstrated material whole-engine speedup.
Use stage attribution to select the next execution boundary before
considering compiled or batched kernels. Package 3 implementation
is paused pending a separate owner decision. Roadmap review grants no new
implementation or benchmark budget.

**Scope and reuse.** Begin with WR-008 saved CGL evidence and current process execution, prepared inputs, reusable baseline, paired scenario, checkpoint and query paths. Compare equivalent workloads from cold start through retention and display. Isolate ownership preparation, acquisition/IR, legality, lineup, sampling, state indexing, precision looks and transport before selecting an optimization. Preserve exact draws, path order, state/provenance and supported worker/serial parity.

**Deliverables.** A reproducible workload envelope for shared and interactive analyses, one measured bottleneck correction, a resource and latency budget, and a separate statistical evidence workstream. Reuse known-probability and frozen reference checks. Evaluate repeated-look and selection coverage under WR-025 before stronger sequential-confidence or ranking claims. Keep affordability, queue limits and workload maximums explicit. No new worker architecture or structural policy without its own review.

**Acceptance and exit.** Compare matched present baseline/candidate across representative worker, cold and steady conditions and supported path budgets. Report memory, engine/submit-to-retained and browser duration, coverage/precision, cancellations and load responsiveness. Demonstrate reference/path/worker/replay parity for equivalent changes and fail-closed behavior for incomplete input. Meet the proposed incremental target for the selected slice or publish an accepted measured constraint and remaining action. Keep the 60-second and formal precision gates open until independently met. Backlog: WR-007/008/020/025/021.

<a id="package-2-proposed-diagnostic-scope"></a>

### Accepted frozen-workload increment

Product acceptance covers the measured engineering work on the frozen Week 13
CGL workloads. The [consolidated checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
compared `402aca0` with `481be0c` using two crossover pairs each for a two-worker
1,000-path forecast and a serial 25-matched-path add/drop. Ordered path and
retained analytical results agreed exactly. Forecast engine time improved
3.6-11.9% across the two pairs. The add/drop showed no demonstrated latency gain.

The 10,000-path/120-second first milestone, the Master Plan's 60-second objective,
representative latency and resource acceptance, and formal statistical precision
remain open, including WR-008 and WR-025. The completed checkpoint used bounded
saved evidence and did not establish operational or release readiness. Review
the [exact season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md) before
authorizing the next Package 2 phase.

The [Package 2 strategic assessment](PACKAGE_2_STRATEGIC_ASSESSMENT.md) separates
measured engine results, scaling estimates and proposed deployment gates.

### Initial diagnostic scope and decision rules

**Start from WR-008.** The saved CGL two-child 10,000-path case spent 297.90 of 301.23 seconds in the engine. The 12-path serial profile attributed 1.61 of 2.68 profiled season seconds to weekly transactions, of which 0.76 seconds was one-time ownership preparation. These numbers support testing recurring roster and lineup costs, with separate cold measurements. The older Week 14 acquisition took 11.49 seconds in engine and 15.64 seconds submit-to-retained for 64 matched paths per arm. Package 1's Week 13 eight-path retention runs are functional evidence. Differences in revision, snapshot and roster scope, budgets, worker mode and telemetry prevent treating these durations as a before/after speedup.

**Freeze two comparable workloads.** Use one authorized copied Week 13 pregame CGL snapshot, the existing projection-aligned shared-compatible configuration and one previously verified standalone add/drop on that exact snapshot. Freeze canonical, request and configuration digests, seed, path range from index zero, model and parameters, scoring/eligibility and waiver rules, search universe, precision configuration, worker allocation and host profile. Baseline and candidate code must execute the same frozen request within each workload. Record execution-nonce and build provenance separately. Use an existing saved Week 14 verified overflow fixture and checkpoint/reference fixtures for equivalence if an optimization touches those contracts. No additional representative CGL runs are part of the initial diagnostic budget.

| Measurement | Proposed maximum |
|---|---|
| Background baseline | Two runs of 16 paths each on the same request, with the existing supported two-child ceiling and a single final precision look. One low-overhead timing observation and one instrumented run. Separate parent request/setup and child setup, first path on each worker, and subsequent paths within each worker. |
| Interactive add/drop | Two evaluations of one declared state with eight matched paths per arm each, at one search worker and the current modeled timing rules. One low-overhead timing observation and one instrumented run. Use the existing bounded action-search wall-clock request limit of 30 seconds for each evaluation. |
| Session | Sequential runs only, one disposable copy/store, up to five minutes of observation and no extra runs or retries. Total path exposure is at most 32 baseline paths and 16 matched pairs, or 64 arm-level paths including the baseline. Stop before the next job if a failed, incomplete or unexpectedly costly run defeats comparability. Observe or use existing cooperative controls under the approved execution scope. No worker or memory policy increase, live retrieval, long path sweep or production workload. |

**Instrumentation and decision.** Adapt the existing benchmark's stage and digest output, with scoped counters/timers or child-local profiling. Record parent/child CPU separately, first versus subsequent path cost, process-tree RSS, queue/launch/serialization, source preparation, and worker-local hits/misses for lineup or roster preparation. Attribute recurring IR/acquisition legality, valuation, candidate/starting-lineup solves, scoring/draws, aggregation/precision and retention/polling independently. Sample interactive request latency only through existing endpoints. Measure actual search coverage/paired exposure and report profiler overhead separately. A single timing/profile pair identifies a candidate, not an SLA or representative p95.

**One exact improvement if the measurements justify it.** Look first for repeated immutable ownership/eligibility indexing inside the same validated execution, redundant materialization of unchanged roster views, and avoidable work in existing lineup cache key/index construction. Reuse the existing prepared input and lineup workspaces. Preserve full snapshot/state/permission binding, strict validation and serial/worker/checkpoint semantics. Avoid new cross-snapshot caches, pruning, source weakening, approximate objectives or broad engine rewrites. Pick one dominant avoidable cost, build the smallest correction, and justify a matched comparison budget using the diagnostic results. Require identical ordered path summaries, lineup slots and ties, transaction choices and ledgers, valuation ordering, retained result/provenance and statistical outputs for the same inputs. Use an independent reference and negative/adversarial fixtures. Do not retain a candidate with unstable or negligible measured benefit, or propose larger sweeps until the small comparison supports one.

**Hard policy boundary.** Package 2 is profiling and exact behavior-preserving engineering. Any change to acquisition or lineup decisions, modeled manager behavior, valuation, player distributions, path semantics, sampling methodology or other analytical policy needs explicit product-owner approval before implementation and the applicable independent technical review. Take proposed methodology changes to the owner for discussion with Timmy. Statistical diagnostics can identify a limitation under WR-025 and cannot authorize a new estimator or sampling policy. Preserve existing formal precision and service targets.

The initial diagnostic budget above was executed under its separate authorization. Its findings informed the accepted frozen-workload increment. Any future authentic comparison requires a named workload, budget and separate approval.

## 3. Projection Engine

Run the bounded [saved ESPN benchmark protocol](PROJECTION_ENGINE_PLAN.md#first-saved-espn-benchmark-protocol)
in parallel with Package 4, with a separate evaluation authorization. Advance the ESPN benchmark and calibration, bounded independent contextual research and preseason evidence in parallel where dependencies permit. Hybrid, future-week, ROS and dependence work retain their own evidence gates. Independent projections remain a strategic development target, with ESPN as
the accepted incumbent and fallback. At freeze, record the supported provider
and scope; an independently accepted ESPN-based release remains eligible.

**Scope and reuse.** Implement [Projection Engine Plan](PROJECTION_ENGINE_PLAN.md) stages in order of evidence maturity. Begin with the historical weekly ESPN benchmark and a chronological simple baseline. Compare external, enhanced external, independent and hybrid point/distribution candidates as justified by evidence, using the modular position, horizon and component boundaries in the Projection Engine Plan. Version inputs, player/game identity, scoring signature, features, training output and prediction metadata. Preserve the accepted game-time assumption for existing ESPN weekly projections. Earlier-week, ROS and preseason forecasts require their own as-of features, horizon definitions and backtests. Preserve signed values and genuine zeros, and exclude missing or policy-imputed forecasts from raw error pairs.

**Deliverables.** Frozen cohort and manifest; ESPN benchmark; simple independent and hybrid candidates; repeatable chronological training, tuning and sealed test; per-horizon coverage and calibration reports; provider-neutral seam only if an approved consumer needs it. Compare common cohorts and missingness. For later horizons, deliver separate historical walk-forward evaluation and honest unavailable states before product integration.

**Acceptance and exit.** Zero retrospective feature, target, ownership or join leakage in audited runs. Training < validation < sealed test by dated game/season partitions, with thresholds and candidate selection fixed before the test. Evaluate weekly point error, bias, distribution scores and coverage by position, scoring signature and horizon, plus decision impact, cost and reproducibility. Require an agreed non-inferiority/improvement envelope versus incumbent and ESPN on a common supported cohort before promotion. Label exact timing claims correctly. Package 3 can complete with an independently reviewed no-go if no independent or hybrid candidate meets the accepted promotion criteria. Record the rationale and evidence for each evaluated horizon and retain the incumbent wherever the decision is no-go. Independently accept artifact version, rollout/fallback and scientific evidence before using new predictions for manager decisions. Backlog: WR-019, WR-015 for separate live remainder research, WR-021.

## 4. Weekly Matchup & Roster Intelligence

**Primary increment.** Reuse the verified pregame lineup endpoint across Home,
My Team and My Matchup. Present saved and exact legal optimal assignments,
verified direct bench exchanges, projected point differences, source age,
and blocked or incompatible states. A passed known kickoff makes the saved
comparison historical. The browser does not authorize lineup edits.
Deterministic delivery is independent of the weekly probability research.

**Analytical gates.** A weekly win/loss/tie result needs one exact snapshot,
matchup and scoring boundary, clearly defined saved or optimized lineups,
stable outcome identity and the league's weekly tie treatment. Require a
mass-conserving result with unavailable states for unsupported locks, dates or
coverage, exact simple-league reference cases, held-out matchup calibration,
and separate sampling uncertainty. Keep marginal player goodness-of-fit apart
from team-level and matchup validity. Risk labels require evidence for joint
score distributions and decision impact. Positional and replacement comparisons
require approved slot, legal available-player population, timing, baseline and
missingness definitions. None of these claims follows from a deterministic
point difference.

**Scope and reuse.** Extend My Matchup, My Team and Home with verified-schedule pregame matchup odds and useful lineup and roster explanations. Reuse deterministic legal lineup optimization, source verified locks, observed weekly scores, actual/projection separation, and conditional limitations. Establish approved week/period, tie, dependency and scoring conventions. Define positional strength and roster weaknesses using approved comparison populations, slot eligibility and replacement semantics. Avoid displaying in-progress conditional probabilities until a separate live methodology is accepted.

**Deliverables.** A versioned weekly result contract with point/probability/interval semantics, an interpretable starter/bench and positional outlook, and boundaries for future-period and historical views. Start with supported pregame weekly output and then add each horizon only with its evidence. Reuse source labels, matchup/time context and existing lineup and evidence components.

**Acceptance and exit.** Verify win/loss/tie mass, minimum and zero-support cases, observed locks, legal lineup and exact period joins against independent hand-worked and representative fixtures. Separate model uncertainty from Monte Carlo sampling. Compare reliability and decision usefulness on held-out supported outcomes with an agreed threshold. No probabilities or positional claims for unverified or partial inputs beyond policy. Exit when one supported and one deliberately blocked weekly journey pass across Home, My Team and Matchups and the reported metrics meet their independently accepted evidence scope. Backlog: WR-011–016, WR-019, WR-027/028.

### Weekly win/loss/tie contract and evidence checkpoint

Start with **one named matchup in a single-week regular-season period** on
the exact saved pregame snapshot. Bind league, season, canonical digest,
scoring week, fantasy matchup period, ordered home and away teams and matchup
ID. Freeze the two **saved** starter assignments. The legal optimized lineup
remains a deterministic comparison. Treating it as the likely lineup would
introduce a new manager behavior assumption. The initial question is how the
two saved lineups would score under the stated model, with no acquisition,
trade, roster progression or implied manager-action probability.

The internal evidence check reuses the verified weekly lineup service and
the regular-season tie interpretation. It requires a scheduled pairing,
two filled and verified saved lineups, supported raw starter projections
and known scheduled starter kickoffs. Source retrieval must be no later than the
explicit cutoff, and cutoff must precede the first relevant saved kickoff.
An exact cutoff at kickoff is ineligible. The evidence and supplied-scenario
result retain the exact cutoff instant normalized to UTC. Distinct cutoff
instants identify distinct requests. Require a coherent scheduled period:
matchup IDs must be unique and no team may appear twice, including in
games unrelated to the requested pair. A future present-time admission
must verify the cutoff against its operational clock and current eligible
source. Historical as-of replay needs a distinct, authorized context. Missing projection, unknown kickoff
or permissions, empty starters, unverified or non-allow-ties rules, breaks in
identity, byes and placeholders, partial/completed periods, multiweek periods,
and postseason are outside this initial envelope. A saved pregame snapshot
does not establish that the same lineups remain current when viewed later.

**Execution and identity proposal.** Keep the production provisional
independent Normal generator and absolute path indices. Use the existing
fixed-lineup composition and weekly transition for full score precision,
binary64 summation, equality and supported tie handling. Reuse canonical
league scoring and outcome policy. Do not round for classification or infer
postseason tiebreaks. Add no second simulator. The internal supplied-scenario adapter already
runs through the existing partial-week draw projection, fixed lineup
composition and regular-week scorer. It returns one scenario outcome for
fixture verification. This path retains the authoritative whole-week
validation, so unsupported evidence elsewhere in that week may also
withhold a result. It does not certify that a supplied realization came
from a particular model, seed or absolute path index.

| Integration option | Disposition |
|---|---|
| Retain outcomes from scheduled season jobs | Current summaries lack the needed score and lineup identities. Retaining flexible season outcomes only works if every relevant path used exactly both saved lineups under the same scoring, source, model and cutoff. Treat this as a later optimization, after showing those conditions and approved retention. |
| Dedicated weekly result using existing execution | Preferred result boundary. Bind a weekly request to the frozen assignments and reuse the existing generator and first-week scorer with the existing coordinator, subject to further admission approval. Avoid full-horizon evaluation where no season decision is required. Reopening should read one exact retained weekly artifact. |
| Share draws across compatible jobs | Later, consume the same immutable realization once inside an already-authorized job if source, model, seed, absolute indices, scoring period and draw semantics are identical. Apply each consumer's own lineage and lineup checks. Different requests are not substitutes, and paired reuse cannot be counted as independent evidence. Persisting raw draws or increasing workload needs separate justification. |

For the eventual event-driven workflow, a verified pregame publication
can offer a bounded weekly request only under new approved admission
policy. Matchup, lineup, projection or game-state changes require
rechecking compatibility; a passed kickoff prevents new admission for
the pregame use case. Evaluate job budget and realized sharing benefit on
a pinned workload before linking it to publication. No scheduled season
job changes or event-triggered execution are included here.

A future retained weekly result must bind both assignments, source/cutoff, exact request and run IDs,
model/configuration and build, seed, path indices, ordered outcome counts,
coverage, precision and expiry. Earlier-source evidence can be labeled as
such if retained; it cannot be substituted for a selected current result.

**Precision proposal.** For one predeclared complete fixed budget, count
home win, away win and tie once per requested path and test that the counts
sum to the declared denominator. Withhold a result with missing, invalid,
duplicate or incomplete required path evidence; never rescale by completed
paths alone. Report counts and scope before claiming precision. Propose
simultaneous fixed-budget intervals for the three-event family with 95%
family confidence, and separately approve the weekly precision/display
threshold and any minimum exposure. Do not borrow the season-baseline or
paired-action achievement flag. Exact endpoint cases, sparse tie events and
numerical equality need independent tests. Repeated looks, adaptive stopping,
conditional scenarios and new inference need a separate accepted contract.

**Accuracy and presentation.** A simulation estimate is conditional on the
snapshot, frozen starters, scoring policy and provisional model, including
its independence assumption. Empirical calibration requires held-out,
representative pregame snapshots with actual outcomes, temporal leakage
controls, a fixed lineup/scoring convention, and analysis of mismatch when
real managers used different lineups. Evaluate three-class proper scores,
reliability and coverage (including rare ties), simple baseline comparisons
and uncertainty by scope. Freeze thresholds and cohorts before scoring.
Historical player projection calibration alone cannot validate matchup
probabilities. If accepted, Home and Matchups should reopen the exact same
result and display the evidence scope, as-of time, precision and model
limitations with an accessible unavailable state. No odds, risk labels,
automatic calculation, or new run type are part of this evidence checkpoint.

### Private retained weekly result increment

The private run mode binds the fixed lineup evidence, canonical source and
UTC cutoff to a versioned request containing the scoring/rules digest,
approved Normal configuration, build, seed and absolute path range.
Weekly request reconstruction verifies one saved snapshot bundle and uses it
for both lineup validations and the scoring-rules digest. The bundle is
local to that reconstruction.
The existing coordinator serializes admission and checks the latest source
under the snapshot write fence. Execution revalidates before drawing and
after scoring. Each path uses the existing Normal generator and
authoritative fixed-lineup regular-week composition; it does not simulate
season progression. The generator still produces its canonical full-horizon
score tuple to preserve existing scenario identity.

A dedicated private run store accepts only this run kind and cannot be
attached to application HTTP. One explicitly authorized attempt at a time
uses at most one worker, 128 paths and the smaller of 30 seconds or the
existing coordinator budget. Time and cancellation are cooperative at path
boundaries. The usual result store limits, expiry and terminal transitions
apply. Exact matching requests attach to a recorded attempt during its
retention lifetime. No consumer reopening, expired lookup or restart
automatically submits a replacement. Existing retention can purge an
attempt and its data. Corrupt, incomplete or wrong-identity payloads are
withheld. Before kickoff the retained result is labeled against the latest
saved source; after kickoff or a newer publication its exact identity may
still be reopened as historical while eligible for retention.

**Statistical proposal, pending independent approval.** For a predeclared
fixed budget of complete modeled paths, use Bonferroni simultaneous
Hoeffding intervals for the three Bernoulli event indicators. For event
count (k), denominator (n), and family error (0.05), clip
`k/n ± sqrt(log(120) / (2n))` to `[0, 1]`. This
controls family error under independent paths without requiring the
within-path indicators to be independent. It is conservative for rare
events: an observed zero or all-success count does not imply certainty.
Propose 1,000 fully accounted paths and maximum interval half-width of
0.05 as a starting evidence screen, subject to decision and calibration
review. The unapproved display would state modeled probabilities with
intervals and the frozen lineup assumptions. The 128-path private cap is
insufficient for that proposed screen. The retained artifact reports
precision pending independent review and does not store or display these
proposed intervals. No sequential looks, early precision stop, or
inheritance of season/paired precision are enabled.

Before widening this envelope, require a separately authorized pinned
host/workload comparison with startup, submit-to-retained, contention,
memory and deadline/cancellation observations. Then review authorized
delivery, worker-count equivalence if expanding beyond serial, and
held-out matchup calibration with stable absolute path replay. Current
saved-source eligibility is not verification of live ESPN locks.
There is no production route, scheduler, event-driven admission or UI
publication in this increment.

### Private delivery and fixed-budget review

The private coordinator's exact-request delivery query verifies retained
evidence through the existing reopen path. The request binds the league,
season, week, matchup, source digest, cutoff, scoring, saved lineups, model,
build, seed and absolute path range. The query returns a run reference,
completed-path count and pending precision review only after verification.
It exposes no win counts, probabilities or intervals. Current means the
saved source/build and pregame window qualify for this private lookup;
precision and empirical acceptance remain separate. Stale, superseded,
expired, unsupported, unavailable, pending and unverified reads carry
explicit reasons. No lookup creates a job, substitutes another run,
renews expiry, or changes public HTTP or browser routing. With no exact
attempt, reject an unsupported frozen identity first, then check the
pregame window, then the latest saved source. Only an eligible request
without an exact attempt reports no exact run. These statuses do not
assign a run ID or completed exposure.

For a fixed complete exposure n and independent Bernoulli indicators across
paths for each event, the Hoeffding tail bound plus a union bound over the
three events gives the review-only simultaneous 95% radius
sqrt(log(120)/(2*n)). Dependence among the three outcomes inside one path
is expected and does not invalidate that union bound. Home, away and tie
must partition exactly the same complete paths. At n=1,000 the radius is
0.04893, with interior full width about 0.09785 before clipping. A radius of
0.05 requires at least 958 paths; an interior width of 0.05 requires at
least 3,830. At the existing private ceiling of 128 paths the radius is
about 0.137. Zero observed ties retain a positive upper bound. An
authoritative structural impossibility, if established, needs its own
rule and must not be inferred from finite zero counts.

The built-in Normal generator uses a distinct absolute path coordinate
with fixed player/week coordinates and common seeds where reuse is
intentional. Replay, worker partitioning and scenario sharing preserve
identities. The fixed-budget bound still relies on a pseudorandom
independent-path modeling assumption. Source inspection and parity alone
cannot establish stochastic independence or empirical calibration. Never
combine repeated seeds/indices or count paired arms as extra exposure.
This review applies to a single fixed look, with no change to season or
paired/progressive inference.

Propose +/-0.05 radius as an initial coarse review threshold, contingent
on independent numerical approval, eligible delivery and representative
latency/resource review. Use complete requested exposure only. Keep rare
events labeled as unobserved at that exposure, distinguish a clipped bound
from model calibration, and withhold decision-grade claims for unresolved
differences. Manager-facing publication additionally requires held-out
matchup outcomes with predeclared scoring identity, calibration metrics,
tie coverage and source/lineup vintage. The private 128-path ceiling and
its current execution policy remain in force.

**Launch evidence separation.** The proposed prospective gate of 30 scored
CGL week groups cannot be satisfied before July 1, 2027. Review private
experimental display, overall predictive validation and specific tie-calibration
claims as distinct scopes; no successor publication policy is adopted here.
Keep complete fixed exposure and exact retained identity, positive bounds for
zero observed ties and explicit sampling-versus-predictive uncertainty.
Require an independently accepted, dependence-aware held-out protocol before
enrollment, with frozen coverage, comparators, decision thresholds and rare-tie
criteria. Any private provisional display, larger path budget or historical
replay needs its own applicable acceptance and authorization. Advance
deterministic lineup and supported decision work while this evidence is pending.

### Weekly probability policy review

**Recommendation for independent review.** Keep the current private weekly
result at level 1. Evaluate a narrow level 2 for one manager's pregame
fixed-lineup comparison only. The proposed 30 prospective scored CGL week
groups cannot accrue before July 1. A distinct, explicitly approved claim
would be needed at level 2. Leave the calibration gate for level 3 intact.
There is no authorization here to publish, increase exposure, run a study
or access a protected partition.

| Level | Evidence and permitted claim under the proposal |
|---|---|
| 1. Experimental | Private technical evidence only. Current delivery exposes exact identity, exposure and review status. No manager-facing probabilities. |
| 2. Provisional | Require a signed-off numerical method, precision threshold, compatible pregame inputs, complete fixed exposure, verified retained delivery, private authorization, host performance and a reviewed explanation. Present a conditional model estimate with interval, lineup assumptions, timestamp, provider, path count and explicit lack of predictive calibration. No claim of a reliable edge, elimination, calibrated tie risk or superior decision. Stop display on changed inputs, expired evidence, unsupported semantics or unmet precision. |
| 3. Empirically qualified | Additionally require a preregistered held-out cohort, independent evaluation, dependence-aware uncertainty, coverage and missingness, accepted calibration and comparator thresholds, rare-event limits and ongoing drift review. Scope approval by provider, scoring, task, population and horizon. Separate tie-specific claims when support is scarce. |

A level 2 decision must specify approved users, expiration, removal criteria,
minimum exposure, maximum radius, and the exact user-facing claim. Retain
the proposed simultaneous 0.05 radius as a study target. If the policy or
evidence fails, report an unavailable dimension, offer deterministic lineup
and feasibility comparisons and record a blocked launch requirement or
explicitly agreed fallback. Do not import this proposal into season,
championship, paired or progressive inference.

**What a decision must disclose**

| Uncertainty | Question and treatment |
|---|---|
| Simulation sampling | How precisely did these draws estimate the model's probabilities? Report complete independent path count and simultaneous interval scope. More paths can reduce this error. |
| Predictive model | Would a different dependence structure, role model or tail assumption change the conclusion? Compare predeclared alternatives under separate evidence grants. |
| Empirical calibration | Did forecast frequencies match settled pregame outcomes? Use prospective scoring with week-level dependence, coverage and comparator reporting. Repeated draws create no new observed games. |
| Inputs | Are projections, availability, lock state, scoring and lineups current and complete? Identify cutoff and changes. Withhold unsupported inputs. |
| Decision difference | How certain is the improvement over doing nothing? Measure paired differences on identical absolute scenarios and account for selection across alternatives. Do not subtract standalone interval endpoints. |

For a weekly win indicator, a paired difference takes values -1, 0 or 1.
Its variance equals the discordance probability minus the squared mean
difference. Common paths help when they reduce discordance. A marginal
interval for a single win rate cannot cover the paired difference by
assumption. Evaluate a predeclared paired method against an exhaustive
small-fixture oracle, including identical actions, rare reversals, ties and
multiple comparisons. Until accepted, show unresolved ordering. Exact legal
lineup deltas and deterministic scoring on supplied outcomes can answer
narrower questions now. Study simultaneous exact binomial bounds with a
family adjustment as an alternative to the distribution-free screen.
Numerical integration for an assumed continuous score difference would
require proof that the scoring, rounding, dependence and tie process match.
It cannot silently replace discrete matchup scoring.

#### Proposed fixed-exposure host study

[PR #309](https://github.com/tdkelley2001/fantasy_football/pull/309)
introduced the [128-path request and result limits](../src/fantasy_football/app/weekly_matchup_retained.py)
for one private serial attempt. The generator retains full-horizon work to
preserve identity. The effective deadline is the smaller of 30 seconds and
the coordinator budget, checked cooperatively at path boundaries. #323
removed repeated loading during preparation. No measured optimum or
calibration claim follows from these engineering limits. Changing the
constant alone would leave timing, retention, statistical and security
obligations unresolved.

1. Before execution, register a separate benchmark build and isolated
   stores, exact authorization, host, revision, model, eligible fixture
   digests, lineup/lock evidence, seeds, repetitions, stopping limits and
   primary metrics. Start with synthetic short and long horizons, large
   player pools and tied/rare-event oracles. Use authentic evidence only
   with separate approval. Never bypass production admission.
2. Subject to explicit benchmark authorization, compare 128, 512, 1,000
   and 4,000 complete serial paths. Approximate proposed simultaneous radii
   are 0.137, 0.0684, 0.0489 and 0.0245. Compare matching prefixes for
   identity only. Evaluate separately registered fixed exposures without
   pooling overlapping paths, selecting the best seed or stopping for
   favorable precision. Record failure at the current deadline. Larger
   time or memory budgets and additional workers need separate review.
3. Predeclare cold and warm runs, idle and foreground contention, and
   repeated cancellations. Measure submit-to-retained latency and phase
   costs, peak process-tree memory, storage, health/progress p95, queue
   fairness, cancellation latency, exact path accounting, restart and
   reopening. Require reference equality and no partial result on timeout.
   Report failed attempts, sample counts and all
   [operational gates](VALIDATION.md#exact-operational-and-retention-obligations),
   including representative health/progress p95 below 100 ms.
4. Recommend the smallest exposure meeting both reviewed precision and
   operational limits across required workloads, or record no qualifying
   setting. Require separate acceptance of the path limit, presentation,
   empirical claims and release. Preserve WR-008/019/021/025.

## 5. Waiver & Trade Intelligence

**Scope and reuse.** Start with Transactions, deterministic discovery, existing legal candidate generation, exact finite-score ordering, unresolved valuation handling, paired evidence and retained compare. Distinguish free-agent execution, conditional waivers, trade merits and manager decisions. Define objectives, constraints and comparison baselines before altering ranks. Only extend replacement value or position/roster strategies on accepted outcomes and approved contracts. Keep source-verified overflow and strict transaction admission rules.

**Deliverables.** Reuse the focused acquisition and exact saved decisions merged in #321/#322. The launch target is a proactive, manager-specific list of useful waiver/FA moves, plausible trades and bounded sequences, alongside manager-directed search and an editable manual mixed-action scenario builder. The existing advanced search provides bounded single/mixed/chain action families; Trade Lab supports sequential transfers but is not a complete mixed manual editor. First deliver acquisition discovery, then trade plausibility using both-team impact, roster needs/depth, player value, replacement access and competitive situation, then mixed-action planning. The score, screen and candidate universe must be scoped and reviewed; do not predict acceptance. Explain the exact legal move/order, current-week and ROS/championship impacts as supported, claim/timing/destination assumptions, proposed versus completion actions, ranking, coverage, achieved precision and freshness independently. Unresolved ordering provides no best-move recommendation. Keep unverified manual-trade precision explicit.

**Automatic and manual delivery.** Develop event-driven and scheduled suggestions with approved source compatibility and material-change, exact reuse, admission, prioritization, retention, resource and cancellation policies. Passive result observation does not submit jobs; explicit manual exploration remains available. Broader trade shapes, multiple acquisitions and mixed plans require verified intermediate legality and identity and a reviewed evaluation/ranking contract. No real ESPN execution or speculative future dynamic trades. Preserve existing primary/secondary objectives until approved changes.

**Acceptance and exit.** Reconcile candidate universe, timing, ownership, locks, roster validity, and completed-state identity against a tractable exhaustive oracle. Verify both paired directions, shared-state reuse, incomplete and inconclusive output, and historical retention/reopening. Validate ordering and decision quality with independent held-out or exact evidence rather than acquisition count, point projection or a single modeled uplift. Hit the approved bounded latency objective or show a truthfully asynchronous expectation. One legal acquisition and one eligible trade are the initial acceptance floor. For the broader launch target, verify each supported proactive discovery family and manual mixed-plan journey against exact finite reference cases, including blocked/stale/unresolved states and read-only reopening; test event/scheduled admission only within separately authorized policy and representative budgets. Record uncovered families and unmet launch criteria explicitly. Backlog: WR-008/017/018/025, enhanced drop valuation, WR-027.

## 6. Playoff & League Intelligence

**Scope and reuse.** Extend existing Playoff Race, League Overview, Matchups and Rooting Guide with authoritative postseason rules, observed comparisons and independently verified joint scenarios. Reuse verified bracket structure, exact placement outcomes and source-linked evidence. Define seed, bye, advancement, championship, official consolation, elimination and conditional event semantics per league. Define all-play, power and schedule strength before mixing observed form with predictive strength.

**Deliverables.** First deliver supported seed/bye and bracket path summaries, then bounded scenario/conditional probabilities and a truthful Rooting Guide. Track scenario denominators, dropped or unsupported conditioning mass, independence assumptions and provenance. Add documented observed schedule and predictive ranking views separately. Progress descriptive statistics, historical browsing, team/manager analysis, lineup efficiency, draft/transaction effectiveness, recaps and CGL Game of the Week independently where data and definitions permit; do not wait on a new forecasting model for factual statistics. Retain forecast history and replay only under approved path/vintage retention.

**Acceptance and exit.** Check mass conservation, impossible and zero-support events, observed advancement, tied seeds, differing formats and correct total/conditional denominators against exact small leagues or independent references. Reproduce path-consistent conditional probabilities under frozen seeds and compare sensitivity/sample sufficiency. Distinguish deterministic projected bracket, unconditional forecast and conditional scenario. A sampled zero cannot prove elimination. Exit when supported outputs and unsupported cases agree across shared views and approved ranking/scenario scope meets independent validation. Backlog: WR-013/015/025/027, competitive-status handling and historical trajectory obligations.

## 7. Integrated Intelligence Acceptance

**Scope and deliverables.** Pin one candidate and run the end-to-end weekly and draft-to-season journeys using authorized representative evidence. Include complete live-board rehearsals, exact roster reconciliation, correction/restart and recovery, direct API access controls and private analysis isolation for the approved single-manager scope. Automated mock simulations are optional. Complete the multi-manager privacy/access and contention scenarios before expanding beyond the approved scope, not as a precondition for the single-manager launch. Verify refresh and freshness, weekly matchup and lineup, transaction readiness, shared forecasts and scenario rendering, historical continuity, Settings and exact retained run reopening. Include browser performance, accessible mobile/desktop states, legacy routes, cancellation/retention/recovery and reproducible provenance. Reuse Package 8 integration fixtures and all accepted numerical, accessibility and source evidence that applies.

**Acceptance and exit.** Supply an accepted/blocked matrix per package across real and synthetic evidence. Attach exact revision, source cutoff, model/configuration, sample counts/coverage/precision, measured end-to-end and operating limits, independent run/source/path parity and failed cases. Use no hidden execution on passive routes and verify inherited privacy/security and existing release obligations. Confirm integrity under restart and no unsupported claims. Record dispositions for unresolved items without renumbering or erasing them. After independent and owner acceptance of supported scope, repeat the project/branch/backlog and strategic closeout review and reassess the remaining roadmap. This review does not close formal release, public Record Book replacement, hosting or broader access.

## Repository and deferred decisions

The five-PR integration closed at `322059dc1808e9407dcda30d49c79aeb5b38a427`. Follow the [2027 milestone targets](MASTER_PLAN.md#delivery-sequence-and-release). Redesign acceptance and offline R1-R6A do not establish operational release. Superseded draft #259 was closed in favor of merged #258/#260. Fork drafts #1/#2 require net-patch disposition. Preserve active previews, original/copy data and December 15 capture. Verify ancestry plus tree or net patch equivalence before pruning squash history; preserve unknown or unmerged work. Address proposed removals only within the [repository maintenance item](BACKLOG.md#repository-maintenance-and-cleanup). Existing accessibility follow-up WR-028 stays open. Do not schedule repetitive repository audits during implementation.

Owner decisions for package authorizations include the workload cap, stale/expiry/retention and publication policy, authorized live evidence and resources, benchmark splits and promotion envelope, matchup/transaction objectives and supported conditional scope, and eventually the host/access, historical migration and season readiness boundaries. Reliable refresh and one defensible targeted decision take precedence over widening the interface or conditioning claims just to meet a package name.
