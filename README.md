# FantasyOS

**Manage Smarter. Win More.**

FantasyOS is a local web application for ESPN fantasy football managers who want to understand league-wide season outcomes and compare hypothetical roster changes. It preserves immutable league snapshots, projects the remaining season, and compares hypothetical actions. Optional Monte Carlo comparisons use matched player-week draws.

ESPN access is **read-only**. War Room **never submits real transactions**, predicts manager acceptance or estimates waiver-claim success.

## Current capabilities

The local WR-027 [Season Archive](docs/INTERFACE.md#season-archive) can display completed CGL history from an explicitly configured backend archive.
The local [Team Overview](docs/INTERFACE.md#team-overview) uses a configured CGL manager crosswalk to show a selected manager's observed team and roster.
The local [Home Dashboard](docs/INTERFACE.md#dashboard) uses the same manager selection to highlight the team's record, standing and current matchup.
The [League Matchups](docs/INTERFACE.md#league-matchups) scoreboard shows source-reconciled regular-season scores and scheduled pairings for the active snapshot.

New application simulations use the provisional mandatory marginal-lineup
acquisition and full-horizon drop policy. The policy uses the shared scoring,
postseason and statistical machinery. Its modeled drop and waiver rules apply
to simulations. See the [roster execution contract](docs/TECHNICAL_REFERENCE.md#automatic-roster-execution).

Deterministic analysis shows one projected season under ESPN projections and the configured league rules. Sampled decision analysis uses **expected championship probability**, evaluated for every manager, as its default objective. Paired season analysis measures downstream qualification, seeding, waiver competition and placement consequences; the published aggregate outputs are a documented subset of the broader [required output contract](docs/VALIDATION.md#release-acceptance-remains-pending). Secondary objectives remain future scope. War Room converts ESPN means into uncertain league seasons; it does not initially aim to outperform those player-mean forecasts. ESPN is the sole initial projection source. Another source requires demonstrated incremental value and independent approval as a versioned official model, not an automatic missing-data fallback.

Navigation gives direct access to Home, My Team, Transactions, League Overview, Matchups, Playoff Race, Season Archive, Record Book and Settings.

| Availability | What you can use |
|---|---|
| Application | Latest configured-league data, optional authorized startup refresh and secondary saved-snapshot selection; Home readiness and automatic projected season, with League Overview details and retained probability estimates in Playoff Race; Trade Lab projected trade comparisons and optional matched Monte Carlo; Opportunity Explorer bounded projected trade discovery and retained sampled searches; Simulation Center bounded baseline/action execution, cancellation and retained history. |
| Current-week analysis and engine interfaces | Verified final actuals stay fixed. In-progress starters use the ESPN projected final directly in deterministic runs or as the input to the existing unconditional full-game draw in Monte Carlo. A draw can fall below actual-so-far. Observed lineups and verified standings/carry are required. Verified trades apply at their effective boundaries. Missing starter evidence, ambiguous permissions, and unsupported matchup history block execution. Arbitrary partial companions remain engine-only. |
| Provisional / evidence-limited | The application uses the provisional Normal outcome model; an empirical research path is engine-only. Sampling intervals quantify Monte Carlo uncertainty, not model error. Historical returned ESPN projections do not prove authenticated pregame vintages. Live observations are bounded to documented retrievals, not universal ESPN guarantees. |
| Unsupported / deferred | Unrestricted live-to-partial translation, conditional in-game distributions, current-week transaction/lineup advice, automatic injury forecasts, a joint-score model, Weekly Deep Dive, League Insights, application-level job resume, public hosting and accounts. A backlog proposal does not authorize implementation or new modeling assumptions. |

Ordinary V1 simulation requires a verified safe whole-week boundary. An explicit override or later unplayed games cannot bypass unresolved matchup-period membership, preceding contributions or standings evidence. NFL completion or score presence alone does not prove participation, fantasy settlement or stat-correction finality. Validated configuration determines league behavior; unknown rules and permissions fail closed.

Canonical snapshots preserve source provenance and historical schema reads without rewriting bytes/IDs. Read compatibility does not guarantee every consumer capability. Missing projections, explicit ESPN zeros and policy-imputed zeros remain distinct; the approved deterministic-zero correction preserves nonmissing draws while distinguishing numerical policy identity. See [data contracts](docs/DATA.md#canonical-validation-and-serialization) and [outcome models](docs/METHODOLOGY.md#player-outcome-generation-and-assumptions).

## Limitations and release status

War Room is **not formally released**. Accepted engine/workspace implementation does not constitute release approval. **M8.4 release disposition remains pending**, including follow-up review and current clean-machine acceptance under [Release Acceptance](docs/BACKLOG.md#release-acceptance).

Exact valuation and action search can be expensive. A completed run can miss precision targets; incomplete paths/capabilities, candidate/evaluation coverage and unresolved rankings remain visible. A top displayed candidate need not be globally best or executable. Numerical checkpoint/resume exists; interrupted application jobs are classified, not automatically resumed. Active batches or synchronous ESPN calls can outlive cooperative shutdown waits; recovery requires authenticated launcher ownership.

The service binds to loopback on a trusted local machine. Host/Origin checks are not remote authentication or isolation from other local processes. Public proxies, port forwarding and untrusted shared-machine deployment are unsupported. Keep credentials, rule files, databases/sidecars, logs, research and user results private and out of Git.

## Start here

- [User guide](docs/USER_GUIDE.md): install, configure, select validated data, run analyses, interpret results and shut down safely. Installation/startup needs no ESPN credentials; retrieval requires authorized access. Tested versions and unresolved Node Toolchain Compatibility setup limitations are recorded there.
- [Interface](docs/INTERFACE.md): product design, workspace interactions, visual hierarchy, responsive behavior and accessibility standards, with implemented behavior and remaining acceptance distinguished.
- [Contributing](CONTRIBUTING.md): branch/fork collaboration, developer setup, verification and independent PR review. [AGENTS](AGENTS.md) defines standing engineering and evidence rules.
- [Backlog](docs/BACKLOG.md): outstanding work, priorities, status and links to evidence/approval gates; a proposal is not implementation authorization.

The [FantasyOS Master Plan](docs/MASTER_PLAN.md) describes the 2027 product direction and private beta milestone.

## Understand the system

- [Methodology](docs/METHODOLOGY.md): analytical framework, player outcomes, season/transaction/partial-week mechanics, Monte Carlo/inference and hypothetical decision ranking.
- [Data](docs/DATA.md): ESPN field interpretation, provenance, canonical validation, source permissions and immutable publication. The [offline M0 verifier](docs/DATA.md#m0-consumer-dependency) checks evidence roles and diagnostic availability, not current live readiness.
- [Validation](docs/VALIDATION.md): what independent tests and retained research establish, what remains unverified, and scientific/decision/release gates. Fixtures prove code behavior, not live ESPN semantics.
- [Technical reference](docs/TECHNICAL_REFERENCE.md): start at the [architecture map](docs/TECHNICAL_REFERENCE.md#system-architecture-and-integration-map), then follow executable source/model/state, API/query, deterministic/partial, worker/checkpoint, persistence/recovery and frontend contracts.

These ten documents form the permanent reference set. [AGENTS governance](AGENTS.md#authority-and-precedence) defines ownership/precedence; [CONTRIBUTING](CONTRIBUTING.md#documentation-maintenance) explains maintenance. Git commits and reviewed PRs retain development history. Immutable source and numerical compatibility evidence is linked from its owning domain; historical acceptance is not current release approval.
