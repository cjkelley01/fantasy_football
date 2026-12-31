# War Room technical reference

**Technical reference:** T1 system boundaries, T2 source/data, T3 model/state/numerical identity, T4 deterministic/partial integration, T5 HTTP, T6 workers/checkpoints, T7 query/export, T8 persistence/recovery and T9 application/frontend integration. [METHODOLOGY](METHODOLOGY.md) owns analytical meaning, [DATA](DATA.md) source interpretation, [VALIDATION](VALIDATION.md) assurance, [USER_GUIDE](USER_GUIDE.md) operating steps, [INTERFACE](INTERFACE.md) product/design standards and [CONTRIBUTING](../CONTRIBUTING.md) developer verification. [Authority and precedence](../AGENTS.md#authority-and-precedence) and exact [BACKLOG](BACKLOG.md) gates remain binding; technical availability is not source permission or release approval.

- [System architecture and integration map](#system-architecture-and-integration-map)
- [Canonical, source and evidence data contracts](#canonical-source-and-evidence-data-contracts)
- [Model, state and numerical identity contracts](#model-state-and-numerical-identity-contracts)
- [Deterministic and partial integration interfaces](#deterministic-and-partial-integration-interfaces)
- [HTTP API, DTOs and evolution](#http-api-dtos-and-evolution)
- [Numerical execution, workers and checkpoints](#numerical-execution-workers-and-checkpoints)
- [Search interfaces, indexing and query/export contracts](#search-interfaces-indexing-and-queryexport-contracts)
- [Persistence, run lifecycle and recovery](#persistence-run-lifecycle-and-recovery)
- [Application and frontend security/integration contracts](#application-and-frontend-securityintegration-contracts)

## System architecture and integration map

War Room is a local application around one shared analytical engine. The frontend presents backend results; HTTP adapts typed requests and orchestrates work; pure domain components own rules, scoring, decisions and sampling. Network retrieval and persistence surround that engine rather than defining its mathematics. [Analytical framework and objective](METHODOLOGY.md#analytical-framework-and-objective) explains the experiment rather than the source layout.

```mermaid
flowchart LR
    Browser[React presentation] -->|relative requests / observation| HTTP[Local HTTP boundary]
    HTTP -->|synchronous analysis| Service[Application service]
    HTTP -->|submit / poll / cancel| Jobs[Bounded job coordinator]
    Jobs -->|accepted request| Service
    HTTP -->|refresh request| Refresh[Refresh coordinator]
    Refresh -->|read only| Adapter[ESPN retrieval / translation]
    Adapter -->|validated source bundle| Publish[Atomic snapshot publication]
    Publish --> Snapshots[Immutable snapshot store]
    Snapshots -->|verified selected input| Service
    Service -->|domain configuration| Engine[Shared deterministic season engine]
    Service -->|sampling / paired paths| MC[Monte Carlo / scenario / search coordinators]
    MC -->|same season mechanics| Engine
    Jobs -->|copied progress / typed results| History[Bounded application history]
    HTTP -->|retained queries| History
```

Arrows identify request/data flow, not permission escalation: a valid HTTP schema, source record, hash or stored result cannot grant missing league/live capability. Dependency direction is presentation → application adapters/coordinators → analytical/domain components and canonical data. Engines do not import the UI, serve HTTP, retrieve ESPN or write application history. Domain validation/completeness remains authoritative; frontend validation is useful feedback, not another legality/probability engine. Source snapshots and each path's immutable evolving state are different objects.

| Reader task | Source navigation / boundary |
|---|---|
| Retrieve and validate source evidence | [espn_adapter.py](../src/fantasy_football/espn_adapter.py), [canonical](../src/fantasy_football/canonical/model.py), [snapshot_store.py](../src/fantasy_football/snapshot_store.py); [Canonical, source and evidence data contracts](#canonical-source-and-evidence-data-contracts) owns the interface map, DATA owns field meaning/publication |
| Follow one season or a repeated/paired experiment | [season_simulator.py](../src/fantasy_football/season_simulator.py), [monte_carlo.py](../src/fantasy_football/monte_carlo.py), [scenario_evaluator.py](../src/fantasy_football/scenario_evaluator.py), [search_orchestration.py](../src/fantasy_football/search_orchestration.py); M3–M9/current domain owners define mathematics and action semantics |
| Trace an application request | [http.py](../src/fantasy_football/app/http.py) → [service.py](../src/fantasy_football/app/service.py); [HTTP API, DTOs and evolution](#http-api-dtos-and-evolution) owns the complete wire map; background/refresh are separate execution coordinators |
| Locate execution versus retained data | [background.py](../src/fantasy_football/app/background.py), [refresh.py](../src/fantasy_football/app/refresh.py), [numerical recovery](../src/fantasy_football/monte_carlo_execution.py); T8 distinguishes owners/lifetimes; [Search interfaces, indexing and query/export contracts](#search-interfaces-indexing-and-queryexport-contracts) owns temporary indexing/query/export interfaces |
| Follow presentation and draft bookkeeping | [App.tsx](../frontend/src/App.tsx), [API client](../frontend/src/lib/api.ts), [TradeLab.tsx](../frontend/src/TradeLab.tsx); T9 and INTERFACE own isolation/presentation, not alternate analytical rules |
| Understand local process ownership | [server.py](../src/fantasy_football/app/server.py), [launcher identity helpers](../scripts/local-runtime.ps1); T8/T9 explain the boundary, USER_GUIDE owns startup/shutdown/recovery commands |

The deterministic coordinator reuses weekly transactions, lineup optimization, weekly scoring and postseason resolution. Monte Carlo generates path-indexed player/week outcomes and repeatedly invokes that same coordinator; hypothetical scenarios/search reuse matched paths and the existing aggregation. Opt-in partial evidence feeds that coordinator after its separate permission checks. It is not another season simulator, and engine support does not imply public partial-week requests. See [Season simulation and lineup optimization](METHODOLOGY.md#season-simulation-and-lineup-optimization), [Current-week and partial-week treatment](METHODOLOGY.md#current-week-and-partial-week-treatment) and the [capability map](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence).

At refresh, sequential read-only source retrieval/translation occurs outside publication's SQLite write transaction; publication appends verified immutable evidence. At analysis, the service loads the explicitly selected snapshot, checks identity/capabilities and translates DTO configuration into domain inputs. Synchronous results return directly; accepted background work has a durable run ID and explicit lifecycle. Retained queries read copied results without Monte Carlo or a new ESPN request. The browser is an untrusted input/presentation boundary, raw source semantics require validation, and private stores/pickle scratch remain trusted-process material rather than safe public interchange.

### Component responsibilities and extension boundaries

The architecture's A–J components describe responsibilities, not ten required classes or frameworks:

| Component | Responsibility and dependency |
|---|---|
| A: frontend | Present backend evidence and intentional requests; INTERFACE owns product design. No analytical rules. |
| B: application service | Select snapshots, validate/translate requests and typed errors, coordinate progress/results. Calls the shared engine. |
| C: ESPN adapter | Retrieve/reconcile read-only source evidence and translate canonical records; no network inside simulation. |
| D: LeagueSnapshot | Immutable as-of rules, rosters, standings, schedule, projections/eligibility and shared unowned pool; canonical source truth. |
| E: PlayerOutcomeModel | Versioned projection-to-score draws; consumed by the same deterministic coordinator. |
| F: weekly/season engines | Transactions, projected-optimal lineups, scoring, standings and championship/consolation resolution. |
| G: value/completion policies | V(R) and explicit hypothetical full-roster completion; distinct from operational weekly acquisitions. |
| H: scenario evaluator | Paired baseline/hypothetical execution on matched shocks, not independent resampling. |
| I: candidate generators | Finite configured action paths with explicit feasibility/screening/coverage, passed to evaluation. |
| J: aggregation/persistence/reporting | Reconciled outcomes and diagnostics; distinct numerical recovery, scratch and retained application owners (T8). |

Extensions must reconcile ESPN IDs, fantasy weeks, eligibility, ownership and snapshot context across these boundaries. Keep raw provenance, projections, realized draws, actuals and lineup/lock permission separate. Reuse configuration, season/postseason resolution and aggregation rather than introducing UI rules, duplicate persistence or speculative cloud/plugin infrastructure. Preserve schema/identity compatibility and consumer capability checks; add new evidence explicitly to opt-in identities rather than hidden mutable caches. Optimize hot paths only after measurement and independent reference equivalence; readable preparation/reporting need not use the same representation. The local web application is current; historical CLI-first prototypes are not extension requirements. [Model, state and numerical identity contracts](#model-state-and-numerical-identity-contracts), [Deterministic and partial integration interfaces](#deterministic-and-partial-integration-interfaces) and [Persistence, run lifecycle and recovery](#persistence-run-lifecycle-and-recovery) own exact interface/identity/lifecycle detail.

## Simulation integration review

The canonical season_simulator preflights the scenario, initializes standings and evolving ownership, reconciles IR and transactions, freezes legal starters, consumes realized scores and advances standings or the postseason graph. CompactSeasonState indexes roster assignments and occupancy, forks path arrays and converts to reference state. It accelerates the same coordinator. Retain reference equivalence over ordered feasible moves, placements, final ownership, scoring, path summaries and restored checkpoints.

Keep lineup_optimizer as legality and projected assignment authority. roster_value assesses marginal future ordering with competing demand for available players. It is computationally distinct from simple current-week lineup improvement. transaction_cycle enumerates finite feasible cycles, weekly_transactions applies essential need policies and evolving_state maintains ownership, priority and limits. Preserve the explicit ledger for actionable plans and trade evaluation. Profile repeated lineup and drop valuation before replacing transaction logic.

The integrated reference tree `cd122c9ee70e34e9abe5f99d0962eff46a172d2f`
at `987c4fb7d1863e049c72be8517f269cdd0140b62` uses base `fd3b4ba`.
It includes #346 `f71da3b` through #351 `15f546f`, the corrected #349
`5149d95`, #350 `21d832d`, #352 `4938732` and #353 `5a0e52b`.
DATA and USER_GUIDE preserve the prospective and redraft sections once.
The wire registry already includes the eight added LeagueStructure fields.
Do not reapply the retired standalone patch. Use the accepted upstream
merge revision for deployment.

The following boundaries apply to the integrated implementation.

1. NFL forecasts produce path-indexed statistical events. The offline outcome bundle binds source, configuration and scenario digests. Prospective verification also needs independently pinned registration, key and verifier, one pre-cutoff commitment and reconciled settlement. A local signature check cannot establish independent authority.
2. Bind exact player/stat mappings, scoring, league and snapshot at consumption. Missing components block scoring. Reuse only identical NFL exposure. Never share scored paths or private results by NFL identity alone.
3. Derive the execution horizon from full period evidence. Preserve canonical advancement, standings, transactions and accumulated-score requirements.
4. The experimental redraft_market ranks declared choices by vacancies and weekly or future ordering, then resolves declared player precedence, bids, priority and free-agent sequence. Withhold incomplete nomination. It cannot infer future menus or provider release times. Its MarketPlan uses the season coordinator. offline_pairs covers one shared path and one immediate proposal with no later menus.
5. A future policy could take observed state, reviewed rules, event time and indexed exogenous draws and return ordered legal intents plus coverage and resource deltas. Resolve via the reference ledger. Version policy, market seed, rule binding, cutover and player identities in cache, checkpoint and retained-result keys. A different policy invalidates reuse. No new execution mode is approved.
6. Keep private counterfactual comparisons scoped to manager, objective and action. Product renders evidence and distinct limits. No opponent-policy score becomes a recommendation automatically.

### Compatibility matrix for proposed admission

| Dimension | Initial ESPN redraft gate | Extension or stop condition |
|---|---|---|
| Size and schedule | Read team IDs, opponents and periods dynamically | Test odd fields, byes, doubleheaders and unbalanced schedules. Require an exact resolver for each. |
| Scoring | Require supported rule meanings and complete statistical mappings | Custom bonuses, defense and nonlinear rules require complete event evidence. |
| Lineup | Use exact slots, capacities and player eligibility | Superflex and flex share players. Verify assignment oracle before admitting a new slot interpretation. |
| Bench and IR | Enforce capacity, locks and evidenced reserve transitions | Reject unknown IR reinstatement, taxi and positional limits. |
| Divisions | Require supported standings, tie and seeding policy | Cross-division tie procedures need independent fixtures. |
| Postseason | Verify field, byes, rounds, multi-week totals and participants | Block missing advancement, unsupported reseeding or placement semantics. |
| Acquisition | Essential policy only where approved. Market variants remain offline | Require explicit reset, priority, FAAB ties, processing calendar, free-agent release and waiting rules. |
| Restrictions | Verify counts, deadlines, locks, budgets and drops | Reject conditional or continuous processing without exact ordering. |
| Keeper and draft | Keep private mock pick order and player identity | Multi-year contracts, pick trading and carryover require independent state and value rules. |

## Canonical, source and evidence data contracts

### Adapter and canonical interfaces

[espn_adapter.py](../src/fantasy_football/espn_adapter.py) separates sequential `retrieve_bundle()` from pure `translate_bundle()`; `fetch_and_translate()` composes them. `CapturedResponse`, `PlayerPage`, `EspnSourceBundle` and the resulting `SourceReference` preserve sanitized request/source identity, context, retrieval UTC and deterministic parsed-payload digest. These are not HTTP wire-byte archives or secret-bearing authentication records. Exact endpoint/field transformations, pagination, current-versus-future ownership and reconciliation remain in [Data lifecycle and source provenance](DATA.md#data-lifecycle-and-source-provenance) and [Inputs, transformations and league-rule authority](DATA.md#inputs-transformations-and-league-rule-authority).

Canonical SourceReference binds source_id, endpoint, view, parameters, retrieved_at_utc and payload_sha256 to the captured parsed response. Those fields preserve source context/integrity, not independent authentication of ESPN semantics; position IDs and lineup-slot IDs remain different namespaces and a valid schema cannot grant consumer capability.

| Interface / representation | Current contract and authoritative detail |
|---|---|
| `LeagueSnapshot`, frozen records/tuples in [model.py](../src/fantasy_football/canonical/model.py) | Canonical schema 4; supported reads 2/3/4, new publication 4. Flat IDs/joins; roster ownership exists only in RosterEntry. See [canonical invariants](DATA.md#canonical-validation-and-serialization). |
| `validate_snapshot()` in [validation.py](../src/fantasy_football/canonical/validation.py) | Pure, deterministic, nonmutating structural/context validation; coherent unsupported capabilities remain consumer-gated. No source hash creates permission. |
| `snapshot_to_json()` / `snapshot_from_json()` in [serialization.py](../src/fantasy_football/canonical/serialization.py) | Deterministic ordered, indented, newline-terminated UTF-8 JSON; UTC Z, explicit null/zero/signed numbers, no nonfinite values. Decode revalidates. Older reads/defaults do not recreate historical bytes or live authority. |
| `SnapshotStore` in [snapshot_store.py](../src/fantasy_football/snapshot_store.py) | Independently versioned SQLite schema 1, exact canonical JSON plus context-bound parsed raw sources; [immutable publication](DATA.md#immutable-storage) retains transaction/checksum/compression/verification details alongside T8's persistence/lifecycle coverage. No rewrite of old IDs/bytes. |
| Partial-week companion | Independently versioned artifact 1, not snapshot schema 4 or a research dataset. [partial-week methodology](TECHNICAL_REFERENCE.md#companion-envelope-and-preservation-contract) retains exact envelope/basis/full digest and T4 execution contracts. |

Canonical `PlayerWeek` and research `HistoricalResearchRow` are different records. The former preserves raw/class/effective/source fields for engine input; the latter preserves raw forecasts, optional disclosed policy imputation, actuals and temporal eligibility for research. Neither schema version nor serializability establishes pregame trust or executable permission.

### Missing-projection policy and identity boundary

Canonical PlayerWeek preserves raw_projection=null for MISSING, effective_projection=0 with missing_projection_policy source, and the distinct ESPN EXPLICIT_ZERO/PRESENT classifications. The [M2 outcome contract](METHODOLOGY.md#projection-classes-and-complete-outcome-universe) specifies deterministic missing draws for both supported families; missing is not an actual zero or proof of nonparticipation. Explicit ESPN zero follows each family's accepted nonmissing policy, and finite signed present projections are preserved. No source record, projection imputation or availability flag authorizes a new draw rule.

Public model parameters identify the missing-outcome policy independently of historical draw identity. The corrected Normal public parameters include missing_projection_outcome="deterministic-zero-v1"; nonmissing draws retain the original version and three historical draw parameters byte-for-byte, including custom versions. A suffix alone could collide with an older custom model version, so the explicit public policy discriminator separates configuration/run fingerprints and makes incompatible old checkpoints reject without rewriting their bytes. Empirical evidence/model identities and explicit-zero behavior remain under their existing contract. [outcome methodology](TECHNICAL_REFERENCE.md#normal-private-draw-bytes-and-public-policy-identity) retains the full generation/identity authority; this source-to-policy boundary changes no algorithm, API, model version or historical artifact.

### Research source and dataset interfaces

The public in-memory boundary in [historical_dataset.py](../src/fantasy_football/historical_dataset.py) is:

```python
build_historical_research_dataset(samples, sources, validated_pregame_captures=())
validate_pregame_capture_manifest(manifest_bytes, payload_bytes, *, independently_trusted_manifest_sha256=...)
historical_research_dataset_to_json(dataset)
```

The builder performs no network, snapshot writes or fitting. [research evidence](DATA.md#research-source-trust) owns input validity/error semantics. The following table lists **all public dataclass fields** for the source/sample/row/dataset boundary, in declaration order; types and enum constraints remain inspectable in the linked implementation.

| Record | Fields |
|---|---|
| `HistoricalResearchSource` | `source_id`, `kind`, `roles`, `endpoint`, `view`, `parameters_json`, `retrieved_at_utc`, `payload_sha256`, `target_season`, `target_week`, `evidence_classification`, `verification_reference` |
| `HistoricalResearchInputRecord` | `player_week`, `policy_imputed_projection` |
| `HistoricalResearchSample` | `season`, `week`, `observation_period_start_utc`, `observation_period_end_utc`, `projection_source_id`, `actual_source_id`, `scoring_source_id`, `scoring_signature`, `records` |
| `HistoricalResearchRow` | `player_id`, `season`, `scoring_week`, `position_id`, `pro_team_id`, `raw_projection`, `policy_imputed_projection`, `actual_score`, `actual_stat_breakdown_present`, `raw_as_of_metadata_present`, `projection_value_kind`, `projection_temporal_provenance`, `projection_source_id`, `actual_source_id`, `scoring_source_id`, `observation_period_start_utc`, `observation_period_end_utc`, `scoring_signature`, `eligible_authenticated_pair`, `eligible_unverified_exploratory_pair` |
| `CoverageSummary` | `dimension`, `key`, `row_count`, `raw_projection_count`, `actual_count`, `paired_count`, `authenticated_pair_count`, `unverified_exploratory_pair_count`, `missing_projection_count`, `explicit_zero_count`, `policy_imputed_zero_count` |
| `HistoricalResearchDataset` | `schema_version`, `dataset_sha256`, `selected_samples`, `scoring_signature`, `sources`, `validated_pregame_captures`, `rows`, `coverage`, `limitations` |

`SourceRole` values are `projection`, `actual`, `scoring`. `SourceKind` values are `espn_historical_current_response`, `immutable_pregame_capture`, `sanitized_fixture`. `EvidenceClassification` values are `verified_live`, `verified_by_tests`, `unverified`, `unsupported`; a fixture cannot claim verified_live. `ProjectionValueKind` values are `espn_value`, `espn_explicit_zero`, `missing`, `model_policy_imputed_zero`. `ProjectionTemporalProvenance` values are `authenticated_pregame`, `historical_projection_pregame_provenance_unverified`, `not_applicable`. They describe separate dimensions, not interchangeable approval states.

The capture manifest schema is **`fantasy_football.pregame_capture.v1`**. Its exact field set is `schema`, `source_id`, `target_season`, `target_week`, `captured_at_utc`, `observation_period_start_utc`, `payload_sha256`, `endpoint`, `view`, `parameters_json`, `verification_authority`, `verification_reference`. Unknown/missing fields reject. Manifest bytes must be canonical JSON; parameters_json must itself be a canonical JSON object string. Digests are lowercase SHA-256. Capture time must be timezone-aware and strictly before period start; dataset actual retrieval must be at or after period end. Exact payload bytes must match the manifest digest and reparse into a nonempty historical player-week universe.

`ValidatedPregameCapture` has no supported direct constructor: only validation produces its internal token. Its retained fields are `source_id`, `target_season`, `target_week`, `captured_at_utc`, `observation_period_start_utc`, `payload_sha256`, `manifest_sha256`, `endpoint`, `view`, `parameters_json`, `verification_authority`, `verification_reference`, `projection_records`. `_validation_token` is internal and omitted from JSON. Parsed projection_records are serialized; **raw payload bytes are not**. Retain exact private payload/manifest bytes and independently provisioned trust records separately. A valid digest still cannot prove the external provisioning story; [Research source trust](DATA.md#research-source-trust) and [research evidence](DATA.md#research-source-trust) retain that boundary.

Dataset schema **2** sorts sources/captures by source ID, rows by `(season, scoring_week, player_id)` and selected samples by `(season, week)`. `dataset_sha256` hashes precisely this core: `schema_version`, `selected_samples`, `scoring_signature`, `sources`, `validated_pregame_captures`, `rows`. Derived coverage/limitations are serialized but outside that core; the serializer separately rechecks them. Thus an altered derived count is rejected even if the core digest still matches. Canonical research JSON uses sorted keys, separators `(',', ':')`, ensure_ascii=True, enum values and datetime.isoformat(), encoded UTF-8 without an added newline. Do not apply Markdown artifact newline normalization or snapshot pretty-printing to these identities.

### Evaluation and report interfaces

The [developer reproduction procedure](../CONTRIBUTING.md#reproducing-research-evaluations) separates pure evaluation from authorized network materialization in [historical_research_workflow.py](../src/fantasy_football/historical_research_workflow.py). Plan schema `fantasy_football.historical_research_plan.v1` selects samples/windows, page size and research configuration. An absent/empty private child of ignored outputs is required. The retrieval manifest contains `plan_schema`, normalized `plan`, `plan_sha256`, `dataset_sha256`, `report_sha256` and per-sample retrieval context. Parsed raw player pages and scoring captures remain separate from dataset/report serialization; the plan digest is not a pregame-capture authentication identity. Reusing an observation window cannot change the temporal provenance classification. Artifact filenames and operator precautions belong to the developer procedure, while D2/V3 retain source trust and empirical limits.

[outcome_distribution_research.py](../src/fantasy_football/outcome_distribution_research.py) exposes `research_outcome_distributions(dataset, configuration, candidates=DEFAULT_CANDIDATES)` and `outcome_distribution_report_to_json(report)`. It verifies dataset identity first; `dataset=None` yields explicit insufficiency. `HistoricalDatasetError` and `OutcomeResearchError` reject inconsistent inputs/identities rather than repairing them. There is no corresponding automatic production promotion operation.

| Record | Fields |
|---|---|
| `TemporalSplit` | `evaluation_start_season`, `evaluation_start_week` |
| `ResearchConfiguration` | `evidence_policy`, `temporal_split`, `projection_bin_edges`, `minimum_group_size`, `minimum_training_rows`, `minimum_evaluation_rows`, `hybrid_shrinkage_strength`, `density_bandwidth_floor`, `normal_quadrature_points` |
| `CandidateSpecification` | `candidate_id`, `family`, `conditioning` |
| `OutcomeDistributionResearchReport` | `schema_version`, `report_sha256`, `source_dataset_sha256`, `configuration`, `candidates`, `coverage`, `authenticated_rows`, `unverified_exploratory_rows`, `excluded_rows`, `evidence_sufficient`, `exploratory_best_candidate_id`, `recommended_candidate_id`, `recommendation`, `limitations` |

Report schema **1** hashes every serialized report field except `report_sha256` itself; it uses sorted compact ensure_ascii JSON like the dataset, but its own independent schema/identity. Serializing rechecks the schema and digest. `evidence_sufficient` is authenticated-policy sample sufficiency, not all scientific promotion gates. `exploratory_best_candidate_id` can also be populated on an authenticated run; it is not an exclusive evidence-class flag. [research evidence’s metrics](VALIDATION.md#diagnostics-and-recommendation-boundaries) and [Diagnostics and recommendation boundaries](VALIDATION.md#diagnostics-and-recommendation-boundaries) explain candidate diagnostics/ordering, not a new API. Full `CandidateEvaluation` and `SampleCoverage` layouts are defined in [outcome_distribution_research.py](../src/fantasy_football/outcome_distribution_research.py); VALIDATION owns the interpretation of their evidence.

### Executable evidence contract

The **seven** M0 roles use contract 3 at [DATA's register](DATA.md#m0-consumer-dependency). Checked documents are DATA, METHODOLOGY, VALIDATION and TECHNICAL_REFERENCE; exact bindings select substantive D1–D6, M1/M2, V3 and T2 sections. Historical URLs/digests, the missing-policy role's None identity semantics, implementation references and evidence limits are preserved. [m0_verification.py](../src/fantasy_football/m0_verification.py) verifies offline nonempty/fence-aware structure, implementation definitions and recorded historical identity, not natural-language completeness, historical bytes, live compatibility or release readiness. Version-1/version-2 registers fail explicitly.

The [developer research procedure](../CONTRIBUTING.md#reproducing-research-evaluations) separates in-memory evaluation from separately authorized network materialization and private artifact writes. [Source/provenance tests](../tests/test_historical_dataset.py), [research tests](../tests/test_outcome_distribution_research.py) and [documentation examples](../tests/test_data_documentation.py) establish code/document consistency, not authenticated pregame evidence or model promotion.

## Model, state and numerical identity contracts

T3 specifies executable interfaces and identity bytes, not another statistical model. [Player outcome generation and assumptions](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns generated-score mathematics/assumptions; [M6–M9](METHODOLOGY.md#monte-carlo-simulation-and-estimators) own estimators and decision meaning. [DATA](DATA.md#projection-contract) owns source classification; [VALIDATION](VALIDATION.md#numerical-correctness-and-reproducibility) owns what identity/reference evidence establishes and what remains unproved.

### Outcome-model protocol and score boundary

`PlayerOutcomeModel` in [player_outcomes.py](../src/fantasy_football/player_outcomes.py) requires read-only `model_id: str`, ordered `parameters: tuple[tuple[str, str | int | float | bool], ...]`, and `generate_scenario(snapshot, *, master_seed: int, path_index: int) -> DeterministicScoreScenario`. It is a structural Python protocol, not a generic validation/promotion wrapper. Implementers are responsible for truthful version/parameter declarations; matching declared IDs do not authenticate undisclosed custom code. Implementers must honor deterministic zero for canonical MISSING; callers do not silently repair a custom model's output.

Inputs use a validated canonical snapshot, integer seed (Boolean excluded) and nonnegative integer path index (Boolean excluded). Built-in Normal and empirical generators sort by `(player_id, season, scoring_week)` and emit an immutable tuple of finite RealizedPlayerScore records for every in-horizon canonical player-week, including unrostered/bench/reserve players. Duplicate keys or inconsistent generated coverage fail. The canonical universe is not independent proof of ESPN's full population. A later acquisition/lineup uses already path-defined outcomes rather than resampling. Scenario labels and realized values never grant eligibility or current-week permission.

`ProvisionalNormalModel` and `ProjectionEmpiricalResidualModel` are the current implementations; empirical remains internal, and the public DTO selects Normal only. Missing projections bypass sampling in both. Explicit zero remains distinct: Normal takes its accepted nonmissing draw path, empirical returns deterministic zero. Signed present projections/outcomes are retained. Parameter/domain errors use PlayerOutcomeError; broader snapshot/season/model-output invariants remain enforced at their owning boundaries. Distribution equations and assumptions stay in M2.

### Normal private draw bytes and public policy identity

The exact private parameter order is:

```json normal-private-parameter-order
["base_stddev","projection_scale","conditional_independence"]
```

The first two values are `float(base_stddev)` and `float(projection_scale)`; the third is Boolean true. Parameters are finite nonnegative numeric values excluding Boolean, at least one dispersion parameter positive; version is a nonblank string retained exactly, not trimmed. Tuple order is identity material, not an unordered parameter dictionary.

For every nonmissing record, the ordered Normal key layout is:

```json normal-draw-key
["fantasy-football-player-week-draw-v1","master_seed","path_index","player_id","season","scoring_week","version","private_parameters"]
```

The first string is literal; subsequent names are substituted by their values, with private_parameters the ordered three `(name,value)` pairs above. Serialize the resulting tuple with `json.dumps(key, separators=(",", ":"), ensure_ascii=True).encode("utf-8")`: JSON arrays, compact separators, ASCII escapes, no newline. Hash **key bytes + b"\x00"**, then **key bytes + b"\x01"**, using SHA-256. Interpret each digest as a big-endian integer; retain `(integer + 0.5) / float(1 << 256)` and the existing floating transform/operation order in `_standard_normal()`. These expressions specify executable conversion, not a new idealized RNG. Floating rounding can reach the upper endpoint; no clamp/retry is introduced. Counter 0 supplies `u1`; counter 1 supplies `u2`. Preserve the exact Box–Muller expression and floating-point operation order:

```python
Z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
```

Here `u1` and `u2` are the respective half-offset digest conversions above; there is no rounding, rearrangement, clamp or retry. M2 owns the distribution's analytical meaning.

No snapshot UUID, team/ownership, batch position, generation order, worker, mutable shared RNG or Python hash() enters that key. Changing one player's ownership or adding an unrelated player does not change an existing primitive draw. Changing raw/effective projections can still change generated scores: primitive draw identity is not complete input identity.

Public Normal identity is **version + ":missing-projection-zero-v1"**, with the three private pairs followed by `("missing_projection_outcome", "deterministic-zero-v1")`. `_standard_normal()` consumes the **original version and private three pairs**, never that suffixed model_id or fourth policy pair. Historical nonmissing key bytes/outcomes, including custom versions, stay exact. A historical custom version can equal the corrected public model_id; the fourth parameter distinguishes public configuration/run fingerprints where the suffix alone could collide. Missing outcomes are the accepted deterministic zero policy, not evidence of an ESPN zero. [Missing-projection policy and identity boundary](#missing-projection-policy-and-identity-boundary) retains the M0-bound source/policy summary; it is not moved here.

### Empirical identity and evidence binding

`fit_projection_empirical_residual_model(dataset, report, *, selection_reference)` verifies dataset/report identities and linkage, the selected projection-conditioned empirical candidate, explicit training/evaluation boundary, evidence policy and training sufficiency. It is not automatic scientific promotion; exploratory historical evidence remains unverified_exploratory. [research evidence](VALIDATION.md#independent-component-specific-promotion) and [Empirical validity](VALIDATION.md#empirical-validity) retain authentication/calibration gates.

The model's version supplies model_id. Its complete ordered `parameters` tuple binds dataset/research-report digests, evidence status, temporal boundary, serialized projection-bin edges, minimum/sparse-group policy, training count/evidence digest, fitted atom digest, selection reference, conditional-bias flag, missing/explicit-zero outcome policies and draw contract. Use the exact property in the implementation for the full tuple; do not reorder it or treat the same family/version as equal fitted evidence. `fitted_atoms_sha256` hashes compact sorted-key ASCII JSON `{pooled: pooled_residual_atoms, groups: grouped_residual_atoms}`; atom/group sequences remain identity material. Research report/dataset schemas are separate T2 contracts; no caller label upgrades their trust.

The empirical quantile key layout is:

```json empirical-draw-key
["fantasy-football-empirical-quantile-v1","master_seed","path_index","player_id","season","scoring_week","outcome_quantile","model_id","parameters"]
```

The first string and `outcome_quantile` are literals; other names are values. Use the same compact ASCII UTF-8 tuple encoding without newline. SHA-256 the key **without a counter suffix**, decode big-endian, and preserve the same half-offset floating conversion. Public model_id and **all ordered parameters** enter this key, unlike Normal's private identity. Different fitted evidence/parameters intentionally changes keys. No interpolation, atom substitution or new fit rule is implied; selection/distribution mechanics remain in M2 and [outcome methodology](METHODOLOGY.md#internal-empirical-residual-outcomes).

### Scenario and state representations

Identity normalization is representation-specific. Object keys can be sorted while array/tuple order remains meaningful; neither whitespace normalization nor numerical rounding may be applied indiscriminately. Python JSON defaults (including ensure_ascii=True where not explicitly passed) remain part of these byte contracts. Structural encoding and explicit policy discriminators prevent known scope/version ambiguities; a SHA-256 digest is not independent source authentication or proof that all semantically relevant inputs were supplied.

| Representation / interface | Exact material and serialization boundary |
|---|---|
| Generated `scenario_id` | `mc:<public model_id>:seed=<seed>:path=<path_index>`. A useful label, **not a full configuration fingerprint**: different public parameters can share this label. |
| Score-content `_scenario_digest()` | SHA-256 of compact ASCII UTF-8 JSON `(player_id, season, scoring_week, points)` records in supplied score order, excluding label/model metadata. Built-in generators emit sorted player-week records; the digest helper does not independently sort arbitrary input. Equal content does not prove equal model provenance. |
| `canonical_snapshot_fingerprint()` | Parses deterministic canonical JSON, normalizes selected top-level record collections and selected rule/round collections, then hashes sorted-key compact ASCII UTF-8 JSON. Exact material values, source/timing/identity and ordered field values remain. This is **not the checksum of stored original canonical bytes**. See [monte_carlo.py](../src/fantasy_football/monte_carlo.py) for the exhaustive normalization list; DATA owns stored bytes. |
| `state_to_json()` | Validate against the source snapshot; `json.dumps(asdict(state), indent=2, sort_keys=True, allow_nan=False) + "\n"`. Evolving-state collections/ledger retain their supplied tuple order. Constructors/transitions establish their supported ordering; serialization does **not universally normalize arbitrary legal tuple permutations**. It is audit state, not canonical snapshot storage. |
| Manual `scenario_sha256` | `m4-manual-scenario-v1`: scenario label, snapshot ID, edits sorted by player ID, pins sorted by team/player and parsed complete final-state JSON; sorted-key compact JSON with nonfinite values rejected, UTF-8, no added newline. Labels can differ while completed states are equal. Exact construction: [scenario_evaluator.py](../src/fantasy_football/scenario_evaluator.py). |
| `completed_state_fingerprint()` | `m5.3-completed-simulation-state-v1`: snapshot ID/schema, normalized canonical snapshot digest and parsed complete evolving-state JSON; compact sorted-key ASCII UTF-8 with nonfinite rejection. Path labels/descriptions are excluded, not state evidence or audit history. |

Full state includes all teams' ownership/slots, shared availability/holds, current **and initial** priority, week/cycle/current period, acquisition counters, IR policy/evidence, assumptions and ledger sequence/records. Ledger remains material because subsequent audit output observes it. Same requester roster or final ownership alone is insufficient, and no float rounding manufactures equivalence. [evolving_state.py](../src/fantasy_football/evolving_state.py) and [trade_evaluation.py](../src/fantasy_football/trade_evaluation.py) retain exhaustive structures/validation. A different snapshot publication/provenance may change state/configuration identity even if Normal primitive keys and values happen to agree.

### Configuration, run and evaluation scopes

| Identity | Included / intentionally separate |
|---|---|
| `simulation_configuration_fingerprint()` | `m2.6-simulation-config-v1`: snapshot identity/content, full public model_id/ordered parameters, IR/weekly/postseason policies, consolation configuration, require_complete and SIMULATION_SEMANTICS, including binary64-exact-order-v1. Older simulation checkpoints fail the configuration identity check. Supplied initial evolving state is added; absent state adds no key. Seed/path range are excluded here. Dataclasses recursively preserve fields, enums use values, tuples remain ordered arrays; nonfinite floats reject. |
| Partial configuration entry | Only when supplied: `lw2.3a-unstarted-partial-week-v1` or, with verified in-progress evidence, `in-progress-unconditional-final-v1`, complete serialized companion, lineup sorted by player ID and prior postseason scores sorted by week/team, after permission validation. Absent partial input adds no key and does not change ordinary V1 fingerprints. This is a binding summary, not T4 integration implementation. |
| `monte_carlo_run_identity()` | `m2.6-run-identity-v1`, simulation configuration digest and master_seed in compact sorted-key UTF-8 JSON. Exact first path/count stay separate so compatible contiguous partitions can combine; seed alone is not a complete run identity. |
| `evaluation_fingerprint()` | `m5.3-shared-paired-evaluation-v1`: baseline/completed state pair, each simulation configuration and seed-bearing run identity, explicit seed/first index/path count and precision-configuration digest. **Unlike the run ID, evaluation identity binds exact range and precision.** It permits within-execution reuse for an exact state/configuration pair, not just a roster or path label. |
| Application/request/presentation | [T5 identity scopes](#numerical-units-and-identity-scopes): analytical equivalence versus complete request/nonce/build-bound application execution and the unfiltered result-view identity. Later page filters do not acquire a new numerical experiment or automatic presentation fingerprint. Explicit/unknown build metadata does not authenticate source bytes. |

`build_candidate_state_registry()` / `validate_candidate_state_registry()` verify actual payload fingerprints, snapshot/schema, baseline and screening provenance before reuse. Preserve every structural path while evaluating an exact completed-state group once; do not substitute a different baseline or exchange candidate payloads under a reused ID. Supported paired execution constructs compatible model/policy inputs and checks identical path-indexed score digests. The lower-level compare_completed_scenario_batches() requires caller-validated provenance: it checks reconciled coverage and matched score digests but does not independently reconstruct model/policy compatibility from arbitrary supplied batches. That helper is not a substitute for registry/configuration validation. Combination/recovery paths reject incompatible identities and gaps/overlaps/duplicates; no missing path is filled, dropped or independently resampled. Worker count is excluded from mathematical identity, not from every executor/recovery policy. [Configuration, leaves and identities](#configuration-leaves-and-identities) retains search identity/cap rules; M8/M9 retain what state sharing and candidate coverage mean. No global or cross-refresh completed-scenario cache is authorized.

### Compatibility rejection and remaining obligations

Nonmissing historical Normal draws stay byte-identical under the independent [LegacyNormalReference](../tests/legacy_normal_reference.py), including custom versions and signed/explicit-zero inputs. Corrected public policy identity intentionally rejects **all pre-correction Normal checkpoints**, even all-nonmissing runs, suffix-colliding custom versions and earlier corrected IDs without the fourth parameter. Old checkpoint files are not rewritten; exact old replay requires the prior implementation, not a production legacy-policy switch. Frozen numerical goldens and six historical benchmark/reference artifacts remain unchanged.

Checkpoint recovery checks model ID/complete ordered parameters, snapshot/configuration/seed, precision, saved execution policy, first/max range, exact committed prefix, invariants and recomputed history before new paths/writes. Changed worker/task/start-method/in-flight settings can be incompatible for resume despite equal fixed mathematical paths. A changed adaptive look schedule can select a different final range; equal seeds are insufficient. [numerical methodology recovery](TECHNICAL_REFERENCE.md#numerical-execution-workers-and-checkpoints) retains the implemented durable protocol; T6 specifies recovery; automatic HTTP resume and checkpoint retention/expiry remain separate outstanding obligations.

[Release Acceptance](VALIDATION.md#release-acceptance-remains-pending) retains full provenance, output and numerical lifecycle duties. [Progressive Inference Coverage](VALIDATION.md#precision-claims-and-progressive-inference-coverage) retains unresolved repeated-look coverage: reproducible identities do not prove the stopping claim. V2/V3/V4 separate numerical, scientific and decision acceptance; identity compatibility does not establish scientific promotion or authorize a new model, unit correction or schema/version transition.

### Identity evidence

[Focused T3 checks](../tests/test_model_identity_documentation.py) compare documented key layouts to captured hash bytes and exercise ordering/scope adversaries. Existing [outcome tests](../tests/test_player_outcomes.py), [empirical identity tests](../tests/test_m33_player_outcomes.py), [missing-policy/custom-version/checkpoint tests](../tests/test_missing_projection_zero.py), [scenario tests](../tests/test_scenario_evaluator.py), [state/evaluation tests](../tests/test_trade_evaluation.py), [parallel parity](../tests/test_monte_carlo_parallel.py) and [recovery tests](../tests/test_monte_carlo_execution.py) remain implementation/reference evidence. They establish **Verified by tests**, not authenticated pregame calibration or release acceptance.

## Deterministic and partial integration interfaces

This chapter owns executable integration boundaries. M3/M4/M5/M8 in [METHODOLOGY](METHODOLOGY.md) explain season, roster, partial-week and hypothetical mechanics; [DATA D5](DATA.md#current-week-temporal-evidence-and-permissions) owns source permission, T3 numerical identity and VALIDATION assurance. No source permission follows from a valid Python type or checksum.

### Season input and output boundary

The shared entry point is `simulate_deterministic_season(snapshot, scenario, *, ir_policy, transaction_policy, ...) -> DeterministicSeasonResult` in [season_simulator.py](../src/fantasy_football/season_simulator.py). It performs no network retrieval or random sampling. The keyword-only options accept postseason participation policy, optional consolation configuration, acquisition-count/IR-evidence initialization, an optional initial evolving state and `partial_week=None`. See the implementation signature for exact defaults, rather than maintaining a second argument inventory here.

| Input / output | Boundary |
|---|---|
| `LeagueSnapshot` | Validated typed canonical records, published snapshot ID, configured simulation horizon/rules/schedule, observed roster and initial standings. Canonical records remain immutable source truth; a simulation never publishes a changed source snapshot. |
| `EvolvingLeagueState` | Separately validated snapshot/schema-bound hypothetical state: roster/availability, week/cycle/period, both priorities, counts, IR evidence, ledger and assumptions. Start at the first simulation week with the requested IR policy. An explicit initial state cannot be combined with acquisition-count or IR-evidence overrides. [Scenario and state representations](#scenario-and-state-representations) owns serialization/identity. |
| `DeterministicScoreScenario` | Nonblank `scenario_id` and immutable tuple of `RealizedPlayerScore(player_id, season, scoring_week, points)`. Reject unknown players, other seasons, out-of-horizon weeks, duplicate player/week keys and Boolean/nonfinite/nonnumeric points. Signed values are supported. Missing required starter scores fail when that lineup is frozen/scored; arbitrary extra bench/unowned scores are not team contributions. |
| `ManualScenario` / `CompletedManualScenario` | Explicit edits and protected pins pass through `complete_manual_scenario()` before evaluation supplies the complete state to the coordinator. This one-time structural completion is separate from operational weekly acquisitions. Legal hypothetical ownership is not actual ESPN execution/acceptance. See [manual contracts](METHODOLOGY.md#explicit-scenarios-and-one-time-completion). |
| `DeterministicSeasonResult` | Frozen result: scenario/source/season identities, completion status and unresolved capabilities, configuration provenance, initial/final standings and ranking, ordered week transitions, final evolving/postseason states and team records. Nullable competitive ranks/qualifiers/placements are not invented. |

`SeasonWeekTransition` retains transaction decisions/state, frozen team lineups and realized totals, plus regular standings/matchup transition or postseason state. `FinalTeamSeasonRecord` binds each team's initial/final standings, rank, qualification, seed and placement. Exact fields remain in the immutable dataclasses, not a new HTTP schema. Evolving transaction state requires canonical schema 3 or later (`TRANSACTION_SCHEMA_MIN_VERSION`); schema-v2 readability/companion preservation does not authorize drops or full season execution. Transaction valuation wall time is set to zero in logical season transitions so deterministic replay is not contaminated by timing diagnostics. Identical validated inputs/policies/scores reproduce equal logical results; a scenario label alone does not bind them (T3).

### Weekly integration and execution boundaries

`validate_eligibility_evidence_artifact(snapshot, *, source_id, payload)` returns an `EligibilityEvidenceBundle` of registered immutable release/IR determinations after exact source-digest and claim validation; execution performs neither network access nor raw parsing. Directly constructed or altered lookalikes do not substitute for validator-minted evidence. [D5 transaction authority](DATA.md#transaction-eligibility-authority) distinguishes the currently supported fixture basis from unavailable live release/strict-IR authority. A cycle advance alone never releases held players. Hypothetical completion assumptions do not authorize operational claims.

The manual CLI (`python -m fantasy_football.scenario_evaluator`) requires strict JSON with exactly `scenario_id`, `changes`, `protected_pins`. Each change has exactly `player_id`, `from_team_id`, `to_team_id`; each pin has exactly `team_id`, `player_id`. IDs are nonzero integers, not booleans; only ownership endpoints may be null. This is not the HTTP DTO or a browser draft-import interface. Flags include `--database`, `--snapshot-id`, `--scenario`, `--output`, `--master-seed`, `--paths`, `--confidence-level`, `--target-half-width`, `--normal-base-stddev`, `--normal-projection-scale`, `--workers`, `--paths-per-task`. Output is constrained beneath `outputs/`. Initialization still rejects unavailable historical acquisition counts under finite limits. The CLI selects projection-based IR and provisional Normal; engine callers may supply other supported explicit policies/models. [USER_GUIDE](USER_GUIDE.md#advanced-existing-cli-workflows) owns use/privacy and [MANUAL_SCENARIOS](TECHNICAL_REFERENCE.md#weekly-integration-and-execution-boundaries) retains the current contract.

The coordinator validates canonical inputs, transaction-format/waiver-reset rules and postseason participation provenance before execution. Without partial input it also enforces the available canonical live safe-boundary evidence and rejects a partial first period. Older readable snapshot schemas do not manufacture live authority. [DATA](DATA.md#live-and-temporal-evidence) owns the independent full-period boundary, including earlier weeks outside the simulation horizon.

Each later week advances the evolving cycle, retains holds unless separately authorized for release, and performs any configured waiver reset only from a resolved standings order. `execute_weekly_essential_transactions()` receives the shared state/pool and actor eligibility, returning `WeeklyTransactionResult` with new state, acquisitions, decisions, queue/ledger diagnostics and completeness information. Restricting actors does not remove other teams from ownership, demand or valuation. `IRPolicy`, `WeeklyTransactionPolicy` and postseason participation are explicit model policies, not inferred live permissions; source authority is defined in [DATA](DATA.md#transaction-eligibility-authority). Exact finite-score ordering and incomplete-valuation disposition are tracked in the [mechanics obligations](VALIDATION.md#exactness-and-unresolved-mechanics).

`optimize_starting_lineup()` freezes an `OptimizedLineup` from configured slots/eligibility and that week's canonical projections, optionally using validated evolving roster entries. It returns assignments and explicit vacancies; it does not select retrospectively from realized scores. Its snapshot-bound workspace is an execution optimization, not a cross-snapshot authority/cache. `resolve_regular_season_week()` independently validates frozen lineups/rosters and consumes finite realized starter values. It updates modeled standings from source standings through `WeeklyTransition`; a stable presentation order is not a resolved competitive tiebreak. Ordinary multiweek regular resolution lacks aggregate reconciliation, whereas the partial path explicitly rejects it: do not claim universal rejection by ordinary V1. [Season weekly contracts](METHODOLOGY.md#frozen-scoring-and-standings) retain that limitation.

Postseason uses immutable `BracketGraph`/`BracketGraphNode`/`BracketSource` topology and `PostseasonState` from [postseason.py](../src/fantasy_football/postseason.py). Initialization binds uniquely ranked modeled standings to seeds and reconciles canonical first-round pairings. `score_frozen_postseason_week()` consumes player outcomes; `apply_postseason_team_scores()` consumes audited `WeeklyTeamScore(scoring_week, team_id, points)`. Neither changes ownership nor samples. Championship/consolation keep independent round calendars and explicit bye/advancement/placement obligations. Unresolved seeding, authorization or placement can return `SeasonCompletionStatus.INCOMPLETE` with exact reasons rather than a complete champion/placement certificate. Structural contradictions raise at their owning boundary; supported incompleteness is not catch-and-continue repair.

### Automatic-roster execution

The [Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
measured this shared execution path and preserved its exact reported outputs
against the prior revision. The [exact season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md)
describes proposed future execution boundaries and promotion gates. Current
contracts and implementation remain the ones described here.

`WeeklyTransactionPolicy.automatic_rosters=None` preserves the accepted V1
interface and policy identity. An explicit `AutomaticRosterPolicy` binds the
published snapshot, immutable `(source_id, exact JSON text)` ownership sources,
`policy_id="mandatory-marginal-lineup-v1"` and optional
`standings_fallback_seed`. Source pairs are sorted by ID for stable identity;
their exact JSON text is preserved. [METHODOLOGY](METHODOLOGY.md#operational-essential-acquisitions)
owns its decision algorithm; [DATA](DATA.md#automatic-roster-ownership-observations)
owns source interpretation. The shared coordinator and V1 Normal model produce
all-team path summaries, standings, championship/consolation placements and
existing precision/paired statistics.

`PreparedSeason` holds dense canonical IDs, projection rows and eligibility masks.
`CompactSeasonState` forks path-local indexed ownership, slots, availability,
queues and counters while preserving source linkage and transaction diagnostics.
Within one team's IR placement pass, accepted moves remain in the compact state.
The final accepted placement is materialized before reserve-blocker detection
and subsequent valuation or acquisition. Each attempted move still runs the same
legality checks in the same order and writes its own ledger entry on success.
A synthetic reference fixture with two accepted placements and a capacity
rejection reduced placement materializations from two to one, with exact
reference-state and rejection parity.
No-drop IR activation trials can reuse the canonically sorted immutable roster
of a freshly reconstructed compact parent. The converter checks the exact
prepared/source binding, all compact state fields, the single changed slot and
the appended activation record before replacing only that roster entry. It still
materializes the other reference fields and runs the existing candidate
validation and valuation. Drop branches, overflow-authorized actors and
unproven deltas keep full conversion. The parent index lives only for sibling
trials of one recovered player. In a synthetic IR-heavy window, 42 incremental
conversions replaced 42 full conversions with 28 parent index builds.
Representative end-to-end savings remain unverified.

A private, default-off indexed weekly kernel uses the same phase loop,
automatic candidate ordering and exact valuation as reference execution.
The ordinary projection-aligned automatic route with modeled weekly waivers
can retain the path-owned compact state after the reference release and IR
boundary. If that boundary changes state, the kernel imports its validated
result once. Acquisition trials overlay only changed cells and a private
ledger tail. The winner commits to the same parent across acting teams and
both phases. Commit checks parent, cycle, ledger and phase identity before
writing. An undo journal restores touched cells, both acquisition counters,
priority and ledger if a write raises, and the path propagates the error.
An exact team roster view feeds the existing lineup solver for
scoring. The weekly result still materializes and validates the complete
reference state; waiver record construction is shared. No alternate
execution is attempted after a failed indexed transition. Partial, timed
trade, strict IR and overflow routes keep their established dispatch.
Mode-separated weekly caches and worker-local selection preserve public
request, numerical and checkpoint identity. WR-008 performance and promotion
remain unverified.

The indexed route also carries immutable per-team membership, slot counts and
position counts on each path. Acquisition and correction branches update only
affected team rows. Winning trials install the new rows with the existing
atomic state/ledger commit, and a failed write restores the original rows.
Unchanged weeks and cache forks share the immutable rows. A changed
authoritative release or reserve boundary rebuilds them from validated state.
Typed acquisition inputs describe the acting team, add/drop, slot and phase.
The horizon interface carries the exact scoring-week start and sorted ordinary
player identities to the existing lineup solver and valuation arithmetic.
Indexed feasibility, legality and lineup selection consume team-local views.
Weekly cache keys, availability eligibility and validated reference outputs
still use their existing complete-state contracts.

The default-off path kernel shares immutable owner, slot, raw-owner and
availability buffers on initial and weekly cache forks. Freeze and fork reject
mixed mutable and immutable player buffers. Candidate deltas replace only
edited player buffers at commit; untouched buffers are shared.
Priority, counters and the ledger retain isolated mutable copies. The weekly
key reuses the buffers' cached component hashes, but still compares exact
contents and includes source roster order, evidence, priority, counters,
ledger and execution mode. These storage changes do not enter request,
checkpoint or analytical identity. There is no cache lifetime change.

The private, default-off `WAR_ROOM_LIGHTWEIGHT_SPAWN=true` experiment on
Windows changes only delivery of spawn initialization inputs. The executor writes
the job's serialized worker inputs once to a private temporary directory before
launch. Each child receives the file descriptor (path, length and SHA-256),
verifies the bytes before decoding, and runs the existing initializer and
authoritative validation on those inputs. The preparation stays worker-local
across chunks and precision checkpoints for that executor. Cancellation is checked
during reads and before decode. A missing, incomplete or mismatched file fails
the job. Pool shutdown precedes directory cleanup, including failed startup.
Unset the flag to use inline spawn initialization. The flag does not participate
in request, model, snapshot, result or checkpoint identity.

An indexed spawn worker proves deep snapshot immutability once after validating
and preparing its lineup workspace. During each chunk, indexed admission
can reuse that proof only for the identical snapshot and lineup workspace.
Chunk exit releases the binding, including on cancellation. Serial and
unsupported representations use the existing immutability check. Chunk
validation and the independent domain gates still apply.


Selected effects return to the shared season coordinator; canonical snapshots
remain immutable. A bounded snapshot-bound lineup workspace is reused per batch
or initialized worker, including exact team-local lineup keys, at most 128
validated full-roster entries and four source-policy preparations. Starting-lineup
lookups reuse player-ID-sorted team slices of a validated roster. The most recent
exact immutable roster tuple is retained by reference for inexpensive repeated
access. A different tuple runs the strict record checks before it can reuse an
equal validated roster, and changed ownership or slots select a different roster key.
Team lineup keys still include the scoring week and exact team slice. Validation
precedes cache admission, including checks that prevent boolean IDs from aliasing
integer IDs. Source-policy checks and public validation boundaries are unchanged.
No cross-run global snapshot cache is introduced.
Acquisition planning shares immutable configured ordinary destinations, expanded
starting slots and each player's starter signature within the existing
snapshot-bound lineup workspace. Ordinary destinations retain imported rule
order for automatic acquisitions and ascending slot IDs for reference plan
enumeration. Each requested scoring week prepares the IDs with positive
effective projections once. Reuse requires exact immutable source records and
ends with the workspace; mutable representations rebuild the inputs. Actual
ownership, roster corrections, phase availability, waiver priority, acquisition
limits, feasibility decisions, valuation and transaction execution remain
separate for each state. In a synthetic 1,050-player fixture with 32 planner
visits across eight weeks, slot/signature preparation fell from 32 builds to
one and weekly projection scans from 32 to eight. This is preparation-level
evidence, with representative end-to-end savings unverified.
The two per-search opponent valuation caches are separately bounded to 2,048
entries each; eviction changes reuse, not the selected legal effect.

Summary-only Monte Carlo uses the same coordinator with a native indexed path.
`PreparedExecution` prepares default initial state once, forks path-local arrays,
advances cycles/queues without reconstructing canonical rosters, and uses the
existing regular-season arithmetic and postseason resolver. Weekly transition,
roster and lineup-plan tables each retain at most 256 entries. Transition keys
include ownership, slots, availability/clearance, queues, counters, cycle/period,
complete history, IR evidence/assumptions, actor eligibility and policy; unrelated
states cannot reuse an effect. A full-lineup shortcut requires validated policy
and companion evidence and cannot skip reserve reconciliation or held-player
clearance. Changed states prepare through the readable transaction path; trial
acquisitions remain indexed until the selected legal effect is materialized.
After candidate eligibility is established for the window, the mandatory
acquisition policy can skip a hypothetical branch when its destination remains
full after accounting for any authorized paired drop. This check uses the
current team roster, retains the destination attempt in decision diagnostics,
and leaves candidate order unchanged. Teams with a reserve occupant or an
applicable finite acquisition limit use the full branch checks, preserving
authorization and eligibility error precedence. Surviving trials use the
existing compact transition, position-limit checks and lineup valuation.

Projection-based IR blocker detection reads the existing snapshot-bound week
records and validated team slice of the post-placement roster. It selects
reserve occupants with positive effective projections in player-ID order.
Missing and explicit-zero records retain their canonical classifications and
neither triggers activation. Each lookup observes the current roster and week.
Strict IR and the reference blocker lookup retain their existing checks.
Joint IR reconciliation selects candidate teams from the entering roster in one
pass because each reconciliation affects only the acting team. It materializes
compact state when the first trial needs it, keeps that state across unchanged
teams, and invalidates it when a selected reference branch replaces the state.
Activation trials visit only configured ordinary slots eligible for the
recovering player, in existing slot order. A standalone compact activation
validates before mutating the current branch. Activation with a paired drop
still evaluates that drop and activation in an isolated fork.
Transaction validation can reuse a read-only player-ID index inside the exact
validated snapshot scope. It builds the index lazily from the validated,
immutable player tuple and discards it when the scope exits. Standalone calls
still build a fresh index. Authorization, ownership and slot checks use the
same player records and remain in their existing order.

`PreparedNormalOutcomes` reuses immutable historical JSON key fragments, preserving
the full player-week universe, both SHA-256 counters and identical Box–Muller
operations. The model and its identity are unchanged. The generator supports
partial-week Normal runs and preserves the full draw universe. The reference
season coordinator still composes fixed and remaining scores. Full-trace runs
and overridden or custom models retain the ordinary generator. A timed trade
comparison shares its snapshot-bound workspace between the two batches and
reuses keyed ownership and lineup preparation. The common
draw key is hashed once and its SHA-256 context copied before appending the two
historical counter bytes; uniform conversion and floating-point operation order
are unchanged. Prepared integer-coordinate JSON prefixes and finite-float
`repr` reproduce the existing scenario JSON encoding without intermediate row
tuples. This digest path accepts only the workspace's last immutable generated
scenario by object identity; other scenarios use the general JSON encoder. Each
workspace retains at most one such scenario and one prefix per canonical draw.

For untransformed built-in Normal paths, the producing workspace also checks
the canonical player/week coordinates once and builds a read-only score index
as it emits the same finite score records. Season preflight resolves the
private index only after all earlier admission checks and only for the exact
snapshot and generated scenario objects handed off by the producing workspace.
A transformed partial-week scenario, a matched-arm cache hit without a local
index, a custom model or a direct scenario input uses the original full
scenario validator. The index is worker-local, retains at most one realization
alongside the precomputed coordinates, and is absent from the public scenario,
digests, result and checkpoint formats.
Both lineup kernels compare exact stored binary64 objectives in integer units of
2^-1074. The unlimited kernel encodes ascending player-ID ranks as fixed-width
digits with vacancies last, preserving the general solver's lexicographic ties.
Only the winning assignment is decoded. Equal ordered projection/eligibility
profiles may reuse a week-free candidate lineup, with separate team/week
artifacts. These profile/candidate tables are bounded by the workspace's existing
20,000-entry limit; full-horizon projected-value results have a 2,048-entry bound.
Every remaining week still contributes, including weeks with equal projections.

Sequential precision/checkpoint runs retain one workspace across batches, as do
initialized workers. The baseline precision runner scopes the existing canonical
fingerprint reuse to a single immutable snapshot for the run. It reconciles the
first batch normally, then verifies each new batch's identity and contiguous
path range against the validated prefix. It adds only new paths to integer
counts and retains ordered paths for exact floating-point means and final
evidence. Checkpoint schedules and precision calculations use the same counts
and path exposure as rebuilding the full prefix. This still scans retained
paths for the means and does not bound retained-path memory.
This applies to in-run precision looks. It writes no recovery checkpoint and
does not alter persisted checkpoint validation, resume, or job recovery.
Caches are neither global nor checkpoint contents. Explicit
`retain_result=True` keeps the full reference season trace. Summary-only
partial-week execution scores the observed week with the reference composer and
transaction rules. At the following weekly boundary, a validated evolving
state must round-trip exactly through the compact representation. The
coordinator carries the same standings and postseason state across the
handoff. Current-week trades are already reflected in the handoff roster.
Later timed trades materialize reference state once at each effective
boundary, apply the existing atomic operations in order, then resume compact
execution. The transaction cache binds the full weekly state, including
reference roster order. Partial-week runs use the full weekly transaction
contract on cache misses. Differential tests retain complete traces without
changing public fingerprints or checkpoint schemas.

The configuration fingerprint explicitly retains exactly the original two
transaction-policy fields for ordinary V1 calls. Only an opted-in policy adds
its complete companion/policy inputs to configuration identity. Existing model
parameters, draw serialization, path IDs, goldens and checkpoint format remain
unchanged. A changed companion or policy rejects incompatible numerical resume;
application retained history remains separate from numerical checkpoints.

A supplied standings fallback seed cannot override a configured secondary rule with `InterpretationStatus.UNSUPPORTED` when winning percentage and points for leave a tie. An understood non-random secondary rule likewise cannot be replaced by a lottery. If earlier supported rules uniquely order every team, that secondary rule is not needed. [Standings methodology](METHODOLOGY.md#operational-essential-acquisitions) owns the policy; [weekly regressions](../tests/test_weekly_engine.py) cover both boundaries.

New baseline, manual scenario and action-search requests use
`automatic_roster_policy="mandatory_marginal_lineup_v1"` by default. This is the
only accepted policy for new application runs. The effective request includes
the policy even when the client omits it. The optional integer/null
`standings_fallback_seed` follows the standings authority above. Ownership is
loaded from immutable stored sources. Historical retained results remain
readable with their original identities, and low-level engine compatibility
retains legacy replay and numerical reference checks.


### Companion envelope and preservation contract

`PartialWeekEvidence` is the standalone frozen/slotted companion, **PARTIAL_WEEK_ARTIFACT_VERSION = 1**, independent of canonical snapshot schema 2/3/4. Its exact field definitions and nested records live in [partial_week.py](../src/fantasy_football/partial_week.py): snapshot/league/season and scoring/period membership, UTC retrieval interval, source IDs/basis digest, authority/unresolved capabilities, player states, observed assignments, matchups and standings cutoff. Nested tuples preserve order. Optional actuals/carry/cutoff remain `None` when unavailable, distinct from a confirmed zero. The companion is not added to canonical JSON or automatically stored/published by passing it to the engine.

[partial_week_serialization.py](../src/fantasy_football/partial_week_serialization.py) defines the exact four envelope keys:

```json partial-envelope-keys
["artifact_sha256","artifact_type","artifact_version","evidence"]
```

For validated evidence, recursively encode dataclass fields, enums as their string values, tuples as arrays and datetimes as UTC ISO strings ending in Z. Evidence bytes are `json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")`. `artifact_sha256` is SHA-256 of **that evidence object**, not the envelope. `artifact_type` is `partial_week_evidence`; envelope version is 1 and the payload retains its own artifact_version. The whole envelope uses the same canonical encoding and returns a string **without a trailing newline**. No pretty printing, sorting of tuple elements or normalization of substantive values is part of this serializer.

`partial_week_from_json()` checks JSON/object shape, type/version and content checksum, then reconstructs typed records. It does **not** take a snapshot or independently establish semantic validity/execution permission; it is not a strict unknown-field allowlist. Checksum-valid malformed fields may raise raw KeyError or enum ValueError, while identified envelope/timestamp failures use PartialWeekError. [Partial-Week Error Consistency](BACKLOG.md) retains error-taxonomy normalization; do not promise a uniform public error translation for this engine-only reader.

`evidence_basis_digest()` separately hashes `lw2.2a-evidence-basis-v1`, snapshot UUID/league/season and sorted unique selected source IDs with exact source payload digests. All selected sources must exist and have digests. It does not hash the companion's full content. Neither the basis nor recomputable full artifact checksum authenticates external evidence. `validate_partial_week_evidence(snapshot, evidence)` checks the published identity, artifact version, contained UTC interval, full authoritative membership, source basis, coherent player/team/slot coverage, capacities, finite signed values and observed reconciliation while preserving coherent unresolved records.

### Permission and realization interfaces

`ObservedLineupAssignment` is immutable evidence, not the proposed lineup. Exact canonical player/team/slot assignments, derived roles and canonical eligibility must agree; an eligible starter/bench swap is still forged observation. `require_executable_partial_week_evidence()` additionally requires the roster's current-week temporal source, verified lock permissions, score/remainder evidence, no unresolved capabilities and a verified standings cutoff excluding the current period. The season coordinator separately requires verified companion-level authority. [partial-week methodology observed/lock rules](TECHNICAL_REFERENCE.md#permission-and-realization-interfaces) and [DATA temporal evidence](DATA.md#live-and-temporal-evidence) retain source meanings; timestamps/kickoff or a source hash do not grant lock permission.

`validate_proposed_lineup(snapshot, evidence, lineup)` accepts a separate tuple of `ProposedLineupAssignment(player_id, team_id, lineup_slot_id)`. Require exact observed-player coverage and ownership, legal capacities/eligibility, and unchanged locked/unresolved assignments. Only independently verified-changeable players may move. An unchanged unresolved lock can be preserved but cannot execute. These checks authorize no current-week transaction or optimizer/recommendation.

`compose_partial_week_scores(snapshot, evidence, proposed_lineup, deterministic_values)` returns `PartialWeekScoreComposition`, with per-team carry/fixed/remaining/final totals and per-starter breakdown. `DeterministicPlayerValue(player_id, unstarted_realized_points=None, approved_remaining_points=None, projected_final_points=None, sampled_final_points=None)` holds explicit finite scoring values:

| Starter state | Permitted supplied value / rejection |
|---|---|
| `completed_fixed` | Use confirmed fixed actual only, including signed/zero; any supplied value record rejects. |
| `unstarted` | Exactly one unstarted_realized_points, no approved_remaining_points; approved full-game evidence is required. |
| `in_progress` | The remainder interface uses fixed actual-so-far plus exactly one approved_remaining_points and APPROVED remainder semantics. Both full-game final modes require a source-bound canonical full-game projection. Projected-final uses it directly. Sampled-final uses one existing draw with that projection as input. Mixing final and remainder values rejects. |
| `missing` / `nonparticipating` | Missing starter evidence fails execution. Verified NFL nonparticipation contributes zero game points without a supplied realization. |
| Bench/reserve or explicit fantasy-team bye | No contribution/realization consumed; unused, unknown or duplicate value records reject. A fantasy-team bye is not an inference from an NFL bye. |

Observed current-week team points reconcile **exactly to fixed starter actuals**, excluding carry and modeled remainder. M4 owns arithmetic/interpretation; the small synthetic interface example below makes the separation checkable (not ESPN evidence). Team 1 has one completed starter; team 2 has one in-progress starter with an explicitly supplied approved remainder:

```json deterministic-composition-example
[{"team_id":1,"carry_in_points":0.0,"fixed_points":2.0,"remaining_points":0.0,"final_matchup_points":2.0},{"team_id":2,"carry_in_points":0.0,"fixed_points":1.0,"remaining_points":3.0,"final_matchup_points":4.0}]
```

### First-week routing and compatibility

Opt in with `DeterministicPartialWeekInput(evidence, lineup, values, prior_postseason_scores=(), projected_final=False, sampled_final=False)` via `partial_week=`. Only one final mode can be enabled. The sampled-final mode applies when Monte Carlo routes verified in-progress evidence. Collections must be immutable tuples. Evidence must describe the **first simulation week** and cannot omit a different live current week. With live metadata, independently supported full period membership is mandatory, including preceding weeks omitted from the horizon. The cutoff must end immediately before the actual period began, settle known earlier periods and never include a known current/future period. Supplied historical standings totals are not independently authenticated by this coordinator.

Ordinary scenario scores must contain **subsequent weeks only**: any first-week score rejects, even for a bench player. First-week composition freezes the supplied legal lineup, routes no actors into weekly acquisitions, and rejects changed hypothetical initial rosters or a nonempty ledger. It reuses the regular resolver with `require_projected_availability=False` only for already validated observed starters; ownership, eligibility and capacities remain enforced. Future weeks resume ordinary transaction/lineup policy; current-week locks do not freeze future choices.

Single-week regular periods and reconstructible first-round postseason starts/byes are supported. For a mid-period postseason start, each preceding current-period team/week must have exactly one finite `WeeklyTeamScore`, with team/week coverage and aggregate matching verified carry. Restore full membership and replay that history via `apply_postseason_team_scores()`; add only current resolved weekly points, **not carry again**. Advance only after the full period completes. The synthetic regression has membership (15,16,17), horizon (16,17), and team 1 carry 100 then weekly points 5 and 3: final 108, with no advancement after week 16. Missing/conflicting history, later-round starts needing unavailable bracket history and multiweek regular partial periods fail closed. [partial-week methodology](METHODOLOGY.md#standings-cutoff-period-carry-and-season-integration) owns cutoff/carry evidence; postseason mechanics remain in season methodology.

Result shape stays unchanged. Configuration provenance appends `partial_week:v1:<sha256>` over an object with keys `evidence` (complete serialized companion string), `lineup` and `values` (dataclass dictionaries sorted by player ID), and `history` (prior score dictionaries sorted by scoring_week/team_id). Hash `json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")`, retaining default ASCII escaping and no newline. Projected-final mode adds `projected_final: true` and any supplied `projected_final_points`. Sampled-final mode adds `sampled_final: true` and any supplied `sampled_final_points`. New keys are absent from preexisting inputs and their hashes. This is separate from both source-basis digest and T3 Monte Carlo configuration identity. Absent partial input adds nothing and preserves whole-week identities/results. The deterministic scenario contains no model ID: model/parameter compatibility is enforced by the generating/Monte Carlo/evaluation boundary, not reconstructed from scores by this engine.

`MonteCarloPartialWeekInput(evidence, lineup, prior_postseason_scores=())` lives in [monte_carlo.py](../src/fantasy_football/monte_carlo.py). Completed states use verified fixed actuals; unstarted scoring players require APPROVED full-game semantics and matching **nonmissing** canonical effective projections. Explicit canonical NFL byes support nonparticipating zero contribution. Missing nonstarters may be preserved but cannot supply a starter contribution. In-progress starters require matching canonical game, actual-so-far, and nonmissing full-game projection evidence before any draws. Unresolved required evidence rejects. Generate the unchanged full canonical universe once. Route unstarted and verified in-progress current starters to their respective full-game values, remove all first-week ordinary scores, and call the same season engine. Actual-so-far remains reconciliation evidence. It is never added to the sampled final, and the draw can fall below it. T3 owns fingerprints; its historical partial discriminator remains byte-identical, with complete evidence content binding newly admitted states. [Partial-week methodology](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence) owns pregame equivalence conditions, and T6 owns execution/recovery.

### Error domains and evidence

| Boundary | Rejection / incomplete behavior |
|---|---|
| Canonical, roster/state, lineup and realized values | Existing canonical validation errors, TransactionStateError, LineupOptimizationError and WeeklyEngineError retain their input context; not every error is wrapped in SeasonSimulationError. Snapshot/schema/week/IR-policy mismatch, duplicate ownership, illegal slots and missing required scores fail at the relevant consumer. |
| Partial preservation/composition | PartialWeekError for identified version/identity/basis/membership/observed slot/lock/cutoff/score/value invariants; reader caveats above remain. Recomputing an envelope checksum cannot make mismatched evidence executable. |
| Coordinator | SeasonSimulationError for identified scenario/partial routing, initialization-policy conflicts, historical carry or unsupported start invariants; postseason initialization failures are wrapped with cause. Unsupported transaction format retains WeeklyTransactionError. |
| Capability incompleteness | Explicit unresolved reasons/status for supported incomplete execution/ranking/placement paths, never a guessed full result. The incomplete-valuation boundary still applies to eligible alternatives. |
| Public application | [Validation, nulls and compatibility](#validation-nulls-and-compatibility) allows source-bound current-week execution. Clients cannot upload companions or override their evidence. Engine exceptions are not new HTTP error/DTO contracts. |

[Focused T4 checks](../tests/test_deterministic_interface_documentation.py) bind the envelope/example to serializers/composition, exercise checksum-valid semantic forgeries, identity/time/lock/cutoff/score-routing failures and replay/carry. Independent [lineup](../tests/test_lineup_optimizer.py), [weekly](../tests/test_weekly_engine.py), [state](../tests/test_evolving_state.py), [transactions](../tests/test_weekly_transactions.py), [postseason](../tests/test_postseason.py), [season](../tests/test_season_simulator.py), [partial evidence](../tests/test_partial_week.py), [partial season](../tests/test_partial_season.py) and [partial Monte Carlo](../tests/test_partial_monte_carlo.py) tests retain their oracles/adversaries. This is **Verified by tests**, not live ESPN or scientific validation.

[BACKLOG](BACKLOG.md) tracks outstanding work against its owning domain contracts: Partial-Week Error Consistency error consistency; Live-Week Evidence and Integration source/lock/settlement, translation, broader states/history and conditional methods; Release Acceptance release/output/lifecycle; Exact Finite-Score Objective Ordering; Incomplete-Valuation Transaction Selection mechanics and Progressive Inference Coverage sequential coverage. These interfaces grant no additional live permission or public partial-week capability.

## HTTP API, DTOs and evolution

`GET /api/v1/runs/{run_id}/freshness` is a no-store read for one completed
retained transaction. Supply `candidate_id` for a saved action-search candidate
and omit it for a manual scenario. The response preserves the run, request and
candidate identities, original verified canonical source and latest verified
source in the same league and season, plus separate original and latest
compatibility assessments. Missing or expired runs use the existing retained-run
error boundary. Unsupported shapes, missing precision and insufficient evidence
are explicit. The route does not submit work, extend retention or substitute a
result. See [R5C](AUTOMATED_REFRESH_READINESS.md#r5c-retained-transaction-freshness).

[http.py](../src/fantasy_football/app/http.py) implements `/api/v1`; [contracts.py](../src/fantasy_football/app/contracts.py) defines public API schema **1.0**. The source-bound route/DTO map below describes current behavior, not a new API. Runtime `/openapi.json` and `/docs` expose the schema; `/docs/oauth2-redirect` is framework documentation support, not an application authorization API; ReDoc is disabled. When a validated frontend build is configured, GET `/assets/{asset_path:path}` and GET `/{frontend_path:path}` serve confined assets/navigation outside OpenAPI. Unknown API routes are 404, not SPA responses. Static/process/security behavior remains with [application contracts](TECHNICAL_REFERENCE.md#local-request-and-static-file-boundary) and USER_GUIDE.

### Route and success-schema inventory

Path braces identify required URL strings; body `none` means no JSON body parameter. `array[T]` denotes a JSON array and `or null` a nullable response. This inventory contains every implemented versioned route, including the distinct 202 submission envelopes and empty 204 deletion response; errors are described separately below.

| Method | Route | Body DTO | Success DTO | HTTP |
|---|---|---|---|---:|
| GET | `/api/v1/health` | `none` | `HealthResponse` | 200 |
| GET | `/api/v1/history/cgl` | `none` | `CglHistory or null` | 200 |
| GET | `/api/v1/snapshots` | `none` | `array[SnapshotSummary]` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}` | `none` | `SnapshotSummary` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/draft-roster-evidence` | `none` | `DraftRosterEvidence` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/teams/{team_id}/weekly-lineup` | `none` | `WeeklyLineupDecision` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/league-results` | `none` | `array[RecentLeagueResults] or null` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/recent-results` | `none` | `RecentLeagueResults or null` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/shared-forecast` | `none` | `SharedForecast or null` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/baseline-status` | `none` | `BackgroundRunRecord or null` | 200 |
| GET | `/api/v1/snapshots/{snapshot_id}/managers` | `none` | `ManagerPerspectives or null` | 200 |
| GET | `/api/v1/refresh/profile` | `none` | `LeagueRefreshProfile` | 200 |
| GET | `/api/v1/refresh/settlement` | `none` | `SettlementStatusView` | 200 |
| POST | `/api/v1/refreshes` | `SnapshotRefreshRequest` | `SnapshotRefreshSubmission` | 202 |
| GET | `/api/v1/refreshes/current` | `none` | `SnapshotRefreshRecord or null` | 200 |
| GET | `/api/v1/refreshes/{refresh_id}` | `none` | `SnapshotRefreshRecord` | 200 |
| POST | `/api/v1/refreshes/{refresh_id}/cancel` | `none` | `SnapshotRefreshRecord` | 200 |
| GET | `/api/v1/refreshes/{refresh_id}/result` | `none` | `SnapshotRefreshResult` | 200 |
| POST | `/api/v1/analyses/projected-baseline` | `ProjectedBaselineRequest` | `ProjectedBaselineResult` | 200 |
| POST | `/api/v1/analyses/observed-lineup-projection` | `ProjectedBaselineRequest` | `ProjectedBaselineResult` | 200 |
| POST | `/api/v1/analyses/projected-scenario` | `ProjectedScenarioRequest` | `ProjectedScenarioResult` | 200 |
| POST | `/api/v1/analyses/baseline` | `BaselineAnalysisRequest` | `BaselineAnalysisResult` | 200 |
| POST | `/api/v1/analyses/manual-scenario` | `ManualScenarioRequest` | `ManualScenarioResult` | 200 |
| POST | `/api/v1/analyses/projected-opportunities` | `ProjectedOpportunityRequest` | `ProjectedOpportunityResult` | 200 |
| POST | `/api/v1/analyses/transaction-plan` | `TransactionPlanRequest` | `untyped JSON` | 200 |
| POST | `/api/v1/analyses/trade-discovery` | `TradeDiscoveryRequest` | `TradeDiscoveryResult` | 200 |
| POST | `/api/v1/analyses/acquisition-outlook` | `AcquisitionOutlookRequest` | `AcquisitionOutlookResult` | 200 |
| POST | `/api/v1/analyses/acquisition-check` | `FocusedAcquisitionCheckRequest` | `FocusedAcquisitionCheck` | 200 |
| POST | `/api/v1/runs/focused-acquisition` | `FocusedAcquisitionSubmissionRequest` | `BackgroundRunSubmission` | 202 |
| POST | `/api/v1/analyses/action-search` | `ActionSearchRequest` | `ActionSearchResult` | 200 |
| POST | `/api/v1/runs/baseline` | `BaselineAnalysisRequest` | `BackgroundRunSubmission` | 202 |
| POST | `/api/v1/runs/baseline/ensure` | `BaselineAnalysisRequest` | `BaselineAdmission` | 200 |
| POST | `/api/v1/runs/manual-scenario` | `ManualScenarioRequest` | `BackgroundRunSubmission` | 202 |
| POST | `/api/v1/runs/action-search` | `ActionSearchRequest` | `BackgroundRunSubmission` | 202 |
| GET | `/api/v1/runs` | `none` | `array[BackgroundRunRecord]` | 200 |
| GET | `/api/v1/runs/{run_id}` | `none` | `BackgroundRunRecord` | 200 |
| GET | `/api/v1/runs/{run_id}/progress` | `none` | `BackgroundProgress` | 200 |
| POST | `/api/v1/runs/{run_id}/cancel` | `none` | `BackgroundRunRecord` | 200 |
| GET | `/api/v1/runs/{run_id}/result` | `none` | `BackgroundResultSummary` | 200 |
| GET | `/api/v1/runs/{run_id}/freshness` | `none` | `RetainedTransactionFreshness` | 200 |
| GET | `/api/v1/runs/{run_id}/candidates` | `none` | `CandidateQueryPage` | 200 |
| GET | `/api/v1/runs/{run_id}/candidates/{candidate_id}` | `none` | `CandidateDetail` | 200 |
| GET | `/api/v1/runs/{run_id}/states/{state_id}` | `none` | `CompletedStateDetail` | 200 |
| DELETE | `/api/v1/runs/{run_id}` | `none` | `empty` | 204 |

`/refreshes/current` is registered before the ID route. Snapshot IDs are selected explicitly, with no fallback. Compact snapshot listing leaves team_count null; detail loads verified canonical content. Refresh bodies select only the configured local profile/league/season and optional safe-week request; they accept no credential, URL, local rule path or authority override. Manual-rule/profile availability is not evidence a rule applied. Current records/results are typed as above; refresh history and runtime publication semantics remain with their [current owner](TECHNICAL_REFERENCE.md#commit-and-cancellation-boundaries).

Projected baseline is a synchronous, snapshot-digest-bound execution of one season. The request accepts IR and waiver policies, incomplete-valuation handling, and an optional standings tiebreak seed. No outcome-model seed, path count, or precision settings are used. The response returns weekly matchups and lineups, rankings and postseason placements, the transaction ledger, scoring policy and source identifiers, and unresolved capabilities. The operation creates no retained run. Invalid or unsupported execution evidence returns 422.

The projected-baseline response includes the additive `standings_series`
array. Each point identifies its scoring week, canonical matchup period,
evidence basis, completeness, and per-team ranks. `snapshot_start` records
the preserved team ranks entering the modeled regular-season horizon.
`projected` points use the deterministic simulator's weekly ranking tables
and the existing ranking authority for any explicitly configured standings
fallback seed. Shared ranks carry the unresolved-tie marker. Unexecuted weeks
or unsupported ranking results retain null ranks, and postseason weeks are
excluded. Older responses and other projected response paths can omit the field.

`historical_replay` points use the retained ESPN league schedule and full
period settings from the verified snapshot. The historical calendar must
agree with the canonical horizon. Earlier regular-season periods are ranked
only when every team has a settled matchup in each completed period and the
prefix exactly reconciles to snapshot wins, losses, ties, and points for and
against. The replay uses the supported standings rules recorded in the snapshot
without a modeled fallback seed. It does not authenticate game-date rule
changes or reproduce an ESPN standings observation from each week.
`period_end_scoring_week` identifies the settlement boundary for each
historical point. Intermediate weeks of multiweek periods and unverifiable
prefixes have null ranks. `historical_boundary` on the starting observation
records whether the last replayed ranks also agree uniquely with every stored
starting rank. Record reconciliation and rank agreement are separate; an
unverified boundary breaks the connecting line. The series supplies no Monte
Carlo weekly distributions.


The additive projected-baseline `championship_rounds` field binds configured
rounds to their canonical matchup periods and scoring weeks. Its nodes come
from the deterministic postseason graph when available. A configured round can
have no nodes if the simulator could not establish the graph. Realized or
pending matchups remain in `postseason`, keyed to championship graph nodes
by `purpose`. Bye status, scoring-week contributions and winners come from
the existing matchup records. Older responses and other projection routes may
omit the round field. The retained Monte Carlo contract provides qualification,
championship and placement probabilities without round-advancement estimates.

The optional projected-baseline `consolation_rounds` field uses the same
period and node shape. Nodes come from the consolation graph, whose sources
may reference either the winner or loser of an earlier node. For an explicit
ladder configuration, only opening graph nodes are returned because later
matchups use the configured position transitions. The existing `postseason`
records and team final placements remain authoritative in both cases. A round
without nodes supplies its configured scoring weeks without establishing
connections, including when bye re-entry remains unresolved. Older responses
and other projection routes can omit the field.

Projected scenario comparison adds the existing manual scenario intent to the
projection request. The response contains both season results, their final
rosters, the resolved effective timeline, explicit edits and structural roster
completion actions. `prepare_projected_season()` resolves the common evidence
and score table. `compare_projected_scenario()` uses the same manual transaction
preparation as sampled comparison. It reuses the resolved scores across both
runs and reselects their applicable current-week starter values after eligible
transfers. Existing Monte Carlo request, path, and result identities are unchanged.
The projection operation uses no sampling and creates no retained run.

Retained Monte Carlo trade results carry the baseline engine run, configuration
and precision identities alongside the paired estimates. Timed comparisons
continue to reuse compatible baseline paths in the existing process-local
store. Cross-workspace reuse requires exposing the corresponding standalone
baseline estimates, completeness and precision through retained results. League
Overview must match snapshot, evidence and policy context and prefer stronger
compatible statistical evidence. A paired trade result never replaces the
unchanged baseline or launches another run to populate League Overview.


| GET query surface | Declared parameters / defaults |
|---|---|
| snapshots list and snapshot detail | `league_id=null` (>0), `season=null` (>=2000); detail takes path `snapshot_id` |
| runs list | `status=null` (queued, running, cancel_requested, completed, cancelled, failed, interrupted), `limit=50` (1–200); newest first, no offset or server-side snapshot filter |
| candidate page | `offset=0` (>=0), `limit=50` (1–200), `sort_key="candidate_id"`, `direction="asc"`, `ordering=null`, `authorization=null`, `acquisition_status=null`, `evaluated=null`, `team_id=null` (>0); exact allowlist in T7 |
| other versioned GET routes | Path identifiers only; no additional declared query parameters |

### Validation, nulls and compatibility

All ContractModel DTOs are frozen and forbid extra fields. This is **not global strict coercion**: strict integer/float constraints apply where explicitly declared; ordinary booleans and unannotated fields follow Pydantic behavior. HTTP query strings undergo FastAPI parsing. Undeclared query keys are **ignored**, not additional supported operators and not guaranteed validation failures. Recognized sort/filter values reject when outside the store allowlist. Do not infer query strictness from JSON-body extra-field rejection.

The registry below lists every concrete DTO, all fields, required/optional status, JSON type/ref, nullable union, literal values, defaults and schema bounds. `name?` means omittable; **null is allowed only when explicitly shown**. Required nullable fields must still be supplied. `T[]` is a JSON array; `[T,U]` a fixed positional array; references are other registry models. `JsonValue` is recursive JSON scalar/array/object/null. Bounds use `>`, `>=`, `<`, `<=`, minLength/minItems/maxItems; defaults are JSON values, so Python tuples appear as arrays. These are wire schema shapes, not a promise of Python input coercion or cross-field legality. Date-time fields use ISO date-time strings; authoritative UTC/context validation remains at its domain boundary.

Normal dispersion requires at least one of base_stddev_points/projection_scale positive, not both zero. Precision minimum_paths cannot exceed maximum_paths. Baseline simulation.path_count must equal precision.maximum_paths; search maximum_paths_per_state must match simulation.path_count before resource clamping. Engine validation additionally checks finite values, ownership, family/order compatibility, timing, rules and evidence. DTO parse success never grants execution permission. Explicit failure/capability-incomplete responses remain distinct.

### Application admission and resource policies

These are injected **application policy defaults**, verified against `SynchronousSearchSafetyPolicy` in [service.py](../src/fantasy_football/app/service.py) and `BackgroundRunPolicy` in [background.py](../src/fantasy_football/app/background.py). They are not league rules, mathematical precision defaults or limits on direct engine calls. [T8 retention policy](#retained-run-store-and-retention-policy) documents the three storage/retention defaults from the same background policy.

| Policy field | Default |
|---|---:|
| SynchronousSearchSafetyPolicy.maximum_wall_clock_seconds | 30 |
| SynchronousSearchSafetyPolicy.maximum_evaluation_states | 25 |
| SynchronousSearchSafetyPolicy.maximum_candidate_limit | 10000 |
| SynchronousSearchSafetyPolicy.maximum_paths_per_state | 1000 |
| BackgroundRunPolicy.maximum_active_runs | 1 |
| BackgroundRunPolicy.maximum_pending_runs | 8 |
| BackgroundRunPolicy.maximum_engine_workers_per_run | 2 |
| BackgroundRunPolicy.maximum_total_engine_workers | 2 |
| BackgroundRunPolicy.maximum_wall_clock_seconds | 3600 |
| BackgroundRunPolicy.maximum_evaluation_states | 1000 |
| BackgroundRunPolicy.maximum_paths_per_state | 10000 |
| BackgroundRunPolicy.maximum_baseline_paths | 10000 |
| BackgroundRunPolicy.maximum_manual_scenario_paths | 10000 |

Action search must explicitly supply finite `wall_clock_seconds` and `evaluation_state_limit` in either transport; omitted values reject rather than acquire an implicit budget. Synchronous resource checks run **before snapshot load** and engine execution; background admission loads/validates the selected snapshot **before type-specific resource checks**. Background baseline/manual admission validates simulation/precision path agreement and their independent ceilings; search's per-state ceiling is a different policy. The synchronous candidate ceiling applies only when candidate_limit is supplied; it is not automatic pruning. Background action admission checks both worker_count <= maximum_engine_workers_per_run and worker_count * maximum_active_runs <= maximum_total_engine_workers, even if fewer runs happen to be active at that instant.

Background baseline execution uses the existing spawn executor. The worker
count is capped by the per-run ceiling and the integer global worker budget
divided by configured active runs. A batch plan above ten paths can use two
workers. A one-worker allowance or smaller batch plan uses one child running
paths sequentially. With no child allowance, and for synchronous baselines,
paths run in-process. Dispatch bounds outstanding tasks by the number of
workers. The parent reconciles ordered path evidence and owns precision
decisions, lease, cancellation and result publication. The worker lifecycle
option does not enter analytical or checkpoint identities.

During one application baseline execution, the parent may reuse the validated
simulation configuration digest for path slices of the same immutable
snapshot, model and configuration. It compares every configuration field
except path start and count by identity. Other inputs use the ordinary
validation and hashing path. The digest inputs and the seed-bearing run
identity check stay the same. The scope exits with the baseline computation
and is not passed to spawned workers or checkpoint recovery.

After validation, background submission checks closing/queue capacity under lock before creating durable work. Queued, running and cancel_requested records count toward maximum_active_runs + maximum_pending_runs; a full queue rejects with background_queue_full instead of silently dropping or trimming work. Active scheduling uses a bounded thread executor; nested engine worker admission is separate. [T8 commit boundaries](#commit-and-cancellation-boundaries) retain submission compensation and cancellation races, rather than promising that every application executor shares this guarantee.

The focused acquisition check accepts the exact existing action-search
request and expected canonical snapshot digest. It only admits one
standalone acquisition and at most one nominated drop for checking.
It verifies the latest saved league/season source and supported full-week
boundary, then reuses initial-state and legal candidate enumeration without
starting a valuation or creating a run. The response binds league, season,
snapshot, team, acquired player, request JSON digest and service build.
Each modeled destination carries its own disposition, reason and assumptions.
The exact standalone scope contains one add and either its nominated drop
or no drop. A checked add/drop never produces add-only candidates. Different
legal destination slots may still be evaluated for that same transaction.
The submission includes the checked request digest, canonical source digest
and build. The coordinator verifies request identity and rechecks eligibility,
latest saved source and full-week support under the source write fence
through durable admission. Focused requests cannot use ordinary action-search
submission. The existing worker and resource policy applies. Opening retained evidence
performs read-only queries. This contract is hypothetical and grants no
permission to submit transactions to ESPN.

`response_candidate_limit` (1–500, default 100) bounds serialized action-search summary rows and sets response_truncated; it does **not** cap the candidate universe or evaluation. Background observation copies all generated retained candidates independently of that display limit. Generation/state/path/time bounds can leave analytical coverage, precision or ranking incomplete and must disclose actual exposure. Search deadlines are cooperative at safe boundaries; an active exact batch can overrun and reports wall_clock_overrun_seconds while retaining completed work. These application budgets are not CPU/RSS isolation, a physical-memory ceiling or a throughput/precision guarantee. [Process workers and resource policies](#process-workers-and-resource-policies) owns numerical execution; [Preflight, bounded execution and trusted indexing](#preflight-bounded-execution-and-trusted-indexing) owns effective search limits.

Saved Analyses reads the original retained request and result. A manual
result includes its proposed scenario only after the stored request digest,
effective request identity, snapshot and scenario ID reconcile. Proposed transfers remain separate
from completion drops and additions. Standalone acquisition details can
include the destination from the retained candidate state. Older candidate
records without a destination report it as unavailable. Exact focused
acquisition context identifies the checked add and optional drop even when
no candidate was retained. These presentation fields do not change run or
analytical identity. Freshness remains an explicit, read-only check.

The acquisition outlook is an explicit read-only calculation on one latest
verified, regular-week snapshot, manager and optional position. It reuses
verified saved and optimized lineups and the standalone acquisition
enumerator for known free agents and conditional waivers. The current-week
delta compares complete legal starter and bench assignments using the same
optimizer and unchanged reserve assignments. A proposed acquisition needs
verified same-period unlocked pregame evidence before its current-week
value is available. Remaining-season value uses the existing conservative
replacement-adjusted valuation from the following week. The outlook also
checks projection evidence for relevant starters and, when replacement
access matters, the replacement market. Missing evidence remains unavailable,
while explicitly projected zeros and verified byes remain distinct. Observed
roster overflow stays on the focused check route.

Each objective displays at most 20 scored destinations, ordered by exact
value before display rounding, with stable candidate identity breaking exact
ties. Legality checks cycle across players before revisiting additional
destinations for the same player. Equivalent ordinary-slot destinations reuse
valuation for the exact add/drop. Coverage counts checked, rejected and
unchecked destinations and separately reports assessed, unresolved and
unevaluated legal destinations for each objective. The limits are 1,200
destination attempts, 64 distinct moves per objective and a shared
cooperative five-second deadline. When future weeks exist, the legality and
current-week phase uses at most half the time remaining after preparation,
leaving the remainder for remaining-season valuation. An in-progress exact
calculation can exceed its phase deadline. A bounded result
does not resolve the global ordering. Discovery neither draws scenarios
nor admits work. Staging carries the exact add/drop into the existing
focused eligibility and analysis flow. Focused analysis rechecks source
freshness and evaluates the legal destinations for that exact transaction.

Trade discovery is a synchronous read of the latest saved snapshot and
canonical digest, verified again at response. Requests select a team, an
optional partner and an optional player or position target. When both target
filters are set, at least one transferred player must satisfy both. Reserve
players are outside the discovery transfer pool. The search visits partners
and shapes in rounds, ranging across outgoing and incoming bundles, and
reuses the [M5.1 trade enumerator](METHODOLOGY.md#finite-action-grammar-and-chronology)
and M4 structural completion. One-for-one is the default. The optional
multi-player universe adds one-for-two, two-for-one and two-for-two.
Configured vetoes, trade limits and review remain caveats where unverified.
Overflow is unsupported.

The response accounts for all filtered combinations, attempts, structural
rejections and both-team scoring separately by horizon. It attempts at most
64 exchanges with a shared cooperative five-second deadline. When future
weeks exist, the initial phase takes at most half of the time remaining after
preparation. One in-flight completion or paired valuation can run past a
cooperative deadline. Weekly values are differences from each verified
pregame optimal legal lineup, conditional on completion before lineup
locks. The remaining-season comparison uses conservative replacement-adjusted
roster value beginning the next week. Missing projection or permission
evidence leaves the relevant impact unresolved. Exact integer score units
order scored options by the lesser team delta, then by the sum and stable
candidate identity. Each objective displays at most 20 options. The separate
incomplete-evidence list is a bounded sample. No ranking is asserted outside
the scored set.

Discovery applies the existing lock and ownership timing resolver independently
of current-week scoring evidence. Disabled leagues and passed trade deadlines
block discovery. Missing trade timing leaves the proposal unresolved. Verified
later exchanges accrue no current-week effect, and the remaining-season value
comparison starts at the later of the trade boundary and the next week on
frozen saved rosters. It does not forecast intervening roster moves. An
exchange effective this week needs verified current-week evidence for both
lineup valuation and exact analysis preparation.

The response distinguishes explicit transfers from modeled automatic drops
and additions. Completion moves outside the atomic timed Trade Lab contract
are labeled structural hypotheticals, with their completion ledger visible
and forecast and staging withheld. A compatible candidate uses atomic roster
placement for the preview and passes the existing timed manual-transaction
preparation with the exact transfers as its declared changes. Scoring-evidence
failure can leave later timing and the frozen-roster future preview available
while exact timed analysis is unavailable. The handoff carries the verified
week and only the agreed transfers into Trade Lab. Discovery generates zero
paths and admits zero work. Synthetic verification covers timing, scoring
independence, structural completion and exact preparation. Authentic latency
and coverage remain unmeasured.

Ordered plan inspection uses the latest saved snapshot, canonical digest,
manager and one supported full-week pregame boundary. The request supplies
one to three ordered free-agent adds, conditional waiver claims, explicit
drops or atomic trades. Acquisitions specify the exact slot and optional
linked drop. Trade legs preserve participant, player identity and staged
effective week. Each action consumes the preceding state through existing
acquisition, drop or atomic trade rules. Unknown timing, an unsupported
later boundary, conflicts, stale source and unsupported roster evidence
withhold the corresponding result. Each checked prefix returns its roster,
slot usage, disposition and reason. A conditional failure branch skips
the claim and its linked drop and preserves priority before rechecking
the rest of the plan. Single-claim failure branches assume other claims
are conditional successes.

Combined impact compares the final legal roster directly against the
unchanged roster for each affected team. Current-week optimal lineup
points use verified changeable projections and legal placement. The
remaining-season comparison uses the existing replacement-adjusted roster
value from the following week. Coverage or timing limits leave values
unavailable. No automatic roster completion is applied by the strict plan
replay. The optional M5 exploration uses the manually nominated trade
and acquisitions, a four-player trade pool, up to two acquisition
targets, a 20-candidate cap and the existing five-second cooperative
budget. It discloses coverage and withholds structural paths needing
completion or temporary capacity violations. Displayed editable
combinations are independently replayed at the selected destinations.
They receive no resolved-rank claim.

The preview endpoint draws zero paths and submits zero jobs. Separate weekly
and remaining-season recommendation views order complete requester values
using exact score units from the same evaluations; unresolved values stay
available in the all-options view. Coverage and ranking resolution remain
distinct.

Exact mixed-plan analysis uses the existing explicit manual-scenario
background route and retention contract. It accepts the saved full-week
pregame projected-optimal policy only. The observed-lineup and partial-week
executors continue to reject edited initial rosters. A versioned digest
binds the selected plan, source, boundary, failed-claim index, initial
state and ordered post-action state and ledger digests. Admission requires an identified
build and checks its ordered state trace, replays the chosen branch against the latest source under
the source write fence and retains the existing complete model, seed and
simulation request. It rejects blocked or incomplete branches. A failed
claim preserves the linked player and original priority and replays the
remaining actions. Other claims in that branch are conditional successes.

The worker revalidates the same plan and compares the unchanged and
checked completed states with the existing paired full-week engine. It
requires complete matching path and scenario identities. It performs zero
automatic transaction completions at the initial boundary; ordinary
simulated management continues under the existing policy. The initial
scope uses one worker, at most 100 paired paths, and a cooperative 30-second
limit or the smaller existing coordinator limit. Cancellation or timeout
discards unpublished comparison results. The retained response verifies
the original request, build, source, branch and state trace before providing
the conditional result. Freshness can check the saved source; cross-snapshot
mixed-plan compatibility remains unsupported. Coverage, achieved precision
and predictive calibration remain distinct. Synthetic checks establish
this workflow; authentic latency, coverage and operational acceptance remain
open.

### Manager and league outlook

Home binds the manager perspective to the selected league and season and
uses the snapshot retrieval time. It joins current or explicitly selected
matchups by period, team and matchup identity. League Overview shows the
current saved pairings, confirmed byes and teams with no verified pairing.
Projected scoring is a pregame lineup read for the selected pairing. Each
team's result independently checks snapshot, canonical digest, scoring
week, matchup period, team and retrieval time before display. Failed
validation leaves that side unavailable. Partially completed and
unsupported periods retain observed context. The league links reuse the
same persisted manager selector and preserve the active source.

A compatible retained baseline can populate the outlook while the run is
unexpired, its canonical source matches and its lookup is verified.
Earlier-source results open as historical evidence. Forecast model,
coverage, achieved sampling precision and predictive calibration are
separate. Manager transaction links check the retained run, manager
context, request, build and canonical lineage against one exact result.
The ordered-plan requesting team is derived from the verified saved
request. Overview reads and navigation invoke no discovery or simulation
submissions. Private weekly probabilities remain outside the view.

### Measuring the decision workflows

Set `FANTASYOS_DECISION_PERFORMANCE=1` and enable INFO logs for
`fantasy_football.app.decision_performance` to collect opt-in local records.
For Home and League Overview, set session storage key
`fantasyos-decision-performance` to `1` to emit the corresponding record
to the browser console. The browser replay sets this key in its isolated
session. Records use contract `fantasyos.decision-performance.v1`.
They contain the workflow, mode, observed source/build identity, total
wall nanoseconds and phase counts. Diagnostics live outside analytical
responses, request hashes and retained results.

Python records include inclusive and exclusive phase durations using a
high-resolution monotonic clock. Nested inclusive durations overlap.
Subtract no durations from a different clock. Exclusive phases and
unattributed wall time account for the enclosing wall observation. Calling
thread CPU is cumulative CPU for that thread; it excludes other threads
and children. A phase may have fewer returns than calls after cancellation
or failure. An unobserved phase or a null resource field conveys missing
evidence. The asynchronous worker records its own clock interval and
same-process monotonic dispatch delay. Admission records outstanding work
where the coordinator checks its existing queue bound. Run IDs join
admission, worker and retrieval records without changing stored identity.
A compatible completed baseline reuse skips the worker entirely. This
distinction concerns retained reuse, independent of interpreter or cache
warmth.

Browser readiness observations cover the initial shell selection and
the view's forecast/context lookup. They begin at the app load hook or
navigation action, so they exclude earlier browser startup. Browser
resource windows can overlap, and optional lineup checks and full paint
are outside this readiness marker. No worker, CPU or memory claim is
inferred from browser elapsed time.

Source loading combines the store's canonical and raw verification.
Candidate stream advancement can combine generation and feasibility;
this is recorded as `candidate_and_feasibility`. Separate eligibility
timings apply where the code has a distinct timing or atomic check.
Retention covers creation or completed-result serialization and commit as
defined by the enclosing workflow. Diagnostics do not relax resource
budgets. A run near a cooperative deadline can cover fewer candidates
because instrumentation takes time. The recorded order and gate logic
are unchanged.

See [synthetic performance replay](VALIDATION.md#decision-workflow-performance-replay)
for bounded evidence, gaps and the reproducible commands.

### Operator no-draw performance gate

The offline module `fantasy_football.app.representative_gate` constructs
only the application read service over a sealed SQLite snapshot copy.
SQLite connections use immutable, query-only, read-only mode and reject
journal sidecars. Supply a copy created with the existing stopped-service
backup procedure. The original store and run database are outside this
workflow. An exact clean Git revision and verified saved-source digest
bind the manifest. The module neither launches the application server
nor constructs a background coordinator.

Preflight-only is the default. It reports per-workflow eligibility, the
budget and resource observation capabilities. The acceptance digest binds
the source, build, selectors, intended plan, suitability and limits. Version 2
includes `database_seal.resolved_path` and `database_seal.sha256` for the
complete SQLite file. The executing read-only store hashes that file again
before replay and checks its file identity and absence of journal sidecars
throughout the session. Keep the sealed copy private and untouched.
Explicit execution requires that digest from a separate preflight, and
rechecks it in the supervised process. Admission rejects unsuitable saved
sources. Sequential legality is checked in the replay; a blocked plan
stops the pair. The gate uses the existing pregame lineup, acquisition,
trade and ordered-plan implementations. It requires the requested manager
to have a supported regular pregame week and a remaining-season horizon.
The manifest nominates a trade and acquisition in the same three-action
plan. Mixed recommendation enumeration is disabled.

One pair runs weekly lineup, acquisition discovery, trade discovery and
mixed-plan checking in order. The first pass follows verified source
preparation; the second repeats in the same process. Both pass labels
disclose that they may benefit from OS or interpreter warming. A separate
initial preflight source-load trace provides a fresh-process preparation
observation. The gate compares complete emitted result identities for
each bounded operation, including displayed scores and coverage.
An attempt or valuation cap is valid bounded evidence. A cooperative time
stop, cancellation, blocked step or mismatch ends the session. The existing
per-workflow ceilings continue to apply. The separate parent terminates the
single worker after 60 seconds; the cancellation sentinel file is checked
at diagnostic phase boundaries. A hard termination can leave only the
records transmitted before the stop.

Process CPU covers the worker lifetime interval and phase diagnostics
separately report calling-thread CPU. Windows and supported POSIX observers
report the process-lifetime peak working set or RSS where available.
Child-process peak is unavailable. The gate runs zero simulation engines
and creates zero analytical jobs. See [operator commands and acceptance](VALIDATION.md#representative-no-draw-performance-gate).

### Wire schema registry

Weekly lineup guidance is an on-demand read of one immutable snapshot and team. The service requires the current saved scoring week to be the verified unplayed boundary and uses current-week source reconciliation to verify changeable assignments and score evidence. It passes configured starter and bench slots, owned non-reserve players, eligibility and supported pregame projections to the existing deterministic roster-slot optimizer. Reserve assignments stay fixed. The complete roster assignment is checked with the existing proposed-lineup validator before returning starters. A missing boundary, unsupported scoring or permission evidence, or incomplete legal solution returns `weekly_lineup_unavailable`. There is no live refresh or transaction submission. `WeeklyLineupDecision` identifies snapshot, canonical SHA-256, team, scoring week and retrieval time, and returns each starter's player ID, slot ID and projected points for both lineups with their totals.

| DTO | Fields: required unless marked `?`; types, bounds and defaults |
|---|---|
| `SnapshotSelector` | `snapshot_id: string{minLength=1}`; `league_id?: integer{>0} or null=null`; `season?: integer{>=2000} or null=null` |
| `SnapshotListQuery` | `league_id?: integer{>0} or null=null`; `season?: integer{>=2000} or null=null` |
| `TeamSummary` | `team_id: integer`; `display_name: string`; `wins: integer`; `losses: integer`; `ties: integer`; `points_for: number`; `standing: integer or null`; `playoff_seed: integer or null`; `waiver_priority: integer or null` |
| `PlayerSummary` | `player_id: integer`; `display_name: string or null`; `default_position_id: integer`; `eligible_lineup_slot_ids: integer[]`; `nfl_team_id: integer`; `injury_status: string or null`; `acquisition_status: string`; `is_undroppable: boolean or null`; `nfl_team_abbreviation?: string or null=null` |
| `RosterAssignment` | `player_id: integer`; `team_id: integer`; `lineup_slot_id: integer` |
| `WeeklyStarter` | `player_id: integer`; `lineup_slot_id: integer`; `projected_points: number` |
| `WeeklyPlayerContext` | `player_id: integer`; `nfl_team: string or null`; `nfl_opponent: string or null`; `kickoff_utc: string(date-time) or null`; `nfl_home?: boolean or null=null`; `reserve_projected_points?: number or null=null` |
| `WeeklyBenchAlternative` | `bench_player_id: integer`; `starter_player_id: integer`; `starter_slot_id: integer`; `projected_points: number` |
| `WeeklyLineupDecision` | `snapshot_id: string`; `canonical_sha256: string`; `team_id: integer`; `scoring_week: integer`; `retrieval_finished_at_utc: string(date-time)`; `saved_starters: WeeklyStarter[]`; `projected_starters: WeeklyStarter[]`; `saved_projected_points: number`; `optimized_projected_points: number`; `matchup_period_id: integer`; `saved_bench?: WeeklyStarter[]=[]`; `bench_alternatives?: WeeklyBenchAlternative[]=[]`; `player_context?: WeeklyPlayerContext[]=[]` |
| `MatchupPeriodSummary` | `matchup_period_id: integer`; `scoring_weeks: integer[]`; `phase: string` |
| `MatchupSummary` | `matchup_id: integer`; `matchup_period_id: integer`; `home_team_id: integer or null`; `away_team_id: integer or null`; `bracket_type: string or null`; `entry_status: string` |
| `ObservedMatchupResult` | `matchup_id: integer{>0}`; `home_team_id: integer{>0}`; `away_team_id: integer{>0}`; `home_score: number`; `away_score: number`; `winner: "HOME" / "AWAY" / "TIE"` |
| `RecentLeagueResults` | `snapshot_id: string`; `source_id: string`; `matchup_period_id: integer`; `scoring_weeks: integer[]`; `results: ObservedMatchupResult[]` |
| `RuleCapability` | `capability: string`; `status: string`; `source_id?: string or null=null`; `detail?: string or null=null` |
| `LeagueStructure` | `lineup_slot_capacities: [integer, integer, string]{minItems=3,maxItems=3}[]`; `ordinary_roster_capacity: integer`; `reserve_roster_capacity: integer`; `championship_qualifier_count: integer or null`; `championship_round_count: integer`; `consolation_enabled: boolean or null`; `acquisition_type: string`; `acquisition_uses_budget: boolean`; `lineup_slot_labels?: [integer, string or null]{minItems=2,maxItems=2}[]=[]`; `scoring_rule_count?: integer or null=null`; `division_ids?: integer[]=[]`; `playoff_reseed?: boolean or null=null`; `season_acquisition_limit?: integer or null=null`; `matchup_acquisition_limit?: integer or null=null`; `first_seeding_tiebreak?: string or null=null`; `production_market_supported?: boolean or null=null` |
| `ScoringWeekStateSummary` | `scoring_week: integer`; `status: "completed" / "partial" / "unplayed" / "unresolved"`; `rationale: string` |
| `LiveScoringSummary` | `current_scoring_period: integer`; `last_fully_completed_period: integer or null`; `earliest_unresolved_period: integer or null`; `next_fully_unplayed_period: integer or null`; `supported_simulation_week: integer or null`; `partial_week_simulation_required: boolean`; `boundary_method: "automatic" / "manual_override" / "unresolved"`; `boundary_rationale: string`; `weeks: ScoringWeekStateSummary[]`; `unresolved_capabilities: string[]`; `current_week_execution_available?: boolean=false`; `current_week_limitations?: string[]=[]`; `supported_trade_weeks?: integer[]=[]`; `player_earliest_trade_weeks?: [integer, integer]{minItems=2,maxItems=2}[]=[]`; `trade_timing_limitation?: string or null=null` |
| `SavedChampionshipStructure` | `routing: "fixed" / "unavailable"`; `rounds: ProjectedChampionshipRound[]` |
| `SnapshotSummary` | `api_schema_version?: "1.0"="1.0"`; `snapshot_id: string`; `league_id: integer`; `league_name?: string or null=null`; `season: integer`; `canonical_schema_version: integer`; `canonical_sha256: string`; `source_count: integer`; `source_ids?: string[]=[]`; `published_at_utc: string(date-time)`; `retrieval_finished_at_utc: string(date-time)`; `first_simulation_week: integer`; `final_simulation_week: integer`; `team_count: integer or null`; `teams?: TeamSummary[]=[]`; `players?: PlayerSummary[]=[]`; `roster_assignments?: RosterAssignment[]=[]`; `matchup_periods?: MatchupPeriodSummary[]=[]`; `matchups?: MatchupSummary[]=[]`; `league_structure?: LeagueStructure or null=null`; `championship_structure?: SavedChampionshipStructure or null=null`; `capabilities?: RuleCapability[]=[]`; `live_scoring?: LiveScoringSummary or null=null` |
| `DraftRosterEvidence` | `evidence_version?: "draft-roster-evidence-v1"="draft-roster-evidence-v1"`; `snapshot_id: string`; `canonical_sha256: string`; `league_id: integer`; `season: integer`; `retrieval_started_at_utc: string(date-time)`; `retrieval_finished_at_utc: string(date-time)`; `latest_saved: boolean`; `scoring_identity: string`; `roster_source_ids: string[]`; `teams: integer[]`; `players: [integer, integer[]]{minItems=2,maxItems=2}[]`; `slots: [integer, integer, string]{minItems=3,maxItems=3}[]`; `finite_position_limits: [integer, integer]{minItems=2,maxItems=2}[]`; `owners: [integer, integer, integer]{minItems=3,maxItems=3}[]` |
| `NormalOutcomeModelConfiguration` | `model_type?: "provisional_normal"="provisional_normal"`; `base_stddev_points: number{>=0.0}`; `projection_scale: number{>=0.0}` |
| `SimulationConfiguration` | `master_seed: integer`; `path_count: integer{<=10000,>0}`; `first_path_index?: integer{>=0}=0`; `ir_policy: "projection_based" / "strict"`; `waiver_boundary: "unresolved" / "modeled_weekly_v1"`; `reject_incomplete_valuations?: boolean=true`; `require_complete?: boolean=true`; `use_observed_current_week_lineup?: boolean=false`; `automatic_roster_policy?: "mandatory_marginal_lineup_v1"="mandatory_marginal_lineup_v1"`; `standings_fallback_seed?: integer or null=null` |
| `PrecisionSettings` | `family_confidence_level: number{>0.0,<1.0}`; `target_half_width_probability: number{>0.0,<1.0}`; `minimum_paths: integer{<=10000,>0}`; `maximum_paths: integer{<=10000,>0}`; `evaluation_interval_paths: integer{<=10000,>0}` |
| `BuildProvenance` | `package_version: string`; `build_revision: string or null`; `revision_status: "explicit" / "unknown"` |
| `RunIdentity` | `identity_schema_version: "application-run-identity-v1"`; `analytical_equivalence_sha256: string`; `application_execution_sha256: string`; `presentation_query_sha256: string`; `execution_nonce: string`; `build: BuildProvenance` |
| `ConfidenceInterval` | `method: string`; `interval_confidence_level: number`; `simultaneous_family_confidence_level: number`; `lower_probability: number`; `upper_probability: number`; `half_width_probability: number` |
| `ProbabilityValue` | `successes: integer`; `trials: integer`; `probability: number or null`; `interval: ConfidenceInterval or null`; `precision_reached: boolean` |
| `PlacementProbability` | `placement: integer`; `estimate: ProbabilityValue` |
| `TeamProbabilityResult` | `team_id: integer`; `championship: ProbabilityValue`; `playoff_qualification: ProbabilityValue`; `final_placements: PlacementProbability[]` |
| `AnalysisProvenance` | `snapshot_id: string`; `canonical_sha256: string`; `simulation_config_sha256: string`; `engine_run_identity_sha256: string`; `model_id: string`; `model_parameters: [string, string or integer or number or boolean]{minItems=2,maxItems=2}[]`; `master_seed: integer`; `first_path_index: integer`; `requested_path_count: integer`; `effective_request_sha256: string`; `application_run: RunIdentity` |
| `ProjectedBaselineRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `canonical_sha256: string`; `ir_policy?: "projection_based" / "strict"="projection_based"`; `waiver_boundary?: "unresolved" / "modeled_weekly_v1"="modeled_weekly_v1"`; `reject_incomplete_valuations?: boolean=true`; `standings_fallback_seed?: integer or null=null` |
| `ProjectedSeasonWeek` | `scoring_week: integer`; `phase: string`; `lineups: FrozenTeamWeek[]`; `matchups: MatchupResult[]` |
| `ProjectedObservedScore` | `player_id: integer`; `scoring_week: integer`; `points: number`; `basis: string`; `observed_points: number or null`; `source_id: string`; `projection_source_id: string or null` |
| `JourneyTeamRank` | `team_id: integer`; `rank: integer{>0} or null`; `unresolved_tie?: boolean=false` |
| `JourneyStandingsPoint` | `scoring_week: integer{>0}`; `matchup_period_id: integer{>0}`; `basis: "snapshot_start" / "projected" / "historical_replay"`; `status: "complete" / "unresolved" / "unavailable"`; `teams: JourneyTeamRank[]`; `period_end_scoring_week?: integer{>0} or null=null`; `historical_boundary?: "reconciled" / "records_unverified" / "ranks_unverified" or null=null` |
| `ProjectedChampionshipRound` | `round_number: integer{>0}`; `matchup_period_id: integer{>0}`; `scoring_weeks: integer{>0}[]`; `nodes: BracketGraphNode[]` |
| `ProjectedBaselineResult` | `consolation_rounds?: ProjectedChampionshipRound[] or null=null`; `championship_rounds?: ProjectedChampionshipRound[] or null=null`; `standings_series?: JourneyStandingsPoint[] or null=null`; `api_schema_version?: "1.0"="1.0"`; `snapshot_id: string`; `canonical_sha256: string`; `status: string`; `teams: FinalTeamSeasonRecord[]`; `weeks: ProjectedSeasonWeek[]`; `postseason: PostseasonMatchup[]`; `champion_team_id: integer or null`; `transactions: TransactionRecord[]`; `observed_source_ids: string[]`; `observed_scores: ProjectedObservedScore[]`; `projection_source_ids: string[]`; `missing_projection_count: integer`; `assumptions: string[]`; `unresolved_capabilities: string[]` |
| `BaselineAnalysisRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `simulation: SimulationConfiguration`; `precision: PrecisionSettings`; `outcome_model: NormalOutcomeModelConfiguration` |
| `BaselineAnalysisResult` | `api_schema_version?: "1.0"="1.0"`; `provenance: AnalysisProvenance`; `precision_config_sha256: string`; `stopping_reason: string`; `league_wide_precision_reached: boolean`; `requested_paths: integer`; `completed_paths: integer`; `incomplete_paths: integer`; `candidate_coverage_complete?: null=null`; `teams: TeamProbabilityResult[]`; `incomplete_capabilities: [string, integer]{minItems=2,maxItems=2}[]`; `limitations: string[]` |
| `RosterChangeInput` | `player_id: integer`; `from_team_id: integer or null`; `to_team_id: integer or null` |
| `ProtectedPlayerInput` | `team_id: integer`; `player_id: integer` |
| `EffectiveTradeInput` | `transfers: RosterChangeInput[]{minItems=1}`; `selected_week?: integer{>=1,<=25} or null=null` |
| `ManualScenarioInput` | `scenario_id: string{minLength=1}`; `changes: RosterChangeInput[]`; `protected_players?: ProtectedPlayerInput[]=[]`; `effective_trades?: EffectiveTradeInput[]=[]` |
| `ProjectedScenarioRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `canonical_sha256: string`; `ir_policy?: "projection_based" / "strict"="projection_based"`; `waiver_boundary?: "unresolved" / "modeled_weekly_v1"="modeled_weekly_v1"`; `reject_incomplete_valuations?: boolean=true`; `standings_fallback_seed?: integer or null=null`; `scenario: ManualScenarioInput` |
| `ProjectedScenarioResult` | `api_schema_version?: "1.0"="1.0"`; `scenario_id: string`; `timeline: EffectiveTrade[]`; `explicit_changes: RosterChangeInput[]`; `forced_drops: ScenarioRosterAction[]`; `automatic_additions: ScenarioRosterAction[]`; `baseline: ProjectedBaselineResult`; `hypothetical: ProjectedBaselineResult`; `baseline_final_roster: RosterEntry[]`; `hypothetical_final_roster: RosterEntry[]` |
| `ProjectedOpportunityRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `canonical_sha256: string`; `ir_policy?: "projection_based" / "strict"="projection_based"`; `waiver_boundary?: "unresolved" / "modeled_weekly_v1"="modeled_weekly_v1"`; `reject_incomplete_valuations?: boolean=true`; `standings_fallback_seed?: integer or null=null`; `requesting_team_id: integer`; `counterparty_team_id: integer` |
| `ProjectedOpportunitySeason` | `season: ProjectedBaselineResult`; `final_roster: RosterEntry[]` |
| `ProjectedOpportunityCandidate` | `candidate_id: string`; `actions: UnifiedAction[]`; `completed_state_sha256: string or null`; `timeline: EffectiveTrade[]`; `explicit_changes: RosterChangeInput[]`; `forced_drops: ScenarioRosterAction[]`; `automatic_additions: ScenarioRosterAction[]`; `caveats: string[]`; `evaluation_index: integer{>=0} or null`; `limitation: string or null` |
| `ProjectedOpportunityResult` | `api_schema_version?: "1.0"="1.0"`; `snapshot_id: string`; `canonical_sha256: string`; `configuration_sha256: string`; `generated_candidates: integer{>=0}`; `candidate_coverage_complete: boolean`; `evaluation_coverage_complete: boolean`; `truncation_reason: string or null`; `baseline: ProjectedOpportunitySeason or null`; `evaluations: ProjectedOpportunitySeason[]`; `candidates: ProjectedOpportunityCandidate[]` |
| `ManualScenarioRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `simulation: SimulationConfiguration`; `precision: PrecisionSettings`; `outcome_model: NormalOutcomeModelConfiguration`; `scenario: ManualScenarioInput`; `mixed_plan?: MixedPlanEvidence or null=null` |
| `PairedMetricResult` | `baseline_probability: number`; `scenario_probability: number`; `difference_probability_points: number`; `improved_paths: integer`; `worsened_paths: integer`; `unchanged_paths: integer`; `interval_lower_probability_points: number`; `interval_upper_probability_points: number` |
| `TeamScenarioResult` | `team_id: integer`; `championship: PairedMetricResult`; `playoff_qualification: PairedMetricResult`; `final_placements: [integer, PairedMetricResult]{minItems=2,maxItems=2}[]` |
| `WeeklyLineupResult` | `scoring_week: integer`; `baseline_starter_player_ids: integer[]`; `hypothetical_starter_player_ids: integer[]`; `baseline_bench_player_ids: integer[]`; `hypothetical_bench_player_ids: integer[]`; `baseline_reserve_player_ids: integer[]`; `hypothetical_reserve_player_ids: integer[]`; `baseline_projected_points: number`; `hypothetical_projected_points: number`; `projected_points_difference: number`; `baseline_vacancy_count: integer`; `hypothetical_vacancy_count: integer` |
| `TeamLineupResult` | `team_id: integer`; `changed_scoring_weeks: integer[]`; `weeks: WeeklyLineupResult[]` |
| `ManualScenarioResult` | `api_schema_version?: "1.0"="1.0"`; `provenance: AnalysisProvenance`; `scenario_id: string`; `scenario_sha256: string`; `precision_config_sha256: string`; `baseline_simulation_config_sha256: string`; `hypothetical_simulation_config_sha256: string`; `baseline_engine_run_identity_sha256: string`; `hypothetical_engine_run_identity_sha256: string`; `matched_path_count: integer`; `affected_team_ids: integer[]`; `forced_drop_player_ids: integer[]`; `automatic_addition_player_ids: integer[]`; `teams: TeamScenarioResult[]`; `lineup_explanations: TeamLineupResult[]`; `assumptions: string[]`; `mixed_plan?: MixedPlanEvidence or null=null`; `mixed_plan_impacts?: JsonValue[]=[]`; `mixed_plan_state_sha256?: string[]=[]` |
| `TradeShapeInput` | `outgoing_count: integer{>0}`; `incoming_count: integer{>0}` |
| `UnifiedCandidateConfiguration` | `exact_standalone_acquisition?: boolean=false`; `requesting_team_id: integer`; `action_families: "trade" / "trade_chain" / "acquisition"[]`; `action_orderings: "standalone_trade" / "standalone_chain" / "standalone_acquisition" / "trade_then_acquisition" / "acquisition_then_trade" / "chain_then_acquisition" / "multiple_acquisitions"[]`; `counterparty_team_ids?: integer[]=[]`; `tradeable_player_ids?: integer[]=[]`; `acquisition_player_ids?: integer[]=[]`; `eligible_drop_player_ids?: integer[] or null=null`; `trade_shapes?: TradeShapeInput[]=[]`; `minimum_trade_chain_length?: integer{>0}=2`; `maximum_trade_chain_length?: integer{>0}=2`; `maximum_total_action_count?: integer{>0}=2`; `acquisition_status_filter?: "free_agent" / "waivers" / "hold" / "unresolved"[] or null=null`; `waiver_boundary?: "unresolved" / "modeled_weekly_v1"="unresolved"`; `protected_player_ids?: integer[]=[]` |
| `SearchSamplingSettings` | `confidence_level: number{>0.0,<1.0}`; `target_paired_half_width_probability_points: number{>0.0,<1.0}`; `initial_paths: integer{<=10000,>0}`; `refinement_batch_paths: integer{<=10000,>0}`; `maximum_paths_per_state: integer{<=10000,>0}`; `minimum_finalist_states: integer{>0}`; `unique_state_evaluation_budget?: integer{>0} or null=null` |
| `SearchResourceSettings` | `execution_mode?: "sequential_reference" / "bounded_overlap"="sequential_reference"`; `worker_count?: integer{>0}=1`; `maximum_in_flight_states?: integer{>0}=1`; `paths_per_worker_task?: integer{>0}=1`; `queue_capacity?: integer{>0}=64`; `candidate_limit?: integer{>0} or null=null`; `evaluation_state_limit?: integer{>0} or null=null`; `simulation_path_budget?: integer{>0} or null=null`; `wall_clock_seconds?: number{>0.0} or null=null`; `index_page_size?: integer{>0}=128` |
| `ActionSearchRequest` | `api_schema_version?: "1.0"="1.0"`; `snapshot: SnapshotSelector`; `simulation: SimulationConfiguration`; `outcome_model: NormalOutcomeModelConfiguration`; `candidate_search: UnifiedCandidateConfiguration`; `evaluation_mode: "fixed" / "progressive"`; `sampling: SearchSamplingSettings`; `resources?: SearchResourceSettings={"candidate_limit":null,"evaluation_state_limit":null,"execution_mode":"sequential_reference","index_page_size":128,"maximum_in_flight_states":1,"paths_per_worker_task":1,"queue_capacity":64,"simulation_path_budget":null,"wall_clock_seconds":null,"worker_count":1}`; `response_candidate_limit?: integer{>=1,<=500}=100` |
| `TransactionPlanAction` | `kind: "add" / "waiver" / "drop" / "trade"`; `player_id?: integer or null=null`; `drop_id?: integer or null=null`; `slot_id?: integer or null=null`; `partner_id?: integer or null=null`; `outgoing?: integer[]{maxItems=2}=[]`; `incoming?: integer[]{maxItems=2}=[]`; `effective_week?: integer or null=null` |
| `TransactionPlanRequest` | `snapshot: SnapshotSelector`; `canonical_sha256: string`; `requesting_team_id: integer`; `actions: TransactionPlanAction[]{minItems=1,maxItems=3}`; `discover?: boolean=false` |
| `TradeDiscoveryRequest` | `snapshot: SnapshotSelector`; `canonical_sha256: string`; `requesting_team_id: integer`; `counterparty_team_id?: integer or null=null`; `target_player_id?: integer or null=null`; `position_id?: integer or null=null`; `include_multi_player?: boolean=false` |
| `TradeDiscoveryImpact` | `team_id: integer`; `current_week_delta: number or null`; `rest_of_season_delta: number or null` |
| `TradeDiscoveryCompletion` | `team_id: integer`; `player_id: integer`; `action: "drop" / "add"` |
| `TradeDiscoveryOption` | `candidate_id: string`; `counterparty_team_id: integer`; `outgoing_player_ids: integer[]`; `incoming_player_ids: integer[]`; `eligibility: "verified_eligible" / "later_eligible" / "structural_hypothetical" / "blocked" / "unresolved"`; `effective_week: integer or null`; `analysis_compatible: boolean`; `eligibility_detail: string`; `completion: TradeDiscoveryCompletion[]`; `assumptions: string[]`; `impacts: TradeDiscoveryImpact[]`; `current_week_outlook: string`; `rest_of_season_outlook: string`; `conflicting_horizons: boolean` |
| `MixedPlanEvidence` | `plan: TransactionPlanRequest`; `failed_claim_index?: integer{>=0} or null=null`; `checked_plan_sha256: string`; `ordered_state_sha256: string[]{minItems=1,maxItems=3}`; `build: BuildProvenance` |
| `TradeDiscoveryResult` | `snapshot_id: string`; `canonical_sha256: string`; `requesting_team_id: integer`; `scoring_week: integer`; `combinations: integer`; `attempted: integer`; `structurally_rejected: integer`; `current_week_scored: integer`; `rest_of_season_assessed: integer`; `rest_of_season_scored: integer`; `stop_reason: "complete" / "attempt_limit" / "time_limit"`; `current_week: TradeDiscoveryOption[]`; `rest_of_season: TradeDiscoveryOption[]`; `unresolved: TradeDiscoveryOption[]`; `rejection_examples: string[]` |
| `AcquisitionOutlookRequest` | `snapshot: SnapshotSelector`; `canonical_sha256: string`; `requesting_team_id: integer{>0}`; `position_id?: integer{>=0} or null=null` |
| `AcquisitionOutlookMove` | `candidate_id: string`; `acquired_player_id: integer`; `dropped_player_id: integer or null`; `destination_slot_id: integer{>=0}`; `disposition: string`; `reason?: string or null=null`; `assumptions?: string[]=[]`; `current_week_delta?: number or null=null`; `rest_of_season_delta?: number or null=null` |
| `AcquisitionOutlookResult` | `snapshot_id: string`; `canonical_sha256: string`; `requesting_team_id: integer{>0}`; `matchup_id: integer{>0}`; `opponent_team_id: integer{>0}`; `lineup: WeeklyLineupDecision`; `final_scoring_week: integer{>0}`; `pool_players: integer{>=0}`; `scope_destinations: integer{>=0}`; `attempted: integer{>=0}`; `evaluated: integer{>=0}`; `evaluated_rest_of_season: integer{>=0}`; `unevaluated_current_week: integer{>=0}`; `unevaluated_rest_of_season: integer{>=0}`; `rejected: integer{>=0}`; `stop_reason: "complete" / "attempt_limit" / "valuation_limit" / "time_limit"`; `unresolved_current_week: integer{>=0}`; `unresolved_rest_of_season: integer{>=0}`; `current_week: AcquisitionOutlookMove[]`; `rest_of_season: AcquisitionOutlookMove[]`; `blocked: AcquisitionOutlookMove[]`; `unranked: AcquisitionOutlookMove[]` |
| `FocusedAcquisitionCheckRequest` | `canonical_sha256: string`; `analysis: ActionSearchRequest` |
| `FocusedAcquisitionSubmissionRequest` | `canonical_sha256: string`; `analysis: ActionSearchRequest`; `request_sha256: string`; `build: BuildProvenance` |
| `FocusedAcquisitionOption` | `dropped_player_id: integer or null`; `destination_slot_id: integer{>=0} or null`; `disposition: "authorized_immediate" / "conditional_waiver" / "unresolved" / "prohibited" / "structurally_infeasible"`; `reason?: string or null=null`; `assumptions?: string[]=[]` |
| `FocusedAcquisitionCheck` | `snapshot: SnapshotSelector`; `canonical_sha256: string`; `requesting_team_id: integer{>0}`; `acquired_player_id: integer`; `request_sha256: string`; `build: BuildProvenance`; `options: FocusedAcquisitionOption[]` |
| `CandidateSummary` | `candidate_id: string`; `completed_state_sha256: string`; `ordering: "standalone_trade" / "standalone_chain" / "standalone_acquisition" / "trade_then_acquisition" / "acquisition_then_trade" / "chain_then_acquisition" / "multiple_acquisitions"`; `transaction_authorization: "transaction_authorized" / "structural_hypothetical"`; `acquisition_condition: "not_applicable" / "immediate_free_agent" / "conditional_waiver"`; `evaluated_paths: integer`; `requester_championship_difference_probability_points: number or null`; `statistically_competitive: boolean`; `precision_reached: boolean`; `caveats: string[]` |
| `SearchCoverageResult` | `generated_candidates: integer`; `retained_candidates: integer`; `unique_completed_states: integer`; `returned_candidates: integer`; `response_truncated: boolean`; `candidate_coverage_complete: boolean`; `evaluation_coverage_complete: boolean`; `statistical_precision_complete: boolean`; `ranking_resolved: boolean` |
| `ActionSearchResult` | `api_schema_version?: "1.0"="1.0"`; `provenance: AnalysisProvenance`; `search_run_sha256: string`; `candidate_configuration_sha256: string`; `stop_reason: string`; `coverage: SearchCoverageResult`; `candidates: CandidateSummary[]`; `wall_clock_overrun_seconds: number` |
| `ErrorDetail` | `code: string`; `message: string`; `category: "invalid_request" / "not_found" / "unsupported_configuration" / "invalid_scenario" / "resource_exhausted" / "engine_invariant" / "internal_error"`; `context?: object<string,string or integer or number or boolean or null>={}` |
| `ErrorResponse` | `api_schema_version?: "1.0"="1.0"`; `error: ErrorDetail` |
| `HealthResponse` | `api_schema_version?: "1.0"="1.0"`; `service?: "fantasy-football-application"="fantasy-football-application"`; `package_version: string`; `build_revision: string or null`; `revision_status: "explicit" / "unknown"`; `execution_mode?: "local_background_m6_2"="local_background_m6_2"`; `local_only?: true=true`; `process_id: integer{>0}`; `launcher_run_id?: string or null=null` |
| `LeagueRefreshProfile` | `profile_id?: "configured_local_league"="configured_local_league"`; `league_id: integer{>0}`; `season: integer{>=2000}`; `credential_mode: "public" / "private_credentials_configured"`; `manual_rule_configuration_available: boolean`; `automatic_refresh_enabled?: boolean=false`; `last_successful_check_at_utc?: string(date-time) or null=null` |
| `SnapshotRefreshRequest` | `api_schema_version?: "1.0"="1.0"`; `profile_id?: "configured_local_league"="configured_local_league"`; `league_id: integer{>0}`; `season: integer{>=2000}`; `first_simulation_week?: integer{>=1,<=25} or null=null`; `startup_refresh?: boolean=false` |
| `SnapshotRefreshSubmission` | `api_schema_version?: "1.0"="1.0"`; `refresh_id: string`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `created_at_utc: string(date-time)` |
| `SnapshotRefreshRecord` | `api_schema_version?: "1.0"="1.0"`; `refresh_id: string`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `stage: "queued" / "retrieving_and_validating" / "publishing" / "verifying" / "completed" / "cancelled" / "failed" / "interrupted"`; `league_id: integer`; `season: integer`; `first_simulation_week: integer or null`; `created_at_utc: string(date-time)`; `started_at_utc?: string(date-time) or null=null`; `finished_at_utc?: string(date-time) or null=null`; `snapshot_id?: string or null=null`; `publication_committed?: boolean=false`; `error_code?: string or null=null`; `error_message?: string or null=null` |
| `SnapshotRefreshResult` | `api_schema_version?: "1.0"="1.0"`; `refresh: SnapshotRefreshRecord`; `snapshot: SnapshotSummary`; `validation_findings: string[]`; `unresolved_capabilities: string[]` |
| `BackgroundRunSubmission` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `run_type: "baseline" / "manual_scenario" / "action_search" / "weekly_matchup_evidence"`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `created_at_utc: string(date-time)` |
| `BaselineAdmission` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `run_type: "baseline" / "manual_scenario" / "action_search" / "weekly_matchup_evidence"`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `created_at_utc: string(date-time)`; `reused: boolean` |
| `RetainedFocusedMove` | `acquired_player_id: integer`; `dropped_player_id: integer or null` |
| `RetainedActionSearchContext` | `requesting_team_id: integer`; `includes_acquisitions: boolean`; `focused_move?: RetainedFocusedMove or null=null` |
| `BackgroundRunRecord` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `run_type: "baseline" / "manual_scenario" / "action_search" / "weekly_matchup_evidence"`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `request_sha256: string`; `snapshot_id: string`; `build: BuildProvenance`; `created_at_utc: string(date-time)`; `started_at_utc: string(date-time) or null`; `finished_at_utc: string(date-time) or null`; `expires_at_utc: string(date-time)`; `stop_reason: string or null`; `error_code: string or null`; `error_message: string or null`; `result_available: boolean`; `plan_requesting_team_id?: integer or null=null`; `mixed_plan?: true or null=null`; `action_search_context?: RetainedActionSearchContext or null=null` |
| `BackgroundProgress` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `status: "queued" / "running" / "cancel_requested" / "completed" / "cancelled" / "failed" / "interrupted"`; `stage: string`; `candidates_explored?: integer=0`; `candidates_retained?: integer=0`; `unique_completed_states?: integer=0`; `state_evaluations_completed?: integer=0`; `simulation_paths_completed?: integer=0`; `candidate_coverage_complete?: boolean=false`; `evaluation_coverage_complete?: boolean=false`; `statistical_precision_complete?: boolean=false`; `ranking_resolved?: boolean=false`; `elapsed_seconds?: number=0.0`; `stop_reason?: string or null=null` |
| `BackgroundResultSummary` | `api_schema_version?: "1.0"="1.0"`; `run: BackgroundRunRecord`; `result: JsonValue`; `proposed_scenario?: ManualScenarioInput or null=null` |
| `CandidateQueryPage` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `offset: integer`; `limit: integer`; `total: integer`; `sort_key: "candidate_id" / "evaluated_paths" / "requester_improvement"`; `sort_direction: "asc" / "desc"`; `candidates: CandidateSummary[]` |
| `CandidateActionDetail` | `action_index: integer`; `action_type: string`; `team_id: integer`; `counterparty_team_id: integer or null`; `outgoing_player_ids: integer[]`; `incoming_player_ids: integer[]`; `acquired_player_id: integer or null`; `dropped_player_id: integer or null`; `source_candidate_id: string`; `conditional: boolean` |
| `CandidateDetail` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `candidate: CandidateSummary`; `actions: CandidateActionDetail[]`; `required_assumptions: string[]`; `structural_intermediate_only: boolean`; `destination_slot_id?: integer{>=0} or null=null` |
| `CompletedStateDetail` | `api_schema_version?: "1.0"="1.0"`; `run_id: string`; `completed_state_sha256: string`; `candidate_ids: string[]`; `evaluated_paths: integer`; `requester_championship_difference_probability_points: number or null`; `all_team_impacts?: TeamScenarioResult[]=[]` |

`BackgroundRunRecord.action_search_context` is optional and nullable. For a completed action search, its `requesting_team_id` and `includes_acquisitions` reflect the stored validated request when its digest and snapshot match the run. Older or unverifiable request metadata leaves the field null. This context describes requested scope, separate from evaluated coverage in the retained result.

### Numerical units and identity scopes

The sequential remaining-horizon transaction policy includes the configuration identity field `incomplete_valuation_policy=stop_before_unresolved_selection_v1`. A checkpoint using the former selection behavior is incompatible with the corrected policy. The separate automatic-roster policy retains its existing identity. A strict background path that stops on unresolved transaction value records `transaction_valuation_unresolved` without publishing results. Tolerant numerical paths preserve the week/team capability reason and incomplete path count.

Absolute probabilities/interval bounds are fractions in [0,1]; unavailable estimates/intervals remain null rather than fabricated zero. Paired fields named `*_probability_points`, including `target_paired_half_width_probability_points`, retain **fraction pass-through without service-side scaling**. For example, stored/returned 0.02 means a +2 probability-point delta mathematically; the adapter does not return 2.0. The service does not perform the conversion to whole probability points. Baseline target_half_width_probability is an absolute fraction. [INTERFACE](INTERFACE.md) owns existing display behavior; [Interface and Action UX](TECHNICAL_REFERENCE.md#existing-exports-and-deferred-parity-requirements) retains a separately approved naming/scaling/presentation migration. Field renaming, rescaling or a second frontend estimator requires separate approval.

| Identity | Existing binding / limitation |
|---|---|
| Snapshot | Exact UUID, canonical_sha256, league/season match and original collection context; readable old schemas do not confer live permissions |
| AnalysisProvenance | snapshot/canonical checksum, model_id/ordered parameters, seed/first index/requested paths, simulation_config_sha256, engine_run_identity_sha256, effective_request_sha256 and application identity |
| RunIdentity (`application-run-identity-v1`) | analytical_equivalence_sha256 is the analytical identity; application_execution_sha256 additionally binds complete request, execution nonce and build; presentation_query_sha256 binds the **unfiltered** application result view, not every later page filter |
| BuildProvenance | Installed package version and injected/environment revision or explicit unknown; no Git lookup or authentication of declared source bytes. Mandatory fuller provenance remains Release Acceptance |
| Search path/state/evaluation | Separate scopes detailed in T7; same ownership alone is not equivalence, and query view is not numerical identity |

Empirical models and arbitrary partial companions remain engine-only. The application constructs source-bound current-week companions from immutable captured sources for partial snapshots, or when `use_observed_current_week_lineup=true`. Clients cannot supply or override fixed points, lock authority or cutoff evidence. The false default is omitted from serialization, preserving old request identity. Conditional in-game distributions and current-week action permissions are not public DTO options. The source-bound subset is governed by [partial-week methodology](METHODOLOGY.md#current-week-and-partial-week-treatment). There is no HTTP export/download, automatic run resume, WebSocket stream, arbitrary SQL, historical request/draft rehydration or real ESPN transaction endpoint. A completed result query returns retained results, not a resimulation.

### Errors and version evolution

Typed public errors are API 1.0 `ErrorResponse{error: ErrorDetail{code,category,message,context}}`. Validation locations may be returned without supplied values. Categories are invalid_request, not_found, unsupported_configuration, invalid_scenario, resource_exhausted, engine_invariant and internal_error. Recognized service/domain errors are distinct from unexpected bugs. Credentials, private paths/payloads and tracebacks stay out of public errors.

| HTTP | Current semantics |
|---|---|
| 422 | invalid_request_schema; non-not_found service errors (including resource_exhausted), recognized engine_request_rejected and generic snapshot_store_unavailable; no implied 429 resource-limit contract |
| 404 | not_found service errors, including explicit missing/expired run, snapshot or refresh; unknown routes/static files use framework 404, not the typed-domain envelope guarantee |
| 403 | untrusted_browser_origin on rejected state-changing browser Origin; TrustedHost has its separate framework rejection |
| 500 | snapshot_integrity_failure and unexpected internal_engine_failure/internal_failure; failures are not converted into successful partial analytics |

Within `/api/v1`, names/types/units/null semantics and meaning remain compatible. Safe additive response fields with defaults are allowed. Removing/renaming fields, incompatible meaning/type/unit/null/enum changes or making an optional request field required needs a new API version. Unknown body fields and unsupported api_schema_version fail. Correcting a bug still needs regression evidence and release notes. API 1.0 is independent of canonical reads 2/3/4, companion artifact 1 and storage schemas. The [lifecycle](#persistence-run-lifecycle-and-recovery) and [application integration](#application-and-frontend-securityintegration-contracts) sections own runtime behavior; this section owns error/version compatibility.

## Numerical execution, workers and checkpoints

This chapter specifies execution interfaces, not another estimator or season engine. [Monte Carlo simulation and estimators](METHODOLOGY.md#monte-carlo-simulation-and-estimators)/[Statistical inference, precision and uncertainty](METHODOLOGY.md#statistical-inference-precision-and-uncertainty) own mathematical definitions/interpretation; [Configuration, run and evaluation scopes](#configuration-run-and-evaluation-scopes) owns identity scopes; [Deterministic and partial integration interfaces](#deterministic-and-partial-integration-interfaces) owns deterministic/partial permission; [Numerical correctness and reproducibility](VALIDATION.md#numerical-correctness-and-reproducibility) owns assurance. Numerical checkpoint ownership stays with [Ownership and lifetime](#ownership-and-lifetime), distinct from application history and exports.

### Paths, batches and shared execution

`MonteCarloConfig` describes a contiguous range `[first_path_index, first_path_index + path_count)`, integer seed and explicit season/transaction/completeness policies. Counts are positive, first index nonnegative and Boolean is not an integer substitute. Snapshot/model/configuration inputs are caller-supplied typed contracts; nothing in these entry points retrieves ESPN. See [monte_carlo.py](../src/fantasy_football/monte_carlo.py) for signatures/result dataclasses and T3 for exact input normalization and model parameter bytes.

| Interface | Execution / result boundary |
|---|---|
| `run_monte_carlo_path(..., path_index, retain_result=False)` | Require an in-range path; enter the canonical validation scope, validate optional partial permission, generate one path-indexed scenario, and call the shared deterministic season coordinator. Return `(MonteCarloPathSummary, optional DeterministicSeasonResult)`. ValueError at the path boundary becomes MonteCarloError with path context; incomplete capability is rejected when require_complete=True. |
| `run_monte_carlo_batch()` | Execute configured indices sequentially; retain compact path summaries and aggregate through the same implementation. It does not retain every detailed season or independently resample a baseline. |
| `aggregate_monte_carlo_paths()` | Sort supplied summaries by path_index, require unique exact range coverage, validate each path/team/placement/qualification invariant and derive aggregates. It consumes summaries, not an authenticated proof of generated outcomes. |
| `combine_monte_carlo_batches()` | Require matching configuration/run and snapshot/model/ordered parameters/seed; reject overlaps, duplicates or gaps, then use the same aggregate logic. Partitions may arrive in any order. Source labels or equal aggregate counts cannot replace exact path evidence. |

The worker initializer stores the immutable snapshot/config/model for reuse; each path still enters existing validation scopes and reconstructs independent evolving ownership, counters, standings and brackets. Existing per-season workspaces do not create a global or worker-wide permission bypass. Built-in immutable models follow this contract; process serialization does not freeze or authenticate an arbitrary custom model. Snapshot-bound workspaces reuse prepared immutable inputs; every path retains independent evolving state and the same random stream.

For supported partial input, validate completed-fixed/unstarted states and explicit NFL byes before requesting draws, generate the unchanged full canonical universe once, map only unstarted current non-bye starters to explicit partial values, and remove all current-week ordinary scores. Retain the original complete scenario label/digest for matched-path audit. No second current-week draw or conditional remainder sampler exists; [T4 routing](#first-week-routing-and-compatibility) and [partial-week methodology](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence) retain the exact evidence/lineup/equivalence conditions.

### Process workers and resource policies

[monte_carlo_parallel.py](../src/fantasy_football/monte_carlo_parallel.py) provides `run_monte_carlo_batch_parallel()` and reusable context-managed `ParallelMonteCarloExecutor`. `ParallelExecutionConfiguration` requires positive non-Boolean worker_count and paths_per_task, a host-supported multiprocessing start_method (default `spawn`), and positive max_in_flight_tasks or None. Inputs must satisfy the model boundary and pickle serialization check before pool use. This is trusted local process transport, not an untrusted deserialization interface.

At pool entry, partition the initialized range into contiguous path-ID tuples and cap workers at task count. One effective worker follows the sequential reference without launching a process pool. Otherwise the process initializer receives snapshot/config/model once; tasks carry only path-index tuples and return compact summaries. A reused executor requires equal simulation configuration **and seed-bearing run identity**, with each batch a subset of its initialized range. Different seeds fail even when configuration fingerprints match. Enter/exit establishes pool lifetime; calling run_batch outside the context or reentering an active executor rejects.

`max_in_flight_tasks` bounds pending submitted futures when set. **None permits submission of every task in that finite batch**; worker_count limits concurrent workers, not a constant-sized queue. As futures complete, submit further chunks up to the bound. Collect asynchronous results and reconcile in path order through the shared aggregator. Diagnostics report requested/effective workers, tasks/paths, settings and measured elapsed time; they are not mathematical identity or proof of concurrent OS process activity. Worker exceptions propagate via future.result(); there is no silent sequential retry. Pool exit waits for workers; on an exception it also cancels pending futures, not forcibly terminating active paths.

Worker/task/completion order changes preserve fixed-path mathematical results under identical validated inputs. Startup, serialization, timings, pool lifetime, memory and cancellation latency can differ. Compact per-path/team records, chunk lists and worker input copies remain resident: this is neither distributed execution nor constant-memory streaming. [T7 resource integration](#preflight-bounded-execution-and-trusted-indexing) retains search limits: maximum_in_flight_states maps to this task bound, not concurrent candidate-state evaluation; path budget is per state, and safe-boundary deadlines may overrun. A numerical execution profile has no native wall-clock-budget field. [T5 admission](#application-admission-and-resource-policies) separately caps application requests and nested workers; those transport policies do not change engine fingerprints or direct numerical interfaces.

### Experimental ranking execution and path accounting

The internal [Monte Carlo bridge](../src/fantasy_football/group_sequential_monte_carlo.py) freezes a requester, canonical snapshot, unchanged initial roster, verified completed-state IDs, and common simulation configuration. It binds each state to the existing seed-bearing Monte Carlo run identity, then binds the requester, statistical policy, starting index, look grid and confidence split to the reference family. Both experimental splits are explicit options. The bridge supports complete full-week initial-state simulation and rejects partial-week evidence, effective-dated trades and custom baseline overrides at this boundary.

A caller extends a single state to a requested contiguous exposure. Existing Monte Carlo path execution supplies complete final placements and matched scenario draw digests. Endpoints are checked against the existing path reconciliation rules. The read-only batch converter checks run and configuration identity, snapshot and model metadata, exact ordering, and reconciliation. Converted batches receive no work credit and are not imported into a running experiment. Batch provenance assumes a trusted executor; matching hashes are not authentication of arbitrary supplied result payloads. Caller-supplied models must honor the existing deterministic identity contract.

The [search-local ledger](../src/fantasy_football/experimental_path_budget.py) reserves the entire requested extension before dispatch against both total and per-state caps. A path is charged at entry to deterministic season execution. A rejected or failed charged path stays charged. Pre-entry failures and cooperative cancellation release remaining unstarted reservations, recorded separately from started work. Valid paths before interruption remain available, and a retry starts at the first unfilled index with a new charge if season execution begins. The baseline is extended once as a decision state and reused for all lift comparisons. Raw completed exposure and the latest authorized statistical exposure are reported separately. The internal bridge is synchronous and checks cancellation between paths. Worker-safe dispatch, durable accounting, cross-run evidence import and scheduler integration require separate work.

### Experimental adaptive allocation

The coordinator, statistical reference, and path-accounting bridge remain opt-in internal research interfaces. Fixed-budget evaluation remains the reference and the existing progressive workflow remains available. Production adoption of adaptive allocation is deferred. [Research closeout](VALIDATION.md#adaptive-allocation-research-closeout)

The isolated [coordinator](../src/fantasy_football/experimental_adaptive_ranking.py) accepts a fresh frozen Monte Carlo bridge and explicit initial-admission, refinement-cadence, dispatch and optional runtime limits. Its allocation identity binds the statistical family, path caps, policy version and the canonicalized priority metadata. A separate seed derived from the declared exploration seed and frozen family orders random admissions without advancing simulation draws. The trace records proposed dispatches, the leader at selection, admission lanes and whether feasibility changed the selected state relative to the same lane with feasibility omitted. Missing feasibility stays distinct from an uncertain assessment. Trade, waiver, unilateral, mixed and unknown action kinds retain separate diversity classifications.

Dispatch is synchronous and passes each exposure through the bridge and its reservation ledger. Cooperation at path boundaries permits partial work and runtime overrun within an active path. Invalid path evidence terminates experimental allocation while leaving valid prefixes and charged work inspectable. The result includes evaluated and unevaluated IDs, raw and authorized exposure, work totals, unresolved contenders, intervals, provisional leader and the reference's winner if established. It distinguishes an unaffordable or unavailable next look from dispatch limits, cancellation and runtime limits. Ranking scope is the frozen discovered family. Generation completeness, durable resume, parallel dispatch, and deterministic stopping under wall-clock limits are outside this interface. Production fixed and progressive execution do not call it.

### Precision controls and stopping state

[monte_carlo_precision.py](../src/fantasy_football/monte_carlo_precision.py) defines `PrecisionConfiguration(confidence_level, target_half_width, minimum_paths, maximum_paths, evaluation_interval)`. Confidence and absolute probability-fraction half-width must be finite strictly between zero and one; path controls are positive non-Boolean integers with minimum <= maximum. `precision_configuration_fingerprint()` binds all five fields under `m3.4-precision-config-v1`. `analyze_monte_carlo_precision()` consumes an already reconciled batch; it does not rerun paths or substitute a completed-only denominator. Exact interval/metric-family definitions remain in [M7 absolute precision](METHODOLOGY.md#absolute-precision-and-stopping).

`run_monte_carlo_to_precision(..., parallel_execution=None)` requires simulation path_count == maximum_paths. `execute_monte_carlo_profile()` uses the same path/batch and analysis functions with durable/progress controls. Both run the minimum first, then evaluation_interval increments capped at maximum, reusing a pool when supplied. Analyze the entire contiguous accumulated prefix at each look; an early precision/capability stop need not reach later planned looks. This hand-checkable synthetic schedule illustrates counts versus IDs:

```json execution-look-example
{"first_path_index":7,"minimum_paths":2,"maximum_paths":5,"evaluation_interval":2,"prefix_counts":[2,4,5],"path_indices":[7,8,9,10,11]}
```

`PrecisionCheckpoint` records requested/completed/incomplete path counts, converged/monitored metrics, maximum half-width (nullable) and league-wide precision flag. `MonteCarloPrecisionResult` retains the batch, precision/configuration/run/analysis identities, per-team estimates/intervals, full supplied checkpoint history, limitations and stopping reason. Partial coverage never means all requested maximum paths ran. Any incomplete path suppresses unconditional probabilities/intervals; do not renormalize. Invalid paths throw rather than become replacements or successful invalid_paths counts. All monitored team metrics must meet target for precision_reached; capping or cancellation is not convergence. In the analysis-only interface, default maximum_paths_reached is a nonconvergence label even for a smaller caller-supplied batch, not independent proof that an executor consumed its ceiling.

`SimulationExecutionProfile(name, precision, parallel)` is explicit runtime policy. QUICK_PROFILE and DETAILED_PROFILE are editable convenience settings summarized below and defined in [monte_carlo_execution.py](../src/fantasy_football/monte_carlo_execution.py); custom is supported. They do not replace the governing 95% / 0.005 absolute-half-width target or outstanding Release Acceptance default/time-control/evidence duties. `execution_policy_fingerprint()` hashes `m3.6-execution-policy-v1`, profile name, precision digest and complete parallel configuration (or null). Thus changes in worker/task/start/in-flight policy can forbid resume while leaving mathematical identities unchanged.

At each profile look: reconcile the prefix, analyze with in_progress to create its PrecisionCheckpoint, save it if requested, choose a stop, then call progress_callback. Stop precedence is incomplete_capabilities, precision_reached, cooperative cancelled, maximum_paths_reached, otherwise in_progress. A true cancellation callback is checked only after a finished nonconverged range; it does not prevent the initial minimum or preempt a worker, and precision wins when already reached. `ProgressiveExecutionUpdate.is_final` means a stop decision, including cancelled/capped/incomplete, not necessarily adequate precision. SimulationExecutionResult distinguishes recovered_paths and newly_executed_paths.

Compatible sequential/process arrangements and fixed-range batch partitions preserve path summaries and precision analysis. A changed look schedule can change exposure/stopping/history/analysis identity; identical seed alone does not establish equal adaptive results. Standalone `wilson_score_bonferroni_familywise_v1` includes its planned metric/look allocation; this is not proof of exact finite-sample coverage or model calibration. Progressive search's displayed all-team paired intervals have the unresolved repeated-look/across-state issue in [Progressive Inference Coverage](VALIDATION.md#precision-claims-and-progressive-inference-coverage); candidate-selection contrasts do not certify those intervals. [Progressive selection, multiplicity and unresolved validity](METHODOLOGY.md#progressive-selection-multiplicity-and-unresolved-validity) and [VALIDATION](VALIDATION.md#numerical-correctness-and-reproducibility) retain interpretation and independent obligations, without changing calculations here.

The editable convenience profiles are not the governing 95% / 0.005 target and are not runtime guarantees:

| Profile | Confidence / half-width | Minimum / maximum paths | Look increment | Workers / paths per task |
|---|---|---|---|---|
| QUICK_PROFILE | 0.95 / 0.03 | 100 / 1000 | 100 | 2 / 25 |
| DETAILED_PROFILE | 0.95 / 0.01 | 1000 / 10000 | 500 | 4 / 50 |

### Checkpoint representation and atomic publication

[MonteCarloCheckpointStore](../src/fantasy_football/monte_carlo_execution.py) accepts a file strictly beneath an explicit approved_root (default outputs). It saves schema **1** with exactly this envelope:

```json numerical-checkpoint-envelope
["checkpoint","sha256"]
```

The `checkpoint` core binds snapshot/league/season, simulation/run and full public model identity, precision/execution-policy hashes, first index/maximum, completed_path_count, path summaries and precision_checkpoints. Exact nested fields remain in `_checkpoint_core()` and the immutable result types, not a duplicate schema inventory. Here **completed_path_count is the number of committed requested paths**, including capability-incomplete paths; it is not the count of complete seasons. Saved history is PrecisionCheckpoint data, not full season states, RNG state, raw source responses or serialized snapshot contents. Prior cancellation/final labels are not saved as an independent terminal-state field.

Both the core digest input and full envelope use `_encode()`: `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")`, no newline. `sha256` is SHA-256 of **core bytes**, not the envelope. Do not silently alter number representations, escaping, key/array ordering or default JSON options; valid numerical records are checked through their existing consumers. A recomputable checksum is integrity checking, not historical/external authentication or proof of model-generated draws.

Save writes a sibling `.<filename>.tmp`, flushes and fsyncs its file, then os.replace publishes the final file. The finally block removes a remaining temporary file. This prevents a normal interrupted write from publishing a partial replacement; it is not a directory-fsync/power-loss guarantee or a concurrent-writer protocol. Save happens before progress observation, so an observer exception can leave a recoverable committed prefix. The current active range may be lost after hard interruption; retained prefix must not be counted again. Cleanup/expiry ownership is solely [Ownership and lifetime](#ownership-and-lifetime), not a new archive policy here.

### Recovery validation and compatibility

`execute_monte_carlo_profile(..., checkpoint_store=..., resume=True)` requires a store, typed profile/callbacks, Boolean resume and simulation path_count matching profile maximum. `load()` first checks file/JSON/exact envelope/checksum, then schema/snapshot/league/season, configuration/run/model/ordered parameters, precision and execution policy, first index and maximum. Historical Normal checkpoints lacking the corrected public policy discriminator reject under [T3 compatibility](#compatibility-rejection-and-remaining-obligations); loading does not rewrite them.

Require a nonempty committed path set with consistent count and exact contiguous coverage beginning at first_path_index. Reconcile team/path invariants, then require complete saved look history for that prefix in the configured minimum/increment order. Recompute every saved PrecisionCheckpoint from its corresponding path prefix; matching arithmetic counts alone cannot conceal forged convergence/widths. Reject missing/duplicate/overlapping/gapped path IDs, malformed records, altered history and mismatched identities. An unfinished run with a valid committed prefix is **recoverable**, while a capability-incomplete prefix can be a valid terminal incomplete result. Neither is equivalent to truncated/corrupt recovery data.

Recovery validates saved summary consistency; it does not regenerate player draws or authenticate saved scenario digests against upstream bytes. Identified failures use ExecutionRecoveryError, with owning lower-level errors retained where not wrapped; there is no repair/relabel/fill-in fallback. Complete ordered parameter changes, different seed/range/precision/profile/worker settings or partial evidence invalidate incompatible reuse. Before any new work/writes, determine from the recovered prefix whether capability, precision or maximum already stops the run; a compatible already-final checkpoint returns zero newly executed paths. Otherwise resume at first_path_index + recovered_paths, retaining history, and use the same coordinator to publish new ranges.

Engine resume is distinct from HTTP restart classification, launcher recovery and C13 retained history. There is no automatic HTTP resume, successful-checkpoint deletion, abandoned expiry or global completed-scenario cache. [T8 recovery](#restart-leases-and-bounded-shutdown) owns application/process behavior; [Release Acceptance](VALIDATION.md#release-acceptance-remains-pending) retains exact output/provenance/default/cleanup/release gates, and [Search Scratch Cleanup](#ownership-and-lifetime) covers the separate temporary-index lifecycle. No closure, release or new concurrency behavior is implied.

### Execution evidence

[Focused T6 checks](../tests/test_numerical_execution_documentation.py) connect the documented schedule/envelope to real execution, test shuffled paths and partition equivalence, separate configuration/run/execution identities, and exercise incompatible or checksum-valid corrupt recovery without rewriting stored bytes. Existing [batch](../tests/test_monte_carlo.py), [worker](../tests/test_monte_carlo_parallel.py), [precision](../tests/test_monte_carlo_precision.py), [recovery](../tests/test_monte_carlo_execution.py), [partial](../tests/test_partial_monte_carlo.py) and [historical numerical identity](../tests/test_missing_projection_zero.py) tests retain independent references/goldens. These are **Verified by tests**, not actual-browser/process-recovery, scientific calibration or release acceptance.

## Research-only Parquet reader

research-decoder.lock pins the CPython 3.12 Windows x64 wheel outside the
application runtime. checked_rows verifies receipt where applicable and hashes
the same bounded bytes it passes to PyArrow 27.0.0. Require unambiguous
projected fields, at most 32 MiB and 100,000 rows per file, and exact nonzero
footer count before returning rows. Single-threaded batches contain up to 1,024
rows. audit_participation returns game, play and side appearance counts.
reviewed_game restricts 2020-22 raw rows by independently supplied keys before
prepare_game. These functions confer no access grant.

### Development possession preparation

nfl_drive_history.prepare_game consumes independently verified settled 2020-22 regular-season pass, run and field-goal rows with exact eligible play IDs. Group fixed_drive by possession team and count each drive duration once. Rates use dropbacks for sacks, attempts for completions, interceptions and passing TDs, runs for fumbles and rushing TDs, drives for field goals. Empty denominators fail. Opposing offense supplies defense allowed. compare crosses four-game history and context ridge with both v1 samplers. Fixture evidence only. No promotion or empirical authorization.

## Search interfaces, indexing and query/export contracts

[Manual scenarios and action-search methodology](METHODOLOGY.md#manual-scenarios-and-action-search-methodology) and [Decision evaluation, ranking and limitations](METHODOLOGY.md#decision-evaluation-ranking-and-limitations) define hypothetical meaning, chronology, estimands and ranking. Here the interface maps that experiment to existing [unified_actions.py](../src/fantasy_football/unified_actions.py), [trade_evaluation.py](../src/fantasy_football/trade_evaluation.py), [trade_search.py](../src/fantasy_football/trade_search.py) and [search_orchestration.py](../src/fantasy_football/search_orchestration.py). [action-search methodology](METHODOLOGY.md#manual-scenarios-and-action-search-methodology) retains its current binding contract; this is no action-grammar expansion.

### Configuration, leaves and identities

`UnifiedActionSearchConfiguration` supplies requester, declared finite team/player universe, families/orderings, shapes, chain/action lengths, drop/status filters, waiver boundary and protection. The public UnifiedCandidateConfiguration registry above preserves its supported subset. Engine-only options include screening and maximum_completed_paths; lower-level trade/chain interfaces also have incoming/outgoing filters not present on the unified HTTP DTO. No free-form nested configuration passes through the request boundary.

Families are trade, trade_chain and acquisition. Orderings are standalone_trade, standalone_chain, standalone_acquisition, trade_then_acquisition, acquisition_then_trade, chain_then_acquisition and multiple_acquisitions. Configuration must make the requested ordering feasible from the selected families. Omitted `None` drop/status or lower-level incoming/outgoing filters permit the declared eligible universe; explicit empty filters permit none. Empty universe lists are not an unrestricted wildcard. An acquisition leaf is `(acquired player, drop or None, ordinary destination slot)`; legal destination alternatives remain distinct. Trade shapes/partners/players and ordered chain actions remain explicit candidate identity material. Dependency is on a player received in the **immediately preceding** trade; partners cannot repeat consecutively, and no immediate step is scheduled into a future scoring week. [Current grammar](METHODOLOGY.md#finite-action-grammar-and-chronology) owns exact generation/completion rules.

| Identity / interface | Binding and retrieval consequence |
|---|---|
| Candidate path | Snapshot/baseline, normalized unified configuration, ordering and ordered source actions; standalone trade identity is discovery-filter independent, while acquisition identity includes normalized search and full destination leaf |
| `completed_state_fingerprint()` | `m5.3-completed-simulation-state-v1`: normalized snapshot and full evolving state, excluding path labels/descriptions; ownership/slots, availability/holds, current/initial priorities, week/cycle, counters, IR evidence, assumptions and acquisition ledger matter |
| `evaluation_fingerprint()` | `m5.3-shared-paired-evaluation-v1`: snapshot and baseline/completed-state pair plus public model/ordered parameters, seed/path range, simulation policies and precision/settings; worker count is not mathematical identity |
| Candidate-state registry | `build_candidate_state_registry()` / `validate_candidate_state_registry()` verify payload hashes, snapshot/schema, baseline and screening provenance; many path IDs can share one exact state evaluation without erasing lineage |

The trade-screening configuration digest includes valuation policy
`m2.3c-unified-vr-exact-order-v2`. Enabled unified screening binds the same
policy in its search configuration and derived action path identities. Older
retained results keep their original identities and float diagnostics.
| Orchestration run_sha256 | `m5.8-search-orchestration-v1` binds snapshot/baseline, candidate-search identity, evaluation mode, supplied sampling, numerical run identity and ordered candidate IDs; **not every resource/export setting, exposure, timing or export byte** |

Same final player ownership is insufficient; do not round values to manufacture equivalent states. Reuse is within the validated execution, not a global/cross-refresh cache. Fixed/progressive paths use matched baseline draws and existing all-team evaluation. Configured screening/caps can remove candidate coverage; state coverage, precision and ranking remain independent. Progressive Inference Coverage's repeated precision limitation persists; no new convergence claim follows from shared evaluation identity.

### Preflight, bounded execution and trusted indexing

Opportunity Explorer evaluates completed actions as hypothetical initial roster
states. A request that resolves to partial-week execution cannot use those
states. The coordinator checks the season engine's initial-roster capability
before preflight, candidate generation, or baseline paths. The application
returns `partial_week_action_search_unsupported` as an unsupported configuration,
distinct from a completed search with no candidates. Trade Lab can evaluate a
specific effective-dated trade through the separate source-validated trade
workflow. Opportunity Explorer searches with a supported full-week start keep
their configured timing.

`SearchOrchestrationConfiguration` combines candidate_search, evaluation_mode, sampling, resources, preflight and export. `SearchResourceConfiguration` has the public resource fields above plus engine-only index_directory. `maximum_completed_paths` must be unset under orchestration; use its candidate_limit instead. `evaluation_state_limit` overrides the sampling state budget. `simulation_path_budget` caps paths **per state**, not total search work. `maximum_in_flight_states` maps to max_in_flight_tasks; it does not run multiple candidate-state evaluations concurrently. Fixed versus progressive evaluation and worker/batch controls reuse existing coordinators rather than creating another probability engine.

Optional `SearchPreflightConfiguration(enabled=False,candidate_sample_size=10,monte_carlo_sample_paths=2)` measures a bounded prefix/one batch where possible. It is engine-only, not a public action-request field; results are not universal runtime estimates or child-memory measurements. One nominal deadline begins before preflight, but preflight finishes its bounded sample before later boundary checks. Expensive completion/V(R)/exact batches can overrun; report wall_clock_overrun_seconds, actual coverage and unmet targets. Stop requests currently use the wall-clock-limit label. There is no preemptive timeout or search-level durable resume. Editable quick/balanced/high_precision/exhaustive/full_bounded presets guarantee neither completeness nor precision.

`sequential_reference` materializes candidates; `bounded_overlap` uses producer→bounded queue→temporary SQLite with backpressure/index batches. Only generation/indexing overlaps; statistical evaluation waits for eligible-state discovery to preserve order-neutral initial exposure. No nested candidate-worker pool is created. Bounded queue/page sizes do not prove constant total memory: `state_ids()` materializes IDs and compact progressive comparisons remain resident.

Candidate enumeration scopes immutable snapshot validation and the canonical
content digest to the exact snapshot object. The sequential enumerator owns its
scope and the bounded producer owns a separate thread-local scope after
coordinator admission. The digest is computed lazily from the existing
canonical serializer. Mutable or noncanonical representations use ordinary
validation. Completed states and their transitions retain independent
validation, and all candidate IDs and ordering rules use their existing inputs.
Search orchestration also reuses the canonical snapshot digest across candidate
evaluation and refinement. Each execution context retains at most one digest,
computed by the ordinary validated serializer and SHA-256 on first use. A
separate enumeration or numerical worker does its own preparation. Digest
reuse requires the exact, deeply immutable snapshot instance and ends with
the search scope. Mutable representations and other instances follow the
ordinary hash path. Configuration, state, seed and path identity inputs still
follow their existing computation and validation.

Within production search orchestration, progressive evaluation validates the
exact deeply immutable snapshot once for the evaluation scope and reuses that
validation through refinement. Other snapshot instances and mutable
representations follow ordinary validation. Each evolving candidate state,
source permission and Monte Carlo path result still follows its own checks.
Standalone evaluators and separately started workers use their own validation
boundaries.

Fixed and progressive evaluations can reuse one immutable Normal preparation
for the exact canonical snapshot and exact built-in model instance within a
search. It contains the ordered player-week projection and dispersion inputs
and canonical key fragments. Each batch retains its own seed prefix and
latest scenario for digesting. Production fixed and progressive searches
running serial numerical batches can also reuse complete immutable Normal
scenarios for the exact snapshot and model objects, seed and path index. The
scope admits at most 32 configured paths and 100,000 total player-week rows.
Draws are generated lazily in the existing dispatch order. The scope stores
only immutable values and expires on completion or error. Each arm still
independently validates its inputs, computes its scenario digest, executes
its own season and contributes its own path evidence to the existing
estimator. Requests outside the reuse bounds, standalone calls, custom
models and process-worker execution follow the existing generation path.
Reuse adds no checkpoint or persisted scenario data.

Progressive evaluation extends each reconciled state prefix with its next
contiguous batch after checking numerical configuration, model, seed and path
identity. Complete-path counts and paired event counts accumulate from the new
observations, while floating-point season averages retain their existing
summation order. A look shares its exact baseline precision calculation and
reuses already combined candidate prefixes for ranking. An extended comparison
reuses its projection-only lineup explanations for the same verified states.
Shorter overlaps
reconstruct the exact prefix when needed, with up to four memo entries for
that ranking look. Reuse ends with the search. Confidence calculations,
allocation, stopping and the unresolved progressive inference obligation remain
under the existing methodology and validation contracts.

Fixed and progressive search evaluation lazily prepare one snapshot-bound
workspace for projection-only lineup explanations. Only explanation calls
re-enter that prepared validation scope. The deterministic
`prepare_projected_lineup_analysis()` interface reuses exact team/week results
after validating the complete modeled roster. Reuse requires the same team
roster slice and scoring week. Ambient Decimal settings have no effect.
The snapshot supplies projections,
eligibility and slot rules. Search bounds retained results to 2,048 entries and
discards them when evaluation ends. Transaction valuation and season draws
have separate inputs and execution. The deterministic interface could support
future projection-only analysis without requiring Monte Carlo.

`SearchResultIndex` stores trusted-process pickle candidate/state/result payloads; it is not public interchange, an independent forged-input validator or a safe untrusted import format. Use `result.iter_candidates()` in either mode: bounded result.candidates is intentionally empty. Index iteration pages by last candidate ID (`candidate_id > last`, ascending), distinct from HTTP offset pagination. Successfully returned result handles are caller-owned and require `close()` in finally; the index has context-manager methods, **the result handle does not**. Closure is idempotent and removes temporary DB/sidecars. Creation/bounded-generation failures close explicitly. Until result handoff, the coordinator owns the index and attempts close on evaluation/progress/export failure before re-raising the original exception; an OSError during close is attached as a note. **Search Scratch Cleanup** tracks independent acceptance of these failure and handoff regressions. Garbage collection is not deterministic cleanup acceptance. [C13](TECHNICAL_REFERENCE.md#ownership-and-lifetime) preserves separate scratch, bounded durable history, checkpoint, immutable snapshot and user-export ownership; exact T8/T9 runtime/storage/lifecycle details stay with their current owners.

### Retained HTTP query allowlist

Candidate/state/detail lookup is scoped by run_id and requires its completed retained result; candidate/state IDs cannot authorize access across runs. Candidate detail preserves ordered actions/assumptions; state detail groups candidate IDs for the exact completed_state_sha256 and stored all-team impacts. Querying never invokes Monte Carlo. The source is `BackgroundRunStore.query_candidates()` in [background.py](../src/fantasy_football/app/background.py).

| Parameter | Supported values / meaning |
|---|---|
| `sort_key` | `candidate_id`, `evaluated_paths`, `requester_improvement` |
| `direction` | `asc`, `desc`; candidate_id ascending breaks ties; unavailable improvement sorts last in both directions |
| `ordering` | `standalone_trade`, `standalone_chain`, `standalone_acquisition`, `trade_then_acquisition`, `acquisition_then_trade`, `chain_then_acquisition`, `multiple_acquisitions` |
| `authorization` | `transaction_authorized`, `structural_hypothetical` |
| `acquisition_status` | `not_applicable`, `immediate_free_agent`, `conditional_waiver`; these are result conditions, not the input free_agent/waivers/hold/unresolved filter |
| `evaluated` | boolean or omitted; true means evaluated_paths>0, false means evaluated_paths=0, not a precision/coverage test |
| `team_id` | positive involved-team ID, not a filter on that team's statistical benefit |
| `offset`, `limit` | offset >=0; limit 1–200, default 50; response total counts matching rows before pagination |

Recognized filter clauses combine with AND, then global sort, then LIMIT/OFFSET. A page is not the universe. Local page-only text filtering/sorting cannot be presented as a globally selected result. Unsupported recognized sort/filter values fail with invalid_candidate_sort/invalid_candidate_filter; invalid bounds use invalid_page. Extra undeclared HTTP query keys are ignored rather than new operators. There is one sort key, no arbitrary SQL or compound-statistic/range/multi-sort query grammar. Client [Opportunity Explorer](../frontend/src/OpportunityExplorer.tsx) and [API client](../frontend/src/lib/api.ts) consume this existing allowlist.

### Existing exports and deferred parity requirements

Engine-only `SearchExportConfiguration(output_directory=None,write_json=False,write_csv=False,filtered_candidate_ids=None)` writes `m5_8_search_results.json` / `m5_8_search_results.csv`. Enabled export requires an output directory; duplicate selected IDs reject and unknown IDs fail. None selects all current candidate-result rows; an explicit empty tuple selects none. A selected-ID subset **preserves existing result iteration order**, not the caller's requested-ID order. Reference iteration and indexed iteration remain distinct implementation paths whose byte parity is tested on equivalent fixtures. Filtering/export does not rerun analysis or alter run_sha256, and that ID is not an export checksum.

JSON schema_version=1 includes run_sha256, scope (all/filtered), coverage/precision/ranking flags, overrun, candidate rows and matching compact state_evaluations with matched_path_count and all-team championship/qualification/final-placement metrics. CSV columns are exactly SearchCandidateResult fields: candidate_id, ordering, completed_state_sha256, execution_status, acquisition_status, action_count, evaluated_paths, requester_championship_difference, statistically_competitive, precision_reached, execution_caveats. Caveats are joined by a literal vertical bar. CSV is a candidate summary, **not the JSON all-team/statistical/configuration payload**. Engine differences/intervals retain fraction units; no export scaling occurs. Full mode retains available state comparisons; filtered JSON keeps only evaluated states associated with selected candidates. Candidate and comparison scopes can differ when paths are unevaluated. Streaming candidate pages does not imply streaming/constant-memory statistical payloads or durable resumability.

The engine export is not an HTTP download endpoint or proof of a shared browser/export query pipeline. [Interface and Action UX](BACKLOG.md#interface-and-action-ux) tracks the following approved but unimplemented requirements; implementation needs separately scoped compatibility, privacy, query and frontend parity tests.

Retain one normalized scenario summary and related per-team outcomes keyed by run/scenario/team. Records must preserve transaction/scenario/member IDs and names, positions, sending/receiving sides, teams, shape/chronological chain steps; legality, screening/value diagnostics and evaluation status; actual paths, convergence/intervals; all-team baseline/scenario championship probabilities, paired deltas and other measured playoff/placement/roster/starting-point results. Preserve candidate-to-exact-state links and missing values rather than duplicating evaluations or inventing unsimulated outcomes.

The remaining query contract permits combined filters on teams, individual players, positional composition, sizes, probability/statistical ranges, uncertainty and quality/status, including both participants and cross-team conditions; multi-sort with ascending/descending direction and ranges where practical must act globally before pagination. Defaults may rank by the viewer's championship gain but cannot change or rerun underlying outcomes. Use an indexed local query layer, not loading all per-path payloads or arbitrary SQL. Generated/screened, preliminary simulated and converged candidates remain distinguishable; untested candidates cannot be ranked on invented Monte Carlo values. Current allowed filters/sorts are narrower; new operators/DTOs need separately approved compatibility, parity, query, privacy and frontend acceptance tests.

User-initiated export must support **all candidates receiving any Monte Carlo evaluation**, preliminary or refined, and the **current filtered subset**, preserving selected sort, applied filters and scope metadata. Include complete transaction/team/player/position identity, actual path counts, probabilities, league-wide deltas/intervals, target attainment, effective configuration/model and ESPN snapshot/as-of metadata. Use the same query layer for browser and any supported developer export without resimulation. Export is optional, creates files user-owned under C13, and never silently imports stale outcomes into a new search. Existing selected-ID/current JSON/CSV export does not establish every richer query/metadata requirement. [Ownership and lifetime](#ownership-and-lifetime) governs retention.

Any approved probability-unit naming/scaling/presentation change requires request-target, DTO/frontend and retained-result compatibility plus exact once-only conversion tests. The current fraction pass-through remains [the wire contract](#numerical-units-and-identity-scopes); no rescaling is authorized by these outstanding requirements.

### Transport and query evidence

[Service/transport tests](../tests/test_app_service.py), [retained queries](../tests/test_background_runs.py), [cross-layer tests](../tests/test_backend_validation.py), [search/export tests](../tests/test_search_orchestration.py), [unified grammar tests](../tests/test_unified_actions.py) and [focused contract map](../tests/test_transport_documentation.py) establish **Verified by tests** source/fixture consistency. They do not prove live ESPN, actual browser behavior, calibration or release readiness. Developer commands remain in [CONTRIBUTING](../CONTRIBUTING.md#change-based-verification-matrix); API/engine contracts, historical identities/artifacts, C13 and Release Acceptance release gates remain unchanged.

## Persistence, run lifecycle and recovery

### Ownership and lifetime

C13 separates ephemeral execution context from bounded, separately copied application history. Immutable source snapshots, execution scratch, retained runs, numerical checkpoints and user exports have independent owners and lifetimes. Retention never permits an unbounded stale archive, abandoned scratch accumulation, automatic index promotion or silent new-search/cross-refresh reuse.

The [immutable C13 authority record](https://github.com/tdkelley2001/fantasy_football/blob/14fd6dba46cfe5827c0b3da110bfefa4a683b647/docs/development/d8-authority-transfer-crosswalk.md#c13-proposed-disposition) establishes this boundary: `D8-MS-L0311-C12/C13/C14`, application-history successor `D8-MS-L0513-C01` / `D8-RM-L0145-C01` and the cited M7.2/M7.3/M7.5 clauses. Active-only engine context and bounded application copies are distinct permissions, not conflicting retention policies.

| Data class | Owner and intended lifetime | Boundary / remaining obligation |
|---|---|---|
| Immutable snapshots | [DATA publication/store](DATA.md#immutable-storage): exact canonical bytes plus captured source evidence, append-only retained publications | Refresh appends a new identity even for repeated content; application expiry/deletion never deletes or rewrites snapshots. T2 retains exact validation/serialization/publication protocol. |
| Execution scratch | [Engine lifecycle](TECHNICAL_REFERENCE.md#ownership-and-lifetime): current-run temporary index/sidecars and execution objects | Successfully returned results remain valid until consumed/transferred and explicitly closed; no abandoned scratch accumulation. The coordinator closes on pre-handoff failure; the service finally closes a returned result after copying/serialization. Search Scratch Cleanup remains In Review. T7 retains close/iteration contracts. |
| Application history | [Application lifecycle matrix](TECHNICAL_REFERENCE.md#ownership-and-lifetime): separately copied request/progress/result/candidate/state data within retention policy | Survives session/restart without resimulation under original provenance. Reads of expired runs return an unavailable error without deleting persisted rows. The existing terminal expiry/count purge and explicit terminal deletion cascade dependent rows, not snapshots/checkpoints/user exports. No silent new-search/cross-refresh reuse. |
| Numerical checkpoints | [Numerical recovery](TECHNICAL_REFERENCE.md#numerical-execution-workers-and-checkpoints): atomic, identity/prefix/history-validated engine recovery artifacts | Compatible engine resume is implemented; success cleanup and abandoned expiry remain Release Acceptance obligations. Temporary write-file removal is not those policies, nor permission for indefinite archives or arbitrary user-file deletion. |
| User exports | [T7 exports](#existing-exports-and-deferred-parity-requirements): explicit user-owned files with independent lifetime | Index closure, run deletion and expiry must not delete exports. No automatic reimport or silent reuse as a new analysis. |

### Retained run store and retention policy

`BackgroundRunStore` in [background.py](../src/fantasy_football/app/background.py) is separate from immutable source snapshots and numerical checkpoints. Production derives an adjacent `.runs.sqlite3` from the selected snapshot database path; injected test stores are distinct. Request JSON/SHA-256, source snapshot/build metadata, submission/start/finish/expiry times, lifecycle/progress, safe errors/stop reasons and typed result JSON persist in this store. Candidate summaries, ordered action/detail records, involved-team links and shared all-team state evaluations are copied records with run/state lineage, not a persisted engine index. Within-run state sharing avoids duplicating an evaluation per structural path; it authorizes no inherited evaluation in another run or refresh.

| Policy field | Default |
|---|---:|
| BackgroundRunPolicy.retention_seconds | 86400 |
| BackgroundRunPolicy.maximum_retained_runs | 100 |
| BackgroundRunPolicy.maximum_result_store_bytes | 1000000000 |

SQLite initialization uses WAL and synchronous=FULL; connections enable foreign keys and close explicitly even after exceptions. Each store operation's connection context commits or rolls back its transaction. Conditional terminal writes atomically bind status, progress, result and error/stop metadata; candidate/state transfers occur in separate bounded transactions. No whole-search transaction spans retrieval, simulation, filesystem inspection and all persistence. The service closes an already returned SearchOrchestrationResult in finally after serialization/transfer; that guard begins only after the engine coordinator returns. Earlier coordinator failure cleanup remains Search Scratch Cleanup, not a blanket success guarantee from service closure.

Logical accounting sums SQLite `length()` of serialized request/build/progress/result text, candidate summary/detail text and state-evaluation teams text across the store. Despite the policy's `_bytes` name, these TEXT lengths count characters, not a universal UTF-8 byte measurement; fixed row metadata, SQLite pages/indexes, WAL/SHM, native allocations and OS caches are outside that sum. Existing `_TERMINAL_METADATA_RESERVE_BYTES` is **4096** accounting units of headroom at submission and candidate/state writes, not a preallocated disk reservation. A checked write exceeding the logical limit rolls back; terminal writes check the post-update logical total without adding that reserve. This is not a physical SQLite/WAL/disk/RSS ceiling. The coordinator also checks DB/WAL/SHM file sizes after retaining a candidate and can reject an excessive footprint; an after-write inspection is not continuous enforcement or immediate reclamation. FileNotFoundError during footprint inspection is narrowly tolerated for disappearing SQLite files; other I/O errors are not silently masked.

Expiry is calculated from **submission time**, not completion, so a long run can have little retention time left after finishing. Terminal lookup at/after expiry deletes that run and reports run_expired. Coordinator-finalization purge removes expired/excess terminal work; count purge keeps the newest terminal records by finish time with stable run-ID ordering. Active runs are excluded, listing may precede cleanup, and there is **no continuous TTL sweeper** or immediate physical reclamation guarantee. Dedicated expiry/count-purge evidence remains Release Acceptance. Listing is newest-first, default 50/range 1–200, optionally filtered by status; it has no server-side snapshot filter or list offset. Browser snapshot-scoped filtering over returned records is not complete lifetime history. [Retained HTTP query allowlist](#retained-http-query-allowlist) separately owns candidate query pagination.

Analytical result retrieval requires completed status and stored result JSON; cancelled, failed, interrupted or otherwise unavailable results are not completed analyses. Missing and expired records remain distinct from result_not_available. Explicit terminal deletion returns 204 and cascades candidate/team/state records; active deletion rejects. It never deletes source snapshots, numerical checkpoints or user exports. Handled cancellation/failure discards candidate/state evaluations while retaining safe terminal metadata under policy. Reopening retained history queries the original result without Monte Carlo: it is not execution resume, current advice from an old snapshot or restoration of a historical editable request/draft. No automatic HTTP resume, cross-run completed-scenario cache, silent new-baseline reuse or automatic export reimport is implemented.

### Commit and cancellation boundaries

| Boundary | Implemented behavior / qualification |
|---|---|
| Snapshot publication | Retrieval and preparation precede atomic append-only publication; pre-commit failure rolls back that attempt. Post-commit verification failure retains/reports the committed snapshot ID and publication_committed flag; no rollback, overwrite or retry-delete fiction. See [T2 publication owner](DATA.md#immutable-storage). |
| Analysis admission/submission | Snapshot/type-specific policy validates first; persist request/expiry, register stop Event and submitted Future under lock, then attach completion callback. Submission failure removes transient state and conditionally marks queued work failed; a cancellation that already won is not overwritten. This guarantee is for analysis, **not refresh submission**. |
| Terminal analysis write | Conditional transaction stores result JSON, terminal progress/status/error/stop metadata together; failed logical-storage checks roll it back. Completed/failed transition from running; cancelled transitions from cancel_requested. If cancellation wins, stale completion cannot overwrite it; if completion already committed, cancel returns completed. |
| Candidate transfer | Candidate/shared evaluation copies use separate bounded transactions before temporary index closure. Failed/cancelled runs discard those rows rather than expose them as a successful result. Querying copied data never resimulates. |
| Refresh failure windows | Cancellation can win before publication; publishing/verifying is non-cancellable. Refresh has no analysis-style compensation around executor.submit; later inspection errors can preserve a committed flag while retaining misleading pre-publication wording. These are source-inspected open obligations, not new live incidents or corrected guarantees. |

Queued cancellation prevents worker entry. Running cancellation records intent and sets an Event; acknowledgment is not terminal completion. Action search checks accepted generation/batch boundaries. Baseline/manual calls can finish their active engine work before the result is discarded and cancellation commits. Threads are not forcibly killed; resource-capped work may complete with explicitly incomplete analytics, while an infrastructure/worker exception is failed. Progress reports actual stages/exposure/coverage/precision/ranking, not a fabricated universal percentage or ETA. [HTTP API, DTOs and evolution](#http-api-dtos-and-evolution) owns public statuses/errors; [Preflight, bounded execution and trusted indexing](#preflight-bounded-execution-and-trusted-indexing) owns search budget/overrun semantics.

### Restart, leases and bounded shutdown

Store initialization acquires a live-instance lease **before** classifying abandoned queued/running/cancel_requested rows as interrupted. Initialization failure releases its acquired lease. Completed results survive; terminal rows never reactivate. The lease uses instance identity and OS PID liveness: Windows read-only probing treats access-denied as alive, Unix uses signal-zero. It does not authenticate creation time; a reused live PID can conservatively block reopening. This availability limitation cannot authorize a second writer or deletion of a live lease. It is weaker evidence than launcher process authentication.

Shutdown requests cooperative cancellation and waits bounded intervals: refresh close defaults to one second and analysis close to two seconds. A false/pending close is logged; executor shutdown(wait=False) is **not thread termination**. A non-quiescent analytical worker retains the store lease until its last callback; temporary injected stores are removed only after quiescence. Done callbacks release transient futures/events across terminal outcomes, independently of durable retained history.

Synchronous upstream I/O or an active analytical call can keep Python alive after its listener closes. Launcher stop normally gives a 20-second grace; on timeout or an already lost listener, recovery may target only a reauthenticated launcher-owned tree, preserving completed databases and classifying unfinished durable work as interrupted on restart. The diagnostic preserve-on-timeout option deliberately leaves a pending authenticated process. [T9 process authentication](#launcher-and-process-authentication) states the trust checks; [user guide](USER_GUIDE.md#safe-shutdown-and-recovery) owns commands. A foreground development server is not launcher-owned.

Keep **engine checkpoint resume**, **HTTP job restart classification** and **launcher process recovery** distinct. None implies automatic refresh/analysis replay, automatic HTTP resume, success for interrupted work, or permission to stop a guessed PID. Runtime metadata is ownership evidence, not a file to delete to bypass a conflict.

### Configuration and path precedence

| Boundary | Source-backed precedence / interpretation |
|---|---|
| Launcher | Explicit parameters → process environment WAR_ROOM_* → defaults; launcher does not read `.env`. Relative paths resolve from the repository and its child runs there. WAR_ROOM_DATABASE controls the server's explicit database argument, not SNAPSHOT_DB_PATH. |
| Python settings / CLI | [load_settings()](../src/fantasy_football/config.py) reads its required settings file, then overlays process environment **including empty values**. SNAPSHOT_DB_PATH selects the settings/CLI snapshot store; it does not override explicit launcher/server arguments. Direct server defaults are its own arguments, not automatic `.env` database selection. |
| Browser refresh / manual rules | Server-side configured league/season and complete private credential pair or public access. FANTASY_FOOTBALL_RULE_CONFIG_PATH is resolved/validated by settings before profile advertisement and passed into audited translation. Browser cannot choose an arbitrary rule path. CLI explicit manual-rule configuration is a separate documented boundary. Availability is not proof the rule applied. |

Source is [launcher](../scripts/start-local.ps1), [server](../src/fantasy_football/app/server.py), [settings](../src/fantasy_football/config.py) and [refresh](../src/fantasy_football/app/refresh.py). Direct server `--database` defaults to the literal `outputs/fantasy_football.sqlite3`; relative Python paths resolve from the working directory. Server startup does not require loading ESPN settings, but profile/refresh configuration fails closed if unavailable. Operator defaults/paths and manual-rule selection details are explained in the [user guide](USER_GUIDE.md#choose-the-intended-local-database), with [user guide](USER_GUIDE.md#choose-the-intended-local-database) retaining current authority; contributor processes use [CONTRIBUTING](../CONTRIBUTING.md#backend-and-vite). No credentials or private configuration are reproduced here.

### Open lifecycle and acceptance obligations

**Search Scratch Cleanup** was accepted in [PR #158](https://github.com/tdkelley2001/fantasy_football/pull/158). Synthetic progress/evaluation/export fault injection verifies pre-handoff database/sidecar cleanup and original exception propagation while successful results remain caller-owned. Filesystem cleanup errors are reported on the original exception, not hidden by garbage collection. Garbage collection is not acceptance. C13 ownership is accepted; broader operational/release evidence remains separate.

[Release Acceptance](VALIDATION.md#release-acceptance-remains-pending) retains terminal-expiry/count-purge evidence, numerical success cleanup/abandoned expiry, complete provenance/output, representative storage/runtime/parent-and-child memory, cancellation/lease/reference cleanup and recovery evidence. Refresh submission compensation and truthful committed-publication failure inspection remain open under the [application limitations](TECHNICAL_REFERENCE.md#open-lifecycle-and-acceptance-obligations). The exact p95/admission/cleanup, P0/P1, manual-rule/configuration and independent signoff requirements remain in [BACKLOG release acceptance](BACKLOG.md#release-acceptance) and [Operational validation and release limitations](VALIDATION.md#operational-validation-and-release-limitations); this chapter neither replaces their criteria with generic links nor marks them passed. No new failure-window certification, continuous storage bound or release follows from documentation.

## Season projection in schema 4

canonical.lifecycle.complete_periods reads matchup_period_configuration with
regular_period_count and playoff_round_lengths from the same rule source.
Both added interpretations absent selects historical validation. Partial
metadata fails. This additive encoding keeps existing readers and immutable
document hashes for old records without a bulk migration. New publications
hash their own evidence. Never attach old retained results to a new identity.
The existing matchup_periods and championship/consolation round fields remain
derived execution views for consumers requiring horizon-only coverage. Validate
them against the complete evidence on read. Snapshot capabilities report gap
ID, source, reason and confirmed, confirmation_required or unsupported state.
A season_simulation blocker suppresses automatic baseline dispatch and rejects
continuation at engine entry. Independent reads keep their own prerequisites.

### Snapshot calendar and independent gates

Schema 4 summaries derive championship_structure and championship_round_count
from all verified championship periods and durations before execution slicing.
Legacy snapshots retain their saved rounds. Missing declarations establish no
additional rounds. The saved bracket uses those full weeks and the execution
view stays bounded. supported_simulation_week uses the safe weekly boundary.
Season-dependent submissions additionally require season_simulation support,
including automatic baseline and worker admission. Weekly projections retain
their own checks, including single-week coverage for matchup totals.
season_schedule becomes complete on the final configured week only with a
nonempty all-final NFL schedule covering all non-bye teams. This reports no
settlement or advancement. See DATA, Complete season evidence and execution periods.

## Application and frontend security/integration contracts

### Local request and static-file boundary

#### Opt-in private Serve ingress v1

The shipped default remains the local listener only. The Windows server
reads WAR_ROOM_SERVE_HOST and WAR_ROOM_SERVE_USERS from its launch
environment together. Require a single lowercase machine.tailnet.ts.net
name and comma-separated distinct lowercase email logins. Reject partial
configuration, unsupported platforms, unavailable service identity and
a collision with the reserved private port 18080. The server supplies
two exclusive IPv4 loopback sockets to one Uvicorn worker and one FastAPI
lifespan when enabled. Proxy-header interpretation is off. There is one
background coordinator and store pair. Access logs are off in shared mode.

[BrowserBoundary](../src/fantasy_football/app/private_access.py) classifies
by the actual receiving socket and client IP. The local port rejects proxy
headers and retains its original private launcher contract. For every shared
request, check the only matching established outbound TCP tuple in the
Windows owner table against the running Tailscale service PID before and
after enumeration. Windows Tailscale may supervise a direct daemon child;
accept it only with matching executable path and account, valid parentage,
creation order and live process identity. Missing or ambiguous ownership
denies access. Only the verified service or daemon may assert the single
allowed Tailscale-User-Login. Require the
configured Host and X-Forwarded-Host plus HTTPS X-Forwarded-Proto. Match
every supplied Origin exactly to https:// followed by the configured name.
Require Origin and application/json on POST. No cross-origin API or WebSocket.
Only after these checks strip proxy, auth, cookie and Origin headers and
pass a normalized local Host to the existing application. The first matched
route template and HTTP method must be explicitly listed. GET serves the
SPA, built assets, shared history, snapshots, managers and run evidence.
POST permits analysis and run submissions. Deny refresh, launcher health,
cancellation, deletion and unknown APIs. Shared responses prohibit caching
and framing. The frontend hostname check suppresses operator controls only.

This trusts Windows service ownership, the installed Serve proxy, its
header sanitization and the tailnet policy together. No untrusted processes
or other forwarding services are permitted on this host. A local operator
retains local access. Both website members may see every exposed league
and retained result and consume shared analysis capacity. Only enable for
a store approved for both people. No app sessions, tenant isolation or
per-manager permissions. See [operator steps](USER_GUIDE.md#private-https-website).

#### Local application contract

[server.py](../src/fantasy_football/app/server.py) binds 127.0.0.1, with no public-host option. [HTTP middleware](../src/fantasy_football/app/http.py) restricts Host to supported loopback names plus testserver for injected tests. For state-changing requests with an Origin, only http/https with localhost/127.0.0.1/::1 hostname is accepted; origin-less native clients are allowed. This is not remote user authentication, TLS, a sandbox or protection from another process on the trusted local machine. CORS is not the boundary. Public/multi-user hosting, port forwarding and untrusted shared-machine deployment remain unsupported.

Static serving requires a validated built index/assets tree. Asset paths resolve beneath the assets root and must name files; traversal/symlink escape is rejected. Unknown API paths, extension-bearing resources and dotfile navigation do not receive SPA success. The application does not expose arbitrary repository/source/private files. [HTTP API, DTOs and evolution](#http-api-dtos-and-evolution) retains the exact route/schema/query/error behavior; no broader strict-query or authentication guarantee is inferred from this confinement.

Public failures use safe typed context and validation locations without supplied values; unexpected engine/store failures remain errors, not successful partial results. Raw credentials, payloads, paths and tracebacks do not belong in public errors. Detailed analytical exceptions may remain in private local logs; refresh's ordinary logs are more restrictive, retaining stable code/type rather than raw upstream exception text. A redacted message cannot negate snapshot_id/publication_committed evidence. Secrets stay server-side; ignored configuration, rule files, both stores/sidecars, raw evidence, logs/runtime metadata, checkpoints/research and exports remain private. [USER_GUIDE privacy](USER_GUIDE.md#know-what-is-stored) owns handling instructions.

### Launcher and process authentication

[Launcher identity helpers](../scripts/local-runtime.ps1) authenticate recorded PID/creation time, interpreter/command identity and configured paths, with listener/health agreement while available. Launcher metadata **schema 2** carries the exact command-line SHA-256/interpreter binding; legacy metadata follows its supported weaker compatibility checks and cannot be presumed to contain that evidence. Startup records the actual reported server PID. Reused PID, changed executable/command, foreign listener or ambiguous ownership fails closed.

Stop revalidates ownership before writing the run-specific shutdown control. Authenticated listener-loss/timeout recovery revalidates root identity and descendant lineage; it does not require surviving HTTP health and cannot target arbitrary processes merely because they own a port. No guessed PID, manual metadata deletion, live-lease bypass or unverified tree termination is authorized. Bounded cooperative waits and retained leases are described in T8; recovery procedures remain in USER_GUIDE. [Disposable-process test definitions](../tests/test_local_installation.py) describe separately authorized real Windows evidence, not guarantees established by mocked liveness or numerical spawn-worker tests.

### Refresh freshness

The no-store refresh profile includes `last_successful_check_at_utc`. It is
the latest completed, verified publication time for the configured league and
season from the refresh coordinator's process-local records, or null if the
service has no such record. The timestamp comes from refresh completion
and is separate from immutable snapshot retrieval and retained-run times.

### Baseline admission for automated callers

The synchronous and background Monte Carlo baseline entry points reject a
request with `baseline_scoring_boundary_unavailable` (HTTP 422) when live
metadata is present, partial-week execution is optional, the request leaves
observed-lineup opt-in off, and the canonical evidence does not establish a
safe fully unplayed boundary. The background check runs before exact-match
lookup and run creation. Requests that need observed current-week evidence
still undergo the existing evidence checks. The deterministic projected
baseline has its own admission contract.

The ensure endpoint validates the snapshot and ordinary baseline policy.
Under the background coordinator's submission lock it checks for an exact
stored request match. An identical queued or running baseline is reused.
A completed match must be unexpired, have complete path coverage for its
executed prefix, and meet the original precision profile. The endpoint
validates result provenance against the snapshot, model, sampling inputs
and precision identity. A reused response references the existing run.
When none qualifies, the endpoint admits new work under the normal limits.
The existing explicit baseline submission route always requests a new run.
Page navigation never calls the ensure endpoint. The opt-in verified refresh
callback uses the same coordinator admission method directly.

### Automatic baseline after verified refresh

The local refresh coordinator offers a snapshot only after publication and
inspection have succeeded, and only when `WAR_ROOM_AUTO_BASELINE` is true
(default false). The process-local scheduler keeps one pending publication
for the configured profile. Newer publications replace it. It requests
cancellation of the previous scheduler-created run with reason
`superseded_snapshot`, waits for terminal status, then admits the newest
pending request. Reused runs are never scheduler-owned. A full analysis queue
delays admission and a newer offer may replace the pending request.

The initial request uses the existing projected-season policies and
provisional Normal inputs (base dispersion 4.0, scale 0.2, seed 20261030).
It checks precision first at 100 paths, then every 50, with a 1,000-path cap
and the 95% family confidence, 0.005 half-width target. The bound may result
in unmet precision. Automatic baseline work, including the serial fallback,
checks for cancellation between paths and before publishing a completed result.
For parallel execution the parent polls the cancellation request while waiting
for workers, signals the pool and stops dispatching. Children finish their
current paths before exiting. The coordinator waits for pool shutdown before
reporting terminal cancellation. A cancelled partial batch publishes no result.
Manual baselines retain their existing result-discard boundary and can remain
active during bounded shutdown. Pending application teardown retains the live
server process and run-store lease. Opt-in scheduling is process-local and offers no restart
replay, periodic polling, or cross-publication equivalence.

### Shared saved forecast

The snapshot-scoped read returns source snapshot metadata and one compatible
retained baseline. It prefers the active snapshot, then earlier publications
of the same league and season. Within a snapshot it orders by latest finish,
latest creation, then run ID. It skips expired and unavailable runs and
verifies retained request and result identities, canonical digest, model and
effective sampling inputs, and complete path coverage. Projection-aligned
simulation policies and the supported observed-week boundary determine
eligibility. A budget-limited run can be shown with its unmet precision
status. Missing compatible evidence yields JSON null.

The exact-run evidence route resolves the run's own source snapshot and uses
the existing retained-result viewer. Reading the card or opening the run
does not submit work or change the selected snapshot.

The no-store baseline status read scopes to one snapshot. It prefers running,
queued and stopping work in that order, then the most recently created retained
terminal record. Home polls every four seconds while visible and reloads the
saved forecast when it sees a new completed result. Readiness still requires
a compatible result from the shared forecast endpoint. A status record
does not establish analytical compatibility or precision.

### Frontend state, requests and replay

Snapshot detail can include the display-only `SavedChampionshipStructure` with the imported round-to-period calendar and supported fixed routing nodes. The service reuses the existing championship graph constructor when the imported rules explicitly disable reseeding and the authoritative championship calendar matches the supported bracket shape. An unsupported or incomplete calendar yields routing unavailable and no nodes. Routing sources identify seed positions or winner slots; this contract does not seed or advance teams, settle scores, bind saved pairings to a graph node, or run a projection. List entries can omit this detail.


The pregame weekly lineup response includes additive `saved_bench` and `player_context` lists after the existing evidence, permission and legal-lineup checks succeed. Bench rows use the same league-scored projection or verified nonparticipation zero as starter rows. They do not contribute to saved or optimal starting totals. Player context covers the saved roster, including reserve assignments, and joins canonical NFL team abbreviations and the unique schedule entry for the response scoring week for opponent, home/away and kickoff. Absent or ambiguous fields are null. A reserve projection is display-only and requires verified pregame evidence or verified nonparticipation. No reserve projection contributes to the optimizer or starting totals. There is no live lookup. Snapshot player summaries also expose the canonical NFL team abbreviation when available.

The relative [API client](../frontend/src/lib/api.ts) and [consumed types](../frontend/src/types/api.ts) adapt backend DTOs; TypeScript assertions are not runtime authentication. Canonical IDs and snapshot joins identify teams, players, ownership/slots and periods. Display names are not identity; matching numeric team IDs across leagues do not authorize state reuse. A structurally valid snapshot may lack an analytical capability.

| Boundary | Current contract / source and evidence |
|---|---|
| Snapshot/run observation | [App](../frontend/src/App.tsx) and [viewers](INTERFACE.md#identity-and-request-isolation) combine effect-owned AbortControllers, latest-request/revision tokens and response identity checks. Retained results validate schema, run/type, snapshot/checksum and applicable scenario/path/state identities. Late data/errors/loading cannot overwrite active context even if transport resolves after abort. Detail/page/state failures settle independently; retry replaces the relevant observation. The refresh viewer selects a publication only when the result matches the completed status recording the committed snapshot ID, league and season. A reused startup acknowledgement is followed by a status read to obtain that identity. |
| Workspace context | Trade Lab is keyed by snapshot UUID/checksum, Explorer details by snapshot/run; Simulation Center resets incompatible snapshot selectors/observation. Snapshot/run changes reset incompatible selections; team focus cannot bridge leagues. Navigating away or aborting observation does not cancel an accepted backend job; explicit run cancellation is separate, and ambiguous submission failures are not automatically retried. |
| Draft bookkeeping | [replayDraft()](../frontend/src/TradeLab.tsx) validates chronological ownership against canonical IDs, rejects duplicate/unknown/empty/same-team/discontinuous edits and emits at most one final change per player. It is not a frontend legality engine. Edit keeps stable ID/index, selects from prefix state, then validates the entire proposed sequence including later dependencies. Invalid save/removal/reorder leaves committed steps intact; Cancel discards temporary choices. Pins follow final hypothetical ownership and are not ESPN locks. |
| Intentional evaluation | Temporary selections/filters/editor state do not change committed revision or invalidate output; committed steps/pins/evaluation settings do invalidate it and abort local observation. Evaluate submits reviewed aggregate final ownership and pins, not an executable ordered chain. Backend owns legality/completion/paired evaluation. Scenario/run/engine identities stay distinct; retained manual results do not reconstruct a historical draft through an unavailable endpoint. |

Only war-room-theme and war-room-snapshot preference identifiers persist in localStorage; private drafts/rosters/results do not. Local drafts/comparisons/filters are not a durable scenario library and may be lost on navigation. Runtime metadata/source drawer keeps unknown build provenance unknown; an explicit build revision is not authenticated source bytes. [INTERFACE](INTERFACE.md#draft-and-edit-contract) owns the full editing/presentation contract; [USER_GUIDE](USER_GUIDE.md#run-a-baseline-and-evaluate-hypothetical-changes) owns user actions.

### Evidence, uncertainty and accessibility

The frontend formats supplied outputs; it does not independently recompute probabilities, paired intervals, ranking, distributions, legality or completion. Absolute fractions display as percentages; the frontend converts legacy paired fractions to signed percentage points once for presentation. Action-search targets entered in percentage points are divided by 100 before submission. Null estimates/intervals display unavailable, never fabricated zero. [T5 units](#numerical-units-and-identity-scopes) and [INTERFACE](INTERFACE.md#analytical-presentation-and-units) retain wire and stored-result compatibility.

Execution status, capability/path completeness, candidate coverage, state evaluation, precision and ranking resolution remain distinct. Sampling intervals are conditional on the model, not calibration/model-error bands. Capped or unresolved results cannot become exhaustive advice, complete-only denominators or confirmed best by display; a positive estimate does not prove significance, permission or claim/offer success. Actual standings/points remain source facts. Preserve the four evidence classes and explicit source/model limitations.

Use semantic headings/native controls, keyboard access, visible focus/skip navigation, labels/text alongside graphics, non-color-only status and explicit loading/error/empty states. Responsive local scrolling/stacking and reduced-motion/themes support the [presentation standard](INTERFACE.md#accessibility-and-responsive-behavior). Shell navigation/context drawers have tested focus entry/wrapping, inert background, Escape and trigger restoration. **Refresh dialog focus containment is not equivalently verified**; [Interface and Action UX](BACKLOG.md#interface-and-action-ux) retains that accessibility review. Component/axe tests supplement, not replace, actual-browser keyboard, screen-reader, contrast, responsive and usability evidence.

| Current component evidence | What the synthetic tests establish / limit |
|---|---|
| [App tests](../frontend/src/App.test.tsx) | Shell snapshot races, preferences, drawer focus and refresh observation/publication context; no universal modal/accessibility certification |
| [Overview tests](../frontend/src/LeagueOverview.test.tsx) | Retained baseline identity, supplied percentages/intervals/placements, null/incomplete/precision states and stale responses |
| [Explorer tests](../frontend/src/OpportunityExplorer.test.tsx) | Server query/pagination, unresolved ranking, path/state provenance, comparisons and isolation; no richer Interface and Action UX query/export claim |
| [Trade Lab tests](../frontend/src/TradeLab.test.tsx) | Replay/edit/revision/pin/settings invariants, intentional submissions, retained identity and supplied completion/lineup explanations |
| [Simulation Center tests](../frontend/src/SimulationCenter.test.tsx) | Workload/control units, preflight, observation/cancellation races, history/navigation; no actual-process shutdown proof |

### Integration evidence

[Application](../tests/test_app_service.py), [background lifecycle](../tests/test_background_runs.py), [backend integration](../tests/test_backend_validation.py), [refresh](../tests/test_snapshot_refresh.py), [immutable storage](../tests/test_snapshot_store.py), [installation/static tests](../tests/test_local_installation.py) and [focused integration map](../tests/test_application_documentation.py) establish their credential-free fixture/source cases. The windows_process tier, live ESPN, private-store, actual-browser and clean-machine verification need separate authorization. No synthetic pass proves field semantics, universal accessibility, authenticated real-process recovery, empirical calibration or independent release acceptance. [CONTRIBUTING](../CONTRIBUTING.md#change-based-verification-matrix) owns verification commands and tier selection.

### Source-bound current-week application input

`current_week.build_current_week_input` verifies captured payload hashes against the published snapshot, independent current-scoring-period roster slots and raw player-pool locks, completed actuals, configured full period membership, historical W/L/T/PF/PA prefix and multiweek carry. It uses `pointsByScoringPeriod[current]` and `rosterForCurrentScoringPeriod.appliedStatTotal`, not cumulative `totalPoints`, to corroborate starter actuals. Current score amounts must sum exactly using decimal rational values. Historical W/L/T and PF/PA must match the same settled prefix, using exact decimal totals or exact binary totals accumulated in source schedule order as verified on the Friday capture; no tolerance or JSON rewriting is used. The existing score composer still uses unchanged float `fsum`. Inconsistent copies, unsupported current fantasy byes, unresolved starter evidence and active games fail closed. Only a locked completed bench player with unavailable source-0 actual can use the dual scoring-roster zero described in the [data source contract](DATA.md#current-period-execution-reconciliation). The resulting player evidence references the initial league capture, and the scoring roster still reconciles independently to the unchanged starter sum.

A source-bound observed-week simulation represents a permitted bench overflow
with a team-scoped assumption in the evolving state. A roster-changing
transition retires the assumption and validates ordinary capacity for its
participants. The lineup optimizer may read exact observed assignments under
the scoped simulation permission without putting them in its strict-roster
cache. Compact transactions on an exempt team defer to the reference
transition before committing any mutation. See [modeled state
legality](METHODOLOGY.md#legal-state-and-explicit-model-conventions).

Standalone acquisition searches can reuse that team-scoped exception on a
verified fully unplayed snapshot. Admission independently verifies current roster
assignments and individual lineup permissions from immutable captures. Both
paired arms start from validated states tied to the same snapshot. An untouched
team can keep its original bench assignments. A changed team must finish within
ordinary capacity, and correction consumes the permission. Retained candidate
details disclose the source-verified initial exception. This boundary authorizes
standalone acquisitions and their ordinary drop path. Trade and combined searches
on overflow snapshots, partial-week initial edits, and unverified evidence still
fail closed. Official shared baseline admission is separately governed.

Projection-aligned baselines on pregame overflow snapshots derive the same
verified initial state from immutable roster and lock evidence. Direct execution,
queued submission and automatic ensure all verify the boundary. The request
has no initial-state override. The snapshot source digests and exact admitted
state bind the simulation configuration and engine run identity. Checkpoint
compatibility uses those existing identities. Shared forecast reads and
completed-run reuse verify the derived overflow configuration, run and
precision fingerprints. Home and the current-snapshot Playoff Race read the
same eligible retained result. A complete eligible run keeps its actual
precision status. Existing observed-lineup scoring policies and the strict
ordinary capacity of changed teams continue to apply.

Browser refresh preserves the ESPN current period without asserting an ordinary V1 safe boundary. Snapshot preservation and execution permission remain separate. The diagnostic/CLI strict explicit-week behavior is unchanged. Refresh failures distinguish configuration, authentication, transport, translation, canonical validation, storage and inspection using safe codes/messages without logging private exception text. Publication remains immutable. Before ESPN retrieval, refresh checks the existing configured database and schema. Missing or inaccessible stores return a storage diagnostic. Restore the configured file or restart with its correct path, then retry.

`WAR_ROOM_AUTO_REFRESH=true` explicitly enables startup retrieval; default false displays the newest cached snapshot for the configured league/season. Startup submissions require that persistent authorization and reuse process-local active/recent attempts for five minutes; manual retries remain explicit. This is not a durable cross-process scheduler. Saved historical snapshots remain available in league context. No private configured database is opened by credential-free verification.

### Projected opportunity preview

Opportunity Explorer's synchronous projected preview uses the existing
candidate generator and shared projected comparison. It admits two selected
teams, at most 400 one-for-one roster pairings, six retained candidates, and
a cooperative ten-second budget checked between generation and season runs.
The response discloses generation and evaluation coverage separately. It
returns one baseline and an indexed array of distinct evaluated seasons.
Candidate rows preserve action provenance and reference an evaluation index
or report why the candidate could not be evaluated. The preview is temporary.

For canonical snapshots without live context, the core uses existing structural
completions, including their acquisition and conditional waiver assumptions.
For live snapshots, including fully unplayed weeks, the core uses explicit standalone ownership
transitions before structural completion. The shared effective-trade resolver
checks timing and actions against the same state as manual Trade Lab. Live
chains, acquisitions, and waivers require separate execution semantics.
Timed results carry their effective timeline and a null structural state
fingerprint. Different timelines are never grouped by final roster. Existing
sampled fixed and progressive search and retained indexing are unchanged.

### Effective-dated Trade Lab execution

A timed scenario preserves the ordered transaction groups and each selected week. A null week requests earliest eligibility at or after the preceding step. The summary provides a snapshot-bound preview. The server rechecks the plan before sampling and validates ownership again at the effective boundary on every path. An explicit plan changes scenario and run identity, while player draws retain their existing keys.

Timing inspection binds the current roster, player-pool lock copies and explicit NFL game status to the snapshot independently of score and standings reconciliation. `inspect_trade_timing()` supplies supported weeks and player eligibility; `prepare_trade_timeline()` resolves a chronological sequence using the same rules. `validate_trade_timeline()` checks the structural exchange and declared roster changes before simulation, with ownership and legality checked again on the evolving path. The existing snapshot summary can report timing alongside unavailable observed-week execution. A timed request with unresolved scoring reports the scheduled weeks and a separate scoring error. Timeline identity retains ordered transfers and effective weeks. Final ownership alone cannot establish equivalence.

Current-week exchanges use verified individual game-time locks, confirmed unstarted status or an explicit NFL bye, and corroborated false roster and trade flags. A completed player with a scoring lock can qualify at the next weekly boundary. Explicit or unresolved trade restrictions do not expire by inference. A finite trade limit without verified remaining usage, an unresolved schedule cutoff, or a boundary after the trade deadline cannot authorize the trade. For a future boundary with a deadline, the first scheduled kickoff must be known and no later than that deadline. Immediate hypothetical approval, including commissioner intervention, is assumed.

The coordinator first applies the whole current exchange to a separate modeled roster. It preserves locked and reserve assignments and places the remaining players into legal slots by maximizing remaining starter projections with the shared exact lineup objective, subject to legal bench placement. Verified byes contribute zero and cannot add projected value. The fixed-score composer still reconciles completed totals to the original evidence. A future trade runs after the cycle advances and before ordinary weekly transactions. Timed exchanges that cannot fit configured roster and position limits without ancillary drops or refills fail closed. The existing undated structural completion workflow remains available for ordinary snapshots. Timed results omit static final-roster lineup explanations because subsequent roster decisions depend on the path.

### Reusable baseline coverage

Timed Trade Lab comparisons share a process-local baseline store owned by the
application service. The existing run identity binds snapshot content and
provenance, current-week evidence, model, seed, initial state and execution
policies. Effective trades are present only in the hypothetical configuration.
An exact range hit returns an immutable batch. An overlapping request simulates
only missing contiguous ranges and reaggregates the exact ordered path set.
Failed or incomplete batches do not replace previously retained coverage.

The store retains up to four configurations and 1,024 paths per configuration.
Larger requests, incomplete-capability modes, and custom or overridden models
use ordinary execution. A lock serializes baseline fills in one service while
hypothetical batches execute independently. Results expire with process lifetime
or least-recently-used eviction. Retained application results store summaries
for presentation and are not authoritative inputs to this facility. Fixed
Opportunity Explorer jobs already share one baseline within a job. They do not
yet import this store across jobs or use it for progressive sampling.

### Shared forecast compatibility R5D

The internal [R5D assessor](../src/fantasy_football/app/shared_forecast_compatibility.py)
checks one explicit retained shared forecast against the latest saved
publication in its league and season. It reuses shared-result eligibility,
verifies exact stored request and engine/model/precision provenance, and
preserves the original observed coverage and achieved precision. The
comparison is restricted to supported scoring and fixed championship routing.
Earlier results require the exact verified R4 publication pair for dependency
assessment. A pair with no detected material change still gives earlier
evidence only. Unverified or unsupported inputs are disclosed separately.
There is no consumer, retained-result substitution, write, scheduling or
cross-snapshot reuse authorization.

### Durable baseline maintenance intent R6B

[BaselineMaintenanceIntents](../src/fantasy_football/app/baseline_maintenance_intent.py)
adds an explicitly initialized, default-off SQLite journal in the authoritative
snapshot store. One identity binds the first eligible receipt for a verified
publication, its canonical digest, the full policy-built baseline request
including coverage and precision, and a caller-supplied non-secret authorization
ID. The versioned identity digest is the primary key. Repeat observations and
valid aliases of the same publication resolve to the same intent.

Explicit reconciliation reopens the validated identity and receipt and checks
current authorization and the latest verified source. A newer verified source
supersedes the intent. Missing authorization withholds it. A replacement
authorization withdraws the old intent; it needs a separately recorded identity.
R6A determines pending, deferred or withheld eligibility and equivalent
active/queued evidence. A completed match also requires exact-current R5D
verification. A reconciled run ID is a point-in-time observation. Its original
ownership, retention and cancellation authority remain with the existing
coordinator. A later reconciliation rechecks that relationship after restart
or expiry. The snapshot head and receipt are checked again before writing a
positive disposition, and a concurrent intent update is rejected.

R6B never writes run or source records, reserves capacity, or dispatches work.
The caller supplies current authorization on every reconciliation. SQLite
failures roll back intent writes. R6C may consolidate repeat and superseded
source events against these identities. Automatic reconciliation, fairness,
and atomic intent-to-run admission have separate contracts and review gates.

### Supervised refresh-to-forecast maintenance R6C–R6F

The application-level `SupervisedForecastMaintenance` service uses the existing
settlement lifecycle, snapshot store and background coordinator. It defaults
off. An enabled caller supplies one settlement cycle, a timezone-aware clock
and cutoff, a current authorization callback, and a saved-observation reader.
`poll` checks the due time before invoking the reader. Publication and execution
are separately opt-in. `resume(observation_id)` reopens committed evidence
without retrieving or republishing it. `reconcile_intent(intent_id)` reports
saved intent disposition without dispatch. The status includes a reason and
available receipt, intent, run and exact retained forecast evidence.

The coordinator lock serializes admission with existing user submissions. A
snapshot-store write fence holds the verified publication head stable through
admission in a separate run database. The evaluator rechecks source and
request identity, current authorization, equivalent active or retained work,
precision requirements and resources. Queued or running work takes precedence,
and admission never cancels it. With a continuously occupied coordinator,
maintenance remains deferred. A unique attempt marker and the queued run row
commit together before dispatch through the existing executor. Uncommitted
inserts can be tried again. A committed attempt can be reopened after a restart.
An interrupted, cancelled, failed or expired attempt does not produce another
submission for that intent. The marker persists beyond analytical result
retention and does not extend the result TTL.

Shared delivery uses the existing exact-current compatibility and retained
forecast lookup. Original source, run, precision and coverage remain intact.
A completed result that falls short of the precision target can be displayed
with its unmet target; it is not an eligible precision-satisfied result under
R6A. Hosted startup does not call the service. The supervised saved-evidence scope
was accepted in [PR #304](https://github.com/tdkelley2001/fantasy_football/pull/304).
After normal expiry or purge, the durable attempt still prevents dispatch.
The supervisor may report result unavailability without exposing the original
attempt run ID. See the [observability follow-up](BACKLOG.md#maintenance-attempt-observability).

### Stopped-service recovery pairs

The local [recovery command](../src/fantasy_football/app/local_recovery.py)
uses SQLite backup from read-only connections and keeps both source views open
during the copy. The operator must stop the instance and keep it stopped
throughout: the two independent databases have no joint transaction.
Schema checks, an empty run lease, terminal run states and matching snapshot
references are required. Output consists of the full snapshot and run stores
and a versioned SHA-256 manifest written after integrity and foreign key
checks. An interrupted or failed directory without a verified manifest is
not a usable recovery pair. Restore staging verifies both inputs, copies to
a new directory and checks output hashes before recording its manifest. It
cannot overwrite an existing destination. The manifest detects corruption
or unintended changes and is not an authenticity proof. Result timestamps,
expiry, attempt markers and source identities are preserved.

### Verified pregame lineup comparisons

The existing weekly lineup GET binds saved and optimized assignments to the
canonical snapshot digest, team, scoring week and verified matchup period.
The exact lineup solver fills a complete legal starting assignment without
changing the roster or any reserve assignment. The response can also
enumerate direct starter and bench exchanges from a filled saved lineup.
Each exchange preserves ownership, capacity and the remaining assignments,
and requires both saved permissions and eligibility in both destination
slots. Projection totals use the existing accurate summation rule and
ranking uses the descending team total, slot then player identities. These
are single exchanges, not constrained reoptimizations. Missing or
unsupported evidence remains a blocked state under the existing guards.
All three workspaces share the same calculation. A known passed kickoff
marks the comparison as historical rather than a current start/sit prompt.
No analysis is enqueued and no lineup is written by this read.

### Browser-local draft research identity

The offline version-1 draft session accepts optional validated `research`
(source, season, scoring label, preseason-season-total horizon, supplied
UTC timestamp, unique configured player-ID rows with position and nullable
points/rank, replacementRanks and replacementBasis) and `researchNotes`
(unique configured player-ID notes). Old version-1 sessions without these
fields remain valid. Restoration validates research and notes after replaying
the exact pick ledger and shortlist; invalid data leaves existing storage
unchanged. The compact serialized session must fit the existing 300,000
character transfer limit before committing a mutation. Inputs are explicit
operator evidence, not authenticated provider metadata. Position replacement
uses the supplied one-based rank among complete finite projected scores in
the configured position, without removing drafted players from the frozen
preseason reference. No request enters the server or simulation coordinator.
The [interface](INTERFACE.md#offline-draft-research) and [operator guide](USER_GUIDE.md#offline-mock-draft)
record the presentation and recovery contract.

### Versioned offline draft rules and independent source records

The existing browser session remains version 1. Optional config.rules has
schemaVersion 1 and binds league ID, season, revision/previousRevision,
scoring identity, three source receipts (rules, pick ownership, keepers),
explicit transfer and keeper dispositions, named roster slots, player
eligibility, complete ordered pick IDs with original/current owner and
keeper-consumption links, and keeper assignments. Explicit absence differs
from unknown; unknown transfer/keeper status cannot activate the rules.
Separate position maxima are unsupported and must be explicitly absent.
Reserve slots require explicit allowed player IDs. The supported scope is
a complete slot-based snake or explicitly ordered draft, not an auction,
conditional pick transfer or unverified 2027 rule set. Each team's keeper
count plus unconsumed owned picks must equal roster capacity. Every keeper
and recorded selection must fit a distinct legal slot. The board derives its
live pick sequence from unconsumed picks. It retains actual pick ordinals and
identities and prevents selecting a keeper twice. Configuration revisions
retain up to ten prior local records within the existing session backup cap;
revision must supersede the same league and season and preserve original
pick identities/order, recorded prefix and keeper identities. A revised
configuration is validated and the existing ledger replayed before persistence.
An operator-attested evidence record requires a source reference, SHA-256
and review reference, with an explicit UTC as-of instant. The browser does
not authenticate that assertion or activate official transactions. Synthetic,
historical and supplied evidence remain clearly non-authoritative.

Optional preseasonDatasets carries up to eight independent projection,
ranking, ADP and eligibility sources, with unique dataset ID, season, scoring,
kind-specific horizon, population, format, source evidence, unique configured
player IDs and nullable numeric or eligibility values. Projection horizon
is preseason-season-total; ranking, market and eligibility horizons are
preseason-ranking, preseason-draft-market and preseason-eligibility.
Only a projection source matching the rule season and scoring identity enters
[static roster valuation](METHODOLOGY.md#preseason-draft-roster-comparison).
Other sources remain visible and separately identified; no blending or
rank-to-projection conversion. Eligibility sources do not replace the rules
record. The local assignment is lexicographic rectangular Hungarian matching
over at most 32 roster slots and the configured pool of at most 1,000 players.
Scarcity uses a joint structural assignment and distinct eligibility-set
supply plus legal addition counts. One selected team's one nominated candidate
comparison runs explicitly in the browser and is invalidated on session or
selection changes. No server calls or simulations. Old version-1 sessions
without optional fields remain unchanged; backup restore validates all new
records before persistence, preserving the 300,000-character transfer limit.

### Bounded browser draft guidance

The existing draft session and source contract are unchanged. The guidance
request selects a compatible projection source ID (empty for structural
comparison), explicit current and second-pick scopes, and up to three
scenario definitions. A scope is nominated player IDs or a ranking source
ID; ranking screens take at most the first 12 or 6 legal candidates after
checking the available pool, respectively. Scenarios use stable pick IDs
and explicit fixed sequences or per-team ranked policies (source ID or
complete ordered player IDs). Unknown/duplicate identities, missing ranks
and incompatible sources fail closed. Only the current owner's next owned
unconsumed pick is addressed; consecutive owned picks require no intervening
selection. No later owned pick is an explicit unavailable case.

The cooperative local budget accounts for preliminary and hypothetical
assignment and feasibility calls, second-pick attempts and monotonic wall
time. Limits are 12 current candidates, 3 policies, 16 intervening picks per
branch, 6 second-pick alternatives per branch, 216 combined attempts, 384
assignment calls, 12,000 feasibility checks and 3 seconds elapsed. Yield
after approximately 8 ms of work and check cancellation and deadline before
additional work and after an assignment; one atomic assignment may extend
beyond the cooperative threshold. No engine paths, server admission or
background scheduler. Results record current and next-pick pool checks,
legal/ineligible/unexamined counts, selected and excluded legal counts,
evaluated alternatives, scenario status, stop reason and actual work.
Preliminary comparisons run first, then scenarios and candidates in declared
order; a limit can leave later branches unevaluated. Only completed work is
retained, with incomplete status and upper/lower bounds where supported.
No silent substitutions. Browser-local ephemeral guidance is invalidated
by session, source, objective, candidate scope or scenario change; the
confirmed session and version-1 backup format are unchanged. Pin/stage use
the existing board; only Record pick commits. See the [methodology](METHODOLOGY.md#objective-aware-next-pick-guidance-and-conditional-lookahead).

### Read-only draft roster handoff

Explicit GET /api/v1/snapshots/{snapshot_id}/draft-roster-evidence loads the
existing verified canonical and raw source bundle. It emits a versioned
identity, retrieval interval, latest-saved comparison, SHA-256 of the
canonical scoring-rule list (sorted JSON object keys, compact encoding),
initial/reconciliation roster source IDs when both exact roles exist,
team/player/slot identities, finite position limits and observed ownership.
No snapshot, roster, retained run or job is written. The observation does
not establish an immediate post-draft state.

The draft UI checks a complete replayed ledger, including consumed keeper
picks and final pick ownership, against explicit one-to-one team/player
mappings and a slot mapping (multiple identical-kind draft slots can map
to one canonical capacity). The supplied draft scoring identity must match
the exact saved digest; finite position limits remain unsupported. Compare
all observed rosters, and validate drafted-player eligibility under the
mapped slot rules. Missing, unexpected, conflicting and unresolved IDs
remain visible. Require a separately operator-attested rules/ownership/
keeper record and a temporal attestation binding the exact draft digest
and snapshot ID/digest, covering completion through retrieval end with
no intervening transactions. An external receipt/digest/review reference
remains an operator assertion, not browser authentication; the report
labels eligibility for independent acceptance, not actual acceptance.
Without temporal evidence ownership agreement alone is insufficient.
The optional preseason source is separately checked for season/scoring/
horizon and complete owned-player projections; season totals are never
weekly forecasts or imported into canonical state.

The versioned receipt binds exact config, picks and retained revisions
through a sorted-key JSON SHA-256, exact snapshot evidence, normalized
mappings/temporal evidence and source identity when selected, plus report
content. Download the receipt privately. Version-1 session backup accepts
optional validated handoff inputs; restoration never rechecks or claims
freshness automatically. Reconciliation is explicit and invalidated by
changed draft, source, mappings or selected snapshot. Navigation into
existing Home or My Team requires a fresh matching eligible receipt and
the unchanged selected snapshot. No active source switch or analytical
submission follows from the reconciliation itself.

### Participation-conditioned research interfaces

The offline nfl_participation_research module defines explicit Game,
Member, Enrollment, Evidence, Label and Prior records. Enrollment contains
the scheduled game, conservative UTC cutoff, members, declared complete
teams and externally reviewed or retrospective evidence identity. It is
never constructed from target stats. Label records carry distinct played,
inactive, dressed-unused or unresolved state, settlement status, nullable
three opportunity counts, versioned full-PPR component order and nullable
prior snap share. Reconciliation reports enrolled supported population
before matching, missing/unresolved and unreviewed labels, distinct
participation states and missing opportunities/components; conflicts and
duplicates reject. Reviewed prospective eligibility requires a complete
both-team pool observed strictly before the first game date, and complete
reviewed settled participation labels. Date-only schedules cannot
authenticate same-day cutoff. External review references are required
inputs, not independently authenticated by this module.

prepare_features accepts already joined historical enrollments/labels and
optional settled TeamHistory bound to the exact prior game and player team, selects a four/eight-game exact prior window
under the earlier-week/seven-day embargo, rejects ambiguous or incomplete
selected participation histories, and keeps unavailable conditional
features null. Team evidence must be postgame; reviewed mode enforces observation-before-cutoff;
retrospective mode is explicitly flagged. prepare_team_context selects
prior four own-team and opponent games and joins prior opponent-faced
totals by the same game. allocate_opportunities uses exact rational
shares with an explicit remainder, rejecting over-allocation. The
compose_distribution interface accepts externally supplied joint
conditional outcome atoms with explicit component values and exact
weights, then composes participation probability and nonparticipation
zero using the audited full-PPR scoring transform. It performs no fitting
or empirical candidate evaluation.

The nfl_participation_audit module verifies the existing sealed catalog
SHA-256 before and after read-only metadata queries and checks no journal
sidecars. Its fixed 2020?2023 roster/snap identity audit never selects
protected-year outcomes or any target scoring values. Run with explicit
catalog and --catalog-sha256 only. See the
[research protocol](PROJECTION_ENGINE_PLAN.md#participation-conditioned-independent-forecasting-preparation)
for the proposed, separately gated empirical comparison.

### Conditional role ridge evaluator

`nfl_role_ridge` is an offline research-only evaluator with sealed catalog
and receipt identities. Exact formulas, thresholds, coverage and authorization
are in the [conditional role proposal](PROJECTION_ENGINE_PLAN.md#conditional-role-and-opportunity-comparison-v1).
The freeze path constructs matched histories and hashes rows without fitting
or scoring. Evaluation requires an external authorization receipt for the
exact freeze and an exclusive execution-start marker. Synthetic checks cover
embargo, interrupted histories, protected seasons, duplication, training-only
standardization, fixed ridge and inconclusive cohorts. The original observed
participation limitation remains; no prediction promotion or analytical
execution authority is established.

### Observed league-performance reporting

League Overview explicitly opens the existing snapshot-bound regular-season
`league-results` read. Season Archive and Record Book use the validated completed
archive and its source revision/digest. The shared `leaguePerformanceEvidence`
calculation groups exact scoring-period sequences and selects one period length
and competition at a time. Regular-season comparison requires one settled score
per league team. Championship postseason comparisons cover only the saved
competing teams for that period. Missing, duplicate, inconsistent or overlapping
period evidence is excluded; recorded bye scores are disclosed separately because
the existing archive does not certify them as comparable settled scores.
For each accepted team-period, count lower, higher and equal opponent scores as
all-play wins, losses and ties. The all-play rate is (wins + ties/2) divided by
opponent comparisons. Schedule-neutral wins sum each period's all-play fraction;
actual win equivalents count a win as one and tie as one-half for the identical
matched periods. Schedule luck is actual minus matched neutral equivalents.
PF, PA, margin and exposure reflect these same settled matchups. Report the
mean, population standard deviation, range and underlying observed scores within
the selected length and competition. Historical team/manager labels remain
season-specific. No cross-era score normalization, causal interpretation,
schedule swaps or simulation is supported by this contract. See WR-027 in
[BACKLOG](BACKLOG.md#cgl-record-book-integration).

### Conditional production preparation

`nfl_conditional_production` selects exact latest prior played or unresolved
records under the existing chronology. It exposes pooled and equal-game
position-specific efficiency, signed event counts and empirical versus fixed
Jeffreys occurrence estimates, joint empirical played-state full-PPR atoms,
exact CRPS, and component point accounting. Pooling with the unchanged rolling
opportunity means reconstructs the direct mean exactly, including residual
production. These are offline primitives only; no empirical execution entry
point, activation or promotion is authorized. See the [protocol proposal](PROJECTION_ENGINE_PLAN.md#conditional-production-and-event-research-proposal).

### Source-bound league reporting suite

`leagueReportingEvidence` extends the observed comparison using its exact
period inclusion, chronological sequence, cumulative win-equivalent ranks,
rolling scores, opponent all-play strengths and reciprocal fixed-score schedule
transposition. `LeagueReporting` supplies window and team selection, period
recaps, score trend, explicit closest-margin selection, team schedule comparison
and JSON/CSV exports bound to season, stage, period length, included/excluded
periods and saved source identity. Home and League Overview use the existing
explicit saved-results GET; Season Archive and Record Book use the existing
historical reader. Record Book prominently labels the selected reporting season;
all-years mode presents the latest completed reporting season with separate
historical comparisons. Career comparisons retain mapped identities and rates,
not raw scoring totals across incompatible rules. See [methodology](METHODOLOGY.md#saved-league-reporting-and-reciprocal-schedule-comparison)
and WR-027. No analytical execution or source write is introduced.

### Prospective research checkpoint ledger (disabled by default)

The offline `prospective_research_ledger` consumes the existing saved capture
format and `verify_capture` integrity check. It accepts an independently
reviewed schedule revision, complete registered NFL game-team enrollment,
raw source bytes and a separately reviewed population/forecast manifest.
Weekly and game checkpoints are respectively 60 and 30 minutes before the
selected earliest scheduled kickoff. Require schedule/enrollment observations,
complete capture interval and forecast freeze before the declared UTC cutoff.
The manifest explicitly binds league, season, week, provider, horizon, scoring,
canonical source, model/build, enrollment and exact raw capture identity.
Prediction rows cover the enrolled identity set, including explicit missing or
unsupported dispositions. External review references and completeness attestation
remain caller-supplied evidence; the ledger does not independently authenticate
original provider access or historical source vintages.

No default collection, scheduler, analytical admission or production data
mutation is connected. Saved admission requires an exact operator authorization
covering checkpoint, capture, enrollment and forecast digests. The raw capture
(including compressed bytes if supplied), schedule and enrollment originals
are stored separately from normalized manifests under ignored private outputs.
Content-addressed files use write/flush then exclusive atomic link; repeated
exact observations are idempotent and conflicting bytes fail closed. Only the
final receipt admits the manifest. Orphaned immutable bytes after interrupted
admission have no admitted meaning. Same-source revisions remain inspectable.

Settlement requires its own exact grant, raw source digest, verified final
observation time, actual kickoff after registered cutoff, exact roster identities,
matching scoring signature and explicit played/inactive/dressed-unused/unresolved
states. Missing statistical components and opportunities are distinct from zero.
Raw protected outcomes and correction receipts are stored separately from
pregame evidence; an optional predecessor must belong to the same forecast and
precede the newer observation. No automatic selection of a revision or protected
readout is provided. Explicit exact outcome readout grant is required by the
research interface; private filesystem controls remain part of host acceptance.
Existing publication, maintenance intent, coordinator and retained-delivery
contracts remain unchanged. Authentic positive enrollment/source eligibility,
rights, actual host and supervised forecast delivery remain independently gated.


### Trusted prospective commitment and reusable statistical outcomes

Protected admission now requires a configured external authority and a signed
final statement binding checkpoint, enrollment, forecast, reviewed source evidence,
model/build and a trusted pre-cutoff observation time. Verify the pinned key and
verifier and exact canonical signed bytes. Atomic single-slot claims are idempotent
for identical commitments and withhold competing signed revisions; protected
readout requires a unique terminal nonconflicting settlement correction.
Contradictory nonparticipation and nonzero production are rejected. The external
authority must establish actual time, source completeness and globally unique
selection independently; local self-issued keys and caller assertions cannot
establish authentic prospective registration. The implementation has no default
trusted authority.

`nfl_outcome_bundle` seals complete absolute path/game coordinates (up to 128)
with model/configuration/build, cutoff, source and seed identity, exact team-player
and linked passing accounting and canonical content digest. Encode/reopen private
artifacts against an independently pinned digest. A league scoring binding
requires exact canonical snapshot digest, complete reviewed stat and player
mapping and supported linear scoring. Result scores retain exact league and
path identities and may feed existing weekly scoring interfaces. Paired comparisons
reject incompatible identities; shared NFL outcomes do not share fantasy ownership.
No automatic admission, reuse authorization or production output is activated.

### Joint NFL game research interface

`nfl_game_forecast` accepts an exact game, cutoff, source/configuration/build
digest and master seed. Team profiles use thirteen volume, tempo, efficiency
and event rates; historical profiles average four or eight eligible observations.
The context fit standardizes paired prior offense/opponent context features and
uses fixed ridge penalty 0.1 in development only. Caller-supplied player role
weights, participation probabilities, efficiency and explicit unallocated weights
are configuration inputs. Each absolute path uses a hash-derived random stream
independent of execution order. Drive mode alternates possessions, consumes
regulation time, samples pass/rush, sacks, interceptions, fumbles, field goals and
touchdowns, and varies pass tendency with score and time. Aggregate mode is a
bounded comparison alternative. Linked passer/receiver events and remainder
preserve team-player sums, signed yards and event counts. Output includes exact
forecast identity and scenario digest compatible with the proposed NFL outcome
bundle boundary. The model is a regulation-only synthetic reference with
simplified field position, scoring, extra points and target semantics; overtime,
full special teams, defensive scoring, historical-vintage verification and
empirically fitted participation/role evidence remain unsupported. It is not
connected to analytical admission or production forecasts.

Conditional production preparation also binds exact player/game/team/position/
season/week identity and history window; paired scoring rejects substituted
targets. A complete independently reviewed schedule is required before empirical
use of the caller-provided earliest-week date.


### Pinned prospective series and NFL bundle v2

Prospective final commitment v2 requires a separately signed evaluation-series-v1 registration with authority, series ID, registration time, policy, league, season, provider, horizon, scope and population_protocol_sha256. Pin its canonical registration_sha256 independently before freezing any forecast. Require the pin and both signatures on admission and subsequent access. Protected readout traverses the complete single-parent correction chain and rejects missing links or divergent heads. Both drive-v1 and aggregate-v1 credit exactly one extra point per passing or rushing touchdown. Bundle verification rejects mismatched team totals even if the point arithmetic reconciles. This synthetic invariant does not describe real conversion attempts. NFL bundle v2 enforces game completion, unique scenario digests and per-player event bounds including yardage opportunities. Existing candidate encodings without these proofs are withheld.

Trust configuration must independently establish series_id, selection_policy (single_final_pre_cutoff_commitment) and registered_at_utc before freezing forecasts. The authority signs those fields and must enforce uniqueness externally. Local pins cannot prove historic registration. Bundle v2 requires separate game_manifest expectations from reviewed generator inputs for every path. Exact STATS includes structural zeros. Team-only counters and unsupported receiving and sack fumbles cannot score. Retain expected forecast and digest independently. No legacy v1 migration.

### Configurable redraft market interface

For experimental claim nomination, weekly_ordering_delta subtracts the
before lineup sum of exact binary64 score_units from the after sum.
Use it for positivity, weekly ranking and future-value tie breaks.
weekly_delta remains a report of the difference in rounded totals and
can be zero despite an improvement. Missing weekly evidence withholds
both values. No automatic production nomination is enabled.

`redraft_market` provides immutable MarketPolicy, MarketState, Claim and Decision
records. Resolve a finite explicitly ordered set with roster ownership, acquisition
status, capacity, destination, reserve, position and drop checks. Carry the returned
roster and budget ledger into subsequent market observations. A modeled nontraditional
market may supply explicit priority if the saved source has no observed priority;
traditional initialization retains its original requirement. The bounded decision
primitive evaluates at most 64 supplied candidates over a five-second cooperative
window with explicit objective and coverage. It does not submit a job. Linear
custom scoring requires complete unique stat-ID mapping and rejects overrides
or missing values. League settings expose saved team count, slot and scoring
configuration, division, period, postseason and acquisition constraints; unresolved
semantics must remain explicit. FAAB/free-agency resolution is a reference interface
pending authentic ESPN mode mapping and production season integration.


### Experimental chronological markets

The five-second deadline applies only to interactive nomination. Offline MarketPlan v1 uses a deterministic 64-choice prefix and fails on incomplete coverage or duplicate global sequence numbers. The canonical deterministic season coordinator validates the initial roster, advances cycles and runs the market at the transaction boundary. Trace provenance hashes the ordered windows, initial state and policy. The private entry rejects native execution, partial weeks, simultaneous effective trades and alternate weekly policies. MarketWeek preserves reports in the reference trace. Production admission remains unchanged.

redraft_market.market_season requires fully unplayed weekly menus, persistent priority and supported regular and postseason rules. Each active manager nominates at most one vacancy-first positive improvement using projected legal lineups or future roster value. Missing evidence or withheld candidates block the window. Clear waivers in declared order then free agents in global sequence. Carry ownership and FAAB forward. Freeze optimal lineups before scoring. Menus are explicit, with no automatic availability refresh, trades or live execution. experimental_seeds takes division leaders in supplied total order then wild cards. reseed_round pairs extremes in an even field. Neither changes fixed postseason graphs or asserts ESPN behavior.

### Isolated offline pairs v1

offline_pairs.paired_season binds one identical absolute path per consecutive weekly bundle, league snapshot, scoring map, initial state and policy. Resolve one first-window claim then score unchanged and edited rosters with no further claims. Require full placements. retain_pair uses an operator-controlled existing private root and per-league hard links for create-only publication. Retain the SHA-256 separately. A local filesystem with hard links is required. No durability guarantee across power failure. reopen_pair verifies byte identity. Only synthetic tests establish behavior. No host, authentication, production mapping or durable service is implied.
