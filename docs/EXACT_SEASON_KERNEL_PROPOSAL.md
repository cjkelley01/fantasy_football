# Exact season-kernel proposal

**Status** Proposed for independent technical and product review. The
[accepted Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
supports investigating a larger exact execution change. This document grants
no implementation, authentic execution or 10,000-path benchmark authority.
[METHODOLOGY](METHODOLOGY.md), [DATA](DATA.md),
[TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md), [VALIDATION](VALIDATION.md) and
[WR-008](BACKLOG.md#simulation-performance-evaluation) retain their authority.
Any change to analytical or modeled manager behavior requires explicit
product-owner approval after discussion with Timmy.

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
roughly half would imply about **5–6%** of steady path cost or around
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
