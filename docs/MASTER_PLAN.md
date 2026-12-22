# FantasyOS Master Plan

## Product direction

FantasyOS brings CGL Record Book history, current league analysis and practical manager decision tools into one fantasy football application built on the existing War Room. CGL is the first league. NFL data, forecasting and simulation should remain reusable where the requirements justify it. ESPN remains the authority for league administration and real transactions. The public Record Book continues operating until a separately approved replacement meets publication and parity requirements.

This plan owns strategy, product scope and delivery sequencing. [BACKLOG](BACKLOG.md) owns actionable work, status and approval gates. [AGENTS](../AGENTS.md#authority-and-precedence) and [CONTRIBUTING](../CONTRIBUTING.md) govern development. Existing analytical, source, interface, security, scientific and release contracts remain binding in their owning references. Roadmap placement grants no implementation or integration authorization.

The December [manager experience specification](CGL_PRODUCT_PLAN.md#manager-experience-specification) and [phased roadmap](MANAGER_EXPERIENCE_ROADMAP.md) refine the product work within this delivery sequence. Transactions, weekly briefing and lineup, and the shared postseason workspace established the reusable functional baseline. The eight-package redesign closed its supported integration scope and is the interface foundation. The approved [Intelligence & Reliability initiative](INTELLIGENCE_RELIABILITY_PLAN.md) sequences weekly reliability, practical execution and analytical additions. Keep delivery, research and release gates in their existing owners.

### Minimum private beta and broader 2027 objectives

FantasyOS is a decision assistant first and a league analytics and history application second. The initial private beta remains one complete weekly manager journey: personalized Home and a source-labeled season forecast; supported weekly matchup and legal lineup guidance; one exact legal acquisition or trade comparison with uncertainty and limitations; and consistent navigation to Playoff Race, retained evidence and completed-season history. That is a delivery floor, not the full July launch target.

**July 1, 2027 launch target: a complete single-manager, draft-ready and season-ready experience.** The CGL draft has historically been in early to mid-August, so preparation must be useful before draft day. Development targets are not assertions of release readiness. At feature freeze, disposition each target as accepted, blocked, or an explicitly approved fallback. The following are the priority tiers; applicable technical, scientific, security and release gates remain binding.

| Priority | Manager outcome and scope |
|---|---|
| Required: in-season intelligence | See my and the league's weekly outlook, rest-of-season projections, playoff/seed/championship outlook and legal optimal weekly lineup. Proactively discover worthwhile waiver/free-agent moves, credible trade opportunities and mixed or repeated transaction sequences. Compare current-week, remaining-season and championship implications where supported; describe unavailable or inconclusive dimensions. Provide both guided discovery and editable manual scenario analysis. |
| Required: draft intelligence | Research and compare source-labeled preseason projections and player value; maintain a live board of confirmed picks, roster and player availability; recommend next picks with roster fit, positional scarcity and future-pick availability/lookahead; reconcile the completed board to a preseason roster/outlook using authoritative evidence or accepted supervised entry. |
| Required: dependable delivery | Retain one eligible shared season forecast, schedule and react to verified source changes for decision recommendations, provide explicit on-demand analysis, reopen exact saved evidence without starting work, and operate reliably for one manager on the accepted private host with recovery and rollback. Keep supported history, league overview and matchups available. |
| Parallel enhancement: league intelligence | Expand observed statistics, browsing, manager/team history, lineup efficiency, transaction/draft effectiveness, all-play and schedule luck where supported; develop league-specific reports, weekly and season recaps, Game of the Week and other CGL traditions. Keep observed outcomes separate from predictive rankings, and respect the existing historical/public parity requirements. |
| Stretch / research contingent | Automated mock-draft simulations; sophisticated strategic acquisitions in modeled futures; independent/consensus/hybrid forecast promotion; advanced conditional scenarios and remaining-performance forecasts; broader hosting and multi-manager access. An approved provider and supported evidence remain necessary for the required experience; no uncertain research result is a prerequisite for progress on unrelated consumers. |
| Out of scope | ESPN transaction submission or automated official draft execution/hosting; speculative future manager-to-manager trades or predictions of individual manager acceptance. Public Record Book replacement remains a separate decision. |

Core history means validated completed-season standings, representative matchups and brackets, manager/season identity and scoped records. Follow the [migration inventory](CGL_FEATURE_INVENTORY.md) for broader parity, including head-to-head, draft history, moves, league analytics and cultural features. Keep the history refresh reproducible and the public pipeline recoverable. Broader year-round tooling and mobile-specific expansion remain later opportunities. Advanced conditional remainder forecasting is deferred from the initial release; supported ordinary in-season scoring, locks, completed results, settlement and corrections remain release concerns. Preserve WR-015 research and P1 disposition in [BACKLOG](BACKLOG.md#conditional-remaining-performance-research).

### Manager decision workflow

Reuse the current workspace and analytical engine rather than commission a new redesign. Prioritize three complementary experiences:

- **Recommended opportunities:** manager-specific suggestions for acquisitions, trades and legal multistep plans, refreshed on approved events and schedules, with the objective, assumptions, freshness, ranking and coverage explicit.
- **Opportunity Explorer:** manager-directed search by players, counterparties, permitted action families, objectives and bounds; show evaluated versus excluded/unevaluated candidates and unresolved ordering.
- **Scenario Builder:** editable ordered hypothetical acquisitions, drops and trades, including dependencies, timing and intermediate legality; distinguish a proposed action from necessary roster completion. Compare both participating teams and league-wide/weekly/season effects as supported.

Use cheap deterministic screens and compatible retained calculations where approved, and paired simulation for material season-odds comparisons. Do not represent an unevaluated or unresolved candidate as best. Trade plausibility should describe the counterparty's roster needs, value, replacement access, competitive situation and modeled benefit without asserting a probability of acceptance. The specific screening, breadth, score, ranking and uncertainty policy needs separate review under [Package 5](INTELLIGENCE_RELIABILITY_PLAN.md#5-waiver--trade-intelligence). The browser never executes real transactions.

### Fantasy football decision philosophy

- Treat championship probability as the ultimate competitive objective. Explain how weekly wins, qualification, seeding and remaining schedule contribute.
- Adapt guidance to each manager’s roster, legitimate options and competitive circumstances. Weigh immediate and long-term value visibly, including depth, availability, injury protection and future flexibility. Avoid strategies keyed only to standings.
- Ground risk guidance in the matchup and validated outcome distributions. Give clear recommendations, alternatives, assumptions and meaningful uncertainty. Describe inconclusive differences as inconclusive.
- Consider effects on opponents and the league when meaningful. Aim to surface useful lineup, acquisition and trade opportunities proactively. Distinguish the merit of an action from evidence that a manager will take or accept it.

Keep the existing provisional reactive mandatory-acquisition baseline: optimize legal starting lineups using information available at the simulated decision point and replace unavailable starters for injuries/byes under the applicable roster and waiver rules. Do not simulate speculative future trades. Strategic improvements to otherwise staffed rosters are an explicit research challenger, not a default assumption. Manager-specified trade and acquisition scenarios remain supported decision questions. See [operational essential acquisitions](METHODOLOGY.md#operational-essential-acquisitions).

These are product principles. Objective changes, risk preferences, behavior models and new recommendation algorithms require their own methodology, evidence and approval.

### Competitive-status-aware manager experience

Future Home, Playoff Race, Matchups, Rooting Guide and Transactions should adapt to a manager's verified competitive status. Once elimination is established under authoritative league rules, foreground applicable consolation probabilities, final placement, remaining objectives and personal records. Matchups and rooting guidance should reflect relevant outcomes, and transaction views should use an explicitly approved objective for the remaining competition. A rounded or sampled 0% championship estimate cannot establish mathematical elimination. Support each league's verified consolation and postseason mechanics, and keep unsupported cases explicit. This direction requires separately approved source, simulation, statistical and validation contracts under [competitive-status-aware manager experience](BACKLOG.md#competitive-status-aware-manager-experience).

## Forecasts, simulation and research

Use one eligible War Room forecast across Home and Playoff Race and preserve exact-run provenance. A manager-facing view should distinguish observed facts, derived history, forecasts, hypothetical scenarios and editorial content. The underlying evidence remains available for technical review. Use deterministic lineup optimization for expected points, bounded valuation for waiver discovery, and paired season simulations when the question is about the effect of a move on season odds. Matchup probabilities require their own supported scoring boundary and outcome evidence.

Keep [current forecast admission](TECHNICAL_REFERENCE.md#baseline-admission-for-automated-callers) and [shared forecast presentation](INTERFACE.md#dashboard) in force. Separately approve the official scoring-mode and eligibility policy, precision and exact-request reuse, material-change and freshness rules, and durable publication and retention. Scheduled and event-driven recommendations should respond to verified material source/lineup/roster changes, waivers, kickoff and settled results, with approved deduplication, freshness and resource policies. Passive reads remain read-only; active analysis or automatic admission requires its own authorization. Successful checks, immutable snapshots and forecast publications have distinct identities and clocks. Evaluate repeated supersession, manual job isolation and restart recovery before relying on unattended updates.

Aim to show a saved forecast in under two seconds. The engineering objective is 10,000 complete paths in under 60 seconds from submit to results, with 5–10 seconds as a stretch goal. Measure manager latency, engine time, memory, actual coverage and achieved precision separately on representative workloads. Use the existing reference, path, worker and resume parity gates for equivalent optimizations. Changes to the RNG, roster behavior, valuation, outcomes or inference need their own review. Preserve the quantitative operational obligations in [VALIDATION](VALIDATION.md#exact-operational-and-retention-obligations).
The [accepted Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
covers two bounded Week 13 workloads. It leaves the separate 120-second first
milestone, the 60-second engineering objective and the operational and precision
gates open. Package 2 now targets measured manager-facing and operational
bottlenecks. The [exact season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md)
retains the engineering goals and evidence requirements. Package 4 is the
primary implementation package. Package 3 proceeds in parallel through bounded
offline benchmark development. January supervised host acceptance and unattended delivery retain distinct gates.

Follow the [gated Projection Engine Plan](PROJECTION_ENGINE_PLAN.md) under WR-019. Start with the evidence already collected for ESPN historical weekly projections. Develop and compare useful ESPN-baseline, permitted external consensus, adjusted, independent and hybrid/ensemble forecasts as evidence and capacity permit. Accuracy and decision usefulness under matched cutoffs and horizons are the objective, not ownership of the forecast. Independent forecasts remain a July development target, not a mandatory promoted provider. ESPN remains the accepted fallback; every new provider or blend earns separate promotion. Adopt a provider-independent forecast contract only when a concrete consumer need warrants it. Keep analytical equivalence, raw ESPN valuation semantics and model promotion explicit. The additional data and service budget is $0 unless separately approved.

## Delivery sequence and release

**July 1, 2027 is the target for a tested, draft-ready and season-ready single-manager FantasyOS.** Freeze features May 31. Report missed gates explicitly. Planning dates do not waive security, reliability, scientific or release criteria.

| Target | Measurable exit |
|---|---|
| **December 31, 2026 - Strategic reconciliation** | Reconcile accepted capability and open evidence; review the reference roadmap and prioritize complete manager workflows. Identify the January operator, host access window, authentic evidence or exact blocker, and 2027 draft rules owner. Preserve registered captures. |
| **January 31, 2027 - Operational and weekly intelligence** | Verify pinned maintainer-only mini PC startup/shutdown, explicit refresh and forecast, exact retained reopening, stale/failure disclosure, stopped-service backup, isolated restore, restart and rollback. With qualifying evidence and separate authorization, verify authentic publication, durable intent, admitted run, Home/Playoff Race delivery, duplicate prevention and recovery. Advance the supported weekly matchup and lineup journey, recommendation architecture and benchmark readiness independently of host or probability-publication blockers. Unattended acceptance is separate. |
| **February 28, 2027 - Acquisition and trade discovery; draft value foundation** | Deliver a reviewed, bounded manager-specific acquisition discovery and comparison, then credible trade discovery with both-team effects and exact coverage. Stage preseason player inputs, source-labeled rankings/value and a rules-aware live board where authoritative evidence exists; development may use explicit synthetic rules and IDs until 2027 authority is available. |
| **March 31, 2027 - Transaction plans and draft preparation** | Deliver a supported unified manual mixed-action builder and bounded multistep discovery with order, legality, paired effects, precision/coverage and unresolved states. Demonstrate draft research, roster construction and recoverable pick tracking, then basic roster-aware recommendations. |
| **April 30, 2027 - Draft recommendations and broader intelligence** | Advance future-pick availability/lookahead with reviewed assumptions, preseason outlook and a draft-to-season handoff rehearsal; advance observed league and playoff intelligence and a reviewed projection candidate or evidence-backed no-go. Preserve independent calibration, dependence, rule and source-vintage gates. |
| **May 31, 2027 - Integrated feature freeze** | Pin the launch candidate; demonstrate draft preparation, live-board correction/restart, exact pick ledger, supported draft recommendations, preseason outlook, roster handoff, weekly and transaction workflows, scheduled/event-driven delivery where accepted and single-manager operation. Record each required target's acceptance, blocker or approved fallback; record provider dispositions. Mock simulations and wider access may be omitted without substituting for required draft-board and host acceptance. |
| **June 30, 2027 - Private beta, release rehearsals and stabilization** | Run at least two complete draft-board rehearsals, including recovery, and verify supported single-manager security/privacy, representative performance and contention, operational recovery/rollback, integrated acceptance and WR-021. If broader access is pursued, complete the separately applicable multi-manager and cross-manager privacy exercises before invitations. New features require an explicit freeze exception. |
| **July 1, 2027 - Draft-ready and season-ready release** | Independently accept the pinned candidate under applicable release gates. Confirm draft operator procedures, manual/ESPN contingency, roster reconciliation, preseason and first weekly workflows, accepted access and rollback. Any reduced core scope requires an explicit product decision. |

### Accepted foundations and open evidence

The eight-package redesign remains the interface foundation. #307 merged verified deterministic pregame lineup comparisons; #308 merged fixed-lineup evidence qualification; #309 merged private retained weekly execution. #321/#322 merged focused acquisition checks and decision-first saved waiver/trade readouts with explicit freshness, inconclusive ranking and manual-trade precision limitations. The existing advanced search supports bounded mixed and repeated actions; the Trade Lab's sequential transfers are not yet a unified manual mixed-action builder. #323 consolidated verified snapshot loads for weekly request preparation; this is not proof of full-path execution readiness. Weekly probability display remains gated on accepted numerical, representative execution, delivery and predictive evidence. Keep the 128-path private ceiling, separate historical-replay authorization and publication restrictions unchanged.

The reviewed R1-R6A integration (#296-#300, base for subsequent reliability work at 322059dc1808e9407dcda30d49c79aeb5b38a427) and supervised saved-evidence R6B-R6F work (#303-#306) establish offline and controlled service contracts. Authentic delivery, registered observations, intended-host recovery and unattended operation remain open or separately gated. Retain WR-008 performance evidence and open benchmarks, WR-025 manual trade and progressive precision, and WR-021 release acceptance. The Track B catalog and bounded comparisons (#310-#313) are retrospective; #314 merged its bounded contextual evaluation, but did not meet the continuation screen or establish a superior challenger or authentic pregame coverage.

#324-#326 merged the browser-local explicit-pick board, guided setup and backup/recovery. Reuse these foundations for the live companion. #327 is a separate draft shortlist proposal, not accepted implementation at this checkpoint. Authoritative 2027 keeper rules, traded-pick history and pick order, preseason inputs and roster handoff remain open.

### Three coordinated tracks and immediate increments

| Track | Scope and next substantial increment |
|---|---|
| Product engineering | Package 4 weekly matchup/lineup and fixed-budget weekly evidence, then Package 5 automatic acquisitions, realistic trade opportunities and unified mixed transaction plans. Advance draft preparation and live-board assistance in parallel with available contributors, and Package 6 observed league intelligence and accepted playoff outputs without blocking the primary decision workflow. Package 7 integrates the manager and draft-to-season journeys. |
| Scientific modeling | Package 3 Track A ESPN benchmark and calibration, B1 prospective source feasibility and bounded B2 follow-up only when an evidence-backed hypothesis warrants it. Advance the private Track A artifact/stage disposition; preserve the #314 negative result. Investigate permitted consensus inputs and compare simple independent, adjusted and hybrid approaches before added complexity. Sequence availability, team volume, player opportunity allocation, efficiency, discrete events, probabilistic/dependent outcomes and league-specific scoring as justified. Support weekly, ROS and preseason horizons and separately review each provider/promotion. |
| Platform engineering | Package 1 authentic delivery and supervised mini PC acceptance, Package 2 targeted performance/resource coordination, and Package 7 security, privacy, recovery and release. The next increment is the intended-host recovery drill and separately authorized authentic forecast rehearsal. Scope broader access after single-manager operation and contention measurement. |

Keep one primary implementation increment per track where staffing allows; do not assume shared contributors or reviewers are available concurrently. Favor coherent, usable workflow packages with a defined deliverable, exclusions, dependencies, stop condition and proportionate checks over repeated isolated implementation/verification cycles. Use targeted regression and one relevant end-to-end smoke path per changed behavior, reuse accepted evidence, and perform full integration/release verification at package or release exits under existing requirements. Do not rerun unchanged suites or empirical experiments merely to restate a prior result. Separate authorizations for authentic workload, live source, research promotion, privacy and release remain binding. When blocked, record the exact missing evidence and proceed with independent approved work.

**Immediate Product package for scope review:** complete the supported weekly outlook and proactive acquisition discovery on the existing manager/snapshot context. Reuse legal lineup checks, focused-acquisition eligibility and saved decision evidence; present relevant current-week and ROS comparisons and only the eligible, accepted season-odds effects, with explicit unsupported dimensions. Use bounded candidate generation and honest ordering/coverage. Preserve the exact selected-move handoff to manual analysis and saved evidence. Verify ordinary and blocked fixture journeys and that observations submit no work. Separately approve objective/screen semantics and any new admission policy, representative analytical job or probability display before implementation or execution. A weekly replay or predictive-calibration blocker must not stall deterministic guidance or separately scoped waiver discovery. Follow with trade plausibility/discovery and mixed-plan evaluation rather than further mock-only refinement; the draft preparation/value work can use the existing board once its own scope is approved.

### Critical dependencies and contingencies

- **January host and evidence.** Confirm the operator, authorized access window,
  pinned code/runtime, source and store access, backup space, and shutdown and
  rollback controls. An authentic rehearsal needs a qualifying paired
  next-period candidate, classifier acceptance, verified publication and
  durable intent, then separate authorization for a named forecast request,
  host, resource limits and cancellation. Keep operation supervised while
  unattended acceptance is open.
- **Draft and access.** Obtain authoritative rules, pick order, traded-pick/keeper evidence and vetted preseason sources early. A reviewed supervised manual-entry board is a valid target; no ESPN draft connection is mandatory. Reconcile the board and roster separately. Keep initial operation restricted to the approved single-manager context, and require accepted access and privacy before further invitations.
- **Science and performance.** Independently accept scoring, numerical,
  empirical and deployment evidence before promoting a model or probability
  claim. Preserve WR-008/025 and the 120-second, 60-second and 5-10-second
  objectives. Use approved retained reuse, deduplication and measured
  workflow/resource limits. Native promotion remains separately gated.
- **Weekly probability evidence.** The proposed 30 scored prospective CGL week groups cannot accrue before July 1 (at most 14 regular-season week groups per season). Keep predictive validation, sampling precision, and functional/numerical acceptance separate. Consider a clearly disclosed private provisional mode only through an explicit statistically reviewed successor publication policy; this roadmap does not authorize that display, raise the 128-path limit, open a holdout, or discharge the calibration gate. If unavailable at freeze, record a blocked core target and obtain an explicit scoped fallback rather than silently substituting fabricated probabilities. The proposed calibration thresholds still need independent acceptance before enrollment.
- **Release.** WR-021 and applicable P0/P1 dispositions remain binding.
  Preserve the public Record Book website, share links and publishing pipeline.
  Public migration, hosting expansion and broader access retain their gates.

### Draft and preseason companion

ESPN remains authoritative for the actual CGL draft. Use the already implemented offline board and recovery mechanics as the foundation for a live decision companion. Verify 2027 league rules, roster constraints, keeper eligibility, pick order and traded-pick ownership before applying official rules. The companion tracks confirmed selections, not official draft execution; manual picks, corrections and supervised roster entry are acceptable with reconciliation. Prioritize source-labeled preseason projections and player research, valuation/rankings, roster construction, positional scarcity, manager-specific next-pick recommendations and future-pick availability/lookahead. Define the relevant seasonal objective and lookahead assumptions, uncertainty and evidence before adopting a recommendation or opponent-pick model. Post-draft analysis reuses the season outlook and requires verified roster handoff. Accept full-board reconciliation, exact roster identity, duplicate/conflict rejection, correction/restart/replay, rollback and draft-day responsiveness/forecast contention. Automated mock-draft simulation is optional for launch; draft-board rehearsals remain required. [Backlog](BACKLOG.md#draft-and-preseason-readiness)

### Multi-manager access and privacy

Build the full supported decision experience for one manager first, on the accepted private host. Preserve reusable identity, snapshot and request boundaries and do not confuse a presentation perspective selector with authorization. Determine whether 2, 14 or an intermediate number of managers can be supported only after representative host capacity and contention measurements. Broader access is optional for July; consider restricted features and resource budgets rather than reducing the primary manager's capabilities. WR-030 stays open until applicable work is accepted; the single-manager release requires an explicit review of its applicability and disposition, not a silent waiver of any P1 finding. Before any additional user invitations, approve session/access model, league and manager/co-manager boundaries, operator permissions, revocation and private analysis visibility. Verify browser and direct API authorization, exact retained link access, cross-manager denial and recovery; independently accept the actual access/security scope. [Backlog](BACKLOG.md#multi-manager-access-and-privacy)

### Projection mode decisions

Independent FantasyOS projections are a July development target; permitted external consensus and adjusted forecasts are also candidates. Distinguish
implementation completeness, scientific acceptance, operational integration
and default-provider selection for ESPN, consensus, adjusted, independent and hybrid/ensemble modes. By
May 31 record scientific readiness, supported horizons, scoring compatibility,
operational reliability and fallback for each. ESPN remains the accepted
fallback. An ESPN-only release requires an explicit product scope decision at freeze; do not assume a new forecast will be superior or deploy it without promotion.
Retrospective conditional evidence does not establish genuine pregame or
preseason availability. Keep independent and hybrid promotion evidence-gated.

Start hosting with the approved maintainer/single-manager context only. Decide host, remote access, authentication, permissions and visibility of hypothetical analyses before broader access. The manager perspective selector grants no permissions. Keep production separate from development and research. Protect credentials, private data, backups and results, and preserve explicit rollback and recovery procedures. [WR-021](BACKLOG.md#release-acceptance) retains formal release acceptance, including historical P0 recovery/manual-rule follow-ups, applicable P1 findings, output/provenance, clean-machine, security and independently authorized live/process checks.

## Requirement transfer and retirement

| Source | Destination and retirement condition |
|---|---|
| [November CGL Product Plan](CGL_PRODUCT_PLAN.md) | Strategy and sequencing now live here. Keep its detailed page scope, capability inventory, migration, acceptance and refresh requirements available until the [integration backlog](BACKLOG.md#cgl-record-book-integration) and domain owners verify their destinations. A comparison of public Record Book and War Room forecasts belongs to a separately approved public replacement decision, with both refresh processes recoverable until convergence is accepted. |
| [Feature and migration inventory](CGL_FEATURE_INVENTORY.md) | Keep as the working parity and historical acceptance reference. Record core, later or explicitly excluded scope for each retained capability before closing the review. |
| [Identity proposal](CGL_DATA_IDENTITY_PROPOSAL.md) | DATA owns source and identity semantics, and INTERFACE owns manager behavior. Keep the proposal’s evidence, unresolved co-owner mappings and adapter acceptance available until transfer and review are complete. |
| [Navigation proposal](CGL_NAVIGATION_PROPOSAL.md) | INTERFACE owns accepted route, snapshot, manager and accessibility behavior. Keep proposed destinations and walkthroughs available for outstanding parity and navigation review. |
| December planning supplements | The decision philosophy is above. Scope, work-in-progress, escalation and session handoff are in AGENTS and CONTRIBUTING. Scientific and technical details remain in their owners. |

Retire superseded planning material only after verifying every still-binding requirement, compatibility obligation, evidence reference and acceptance gate against its destination. Preserve immutable Git and PR evidence. Keep unresolved work in the backlog. This transition leaves the existing plans and proposals available for that review.

## Decisions still open

- Scope the next read-only compatibility work and separately approve any authentic replay, host trial or unattended activation. Preserve local experiments pending their approved disposition.
- Approve official forecast scoring-mode compatibility, eligibility, precision, freshness, exact reuse and durable publication rules. Review private experimental weekly delivery separately from prospective predictive calibration; no publication is authorized here.
- The historical ESPN game-time assumption is approved under [DATA](DATA.md#research-source-trust). Approve the benchmark population, scoring signature, prediction cutoffs for our models, validation splits and evaluation scope before execution. Scope prospective collection only for a demonstrated separate requirement.
- Decide host, operator, private access, authorization and analysis privacy before broader deployment. Approve each discovery objective and candidate screen, mixed-action legality, draft-value/lookahead semantics and event/scheduled admission policy before implementing them.
- Complete the WR-015 research and P1 release-scope disposition record and all other applicable release gates. Confirm the broader 2027 scope at milestone reviews.
