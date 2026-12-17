# Exact season-kernel performance roadmap

**Status** Proposed for independent technical and product review. The
[accepted Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
closes the initial measurement phase. Package 2 remains the primary
development priority, and Package 3 is paused. This roadmap proposes gated
steps toward persistent indexed execution. It grants
no implementation, authentic execution or 10,000-path benchmark authority.
[METHODOLOGY](METHODOLOGY.md), [DATA](DATA.md),
[TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md), [VALIDATION](VALIDATION.md) and
[WR-008](BACKLOG.md#simulation-performance-evaluation) retain their authority.
Any change to analytical or modeled manager behavior requires explicit
product-owner approval after discussion with Timmy.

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
Preserve the compiled prototypes and complete-result differential fixtures.
A future native candidate needs a self-contained recurring domain with few
Python crossings. Transaction decisions, path state and ordered ledgers
may need to migrate together. Representative workload evidence and separate
approval precede any rewrite, planner or compiler work.

The next proposed Python slice is worker-local immutable postseason routing
preparation. Build round/period mappings, graph nodes and source routing
indexes once for one validated snapshot and supported bracket configuration.
Reuse those inputs through seeding and weekly advancement on the existing
prepared execution route. Keep path-specific seeds, participants, totals,
matchup status, placements and evidence isolated. Keep the independent
reference route and rollback. The measured scoring/standings/final-record
family offered a 4-18% synthetic engine ceiling for eliminating the entire
family. Routing reuse addresses only part of that work. Measure exact
before/after construction counts and paired fixture timings before broader
use. No new execution or implementation budget follows from this proposal.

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
