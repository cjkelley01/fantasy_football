# Package 2 strategic performance reassessment

**Proposed for independent review.** Package 2 targets measured product and operational bottlenecks while Package 3 proceeds through bounded research. The existing [performance roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md) preserves experiment receipts, dispositions and rollback requirements. [WR-008](BACKLOG.md#simulation-performance-evaluation) owns performance acceptance. [VALIDATION](VALIDATION.md) and [METHODOLOGY](METHODOLOGY.md) govern correctness, precision and decision validity.

## 1. Parallel scalability and current resource envelope

The production background policy permits one active run and eight pending requests. Its default per-run and total engine budgets are both two workers. Baseline dispatch selects at most two workers and can run serially when the largest precision batch fits one ten-path task. The executor accepts explicit worker and chunk settings within applicable admission limits. The baseline bounds in-flight work to its worker budget. Baseline admission caps the request at 10,000 paths, with the applicable precision configuration governing actual completion. Worker participation depends on dispatch and job size. [Background policy and dispatch](../src/fantasy_football/app/background.py) · [Parallel executor](../src/fantasy_football/monte_carlo_parallel.py)

Windows uses spawned processes. Each worker receives serialized job inputs, prepares a local workspace and can reuse it across chunks and in-job precision checks. Ordered aggregation checks absolute path indices. The established route tears down the pool at the end of the executor lifetime. The inline spawn route remains the default. The lightweight handoff experiment remains disabled. Small workloads can finish before all initialized workers receive work. Cancellation capabilities vary by route. Automatic baselines pass a cooperative stop callback, while ordinary baseline execution does not use that callback. Recovery must respect the existing lifecycle and retained-result contracts. [Technical reference](TECHNICAL_REFERENCE.md)

Read-only inspection of the development desktop found 8 physical cores, 16 logical CPUs, 16 CPUs in the current process affinity, 32 GiB installed, 31.30 GiB OS-visible and about 16.08 GiB available at inspection. Available memory and competing load vary. The representative control used two workers, completed 510 and 490 paths respectively, and consumed 66.56 summed worker CPU seconds against 66.90 summed task wall seconds. That supports high CPU utilization during tasks and roughly balanced completion for that run. It leaves launch, idle gaps, serial parent work and higher-count scaling unproven.

The representative sampler observed about 570–572 MiB parent RSS and about 326 MiB aggregate child RSS, with about 812 MiB peak process-tree RSS. An older one-versus-two-worker measurement added about 188 MiB to peak tree RSS. Neither isolates worker-private memory. RSS can count shared pages multiple times, while concurrent peaks differ from the sum of independent peaks. The 1,536 MiB watchdog was an approved diagnostic stop threshold. ProcessPoolExecutor does not enforce that threshold as a resident-memory cap. Production admission uses worker, queue, path and other job/store limits. Any higher budget needs explicit resource approval, including a desktop-headroom and cleanup assessment.

| Reference worker configuration | Ideal 10,000-path elapsed | Conservative elapsed | Illustrative tree RSS |
| --- | ---: | ---: | ---: |
| 2 | 344 s | 344 s anchor | 0.79 GiB observed at 1,000 paths |
| 4 | 175 s | 205–247 s | 1.19 GiB |
| 6 | 119 s | 139–167 s | 1.51 GiB |
| 8 | 91 s | 106–127 s | 1.83 GiB |

The model holds about 6.4 seconds of observed non-steady time fixed and extrapolates 10,000 paths from 29.66 steady paths/s at two workers. Ideal scaling assigns a constant amount of work to each worker. The conservative range assumes 70–85% of ideal throughput beyond two workers. Memory is a sensitivity estimate using 570 MiB parent plus 163 MiB per child, without allowances for path count, larger retained payloads, transient transfers or extra preparation. These are estimates, with no claim that the default route supports higher counts or that eight workers would be safe. Spawn serialization and imports, duplicated caches, SMT, memory bandwidth, chunk tails and aggregation can all reduce scaling. Eight physical cores could put 120 seconds within reach under favorable conditions. Even the idealized 60-second result would require roughly 13 equivalent workers under this model. Neither 20–30 seconds nor 5–10 seconds has a scaling-only case on present evidence.

Keep resource profiles distinct. Interactive reads should stay responsive under a background job and short analyses should be judged on enqueue and completion latency. Background forecasts should be judged on steady throughput, resource headroom and readiness for delivery. Development comparisons need isolated stores, pinned configuration and cleanup evidence. Hosted operation needs its own concurrency, isolation, admission, capacity and operating-cost decisions.

## 2. Consolidated evidence and dispositions

| Evidence | Result and disposition |
| --- | --- |
| Historical frozen Week 13 | On the older reference revision, 1,000 paths took 59.99/32.72 s engine and 63.04/35.82 s submit-to-retained for one/two children. Older two-child 5,000 and 10,000 retained runs took 157.77 and 301.23 s. At 10,000, the widest reported interval was 1.843 percentage points and 104 of 224 met target. At 1,000, the widest was 5.794 points and none met target. These results are revision- and workload-specific. |
| Accepted integrated comparison | Baseline `402aca0` versus `481be0c83fa3d52c720906403f5625de02106115`. Two matched orderings yielded exact parity and 3.6–11.9% lower engine time for 1,000 paths. Two serial 25-matched-path add/drop comparisons demonstrated no latency gain. No representative tail latency or formal precision acceptance. |
| Subsequent representative control and attribution | Week 13 at `4ad0bd8ed63d33e7e50443d657be7c3e04d19518`, 14 teams, 1,064 players, 6,384 player-weeks and 232 roster rows. Two-worker control was 36.814 s engine, 40.020 s retained, 33.654 s steady and 29.66 steady paths/s. Instrumented execution was 29.610 s engine and 32.532 s retained in fixed order, so instrumentation overhead and run-order effects are unresolved. |
| Accepted exact structural changes | Preserve multi-IR import reduction, matched serial Normal scenario reuse, immutable weekly acquisition preparation, incremental IR-trial materialization and generated score-index preparation (#275, #277–280). Their gains vary by scope and activation frequency. The Decimal-context regression correction (#276) and preserved upstream fingerprint assertion are separate from throughput evidence. |
| Default-off Python experiments | Indexed acquisition/scoring, persistent indexes and immutable buffers (#285–287), and worker-local proof reuse (#289) remain separate from production measurements. Increment 1 delivered about 1.7–1.8% in the high-reuse acquisition case. Increment 2 did not repeatably accelerate divergent trajectories. Fork and key work accounted for about 0.3% in the divergent attribution. #293 improved short, high-reuse cold cases by about 24–28%, with an ordinary regression and variable worker participation. Preserve inline rollback. Startup workstream closed. |
| Deferred positive evidence | Source-bound roster-row reuse at recoverable `8b70d90e981b66ce7c7dc9f0fde2328d75c92878` reduced retained time about 4.14% and 8.13% in the two orderings, about 6.14% combined. One pair fell below the 5% gate and ordinary-workload acceptance remains open. Preserve privately and keep unpromoted. |
| Closed experiments | #273 occupancy change and #284 persistent IR window were closed. Numba lineup and valuation-only dispatch, fixed-roster native performance promotion and the Rust/Python weekly callback model did not establish a meaningful workflow benefit. Preserve compiled feasibility and differential fixtures. Postseason routing was below the implementation gate. Decision templates, week-stage batching and cached application optimization found no additional supported decision-work elimination in the frozen workloads. Preserve the constructed convergence case and prior-drop counterexample. |
| Scenario and manager attribution | Isolated scenario comparisons established exact outputs without a material demonstrated improvement. The largest scenario figure was an attributable category, not removable time. Manager release and IR hypotheses are deferred as described below. |

Evidence details and private-receipt references remain in the [performance roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md) and [accepted checkpoint](VALIDATION.md#package-2-consolidated-checkpoint). Synthetic results demonstrate behavior within their fixtures. Heavily cached fixtures, including the 98.4% acquisition crossover, underrepresent the representative 25.6% weekly hit rate. Savings from different baselines, overlapping timers and different output envelopes should not be summed.

### Manager release and IR closure

The accepted representative prefix completed 128/128 paths with 8.967 s engine time, 12.689 s submit-to-retained and 812.9 MiB peak tree RSS. Ordered paths and scenarios matched the saved prefix. Exact reopening, SQLite and snapshot integrity, and worker cleanup passed. Twelve source-bound replay windows matched resulting states, ordered ledgers, acquisition decisions and captured trial and valuation evidence.

The replays included neither overflow nor incomplete windows. Retained-prefix comparison alone gives no intermediate-state parity. Transaction activity was heavier than the full reference and cache hits were 21.4% versus 25.6%. Summed instrumented worker intervals do not establish elapsed-time savings. Precision remained unmet. All three manager release and IR hypotheses remain deferred, with no follow-up implementation or diagnostics proposed.

## 3. Architecture and remaining recurring costs

Canonical validation and admission remain Python-owned. Preparation establishes source, model and policy bindings. Each independent path draws its absolute-index scenario and executes weekly state transitions, lineup assignment, scoring, standings and postseason. Worker-local caches share immutable preparation and reuse proven equal transitions. Path-specific roster, ownership, waiver priority, counters, evidence and ledgers remain isolated. Compact/indexed execution experiments retain reference boundaries and mode-isolated caches. Ordered validated path summaries flow back for aggregation, stopping and retained serialization. Result retention and publication preserve exact run and source identities.

About 53 seconds of attributed recurring worker CPU were measured. Scenario generation and identity accounted for 15.61 s (29.5%), materialization and validation 13.23 s (25.0%), and manager release/IR 10.05 s (19.0%). Their combined 73.4% describes work inspected. Optimizable work is a subset, and moving work can add preparation, validation or memory elsewhere. Solver plus horizon valuation represented about 1.2% in this workload. Large regular jobs amortize cold start. Short jobs feel startup, transfer and retention disproportionately. Heavy divergent decisions can alter that mix. Future analysis should separately account for scoring, standings/postseason, evidence, result transport, aggregation and shutdown using exclusive stage attribution and parent critical-path timing whenever a concrete opportunity justifies measurement.

Current evidence supports evaluating capacity and workload coordination before another engine implementation. Source-bounded preparation, provenance-bound immutable reuse and fewer materializations remain defensible when a demonstrated high-frequency caller can eliminate material work. Cache reuse requires exact equality where decision inputs differ, including prior-drop history. Shared immutable scenarios may help compatible matched arms within existing contracts. Cache-hit forking, generic state caches, native replacement, per-week callbacks, decision templates and new execution layers lack a current implementation case. Keep the independent authoritative route and exact tests for ordering, provenance, arithmetic, checkpoint/replay, multiple workers, failures, cancellation and cleanup.

## 4. Product computation requirements

The following matrix uses **source** for the exact validated snapshot or archive revision and **run** for source plus canonical request, model/policy, build and sampling/checkpoint identity as applicable. Compatibility must be checked before reuse. Frequency is a proposed usage profile.

| Workflow and availability | Inputs, identity, freshness and precision | Trigger, reuse and deduplication | Preliminary, recovery and latency |
| --- | --- | --- | --- |
| Home/Overview, supported | Selected manager and week, source facts, eligible shared forecast and exact saved analyses. Current observations and earlier evidence stay explicitly distinct. Forecast precision follows the eligible run. | Frequent page read; use current compatible retained evidence, sharing forecast lookup with Playoff Race. Passive visits submit no work. | Display stale, unavailable and preliminary separately. Read recovery can retry exact lookup. Fast useful page and retained read. |
| Playoff/championship odds, supported retained read | Admitted source, postseason rules, model and run identity; current eligible source for current claims and labeled earlier evidence. Existing precision and coverage. | Frequent reads, one shared compatible baseline per eligibility identity; automatic refresh-driven production remains gated. | Preliminary estimates can disclose unmet precision. Bounded job, progress, authorized cancellation and exact result reopening. Forecast engine objectives apply. |
| Seed/bye probabilities and advanced bracket paths, gated | Verified structure and explicit model outputs with new metric/precision contracts. Exact retained path identity for replay or conditional analysis. | Potentially share baseline paths after contract approval. Same request may deduplicate; realized fixtures and deterministic projections are separate. | Keep unavailable without outputs. Eligible interim results require reviewed uncertainty. Read fast, compute asynchronously if supported. |
| Weekly matchup probabilities, gated | Exact week, roster, locks, projections and compatible evidence plus approved probability and precision contract. | Likely frequent during lineup decisions. Reuse only compatible evidence; match explicitly submitted or eventually approved scheduled requests. | Preliminary coverage and uncertainty require approval. Source changes invalidate current claims; exact reopen and bounded cancellation. Asynchronous compute, fast lookup. |
| Waivers/add-drop, supported where eligible | Source, legal move and timing, aligned baseline/alternative, exact matched paths and coverage/ranking semantics. Freshness matters before locks. | User-driven and potentially repeated around deadlines. Deduplicate exact jobs and reopen results. Compatible comparison only within existing contract. | Disclose inconclusive and incomplete evidence; partial results do not justify recommendation. Preserve accepted run on interrupts, cancel where supported. Track matched-path latency separately. |
| Trades, supported where eligible | Both rosters, ordered steps, timing, policy, exact candidate and outcome identity. Matched precision and search coverage as applicable. | Episodic explicit jobs. Reuse exact results; compatible comparisons only. | Progress and blocked/incomplete states matter more than immediate estimates. Recover original run ID, preserve supported explicit cancellation. Heavier searches asynchronous. |
| Custom scenarios, partially supported | Explicit assumptions and source, scenario/request identity and deterministic configuration. Conditional probabilities require approved model and epistemic scope. | On demand, deduplicate exact experiments, reuse retained result; keep manual runs isolated from shared publication. | Label deterministic outcomes; progress and exact resume/reopen where supported. Conditional preliminary inference remains gated. |
| Season Archive/Record Book, supported completed-reader scope | Historical scope, source revision and verified identity mappings; exact records require complete applicable coverage. | Repeated reads at low write frequency. Reuse historical results under immutable year/source identity. | Partial saved results may be visible with disclosure. Missing completeness withholds aggregates. Fast independent reads. |
| Other intelligence, mixed/gated | Verified inputs and approved estimands for positional strength, power rankings, schedule strength, projections and rooting impacts. Descriptive and predictive identities stay separate. | Reuse observed summaries and approved shared computations. Refresh or explicit requests depend on future contracts. | Withhold unsupported analytics. Require uncertainty, recovery and workflow-specific cost gates before delivery. |

## 5. Coordination and precision

Build any future coordinator around existing exact request admission, deduplication and retained queries. A newly published, verified compatible source can become a trigger only after Package 1 lifecycle authorization. Interactive requests should remain explicit and retain their own identity and manager context. Multiple views should resolve the same eligible shared forecast. Requests with different source, policy, mode, model, assumptions, path or relevant build cannot collapse into one job. Publication should recheck compatibility with the intended active source. Older evidence can remain exact and reopenable with stale or earlier labels. Preserve manual-run isolation and never substitute another retained result for an exact missing ID.

If authorized later, distinguish interactive and background queue budgets before introducing priority or concurrency. Track queued, preparing, executing, checkpointed, cancellation requested, completed and failed states as supported. Existing service recovery can mark interrupted jobs. Durable automatic continuation, automatic retries, proactive refinement and preemption require separate lifecycle designs. They must validate identity across restart, bound time/memory and preserve already committed results. Concurrent read responsiveness, worker teardown, lease recovery and expiration are explicit acceptance checks.

The current precision route evaluates approved checkpoints and can stop on the existing precision criteria or expose unmet targets at its budget. The checkpoint-capable core can resume a validated contiguous prefix with matching source, model, build, precision and execution identity. This capability does not establish that the service durably schedules continuation or publishes intermediate retained results. Existing eligible completed forecasts with unmet targets can be labeled preliminary. Any future progressive delivery must distinguish current observations, first eligible preliminary evidence, complete execution and precision achieved. Only verified compatible absolute indexed paths can extend a prefix. Avoid reseeding, duplicate paths, less stringent targets and silently mixing incompatible results. Optional stopping, selection-aware paired inference, repeated coverage and adaptive refinement remain under WR-025 and governing validation. Keep expiry and publication semantics explicit. [Methodology](METHODOLOGY.md) · [Validation](VALIDATION.md) · [Technical reference](TECHNICAL_REFERENCE.md)

## Event-driven refresh and computation coordination

FantasyOS should maintain useful analytical results throughout the week. Scheduled checks remain valuable for reconciliation and missed events. Package 1 owns source polling, success and failure reporting, validation, immutable snapshot publication and unattended ingestion-to-delivery acceptance. Package 2 owns how the computation service decides what can reuse an exact result, what needs new work and how to schedule it within approved resources. Package 1 operational acceptance remains open. Package 3 has separate scientific and promotion gates.

The merged R1-R6A scope covers offline settlement, supervised publication and
recovery, verified-pair comparison, read-only transaction freshness, and an
advisory shared-baseline decision. Authentic saved observations establish
source facts. Positive publication-pair and admission verification remains
synthetic. R6A grants no execution authority. The sequence below is proposed
and requires separate approval for automation, durable intents, admission,
scheduling and delivery. [Current readiness](AUTOMATED_REFRESH_READINESS.md#r6a-advisory-baseline-admission)

1. Poll or retrieve source evidence on an approved cadence, preserving timestamps, roles and raw digests. A successful check can confirm the existing facts.
2. Validate and publish an immutable snapshot through the existing source authority. Missing, delayed or contradictory evidence leaves the last valid snapshot intact and records the verification limitation.
3. Compare supported dependency inputs between validated snapshots and classify material changes. A fresh retrieval alone need not change an analytical input.
4. Re-evaluate each affected result's eligibility and freshness separately. Existing retained results remain linked to their original source. Reuse across a new publication requires an approved exact compatibility contract. Otherwise retain the old result as earlier evidence.
5. Schedule eligible work only when the input change, workflow priority and resource budget justify it. Retry, continuation and cancellation follow their own lifecycle and identity rules.
6. Independently verify source, request and provenance before publishing. A completed earlier result can remain reopenable while the latest eligible forecast is pending.

In the matrix, **reassess** means check model dependencies, source permissions and exact current-result eligibility. Recompute only when relevant inputs changed, the mode supports them and a current result is needed. Other workflows can keep their historical evidence and compatible results. Weekly matchup and seeding probabilities remain gated.

| Validated event | Forecasts and matchup probabilities | Waiver/free-agent, trade and roster analysis | Observed standings and history |
| --- | --- | --- | --- |
| Completed acquisitions/drops, processed waivers or processed trades | Reassess playoff, seeding and title paths and affected weekly matchup inputs for changed ownership, future lineups, availability or priorities. | Reassess legality, roster capacity, player pool, waivers, affected alternatives and comparisons. Verify committed ownership and counters before using them. | Update transaction and roster facts. Recompute settled records only if reconciled scores/results changed. |
| Accepted but pending trade | Retain confirmed roster authority. Reassess only an approved model that explicitly uses verified pending commitments. | Display pending timing/status. Re-evaluate an affected authorization, hold or hypothetical only when an existing rule gives pending status that effect. | Preserve played results, and disclose pending activity separately. |
| Starting lineup edits, IR placement/activation | Reassess active-lineup, roster, eligibility and lock inputs in models that consume them. An unlocked observed lineup edit alone may leave projection-aligned modeled inputs unchanged. | Reassess affected feasibility, reserve permissions and roster recommendations. | Preserve records unless official scoring changed. |
| Imported league settings | Reassess scoring, playoff, seeding, schedule and other rules used by the model. Withhold results for unsupported rules. | Recheck legality, timing, capacity, eligibility and scoring assumptions. | Reconcile affected seasons/periods only with authoritative rules and records. |
| Injury designation, player availability/status or projection revisions | Reassess affected projection or participation assumptions, across current and remaining weeks as applicable. | Recheck availability, eligible assignments and valuation inputs. | Preserve settled results except when source evidence authorizes a correction. |
| Pregame status, game starts and locks | Preserve verified pregame captures. Distinguish active weekly admission and known locks from unchanged future-season assumptions. | Recheck current move eligibility and affected baseline/alternative compatibility. | Display supported game states with source timestamps. |
| Live scoring, game or slate completion | Reassess actual and remaining uncertainty only under approved partial-week authority. Game/slate completion does not establish fantasy settlement. | Refresh observed player evidence and lock status. Withhold unsupported live counterfactuals or gains. | Display verified partial/final score status at the correct scope. |
| Fantasy matchup completion, weekly finalization, stat corrections | Reconcile exact results, standings, advancement and relevant downstream scenarios before refresh. Identify revisions by source evidence, with no inferred cause. | Recheck the active week and any assumptions or comparison baselines affected by revised facts. | Update only verified official scores, statuses and records. Preserve earlier source revisions and historical scope. |

The existing opt-in automatic baseline hook already retains the latest pending publication and requests cancellation of superseded automatic work. Manual work remains isolated. This is a starting point for future coordination. Durable, dependency-aware event processing and selective cancellation still need approval and validation.

Propose consolidating events by exact source scope and affected dependency group using configurable debounce and maximum refresh delay. Suppress only identical analytical requests. Consider one replaceable latest pending automatic forecast per scope while a job runs. Revalidate it before admission, retain explicit/manual jobs independently, and preserve the reason and age of pending compute. Let running forecasts finish when still useful or close to completion. Cancel selectively through existing safe controls when the result has lost its intended use and replacement can proceed. A deadline, bounded queue and service priority rules should protect interactive work and prevent repeated forecast restarts or indefinite starvation. Recover queued work and verified checkpoints only under reviewed durability and cancellation contracts. Reconcile on an approved schedule when events are missed, with no unbounded queue of obsolete runs.

Game-day policy should preserve the existing pregame evidence requirement and distinguish pregame, active games, completed slates, fantasy completion and official weekly settlement. Live model runs require validated actual scores, verified locks and lineups, remaining uncertain player outcomes, completed game evidence, corrections and consistent standings/postseason treatment. Withhold unsupported outputs when score or lock authority is incomplete, a correction conflicts, or the remainder model or postseason rules are unsupported. WR-010, conditional remaining-performance research and the existing partial-week contracts remain open where applicable. This requirement introduces no live methodology. [Source authority](DATA.md) · [Model boundaries](METHODOLOGY.md) · [Validation](VALIDATION.md)

Expose last verified source observation, latest validated snapshot, displayed forecast source, last successful computation, queued reason, current execution status, completed paths, coverage and precision. Label current, earlier/stale and preliminary states independently. An eligible current result may still have unmet precision. An earlier precise forecast remains earlier. Deployment review should measure qualifying-event-to-publication latency and idle/background tail responsiveness separately for the mini PC. Polling intervals, debounce, maximum delay, priority and resource profiles remain proposals until deployment evidence and approvals are available.

## 6. Proposed workstreams and gates

| Workstream | Deliverable and completion condition |
| --- | --- |
| 2A Exact engine efficiency | Preserve accepted work, default-off rollback and archived negatives. Reopen a candidate only with new material evidence, clear exactness invariants and a bounded comparator. |
| 2B Parallel scalability, first | Calibrate the current one/two-worker slope and marginal memory. Document cold/steady behavior, lifecycle and desktop headroom. Return for resource review before any higher-count assessment. |
| 2C Computation lifecycle and coordination | Specify compatibility, ownership, deduplication, progress, stale-result behavior and foreground/background resource boundaries using the existing service. Operational scheduling and automated recovery need separate Package 1 approval and validation. |
| 2D Precision and progressive results | Audit supported checkpoint and publication contracts. Require statistical and lifecycle review for early publication or adaptive refinement. Preserve WR-025 and current criteria. |
| 2E Integrated acceptance | Verify representative forecast and explicit interactive paths, cold and steady, with exact retained parity, coverage, precision, memory, scale, cancellation and lifecycle accounted for separately. Release remains gated. |

Retain the under-120-second milestone, under-60-second engineering objective, 20–30-second ambitious objective and 5–10-second stretch for 10,000 complete engine paths. Report engine, first eligible result, submit-to-retained and time to precision satisfaction separately. The existing standalone acquisition objective is p95 at or under 20 seconds for 64 matched paths on representative evidence. Preserve that objective and the distinct service responsiveness requirements. Proposed product review targets are p95 ≤500 ms for a warm retained lookup or enqueue acknowledgement, and p95 ≤2 s to useful saved-evidence UI at the reference desktop, measured separately under idle and one admitted background run. These proposals need defined samples and review. Heavy trades and hypothetical searches need progress and recovery budgets before any completion SLA. Background delivery needs an agreed settlement-to-publication window and must measure source readiness, refresh, compute and retention independently. An unavailable or insufficiently precise result remains visible as such.

Package 1's accepted captures and saved-evidence proof do not establish unattended refresh-to-forecast operation. Package 2C can specify interfaces in parallel; automatic triggers, publication, lifecycle recovery and operational acceptance remain separate. Keep Package 3 paused. For later review, a defensible dependency is a repeatable exact baseline and backtest execution envelope with bounded resources and chronological source controls. Full hosted coordination, 10,000-path stretch work and every Package 2 milestone need not automatically precede independent projection research if the product owner approves a narrower dependency. Projection or analytical methodology changes are outside this review.

## January 2027 private deployment

The planned host is the KAMRUI AK1 Plus mini PC (ASIN `B099KSJN8P`). The reported configuration is an Intel Celeron N5095 (Jasper Lake, four cores/four threads, 2.0 GHz base, up to 2.9 GHz burst, 15 W processor TDP), 16 GB RAM, 256 GB SSD, gigabit Ethernet and integrated Intel UHD graphics. Confirm the actual hardware, usable storage, operating system and Python environment on arrival. The eight-core development desktop supplies engineering evidence only. Different per-core speed, cooling and sustained power make desktop scaling estimates unsuitable as deployment forecasts. Future commercial capacity and distributed execution remain separate planning decisions. [Reported configuration](https://www.amazon.com/dp/B099KSJN8P)

| Profile | Provisional mini PC budget | Assessment |
| --- | --- | --- |
| Normal hosting | No active simulation | Establish API, database, disk and memory baselines. |
| Interactive analysis | One or two simulation workers | Preserve capacity for API, database, ingestion, projections and operating system. Measure contention under an admitted background job or queue. |
| Background forecast | Two or three simulation workers | Prefer approved off-peak scheduling and immediately available compatible retained reads. Verify sustained throughput and cooling. |
| Dedicated benchmark | Up to four workers | Requires separate approval. Measure the scaling curve and resource ceiling; do not infer a production setting. |

These profiles do not change current limits or authorize concurrent runs. A separately approved January acceptance test should pin the environment, source and model, verify exact ordered and retained parity across environments, and measure cold, warm and sustained behavior at individually approved worker counts. Verify thermals and throttling, memory/available headroom, database and retention growth, disk I/O, concurrent API read and acknowledgement tails, background/interactive allocation, cancellation, process cleanup and durable restart behavior. Document any unsupported recovery route and leave its operational gate open. Run this protocol only after the host is available and approval is granted.

Private deployment readiness depends on responsive manager workflows and reliable access to compatible retained evidence. The 120- and 60-second full-season objectives remain long-term engineering goals. Longer background runs are acceptable within an approved delivery window when compatible retained results can be read immediately. Prioritize exact precomputation, compatibility-checked reuse, exact request deduplication, resource coordination and statistically reviewed progressive analysis. Queue or defer competing compute under existing limits. Passive reads and identical requests should not create redundant jobs.

| Interactive workflow | Deployment performance criterion for review | Precision and coverage acceptance |
| --- | --- | --- |
| Waiver evaluation | Measure warm candidate browsing and exact retained retrieval separately from enqueue, queue delay, first eligible evidence and complete search. Propose p95 ≤500 ms for warm retained reads and enqueue acknowledgement. Set the search completion budget against waiver deadlines and declared candidate coverage on this host. | Apply existing paired uncertainty, candidate eligibility and coverage rules. Ranking requires authorized precision and coverage; partial or inconclusive evidence remains labeled. |
| Free-agent add/drop | Same read/acknowledgement objective. Keep the existing p95 ≤20 s engineering objective for 64 representative matched paths. Measure it separately from actual time to an eligible result and from completion during contention. Review a mini PC completion budget after measurement. | Use exact matched arms and current paired uncertainty. Report achieved precision and coverage independently of path count and latency. |
| Trade analysis | Same read/acknowledgement objective. Track direct exact retained reopen, explicit evaluation latency, time to first useful status, queueing and completion separately for supported single- and multi-step workloads. Review workload-specific completion budgets after measurement. | Preserve ordered candidate identity, legality, compatible baselines, matched uncertainty and incomplete-search disclosure. Deterministic results and provisional evidence carry their own labels. |

For each workflow, review representative request sizes and samples before adopting an SLA. Measure idle and background contention on the mini PC. Keep authorized uncertainty, coverage and exactness gates intact. A fixed path count is an execution budget and cannot establish achieved precision by itself. Use progressive publication only after statistical and lifecycle approval, including stopping, selection and reuse of exact continued paths. New output contracts or lowering precision remain outside this plan.

## 7. Desktop calibration results

One matched pair completed on authoritative revision
`4ad0bd8ed63d33e7e50443d657be7c3e04d19518`, one spawned worker first and
two spawned workers second. Both used the existing inline spawn route and HTTP
baseline submission through the application's launcher and an isolated coordinator.
Only the diagnostic per-run worker budget varied, with the existing dispatch
rule setting the matching in-flight limit. Production defaults and caches
were preserved. Both independent stores used the frozen Week 13 canonical
source and request, built-in Normal model, seed 20261030, absolute indices
0-999, ten paths per task and one final precision look. The diagnostic ran
exactly two submissions with no retries.

| Measurement | One spawned worker | Two spawned workers |
| --- | ---: | ---: |
| Complete paths | 1,000 | 1,000 |
| Configured / initialized / completing workers | 1 / 1 / 1 | 2 / 2 / 2 |
| Completed paths per worker | 1,000 | 490 / 510 |
| Engine wall time | 77.327 s | 39.216 s |
| Submit to observed retained completion | 83.066 s | 42.965 s |
| Submit to first path | 7.484 s | 4.851 s |
| Engine entry to first path | 2.024 s | 1.376 s |
| Worker initializer body | 24 ms | 22 / 19 ms |
| Steady throughput after first path per worker | 13.78 paths/s | 27.60 paths/s |
| Summed path CPU / path wall | 70.11 / 72.08 s | 69.67 / 70.96 s |
| Last path to engine return | 0.211 s | 0.254 s |
| Engine return to observed retention | 0.279 s | 0.274 s |
| Peak simultaneous process-tree RSS | 650.4 MiB | 810.7 MiB |
| Peak parent RSS, independent maximum | 572.9 MiB | 571.2 MiB |
| Per-worker peak RSS / private bytes | 163.7 / 156.1 MiB | 163.3 / 156.0 and 163.4 / 155.8 MiB |

Two workers delivered 1.97x engine speedup, 1.93x submit-to-retained
speedup and approximately 2.00x steady throughput, or about 99%, 97% and
100% of ideal doubling, respectively. Path-scoped CPU/wall ratios were
approximately 97% and 98%. These ratios exclude idle and non-path work
and are not host-wide CPU utilization. The sampled tree peak increased by
160.3 MiB. The first-path envelope bundles launch, imports, delivery and
dispatch. The post-path interval bundles aggregation and teardown. The
timers do not independently isolate those stages. Inter-path gaps include
diagnostic logging, dispatch and scheduler waits. Polling contributes to
observed retention time. A read-only documentation check overlapped part of
the first arm. Fixed ordering, shared-host load and one observation per arm
limit inference about variance, startup differences and scaling above two workers.
The desktop extrapolations remain estimates. No mini PC throughput, thermals or
contention conclusions follow from these measurements.

Both arms matched all ordered path summaries and scenario digests, including
the saved reference ordered paths, and their normalized retained analytical
payloads matched with exact source/request identity and separately verified
per-run execution provenance. Both reached the path budget with precision
unmet. The exact result and shared-forecast lookups reopened each run,
SQLite integrity passed for the snapshot and both stores, and the original
and copied snapshot database digests matched before and after. Workers
exited and neither the 180-second submission guard nor the 1,536 MiB
tree-RSS guard fired. Private receipts and the diagnostic harness remain in local evidence storage.

The product owner accepted this matched pair as initial desktop scaling evidence and closed the bounded calibration increment. Immediate work shifts to [automated refresh readiness and computation coordination](AUTOMATED_REFRESH_READINESS.md). Localized engine optimization and native execution remain closed unless material new evidence warrants reopening. Any repeat, higher worker
count or deployment benchmark requires separate approval. Keep production
resource limits unchanged. Prioritize a separately reviewed mini PC
acceptance plan and dependency-aware coordination over additional desktop
runs until a concrete decision requires them.
