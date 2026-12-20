# FantasyOS Master Plan

## Product direction

FantasyOS brings CGL Record Book history, current league analysis and practical manager decision tools into one fantasy football application built on the existing War Room. CGL is the first league. NFL data, forecasting and simulation should remain reusable where the requirements justify it. ESPN remains the authority for league administration and real transactions. The public Record Book continues operating until a separately approved replacement meets publication and parity requirements.

This plan owns strategy, product scope and delivery sequencing. [BACKLOG](BACKLOG.md) owns actionable work, status and approval gates. [AGENTS](../AGENTS.md#authority-and-precedence) and [CONTRIBUTING](../CONTRIBUTING.md) govern development. Existing analytical, source, interface, security, scientific and release contracts remain binding in their owning references. Roadmap placement grants no implementation or integration authorization.

The December [manager experience specification](CGL_PRODUCT_PLAN.md#manager-experience-specification) and [phased roadmap](MANAGER_EXPERIENCE_ROADMAP.md) refine the product work within this delivery sequence. Transactions, weekly briefing and lineup, and the shared postseason workspace established the reusable functional baseline. The eight-package redesign closed its supported integration scope and is the interface foundation. The approved [Intelligence & Reliability initiative](INTELLIGENCE_RELIABILITY_PLAN.md) sequences weekly reliability, practical execution and analytical additions. Keep delivery, research and release gates in their existing owners.

### Minimum private beta and broader 2027 objectives

The initial product acceptance milestone is one complete weekly manager journey:

1. Open personalized Home and see the current matchup, observed team context, and the source and age of the season forecast.
2. Open My Team or League Matchups and see the supported weekly outlook and legal lineup guidance. Show locks, unavailable evidence and unsupported states clearly.
3. Use Transactions to evaluate one specific legal acquisition or trade and see the consequences, uncertainty and assumptions supported by the analysis.
4. Follow the shared forecast to Playoff Race and browse core completed-season history in Season Archive. Manager perspective, navigation and result provenance stay consistent through refresh and reload.

That journey is the delivery floor. The broader 2027 objective includes weekly and future matchup analysis, roster and rest-of-season outlooks, lineup recommendations, waiver discovery, trade evaluation, playoff qualification, seeding and championship probabilities, League Overview, core records and history, automatic data and forecast updates, and reliable private hosting. Reassess achievable scope against actual part-time progress, measured latency and the release gates. Reuse current destinations and calculations before adding new pages.

Core history means validated completed-season standings, representative matchups and brackets, manager/season identity and scoped records. Follow the [migration inventory](CGL_FEATURE_INVENTORY.md) for broader parity, including head-to-head, draft history, moves, league analytics and cultural features. Keep the history refresh reproducible and the public pipeline recoverable. The CGL draft companion and bounded mocks are launch targets. Broader year-round tooling, expanded player research, editorial and mobile-specific expansion remain later opportunities. Advanced conditional remainder forecasting is deferred from the initial release. Supported ordinary in-season scoring, locks, completed results, settlement and corrections remain release concerns. The WR-015 research requirements and P1 disposition remain visible in [BACKLOG](BACKLOG.md#conditional-remaining-performance-research).

### Fantasy football decision philosophy

- Treat championship probability as the ultimate competitive objective. Explain how weekly wins, qualification, seeding and remaining schedule contribute.
- Adapt guidance to each manager’s roster, legitimate options and competitive circumstances. Weigh immediate and long-term value visibly, including depth, availability, injury protection and future flexibility. Avoid strategies keyed only to standings.
- Ground risk guidance in the matchup and validated outcome distributions. Give clear recommendations, alternatives, assumptions and meaningful uncertainty. Describe inconclusive differences as inconclusive.
- Consider effects on opponents and the league when meaningful. Aim to surface useful lineup, acquisition and trade opportunities proactively. Distinguish the merit of an action from evidence that a manager will take or accept it.

These are product principles. Objective changes, risk preferences, behavior models and new recommendation algorithms require their own methodology, evidence and approval.

### Competitive-status-aware manager experience

Future Home, Playoff Race, Matchups, Rooting Guide and Transactions should adapt to a manager's verified competitive status. Once elimination is established under authoritative league rules, foreground applicable consolation probabilities, final placement, remaining objectives and personal records. Matchups and rooting guidance should reflect relevant outcomes, and transaction views should use an explicitly approved objective for the remaining competition. A rounded or sampled 0% championship estimate cannot establish mathematical elimination. Support each league's verified consolation and postseason mechanics, and keep unsupported cases explicit. This direction requires separately approved source, simulation, statistical and validation contracts under [competitive-status-aware manager experience](BACKLOG.md#competitive-status-aware-manager-experience).

## Forecasts, simulation and research

Use one eligible War Room forecast across Home and Playoff Race and preserve exact-run provenance. A manager-facing view should distinguish observed facts, derived history, forecasts, hypothetical scenarios and editorial content. The underlying evidence remains available for technical review. Use deterministic lineup optimization for expected points, bounded valuation for waiver discovery, and paired season simulations when the question is about the effect of a move on season odds. Matchup probabilities require their own supported scoring boundary and outcome evidence.

Keep [current forecast admission](TECHNICAL_REFERENCE.md#baseline-admission-for-automated-callers) and [shared forecast presentation](INTERFACE.md#dashboard) in force. Separately approve the official scoring-mode and eligibility policy, precision and exact-request reuse, material-change and freshness rules, and durable publication and retention. Scheduled checks should eventually reflect waivers, kickoff and settled results. Successful checks, immutable snapshots and forecast publications have distinct identities and clocks. Evaluate repeated supersession, manual job isolation and restart recovery before relying on unattended updates.

Aim to show a saved forecast in under two seconds. The engineering objective is 10,000 complete paths in under 60 seconds from submit to results, with 5–10 seconds as a stretch goal. Measure manager latency, engine time, memory, actual coverage and achieved precision separately on representative workloads. Use the existing reference, path, worker and resume parity gates for equivalent optimizations. Changes to the RNG, roster behavior, valuation, outcomes or inference need their own review. Preserve the quantitative operational obligations in [VALIDATION](VALIDATION.md#exact-operational-and-retention-obligations).
The [accepted Package 2 checkpoint](VALIDATION.md#package-2-consolidated-checkpoint)
covers two bounded Week 13 workloads. It leaves the separate 120-second first
milestone, the 60-second engineering objective and the operational and precision
gates open. Package 2 now targets measured manager-facing and operational
bottlenecks. The [exact season-kernel roadmap](EXACT_SEASON_KERNEL_PROPOSAL.md)
retains the engineering goals and evidence requirements. Package 4 is the
primary implementation package. Package 3 proceeds in parallel through bounded
offline benchmark development. January supervised host acceptance and unattended delivery retain distinct gates.

Follow the [gated Projection Engine Plan](PROJECTION_ENGINE_PLAN.md) under WR-019. Start with the evidence already collected for ESPN historical weekly projections. Independent forecasts are a July development target. ESPN remains the accepted fallback and independent and hybrid models earn separate promotion. Adopt a provider-independent forecast contract only when a concrete consumer need warrants it. Keep analytical equivalence, raw ESPN valuation semantics and model promotion explicit. The additional data and service budget is $0 unless separately approved.

## Delivery sequence and release

**July 1, 2027 is the target for a feature-complete, tested, draft-ready and season-ready FantasyOS.** Freeze features May 31. Report missed gates explicitly. Planning dates do not waive security, reliability, scientific or release criteria.

| Target | Measurable exit |
|---|---|
| **December 31, 2026 - Reliability and intelligence foundations** | Reconcile accepted scope and open evidence. Preserve [#309](https://github.com/tdkelley2001/fantasy_football/pull/309) and [#314](https://github.com/tdkelley2001/fantasy_football/pull/314) as independently reviewable drafts. Identify the January operator, host access window, authentic evidence or exact blocker, and the 2027 draft rules owner. Preserve registered captures. |
| **January 31, 2027 - Operational FantasyOS** | Verify pinned maintainer-only mini PC startup/shutdown, explicit refresh and forecast procedures, exact retained reopening, stale/failure disclosure, stopped-service backup, isolated restore, restart and rollback. With qualifying evidence and separate authorization, verify authentic publication, durable intent, admitted run, exact Home/Playoff Race delivery, duplicate prevention and recovery. Unattended acceptance is separate. |
| **February 28, 2027 - Weekly matchup and roster intelligence, initial draft workflow** | Verify Home, My Team and Matchups against the same week, source and manager, including legal alternatives, locks and unsupported states. Probability display requires statistical, empirical and delivery acceptance. Begin draft engineering with verified 2027 rules and a fixture board, pick order and roster transition. Begin access/privacy architecture. |
| **March 31, 2027 - Advanced manager decisions and offline mock draft** | Rehearse a legal acquisition and compatible trade with candidate coverage, inconclusive states, exact retained identity and measured workflow latency. Preserve open precision gates. Complete and recover a full offline mock draft. Decide private analysis visibility and beta roles. |
| **April 30, 2027 - Advanced projection and simulation development** | Deliver a versioned independent projection candidate and reproducible contextual preseason/weekly workflow for review. Assess outcome distributions, scoring compatibility, dependence against an independence comparator, and deterministic simulation integration. Rehearse the draft-to-season import. |
| **May 31, 2027 - Integrated feature complete and feature freeze** | Pin the candidate and disposition the launch scope. Demonstrate draft preparation, full mock, correction/restart, exact pick ledger, preseason outlook, roster handoff and supported weekly and multi-manager journeys. Record projection-mode readiness and fallback. |
| **June 30, 2027 - Private beta, release rehearsals and integrated acceptance** | Run at least two complete draft rehearsals, including multi-manager and recovery exercises. Verify security/privacy, representative performance and contention, operational recovery/rollback, integrated acceptance and WR-021. No league-user invitations before access acceptance. June is for beta, rehearsals, bug fixes and stabilization. New features require an explicit freeze exception. |
| **July 1, 2027 - Draft-ready and season-ready release** | Independently accept the pinned candidate under applicable release gates. Confirm draft operator procedures, ESPN contingency, final roster reconciliation, preseason and first weekly workflows, accepted access and rollback. Any reduced-scope release requires an explicit product decision. |

### Accepted foundations and open evidence

The eight-package redesign remains the interface foundation. #307 merged
verified deterministic pregame lineup comparisons and #308 merged fixed-lineup
evidence qualification. #309 awaits independent review of its private retained
weekly implementation. Weekly probability display still requires accepted
precision, eligible evidence, held-out outcome evaluation and delivery.

The reviewed R1-R6A integration (#296-#300, base for subsequent reliability
work at 322059dc1808e9407dcda30d49c79aeb5b38a427) and supervised saved-evidence
R6B-R6F work (#303-#306) establish offline and controlled service contracts.
Authentic delivery and target-host recovery remain open. Retain WR-008
performance evidence and open benchmarks, WR-025 manual trade and progressive
precision, and WR-021 release acceptance. The Track B catalog and bounded
comparisons (#310-#313) are retrospective. The contextual #314 draft
does not establish a superior challenger or authentic pregame coverage.

### Three coordinated tracks and immediate increments

| Track | Scope and next substantial increment |
|---|---|
| Product engineering | Package 4 weekly matchup and roster intelligence, Package 5 waiver/trade, Package 6 league/playoff and Package 7 integrated acceptance. Continue #309 review and weekly probability evidence. Reserve February capacity for draft engineering and access/privacy design, with implementation as capacity permits. Reuse the existing manager shell. |
| Scientific modeling | Package 3 Track A ESPN benchmark and calibration, Track B1 prospective source feasibility, and B2 contextual research/#314 review. Advance the private Track A artifact/stage disposition and exact-head B2 review. Sequence availability, team volume, player opportunity allocation, efficiency, discrete events, probabilistic and dependent outcomes, and league-specific scoring. Support weekly, ROS and preseason horizons and separately review hybrid models. |
| Platform engineering | Package 1 authentic delivery and supervised mini PC acceptance, Package 2 targeted performance/resource coordination, and Package 7 authentication, security, privacy, recovery and release. The next increment is the intended-host recovery drill and separately authorized authentic forecast rehearsal. |

Keep one primary increment per track where staffing allows. Assign host
operators and independent reviewers early. Parallelize offline research,
draft fixtures and host preparation when they do not share unavailable
evidence. Do not assume shared contributors or reviewers are available
concurrently.

### Critical dependencies and contingencies

- **January host and evidence.** Confirm the operator, authorized access window,
  pinned code/runtime, source and store access, backup space, and shutdown and
  rollback controls. An authentic rehearsal needs a qualifying paired
  next-period candidate, classifier acceptance, verified publication and
  durable intent, then separate authorization for a named forecast request,
  host, resource limits and cancellation. Keep operation supervised while
  unattended acceptance is open.
- **Draft and access.** Obtain authoritative rules, permitted pick evidence and
  approved membership/privacy early. If live import cannot be accepted, use a
  reviewed supervised board and approved manual-entry workflow. Restrict
  operation to maintainers while access gates remain open.
- **Science and performance.** Independently accept scoring, numerical,
  empirical and deployment evidence before promoting a model or probability
  claim. Preserve WR-008/025 and the 120-second, 60-second and 5-10-second
  objectives. Use approved retained reuse, deduplication and measured
  workflow/resource limits. Native promotion remains separately gated.
- **Release.** WR-021 and applicable P0/P1 dispositions remain binding.
  Preserve the public Record Book website, share links and publishing pipeline.
  Public migration, hosting expansion and broader access retain their gates.

### Draft and preseason companion

ESPN remains authoritative for the actual CGL draft. Begin engineering in
February after verifying 2027 league rules and roster constraints, including
the meaning and support of keepers, traded picks and pick order. Launch scope
includes source-labeled preseason projections and rankings, a draft board
and player availability, value and positional scarcity, roster construction
recommendations, manager-specific strategy, bounded mock simulations, and
an ordered pick ledger with correction, recovery and replay. Sophisticated
recommendations and opponent behavior require reviewed objectives, evidence
and uncertainty. Accept full-board reconciliation, exact roster handoff,
duplicate/conflict rejection, restart/replay, operator rollback and approved
import or supervised manual entry. Verify draft-day responsiveness and
forecast contention. [Backlog](BACKLOG.md#draft-and-preseason-readiness)

### Multi-manager access and privacy

Begin architecture by February. Define session/access model, league and
manager/co-manager boundaries, operator permissions, revocation and private
analysis visibility. A manager perspective selector is presentation state.
Verify browser and direct API authorization, exact retained link access,
cross-manager denial and recovery. Require independent acceptance before
inviting league users. [Backlog](BACKLOG.md#multi-manager-access-and-privacy)

### Projection mode decisions

Independent FantasyOS projections are a July development target. Distinguish
implementation completeness, scientific acceptance, operational integration
and default-provider selection for ESPN, independent and hybrid modes. By
May 31 record scientific readiness, supported horizons, scoring compatibility,
operational reliability and fallback for each. ESPN remains the accepted
fallback. An ESPN-only release requires an explicit product scope decision.
Retrospective conditional evidence does not establish genuine pregame or
preseason availability. Keep independent and hybrid promotion evidence-gated.

Start hosting with maintainers only. Decide host, remote access, authentication, permissions and visibility of hypothetical analyses before broader access. The manager perspective selector grants no permissions. Keep production separate from development and research. Protect credentials, private data, backups and results, and preserve explicit rollback and recovery procedures. [WR-021](BACKLOG.md#release-acceptance) retains formal release acceptance, including historical P0 recovery/manual-rule follow-ups, applicable P1 findings, output/provenance, clean-machine, security and independently authorized live/process checks.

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
- Approve official forecast scoring-mode compatibility, eligibility, precision, freshness, exact reuse and durable publication rules.
- The historical ESPN game-time assumption is approved under [DATA](DATA.md#research-source-trust). Approve the benchmark population, scoring signature, prediction cutoffs for our models, validation splits and evaluation scope before execution. Scope prospective collection only for a demonstrated separate requirement.
- Decide host, operator, private access, authorization and analysis privacy before broader deployment.
- Complete the WR-015 research and P1 release-scope disposition record and all other applicable release gates. Confirm the broader 2027 scope at milestone reviews.
