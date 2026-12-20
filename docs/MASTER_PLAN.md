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

Core history means validated completed-season standings, representative matchups and brackets, manager/season identity and scoped records. Follow the [migration inventory](CGL_FEATURE_INVENTORY.md) for broader parity, including head-to-head, draft history, moves, league analytics and cultural features. Keep the history refresh reproducible and the public pipeline recoverable. Year-round draft tools, mocks, expanded player research, editorial tooling, mobile-specific expansion and broader league support are later opportunities. Advanced conditional remainder forecasting is deferred from the initial release. Supported ordinary in-season scoring, locks, completed results, settlement and corrections remain release concerns. The WR-015 research requirements and P1 disposition remain visible in [BACKLOG](BACKLOG.md#conditional-remaining-performance-research).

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
offline benchmark development. February operational acceptance remains a
separate workstream.

Follow the [gated Projection Engine Plan](PROJECTION_ENGINE_PLAN.md) under WR-019. Start with the evidence already collected for ESPN historical weekly projections. Independent projections are a strategic objective. An approved ESPN-based method can serve the 2027 release while hybrid and independent models earn separate promotion. Adopt a provider-independent forecast contract only when a concrete consumer need warrants it. Keep analytical equivalence, raw ESPN valuation semantics and model promotion explicit. The additional data and service budget is $0 unless separately approved.

## Delivery sequence and release

The four dates are product planning targets. Implementation and acceptance
remain separately authorized. The five-PR integration is complete at
`322059dc1808e9407dcda30d49c79aeb5b38a427` (#296-#300). It integrates the
independently reviewed offline R1-R6A scope and the Package 2 evidence
closeout. It leaves live operational, analytical, statistical and release
acceptance open.

| Planning target | Minimum deliverable and evidence to proceed |
|---|---|
| **February 2027 - Operational FantasyOS** | **Floor:** supervised maintainer-only mini PC operation for one CGL scope. Verify the pinned host and code, explicit refresh and forecast procedures, exact snapshot/run retention, stale/failure disclosure, restart, backup/restore and rollback. **Target:** authenticated automatic ESPN updates and one coordinated shared forecast, with authentic positive publication, durable intent, deduplication, restart reconciliation, approved resource limits and independently accepted unattended delivery. Remain supervised if those gates are unmet. |
| **May 2027 - Intelligent FantasyOS** | Supported pregame weekly win/loss/tie probabilities, legal lineup/roster guidance and bounded waiver/trade decisions. Require verified source and scoring contracts, held-out outcome evidence, honest coverage and uncertainty, and workflow-specific latency. Continue exact simulator improvement where measured. |
| **July 2027 - Private Beta** | Complete the supported cross-manager journey, core history and applicable league/postseason intelligence. Verify recovery, privacy and retention. Decide authentication, authorization and role visibility before inviting league users. Preserve public Record Book operation pending separate migration acceptance. |
| **August 2027 - Season Ready** | Pin a candidate, rehearse the supported draft/import, preseason and weekly workflows, and independently accept applicable operational and WR-021 release gates. Stabilize the supported journeys before expanding scope. |

Independent projections, native engine promotion and ambitious throughput
targets are optional research or engineering work for the initial release.
Their promotion requirements remain binding if pursued. A planning date is
not authority to widen resources, reduce precision or publish unsupported
analytics.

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
