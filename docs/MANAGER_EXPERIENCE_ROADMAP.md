# Manager experience roadmap

The [Master Plan](MASTER_PLAN.md#delivery-sequence-and-release) governs delivery
and acceptance. The [product specification](CGL_PRODUCT_PLAN.md#manager-experience-specification)
defines the target experience. Track these packages under [WR-027](BACKLOG.md#cgl-record-book-integration).
Review the roadmap before authorizing implementation.

## Capability inventory

This inventory began at #244. Transactions (#246 and #247), the Home and My Team integration (#248), and the shared postseason workspace (#249) are now merged at revision `4adfbc0bf38eb5071c2561f628dec0f63314a51e`. The following table records the original division of work. Use the reconciliation for current status and the redesign sequence below for proposed work. Reusable components
are distinct from existing functionality that needs integration or redesign.
Backend additions require verified inputs and reviewed contracts. Research
and later product work follow the indicated gates.

| Surface | Implemented and reusable | Frontend integration or redesign | Backend, research and later work |
|---|---|---|---|
| Home | HomeDashboard, manager context, current matchup, refresh state and shared retained forecast | Compact weekly briefing linking legal lineup guidance and eligible saved transaction evidence | Backend for proactive recommendations and league activity with explicit source, eligibility and freshness |
| My Team | TeamOverview, canonical assignments and verified weekly-lineup endpoint | Lineup-first layout, positional slots, Rest of Season and Performance | Backend for verified NFL joins and additional horizons or performance history. Later hypothetical lineup comparison requires legality and scenario contracts |
| Transactions | TransactionsWorkspace, Discover, Trade Lab, Prior Analyses, projected trade comparison, paired completed-state impacts and bounded action runs | Unified manager context, needs, add/drop, trade discovery and construction, alternatives and saved analyses | Backend for proactive search defaults and job reuse. Research gate WR-025 for stronger progressive claims. Advanced multi-step UX follows separate legality review |
| League Overview | Observed standings, league results and team identity | Shared full-width standings, sortable verified columns, league scoreboard and scouting links | Backend for defined advanced metrics, recent form and dynamic playoff/bye markers. Final column set remains open |
| Playoff Race | SavedForecast, CommandCenter and Retained Forecast Evidence charts, qualification bars, intervals and heatmap | Probabilistic workspace using exact retained evidence, with separate deterministic projection | Backend for seed distributions, bracket and opponent outputs and durable forecast vintages. Research and validation for clinching, rooting and what-if claims |
| League Matchups | LeagueMatchups, My Matchups navigation, schedule and reconciled results | Weekly scoreboard, featured matchup and My Schedule | Backend for active and completed state, detail and carry under WR-009/WR-010. Supported probabilities and Rooting Guide require scenario evidence. Advanced live analytics follow later |
| Season Archive | CGL archive adapter, standings, bracket, results and manager mapping | Yearbook and My Season, with shared standings, bracket and matchup components | Backend for reproducible refresh, source coverage and ambiguous identity handling. Later cross-season trends |
| Records & Leaderboards | Wins and points leaders, historical links and migration inventory | Categorized records, profile and comparison surfaces as evidence permits | Backend for career totals, head-to-head and Record Watch definitions across eras. Later rivalries and deeper comparisons |
| Simulation Center | Bounded background jobs, exact baseline reuse, cancellation, retained history and technical diagnostics | Routine analyses initiated through manager workflows. Keep maintainer controls and run history available | Backend and operational gates for durable scheduling, delivery rules, permissions and workload. WR-008 retains equivalence and measured performance requirements |

## Earlier functional delivery sequence

Use a supported case and a blocked case for acceptance, with saved CGL evidence
where authorized. Group related changes around one manager outcome and one
review boundary.

These numbers record the prior functional work and its remaining obligations. They are separate from the numbered GridironHQ visual packages below.

| Functional sequence | Package and dependencies | Acceptance evidence |
|---|---|---|
| 1 | **Transactions manager decision flow.** Reuse standalone acquisition, trade analyzer and exact retained evidence. | A manager can inspect one legal add/drop, before/after impact and paired uncertainty, compare retained alternatives, and reopen the exact result after reload. A supported trade opens its existing analyzer with the same context. Show conditional waiver, stale snapshot, unsupported action family and incomplete coverage states. Ordinary controls require no engine settings or silent resubmission. |
| 2 | **Weekly briefing and lineup.** Reuse package 1 evidence links and the verified weekly-lineup endpoint. | On a saved pregame snapshot, Home links to the same team, matchup, legal starter change and retained action shown by detail pages. Locked or unresolved cases show a clear boundary. My Team shows starters, bench and IR in positional order, with supported separate Rest of Season and Performance views. Verify one readable scroll path at desktop and narrow widths. |
| 3 | **Postseason forecast workspace.** Reuse #244 lookup and Retained Forecast Evidence visualizations. | Home and Playoff Race resolve the same run and source snapshot across navigation and reload. Show qualification, championship, intervals and placement distribution. Label deterministic and earlier-snapshot evidence, and display completion and precision independently. Add new postseason outputs after their contracts pass. |
| 4 | **League standings and scoreboard.** Share standings, matchup and bracket presentation with the preceding packages. | Sort the configured league and show verified playoff/bye boundaries. A manager can switch weeks and reach the featured matchup and My Schedule without changing perspective. Clearly label pregame, active and completed evidence. Rooting Guide and unsupported probabilities wait for their evidence gates. |
| 5 | **History and records.** Reuse archive, migration inventory, crosswalk and shared components. | Reconcile one completed season's champion, standings, bracket, rules and weekly results against published evidence. Follow a verified manager across seasons and disclose ambiguous or absent mappings. Each record category declares coverage and tie handling. Verify reproducible refresh and recovery before any public replacement decision. |
| Parallel, separately gated | **Forecast delivery and maintainer operation.** Follow Master Plan and WR-008 boundaries. | Demonstrate exact-request reuse, transparent cache age and fallback, manual-job isolation, cancellation and restart integrity, protected backup/restore and measured workload bounds. Approve access and analysis visibility before private beta. |

## Decisions and first package

### Design documentation ownership

The [GridironHQ design system](gridironhq/DESIGN_SYSTEM.md) owns approved visual tokens, typography, responsive shell, navigation, shared components and their states. The [page specifications](gridironhq/PAGE_SPECIFICATIONS.md) own approved page layouts, interactions, cross-page behavior, reference images and visual acceptance. The product plan continues to own product requirements, and INTERFACE continues to describe implemented behavior. Use the domain contracts for evidence and analytical rules. The [reconciliation](gridironhq/RECONCILIATION.md) maps design requirements to the pinned implementation and identifies dependencies. Keep all actionable statuses and gates in BACKLOG.

## GridironHQ visual redesign sequence

| Order | Package | Dependency and acceptance focus |
|---|---|---|
| 0 | Documentation consolidation | Incorporate the detailed designs and visual references, map requirements to current evidence, and obtain product-lead review. |
| 1 | Brand, shell and shared components | Merged in #251 after independent technical and visual review. The shared shell, navigation, typography and evidence styles are the baseline for page redesign. |
| 2 | Home and My Team | [Proposed implementation scope](#package-2-home-and-my-team-plan). Reuse the verified weekly journey and exact transaction and forecast links. Product approval precedes development. |
| 3 | Transactions | Reuse existing search, comparison and retained jobs. Preserve advanced tools and fail-closed admission. |
| 4 | Playoff Race | Reuse the eligible shared run, probability displays and separate deterministic bracket. |
| 5 | League Overview and Matchups | Use shared standings and matchup components. Live and settlement additions retain WR-009 and WR-010 gates. |
| 6 | Season Archive and Record Book | Preserve source provenance, manager mapping, historical coverage and the public Record Book until migration and publication are accepted. |
| 7 | Settings and advanced tools | Confirm the Settings implementation scope. Keep configuration, credentials and operational permissions within the trusted local model. |
| 8 | Cross-page acceptance | Verify the weekly journey, legacy routes, evidence states and visual consistency. |

Reuse the merged functionality throughout. Review visual consistency and functional evidence separately in each implementation package. Include browser screenshots at 1440 x 900 and 1280 x 720, relevant automated checks and authentic evidence where authorized. Reserve cross-page acceptance for integration and consistency across the completed surfaces.

Defer standings presets and recent-form windows to package 4. Agree freshness,
precision/reuse, scheduling, host and access rules before unattended delivery.
Preserve [WR-008](BACKLOG.md#simulation-performance-evaluation),
[WR-025](BACKLOG.md#progressive-inference-coverage), [WR-019 and projection research](PROJECTION_ENGINE_PLAN.md),
[WR-021](BACKLOG.md#release-acceptance), and live scoring and settlement gates.

<a id="package-2-home-and-my-team-plan"></a>

## Package 2 - Home and My Team

Completed in [PR #253](https://github.com/tdkelley2001/fantasy_football/pull/253) at upstream revision `d267adeb5691529dca6db8b41516229ffc4b4c65`. The final review confirmed visual acceptance and required Home to distinguish the viewed matchup from saved snapshot standings, points and forecast evidence. Projection-aligned deterministic Rest of Season keeps its existing capacity admission. Any source-verified overflow extension requires a separate domain decision.

This plan starts at upstream `9221865c719253a6deb47fd9af437759b143096f` (#251). The [Home and My Team specifications](gridironhq/PAGE_SPECIFICATIONS.md#home) govern scope and the [schematic](gridironhq/visual-reference.html) guides hierarchy. Review this plan before starting frontend changes.

### Home

1. In `frontend/src/HomeDashboard.tsx`, lead with the manager and team identity, league/season/week context and compact freshness. Follow with the four headline metrics in one row at the reference desktop sizes: observed record, standing, points for and title outlook. The title card uses the same eligible retained result and percentage formatting as Playoff Race. Mark a prior result with its source date and qualify unmet precision alongside the value.
2. Use the 12-column grid for an 8-column featured matchup and 4-column action center. Show the matchup period, named teams and supported reconciled score or fenced single-week projection. Where only a pairing is verified, show the pairing and its boundary. Keep the direct My Matchup route and the selected manager and valid viewing week. Make the supported starter decision the primary actionable item when present. Link saved acquisitions by exact run with coverage or uncertainty disclosed. Show missing analysis explicitly and avoid presenting saved or inconclusive evidence as advice. Surface postseason context from the same eligible forecast, without creating urgency scores or recommendations from raw probabilities.
3. Place a championship outlook and compact league snapshot beneath the main row. Where only one compatible checkpoint is established, show the dated outlook and exact evidence link without plotting a trend. Build the below-fold schedule and observed weekly scoring/form from verified, relevant same-snapshot periods where present. Use the current saved standings and scheduled pairings for league context. Show only verified completed history in a postseason or offseason variant. Defer draft-prep analytics, trend toggles requiring comparable vintages, rooting, automated prioritization and generated league stories until their source and methodology requirements are met.

### My Team

1. In `frontend/src/TeamOverview.tsx`, use the four designed summary slots for saved lineup projection, legal optimal projection and gain, deterministic rest-of-season rank, and verified lineup/evidence alerts. Keep Lineup as the default tab and Rest of Season and Performance as meaningful secondary views. Use the 8+4 layout for the roster and lineup intelligence. Display actual slots and vacancies, followed by bench and IR. Show position, injury/status and verified per-starter projections when supplied. An injury tag is separate from a lock or reserve disposition.
2. Use current/recommended comparison controls backed by the existing weekly-lineup response. Keep one authoritative current roster table and use row-level changes or a focused comparison for specific starter substitutions and slot changes. An optimal lineup keeps one lineup table. The intelligence panel explains the expected point change, lineup boundary and resulting action, and links to Transactions without carrying unsupported recommendation rankings.
3. Rest of Season uses supported deterministic rank, available projected standings outputs and known current-league schedule. Keep projected and observed results visibly distinct. Performance uses observed record, points and an actual weekly scoring view when the reconciled score evidence supports it. Label missing periods and show no hindsight-optimal line without verified historical eligibility. Defer positional radar/strength, replacement value, usable depth, NFL opponent and game-log drawer data, schedule difficulty, efficiency, alternate optimal record, floors/ceilings, win and title optimization, and any what-if recommendation until the appropriate source or analytical contracts pass.

### Shared integration and files

- Reuse `frontend/src/useSharedForecast.ts` and `frontend/src/SavedForecast.tsx` for equivalent source lookup, freshness, qualification and exact retained links. Reuse `frontend/src/LeagueOverviewContext.tsx` and the existing league-results API for matchup/schedule evidence. Keep snapshot, scoring-period, team and canonical identity validation at the existing boundaries.
- Extract the existing weekly lineup request/validation and the change summary from `TeamOverview.tsx` only where the Home and My Team views share behavior. Use the current endpoint and permission gates. Adapt `frontend/src/App.tsx` only for wiring and contextual focus. Prefer existing routes in `frontend/src/workspaceRoutes.ts` and established manager state in `frontend/src/ManagerPerspective.tsx`.
- Use `frontend/src/styles.css` for page layout and existing shell primitives. Preserve the approved typography and density, differentiated card hierarchy, direct actions, accessible evidence status, stable scroll and responsive reflow. Avoid parallel chart or roster systems. Update current behavior in [INTERFACE](INTERFACE.md) after implementation. Focus regression coverage in `frontend/src/App.test.tsx`, `frontend/src/TeamOverview.test.tsx` and existing forecast tests where contracts are affected.
- Keep the active league/snapshot and archive season independent. Preserve the selected manager, valid viewing week, exact run routes and legacy links through Back/Forward and reload. Viewing week never overrides the analysis horizon or permissions. Existing deterministic reads remain bounded. Page visits and week changes submit no expensive simulation or source refresh. Keep unsupported and historical evidence separate from actionable current projections.

### Interactive product checkpoints

- **A: Home.** Preview the functional Home layout at the Package 2 revision in an isolated worktree and port. Share the URL, revision, evidence mode and both desktop screenshots. Stop for product feedback before implementing My Team.
- **B: My Team.** After Home approval, preview the lineup workspace and supported tab states on the same isolated preview. Stop for product feedback before final integration.
- **C: Integration.** After both approvals, complete the saved CGL walkthrough, responsive checks and regression suite. Open the implementation PR for independent review before merge.

### Acceptance and authentic evidence

- Reuse authorized disposable copies of the saved CGL Week 14 snapshot and eligible retained forecast and acquisition evidence. Exercise the already observed optimal and improved lineup cases and one blocked permission or scoring-boundary case. Check exact saved/projected totals, actionable differences and no duplicate optimal roster. Verify the manager and snapshot across Home, My Team, My Matchup, Transactions and exact retained links. Use a missing-forecast copy or fixture and a stale/mismatched response fixture where no authentic example is authorized. No recalculation or new source capture is required to make an unsupported state appear populated.
- Verify Home and Playoff Race agree on the exact eligible run, source and title/qualification evidence. Include loading, unavailable, stale and preliminary states. Exercise deliberate week changes, Back/Forward, reload, keyboard focus, context persistence, and the absence of background simulation or refresh submissions during the journey.
- Capture Home and My Team at **1440 x 900** and **1280 x 720** in the approved shell. At 1440 x 900, Home identity, freshness, all four metrics, the featured matchup and the action center must be visible above the fold. Check the 8+4 alignment, chart/roster readability, compact hierarchy, and preserved focus and readable reflow at narrower widths. Review Lineup and supported Rest of Season and Performance states. Share sanitized screenshots for independent visual review separately from the production build, targeted tests and authentic functional walkthrough.


## Package 3 Transactions implementation plan

Status pending product approval. The [Transactions page specification](gridironhq/PAGE_SPECIFICATIONS.md#transactions), [shared design system](gridironhq/DESIGN_SYSTEM.md) and [workspace contract](INTERFACE.md) govern this WR-027 package. Start from the accepted upstream visual foundation on a dedicated implementation branch. Keep the existing Overview entry and the four working views, plus exact evidence and advanced entry points. The ordinary workflow is browse, build, validate, explicitly analyze, reopen and compare. The first preview centers on Waivers & Free Agents. Retain the existing Overview at its canonical route so established links and navigation keep working.

### A. Available-player browser and add/drop builder

- Rework `TransactionsWorkspace.tsx`, `AcquisitionWorkspace.tsx` and shared styles into an eight-column browser and four-column persistent builder at desktop widths. Reuse the shared `PlayerIdentity.tsx` for name, natural position, verified NFL identity and saved injury status, with the existing image fallback. Keep a compact manager and snapshot header and a saved analysis count. Frame roster needs or surplus only with verified roster facts such as composition, open slots and supported eligibility.
- Search roster/pool names and filter by position and verified free-agent or waiver status. Sort on verified, comparable fields with missing values distinguished from zero. Display a projection only when the existing source, scoring period and units support it. Surface unavailable data and empty filters; omit speculative ROS scores and invented pickup ranks. Selecting a row stages it in the builder. Reuse existing candidate identity and drop selection; let a manager clear or replace the staged move, inspect legality and explicitly invoke the existing analysis. Keep draft identity fenced by manager and snapshot and invalidate incompatible pending responses. Keep engine knobs behind advanced access.
- Show the acquisition condition, legal drop or blocked reason and supported completed-state impact for the same candidate. Existing before/after lineup effects, weekly or season totals, expected wins and paired playoff/title intervals may appear only when supplied by the exact result. Identify conditional waiver outcomes and incomplete coverage; player point differences alone do not establish lineup gain. Treat evaluation, completion, precision and shared completed-state evidence distinctly.

### B. Trade and retained decisions

- Apply the same identity, builder and evidence patterns in `OpportunityExplorer.tsx`, `TradeLab.tsx` and `ProjectedTradeResult.tsx`. Keep Trade Finder screening and the existing handoff to the analyzer, with the candidate, partner and explicit focus restoration intact. Offer partner or complementary roster context only from verified evidence. Preserve existing multi-player construction, timing, reserve and lock checks, and access to advanced multi-step drafts and explicit bounded searches. Where the existing result supports it, show both teams' before/after impact and available league consequences; never infer acceptance odds.
- Reuse `SavedTransactionEvidence.tsx`, workspace run selection, comparison tray and existing API result loaders. Keep current versus historical labels, manager and snapshot filters, exact run and action identity, stale evidence warnings, paired sampling uncertainty and pending-job recovery. Only compare alternatives under existing compatibility rules. Distinguish comparisons against a common unchanged baseline from direct between-option inference. Preserve warning and retry behavior if evidence is missing, timed out or incompatible.
- Keep `App.tsx`, `workspaceRoutes.ts` and `lib/api.ts` changes limited to integration needs. Preserve Overview, Waivers, Discover, Evaluate, Prior Analyses, exact evidence links and existing legacy routes. A selected viewing week is presentation context and does not change the analysis horizon. Page load, reload, filters and draft edits send no simulation or ESPN refresh. Final submission is explicit; a retained job is recovered rather than replaced.

### Interactive checkpoints

1. **A - Browse and build.** Open a separate local worktree and unused port before trade or final integration work. Show the functional eight-plus-four layout, shared identity rows, filtering, free-agent/waiver distinctions, legal add/drop builder state and a blocked case. Use sanitized fixtures for shareable screenshots. Use authorized copied saved CGL evidence where available. Provide the URL, exact commit, evidence mode and screenshots at 1440 x 900 and 1280 x 720. Stop for product feedback.
2. **B - Trades and retained results.** After A is accepted, preview Trade Finder through Analyzer, the multi-player builder, both-side impact where supplied, exact saved results and compatible comparisons. Show incomplete, conditional and unsupported states with separately eligible evidence. Update the isolated preview and provide screenshots and the revision. Stop for product feedback.
3. **C - Integration and review.** After B is accepted, finish the responsive and accessible workflow, validate the evidence journeys below, and open one implementation PR for independent technical and visual review. Product approval is required before merge.

### Acceptance and dependencies

- Use authentic saved Week 14 standalone acquisition evidence and a separately eligible saved trade. Verify that Week 14's acquisition overflow permission does not imply trade or combined-search eligibility. Test blocked and stale states, a conditional waiver without a claim-success estimate, missing impact, exact identity across reload and Back/Forward, and isolation when the manager, snapshot or compared alternatives change. Use a fixture for pending-job recovery or unavailable evidence when there is no authorized authentic example.
- Verify the real action sequence with keyboard, focus restoration, accessible table controls, readable builder order and no document-level horizontal overflow at both screenshots sizes and narrow widths. Verify no automatic analysis, refresh, roster mutation or duplicate submission while browsing, reopening or comparing. Run the build and focused workspace, acquisition, Trade Finder/Analyzer, comparison, App route and saved-evidence regressions.
- Defer new positional strength, replacement value, projected player ranking, headshot/logo sources or the full detail drawer where no approved source or contract exists. Preserve the long-term sequential strategy workflow, including trade then replacement and conditional availability across effective times. Existing advanced tools remain accessible. New sequence semantics, numerical or statistical work, worker budgets, WR-008, WR-025, automatic delivery, hosting and release acceptance remain separately governed.
