# CGL feature and migration inventory

Phase 0 compares the Record Book at `e5a63e7` with War Room at `0f27de6`. The proposed destinations follow the [six-group product plan](CGL_PRODUCT_PLAN.md#6-target-information-architecture). The checks below are migration acceptance criteria. Source inspection does not establish live ESPN behavior or historical parity.


The [2027 draft companion](MASTER_PLAN.md#draft-and-preseason-companion)
covers current draft preparation, supervised pick tracking and roster
handoff. Its launch work does not close historical draft parity,
migration or existing public share-link obligations.

## Record Book

| Current view | Proposed destination | Migration check |
|---|---|---|
| Overview | Home summaries and League Overview | Link current summaries to canonical facts and historical highlights to the archive. Display the applicable as-of dates. |
| 2026 Live | League Matchups and League Overview | Compare a settled week to published results. Distinguish upcoming, unverified and final matchups. |
| Standings | League → Standings & Power; completed standings in History | Reconcile W/L/T, points, seed and final rank independently. Use War Room's snapshot for current facts and the archive for settled seasons. |
| Playoff Odds | League → Playoff Race, using War Room | Check that the local app uses retained War Room runs. Keep the standalone public forecast and existing links operational during migration. |
| Champions | History → Season Archive, with a League Overview link | Reconcile award, final rank and championship result. Preserve runner-up and title series evidence. |
| Seasons | History → Season Archive | Compare settled matchups, scores, ties, byes and multiweek series using season-specific rules. |
| Records | History → Records & Leaderboards | Verify examples of weekly, season and career records, source links, filters and shared records. |
| Managers | League → Teams & Managers, Career context | Verify team-season and manager identity through one rename and one shared team. Preserve season-specific display names. |
| Head-to-Head | History → Head-to-Head & Rivalries | Recompute selected W/L/T, streak and playoff examples from settled matchups and manager identities. |
| Drafts | History → Draft History, linked from Season Archive | Reconcile one complete draft board, pick order and season/team/manager joins. Surface missing associations. |
| League Analytics | League → Standings & Power and historical comparisons | Verify all-play, expected wins, schedule luck, schedule swap and power rankings against hand-checkable fixtures and published outputs. Use comparable time windows. |
| Moves That Mattered | History, with retrospective links from League Activity | Preserve editorial copy, supporting transaction IDs, ownership stints and starter contributions. Verify multi-season filtering and source coverage. |

The Record Book consumes two generated build-time datasets. `core_history.json` supplies published history, metrics and stories. `playoff_forecast.json` supplies the public forecast. Its ESPN retrieval, history build and static deployment remain independently recoverable during migration. The history dataset marks 2024 and 2025 complete and 2026 partial. Official CGL statistics begin in 2024. League Legend remains editorial. Preserve public fragment links until the compatibility plan is accepted. [Record Book repository](https://github.com/cjkelley01/CGL-Record-Book/tree/e5a63e7) · [Pipeline structure](https://github.com/cjkelley01/CGL-Record-Book/blob/e5a63e7/docs/repository-structure.md) · [Moves methodology](https://github.com/cjkelley01/CGL-Record-Book/blob/e5a63e7/docs/moves-that-mattered.md)

## War Room

| Current capability | Proposed destination | Migration check |
|---|---|---|
| Manual refresh, authorized opt-in startup refresh, latest configured-league snapshot and saved snapshot selection | Shared shell and Tools → Data & Model Center | Verify publication and saved-snapshot access. Changing manager perspective or archive year must preserve deliberate analytical snapshot selection. |
| League Overview and retained baseline results | League Overview for observed facts; League → Playoff Race for forecast detail | Reopen the same run and verify snapshot, displayed probabilities, coverage and uncertainty. Show an unavailable state when there is no applicable run. |
| Opportunity Explorer | Players & Moves → Waiver Wire and Trade Center → Trade Finder | Preserve candidate/state links, all-team impact, coverage and unresolved rankings. Keep execution feasibility distinct from modeled value. |
| Trade Lab, including supported effective-dated scenarios | Players & Moves → Trade Center → Trade Builder and Evaluator | Exercise structural and timed plans. Preserve eligibility, snapshot/run identity and retained results. Acceptance and waiver-claim probabilities remain outside supported outputs. |
| Simulation Center and retained runs | Tools → Simulation Center | Verify submission, progress, cancellation and reopen. Preserve admission, storage and retention boundaries. |
| Source-bound current-week Stage A and engine lineup or transaction interfaces | Existing analysis; future My Team or Players & Moves views where approved | Preserve completed/unstarted evidence checks. Active games and ambiguous permissions fail closed. Current-week advice has separate gates. |
| League Insights placeholder | Reconsider in navigation design | Give replacement views a defined purpose and source. Preserve existing supported routes. |
| Source, model, coverage and settings context | Tools → Data & Model Center and contextual evidence | Verify run identity, displayed units, nulls and evidence labels. Keep private inputs and raw source payloads outside the browser. |

Canonical snapshots own current league facts. Retained War Room simulations own local forward-looking outputs. Stage A capability does not establish broad live-game or current-week advice support. [Current capabilities](../README.md#current-capabilities) · [Interface](INTERFACE.md) · [Current-week input](TECHNICAL_REFERENCE.md#source-bound-current-week-application-input) · [Timed Trade Lab](TECHNICAL_REFERENCE.md#effective-dated-trade-lab-execution)

## Phase 0 handoff

- **Data and identity:** Specify source precedence, stable IDs, public/private classification, and rejection of missing or ambiguous joins. Reconcile 2025 first, use 2024 for year switching and use partial 2026 as a negative test for archive finality.
- **Navigation and League Overview:** Use the six product groups, static desktop sidebar and mobile menu. Walk through current results, the applicable forecast, and a past championship. Resolve page ownership and public link compatibility before committing to routes.
- **Forecasts:** War Room supplies all forecasts for the local app. A comparison for future public replacement is a separately scoped decision. The existing public Record Book stays operational in the meantime.
- **Recurring history:** Use a versioned local archive for discovery. Month-to-month updates, rollover and corrections remain a [separate follow-up](BACKLOG.md#cgl-integration-follow-up).

This inventory records source inspection. Historical row reconciliation, identity validation and the combined interface still need acceptance on their owning work items.

## Package 6 source recheck and parity disposition

Source inspection compared [public CGL Record Book at e0be58e](https://github.com/cjkelley01/CGL-Record-Book/tree/e0be58e499d1743826a444e7c24ccb3898a84421) and [integrated War Room at 4b277ac](https://github.com/tdkelley2001/fantasy_football/tree/4b277ac85c8acf4b5b4eb78263fa1b70296f3e33). The public navigation, feature components, generated asset schemas and historical reader establish available fields and behavior. They do not establish parity. The pinned public history lists 2024 and 2025 as complete with 12 teams each and 2026 as partial with 14 teams. Official calculations begin in 2024. Keep earlier League Legend material as editorial history.

| Public feature | Existing capability and Package 6 disposition |
|---|---|
| Overview | Current summary and historic highlights. Keep current facts in Home and League Overview and settled highlights in Archive/Record Book with exact year/source links. Editorial highlights remain public until covered. |
| 2026 Live | Current standings, week scores and storylines. Package 5 covers supported saved results and context; public live and narrative coverage remains in place. |
| Standings | Regular record, points and playoff qualification context. Preserve current snapshot authority and archived finish versus seed. The 2024 and 2025 final placements, playoff seeds and regular-season team totals are verified local replacements for those fields. Current and partial-season standings remain independently scoped. |
| Playoff Odds | Saved qualification, bye, finalist and title probabilities. Preserve public forecast independently. Integrated Playoff Race uses eligible War Room evidence; unapproved bye/finalist outputs and forecast migration remain gated. |
| Champions | Champion and title context with season and manager links. Verified local replacement for both completed-season champions, title-game pairings and combined final scores. Public honors, editorial detail and uncovered title-series fields remain public-only. |
| Seasons | Final standings, brackets, weekly results, season awards and storylines. Verified local replacement for completed-season standings, exact settled results and saved championship rounds. Bracket routing, raw weekly and lineup coverage, awards and stories remain public-only or need additional evidence. |
| Records | Regular-season, championship-playoff and multiweek series records; career wins/scoring, season leaders and streaks. Verified local replacement for completed-season wins and points leaders, including rank ties and links to source standings. Matchup extrema use the covered population and stated period unit. Career totals, streaks, unsupported record categories and consolation policy remain separately gated. |
| Managers | Profiles, season histories, records by opponent and links from season-era team names. Verified local replacement for season-by-season teams and renamed memberships within covered years. Public shared-team links currently choose the first listed owner. Local history preserves mapped membership without awarding individual credit for shared achievements. Broader career aggregates remain gated. |
| Head-to-Head | Rivalry comparison, complete meetings, playoff meetings and streak context. Verified local replacement for exact settled meetings on shared completed seasons with two uniquely mapped teams. Local totals require reconciled evidence and exclusive attribution. Public broader-period totals and advanced rivalry statistics remain separate. |
| Drafts | Season draft board, team draft history and franchise favorites. Keep public links until an approved provenance-preserving draft/pick and ownership contract is implemented and reconciled. |
| League Analytics | All-play and expected wins, schedule difficulty/luck and schedule swaps, relative power rankings. Preserve as public capabilities; Package 5 observed rankings are a different supported view. Do not promote public formulas without the existing methodology gates. |
| Moves That Mattered | Editorial stories, season filters, recurring patterns and starter-point transaction impact generated from observed ownership and contribution. Keep public content and evidence recoverable. Exact historical transactions/lineups and comparison methodology remain gated. |

The public app's fragment filters include section, season, manager and two comparison IDs. Validate the existing share links, direct entry and navigation behavior before any redirect or replacement. Keep the pipeline, static site, current forecast asset and public links operational throughout local acceptance. The first local milestone closes only its reviewed supported scope.

Checkpoint B evidence compared the copied 2024 and 2025 archive to the pinned public dataset. For each season, all 12 team-season rows and all 91 regular-season and championship matchup/bye rows matched on the checked identity, standings, period, scores and result fields. This comparison covers the local reader's supported rows. It leaves independent approval of the public records conventions, individual shared-team attribution, draft and moves evidence, contextual public pages and migration/link compatibility open.

### Checkpoint C covered scope and link dispositions

- The completed-season wins and points-for peaks agree with the pinned public leaderboards. Both championships and final scores agree, and a representative renamed manager retains the same stable membership and season-era names. These examples supplement the 24 team-season and 182 matchup/bye row checks.
- The public Record Book includes partial 2026 results in some published records, including its current highest regular-season weekly score. FantasyOS's Record Book compares validated completed seasons (2024 and 2025). A different leader or value from the broader public scope is expected. This difference requires neither historical ingestion nor a change to the local completion boundary.
- Public share fragments retain the existing season, manager and head-to-head identifiers. The validated local equivalents use archive year and scoped matchup IDs for exact results, and stable IDs for historical comparison. Browser acceptance covered local deep links, Back/Forward, reload and source-context preservation. Public fragment redirects and replacement compatibility remain separately gated.
- Saved settled matchup counts describe the available rows. Regular-season matchup records require a complete reconciliation to covered standings. Championship scoring leaders describe the saved championship matchups, with multiweek lengths shown separately. Existing archive data does not establish full historical bracket coverage.
- Public-only views and pipeline stay operational, including partial-season coverage, editorial honors and stories, draft boards, moves, public forecasts and public-only records. Individual credit for shared teams, cross-era normalization, progression, replay, career aggregates and additional ingestion remain gated. This ledger records supported replacements for final review without closing WR-027 migration or release acceptance.
