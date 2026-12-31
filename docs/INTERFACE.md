# Interface and user workflows

This is the current user-workflow and frontend reference. [README](../README.md) owns product capabilities/release status; [user guide](USER_GUIDE.md#install-and-launch-safely) owns setup, configuration, private data and shutdown. Presentation does not own estimators, legality, API definitions or process recovery. Approved requirements in this domain and linked [BACKLOG](BACKLOG.md) obligations remain binding under [engineering governance](../AGENTS.md#authority-and-precedence).

For operating steps use [USER_GUIDE](USER_GUIDE.md); [HTTP API, DTOs and evolution](TECHNICAL_REFERENCE.md#http-api-dtos-and-evolution) and [Application and frontend security/integration contracts](TECHNICAL_REFERENCE.md#application-and-frontend-securityintegration-contracts) describe executable transport and integration. This focused product reference retains visual hierarchy, responsive/interaction standards and accessibility requirements. Its implemented workspace descriptions are distinct from desired design treatments and outstanding Interface and Action UX acceptance; component tests do not establish actual-browser accessibility.

- [Visual standards](#visual-first-design-standard), [journey](#user-journey-and-navigation)
- [Identity and requests](#identity-and-request-isolation), [interpretation and units](#analytical-presentation-and-units)
- [League Overview](#league-overview), [Playoff Race](#playoff-race), [Opportunity Explorer](#opportunity-explorer)
- [Trade Lab](#trade-lab), [Simulation Center](#simulation-center)
- [Accessibility](#accessibility-and-responsive-behavior), [limitations](#limitations-and-future-work)
- [Source/tests and visual evidence](#source-tests-and-visual-evidence)

## Visual-first design standard

The approved direction combines professional quantitative research, sports editorial hierarchy and interactive decision support in one analytical workspace. Meaningful visualizations take priority over dense tabulation; exact detail is progressively disclosed. This is a **design standard**, not a claim every proposed treatment exists.

For each major component:

1. Determine whether a meaningful visual improves understanding, comparison, exploration or decisions.
2. Consider charts, plots, heatmaps, distributions, brackets, diagrams, timelines, imagery and interactive graphical layouts.
3. Choose the encoding matching the actual relationship, preserving numerical accuracy, statistical uncertainty, accessibility, provenance and interpretation.
4. Use it as primary presentation when effective; retain exact values, accessible alternatives and supporting tables for inspection.
5. Use a table as the primary form only when graphics would be less clear, less precise, misleading or unnecessarily complex. Structured API records do not mandate cards/grids/tables.

Document the primary representation and rationale for major analytical components. Do not add decorative charts, arbitrary encodings or football imagery without explanatory value. Aligned numerals, concise labels, restrained team/matchup identity, modern sans-serif type, selective color, subtle separation and purposeful whitespace support analysis. Dark/light contrast, keyboard, screen-reader, reduced-motion and mobile/direct-control use remain first-class requirements. Future imagery needs licensed, provenance-documented sources; current monograms are not NFL logos or player portraits.

Mandatory tactical fields, constellations, spatial maps and the immersive room metaphor are superseded. They are not active routes or future commitments. Football/bracket motifs are appropriate when they explain actual structure. The visual language is reusable, not a frozen layout for every feature.

## User journey and navigation

Follow [USER_GUIDE first use](USER_GUIDE.md#install-and-launch-safely), then deliberately select the intended canonical snapshot. The FantasyOS shell uses the single dark Carolina Blue theme and local Inter typography. The desktop sidebar remembers expanded (232 px) or collapsed (64 px) presentation. It exposes saved league/season selection and navigation. The header exposes manager and viewing week, source freshness, refresh and run monitoring. The [private website](USER_GUIDE.md#private-https-website) omits refresh and operator diagnostics, labels the shared view, and permits analysis and monitoring without shared cancellation or deletion. Manager selection is a browser preference. Home shows the selected manager's briefing and a compact league outlook. The fixed sidebar and mobile menu provide direct access to Home, My Team, League Overview, Playoff Race, Matchups, Season Archive, Record Book, Transactions and Settings. League Overview provides observed standings and recent results, with links to matchups and the archive. Playoff Race contains the Command Center and its Retained forecast evidence inspector. Transactions brings projected discovery, retained action searches and manual evaluation together. Open run operations in the header provides monitoring and run history. The mobile menu closes
on navigation and moves focus to the destination. Browser Back restores a
contextual entry control when it is still available.

| Task | Workspace |
|---|---|
| Understand league outlook | Open Playoff Race for the full projected season. Configure a matching Monte Carlo forecast or inspect retained forecast evidence from the Command Center. |
| Explore hypothetical actions | Configure a finite universe in Trade Finder under Advanced action searches and inspect retained paths. |
| Test a specific exchange | Commit a Trade Lab draft, review pins/settings and intentionally evaluate aggregate final ownership. |
| Follow or reopen work | Reopen transaction decisions in Prior analyses. Monitor and cancel runs through run operations. |

Opening a viewer or selecting a player does not start Monte Carlo or a search. Refresh is read-only and intentional, with startup retrieval explicitly enabled by local configuration. The normal panel uses the ESPN current period without a week override; advanced details retain technical identities. Startup selects the latest configured-league snapshot and presents its actual name and retrieval time. Successful publication appends/selects an immutable snapshot. Closing preserves background observation and work; reopening can rediscover the process-local refresh. Credentials stay server-side. [application contracts](TECHNICAL_REFERENCE.md#commit-and-cancellation-boundaries) owns commit/error semantics; after a late failure, publication metadata can still identify a committed snapshot.

### Private beta acceptance journey

The [minimum private beta journey](MASTER_PLAN.md#minimum-private-beta-and-broader-2027-objectives) uses the existing manager, matchup, transaction, playoff and history destinations. Verify manager consistency, URL/reload behavior, keyboard navigation, actual and stale evidence, and links to the exact retained result. Preserve the fuller [navigation walkthroughs](CGL_NAVIGATION_PROPOSAL.md#manager-walkthroughs) for the pending migration review.

Package 8's [independent disposition](MANAGER_EXPERIENCE_ROADMAP.md#package-8-independent-disposition) accepts fixture-backed retained-result behavior for the supported integration scope. Authentic retained-result parity remains a separate private beta acceptance gate. On authorized saved CGL evidence, verify one eligible retained forecast across Home and Playoff Race and one retained Transactions analysis, including exact run ID, source snapshot and canonical digest, reload and history, uncertainty and coverage disclosures, and unavailable-result behavior. Record cases without eligible retained evidence as open. Fixture-backed checks establish UI and API integration behavior. [Matchups route focus](BACKLOG.md#matchups-route-focus) remains a separate accessibility follow-up.

## Identity and request isolation

Stable canonical IDs and snapshot joins determine team/player/ownership/eligibility/slot/schedule/postseason context. Names are presentation, not identity. No universal league size, slot map, IR/flex rule or bracket is hardcoded into the interaction contract. A valid snapshot may lack a consumer capability.

The browser reads relative API 1.0 URLs through [lib/api.ts](../frontend/src/lib/api.ts); [types/api.ts](../frontend/src/types/api.ts) mirrors consumed DTOs. TypeScript assertions are not independent runtime authentication. Viewers explicitly validate schema, run/type, snapshot and canonical checksum before retained analytics; path/state/scenario identities are checked where applicable. Expired, deleted, unavailable and mismatched evidence cannot authorize mixing runs or reconstructing omitted results. [application contracts](TECHNICAL_REFERENCE.md#numerical-units-and-identity-scopes) owns public identity and evolution.

Viewing week applies to Matchups, including the personal route, without changing lineup permission, snapshot eligibility or analysis horizon. Valid viewing periods are remembered by league and season. The archive year stays independent. Settings links to existing operational tools. Snapshot and source checks remain distinct from a run submission.

Inter Variable is distributed locally under the SIL Open Font License included with the frontend. [Inter project](https://rsms.me/inter/).

Effect-owned AbortControllers plus latest-request/version and response-identity checks protect results, errors, status and loading, even if transport resolves after abort. Retry replaces the relevant local request. Detail/page/state failures settle independently instead of stranding loading. Rapid shell selection remains available while an earlier detail request is pending; late data cannot overwrite the active snapshot or stored selection. Team focus cannot bridge leagues just because numeric IDs coincide.

The Transactions workspace is keyed by snapshot UUID/checksum and manager
perspective. Switching Trade Finder and Trade Analyzer keeps local drafts and search
state. Changing context clears incompatible local selections. Explorer detail
state is keyed by snapshot/run. Simulation Center resets snapshot-specific
selectors and observation. Local drafts, comparisons and filters are not a
durable scenario library. Leaving Transactions can discard them. Context change
or aborted fetch **does not cancel an accepted backend job**. Explicit run
cancellation is separate. Ambiguous submission failures are not automatically retried.

Only `war-room-theme` and `war-room-snapshot` preference identifiers persist in localStorage. Private rosters, drafts and results do not. The source/build drawer displays snapshot/schema/time/horizon and package/revision metadata; unavailable revision stays unavailable. An explicit revision string is not authenticated source bytes. [user guide](USER_GUIDE.md#know-what-is-stored) owns privacy safeguards.

## Analytical presentation and units

The frontend formats supplied results; it does not recompute probabilities, intervals, rankings, distributions, legality or completion. Preserve model, snapshot/run, configuration, seed/path and evidence context. **Verified live**, **Verified by tests**, **Unverified** and **Unsupported** remain distinct; fixtures/captures cannot establish ESPN availability.

| Value/status | Presentation |
|---|---|
| Absolute probability and interval | API decimals in [0,1] become displayed percentages; use supplied interval endpoints. |
| Paired `*_probability_points` fields | Multiply the supplied fractions by 100 once for signed `pp` values, intervals, and accessible descriptions. Charts retain fractional coordinates. Use the supplied paired interval bounds. [Application contracts](TECHNICAL_REFERENCE.md#validation-nulls-and-compatibility) |
| Precision controls | Baseline submits `target_half_width_probability` as a fraction. Action search accepts a target between 0 and 100 pp and divides by 100 for submission. The Quick, Balanced, and Detailed targets are 50, 25, and 10 pp. |
| Null estimate/interval | **Unavailable** / **Interval unavailable**, never zero. An estimate can remain without a whisker; no invented zero-width marker. Explicit zero is a real value. |
| Completion/confidence | Execution, completed paths/capabilities, candidate generation, state evaluation, individual/league precision and ranking resolution are independent facts. |

Confidence intervals measure Monte Carlo sampling uncertainty, not model error. Incomplete paths/capabilities need prominent qualification: estimates conditional on completed valid paths are not unconditional league probabilities. Never silently renormalize missing work or call capped output exhaustive. A visible positive difference is not automatically significant; competitive does not mean confirmed best. Numerical attractiveness does not prove authorization or waiver success. Observed standings/points/seeds remain snapshot facts, not forecasts.

[Monte Carlo](METHODOLOGY.md#monte-carlo-simulation-and-estimators), [manual scenarios](METHODOLOGY.md#manual-scenarios-and-action-search-methodology) and [search](METHODOLOGY.md#manual-scenarios-and-action-search-methodology) own formulas, paired sampling, multiplicity and stopping. The interface does not redefine them.

## Dashboard

Home opens with the active league, season, current scoring week when supplied,
and snapshot freshness. It centers the selected manager?s weekly decisions.
Playoff Race shows the full deterministic season projection and its preparation,
unsupported evidence, retryable failures and analytical limitations. The projected
season is prepared on explicit request and reused for the selected snapshot and policy during the session.

The optional header manager selector restores a valid remembered choice, then
uses the configured local default when it resolves to one primary team. The
selection is stored by league and season. **Your team** starts open on Home and shows the observed record, standings, points, and known matchup
and links to roster and matchup details. Home remains usable without a manager
mapping. Existing saved data remains available during refresh and after failed
refreshes. A validated publication activates the new snapshot.

Home links to League Overview and Playoff Race for their detailed evidence.

The **Saved forecast** card reads one compatible completed Monte Carlo run.
It shows completion time, the forecast snapshot's retrieval time, completed
paths, run precision status, and the selected team's estimates when available.
The active snapshot retrieval time stays visible in the Home heading.
Home also shows the last successfully verified ESPN refresh completion for
the same league and season. That check time comes from the running service
and is cleared on service restart. A failed refresh leaves the previous
successful check visible.
An earlier-snapshot forecast is labeled separately. Its exact-run link opens
the retained Playoff Race evidence in the source snapshot context and leaves
the active snapshot selected for other workspaces.
While Home is visible, the card reports queued, running, or stopping baseline
work for the active snapshot. The previously saved forecast remains visible
with its source date. When a compatible result completes, the card can switch
to that result without a page reload. A status read does not start work.

## League Overview

League Overview opens with the active saved standings and observed scoring leaders. Official rank is preserved in either table ordering. A championship cutoff is displayed only where published ranks and imported field size describe a clear boundary. PA and streaks require the reconciled regular-season record to match the saved W-L-T. Playoff probabilities require an eligible active-snapshot shared forecast, with preliminary precision and exact run disclosure.

Power Rankings offers sortable observed season scoring and a recent window of up to four completed periods matching the latest reconciled period length. Team comparison uses the same window and withholds aggregates for a team missing any period. It also shows same-snapshot head-to-head coverage, saved roster composition, confirmed pairings and observed scoring history. League Activity reuses the reconciled score table and verified archive championship context. Historical rank trajectories require a verified observed standings sequence. Bye boundaries, composite strength, all-play, luck and swaps retain their source or analytical gates. The workspace submits no analysis on navigation.

League Overview contains observed standings, recent results and current pairings.
The championship archive, complete matchup browser and archive index have direct links.

The dedicated Playoff Race route contains the **League Command Center**. Playoff Race
and Season Journey share a canvas that stacks on narrow screens. Postseason Outlook
sits below. Projected season details and retained forecast evidence remain available.

The ordinary Playoff Race workspace uses the same read-only shared forecast lookup as Home. It leads with the selected team?s qualification and championship estimates, supplied sampling intervals and observed seed at the source snapshot. Bye and seed probabilities are unavailable. League title and qualification charts and the final-placement distribution reuse the retained-result components, including the accessible exact placement table. Earlier-snapshot results use their own team and source context. The workspace labels completed paths, precision and source age, and links to exact retained evidence.

Projected season details are a separate, explicitly opened deterministic view with the existing postseason bracket. Its seeds and matchups describe one projected season. The observed-lineup projection keeps its separate admission boundary. Opening the ordinary Playoff Race route does not submit a simulation. **Advanced forecast tools** exposes the existing Command Center and links to Simulation Center.

The Command Center can reuse the explicitly prepared projected season.
Automatic promotion uses the newest compatible completed baseline requested in
the current browser session. The submitted request must match the projection's
snapshot, IR, waiver, incomplete-valuation, roster and standings policies,
including whether current-week observed lineups are used. The result must
match the retained run and request identity, canonical digest, supported Normal
model and its parameters, seed, and requested path range. Monte Carlo budgets
and confidence settings can vary by run and remain part of its provenance.

Retained results without verifiable request policies remain inspectable under
**Forecast details** in **Retained forecast evidence**. The public retained result exposes configuration hashes without
the underlying roster and scoring policies. When compatible Monte Carlo
evidence is unavailable, the mode control preserves the requested mode and the
canvas identifies the displayed evidence separately. A compatible completed
forecast stays visible while newer work runs or is checked. The projection
remains independently available and an explicit mode choice is tied to the
snapshot during the session.

Playoff Race orders the projected view by regular-season finish and labels the
supplied championship qualification and postseason seed separately. The Command Center layers Monte Carlo qualification probabilities onto the projected rank order. The retained forecast evidence viewer also supplies detailed probability comparisons.
Team Focus exposes the supplied sampling interval, qualifying path counts, and
precision status. Missing probabilities and intervals remain unavailable. The
configured championship field size is shown as a reference. League seeding
rules may place qualifiers outside the first rows of the projected ranking,
and a probability rank never assigns a seed.

**Configure matching Monte Carlo** opens the existing Simulation Center
with **Match projected season policies** selected. The setting uses the
projection's execution policies and scoring boundary, while normal run budgets
and sampling controls remain available. Submission is explicit.

Team selections use canonical IDs across the race and postseason views. Team
Focus highlights the same team across regions and opens a nonmodal overlay.
Select the team again, dismiss the overlay, or press Escape to clear focus.
Selection does not change the analysis.

Season Journey plots every available team rank by regular-season scoring
week. Dashed historical paths show ranks replayed from a reconciled prefix
of settled fantasy matchups. The snapshot rank is a distinct starting
observation, labeled Today if retrieved on the current local date and
otherwise shown with the retrieval date. The chart joins the historical path
to the snapshot only when their ranks agree. Multiweek historical periods
produce ranks at settlement, unresolved ties share a rank, and unavailable
ranks leave gaps.
The playoff field line is a field-size reference. Use the paths, their points,
or the keyboard-accessible team list to focus a team and inspect its exact weekly
ranks. In Monte Carlo mode the same trajectories are labeled as the deterministic
reference. [Projected baseline response](TECHNICAL_REFERENCE.md#route-and-success-schema-inventory)

The shared forecast canvas uses the same canonical team accent across
qualification, standings, and postseason selections. Names and explicit
selection states accompany the colors. On narrow screens, Season Journey
precedes Playoff Race, and the rank axis stays visible when scrolling weeks.
When a ranked snapshot boundary is available, mobile opens the Journey near
that boundary. Week buttons provide keyboard-accessible jumps to the earliest
week, snapshot boundary, and latest week in the supplied series. The selected
trajectory has a direct endpoint label. Narrow screens start
Team Focus in a compact state with an explicit control for its analytical detail.

Postseason Outlook shows the projected championship bracket in configured round
order. The bracket uses supplied seeds, bye status, outcomes, scores, and
scoring weeks. When the simulator supplies the bracket graph, pending slots
retain their seed or preceding matchup reference. Wide layouts connect only the
advancement edges supplied by the graph and highlight the selected team's
confirmed path. Narrow layouts stack rounds and keep the same textual source
references. Unresolved participants and outcomes stay explicit, and team
buttons provide the same Team Focus interaction by keyboard and touch.

Postseason Outlook leads with the supplied projected champion. The Command Center shows
the championship and consolation brackets when consolation is configured or
matchups are supplied. Mobile shows one at a time through a local selector.
The selector preserves Team Focus and expanded matchup evidence.
Consolation uses dashed loser routes alongside solid winner routes, with text
identifying the source of each connection. A bye is shown even when re-entry
is unresolved. Matchups with unavailable routing remain visible. Final places
are shown when supplied by the projected season.

Monte Carlo presents championship and placement probabilities, with the
projected bracket available as a separately labeled reference. The probability
display uses supplied estimates, intervals, and precision flags. Overview
percentages use concise labels; exact supplied estimates remain available in
Team Focus and the accessible placement table. The placement heatmap keeps team
labels visible while scrolling and distinguishes unavailable values from zero.
The Team
Focus overlay follows postseason selections and offers exact weekly ranks,
projected bracket progress or placement probabilities where supported.

The observed section shows standings and the known team pairings for the snapshot's current scoring period. Recent results shows the latest prior regular-season period only when the captured ESPN schedule reconciles to that snapshot's standings. Results are as of the snapshot and can change with later stat corrections. Incomplete or conflicting evidence has an explicit unavailable state. A configured archive for the same league supplies the latest completed championship before the active snapshot's season. The bracket shortcut opens that year in Season Archive and leaves the active snapshot unchanged. Detailed projected results remain separately labeled below the observed and historical sections.

## Playoff Race

The overview reads the same eligible shared forecast as Home. The four headline slots show qualification, first-round bye, No. 1 seed and championship. Bye and seed probabilities are unavailable without approved evidence. The bracket displays all imported championship rounds and the existing fixed routing template when supported. Saved participants and byes are listed by matchup period separately from routing slots. Unknown participants, unsupported routing, and unavailable settled scores and winners are explicit. Round labels use a neutral round number unless the imported routing supports a more specific label. Team focus highlights saved appearances and exposes observed snapshot context without changing advancement. The postseason navigation links these views with current retained evidence and the gated Season Paths, Scenarios and Forecast History sections. Opening the bracket, disclosures or advanced tools does not request a new projection. The separately labeled deterministic view may reuse a compatible completed projection or explicitly request one.

Open **Retained forecast evidence** from Playoff Race or open an applicable baseline result from run operations. Select a retained completed baseline with available result for the active snapshot. The newest usable matching run is the deterministic default (finish/creation time, then run ID); explicit selection or a preferred run from Simulation Center changes the complete evidence context. The viewer never submits work.

| Implemented form | Meaning |
|---|---|
| Ranked championship dot-and-whisker plot | Common percentage scale, exact text, supplied simultaneous intervals and keyboard/button team selection. |
| Ranked playoff probability bands | Distinct qualification grammar, exact values and bounded supplied interval markers. |
| Team-by-placement heatmap | Distribution shape and exact cell percentages, linked selection and semantic table alternative; no inferred expected-rank metric. |
| Focused team panel | Exact forecast metrics/intervals separated from observed record, standing and seed. |
| Progressive technical disclosure | Paths, stop reason, precision, provenance and limitations are exact facts without decorative charts. |

League-wide and metric precision warnings remain prominent after completion. Nulls follow shared rules. With no usable baseline, explain active/unsuccessful/no-result states and retain factual standings without invented analytics. Validation rejects unknown teams and mismatched provenance. Rapid run/snapshot changes cannot blend retained numbers.

**Project from saved lineup** runs a separate deterministic season projection in Playoff Race. It uses the verified observed first-week assignments and the existing scoring evidence, shows the snapshot retrieval time, and withholds the projection if the engine cannot complete it. It does not publish or replace the official shared forecast.

## League Matchups

The Matchups workspace offers Scoreboard, My Matchup, My Schedule and Rooting Guide. The period selector uses the shared viewing context; it defaults to the snapshot's current matchup period when known. The scoreboard features the selected manager's unique pairing, then orders the other pairings by saved matchup ID. It displays completed scores only from reconciled records tied to the selected snapshot and an exact schedule join by period, matchup ID and home/away team for every confirmed pairing in a scheduled period. Where the saved calendar starts later, independently reconciled earlier periods appear as labeled historical results only when the source belongs to the snapshot and league coverage is complete. An unmatched result within the saved calendar or an incomplete or duplicate join withholds the affected scores. Source winner labels remain authoritative. Scheduled, partial, bye and unresolved entries have distinct labels. Multiweek totals cover the full matchup period. Saved standings and records use the snapshot's period, including when the viewed matchup is historical or upcoming.

My Matchup reuses My Team's saved roster and player identity display when the selected period matches the snapshot's current pairing. Pregame player projections and lineup permissions use the existing weekly lineup read. The response must match the snapshot identity, canonical digest, retrieval time, team and scoring week. A verified unplayed, supported single-week boundary is required to request this evidence, and the endpoint still enforces lineup permission. The top comparison shows both saved-starter projections only when both reads match the same pregame snapshot and period. Historical and future periods do not reuse current roster or lock evidence. **Explore roster moves** opens Transactions with the same manager and snapshot, while Transactions retains its own analysis horizon and eligibility.

My Schedule filters the selected team's saved entries into all, completed and confirmed remaining games. Byes and unsettled results remain visible in All. Completed rows and the results strip use the source W/L/T from the selected manager's perspective. Points for and against retain home/away context and multiweek totals are labeled. The chart reuses descriptive scoring and margin views, and period controls open the exact personal matchup. The Rooting Guide explains why each nearby team appears and links to League Overview, My Matchup and Playoff Race. It does not calculate a game's playoff effect or recommend outcomes. Weekly forecasts, conditional rooting effects and joint scenarios require the separate evidence and methodology gates in the backlog. Matchup navigation and evidence reads do not submit a run or refresh the source.

League Overview uses the same four latest comparable reconciled periods when four are available, with a shorter window only when the saved completed coverage supports it. Period identifiers, configured scoring weeks and team appearances must be consistent. Missing periods within the comparison window invalidate it; a team without a score for each selected period has no recent-form aggregate. Next confirmed pairings are labeled relative to the saved scoring boundary, independently of the simulation start and viewing period.

## Opportunity Explorer

Transactions opens on **Waivers & Free Agents** with the selected manager, snapshot retrieval time and analysis horizon. **Overview** remains at `/transactions/overview`, alongside **Trade Finder**, **Trade Analyzer** and **Saved Analyses**. The saved available-player browser stages a hypothetical acquisition beside the drop selector. Drafts are scoped to manager and snapshot. Browsing and staging submit no analysis. Existing explicit evaluation checks legality and preserves exact retained evidence, conditional waivers and coverage. Candidate projections require verified player display evidence and are unavailable in the browser. Accepted acquisition IDs survive a status-check failure and a return to the same manager and snapshot in the browser session. Open the exact accepted run, retry its status, or detach to start an empty draft. Detaching leaves the server job and its Saved Analyses entry intact. Trade Finder shows saved roster composition, what each side sends, and the supported effective week or starting-roster context. Deterministic consequences appear beneath the exchange. Candidate ranks and technical coverage counts are expandable; incomplete coverage remains visible beside the results. Open a source-verified exchange in the Analyzer to inspect or edit its multi-player draft. Paired results display each affected team against the same unchanged roster with its own uncertainty and coverage. Existing Discover, Evaluate and prior-analysis URLs remain valid.

Waivers & Free Agents searches the snapshot?s explicitly available, unowned player pool by name, position and acquisition status. Select one add and optionally one drop from the manager?s roster. Submission is explicit and uses the existing standalone action-search service with a bounded balanced preset (25 paths per arm, at most four evaluated states, 125 total paths, one worker and a 30-second budget). A search may also test a legal add-only path. A waiver outcome is conditional on winning the claim. This workflow supplies no claim-success probability. The service enforces full-week admission, transaction legality and source-bound acquisition overflow verification. The verified acquisition exception does not authorize trade or combined-search overflow.

Trade Finder uses the existing projected exchanges and supports handoff of a validated timed exchange to Trade Analyzer. Trade Analyzer retains the full builder and multi-step scenario controls. A supported exchange loads into an empty draft. Existing work requires explicit replacement confirmation. Trade Finder keeps the full action-search form under **Advanced action searches**. Submission remains explicit. Monitoring and cancellation remain in run operations. Retained search paths remain inspectable because their result contract does not establish a reproducible editable timeline.

Saved Analyses prioritizes completed acquisition searches for the selected manager and active snapshot from the available run-list page. Earlier snapshots are marked separately. The read-only evidence route loads the exact run and its original saved snapshot, including after reload. It shows the original horizon, coverage, paired uncertainty where available, and precision and ranking limits. A result describes the pool and roster in its own snapshot. Opening evidence never resubmits work.

The available-player list can be narrowed by explicit position and availability filters and expanded in bounded groups. Saved Analyses distinguishes active and earlier snapshots. The manager acquisition filter uses the active snapshot?s validated team identity. Accepted transaction jobs can be reopened through the same exact route while pending. The page checks the existing run and shows its terminal outcome without submitting a replacement.

For retained acquisitions, each option?s paired interval compares the move with the unchanged roster from the same run. These intervals do not measure the difference between the two moves. Trade Finder can compare two supported exchanges from a single projected search, using their common unchanged season and deterministic projected points and rank. The projected exchange list stays in the current workspace. It supplies no probability intervals. Retained Trade Analyzer evaluations use their existing paired probabilities and weekly lineup explanations when available. Comparisons do not combine unrelated searches or snapshots.

Discovery uses **25-row server pages**, with global backend filtering/sorting before pagination. UI filters expose ordering, transaction authorization, acquisition condition and evaluated status. Sorts expose requester impact high/low, most paths and candidate ID. Backend allowlists own supported query semantics; the browser does not download/re-rank a partial universe as exhaustive. Summary exposes coverage/evaluation/precision/ranking, stop reason, retained paths and unique completed states independently.

For a standalone acquisition, the selected path identifies the team, player to add and any player to drop. When matching completed-state evidence is available, it shows that team's before/after playoff and championship probabilities, changes in percentage points and paired intervals. Conditional waiver results describe season impact if the claim succeeds. Unevaluated paths show the move without a numeric impact.

Add two standalone acquisitions from the same retained run to the comparison tray to inspect their add/drop instructions and existing season impact side by side. The comparison preserves missing-evidence and waiver conditions. If the paths lead to the same completed state, both refer to one evaluation. Each result is paired with the unchanged roster, so the display does not test one option against the other or submit another analysis.

Signed diverging bars show **requester championship-probability change**, not a league-wide objective. Select a path for ordered trade/chain/acquisition flow, counterparties, outgoing/incoming players, drops, caveats and assumptions. All-team paired plots show supplied baseline/scenario probabilities, signed changes and intervals; exact text accompanies marks, unevaluated impacts stay unavailable. Badges distinguish transaction authorization, structural hypotheses and conditional waivers without inventing success probabilities.

Candidate identity differs from `completed_state_sha256`: distinct ordered paths can share one canonical final state/evaluation. A local tray compares up to **four** paths and labels shared evidence; duplicates do not increase confidence. Changing snapshot/run clears filter/sort/page/selection/detail/state/comparison/loading/error state. Summary/page/detail/state requests have separate cancellation/latest-response guards; stale responses must not restore prior selection.

Keep available evaluated evidence inspectable when ranking is unresolved, including one evaluated state. Competitive/imprecise/unevaluated remain separate states. A top displayed path or local comparison is not global optimality or ESPN executability.

## Trade Lab

Evaluate presents the proposed transfers by direction and the committed timing
before the comparison. An imported exchange starts as an unloaded preview.
Loading commits the exact exchange and collapses the roster editor. Editing
reopens the existing roster controls. Deterministic results lead with the
participating teams' baseline and scenario outcomes. Matched Monte Carlo shows
affected teams first, with sampling uncertainty and path coverage visible.

Choose canonical teams/players, search/filter using canonical slot labels and commit exchanges as chronological steps. Multiple teams can participate across uneven/multi-player steps. Protected pins prevent automatic capacity drops by completion; they are not ESPN locks or execution permissions.

### Draft and edit contract

`replayDraft()` is the single frontend bookkeeping authority for displayed ownership and original-to-final changes. It rejects unknown teams/players, duplicate step IDs, empty steps, duplicate same-step players, same-team transfers and chronological ownership discontinuities; emits at most one change per changed player. This is not a TypeScript legality engine.

Edits retain stable ID/index and replay only the prefix before that step for player selection. Save validates the complete proposed sequence including later dependencies before replacement. Invalid edits/removals/reorders leave committed steps untouched and show the error. Cancel discards only temporary choices. Independent steps reorder when full replay remains valid. Pins synchronize to final hypothetical ownership.

Temporary team/player/filter/editor choices do not change committed revision or invalidate completed output; the UI identifies their absence from that result. Committed step/pin/evaluation-setting changes invalidate prior output and abort local observation, without cancelling accepted backend work. Private draft payloads are not persisted in browser storage.

### Evaluate and inspect

**Evaluate Trade** compares the unchanged and hypothetical seasons. The secondary **Explore probabilities** action uses the same committed draft and exposes seed, matched paths, confidence, precision, and provisional Normal settings. Both modes use the selected IR and waiver policies. Preflight validates finite/integral/range relationships, enums, nonnegative/nonzero dispersion and known rostered pins; backend remains authoritative. Player selection alone submits nothing.

Untimed drafts use aggregate final ownership as a structural hypothesis. Effective-dated drafts use the ordered transfers and verified scoring-week boundaries. Both paths use the shared season coordinator for comparison with the unchanged baseline. Forced drops/automatic additions remain separate from explicit actions. Weekly before/after starter/bench/reserve/vacancy explanations show projected-point consequences, not new source player projections.

Each submission has a unique `trade-lab-<snapshot>-<uuid>` scenario ID, distinct from run ID and engine checksum. Polling/results validate active revision, run/type/scenario, snapshot/checksum, schema, terminal completion and availability. Retained-result requests also use a monotonic token; abort alone cannot prevent a late ignored response overwriting another run. Stale, cancelled, interrupted, failed, rejected, unavailable and mismatched outputs are not successful evidence.

Simulation Center can reopen retained manual results, **without reconstructing their historical draft**: no request/draft endpoint exists. Scenario-library comparison, general live chain search, counterparty acceptance and ESPN submission remain unsupported. Implemented forms are paired roster surfaces, numbered flow, signed paired intervals and explicit completion/lineup consequences; no drag action is required.

## Simulation Center

Configure → Monitor → History submits explicit baseline/action-search work and delegates result rendering. Trade Lab owns manual construction. Deliberate submission blocks duplicate in-flight requests and does not retry ambiguous transport failures.

With **Match projected season policies** selected, Simulation Center blocks a Monte Carlo baseline when the snapshot requires a fully unplayed scoring boundary and cannot establish one. Turn off that setting to request the observed current-week lineup, or refresh the snapshot. Current-week evidence checks still apply. Direct and background baseline APIs reject the same unsupported request before execution or creation of a run record. An automatic admission rejection creates no failed-run status on Home. Home can still show an eligible earlier result under its original snapshot.

### Workload and universe controls

Quick/Balanced/Detailed baseline and maximum-per-state path ceilings are **5 / 25 / 100**. These are editable workloads, not runtime/precision guarantees or league/engine limits. Custom settings and effective-request review distinguish preset/user values, submitted units, derived worker/path budgets and backend admission.

Primary action controls expose team, families, counterparties, roster-aware pools and declared-universe preview. Advanced settings expose statistics/sampling, orderings, trade/chain/action bounds, fixed/progressive evaluation, workers, candidate/state/path/time and response limits. Response rows do not bound computation or prove coverage.

Player choice displays name, position, NFL-team ID and fantasy ownership; raw IDs remain in advanced compatibility/submitted payloads. Outgoing requester, incoming counterparty and unowned acquisition pools are distinct. Roster assignments establish ownership; canonical FREEAGENT/WAIVERS then qualify unowned acquisition records, while ONTEAM cannot replace roster authority. Counterparty/position scopes allow all/one/several.

Each directional scope distinguishes All eligible, Include only selected and All except selected. Empty include-only is an invalid empty universe, never implicitly all. Team/counterparty/position/snapshot changes clear incompatible choices; family changes remove incompatible orderings. Native scopes expand to sorted explicit IDs before unchanged API submission. Populated legacy explicit-ID fields retain their compatibility precedence. Preview counts describe declared pools, not guaranteed exhaustive completion. Backend validates analytical rules/admission.

### Monitor, cancel and reopen

Polling continues while any discovered snapshot run is nonterminal, even when the selected run is terminal. Selection clears prior progress; version/identity guards isolate late progress and pending submissions. Transient errors back off/retry without claiming work stopped. Snapshot changes clear snapshot-specific state/observation and warn accepted work may continue.

The timeline uses backend status and `started_at_utc`. Queued/Running are active, `cancel_requested` is pending intent; Completed alone is successful terminal execution. Cancelled/Failed/Interrupted remain distinct unsuccessful outcomes. Text/icons/badges supplement color. Progress is actual stages/counters, elapsed time, coverage/precision/ranking and stop reason; baseline/manual updates are coarse. No inferred percentage or ETA.

Cancellation requires backend acknowledgement and is cooperative; committed completion can win. Terminal deletion is separately confirmed by identity. History searches/filters snapshot/type/status and shows expiry. The **browser requests the newest 50 records**, then filters locally, not complete lifetime history or a server snapshot query. API list capacity can be larger; 50 is the current browser choice.

Completed runs navigate by explicit preferred run ID and matching snapshot: baseline → Overview, search → Explorer, manual → Trade Lab. Viewers independently validate provenance. Expired/deleted results stay unavailable. Export is **retrieved run metadata JSON only**, labeled scope/timestamp units/snapshot/checksum/run, not full candidate/state universes or saved request configuration. Numerical checkpoints are separate from interrupted application jobs and unsupported HTTP resume.

## Team Overview

**My Team → Team Overview** reads manager options for the active snapshot. It remembers a confirmed manager/team choice locally for each league and season and revalidates that choice when the snapshot changes. A manager selection changes the displayed roster and observed team record. The analytical snapshot and run state stay separate. Shared owners with a confirmed manager key are independently selectable. Without an explicit or remembered choice, the league-wide context has no default manager.

Home leads with the selected team, current matchup, source freshness, verified weekly lineup guidance and exact saved acquisition links. When a different viewing period is selected, the matchup follows that period. Standings and points retain the saved snapshot period, and the championship outlook retains the eligible shared forecast and its labeled source. Matchup scores require reconciled evidence. A deterministic pregame score projection requires the same snapshot and pairing, complete projection inputs and a supported fully unplayed single week. Saved acquisition links are limited to current-snapshot results attributed to the selected team. They open retained evidence, with its coverage and uncertainty, and do not imply a current recommendation. Older evidence remains accessible in Saved Analyses. The shared forecast separately labels source, run completion and precision.

Home follows the viewing matchup period when one is selected and labels past, current and upcoming pairings. Home, My Team, League Overview and Matchups use the same validated reconciled score read for the active snapshot. Reconciled scores belong to their saved period. Current pregame lineup guidance and matchup estimates are withheld in other periods. Home and My Team can reuse a compatible deterministic season projection explicitly prepared in Playoff Race. Opening either page does not request a season projection. My Team automatically checks the same deterministic saved lineup endpoint for the current period. A blocked or unrequested check is disclosed separately from a successful comparison.

My Team Performance reports the observed standings average per recorded matchup, and extrema and recent average from reconciled regular-season results. The score chart, results timeline and table use the same reconciled games. Multiweek matchups contribute their combined score once. Ties and partial coverage are labeled. These are descriptive results. Historical lineup efficiency and new predictive analytics remain separately gated.

My Team keeps Lineup, Rest of Season and Performance views. Lineup groups source assignments by configured starters, bench and IR. The verified weekly lineup decision shows the projected totals, starter changes and a single recommended table when a points gain is supported. An optimal saved lineup does not repeat the roster. Guidance requires verified pregame permission and a complete legal solution. Locked, unresolved and unsupported cases disclose the limitation. The weekly lineup response may include verified saved bench projections and source-backed NFL game context. Rest of Season shows the existing deterministic projection where complete and snapshot-aligned, with confirmed pairings, saved byes, conditional postseason context and observed composition available independently. The projection-aligned deterministic endpoint retains ordinary initial roster capacity. A verified overflow permission from the official Monte Carlo forecast, observed-lineup projection or standalone acquisition search is scoped to that workflow. Performance summarizes saved regular-season standings and reconciled matchup results, including a combined total for each multiweek matchup. No ESPN lineup or roster change is submitted.

## Season Archive

When the header has a manager selected for the archive's league, the selected season shows that manager's archived team, final rank and regular-season record for a unique mapping. Missing or ambiguous team mappings are shown above the full standings.

Season Archive reads completed CGL history independently of analytical snapshot selection. Its Overview shows the verified champion, the saved final when it matches the champion, deterministic regular-season leaders with ties, and the matched manager-season summary. The season browser lists completed years, verified field size and champions. Standings separate archived finish, playoff seed and regular-season W-L-T and scoring totals; unavailable seeds remain explicit. Playoffs uses saved championship rounds and exact pairings with a table alternative. The archive does not provide an advancement graph. Weekly results keep multiweek totals intact, preserve byes and ties, and limit high-score and closest-margin comparisons to the chosen period or single-week games when viewing all periods. A result is eligible for display and scoring highlights only if both finite scores agree with the saved winner or tie. Inconsistent results withhold the scores and outcome, and an inconsistent final cannot supply champion-final or runner-up evidence. Byes and unresolved matchups are excluded from comparisons. My Season joins only by stable manager ID under the matching league, preserves year-specific names and identifies shared team results. Missing or ambiguous mappings withhold personal summaries. Replay requires separately retained as-of evidence.

The selector defaults to the latest completed entry. Missing configuration, empty history, failed retrieval and unavailable seasons have distinct messages. Year URLs such as `/history/seasons/2025` open Overview; view and matchup paths such as `/history/seasons/2025/playoffs/42` keep the selected season and saved matchup identity through Back, Forward and reload. Drilldown resolves IDs only within the selected year and competition. The historical source disclosure shows the archive revision and digest. Navigation leaves active league, manager, snapshot and viewing week intact and uses read-only evidence.

## Records & Leaderboards

Record Book opens at `/history/records` with all validated completed seasons. Overview, Leaderboards, Manager Careers, Championships, Head-to-Head and Records share the independent season selection. The URL preserves the view and year. Record scope is kept during the browser session. Managers are selected locally for historical comparison without changing the shell perspective. Home, League Overview and Playoff Race offer history navigation.

Leaderboards rank raw regular-season wins and points for over eligible team-seasons. Eligibility uses recorded W-L-T and the chosen minimum games. Equal values share a rank, the next rank skips occupied places, and the first five ranks include boundary ties. The year filter reranks within the selected year. Records shows tied high scores and largest winning margins separately for regular-season single-week matchups, championship single-week matchups and combined championship series of each length. The count of saved settled matchups does not measure completeness. Regular-season matchup records require reconciliation across the covered season standings and are withheld when evidence is incomplete or inconsistent. Championship scoring leaders cover verified saved championship matchups and do not establish full bracket coverage. Season totals are not normalized across rule or schedule eras. Each row links to the season standings or exact settled matchup.

Manager Careers uses stable IDs with verified season memberships and historical team names. Shared teams retain their team results without individual career credit. Head-to-Head resolves both managers independently within a season, requires distinct teams, and labels shared-team meetings. Exact settled games remain inspectable where identified, while combined regular-season W-L-T requires unambiguous exclusive memberships and reconciled records for the covered matchups. Championship results remain separately labeled. The archive revision, digest and season coverage accompany the views. See the [migration inventory](CGL_FEATURE_INVENTORY.md#package-6-source-recheck-and-parity-disposition) for the separately gated public parity and unimplemented categories.


## Settings

Settings provides browser-local startup preferences for a saved league/season and a verified manager on a specific team. The shell's active choices are the eligible input for opting in. Saving or clearing a default leaves the active workspace and configured ESPN refresh target unchanged. On startup a valid saved league/season preference uses its newest saved snapshot. Otherwise the existing remembered choice and configured profile fallback apply. The manager default must uniquely resolve by manager and team identity in that league/season; if it does not, the existing remembered perspective and verified local default apply. Browser-local preferences are neither synchronized nor authorization.

The Settings workspace distinguishes local service reachability, the configured ESPN target and its last successful check, the selected snapshot's retrieval time and whether newer saved evidence is present, and the status and precision of an eligible retained forecast. An earlier compatible run retains its own source identity and exact link. Imported rules are read-only snapshot facts; unavailable inputs remain explicit. Saved snapshot browsing, archive, records, retained runs and the existing manual refresh review are linked without automatic submissions. Credentials, backend configuration, automation policy and destructive operations stay outside Settings.

Settings discloses Advanced Tools progressively. Simulation Center and the existing advanced action search retain their explicit configuration and submission controls. The Command Center shortcut opens its disclosure at `/league/playoff-race/command-center`. Run Monitor opens `/tools/simulation/monitor`, with an optional retained run ID in the path. It scopes the selected run to the active snapshot, keeps analysis configuration behind a disclosure, and opens baseline results at the exact retained evidence route. Opening these destinations reads evidence and does not initiate refresh, submit, cancel or delete operations. An exact run URL uses a run lookup independent of the bounded history list. Missing, expired, incompatible and other-snapshot runs show an unavailable state without selecting another run. Command Center links a compatible retained result by its exact run ID. The browser Back action restores the Settings trigger, and refresh-dialog keyboard focus returns to its invoking control on close. Maintainer procedures remain in the [operator guide](USER_GUIDE.md#safe-shutdown-and-recovery).

## Accessibility and responsive behavior

Exact text/accessibility labels accompany graphics; status cannot rely on color. Use native keyboard controls, visible focus, skip navigation, semantic headings and explicit loading/error/empty states. The placement matrix has a semantic table and narrow-screen local scroll rather than page overflow. Charts/detail collapse, Explorer links View selected path, paired rosters stack without dragging. Dark/light tokens and reduced-motion CSS support accessible contrast and motion.

Shell navigation/context drawers implement modal focus entry/wrapping, inert analytical background, Escape closure and trigger restoration. Do not generalize that tested guarantee to all panels: refresh declares dialog semantics but lacks equivalent tested focus containment. That accessibility review remains under [Interface and Action UX](BACKLOG.md#interface-and-action-ux), not a claim of full compliance.

Axe/component tests supplement manual keyboard, screen-reader, contrast, responsive and usability review. Synthetic league sizes demonstrate configurable rendering, not universal live compatibility. No new browser/accessibility certification is implied here.

## Limitations and future work

See [README](../README.md#current-capabilities) for availability and [BACKLOG dispositions](BACKLOG.md#interface-and-action-ux) for follow-up. Contextual-help glossary, denominator-backed progress bars and runtime estimation remain unimplemented; estimates would need approved current-hardware evidence and uncertainty, not old timings or stage-name inference. League Insights, Weekly Deep Dive and scenario comparison are deferred.

Visual/trade/waiver improvements remain exploratory under Interface and Action UX. Helper consolidation and possible virtualization require scoped evidence/approval under Frontend Contract and Helper Consolidation; cleanup does not authorize a redesign. Approved undelivered query/benchmark/analytical obligations remain in their owning domains and BACKLOG.

Current-state navigation is a separately gated proposal: automatically determine the current simulation boundary, make the latest validated refresh primary, reconsider routine historical snapshot/earlier-refresh browsing, and compare analyses from the same current snapshot without presenting outdated advice as current. Review source authority, unsupported boundaries, request/snapshot isolation and compatibility first. This does not authorize changes to storage, historical APIs or simulation permissions; internal provenance, numerical evidence and recovery data remain justified.

Refresh-modal accessibility also needs review: source inspection finds dialog semantics without the shell drawer's focus-containment/background-inert helper. Current component tests do not certify equivalent keyboard behavior. Confirm with authorized accessibility review, then scope keyboard/Escape/restore/background regressions. Help/progress/runtime and scenario-comparison work above likewise needs explicit scope, numerical definitions and supported progress denominators; runtime estimates follow [validation requirements](VALIDATION.md#execution-benchmark-and-scope).

## Source, tests and visual evidence

| Source / existing tests | Contract |
|---|---|
| [App](../frontend/src/App.tsx) / [tests](../frontend/src/App.test.tsx), [refresh](../frontend/src/LeagueRefresh.tsx) | Shell/snapshot races, preferences, drawer focus, refresh identity/publication/observation. |
| [Overview](../frontend/src/LeagueOverview.tsx) / [tests](../frontend/src/LeagueOverview.test.tsx) | Retained baseline selection, percentages/intervals/placements, null/incomplete/precision states and late responses. |
| [Explorer](../frontend/src/OpportunityExplorer.tsx) / [tests](../frontend/src/OpportunityExplorer.test.tsx) | Server paging/filtering, unresolved ranking, shared path/state evidence, comparison and isolation. |
| [Trade Lab](../frontend/src/TradeLab.tsx) / [tests](../frontend/src/TradeLab.test.tsx) | Replay/edit invariants, revisions, pins/settings, intentional evaluation, retained identity and completion/lineups. |
| [Simulation Center](../frontend/src/SimulationCenter.tsx) / [tests](../frontend/src/SimulationCenter.test.tsx) | Preset units, native/legacy scopes, preflight, lifecycle races, active runs, history/navigation. |
| [Styles](../frontend/src/styles.css), [client](../frontend/src/lib/api.ts), [DTOs](../frontend/src/types/api.ts) | Themes/responsive/motion and consumed public shape. Backend tests remain the numerical/API oracle. |

[CONTRIBUTING](../CONTRIBUTING.md#tier-1-fast-local-checks) owns current verification commands and side effects. Synthetic fixtures establish **Verified by tests**, not live ESPN or actual-browser evidence.

Selected visual references: [precision-qualified Overview](images/m7-2/league-analytics-precision-limited-dark-1440x1100.png), [shared-path comparison](images/m7-3/opportunity-comparison-dark-1440x1100.png), [edit-in-place](images/m7-4/trade-lab-edit-in-place-dark-1440x1200.png), [cancellation pending](images/m7-5/simulation-center-cancellation-requested-dark-1440x1200.png). These are **historical sanitized implementation captures**, not current live output or new screenshots. Source/tests determine current behavior. Superseded shell/spatial prototype captures remain recoverable through Git history. Retained screenshots and current capture tools do not prove current accuracy.

### Offline draft research

The existing mock-draft workspace includes supplied preseason research,
search and position filters, supplied-rank/points sorting, selected-player
comparison and manual notes. Source, scoring, season, horizon and supplied
UTC as-of identity stay visible. Unavailable projections/ranks and
unverified freshness are explicit. Static positional replacement references
require complete configured-pool position evidence, complete finite scores
in the selected position and an explicit one-based rank and roster assumption.
Pinning a target updates only the existing shortlist; a pick still requires
Record pick. The board, research and notes are browser-local and included
in the validated session backup. See [operating instructions](USER_GUIDE.md#offline-mock-draft)
and [draft readiness](BACKLOG.md#draft-and-preseason-readiness) for remaining
official rules, preseason inputs, recommendation and handoff acceptance.

The rules-aware draft view extends the same board with explicit configuration
identity and revision, keeper occupancy, ordered stable pick ownership and
source-separated research. The candidate comparison is deliberately triggered
for one selected team, one available player and a matching projection source;
editing the session or selection clears prior comparison visibility. Present
current starter contribution, roster capacity and scarcity independently of
complete-roster replacement. Use unavailable states for missing or incompatible
evidence and structural-only comparisons. No automatic pick recommendation or
official draft authority is inferred.

The rules-aware draft workspace provides explicit next-pick guidance. Show
selected current and next owned pick, source, objective, declared screens,
conditional policies, separate metrics, candidate coverage and resource
status. Present resolved and incomplete values distinctly, including
explicit lower and upper bounds and descriptive differences of observed
values. Expand deterministic pick sequences. Clear stale guidance when
inputs change, allow cooperative cancellation, and retain only completed
local work. The existing shortlist and staging controls preserve explicit
pick confirmation. No passive analysis, network writes or draft forecasting
probabilities. [Operating instructions](USER_GUIDE.md#next-pick-guidance).

The draft-to-season handoff view displays exact selected saved-source identity,
operator-supplied mappings and temporal lineage, team-level reconciliation
and independent preseason compatibility. Unresolved ownership or authority
blocks handoff eligibility. The downloadable receipt remains private;
explicit navigation to the unchanged selected snapshot rechecks eligibility
and uses existing Home/My Team routes. [Operator procedure](USER_GUIDE.md#draft-to-season-roster-handoff).
