# Exact season-kernel performance roadmap

**Status** Proposed for independent technical and product review. The
[accepted Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
closes the initial measurement phase. Package 2 remains the primary
performance workstream while Package 3 proceeds under separate research gates. This roadmap proposes gated
steps toward persistent indexed execution. It grants
no implementation, authentic execution or 10,000-path benchmark authority.
[METHODOLOGY](METHODOLOGY.md), [DATA](DATA.md),
[TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md), [VALIDATION](VALIDATION.md) and
[WR-008](BACKLOG.md#simulation-performance-evaluation) retain their authority.
Any change to analytical or modeled manager behavior requires explicit
product-owner approval after discussion with Timmy.

The [Package 2 strategic reassessment](PACKAGE_2_STRATEGIC_ASSESSMENT.md)
proposes evaluating parallel scalability first and closes the manager-release
and IR investigation. The phases below preserve historical experiment and
implementation decisions. The strategic sequence is pending review. The
[January mini PC profile](PACKAGE_2_STRATEGIC_ASSESSMENT.md#january-2027-private-deployment)
sets a separate deployment acceptance scope focused on interactive workflows,
compatible retained results and coordinated background computation. The 120-
and 60-second full-season goals remain engineering objectives. The
[event-driven refresh requirement](PACKAGE_2_STRATEGIC_ASSESSMENT.md#event-driven-refresh-and-computation-coordination)
separates validated source publication, dependency-aware scheduling and
retained publication. The accepted desktop calibration is closed. See the
[refresh readiness assessment](AUTOMATED_REFRESH_READINESS.md) for the next
Package 1 and Package 2C development sequence. Package 1 operational
acceptance remains independent.

## Coordination and retained evidence

R1-R3 are merged with independent review for offline settlement classification,
durable publication, supervised recovery and opt-in startup monitoring. Their
authentic saved Week 14 observations establish settlement evidence. Positive
publication and interruption recovery fixtures are synthetic.
[R1-R3 readiness](AUTOMATED_REFRESH_READINESS.md#r1-offline-implementation-and-evidence)

R4A-R4C are merged for read-only source and NFL state comparison. Synthetic
pairs exercise positive detection. Authentic observations lack a verified
positive publication pair and authoritative transaction attribution.
[R4 readiness](AUTOMATED_REFRESH_READINESS.md#r4a-verified-source-change-comparison)

R5A-R5C are merged for read-only transaction compatibility and freshness.
Earlier retained evidence keeps its original source, coverage and precision.
Cross-snapshot reuse remains unauthorized. Package 2D retains the missing manual
trade achieved-precision disposition and WR-025 obligations.
[R5C freshness](AUTOMATED_REFRESH_READINESS.md#r5c-retained-transaction-freshness)

R6A is merged as an advisory evaluator for one opt-in shared baseline. It has
no production caller and neither reserves resources nor grants execution
authority. Durable intent, atomic execution admission, fairness and Package 2C
operational acceptance remain open. Package 1 unattended operation and authentic
positive replay remain open. Package 3 stays paused.
[R6A advisory admission](AUTOMATED_REFRESH_READINESS.md#r6a-advisory-baseline-admission)

## Performance objectives and current evidence

| Objective | Evidence and decision |
|---|---|
| Shared forecast, 10,000 complete paths | Keep 120 seconds submit-to-retained as the intermediate milestone, 60 seconds as the engineering objective and 5-10 seconds as the stretch goal. These imply about 83, 167 and 1,000-2,000 completed paths per second respectively before allowing for startup and persistence. The earlier 301.23-second run implies about 2.5x and 5x end-to-end improvements for the first two targets on that workload. It is a historical reference, not a current same-policy estimate. |
| Interactive analysis | Retain the product objective of p95 at most 20 seconds submit-to-retained on the existing 64-matched-path single add/drop envelope. Measure 25-pair latency for continuity and keep wider search or multi-option trade work under existing explicit asynchronous limits. Report coverage and achieved interval width separately. |
| Service and memory | Maintain the existing 100 ms health/progress gate and current worker ceilings. Report startup and no-child operation separately. Track simultaneous process-tree RSS, parent and aggregate-child peaks, allocations, cancellation overrun and retained-result availability. |
| Exactness | Require identical draw bytes and path order, decisions, ledgers, outcomes, precision, errors and retained analytical evidence. Statistical adequacy and WR-025 remain separate from engine speed. |

The accepted crossover forecast took 36.17-37.71 seconds in the integrated
engine and 39.87-41.36 seconds submit-to-retained, a 3.6-11.9% engine
improvement across two orderings. The serial 25-pair add/drop showed no
demonstrated latency gain. The [receipt summary](VALIDATION.md#package-2-consolidated-checkpoint)
includes startup and warm-path timings. Four runs per workload do not
establish p95 or predict 10,000-path throughput.

The earlier 14-path steady profile spent 1.69 of 2.54 profiled seconds in
weekly execution, including IR reconciliation (0.85 s) and acquisition
planning (0.34 s), with 0.39 s in compact-to-reference materialization.
Scenario generation, scenario validation/indexing and digesting took
about 0.70 s combined. These inclusive times overlap with surrounding
work and precede the integrated optimizations. Prepared score indexing
already removes one ordinary full-score validation/index pass. The limited
matched-draw reuse does not apply to the 25-path Week 13 request at 159,600
score rows. Cold lineup and source preparation, process startup and result
handling are separate costs. A small path aggregation probe gives little
reason to begin there. Reuse these profiles to select a boundary and refresh
only the attribution invalidated by a proposed change.

The conversion-only ceiling near 12% does not explain the gap to 120
seconds. Expect the larger gains, if available, from making the weekly
state persistent, reducing candidate trial allocations and then accelerating
the still-dominant inner loops. Even a 2x speedup of a stage accounting
for 27% of path time would reduce total path time by only about 13.5%,
before any handoff or startup cost. Budget impacts by exclusive time and
real occurrence, never sum overlapping upper bounds.

## Where the current path crosses representations

| Boundary | Current implementation and dependency |
|---|---|
| Path entry and week advancement | [PreparedSeason](../src/fantasy_football/prepared_season.py) indexes canonical players, teams, slots, projections and eligibility. [PreparedExecution](../src/fantasy_football/prepared_execution.py) forks a prepared compact state for supported native paths, advances cycles and resets priority from the coordinator's resolved standings. Observed-week handoff admits the validated reference state and checks its exact round trip. |
| Weekly transaction window | `PreparedExecution.weekly()` keys a bounded transition cache on complete arrays, flags, ledger, policy and eligible teams. On a miss it converts to reference, calls [the weekly executor](../src/fantasy_football/weekly_transactions.py) and rebuilds compact arrays from the resulting reference. Cache hits still fork a path-local state. The native no-action shortcut has conservative held-player, IR, lineup and trace gates. |
| IR and acquisitions | [Automatic roster execution](../src/fantasy_football/automatic_rosters.py) reconciles modeled releases and IR before claims. Reference blocker checks, atomic swaps, candidate drop evaluation, legality, valuation and roster tie keys still consume reference views. Individual compact trials may fork and convert in either direction. #279 covers only freshly bound no-drop trials. Acquisition planning uses immutable prepared slots and eligibility plus the actual path's state. The chosen effect becomes the next acting team's input. |
| Scoring and postseason | [The season coordinator](../src/fantasy_football/season_simulator.py) obtains frozen projected lineups from roster entries. Even the compact path may request `PreparedExecution.roster()` and materialize on a cache miss. The coordinator consumes the path's already generated realized scores, computes actual weekly totals and owns the regular/postseason progression. It materializes exact state for trace, incomplete and final results. |
| Atomic trades, overflow and published evidence | Trades use the existing atomic reference transition and re-enter compact state after validated results. Overflow-authorized mutations use the authoritative permission-bearing reference adapter. [Checkpoint execution](../src/fantasy_football/monte_carlo_execution.py) preserves identity-bound ordered path prefixes without serializing compact state. |

The old Week 13 steady profile recorded 364 compact-to-reference conversions
and 224 reference-to-compact conversions over 14 paths. Of these, IR
reconciliation accounted for 238 full conversions and 56 parent constructions.
The current profile evidence is from the earlier revision and includes
trial-heavy behavior, with no fresh estimate of the mix after #279. Complete
state transition reuse already exists. This design preserves that reuse only
where the exact existing key and result contract can still be proved.

## Proposed architecture

Extend `PreparedExecution` and `CompactSeasonState` inside the existing
season coordinator. Keep the existing reference state and transaction
executor as the independent correctness oracle and compatibility path.
Keep one shared weekly control flow for phase ordering, candidate order,
authority decisions and diagnostic outcomes. When a compact operation is
admitted, it supplies an equivalent transition to that flow. Keep the
current reference implementation available for independent differential
execution. Expanding compact coverage requires evidence for each operation.

### Ownership and source binding

- A worker owns the immutable `PreparedSeason` and lineup workspace for
  its validated execution. They bind to the exact canonical snapshot
  instance, schema, ID and existing canonical content identity. Bind
  ownership-source bytes and exact permission companions under the current
  checks for the request, model, seed, draw index and policies. Matching
  roster IDs or a caller-provided assumption label cannot establish authority.
- One path owns its evolving owner, slot and raw-owner arrays, availability,
  current and frozen waiver order, season and matchup acquisition counters,
  ledger, cycle and scoring/matchup-period IDs. Track scoring progress using
  frozen lineup assignments, the exact path's score index and coordinator-owned
  standings and postseason state. Keep immutable scoring inputs separate
  from mutable roster state so a trial cannot change its sibling's scores.
- Trial branches fork through existing compact boundaries. Prepare only
  immutable roster/eligibility values for reuse. Commit a winning branch
  once, after its complete delta and postconditions are validated. A rejected
  branch leaves ownership, availability, counters, priority and ledger
  unchanged. A committed mutation invalidates affected roster and lineup
  views before the next decision. Bound reuse to the existing worker/run.
  Any new cache or representation must document its invalidation and memory
  cost before review.

### Exact transition semantics

- Preserve the coordinator's cycle advance, any source-verified waiver reset,
  postseason eligibility, supported effective trades, modeled hold release,
  IR reconciliation, waiver passes, free-agent passes, and lineup and scoring
  order. Recompute admission for the acting team against the current committed
  state within each pass. Preserve reverse frozen priority for free agents
  and the existing waiver-priority move after a successful waiver. Keep
  position, roster, acquisition-counter, ownership, source-evidence and
  lock checks in their existing order.
- Carry the existing IR evidence policies. Preserve successful placements,
  recovery, atomic swaps and drop/activation order. Preserve the existing
  capacity rejections and allow only supported completed transitions. Keep
  overflow and raw ESPN assignments source-bound. Untouched authorized teams
  may retain only their original exception. A roster change must restore
  ordinary capacity and consumes the permission when corrected. Keep the
  authoritative adapter for overflow actors in the first slice. Preserve
  both existing rejection contracts. A full ordinary IR destination is
  currently `OTHER` in the compact activation and `SLOT_CAPACITY` in the
  authoritative validator, with the same message. Audit each surface against
  its own current contract rather than normalizing codes in this proposal.
- Keep the same eligibility enumeration, full-horizon valuation, exact
  integer score ordering, ownership-based drop tie-breakers, canonical
  roster tie key, starting-lineup solver and all applicable reserve and lock
  constraints. An indexed roster projection may supply those decisions
  only after showing the same complete inputs and order. Preserve exact
  arithmetic, including existing summation order and score representation.
  Keep the current Normal draw and digest path and the original strict
  validation for untrusted score inputs. Initially leave scoring and
  standings arithmetic in the current coordinator.
- Carry the actual ledger records, including ordered sequence IDs, week,
  cycle, phase, evidence, priority, before/after assignments and assumptions.
  Reconstruct canonical reference tuples and exact trace observations at
  materialization. Preserve the first unresolved reason and the exact
  committed state so an incomplete path cannot acquire another player or
  score after it should stop. A source, legality or representation error
  retains its current message, code and failure surface. Do not retry a
  partially executed compact state in the reference engine.

### Reference boundaries and rollback

Materialize at initial admission when the existing validators need a
reference state, and at the first slice's exit before reference waiver and
free-agent processing. Continue materializing at existing source-bound
adapters for observed weeks, effective trades and overflow mutations, and at
requested trace, final and incomplete result boundaries. A full-state
reference audit remains available for each proposed native commit. Retain
it wherever field-level proofs have yet to establish equivalence. Never
hand a stale view to the lineup solver or fingerprint/checkpoint paths.

Use an internal execution flag defaulted off in any future prototype. Make
the decision before the slice mutates state. Capability rejection dispatches
to the existing executor at that point. Invariant failure after entry fails
closed, retains the failure evidence and does not reinterpret the path.
Keep a direct flag-off rollback to the current execution. No default change
or removal of the reference route without its own review.

Keep serial execution and spawn workers on the same algorithm with
worker-local state and existing worker limits. Honor the current cancellation
boundaries, including manual batch draining where applicable, and release
trial state on job exit. Never publish a partial ledger as a completed path.
Reconstruct checkpoint/resume prefixes from the unchanged ordered public
path summaries and exact existing build/configuration/source/precision
bindings. Check equality across flag-off/on, serial, workers, batch
partitions and resumed runs. An equivalent execution flag may be recorded in
diagnostics and must not change analytical identity. Do not change the
checkpoint format or mix prefixes until exact compatibility is demonstrated.

### Memory and failure modes

The main opportunity is avoiding dense-array copies, full roster
reconstruction and repeated re-entry into the reference representation.
Retaining both forms, holding many simultaneously forked trial states or
pinning state through cache keys can erase savings and increase worker RSS.
Keep candidate branches sequential and short-lived, retain immutable
source structures once per existing workspace, and discard losing branches
and their views immediately. Keep current worker and result-retention
limits. Measure parent RSS, aggregate child RSS, simultaneous tree peak,
allocation/copy counts and cache cardinality across repeated windows. Do
not promote a design that exceeds current resource limits or introduces
unexplained growth. Include adversarial checks for stale views, wrong source
or reused IDs, incomplete delta or ledger replay, cross-branch mutation,
unsupported authority and cancellation with work in flight.

## First vertical slice and proposed verification

**One supported automatic IR window.** Begin at the existing
`reconcile_ir()` entry after modeled releases and end at the handoff to the
unchanged acquisition phase. Scope the trial to projection-aligned,
fully pregame automatic-roster paths with ordinary modeled capacity,
the existing projection-based IR policy, and supported traditional waiver
rules. Keep compact state across accepted placements, no-drop activations,
ordinary drop/activation and supported atomic swaps within that window.
Use the same per-team and per-player order and valuation keys. Keep the
reference executor for strict IR, observed/partial-week paths, overflow
and timed trades in the first slice. The usual waiver, free-agent, scoring,
postseason and output code continues to consume its normal validated
inputs. Expand past IR only after the slice shows exact behavior and a
whole-workflow benefit.

**Savings ceiling.** The earlier steady CGL profile spent 0.280 seconds
on 238 IR reference conversions and 0.019 seconds rebuilding 56 compact
parents out of 2.542 profiled path seconds. Removing all of that work
would cap the direct opportunity at about **12%** on that profile before
parent/view setup and fallback. It is not a speedup estimate. Removing
roughly half would imply about **5-6%** of steady path cost or around
**two seconds** at the measured 1,000-path engine scale on this host.
The whole IR reconciliation timing of 0.854 seconds includes genuine
legality, trial, ranking and valuation work that must remain. #279's
low expected CGL activation frequency, cache hits and the extra
reference audits can reduce realized gains further.

**Fixture correctness gate.** Before timing, run the reference executor
and candidate on hand-checkable ordinary, IR-heavy and mixed-pressure
fixtures. Include rejected placements, saturated slots, correctable swaps,
drop/activation, drop protection, limits, strict evidence, overflow,
partial-week, timed-trade, invalid source binding and unresolved decision
controls. Verify exact ordered attempts and error contracts, each committed
state and ledger, valuation ordering, frozen lineups, points, standings,
postseason, complete and incomplete ordered path outputs, precision and
retained payloads. Use the independent transaction/reference and prepared
execution tests, plus small seeded batches for serial/two-worker,
cancellation, partition and interrupted-checkpoint replay equivalence.
Normalize wall-clock telemetry only. Stop at the first unexplained
difference and retain both traces.

**Separately authorized fixture timing gate.** If correctness review passes,
propose two before/after pairs in alternating order for each of an
ordinary and a CGL-shaped IR-active synthetic fixture, at 128 paths per
execution, capped at eight runs and 12 minutes with no retries. Hold
numerical inputs and worker configuration fixed. First require repeatable
conversion/allocation reductions after setup. Require at least 5% engine
improvement in both matched comparisons on the active fixture and no
material ordinary-case, startup or memory regression at the agreed
measurement resolution. Report fallback frequency and total time alongside
conversion counts. If conversion savings disappear in full-path wall time
or require weakened validation, retain the current execution and stop.
No authentic or 10,000-path follow-up is included. WR-008, WR-025 and
operational/release acceptance remain separate.

### Implementation scope for review

**Admitted route.** The prototype is default-off and available only through
a private execution selector on the existing native season coordinator.
Start with the default initial state of a supported full-week,
projection-aligned baseline using the existing automatic-roster policy,
projection-based IR, modeled traditional waivers and the approved
all-team postseason policy. Verify the exact `PreparedSeason`, snapshot,
lineup workspace, ownership source and evolving state before the first
prototype IR mutation. Strict IR, overflow permissions, partial-week or
observed scoring, effective trades, hypothetical initial states, unsupported
rules and explicit reference tracing use the current executor. Unsupported
capability dispatch occurs before the IR window starts. A violated
invariant after entry fails the run through the existing error surface,
with no replay or substitution. Keep the flag out of public request and
checkpoint identity. Bind it for the execution and isolate the exact
weekly transition cache by mode so a parity test cannot reuse an incumbent
transition. Do not add a deployment setting or enable it by default.

| Proposed touchpoint | Change in this slice |
|---|---|
| [`simulate_deterministic_season()`](../src/fantasy_football/season_simulator.py) and [`PreparedExecution.weekly()`](../src/fantasy_football/prepared_execution.py) | Carry the private prototype selection into the existing weekly coordinator. Preserve cycle advance, waiver resets, the no-action shortcut, participant selection, trade dispatch, scoring and final-state reconstruction. `weekly()` still returns the same before-state, `WeeklyTransactionResult` and committed indexed state. Keep the current whole-week reference entry/exit and cache bounds. |
| [`execute_weekly_essential_transactions()`](../src/fantasy_football/weekly_transactions.py) | Keep `prepared_ownership()` and `release_modeled_drops()` in their current order. Dispatch exactly one IR reconciliation on the resulting reference state. Fully materialize and validate the IR result before the existing waiver and free-agent loops. Keep `acquisition_plans()`, attempt counts, pass order, waiver resets and priority movement, unresolved handling and the final result builder unchanged. |
| [`reconcile_ir()`](../src/fantasy_football/automatic_rosters.py) | Preserve the current function as the reference entry point. The opt-in driver must use the same candidate discovery, ordered attempts and selection rules. Lazily import the post-release reference parent at the first real IR trial. Keep the chosen compact branch across recoveries and teams instead of clearing it after `min(choices, key=key)`. Keep `_required_ir_blockers()`, `drop_candidates()` and `_projected_value_for_ordering()` on validated reference views in this slice. |
| [`CompactSeasonState`](../src/fantasy_football/compact_season_state.py) | Reuse `fork()`, `place_on_ir()`, `activate_from_ir()` and `drop_player()`. Retain each successful branch with the exact reference view used to check or rank it. For a swap, the two slot assignments form one isolated change. Check the whole swapped roster using the same reference validator at the same point and append the same ordered, provenance-bearing records through the existing reference ledger logic. Carry that validated delta into the winning compact branch. Keep `to_reference()` and the current reference swap route available as oracles. No second trial legality or valuation implementation. |

**Conversion boundary.** Today `reconcile_ir()` materializes accepted
placements before blocker detection. Successful direct, self-drop and
drop/activation trials materialize separately for valuation, with #279
covering only the supported direct case. Swaps are constructed as reference
states. After choosing a winner, the driver discards the compact branch.
The next relevant blocker or placement rebuilds from reference. The first
increment removes that re-entry after a selected move by committing the
validated compact winner. A swap adopts the verified two-slot and ledger
delta into an isolated fork instead of rebuilding all arrays. There is
at most one lazy IR import per admitted weekly window and zero for a
no-trial window. Reference views needed for authority, blocker discovery,
validation, ranking and the acquisition handoff remain. The first slice
makes no claim that it removes all candidate materializations or that the
old CGL profile predicts an end-to-end saving for this narrower scope.

**State and decision contract.** Capture eligible teams in the same order
and compute the recovered-player list once per team after placements, as
today. Preserve reserve-slot order, configured ordinary-slot order,
selection of direct activations and swaps before corrective drops, and
first legal drop within each position group. Preserve the eager ownership
evidence check in `drop_candidates()`, even when dropping the recovered
player could resolve the case. Use the existing exact full-horizon
valuation and the complete roster-order tie key. Preserve the reference
swap's roster ordering and the compact converter's sorted roster ordering
where each currently applies. A team-only tie key or unconditional sort
could change winner or output identity.

An accepted branch carries the exact ownership, original-owner data,
slots, availability and holds, cycle, priorities, counters, permission
companions and ledger. A rejected branch affects none of these. Preserve
the existing order, message and type/code of all failures on their
respective surfaces, including the known compact/reference IR capacity
code distinction. Validate the handoff exactly against the reference
state before the first waiver or free-agent decision. Release and
acquisition remain reference operations in this slice. Scoring receives
the same frozen lineups and states, with no scoring or forecast change.

**Required implementation evidence.** These are proposed tests for an
approved implementation, not work executed by this plan.

| Gate | Fixtures and exact assertions |
|---|---|
| Persistent state and containment | Extend [automatic roster fixtures](../tests/test_automatic_rosters.py) for no trial, one trial, consecutive placements, multiple recoveries and at least two acting teams. Count actual `from_reference()`, reference views, forks and cache hits. Assert zero imports for no trial, at most one IR import on the enabled route, and elimination of at least one winner-to-next-trial re-import on an active case. Each rejected sibling must leave the exact parent and ledger unchanged. |
| Ordered policy and errors | Reuse placement, swap and drop fixtures and the [compact-state](../tests/test_compact_season_state.py) and [transaction-cycle](../tests/test_transaction_cycle.py) oracles. Compare every ordered attempt, acceptance/rejection, candidate valuation and tie-key order, winner and committed state. Include raw-owner and tuple-order adversaries, drop protection, unknown ownership, capacity rejection, counter and hold invariants and a no-legal-choice terminal case. Test an accepted swap with an alternate that draws a tie. Check both reference and compact failure codes rather than forcing them to agree. |
| Admission and unchanged downstream behavior | Reuse [overflow](../tests/test_observed_bench_overflow.py) and [weekly transaction](../tests/test_weekly_transactions.py) fixtures for strict IR, overflow, stale source or permissions, live or partial evidence and timed trades. Prove the prototype never enters for those cases, even with opt-in. Verify the exact IR handoff, waiver/free-agent claims, frozen and dynamic priorities, limits and unresolved-valuation stop before the next acquisition or scoring. Exercise distinct snapshot objects and a provenance mismatch. |
| Full-path parity, isolation and rollback | Compare against the existing flag-off reference and independent oracle using [prepared execution](../tests/test_prepared_execution.py), [parallel execution](../tests/test_monte_carlo_parallel.py) and [checkpoint execution](../tests/test_monte_carlo_execution.py) fixtures. Capture per-week traces from the admitted route with test instrumentation. Match those traces, complete/incomplete path identities, ordered outputs, standings, ledger, precision and retained analytical values across serial and two workers, partitions and checkpoint resume. Exercise both flag states, cancellation at existing boundaries, branch isolation and the unmodified default route. Exclude only nondeterministic timing and application-run metadata where already allowed. |

**Expansion stop conditions.** Stop on any unexplained parity difference,
unsupported permission crossing, non-atomic commit, stale view, weakened
validation, rule or error change, or loss of deterministic replay. Keep
the prototype off if the current blockers/rankers require rebuilding
indexed state after each winner, or if the design duplicates the policy
engine to avoid a temporary reference view. Proceed to a separate fixture
timing decision only if the conversion counters show that the new state
actually persists across decisions and allocates less recurring work.
Do not infer timing from counters. Any move into acquisition, valuation
arithmetic or scoring requires a separate reviewed boundary. Fixture
timing and authentic CGL measurement budgets require separate authorization.

## Alternatives and selection

| Alternative | When it is worth testing | Main costs and review gate |
|---|---|---|
| **Existing Python coordinator with persistent indexed state** | Start here. Remove conversions, dense forks and repeated lookups while keeping the existing phase order and the current origin of each decision. Extend the prepared structures already used in season, lineup and valuation work. | Benefits depend on actual trial counts and cache misses. Verify the memory cost of maintaining a live index and compare total workflow time after validation, rehydration and rollback. |
| **Batched execution using existing Python and numeric buffers** | Use bounded adjacent path batches for exact source preparation, score buffers and dispatch when generation, allocation or serialization remains material. | Each path still owns independent state. Larger batches increase memory, cancellation overrun and cold latency. Different numeric libraries can change draw bits or sum ordering. Preserve canonical ordered digests before any promotion. |
| **Numba for a typed loop** | Consider only after isolating a dense, branchable loop that fits nopython mode, such as a bounded feasibility or field-update kernel. Compare to the improved Python boundary, including worker startup and warm-up. | Require nopython execution and strict floating-point options, with no silent object-mode path. Include JIT time per clean worker, cached launch and dependency/CPU compatibility. [Numba performance guidance](https://numba.readthedocs.io/en/stable/user/performance-tips.html) |
| **Cython extension** | Consider a stable typed-buffer boundary with enough work per call to justify packaging. It can keep the existing Python coordinator and move supported array loops into an ahead-of-time extension. | Measure Python boundary, error translation, copy cost and clean Windows installation. Keep bounds checks and explicit overflow checks or proven ranges. Dropping the GIL is useful only for an audited loop that avoids Python objects. [Typed memoryviews](https://cython.readthedocs.io/en/latest/src/userguide/memoryviews.html) · [Compilation directives](https://cython.readthedocs.io/en/3.1.x/src/userguide/source_files_and_compilation.html) |
| **Rust extension with PyO3 or another audited compiled boundary** | Consider when a stable, coarse unit such as one verified roster-decision batch or scoring pass can run on typed buffers without frequent Python calls. Keep the same executor interface and independent Python oracle. | Account for Windows wheel distribution, Rust toolchain, binding code, decoding and failure recovery. Keep process workers authoritative and avoid implicit native thread pools. Test thread detachment only for code with no Python access. [PyO3 interpreter boundary](https://pyo3.rs/main/doc/pyo3/marker/struct.python) |
| **Separate engine rewrite** | Reconsider only if evidence shows the shared coordinator and incremental interfaces cannot reach a binding performance goal. A competing engine would require an independently reviewed contract and a migration plan. | Highest risk of duplicating league policies, drifting from exact validation and fragmenting transaction and forecast behavior. Keep it outside the proposed first implementation. |

A compiled prototype receives validated typed inputs and returns bounded
typed results with the current failure information. Exact binary64
objectives use integer units and can exceed fixed-width types. Keep the
existing exact solver unless a complete range proof or exact arithmetic
representation covers every promoted input. Preserve canonical iteration,
tie keys and existing `math.fsum` behavior. Disable fast-math, reassociation
and contraction unless bit-for-bit identical operation is independently
proved. Require exact interval and score evidence. Keep source
permissions and published identity checks in the shared Python boundary.

### Scenario batches and worker execution

- Bind batches to the exact validated snapshot, model parameters, seed,
  absolute path indices and existing precision look. Start with the current
  hash-keyed Normal draws and prepared score indexes. Evaluate reusing
  immutable scenario coordinates, buffers and serialization metadata without
  changing the RNG, draw sequence, finite-value rules or digest bytes.
  A compiled or vectorized draw implementation must match every realized
  binary64 value and digest on each supported environment, including signed
  zero, very small and extreme finite values, missing inputs and transformed
  partial weeks. Keep the current draw implementation if that proof fails.
- Dispatch contiguous path ranges through the existing spawn executor.
  Reconcile strictly by absolute index regardless of arrival order. Batch
  sizing must preserve named precision looks, paired exposure, cancellation
  boundaries and deterministic resume. Bound the number of resident paths
  and in-flight results. Reuse process-local preparation within the existing
  lease. Avoid matrices for every player-week across all paths and avoid
  copying whole snapshots per task. Time startup/bootstrap, queue transfer,
  steady worker utilization, pickling, aggregation, persistence and poll
  latency separately before moving a boundary.
- Keep the one-/two-child policy and supported serial behavior in the initial
  roadmap. Compare their resource use when authorized. Scheduling, compact
  transport and chunk sizing may be proposed inside current contracts.
  Increased worker limits, nested parallelism, shared cross-request caches
  and new interruption or recovery guarantees need separate approval.
- Use one numerical path interface for the shared forecast and the baseline
  and alternative arms of acquisition or trade analysis. Reuse only bound
  immutable inputs. Keep each arm's path state, ledger and legality
  independent. Retain exact running/retained result identities and explicit
  manual submissions. Generalize to future workloads only after their
  existing scope-specific permissions and policy tests pass. No new
  prediction, ranking or roster capability is authorized here.

## Native computational engine initiative

Package 2 now evaluates coarse compiled execution. The earlier default-off
indexed increments provide exactness fixtures and useful storage interfaces.
The fork, hash, snapshot-proof and IR-specific workstreams are closed. Package 3
remains paused. Preserve the 10,000-path milestones of 120 seconds and
60 seconds, with 20 to 30 seconds as a longer-term ambition and 5 to 10 seconds
as the stretch objective. Interactive latency, responsiveness, precision,
resource ceilings and release evidence remain separate requirements.

### Current Package 2 priority

Close fixed-roster native promotion ([#294](https://github.com/tdkelley2001/fantasy_football/pull/294))
and the weekly Python callback hybrid ([#295](https://github.com/tdkelley2001/fantasy_football/pull/295)).
Preserve both compiled prototypes and the complete-result differential fixtures.
Close postseason routing reuse before implementation. The frozen ordinary,
high-reuse and divergent serial probes measured 10.79, 11.10 and 1.91 ms of
immutable routing work per 128 paths. Eliminating all of it would save at
most 5.8%, 5.0% and 3.3% of engine time respectively before lookup and
preparation overhead. Each probe built each graph 128 times and round maps
1,280, 1,280 and 512 times. All paths completed with identical analytical
results. Keep the diagnostic receipt locally. Add no worker-local routing
cache. Earlier isolated solver, valuation, bootstrap and state-overlay
dispositions remain closed.

### Structural reassessment at 4ad0bd8

**A. Share decision work across histories.** The [weekly cache](../src/fantasy_football/prepared_execution.py)
matches full compact state, ledger, priority, counters, source-bound policies
and eligible teams. [Lineup workspaces](../src/fantasy_football/lineup_optimizer.py)
reuse exact lineup results, and [automatic roster valuation](../src/fantasy_football/automatic_rosters.py)
already shares projected horizon values by week and ordinary player membership.
Compare new equivalence classes among existing *misses*. The prior high-reuse
profile hit on 252/256 weekly cache lookups and the divergent profile on
367/384. Those leave 4 and 17 existing misses in their sampled jobs.
A finer signature only saves execution when two of those misses reach the
same decision with different irrelevant history. Count avoided executor calls,
candidate trials and solver misses separately. A hit count gives no estimate
of any of those savings.

Start with one traditional modeled automatic acquisition window on immutable
pregame snapshots under one validated policy, following ordinary cycle, release
and IR handling. From the existing decision and validation reads, derive an
exact structural input that includes week/cycle/phase, frozen and live
priority, league-wide ownership/assignments and availability, counts, holds,
roster order, eligible actors, rules, projection horizon, lock/permission
evidence and ownership metrics as applicable. Include any observable
history-derived input. Test prior ledger length and records as candidate
exclusions only after an audit proves they are irrelevant to the selected
work, with proof for decision, legality, error and diagnostics paths.
A full-window signature may prove too broad. Narrow the initial seam to
the existing deterministic candidate evaluation if it can share expensive
work beyond its current caches. Reuse immutable decisions or effect templates.
Independently apply each result to the path while allocating its own ledger
sequence numbers, preserving prior records, assumptions and provenance.
Keep the current exact key and cache intact as first-tier reuse. No template
can bypass authoritative validation or carry a different path's state.
This is the main correctness and maintenance risk. Stop if the dependency
audit finds policy reads that cannot be represented safely at this seam.

**B. Organize paths into bounded cohorts.** [Monte Carlo](../src/fantasy_football/monte_carlo.py)
currently finishes each path before the next and shares prepared inputs in a
worker, while [Normal preparation](../src/fantasy_football/player_outcomes.py)
already reuses coordinates, digest fragments and the generated score index.
A week-stage cohort can expose same-stage equivalence across divergent
histories and keep short-lived results near their consumers. Holding paths
together alone saves no decisions. Start by testing the same signature against
path-major order with identical cache visibility. A week-stage pilot is
justified only if temporal locality or shared stage preparation saves
measurable work beyond that control. Leave independent score draws and
floating-point update order unchanged. Consider bulk packing or indexing only
with proven avoided work. Bound live paths and score rows to one existing
worker chunk initially, never span a precision look. Drop unpublished work on
cancellation. Recompute it from the last accepted prefix at restart. Keep
matched analysis arms isolated and share only separately proven inputs.

**C. Separate state from evidence materialization.** [Compact state](../src/fantasy_football/compact_season_state.py)
and [indexed transitions](../src/fantasy_football/indexed_weekly.py) already
share immutable player arrays and use sparse changes. Prior attribution placed
fork and key work near 0.3% of divergent engine time. The native hybrid
regressed on divergent jobs while reconstructing evidence in Python.
For the new boundary, keep the live roster, eligibility, permissions,
priority, counters, standings and ordered committed ledger effects immediately
available. Derive exact ledger sequence metadata on commit. Defer only derived
reference objects that no downstream decision, error or checkpoint reads.
Materialize authoritative objects at the existing validator/oracle boundary,
when full evidence is requested, and for terminal or incomplete results.
Keep [checkpoint and retained identities](../src/fantasy_football/monte_carlo_execution.py)
unchanged. Prove field-level reconstruction and original serialization bytes.
Leave hash arithmetic and dense overlays alone unless a new measurement
demonstrates a material boundary cost. Keeping dual live representations
or rebuilding references per candidate can erase the gain.

**D. Preserve the worker envelope.** [Spawn execution](../src/fantasy_football/monte_carlo_parallel.py)
uses bounded in-flight chunks and process-local preparation. Configured
workers and completed work can differ on short fixtures. The historical
1,000-path forecast spent 33-35 seconds in steady execution out of 36-38
seconds of engine time. Cold launch and submit-to-retained overhead matter
more for short or interactive jobs. Keep the worker limit, scheduling policy,
checkpoint intervals and queue lifetime fixed in the first comparison.
Measure actual task distribution, duplicate cohorts across workers, cold and
warm time, cleanup and concurrent process-tree memory. Ideal scaling applies
only to independent parallel work. Grouping can exchange locality for load
balance, and extra workers can duplicate preparation and increase memory.
Existing evidence gives no defensible capacity expansion estimate.

### Architecture candidate and study gate

Prefer structural evolution of the Python executor behind one private,
default-off route. Continued path-major improvements are the lowest-maintenance
control and may capture all available reuse without new scheduling. A bounded
week-stage route can change execution order across independent paths while
keeping each path's causal order and exact decision functions. A separate
experimental Python engine becomes relevant only if shared coordinator
interfaces force costly duplicate work after the bounded pilot. It could own a
different representation and lifecycle internally, at the cost of two sets of
coordinator, recovery and evidence invariants. Keep the reference executor
independently runnable in every case. Any eventual native slice needs a
coherent domain with few language crossings and evidence that candidate
decisions, state and ordered ledger can move together. The planner and compiler
remain deferred.

The approved fixture-only shadow study preceded any execution changes.
Observe actual full-key misses at the selected window, with production caching
on, and group them within each worker and existing precision look. Use the
existing ordinary, high-reuse and divergent workloads, plus one adversarial
convergence fixture with equal projected decision inputs and different prior
ledgers or score histories. Propose one pass of up to 128 paths per frozen
workload plus a hand-checkable convergence fixture of at most 16 paths.
Compare the two access orders offline from that trace. Add counterexamples with a single meaningful
difference in priority, hold, permission, ownership or valuation horizon.
Attribute exclusive time only to work the candidate can remove. Compare
what is reachable in path-major and cohort order. Report group sizes, avoided
candidate evaluations and solves, signature and replay cost, and memory.
Reject the pilot if cache misses stay distinct, the available work is too
small to clear the existing 5% whole-workflow fixture screen, or evidence
requires new rules.

If that gate passes, implement one acquisition-window decision template seam
with authoritative per-path validation, atomic commit and ledger reconstruction.
Compare the unchanged executor, path-major reuse and one bounded week-stage
route in that order. Only expand cohort ownership and compact publication
boundaries once exact parity and repeatable gains survive reversed matched
fixture orders with production caches enabled. Require identical ordered
binary64 draws/digests, decisions, errors, states, ledgers, scoring, standings,
complete and incomplete results, checkpoint replay, and retained identity and
provenance. Cover serial/two-worker modes, cancellation, failure cleanup,
checkpoint partitioning and independent analysis arms. Preserve existing
resource ceilings. Screen for at most 5% RSS and ordinary/interactive latency
growth beyond noise. Roll back by choosing the existing route before entry.
After entry, fail closed and publish no partial result on an invariant error.

The historical 301.23-second 10,000-path observation implies roughly 2.5x
end-to-end speed for 120 seconds and 5x for 60 seconds on that workload.
The accepted 1,000-path pair and small synthetic profiles do not establish
either target on the integrated engine. A 120-second route is plausible only
if structural reuse or phase organization removes a substantial measured
fraction of recurring work. Approaching 60 seconds would additionally need
substantial savings across distinct phases such as scenario handling,
state/evidence reconstruction or parallel utilization, measured without
adding overlapping ceilings. Preserve 20-30 seconds and 5-10 seconds as
ambition and stretch objectives. No representative benchmark, resource change,
implementation or methodology change is authorized by this reassessment.

### Shadow decision equivalence disposition

**Closed.** Acquisition-window decision templates, week-stage execution for
deterministic reuse and cached-transition application optimization are
closed as negative implementation evidence. One serial pass of
128 complete paths per frozen fixture used the default Python route and
production caches. The replay kept one worker's visibility, the existing
256-entry LRU policy and the same trace. The ordinary fixture bypassed all
512 weekly transaction windows. Neither active fixture exhausted the cache.

| Frozen fixture | Existing hits / misses | Full-key / shadow classes | Classes across different histories | Cache-hit wall / fork time |
|---|---:|---:|---:|---:|
| Ordinary | 0 / 0 | 0 / 0 | 0 | 0 / 0 ms |
| High reuse | 254 / 2 | 2 / 2 | 0 | 6.41 / 1.19 ms |
| Divergent | 367 / 17 | 17 / 17 | 0 | 3.93 / 1.21 ms |

Path-major templates and offline week-stage templates each eliminated zero
executor calls, candidate evaluations, horizon valuations and exact solves.
The high-reuse misses performed 14 trials, two candidate evaluations, two
horizon cache misses and four solver calls. Divergent misses performed 20
trials, ten candidate evaluations, six horizon cache misses and twelve solver
calls. Those counts describe work present, with no demonstrated reuse.
The two high-reuse classes each appeared 128 times. Divergent class sizes
ranged from 1 to 128. Grouping and lookup at existing misses took at most
0.076 ms in an offline replay, excluding stage formation, application and
reconstruction. A week-stage implementation would keep multiple active states
and scenario buffers resident. This replay did not change dispatch, create
those allocations or prove wider worker-local visibility.

The cache-hit path already avoids reference materialization and authoritative
transaction validation. Its measured wall covers lookup and application,
including the reported fork cost. Even removing the complete fork, which
contains required path-local writes and ledger copying, would save only
about 0.5% and 1.9% of these instrumented serial runs. The complete divergent
hit interval was 6.1%, an unattainable application ceiling because mandatory
lookup and independent application remain. Do not add this ceiling to
potential decision savings.

The shadow key retained all exact state fields other than the prior ledger
within the supported ordinary-capacity and no-hold comparison. With holds it
retained the entire ledger. It was an exploratory signature, with no
authorization value. The existing worker source binding governs projections,
rules, permissions, and ownership evidence. Candidate decisions also depend
on roster and slot order, current and frozen priority, cycle and matchup
limits, eligible actors and horizon. Standings and scenario history can
alter subsequent priority and eligible-team inputs, while a reusable
acquisition calculation cannot see future realized scores. Past ledger
records can affect modeled release. A direct witness found different
availability when a prior drop was removed with visible roster and hold
fields fixed. Overflow permissions likewise require history and remain
out of scope.

Sixteen constructed window histories differed by verified priority-reset
ledger prefixes. They matched one projected class, ordered decisions,
acquisitions after sequence rebasing, final state and independently preserved
each prefix. Nine one-field signature challenges separated raw ownership,
both priorities, both counters, permissions, eligible actors, valuation
week and policy. The constructed histories establish a narrow witness and
do not establish recurrence in normal paths. A finer acquisition subproblem
might recur across distinct whole windows, but its dependencies and removable
cost were not demonstrated. Revisit only if new evidence locates enough
exclusive recurring work to clear the 5% whole-workflow screen. No production
template or week-stage code was added.

The 301.23-second historical result was one Windows 10,000-path observation
on the December 2 pregame Week 13 snapshot, two numerical children, seed
20261030, absolute first index zero and a single final precision look at
revision d028bcf. Its 0.5-percentage-point simultaneous precision target
was unmet. It is a workload-specific reference, with no p95 or current
throughput inference. See [representative CGL evidence](VALIDATION.md#saved-cgl-wr-008-measurements).
The present result leaves the 120- and 60-second objectives open.

### Representative performance reassessment

**Proposal only. Separate execution approval required.** Pin production
Python to upstream `4ad0bd8ed63d33e7e50443d657be7c3e04d19518`. Use the
validated Week 13 forecast binding from the private score-index checkpoint
receipt, exact saved request and authorized copied snapshot store.
That saved pregame snapshot covers 14 teams, 1,064 players and Weeks 13-18.
Before submission, match the published snapshot ID, canonical digest,
ordered raw-source digests and file checksum to the saved receipt and read
a disposable copy. Keep identifiers and raw data local. Reuse of this
fixture provides a historical comparison. It does not sample season-wide
roster churn, interactive transactions or other leagues.

Use the same projection-aligned shared forecast with automatic management,
the built-in independent Normal model (base 4.0, scale 0.2, missing projection
deterministic zero), seed 20261030 and absolute indices 0-999. Preserve
the saved 95% family confidence and 0.5-percentage-point half-width request,
one fixed look at 1,000 and existing coverage and precision interpretation.
Use two spawned children, ten paths per task, existing admission and
in-flight limits, production caches and default execution flags. Recover
the historical affinity and host settings from the private binding. Log
current host differences before treating timings as comparable. Keep the
app coordinator, checkpoint boundary and retained store contract intact.

**Proposed budget.** Two sequential 1,000-path submissions, control first
and detailed attribution second, each in a fresh service process with
identical local inputs and an isolated run store. No retries or additional
jobs. Reuse the accepted application harness, its common minimal timing and
RSS sampler, and the existing synthetic startup and boundary probes as
temporary diagnostics. The previous integrated forecast took 36.17-37.71 s
engine, 39.87-41.36 s submit-to-retained and 809-810 MiB peak tree RSS.
Budget about 40-45 s for the control under comparable conditions. Detailed
profiling overhead is unknown. Allow up to 180 s per submission and eight
minutes for both runs including cleanup. Retain the prior 1,536 MiB
process-tree observation guard and 1,024 MiB available-memory admission
check, with a stop below 512 MiB available. These are diagnostic stop
guards within the existing resource policy. Allow the existing safe drain
if a stop request cannot interrupt in-flight work. Verify cancellation and
shutdown without submitting a calibration job.

| Accounting boundary | Attribute and record |
|---|---|
| Parent admission and startup | Job preparation, source verification, request binding, spawn serialization and launch, imports, worker initialization and duplicated preparation. Use events on the Windows system monotonic clock. Keep initial service readiness separate from submit-to-retained. |
| Recurring path work | Exclusive scenario draw/index/digest, path initialization, week advance and orchestration, full-key build and lookup, cached-transition application, manager decisions, candidate evaluation, horizon valuation, lineup solving/application, player/team scoring, standings and tie resolution, postseason, evidence construction/reconstruction, hashes, validation/materialization and path summary. Keep nested inclusive timings only as context. Count actual acquisitions, candidate trials, solver calls, cache hits/misses/evictions and conversions. |
| Dispatch and completion | Configured, initialized, assigned and completing workers, task ranges, per-worker completed paths, worker busy/idle gaps, first-task time, steady paths/s, cache locality and load imbalance. Record result transport, parent aggregation, precision, retained serialization/publication, poll delay and pool shutdown. Sample parent, aggregate child and simultaneous tree RSS at the existing 100 ms cadence. |

Keep parent wall, worker CPU, worker wall and end-to-end critical path as
separate budgets. Exclusive stages partition the profiled work in each
process, including residual unattributed work. Never add concurrent worker
wall intervals or nested inclusive spans. Estimate overhead from the control
pair, preserve raw timings and report comparisons as order-sensitive single
observations. Reuse existing worker receipts and bounded stage timers.
Where stage instrumentation cannot isolate transport or another boundary,
report the measured combined interval and its limitation. Use sampled
or aggregated counters rather than a permanent per-player event logger.

Before the second run, verify the control against the saved request,
effective configuration and ordered analytical evidence. Across the pair
compare exact ordered path/index/scenario digests, completion status,
team outcomes, precision and checkpoint prefixes, retained payload and
canonical provenance. Compare state and ledger digests wherever existing
non-mutating evidence is available, and disclose any internal trace beyond
the common observable contract. Allow only documented execution nonce,
timestamp and build-envelope differences, verified separately. No
instrumentation may change candidate order, caching or reference validation.
Each job must produce exactly 1,000 complete paths; precision may remain unmet.
On admission or parity mismatch, source change, resource guard, incomplete
paths, cancellation or lifecycle failure, preserve partial receipts, stop
further submissions, use the existing safe controls and verify terminal
state, worker exits and cleanup. No live source retrieval.

Keep a private manifest and preflight binding, per-run admission and terminal
records, source-file before/after digests, ordered path and checkpoint parity
records, retained response, parent/worker events and RSS samples, a stage
table with counts and exclusive/inclusive CPU or wall units, and a comparison
summary with instrumentation overhead and limitations. Report per material
stage what the model requires, what implementation work is removable, existing
reuse, the maximum attributable recurring contribution and any defensible
achievable range. Do not add overlapping ceilings.

The decision after this diagnostic is whether recurring compute or Python
bookkeeping dominates, whether scheduling leaves usable capacity idle, and
whether memory, caching or retention constrains gains. Translate net savings
to the sustained rates required for 120 and 60 seconds, with startup and
publication separately reserved. The 301.23-second observation remains tied
to its historical configuration. Two 1,000-path jobs cannot establish p95,
validate 10,000-path scaling or authorize redesign. If measured avoidable work
cannot credibly support the targets, record that conclusion.

### Representative diagnostic results at 4ad0bd8

The approved control and attribution jobs each completed 1,000 authentic
frozen Week 13 paths under the fixed request and two-child policy above.
Their ordered path and scenario digests and normalized retained analytical
payload matched each other and the historical checkpoint. Exact result
reopening, canonical/effective-request identity and retained SQLite integrity
passed. Both worker processes exited, copied snapshot bytes remained unchanged,
and no resource guard fired. The single final look stopped at the path maximum
with precision unmet. The harness does not independently compare complete
intermediate states, ordered ledgers or durable checkpoint restart.

| Measure | Control | Attribution |
|---|---:|---:|
| Engine / submit to observed retention | 36.814 / 40.020 s | 29.610 / 32.532 s |
| Submit to first path / observed steady window | 4.247 / 33.654 s | 3.835 / 27.277 s |
| End-to-end / steady completed paths per second | 24.99 / 29.66 | 30.74 / 36.59 |
| Completed paths by worker | 510 / 490 | 490 / 510 |
| Summed worker path CPU / wall | 66.56 / 66.90 s | 53.23 / 53.46 s |
| Sampled peak process-tree RSS | 812.5 MiB | 812.8 MiB |

Both configured children initialized and completed work. Worker rates over
their active spans were 14.31-14.57 paths/s in the control and 17.77-18.21
in the diagnostic. Observed gaps between chunks were about 0.93-0.95 s per
control worker and 0.86-0.88 s per diagnostic worker. They include dispatch,
logging and transport-related waiting. Summed initializer bodies were 34
and 30 ms. Time from last observed path to engine return was 0.293 and
0.209 s. Shutdown, transport, precision/aggregation and publication were
not all independently timed. The combined remainder stays visible. A faster
second run does not establish negative profiler overhead. The fixed-order
pair measures an order/noise effect together with instrumentation, so do
not use the difference as a speedup or overhead correction.

Exclusive attribution below uses 53.00 summed CPU seconds under the outer
path timers. Inclusive figures include child categories and cannot be
added. Worker CPU is not critical-path wall.

| Recurring stage | Exclusive CPU | Inclusive CPU when materially different |
|---|---:|---:|
| Scenario generation and scenario identity | 15.61 s | |
| State materialization and validation | 13.23 s | |
| Manager release and IR | 10.05 s | 19.75 s |
| Acquisition candidate planning | 3.95 s | 4.92 s |
| Horizon valuation wrapper and exact lineup solve | 0.64 s | |
| Weekly transition residual and cache key/lookup | 3.64 s | 32.55 s for transition |
| Remainder including advancement, scoring, standings, postseason, source validation and evidence | 5.87 s | |

There were 6,000 weekly transitions, with 1,538 hits and 4,462 misses
(25.6% hits). Candidates were tried on 524 paths, with 24,284 attempts
and 6,848 evaluations. Horizon valuation had 22,282 calls and 120 misses.
All 698 exact assignment solves were in two paths. The trace counted 21,964
full materializations and 47,712 validation calls. Source validation recorded
100 calls and 1.50 s of exclusive CPU. Postseason recorded 5,000 calls and
1.02 s, and standings 8,000 calls and 0.38 s. About 1.92 s of the recurring
remainder is uncategorized top-level season/path work. These data expose
substantial transaction activity despite effective valuation and lineup
reuse. They provide no new equivalence proof or reason to reopen closed
synthetic reuse workstreams.

Both children were busy through nearly all of the recurring window.
Measured idle gaps alone offer only low-single-digit headroom and do not
justify a scheduling or worker policy change. Scenario work consumes about
29% of attributed CPU, but independent exact draws and identities remain
necessary. A 25% elimination ceiling for materialization/validation assumes
removing the entire stage, including necessary checks. A narrower reduction
has no measured achievable range. It is the strongest candidate for
independent review because repeated construction and validation are counted
directly. The next review should consider one provenance-bound representation
boundary that can eliminate demonstrably duplicate work on the production
route, with explicit authoritative admission, unchanged error behavior,
parity and rollback. No implementation is approved by this finding.

The control's observed steady rate of 29.66 paths/s implies approximately
337 seconds of steady execution for 10,000 paths if the rate held. Adding
the observed non-steady remainder yields about 344 seconds. This is a
linear workload extrapolation, with no assurance that cache behavior,
resource use or host conditions scale. The historical 301.23-second
observation remains separate. The measured budget does not establish a
credible route to 120 seconds, much less 60 seconds, without large
independently demonstrated savings across multiple distinct stages.
Interactive waiver and trade latency was outside this diagnostic. Private
run and stage receipts remain local. Package 1 acceptance and Package 3
remain separate.

### Representative bottleneck investigation and next review gate

The owner accepted the two-job diagnostic as representative for the exact
frozen Week 13 workload. Ordered paths and scenarios and retained payloads
matched, exact reopening and SQLite integrity passed, snapshot bytes stayed
unchanged, and workers exited. Fixed-order profiling overhead, intermediate
state and ledger parity, durable restart, achieved precision and unresolved
lifecycle attribution remain outside that acceptance. The three disjoint
exclusive categories below total 38.89 of 53.00 worker CPU seconds (73.4%).
They are neither a wall-clock fraction nor jointly removable.

#### State lifecycle and proof boundaries

| Boundary and source | Purpose, frequency and consumer | Proof, invalidation and disposition |
|---|---|---|
| Canonical snapshot to workspace and PreparedSeason, in [monte_carlo_parallel.py](../src/fantasy_football/monte_carlo_parallel.py), [canonical validation](../src/fantasy_football/canonical/validation.py), [lineup workspace](../src/fantasy_football/lineup_optimizer.py) and [prepared_season.py](../src/fantasy_football/prepared_season.py) | Bind verified immutable source, indexes and slot/projection policy once per workspace. The default worker re-enters validated_snapshot at each task. | Scope admits exact object identity. Another snapshot object or mutable member is outside a reusable proof. The existing worker proof is indexed-route-only. The 100 observed source validations cost 1.50 CPU seconds, an upper bound below the 5% screen by itself. Keep full source admission. |
| Immutable EvolvingLeagueState to CompactSeasonState, [prepared_execution.py](../src/fantasy_football/prepared_execution.py) start/advance/reset_priority and [compact_season_state.py](../src/fantasy_football/compact_season_state.py) from_reference/fork | PreparedExecution binds an initial reference and can fork initial arrays. Dense player ownership, slot, raw-owner and availability columns plus priority, counts and ledger stay path-owned. Advancement and reset change cycle, period, matchup counts, priority and append ordered evidence. | A source match does not establish valid changed cells. Preserve expiry errors, period checks and order. Indexed team rows and frozen arrays already have mutation-bound updates, but are default-off on this workload. Prior fork-only evidence stays closed. |
| Compact caller to reference weekly executor and back, PreparedExecution.weekly | Every cache miss materializes the input and runs the authoritative weekly executor. Successful reference results are imported for later scoring/advance. Hits return a fork of the exact-key cached state without the miss conversions. | The full key includes history, counts, authority and policy. Source object and exact state identity cannot license accepting a different state. A result whose roster/availability are unchanged is a candidate for representation reuse, but count and cost of true unchanged returns are unknown. |
| Automatic release/IR and candidate trials, [automatic_rosters.py](../src/fantasy_football/automatic_rosters.py) release_modeled_drops/reconcile_ir/acquisition_plans and [weekly_transactions.py](../src/fantasy_football/weekly_transactions.py) execute_weekly_essential_transactions | Release and IR consume complete reference states. Ordinary trials use compact branches. Selected/reference-facing IR candidates and acquisition plans call to_reference for ordered assignments, value/legality comparisons, diagnostics and ledger evidence. A selected waiver applies priority after acquisition. | New roster, availability, hold, count, permission or ledger invalidates the corresponding dynamic proof. Overflow and strict authority need existing reference checks. The narrowly proved incremental IR trial already reuses some roster rows. Keep atomic swap/drop/add evidence and failure precedence. Recurring per-caller costs are unallocated in the current profile. |
| Full evolving-state validation, [evolving_state.py](../src/fantasy_football/evolving_state.py) validate_evolving_state, evolving_state_validation_scope, apply_successful_waiver_priority and advance_cycle | Validate roster identity, occupancy, position limits, availability/ownership consistency, counters, week/cycle, priority, evidence and contiguous ledger. Weekly entry/exit and reference mutations remain authority boundaries. | Existing bounded within-operation cache only hits for the same accepted reference state and snapshot objects. It already avoids rescanning an unchanged object in that scope. A priority-only replacement demonstrably preserves several inputs, but its new permutation and record still require proof; ledger-dependent overflow excludes broad reuse. The 47,712 timed calls include identity-cache hits. |
| Scoring and retained output, [season_simulator.py](../src/fantasy_football/season_simulator.py) _freeze_and_score/_team_records and PreparedExecution.roster/reference_state | Existing roster and lineup caches supply projected inputs. Realized scores, rank and postseason remain path-local. Full/failed path state and requested trace must reconstruct exactly. The service summary, [checkpoint core](../src/fantasy_football/monte_carlo_execution.py) and retained provenance bind ordered results. | A final summary cannot substitute for full-state evidence. Preserve exact reference ordering and errors; publishing a partial trace as complete is forbidden. No change to materialization dates or checkpoint schemas is proposed. |

**Preferred boundary for review.** Investigate the compact-to-reference
roster projection in CompactSeasonState.to_reference/_reference_with_roster,
used by PreparedExecution.reference_state and the reference-facing transaction
routes. The current full rebuild creates a RosterEntry for every owned player
and sorts the result even when most assignments match immutable rows already
in source.roster_entries. The existing incremental IR helper proves that exact
row reuse is possible in one restricted case. Propose one worker/job-bound
projection for ordinary-capacity modeled states, reusing unchanged source
rows by exact player, owner, slot and raw-owner equality. Construct changed
rows and preserve the existing common canonical sort and coordinator-specific
source order. Retain exact ownership/bounds checks, all availability/counter/
ledger reconstruction and full validation of new states. Reuse a row only
with the identical admitted snapshot and parent record; every assignment
change invalidates that row, and unproved input takes the established
construction path. This is no authorization to cache a whole mutable state,
extend the indexed executor, or port the manager/IR policy. Keep any local
index bounded to the prepared parent and count its memory and setup cost.
Separately guard the weekly bridge against unnecessary re-import only if
identical-output cases are measured and can preserve cache fork isolation.

The 13.23 s (25.0%) bucket is an aggregate elimination ceiling, including
authoritative validation that must remain. The 21,964 materializations were
not split by caller, number of unchanged entries, or allocations. Its
8.58 s materialization portion alone is a CPU ceiling of 16.2%, also far
above the potentially removable subset. No expected whole-engine percentage
can yet be defended. Before an implementation decision, propose a bounded
fixture-only caller census on the three frozen synthetic families (at most
128 paths each). Record per-call-site inclusive/exclusive construction
and validation CPU, actual validator scans versus cache hits, unchanged
row fraction, roster order, and parent-index construction/memory. Use the
existing representative receipts for weight, without submitting a new
authentic forecast. Stop if preparation offsets avoided work or the
materializable subset cannot plausibly clear the 5% paired whole-workflow
screen. A later representative control/candidate budget needs separate
approval.

#### Scenario generation and manager release/IR

**Scenarios, 15.61 s (29.5%).** [PreparedNormalOutcomes](../src/fantasy_football/player_outcomes.py)
prepares immutable model parameters, canonical player-week order, JSON key
and digest fragments and index coordinates. _draw_scenario derives two
SHA-256 counters per projected record and uses the existing Box-Muller
floating-point order. Missing projections produce deterministic zero.
The saved Normal model uses conditional independence, so no correlation
matrix or transform was measured. Each path creates an immutable score tuple
and bound score index. _score_index_for reuses it only for the exact latest
scenario/snapshot, and strict validation covers other or transformed inputs.
scenario_digest renders the exact ordered JSON float bytes, with the generic
route retained for unbound scenarios. Independent draws, finite checks and
canonical identity are necessary. Row allocation, digest string assembly and
a second traversal are plausible representation overhead. A bounded fused
serialization/collection diagnostic is the smallest later candidate if a
fixture split separates row allocation and byte assembly from the necessary
draw and digest operations. No new RNG, model, bulk float semantics or
worker-wide score matrix. Reuse worker-local immutable inputs only. Require
bit parity including signed zero, missing/partial paths and exact digest
bytes, lifecycle and bounded memory. The 29.5% includes unavoidable work,
so it is not a savings forecast.

**Release and IR, 10.05 s (19.0% exclusive).** release_modeled_drops reads
the path ledger's prior drops and availability, vets holds, real clearance
and prohibited-cycle/source conditions, appends release evidence and validates.
Removing the prior drop changed availability in the shadow witness.
reconcile_ir scans eligible rosters and projections, uses permission and
reserve rules, sorts teams and slots, tests compact placement/recovery
branches and supported atomic swaps, and chooses exact value and roster
tie keys. Prepared workspace player/projection maps, compact trials, bounded
state validation and the narrow IR projection already remove some work.
Repeated roster/ledger scans and intermediate views are potential overhead.
A no-change release or IR path cannot be assumed without proving its gates.
Separate actual releases, blocked cases, assignments and reconciliation
actions from scans before proposing anything beyond the shared materializer.
The 19.0% is a category ceiling, with its nested conversion/validation cost
already assigned elsewhere in the exclusive budget. No IR-specific restart
or history simplification is proposed.

The representative 1,538/6,000 hit rate (25.6%) differs from 252/256 and
367/384 in the smaller synthetic sets. The authentic six-week, 14-team
workload has substantial acquisitions and held-player histories. Different
ownership, eligibility, ledgers and priorities can fragment its full-state
key. The synthetic cases reused many more exact states. Existing receipts
do not isolate each cause or its share. Frequency of misses supplies no
proof of decision equivalence. Horizon valuation plus exact solver work is
about 1.2% of attributed CPU; those workstreams remain closed.

**Gates and sequence.** Review the caller census first. Implement the narrow
projection only if a meaningful removable amount is isolated. Require
independent equality across ordinary, IR-heavy and divergent/overflow
controls for all state fields, row and ledger order, exact values, errors and
provenance. Require complete/incomplete path, two-worker/serial, cancellation,
checkpoint and retained parity. Run matched fixture comparisons in reversed
order with production caching and unchanged worker limits, including peak
RSS, cold setup, warm engine and submit-to-retained. Require at least the
existing repeatable 5% whole-workflow fixture screen and no material memory
or cold regression, otherwise stop. A new representative pair requires
review and authorization. Scenario representation can be reviewed next if
its disjoint allocation/serialization cost is measured. No evidence here
establishes a credible route from the separate 344-second extrapolation or
301.23-second historical reference to 120 or 60 seconds.

### Compact-to-reference caller census

**Insufficient representative evidence.** The authorized serial fixture-only
census ran 128 complete paths per frozen family on the default Python route.
At each instrumented call a local shadow projection rebuilt or reused rows
from one exact source roster tuple. It required equal complete reference
objects before returning the original conversion. No shadow state entered
execution. Existing validation was unchanged. Timings cover the conversion
and reference assembly but no downstream validator time; Windows thread CPU
resolution was too coarse for individual synthetic conversions. Use the
paired wall intervals for these small spans, with probe noise disclosed.

| Caller | Ordinary / high-reuse / divergent calls | Rows constructed and sorted | Equivalent rows | Baseline to shadow wall, summed |
|---|---:|---:|---:|---:|
| Final path in simulate_deterministic_season | 128 / 128 / 128 | 6,784 | 6,784 | 8.511 to 6.564 ms |
| PreparedExecution.roster | 1 / 2 / 6 | 118 | 118 | 0.170 to 0.148 ms |
| Weekly miss in PreparedExecution.weekly | 0 / 2 / 17 | 171 | 171 | 0.269 to 0.248 ms |
| Selected plan in acquisition_plans | 0 / 2 / 10 | 129 | 117 | 0.184 to 0.183 ms |

Final conversion ran once per path for league state and final evidence.
PreparedExecution.roster only consumes roster entries; computing its full
reference is a separate potential boundary requiring proof that no conversion
error or authority check is lost. A weekly miss needs full state for release,
eligibility, counters, transactions and ledger. A selected reference plan
needs its full resulting state for commit, scoring and evidence. IR trials,
overflow adapters, alternate enumeration, indexed finish, effective trade
and incomplete-path conversion sites were absent in these sample paths.
The raw receipt keeps per-caller week counts, paths and reuse histograms.
All routine caller projections matched 100% of their source rows. The two
high-reuse plan projections each matched 90-99%; all ten divergent plan
projections matched 80-89%.

The validation probe saw 1/0 full scans/cache hits on ordinary, 7/2 on
high-reuse and 33/29 on divergent. In the divergent fixture all 17 release
validations hit an already accepted state, while the 17 window entries
scanned. Five priority changes scanned on both entry and exit. These are
downstream validation counts, disjoint from conversion timings. Row identity
reuse does not grant a state validation hit.

The paired conversion sums were 2.420 to 2.031 ms ordinary, 4.781 to 3.115 ms
high-reuse, and 1.934 to 1.996 ms divergent. They include row comparison,
index build/rebinding and unchanged reference field assembly. Differences
are about 0.2%, 0.7% and -0.1% of the corresponding instrumented loop wall.
These fractions are screening values rather than end-to-end crossover
results. Index rebuild counts were 1, 5 and 134. An isolated synthetic
232-row shape took about 5.2 microseconds to index and 22.3 microseconds
to compare all assigned rows. The shallow index was 9.1 KiB. If the index
pins an otherwise dead parent, shallow parent tuple plus row objects added
about 16.4 KiB at that size before shared referents. Keep at most one bound
index per preparation, and retain checks on parent identity and player,
modeled owner, slot and raw owner. Preserve original sorting, holds,
availability, eligibility, permission scope, counters, ledger and exact
error order. An unproved lookup or unsupported state uses the original
converter, and each fork keeps independent mutable arrays and ledger.

The synthetic fixtures saw 0, 2 and 17 weekly misses per 128 paths; the
representative run saw 4,462 per 1,000 paths and 21,964 total conversions.
High-reuse and divergent fixture hits were 99.2% and 95.6% versus 25.6%
on Week 13. The sampled roster sizes were 7-32 rows versus the historical
pregame roster's 232. Terminal conversions dominate these samples while
representative IR, weekly and transaction callers are unallocated. The
receipts lack per-caller reuse, conversion duration and validator cache
hits. Do not extrapolate the synthetic net costs into a representative
claim. The representative materialization category's 8.58 CPU seconds
is a 16.2% ceiling before validation, comparisons and unchanged assembly.
Clearing a 5% recurring CPU screen would require removing at least 2.65
CPU seconds, about 31% of that category before critical-path and setup effects.
There is no defensible expected net gain yet.

The smallest further measurement proposed for separate approval is one
128-path frozen Week 13 prefix on the existing default two-worker, ten-path
configuration. Use the same seed and absolute indices 0-127. Select the
corresponding saved ordered evidence for exact comparison; report cache
warmup separately and keep earlier retained results independent. Count
exact caller conversions and sampled row-equivalence/index cost, plus
validator cache hits and measured full scans. Use paired, unpublished
projection comparisons in the same run. Stop if the sampled prefix
miss/IR/roster mix gives no representative coverage, and do not add jobs
under the current authorization. If approved evidence supports the 5%
whole-workflow screen, limit implementation to immutable roster-row reuse
inside to_reference, with no validation-skipping or state cache. Require
exact intermediate state and ordered ledger parity, assignment and error
adversaries, full and incomplete path outputs, checkpoint/cancellation/
recovery and retained provenance before any promotion. Roll back by using
the existing converter before admission. Keep scenario identity and
manager release/IR as later investigation areas and the 120-second and
60-second goals open.

### Representative compact-to-reference prefix

**Proceed to independent implementation review.** One authorized 128-path
Week 13 prefix completed on 4ad0bd8 with two spawned workers, the saved seed,
absolute indices 0-127, default Python execution and production caching.
All ordered path summaries and scenario digests matched the corresponding
1,000-path prefix. Source and simulation configuration identities matched.
The smaller request and final precision look changed their expected request
and precision identities. The prefix was reopened under its own retained
run, SQLite quick check passed, copied snapshot bytes were unchanged and
both workers exited. Engine and submit-to-retained were 16.51 and 22.47 s
under instrumentation. Peak process-tree RSS was 817.7 MiB. This was one
shadow census, with no candidate dispatched.

| Caller | Calls | Equivalent rows / rows constructed and sorted | Baseline to shadow summed conversion wall |
|---|---:|---:|---:|
| Scoring roster lookup | 8 | 1,842 / 1,842 | 4.6 to 3.3 ms |
| Weekly cache miss | 599 | 137,091 / 137,091 | 526.9 to 332.5 ms |
| IR placement result | 4 | 922 / 928 | 1.7 to 1.2 ms |
| IR drop trial | 260 | 59,414 / 59,418 | 202.0 to 146.8 ms |
| IR drop/activation trial | 1,762 | 401,316 / 403,090 | 1,717.3 to 859.9 ms |
| Selected acquisition plan | 267 | 61,151 / 61,418 | 306.1 to 148.6 ms |
| Final path state | 128 | 29,184 / 29,184 | 89.6 to 69.9 ms |

No overflow or incomplete materializer was observed. Every shadow reference
object matched the full original conversion and remained unpublished. Of the
3,028 conversions, 993 reused every row and the other 2,035 reused at least
90%. The 690,920 equivalent rows are 99.7% of the 692,971 rows assembled.
Gross row-allocation time was not independently isolated. The total original
conversion time includes necessary scans, sorting and reconstruction.
With exact comparisons, lookups, index preparation and identical full
assembly, shadow conversion cost 1.562 s versus 2.848 s summed worker wall.
Summed thread CPU dropped from 2.906 to 1.609 s in the paired conversion
intervals. The 1,339 index builds/rebindings and bookkeeping took about
49 ms of summed wall, already included. The one-entry index peaked at
9.1 KiB shallow per worker. Parent retention can add the tuple and otherwise
unreachable immutable rows, about 16.4 KiB shallow at 232 rows before shared
referents. This is a retention estimate, separate from instrumented tree RSS.

Authoritative validation was unaffected. Of 6,470 downstream calls, 1,720
fully scanned (1.835 s summed wall) and 4,750 hit the scoped identity cache
(7.1 ms). Weekly input scanned 599 times. Release scanned/hit 341/258,
blocker detection 432/3,980 and weekly exit 87/512. Explicit swap states
and waiver-priority replacements still scanned. None of these validation
costs is counted as removable through row reuse.

Both workers contributed (68 and 60 paths). The prefix hit 169/768
transitions (22.0%) versus 1,538/6,000 (25.6%) in the representative job,
with 4,090 candidate trials and 1,141 evaluations (32.0 and 8.9 per path,
versus 24.3 and 6.8). Conversions were 23.7 per path versus 22.0 overall.
IR and candidate conversions are materially exercised. The prefix has a
colder cache and heavier activity than the full run. Full-run caller
composition was never measured. Previously accepted synthetic fixtures
were terminal dominated and did not exercise these IR boundaries.

The net conversion reduction is about 45% on the sampled callers,
approximately 1.29 s summed worker wall or 1.30 s CPU. Applying that ratio
only to the earlier 8.58 s materialization CPU bucket would remove about
3.9 CPU seconds (roughly 7% of attributed path CPU), assuming a similar
caller mix. With two busy workers and fixed overhead, that supports
testing an approximately 6% whole-workflow opportunity. It is a screening
estimate, not measured engine or retained speedup. The full 13.23 s
materialization/validation bucket is not a savings budget.

Propose only exact immutable roster-row reuse in
CompactSeasonState.to_reference for separate approval. Bind one bounded
index to the exact prepared snapshot and parent roster tuple. Match player,
modeled owner, slot and raw owner, reconstruct every changed row, preserve
the existing sort and error order, and run the existing state assembly and
authoritative downstream validators. Use the reference converter whenever
provenance or the admission envelope is uncertain. Preserve per-fork state
and ledger, exact invalid-state behavior and all retained/checkpoint
identities. Require independently compared intermediate state, ordered
ledger, error, checkpoint, cancellation and retained parity, then separately
approved repeatable whole-workflow measurements before promotion. No
production code was implemented and no further roster-row census is planned.

### Default-off roster-row reuse experiment

The structural-assessment branch contains one isolated experimental
implementation. `WAR_ROOM_REUSE_ROSTER_ROWS=true` opts a newly prepared,
deeply immutable ordinary-capacity snapshot into one worker/job-local
index of the last exact parent roster tuple. A compact fork inherits
the exact prepared/source binding, with its existing independent mutable
arrays and ledger. A different proven parent replaces the single index.
Changed owner, slot or raw-owner fields produce new rows. The ordinary
converter remains independently callable. Unsupported, mismatched and
overflow sources retain that route. Roster row reuse grants no new state
validation proof. The same sort and state assembly preserve ordering,
source identities, evidence, counters and ledger. The retained parent
index holds a roster tuple, rather than the complete evolving state.

The source and state differential fixtures compare full conversions
and complete season traces with flag-off. The bounded service crossover
ran four 24-path synthetic jobs per existing fixture in reference, reuse,
reuse, reference order. Ordered outcomes, in-job checkpoint summaries,
retained payloads and provenance matched. All jobs drained their workers.
One of two configured workers completed paths in each job.

| Fixture | Engine reference to reuse by pair | Submit-to-retained reference to reuse by pair | Conversions / rows reused of constructed per job |
|---|---:|---:|---:|
| Ordinary | 2.001 to 2.340 s / 2.262 to 2.371 s | 2.052 to 2.421 s / 2.348 to 2.431 s | 25 / 350 of 350 |
| High reuse | 2.474 to 2.387 s / 2.317 to 2.280 s | 2.546 to 2.460 s / 2.407 to 2.368 s | 30 / 958 of 960 |
| Divergent | 2.464 to 2.367 s / 2.265 to 2.305 s | 2.547 to 2.420 s / 2.323 to 2.371 s | 55 / 356 of 366 |

Conversion wall ranged from 1.40-1.45 to 1.51-1.55 ms on ordinary,
3.14-3.73 to 2.23-2.76 ms on high reuse and 2.25-2.28 to 2.59-3.05 ms
on divergent. Per-conversion Windows CPU readings were quantized
(0 or a few ticks) and do not resolve a CPU gain on these workloads.
Index preparation and lookup cost was 0.04, 0.09-0.13 and 0.25-0.29 ms
per reuse job. No experimental fallback occurred in the service fixtures.
Full scans / identity hits stayed at 1/0, 7/2 and 31/25 respectively.
Peak process-tree RSS ranged from 133.1 to 138.0 MiB across the pairings.
The largest shallow index and retained parent rows observed were
1,168 and 2,344 bytes, respectively, at 32 roster rows. At that bound
memory passed the fixture screen. Ordinary latency exceeded 5% in one
ordering. Its time-to-first-task moved from 1.16 to 1.63 s, larger than
the entire latency regression, while the conversion delta was measured
in microseconds. This cannot isolate the cold effect or clear the
ordinary-workload screen. Treat the result as inconclusive. Keep the
experiment local and default-off for review and do not promote it.

For separate authorization, the smallest **already characterized**
representative acceptance workload is the frozen Week 13 baseline at
1,000 paths. The 128-path census confirms transactions and IR calls,
but does not characterize uninstrumented latency variation. Propose
four uninstrumented service runs in OFF/ON/ON/OFF order on the same
revision, fixed snapshot, two workers, ten-path chunks, seed and absolute
indices. Recent control times near 40 s and about 1.5 s spread support
screening for a roughly 2 s gain, with no claim of statistical power.
Use the existing frozen bindings, disposable stores, resource/cancel
guards and exact retained reopening. Preserve the independent full-state
and ledger audits outside measurement. Stop on parity, admission,
resource or lifecycle failure. Require both pairings to improve at least
5% end to end without material engine, cold-start or RSS regression.
A single run per arm or further shadow arithmetic cannot establish
promotion. No representative execution is authorized by this result.

### Roster-row reuse representative disposition

**Defer without promotion.** Four sequential frozen Week 13 forecasts
ran at 4ad0bd8 with one unchanged local experiment diff and the
OFF/ON/ON/OFF dispatch order. Each run used 1,000 absolute paths, two
spawned workers, ten-path tasks, the saved Normal request and one final
precision look. The working-tree diff hash and exact source/request
bindings are in the private receipts. The comparison used common
lifecycle receipts and no stage profiler.

| Run | Engine | Submit to retained | Submit to first task | Steady window | Steady / retained paths per second | Pool shutdown | Peak tree RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01 OFF | 37.666 s | 41.415 s | 4.875 s | 34.404 s | 29.01 / 24.15 | 0.364 s | 810.5 MiB |
| 02 ON | 36.059 s | 39.699 s | 4.766 s | 33.034 s | 30.21 / 25.19 | 0.109 s | 810.6 MiB |
| 03 ON | 34.504 s | 38.219 s | 4.861 s | 31.466 s | 31.72 / 26.17 | 0.103 s | 810.7 MiB |
| 04 OFF | 37.947 s | 41.599 s | 4.839 s | 34.841 s | 28.64 / 24.04 | 0.191 s | 811.8 MiB |

Submit-to-retained gains were 4.14% and 8.13% independently. The first
pair misses the 5% gate. Combined OFF/ON means were 41.507/38.959 s
submit to retained (6.14%), 37.807/35.282 s engine and 34.623/32.250 s
steady. Most of the gains occurred in steady execution (1.370 and 3.375 s
shorter), with negligible first-task changes and small variable shutdown
effects. Both children completed 510/490 paths in every run. Median
ten-path tasks were 0.666/0.644/0.614/0.677 s in run order, with observed
extremes of 0.495-2.179 s and per-worker intertask gaps of 0.09-0.14 s.
Host configuration and workload bindings matched. Preflight CPU varied
from 1.4% to 14.6% and available memory from 15.7 to 16.3 GiB. One pair
per order cannot separate all host effects. No material cold or tree RSS
regression was observed on this workload. Direct parent-row retention
was outside the low-overhead comparison; retain the earlier bounded
9.1 KiB shallow index and 16.4 KiB parent-row estimate per worker.

All 4,000 ordered path and scenario summaries matched the accepted
checkpoint exactly. Normalized retained analytical payload, source and
configuration provenance, and precision outputs matched after checking
the per-execution nonce/build and timestamp envelopes separately. All
runs reopened exact retained and shared results, passed SQLite integrity
checks, preserved copied source bytes and drained both workers. Precision
remained unmet. Complete intermediate state and ordered ledger parity
remain covered by the earlier focused tests. This harness does not
independently attest to every intermediate state or exercise durable
restart.

Retain the ordinary-workload screen as unresolved. Its slower synthetic
pair delayed first-task start by 473 ms against 369 ms total regression.
No source evidence isolates index setup, imports, retained memory,
eligibility checks or recurring conversion as a material cause. The
representative paired result supports a steady-work opportunity but does
not establish a repeatable 5% submit-to-retained gain. No specific
correctable cost was demonstrated, so keep the experiment local and
default-off, defer it without revision or another benchmark, and take the
remaining materialization/validation attribution to independent review.
No 120- or 60-second objective is accepted.

### Scenario execution investigation

The roster-row workstream is closed to active development and deferred
without promotion. It produced positive representative evidence, including
roughly 6.8% shorter mean steady windows, but its 4.14% first pairing
missed the 5% gate. The 8.13% reverse pair and 6.14% combined improvement
do not waive that failure. Preserve the ordinary-case and lifecycle
limitations above. The implementation, tests, synthetic crossover and
sanitized findings are archived on local branch
`experiment/roster-row-reuse-local` at
`8b70d90e981b66ce7c7dc9f0fde2328d75c92878`. Preserve private receipts
in the original structural assessment worktree. New work starts at
authoritative `4ad0bd8ed63d33e7e50443d657be7c3e04d19518` with the
experimental source absent. Materialization and validation remains open
but inactive. Manager release and IR follows scenario work when justified.
Do not count the same conversion saving in both categories.

#### Exact scenario lifecycle

| Scope and source | Current work and classification |
|---|---|
| Job and worker, [monte_carlo_parallel.py](../src/fantasy_football/monte_carlo_parallel.py) _initialize_worker/_run_worker_chunk and [monte_carlo.py](../src/fantasy_football/monte_carlo.py) run_monte_carlo_path | Worker owns one snapshot-bound lineup workspace. First eligible path constructs PreparedNormalOutcomes. Reuse is bound to the snapshot workspace, exact model object, seed, model parameters and index mode. Worker task ranges use absolute indices. The default stores no draw matrix. |
| Prepared inputs, [player_outcomes.py](../src/fantasy_football/player_outcomes.py) _prepare_tables/_prepare_index_coordinates | Sort and filter canonical player-weeks, retain means, sigmas, key suffix bytes, digest prefixes and validated index coordinates. Partial week, custom models and overrides use their established contracts. share_normal_preparation and bounded reuse_matched_normal_scenarios are request-local and gated; matched reuse is for the same realization across arms, not across independent paths. |
| Each path and player-week, PreparedNormalOutcomes._draw_scenario and ProvisionalNormalModel._standard_normal | Build the path prefix from the saved seed and absolute index. There is no mutable RNG initialization or stream state for this Normal model. Append player, season, week, version and parameters. Derive two SHA-256 counter digests per projected row, then two uniforms and the exact scalar Box-Muller result. Apply the same binary64 mean/sigma arithmetic and finite guard. Missing projections produce deterministic zero with no draw. The measured built-in model is conditionally independent and has no correlation transform. Other models retain their distribution and correlation contracts. Independent key-dependent draws and scores are necessary. |
| Each path and player-week, _draw_scenario/_score_index_for and [season_simulator.py](../src/fantasy_football/season_simulator.py) _preflight/_validate_scenario | Allocate one immutable RealizedPlayerScore for each row, append the same object to the ordered tuple and index by player/week during generation. The exact latest scenario and immutable source binding allow the prepared index. Other inputs receive the original strict record, finite, duplicate and scope validation. Partial-week transforms in monte_carlo._partial_week_draws cannot borrow the original prepared index. The current path already eliminates a second ordinary full index construction. |
| Per path and scoring week, season_simulator._freeze_and_score/_scenario_week_scores | Retrieve exact values by starter and week. The optimized route supplies frozen-lineup scores to weekly and postseason scoring; traces and observed/partial workflows can require original score records and order. Preserve math.fsum order, missing-starter errors, actual assignments and evidence. A compact view must prove exact coverage for each consumer before replacing an object. |
| Per path, player_outcomes.scenario_digest and monte_carlo._scenario_digest | Scenario label binds model, seed and absolute index. SHA-256 hashes exact ordered canonical JSON of player/season/week/points. The prepared route reuses prefixes and Python finite-float repr; generic encoding remains for other inputs. The prepared route visits scores again to build row strings, join, encode and hash. The digest and its exact bytes are required. Intermediate string/bytes representations and the extra traversal are candidates for reduction. |
| Per path, checkpoint or job, MonteCarloPathSummary, [monte_carlo_execution.py](../src/fantasy_football/monte_carlo_execution.py) _checkpoint_core, and application provenance in [app/service.py](../src/fantasy_football/app/service.py) | Ordered path summaries retain absolute index, scenario ID/digest, status and exact team outcomes. Checkpoints serialize ordered prefixes with source/config/model/precision identity. Retention publishes analytical summaries and provenance. Full scenario score matrices are not part of those published payloads. Complete/incomplete semantics and ordered recovery remain unchanged. |

#### Cost and proposed measurement gate

The Week 13 profiled run measured 13.05 exclusive worker CPU seconds
in prepared generation and 2.56 in scenario identity. The first spans
key assembly, SHA counters, integer/float transforms, outcome math,
record creation and the prepared index together. The second combines
serialization and hashing. The ordinary fast path's non-scenario
preflight is separately attributed, and strict scenario validation was
not isolated as significant on the profiled fast path. Existing receipts
cannot split these leaf costs. Digest elimination itself is an
unattainable ceiling and would still be only about 1.28 seconds of
ideally balanced worker wall on the 32.53-second profiled job. This
is below 5%. The whole 15.61-second family includes necessary draws and
identity work. No measured material saving or safe new bulk algorithm
has been established.

Prefer measuring direct construction and exact byte assembly before
considering a new compact outcome representation. Existing outcomes
already share score objects between index and ordered evidence. A
compact view may avoid allocations only if it serves both consumers
without rebuilding them. A byte assembly prototype could remove a
joined intermediate or fuse an exact digest pass, but actual SHA
and canonical serialization cannot disappear. Bulk loops must retain
the same counter inputs, numeric operations/order and all realized bits.
Keep per-worker immutable data plus bounded path buffers and avoid
retaining temporary path matrices across chunks. Changing the public
scenario format or native runtime is outside scope.

Propose one isolated local CPU diagnostic, subject to separate review and
authorization. Use a generated frozen shape of 1,064 players and six
weeks (6,384 rows) and a small sentinel fixture, with a declared missing
projection mix checked against saved aggregate evidence where available.
No season, HTTP service or authentic snapshot is required. Cap the
experiment at 64 absolute paths per shape, reused across paired probes,
and 120 seconds total, including cleanup. Use the same built-in model
parameters and deterministic seed on both sides. Compare the untouched
prepared generator against diagnostic-only batched spans. Separately
time key/counter construction and hashing, scalar transform, row/index
creation from precomputed inputs, strict validation, canonical byte
assembly and final hashing. Observe dispatch/temporary allocations as
residual. Use repeated aggregate spans instead of per-row Windows CPU
timers, report wall and thread CPU, alternate ordering and include an
unmodified control. Matched stage costs are disjoint where directly
measurable; nested or replayed spans must be identified rather than
summed. Track allocation/RSS overhead without conflating probe retention
with the production worker.

Require bit-exact points including signed zero, identical row/record
order, complete scenario labels and byte-for-byte digest inputs. Compare
to the independent built-in reference on normal, missing, extreme finite,
out-of-order absolute indices and invalid/partial or unsupported inputs.
Measure any proposed representation's complete pack/decode and downstream
index overhead before asking for implementation. Stop on parity errors
or if recurring removable work cannot plausibly clear 5% whole-workflow.
For the profiled 32.53-second workload that screen requires roughly
3.25 removable summed worker CPU seconds in a best-case balanced
two-worker extrapolation. This is a screening budget, not a promised
benefit. Independent review precedes any implementation, and retained,
checkpoint and lifecycle parity gates remain open for a future candidate.
The 301.23-second historic observation and 344-second extrapolation
remain workload-specific. No route to 120 or 60 seconds is established.

### Isolated scenario diagnostic disposition

**Insufficient evidence for implementation.** The approved synthetic
diagnostic ran at 4ad0bd8 with no season or service jobs. The
representative-shaped fixture used 1,064 players, weeks 13-18, the saved
conditionally independent Normal model (4.0/0.2) and seed 20261030. It
matched sanitized saved aggregate counts of 2,516 present, 1,732 explicit
zero and 2,136 missing player-weeks. Effective availability was positive
on 2,516 rows. It matched identifier widths and the player injury
distribution. Projection magnitudes, player-week correlations in inputs,
availability clustering and source bindings were generated independently.
The model applies no cross-player correlation transform. Each path created
6,384 rows and index entries, shared the score objects between the tuple
and index, and generated 4,248 Normal draws (8,496 SHA draw counters).
Missing rows still construct outcome/index records but skip draws.
The 48 shaped paths produced 306,432 outcomes and 203,904 draws. The
nine-row sentinel used eight paths in nonsequential order. The measured
cell completed in 4.33 seconds within the 120-second budget.

All reference comparisons passed. Ordered binary64 score bits, index
contents, scenario labels and canonical JSON bytes/digests matched the
unchanged built-in reference and strict validator. The sentinel exercised
explicit signed zero input, a subnormal projection, a 1e300 finite
projection, missing rows and invalid path indices. Separate checks proved
signed-zero digest distinction, stale/distinct snapshot proof rejection,
and strict rejection of duplicate and nonfinite scores. This validates
the isolated scenario boundary. Full-season replay and retention were
outside this execution.

| Representative-shaped stage, 48 paths | Wall time | Interpretation |
|---|---:|---|
| Untouched prepared generation | 630.70 ms | Includes draws, outcome creation, index and scenario |
| Untouched prepared identity | 129.83 ms | Includes ordered traversal, row formatting, serialization and hash |
| Immutable worker preparation | 58.24 ms | Once, including source shape proof; isolated tables 27.30 ms and coordinates 1.84 ms are separate replay probes, not additive |
| Path key | 0.14 ms | Scratch stage |
| Key concatenation and SHA counters | 288.48 ms | Includes staged counter buffer |
| Uniforms, Normal math, scaling and finite checks | 124.72 ms | Includes staged numeric buffer |
| Score records and list | 230.05 ms | Allocation combined with Python iteration |
| Index and mapping proxy | 15.04 ms | Scratch index built from existing score objects |
| Tuple and scenario | 0.82 ms | Final construction |
| Float repr and row fragments | 109.75 ms | Ordered traversal and formatting mixed |
| Join and UTF-8 encode | 4.88 ms | Scratch probe |
| Final scenario SHA | 4.88 ms | Scratch probe |
| Strict scenario validation | 146.42 ms | Alternative path, not additive to prepared generation |

Aggregate Windows thread CPU was 640.63 ms for prepared generation and
125.00 ms for identity. Individual leaf CPU measurements were quantized,
so exclusive stage comparisons use coarse wall intervals. The disjoint
staged generation sum was 28.55 ms above the integrated interval and the
staged identity sum 10.32 ms below it. Leave that difference unattributed.
Separate loops, scratch containers, GC and host effects prevent assigning
a clean residual or inferring a speedup. The untouched intervals and the
staged probes alternated order within the same set of absolute indices.

Canonical payloads were 202,252-202,468 bytes per shaped path. The tuple
occupied about 50 KiB shallow, and records 64 bytes each excluding
referents. A separate allocation-traced path peaked at 906 KiB for
generation with the index and 1.50 MiB with identity assembly; the
unindexed probe peaked at 602 KiB. Process RSS peaked at about 62.6 MiB
with both oracle and diagnostic objects live. The workspace retains the
latest scenario and index, not a matrix of path outcomes. Staged
buffers and oracle allocations are diagnostic overhead.

Exact counter draws and numerical outcomes are necessary. The largest
representation candidate is score construction, but the 230 ms replay
includes necessary retained rows and iteration. Applying its entire
36% share to the authentic 13.05-second generation bucket gives a loose
4.8 summed CPU-second ceiling. It would take roughly two thirds of that
ceiling to meet the 3.25 CPU-second whole-workflow screening budget
before replacement or consumer costs. No such removal was demonstrated.
The index is already built once, with no duplicate score objects.
Identity's required repr, ordered bytes and hash dominate its stage.
Even elimination of all 2.56 authentic summed identity CPU seconds
would miss 5%, and join/encode is only a small part of it. Direct typed
outcomes or fused formatting remain hypotheses with round-trip,
numerical, validation and memory risks. No standalone digest, compact
format, bulk math or native implementation is authorized or recommended.
Preserve the local receipts for independent review. The next meaningful
Package 2 decision can consider the subsequent manager release/IR stage
without charging previously measured conversion savings again. The
120-second and 60-second objectives remain unestablished.

### Draw-key closeout and manager release/IR investigation

The owner accepted the isolated scenario diagnostic and its exactness
checks. The 48 shaped and eight sentinel paths matched ordered binary64
scores, index contents, scenario identity and exact canonical bytes and
digests. The shaped workload used 1,064 players, 6,384 rows and index
entries, 4,248 Normal draws and 8,496 SHA counters per path. The tuple
and index shared score objects. Preserve synthetic magnitude and
availability limits, staged-loop and buffer overhead, the unattributed
difference from untouched execution and lack of a whole-season run.
Scenario generation is inactive for implementation. Keep score-object
representation deferred and close standalone scenario identity work.

In [player_outcomes.py](../src/fantasy_football/player_outcomes.py),
ProvisionalNormalModel._standard_normal independently encodes the whole
compact JSON key and hashes two counter variants. The production
PreparedNormalOutcomes path already partitions the same bytes. Its
constructor encodes the draw namespace and seed per worker/workspace.
_prepare_tables sorts and filters rows and pre-encodes player ID, season,
scoring week, model version and parameters per player-week. This leaves
the ASCII absolute index to format once in _draw_scenario. Missing
projections skip draws. For every other row, hash the joined prefix and
suffix once, clone the intermediate hash once, append 0x00 and 0x01 to
the independent states, extract two digests, interpret them big-endian,
and use the existing binary64 uniform and Box-Muller operations. The
Normal route has no stateful per-path RNG initialization. Its conditional
independence leaves no correlation transform to optimize. Custom models
and strict fallback preserve their own interfaces.

An exact per-path prefix hash is conceivable, and sequential SHA updates
would preserve the canonical byte stream. For the saved seed, the prefix
is 51-53 bytes at indices 0-999, shorter than one 64-byte SHA-256 block.
It therefore cannot reuse a completed compression block at that boundary.
It could avoid key concatenation or copying part of the input, but adds
one hash-state copy and update per non-missing row before the existing
counter split. A second cached counter-specific stream cannot be created
without changing the byte order. No source-level proof shows a material
benefit. The staged 288.48 ms combines assembly, two counter digests and
scratch buffering, with no isolated avoidable portion. Do not treat that
interval as a savings budget, request another scenario benchmark, or
change draws, formatting, digest bytes or validation.

#### Manager release and IR boundary map

| Boundary | Necessary work and existing reuse | Potential overhead to isolate |
|---|---|---|
| PreparedExecution.weekly and execute_weekly_essential_transactions | Exact weekly cache avoids re-executing identical transitions. Misses enforce modeled phase, supported policy, authoritative state validation and acting teams. Workspace caches source-bound ownership and indexes projections, players and roster slices. | Track only executed release/IR work. Cache misses do not prove reusable decisions across different ledgers. |
| automatic_rosters.release_modeled_drops and evolving_state._replace_availability/_append | Index the latest path drop record per player. Match HOLD status, prior/prohibited cycle, hold-until cycle, source clearance and modeled waiver delay. Release only source-authorized modeled drops, append evidence in existing order, validate. Removing a drop with identical visible hold fields changes release. | Bound repeated full ledger/availability scans and per-release tuple sorting/reconstruction. Count unchanged and changed windows separately. A smaller history index would need path-local invalidation and cannot omit controlling drops. |
| automatic_rosters.reconcile_ir and weekly_transactions._required_ir_blockers | Derive reserve and ordinary slots, eligible actors, injured players and recovered reserve occupants. Per-week projection or strict evidence governs eligibility. The projected blocker path already uses a validated team roster and cached week records; strict/overflow paths retain reference authority. | Identify repeated roster/slot scans and temporary sets/groups on the same immutable input. Rebuild views after the selected placement or recovery changes roster membership, slot, evidence or team capacity. |
| CompactSeasonState.place_on_ir/activate_from_ir/drop_player and reconcile_ir trial branches | Preserve candidate team/player/slot and trial order, drop protection and unknown ownership errors, normal limits and overflow permission. Use path-private compact forks for ordinary branches and reference transitions where permission requires them. Preserve atomic swap and drop/activate ordering. | Count intermediate branches, repeated invariant queries and scans separately from reference conversion or validator work. Existing narrow IR trial projection, prepared indexes, fork isolation and scoped validation already remove some repeat work. No pruning or relaxed checks. |
| reconcile_ir candidate selection and commit | Compare full-horizon exact projected values using the existing membership/week cache, ownership and player tie keys, and canonical candidate roster tie order. Commit only the selected state and ordered ledger. Preserve unresolved/error behavior and stop semantics. | Measure key construction, roster scans and ledger suffix work without reopening solver/valuation. Candidate-dependent inputs cannot become static just because the source projections are immutable. |

Week 13 measured 10.05 exclusive summed worker CPU seconds in combined
release/IR (19.0%) and 19.75 inclusive. The latter includes work already
charged elsewhere. Conversion and authoritative validation belong to
their own categories; previously measured IR trial roster-row conversion
savings cannot be reused here. The category includes necessary actions and
no measured removable share. For the profiled 32.53-second service run,
roughly 3.25 summed CPU seconds, about one third of the entire exclusive
release/IR category, is the ideal balanced two-worker screen for 5%.
Real headroom would need to survive critical-path and overhead effects.

Rank the source hypotheses for attribution before implementation.
First inspect repeated release history/availability traversal and tuple
construction on actual release workloads. Second isolate unchanged
roster and eligibility queries in IR, especially between failed trials.
Third quantify remaining branch and tie-key bookkeeping only after
excluding conversion, validation and valuation. Preserve all exact
candidate paths, ordering, errors and ledger semantics. No specific
implementation meets the screen yet.

The existing representative receipts retain ordered path summaries,
scenario identities, timings and counters, not complete pre-window
states/ledgers, hold provenance and eligible actor context. They cannot
supply a faithful isolated replay. No replay may synthesize those inputs
from final records. If separately approved, the smallest useful new
capture is one frozen 128-path Week 13 prefix with the existing two
workers and ten-path tasks, compared with the saved exact ordered prefix.
Use bounded nested spans and aggregate event counts to separate release,
IR preparation, trials, application, conversion, validation and valuation.
Record counts by executed/no-op and observed phase. Save at most 24
pre-window cases, stratified across no-op, release and active IR when
actually observed, with exact state, policy, eligible teams, source and
ledger. Replay only those bound cases offline against the unchanged
reference if checkpoints have enough context. Use actual frequencies
from the prefix, not the selected replay sample, for weighting. Stop
if the prefix fails parity or does not exercise the material branches.
Existing synthetic cases underrepresent the authentic caller mix.
No measurements or implementation are authorized by this reassessment.
The 120- and 60-second objectives remain open.

### Representative manager release and IR diagnostic disposition

**Defer all three implementation hypotheses and return for a broader
Package 2 reassessment.** Scenario generation, standalone identity
optimization and score representation remain deferred. The only new
forecast was the authorized frozen Week 13 prefix at 4ad0bd8. It completed
128/128 paths at indices 0-127, with two spawned workers (70 and 58
paths), seed 20261030, ten-path tasks and default policy, draws and caches.
Engine time under the diagnostic was 8.967 s and submit-to-retained time
12.689 s. Peak process-tree RSS was 812.9 MiB. The source digests and
frozen simulation identity matched. The shorter path budget correctly
changed request and precision identities. Every ordered path summary
and scenario digest matched the saved 1,000-path prefix. Exact result
reopening and SQLite integrity passed, copied source bytes were
unchanged and both workers exited. The final precision look stopped
at 128 paths with precision unmet. No retry or extra submission ran.

The prefix hit 164/768 weekly lookups (21.4%) versus 25.6% in the earlier
1,000-path run. All 604 misses invoked release and IR processing.
There were 642,656 availability visits, 27,400 ledger rows scanned,
1,398 held rows and 1,398 actual releases, plus 536 committed IR
ledger records. IR attempted 98 placements, 7,958 drops, 1,326
activations without a drop and 7,608 activations with a drop.
The collector classified each miss once by priority as 220 competing,
128 release and 256 unchanged windows. The label is not the total for
any overlapping action. Planner activity was 648 calls and 1,206
evaluations. The 3,068 conversions (24.0 per path versus 22.0 in the
full run) and about 9.4 candidate evaluations per path versus 6.8
mark this prefix as comparatively cold and transaction-heavy.

The first two windows per category per worker were captured in that
worker's observed order, with a hard cap of 12 per worker. Twelve
private source-bound snapshots of the pre-window state replayed through
the unchanged Python weekly executor in fresh workspaces. Four were
competing, four release and four unchanged. Six contained hold inputs
and actual releases. Four covered placements, no-drop activations,
drop trials, drop-and-activation trials and committed IR. No overflow
or incomplete case was observed. All replayed windows matched the
complete resulting state, ordered ledger, acquisition decisions,
captured ordered trial/order/eligibility results, and sampled IR
valuation inputs and outputs. Trial rejections surfaced in the exact
captured order and shape where observed. The replay did not execute a
different manager model. Neither this selected sample nor the retained
prefix attests to all intermediate states, all unselected trial details,
all error paths or durable restart. Replays are not frequency weights.

| Probe interval | Summed worker wall | Interpretation |
|---|---:|---|
| Release parent inclusive / exclusive residual | 494 / 152 ms | Parent exclusive residual includes eligibility and availability traversal plus probe bookkeeping |
| Release ledger scan / availability tuple construction / ledger append | 2.4 / 148.1 / 14.2 ms | Separate nested spans, ledger append includes some other trace contexts |
| IR parent inclusive / exclusive residual | 3,555 / 311 ms | Residual includes phase orchestration, nonseparable candidate bookkeeping and probe work |
| IR eligibility scan / blocker exclusive / roster query | 44.2 / 37.7 / 277.3 ms | Roster queries include other callers; blocker inclusive time includes nested checks |
| IR tie-key exclusive / drop ordering | 43.8 / 62.4 ms | Excludes nested valuation |
| Activation exclusive / drop / placement / fork | 720.8 / 110.5 / 11.2 / 152.0 ms | Actual trial mechanics; drop/fork include other contexts |
| State conversion / validation | 1,329.9 / 939.1 ms | Separate categories, not manager savings |
| Valuation exclusive / exact solves / cache key and lookup | 466.3 / 775.0 / 159.4 ms | Separate categories and all-context sums |

Intervals are summed across concurrent workers. Nested inclusive times
overlap; all-context spans do not partition release or IR alone. Use
aggregated wall intervals for the smaller spans because Windows CPU
timers are quantized. Trace collection and diagnostic source-level
wrappers add work. The ordinary representative context remains 10.05
exclusive summed manager CPU seconds per 1,000 paths, not this
instrumented job's wall time or inclusive manager spans.

- **A, release history and availability.** Ledger scanning itself was
  2.4 ms. Even treating the entire observed release residual, tuple
  work, ledger appends and history scans as removable gives about
  0.32 s of summed worker wall on 128 paths, roughly 1.24 s in an
  optimistic balanced 1,000-path extrapolation (under 4% of the prior
  32.53 s diagnostic). Most of that is required work. Batching tuple
  updates remains unproved and must preserve history, release order,
  clearance, expiry and evidence. A prior-drop index would need to
  track the latest same-path drop, re-entry restrictions and ordered
  ledger mutations independently per fork. The ledger scan itself
  cannot justify its preparation and memory.
- **B, repeated IR queries.** Even all observed roster queries plus
  eligibility scan and blocker residual total about 0.36 s of summed
  worker wall, or roughly 1.4 s in the same optimistic extrapolation
  (about 4.3%). Many queries already reuse immutable roster slices
  or authoritative validation. Reuse needs exact source, state,
  owned assignments, eligibility, week, locks, hold and permissions,
  invalidated by position and availability mutations. No measured
  removable subset clears the gate.
- **C, branch and tie bookkeeping.** Fork, drop order and exclusive
  tie-key together were about 0.26 s summed wall across their broad
  spans, an optimistic 1.0 s at 1,000 paths (about 3.1%). Activation
  dominated measured trial mechanics, but legality and application
  remain necessary. Do not move those checks into an imagined savings
  bucket or add conversion, validation and valuation savings. Failed
  branches must stay isolated; every candidate, order, exact valuation
  and selected ledger effect must remain identical.

These are separate ceiling illustrations, with overlap and no plausible
defensible net savings estimate. Do not add them together. Existing
representative observations and the 344-second/301.23-second references
still do not establish a route to 120 or 60 seconds. Preserve receipts
and closed/deferred workstreams. Request no further diagnostic or
implementation before independent review and broader Package 2
reassessment. Package 1 and Package 3 remain separate.

### Native boundary and technology

Python owns canonical admission, source authority, request and checkpoint
identity, orchestration, progress, retention and publication. Prepare a
versioned typed batch from one verified snapshot and explicit policy.
PreparedSeason provides dense IDs, projections and eligibility.
PreparedExecution and CompactSeasonState supply weekly phase ordering, state
invariants and reference adapters. Team indexes and immutable arrays inform
the native layout. Typed acquisition and horizon inputs provide a starting
point for a later coarse decision API. The native runtime would eventually
retain isolated path state across weeks and emit ordered results and ledger
deltas. Python remains the independent oracle and rollback. The web client
and existing public contracts continue to consume the same evidence.

| Technology | Fit and constraints for this repository |
| --- | --- |
| Rust with PyO3 and maturin | Preferred candidate for persistent typed path state, checked or arbitrary-width integer arithmetic, and ownership-controlled speculative transactions. Establish a Windows compiler/linker and pinned wheel build before selection. Coarse GIL-free batches could share preparation with isolated states. [PyO3 distribution](https://pyo3.rs/main/building-and-distribution) |
| C++ with pybind11 | Comparable control over indexed state, custom exact integer representations and GIL-free batches. Requires a Windows compiler, wheel ABI matrix and explicit review of ownership, bounds and overflow. Use if an existing library or deployment advantage offsets the integration cost. [pybind11](https://pybind11.readthedocs.io/en/stable/advanced/misc.html) |
| Numba | Feasible local experiment with pinned Windows wheels and typed NumPy buffers. Its nopython JIT and GIL release suit bounded loops. Fixed-width arithmetic needs an explicit exactness guard. JIT startup, memory and mutable state integration weigh against choosing it for the entire season engine. [Numba JIT](https://numba.readthedocs.io/en/stable/user/jit.html) |
| Cython | Ahead-of-time extension with typed memoryviews and a narrow migration from Python. Windows compiler and wheels still need a build path. Python objects require the GIL, and exact integer semantics require deliberate representation and overflow handling. [Cython memoryviews](https://docs.cython.org/en/latest/src/userguide/memoryviews.html) |
| NumPy | Useful for typed input preparation and well-bounded bulk transforms. Complex candidate search, ledger mutation and deterministic tie ordering still need explicit kernels. Larger broadcast temporaries, float reduction order and random stream changes require review. [NumPy broadcasting](https://numpy.org/doc/stable/user/basics.broadcasting.html) |

The isolated prototype uses Numba on Windows CPython 3.12. Rust and C++
compilers were unavailable in the local toolchain search. The prototype
exercises the existing exact unlimited lineup objective in a coarse batch.
Python normalizes binary64 score units by a shared power of two and proves
the signed integer sum bound before admission. Dense native masks solve
legal assignments and preserve the exact score, filled-slot count and
stable player-ID tie order. Inputs outside the typed envelope use the
existing Python solver. Provenance, scoring sums, scenario draws, transactions
and retained output stay in Python. Native scenario work would need explicit
proof for RNG streams, float operation ordering and fused operations.

### Native migration and compiler gates

1. Admit one optional solver batch only where measured cache misses and batch
   sizes justify it. Preserve production caching. Measure candidate packing,
   exact fallback frequency, horizon assembly, cold startup and memory at the
   whole-workflow boundary. Require exact independent parity before any
   default-on decision.
2. Evaluate a conventional native weekly kernel when workloads justify
   moving candidate legality and valuation together. Carry persistent
   occupancy, counters, waiver order, locks and provenance-bound permissions
   per path. Publish exact deltas and reconstruct authoritative ledgers.
   Establish complete and incomplete path parity, retained identity and
   checkpoint replay before widening the dispatch envelope.
3. Evaluate bounded native threads as a separate lifecycle experiment. Release
   the GIL only around typed work, share immutable preparation and isolate
   mutable path state. Maintain one resource budget across Python processes
   and native threads. Commit ordered absolute indices, checkpoint at existing
   boundaries and test cancellation, progress, shutdown and concurrent requests.
   The observed 1.26 to 1.38 seconds before the first worker task informs
   startup design separately from recurring computation.
4. Add a typed domain execution planner only after a conventional native
   baseline exists. Its operations can include scenario preparation,
   eligibility, assignment, valuation, roster transition and scoring.
   Specialize by verified league rules, scoring, roster constraints, manager
   policy and horizon. Hoist proven invariant work, plan memory, batch jobs
   and fuse only operations whose order and numerical behavior remain exact.
   Bind reuse to source and policy identity and retain deterministic replay.
5. Consider specialized code generation only if the planner and native
   baseline expose material remaining dispatch or representation costs.
   Compare LLVM ORC and Cranelift on compilation latency, generated-code
   performance, portability and validation burden. Cache specialization
   only with exact rule, input and code identities. Require cold and warm
   improvement over the existing native baseline, rollback and independent
   exactness review before runtime code generation. [LLVM ORC](https://llvm.org/docs/ORCv2.html)
   [Cranelift](https://cranelift.dev/)

## Phases and promotion gates

The table records earlier evidence and sequencing. Follow the current
Package 2 priority above for the next proposed implementation.

| Phase | Deliverable and dependencies | Exit gate or stopping condition |
|---|---|---|
| **0. Diagnostics - complete** | Freeze reproducible Week 13 workloads, distinguish cold setup from recurring season and transaction work, and retain the diagnostic profiles. | Existing sample identifies major costs. No representative latency claim. Keep the rejected occupancy-scan evidence. |
| **1. Exact implementation increments - complete** | Integrate bounded conversion, immutable preparation and score/scenario reuse through #275-#280 with exact fixture checks. | Existing independent parity and release limitations stand. Preserve the cases where a fast path is unavailable or adds cold cost. |
| **2. Consolidated checkpoint - complete** | Compare both approved revisions over the eight frozen Week 13 runs with exact retained and path parity. | Product accepted the observed forecast gain and inconclusive add/drop latency. WR-008 and WR-025 stay open. |
| **3. Persistent automatic IR window - closed** | Extend the existing compact parent/branch model through one supported IR window, with a single reference handoff to unchanged acquisition and scoring. Preserve strict, overflow, partial, timed-trade and unsupported route boundaries. | Use the exact fixture and separately authorized eight-run synthetic gate above. Require repeatable 5% active-fixture engine improvement in both matched orderings, with no material ordinary regression. Preserve the current path if net gain disappears or proof requires weaker validation. |
| **4. Indexed weekly decisions and scoring handoff** | Extend one validated boundary at a time through release, waiver and free-agent passes, exact roster transitions, lineup/valuation inputs and frozen scoring. Reuse the current pass ordering, exact solver and ledger. Keep postseason standings, supported trade adapters and unresolved provenance behavior authoritative. Admit each newly supported case explicitly. | Require full differential state/trace parity at each boundary. Before calling the season path ready for broader measurement, target at least 15% cumulative whole-engine improvement against the accepted integrated revision in both orderings of an agreed CGL-shaped active fixture. Compare ordinary, vacancy-heavy and IR-heavy controls. If allocation savings shift into validation/setup or only affect rare branches, keep the proven subset and reassess. |
| **5. Batch and compiled feasibility decision** | Reprofile only the remaining material stage. Compare structural batching against at most one selected compiled candidate in a separately bounded fixture spike. Build no parallel product engine. Record dependency, cold install/build, exactness and maintenance costs. | Require at least 15% net improvement on the targeted warm stage and 5% whole-workflow engine improvement in both controlled fixture orderings, with no material cold or memory regression. Drop a candidate if correctness, packaging or transfer cost erases the gain. If Python meets the objectives, omit compilation. |
| **6. Scheduling, resource and workflow integration** | Tune proven chunk, transport and preparation costs within current limits. Demonstrate the same path core for baseline and supported acquisition/trade evaluation. Verify queue responsiveness, cancellation and restart integrity, serial/worker replay and retained publication. Distinguish cold startup, steady path cost and interactive submit-to-retained results. | Preserve the existing 100 ms responsiveness requirement, resource policy and normal cancel/lease checkpoints. Proposed regression screen is no more than 5% growth in peak tree RSS or ordinary/interactive median beyond measurement noise, within stricter applicable resource limits. Any unresolved deterministic or lifecycle defect blocks promotion. |
| **7. Representative performance acceptance** | Seek separate approval for the smallest matched workload budget after fixture gates, beginning with 1,000-path forecasts and named interactive requests. Consider 5,000 and then 10,000 only after improvement, exact parity, real memory headroom and a newly approved budget. Record accuracy, precision and output usability separately. | Keep the 10,000-path/120-second milestone, 60-second engineering objective and 5-10-second stretch. Report the actual gap when a budget or configuration is insufficient. Use sufficient samples under a separate approved plan for any p95 claim. WR-025, release acceptance and an explicit decision on Package 3 remain separate. |

The numeric fixture screens above are proposed engineering decision thresholds.
They do not revise release obligations or authorize an expanded workload.
Graph a time budget for setup, weekly decisions, scenario generation/scoring,
aggregation and retention at each accepted phase. Require an estimate of the
maximum end-to-end improvement before authorizing the next costly experiment.
Stop on the first unexplained identity, legality, numerical, checkpoint or
resource regression. Roll back to the last reviewed phase if the optimization
does not survive end-to-end measurement. No benchmark-driven increase in
precision tolerance, changed manager behavior or unsupported eligibility is
part of this roadmap.
