# Data: ESPN evidence, canonical snapshots and storage

This reference owns source interpretation, canonical evidence/validation, temporal permission and immutable storage. [METHODOLOGY](METHODOLOGY.md) owns analytical use, [VALIDATION](VALIDATION.md) research evaluation/promotion evidence, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) executable interfaces and application persistence, and [USER_GUIDE](USER_GUIDE.md) operating procedures. Approved requirements and exact [BACKLOG](BACKLOG.md) obligations remain binding under [engineering governance](../AGENTS.md#authority-and-precedence).

D1–D6 separate raw observations, validated semantics and permission to execute. The M0 register binds substantive DATA/METHODOLOGY/VALIDATION/TECHNICAL_REFERENCE evidence homes under contract 3; publication or a source digest alone does not grant analytical capability.

- [Data lifecycle and source provenance](#data-lifecycle-and-source-provenance)
- [Source trust, coverage and research data](#source-trust-coverage-and-research-data)
- [Inputs, transformations and league-rule authority](#inputs-transformations-and-league-rule-authority)
- [Quality, canonical invariants and immutable publication](#quality-canonical-invariants-and-immutable-publication)
- [Current-week temporal evidence and permissions](#current-week-temporal-evidence-and-permissions)
- [Evidence-role register and verification references](#evidence-role-register-and-verification-references)

## Data lifecycle and source provenance

### Retrieval and provenance

Public leagues use no cookie pair; private leagues require both authorized ESPN_S2 and ESPN_SWID. Installation/startup is credential-free; retrieval is read-only network work. Never log/store cookies, tokens or authentication headers as provenance. League/team/player identities, raw responses, databases, research and detailed reports remain private. An explicit expected team count is an identity check, not a league-size template.

[espn_adapter.py](../src/fantasy_football/espn_adapter.py) separates sequential `retrieve_bundle()` from pure `translate_bundle()` and validation/reporting. `fetch_and_translate()` composes them; storage allocates publication identity. `CapturedResponse`, `PlayerPage` and `EspnSourceBundle` preserve role, endpoint/view, sanitized material parameters, offset/limit/week, retrieval UTC, deterministic parsed-payload SHA-256 and library context. These are parsed JSON representations, not HTTP wire bytes. No snapshot UUID is assigned during retrieval.

| Request | Authority / limitation |
|---|---|
| `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/segments/0/leagues/{league_id}`, views mTeam,mRoster,mMatchup,mSettings,mStandings | Initial league/settings/roster/standings/schedule authority; final request reconciles mutable state. Raw mappings bypass convenience-object transformations. |
| Same league endpoint, `kona_player_info`, explicit scoringPeriodId and paginated x-fantasy-filter | Current week owns player identity/ownership/status. Each future week supplies matching projections, never future ownership. Status filters include FREEAGENT, ONTEAM and WAIVERS; no independently known player-universe total. |
| Season endpoint `.../seasons/{season}`, `proTeamSchedules_wl` | NFL IDs, byeWeek and per-week games/date/statsOfficial. Not a fantasy settlement source. |
| `https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard` | Current event status joined by exact ESPN game ID; season dates/seasontype/week are explicit. Does not grant lineup/transaction permissions. |
| Historical league view `kona_playercard` | Bounded current-response comparison only; not a replacement for week-specific future projections or an authenticated vintage archive. |

Every pool series starts at offset 0, advances by limit, rejects oversized/duplicate/overlapping pages and ends on a short page (including an empty terminal page after an exact multiple). Retrieval's bounded page safety limit fails rather than returning a truncated universe. Every future week must match the current universe; identity/eligibility/protection reconcile. Final league comparison requires unchanged ownership/slots, W/L/T, PF/PA, seeds and priority. This catches specified changes across the retrieval interval, not transactional ESPN isolation or every possible settings change. No timestamp can prove settlement.

Default retry policy allows at most two retries after the initial request for connection/timeouts and supported HTTP 5xx errors. Auth/invalid league, malformed data, identity/ownership contradiction, incomplete pagination and validation errors are not retried. Request-context errors identify role/week/page without credentials. The separate public scoreboard uses a bounded HTTP timeout; synchronous espn-api operations do not provide universal in-flight cancellation. Application bounded shutdown is a separate contract.

## Source trust, coverage and research data

### Evidence vocabulary

**Verified live** means the field/relationship was observed in the identified authorized retrieval, not universally guaranteed. **Verified by tests** establishes parser/normalization behavior on synthetic/sanitized fixtures. **Unverified** needs evidence; **Unsupported** is unavailable/unsafe in the investigated source or consumer. Approved policy is not an ESPN evidence class. Rule interpretation statuses (`understood`, `unverified`, `unsupported`, `missing`) and research evidence enums serve different purposes; do not equate understood fixture configuration with live proof.

### CGL archive and manager identity

The CGL historical adapter and identity evidence are tracked in the [CGL identity and data authority proposal](CGL_DATA_IDENTITY_PROPOSAL.md). Current ESPN observations, completed historical records and versioned forecast artifacts retain separate source authority. Cross-season views join through verified league, season, team and manager keys, preserve additional owner memberships when known, and show unresolved mappings explicitly. Keep ESPN member IDs and the crosswalk private. The [archive acceptance gate](CGL_DATA_IDENTITY_PROPOSAL.md#phase-1-adapter-acceptance) preserves publication hashes, historical joins and incomplete-season checks pending full transfer and review.

### Research source trust

Historical ESPN weekly projections are treated as game-time projections for modeling and evaluation, although their exact pregame publication timestamps cannot be independently verified.

The approved benchmark assumption does not require authenticated pregame collection. Keep existing raw and temporal evidence labels. Apply the assumption only to eligible historical ESPN weekly pairs. Earlier prediction cutoffs, forecast vintages and other horizons need separate supported inputs. The manifest gate below applies when claiming authenticated timing.

Historical retrieval supplies what ESPN returns now, not proof of what a manager could know before a game. [research evidence's exact capture gate](DATA.md#research-source-trust) requires an externally provisioned manifest identity, retained exact payload bytes, capture strictly before the observation period, and identical player/season/week/projection/position/NFL-team rows. A source ID or caller-created hash alone cannot authenticate a row. Actuals need separate post-period source context. Authenticated row binding does not establish participation, a complete universe, unchanged historical scoring or scientific representativeness.

[Coverage and leakage](VALIDATION.md#temporal-evaluation-and-support) keeps raw missing, explicit zero and policy-imputed zero separate. Missing-policy zero is not a forecast/error pair; a genuine ESPN zero can be. The dataset's source evidence label and temporal-provenance enum are independent of both numerical policy and model approval. Historical pairs remain unverified pregame; prospective capture requires independent operational trust provisioning, not just the tested validator. [Empirical validity](VALIDATION.md#empirical-validity) explains evaluation and promotion limits; [Research source and dataset interfaces](TECHNICAL_REFERENCE.md#research-source-and-dataset-interfaces) records the typed interfaces.

Coverage is computed from selected player-week rows, not caller totals: report raw projections, actuals, structural pairs, authenticated versus unverified pairs, missing forecasts, explicit zeros and disclosed policy imputation by season/week, raw position and descriptive projection bands. These audit bands are not universal thresholds or approved model strata. Weekly source-1/split-1 forecasts and source-0/split-1 actuals remain separate; period-zero totals are not weekly observations. Duplicate/wrong-context/nonfinite records and inconsistent scoring signatures reject rather than manufacture pairs.

A currently returned scoring signature establishes configuration agreement, not unchanged game-date rules. Historical position/team wrappers, selected seasons/weeks, missingness and revisions can bias support; the independent full-universe denominator is unknown. Actual-record presence, zero scores, component stats and as-of-like fields do not prove participation or pregame availability. Stable retrospective requests show current-response coherence, not an authenticated forecast vintage, revision sequence or lead-time history. V3 retains the bounded observations, temporal evaluation limitations and independent promotion requirements; T2 retains exact manifest/payload/row interfaces. None upgrades historical projections to authenticated pregame evidence.

### Source observations and limitations

These are bounded historical observations, not newly executed checks or universal ESPN contracts:

| Observation/context | Classification and lasting limitation |
|---|---|
| 15 October 2026, private current 2026 league, week 6-14 pages: same 1,052 IDs; future ownership differed for 28 players | Verified live identity/pagination/projection availability. No independent total; future ownership never current authority. Missing/zero/bye remain distinct. |
| 17 October adapter: 97 players exposed eligible slot 25 absent configured capacities | Verified live raw namespace hazard. v2 corrected preservation, not extra playable capacity. Current fixture edge cases are Verified by tests. |
| 18 October undroppable: all 1,052 current records and 235 roster copies Boolean; 14 raw false, agreement over 11 future weeks | Verified live existence/type/coherence. On 20 November 2026, the maintainer independently reported one protected player and one droppable player in ESPN; their captured raw flags were respectively false and true. This bounded UI/source correlation supports the inversion, not universal transaction permission. espn-api exposure Unsupported. |
| 2024/2025 completed seasons inspected in October 2026 | Verified live historical championship pairings/byes, multiweek sums and final-rank relationships for those source contexts, not a universal consolation template. Official ESPN rules investigated 21 October support even-field ladder movement; odd reentry remains Unverified. |
| 11 November 2026 live diagnostic: 136 past statsOfficial=true, 14 current false, 122 future false; all current IDs joined STATUS_SCHEDULED/pre/not-completed | Verified live game fields/join in that context. False alone not unplayed; schedule status path absent. |
| Same diagnostic, prior configured period 9: 688 source-0/split-1 actuals, 358 explicit zeros; current period 10 no actuals, 686 projections | Verified live weekly actual/projection fields. No participation/lock/settlement/finality proof. |
| Historical source-1/source-0 records and current scoring settings | Verified live retrieval, pregame timing and point-in-time player/scoring context Unverified; forecast vintages/revision sequence/horizon labels Unsupported. Research owns temporal authentication. |

Investigated espn-api 1.0.1 rounded/defaulted weekly appliedTotal (collapsing missing/zero), misaligned sparse position_slot_counts by zipping labels/values, ignored droppable, and used lineup-slot labels for a different default-position namespace. Current adapter parses raw records instead. These are recorded library limitations, not fresh version-wide verification. Full original counts/methods remain in immutable accepted Git history; no credentials/private individual examples are reproduced here.

## Inputs, transformations and league-rule authority

### Raw-to-canonical map

Paths below are relative to the league response unless another request is named. These are **implemented canonical names**, not the proposed M0 dictionary vocabulary. Raw field availability is bounded to the [observations below](#source-observations-and-limitations); normalization/validation is **Verified by tests**. Unknown semantics remain explicit. Captured raw source retains additional fields even when no canonical entity projects them.

#### Identity, rosters and player weeks

| Raw source | Canonical destination / transformation and constraint |
|---|---|
| request league/season, response `id`, `seasonId`, `scoringPeriodId`; `settings.name`, `settings.size` | LeagueSnapshot league_id/season/name, live context, LeagueRules.team_count; configured/response identities and distinct team count reconcile. Display names are not identity. |
| `teams[].id`, `.name` (or abbrev), `.record.overall.wins/losses/ties/pointsFor/pointsAgainst` | FantasyTeam identity/display and explicit cumulative W/L/T/PF/PA; finite points, no missing-to-zero substitution. |
| `teams[].playoffSeed`, `.waiverRank`, `.divisionId` | standing/playoff_seed, nullable waiver_priority/division_id. Source seed is current fact, not simulated future seeding. Owner/member joins from the early library diagnostic are private contextual evidence, not a second canonical owner table. |
| `teams[].roster.entries[].playerId`, `.playerPoolEntry.id`, `.playerPoolEntry.player.id`, `.playerPoolEntry.onTeamId`, `.lineupSlotId` | RosterEntry(player_id,team_id,lineup_slot_id,raw_owner_team_id); reconcile containing team, signed IDs and raw owner with current player pool. One authoritative roster owner. |
| current `players[].id`, `.player.id`, wrapper `.status`, `.onTeamId` | Player.player_id/acquisition_status and reconciliation to RosterEntry. IDs signed/nonzero; ONTEAM needs owner, FREEAGENT/WAIVERS no owner. Unknown enum preserved without guessed permission. |
| `player.fullName`, `.defaultPositionId`, `.eligibleSlots`, `.proTeamId`, `.injuryStatus` | Player display_name, default_position_id, eligible_lineup_slot_ids, nfl_team_id, injury_status. Name/injury nullable; future views must agree on required identity/eligibility, not override current ownership. NFL team 0 is unassigned, never bye. |
| union of raw `eligibleSlots` | LineupSlotNamespace.observed_slot_ids exactly preserves the observed sorted namespace. Default-position IDs and lineup-slot IDs remain distinct. Observed-only slot 25 is not playable without configured capacity. |
| `player.droppable` in current pool/roster/future copies | Nullable inverse Player.is_undroppable with exact source ID; Boolean only, numeric 0/1 invalid. Cross-copy absence/known value reconcile. The individually correlated false/true UI observations support undroppable_player_mapping=understood, normalized false_is_protected, for newly translated snapshots. Existing immutable snapshots retain their recorded interpretation; absent or inconsistent flags still fail closed, and other transaction permissions remain independent. |
| `player.stats[]`: matching seasonId/scoringPeriodId, statSourceId=1, statSplitTypeId=1, appliedTotal | PlayerWeek `(player_id,season,scoring_week)`, raw_projection, projection_class, effective_projection/source and source_id. Exactly matching weekly record; duplicates/malformed/nonfinite values fail. Period 0 totals/averages are not weeks. |
| same identity fields, statSourceId=0, weekly split 1, appliedTotal | PlayerScoringObservation.actual_points and confirmed/unavailable evidence, with source ID. Present actual zero remains confirmed zero; absence stays unavailable. Component stats presence is a diagnostic, not participation proof. |
| no accepted live remainder/lock field | remaining_projection=None and lineup_locked=None; full-game source-1 projection never becomes an in-game remainder. |

#### Projection contract

Historical provenance: the 15 October 2026 M0.3 follow-up used current-week kona_player_info for the configured 2026 league, week 6: pages 250/250/250/250/52, 1,052 distinct IDs. Exactly one matching seasonId/scoringPeriodId, source 1/split 1 record with numeric appliedTotal established a raw projection. Absence of a matching record was classified as missing; a matching appliedTotal=0 was explicit zero. The library's defaulted appliedTotal could not preserve that distinction. Current wrapper status/onTeamId supplied ownership, proTeamId=0 meant no association, explicit byeWeek was cross-checked with proGamesByScoringPeriod; injuryStatus/injured/active were descriptive, not future-health permission. The sample had 657 present values (286 zeros, 371 positive), 395 missing and no observed negative projection. Of the missing records, 394 were unrostered (384 free agents, 10 waivers), one rostered; 297 lacked NFL association, 98 had one, and seven were on bye. All 395 exposed active=true; 54 were NFL-assigned, non-bye and ACTIVE. These overlapping dimensions are not additive absence explanations or universal rates. They establish why missing cannot mean a verified zero forecast/nonparticipation. [Original dated evidence](https://github.com/tdkelley2001/fantasy_football/blob/4eea42d829e066ad9816e77399f09b9e28163de8/docs/MISSING_PROJECTION_POLICY.md) retains detailed injury/ownership tables; citing it does not authenticate its bytes offline.

| Raw record | Classification | Effective value | Effective source | Ordinary projected-lineup available |
|---|---|---:|---|---|
| Missing matching record | missing | 0 | missing_projection_policy | No |
| Present exactly zero | explicit_zero | 0 | espn | No |
| Present positive | present | unchanged raw | espn | Yes |
| Present finite negative | present | unchanged raw | espn | No |

Availability is derived as `effective_projection > 0`. Values are finite, neither rounded nor clamped. This data rule does not floor realized scores. The [outcome-model owner](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns Missing-Projection Numerical Compatibility deterministic missing draws/public policy identity; [missing-policy evidence](METHODOLOGY.md#projection-classes-and-complete-outcome-universe) is checked with DATA/T2 by M0 contract 3. No position-average, injury-return or replacement projection fallback is permitted. Future weeks use currently returned ESPN projections without predicting revisions or applying horizon mean/variance factors.

#### Roster, scoring and transaction settings

| Raw path under settings | Canonical destination / normalization |
|---|---|
| `rosterSettings.lineupSlotCounts` | Sorted LineupSlotRule IDs/capacities, including explicit zero. Raw 20 identifies BENCH, 21 RESERVE; other configured IDs are STARTER. Positive configured eligible capacity is required for occupancy; no universal slot-count template. |
| `rosterSettings.positionLimits` | PositionLimit in **default-position** namespace. -1 -> unlimited None; other negatives fail. Non-position key 0 must be zero and is omitted. |
| `rosterSettings.lineupLocktimeType`, `rosterLocktimeType`, `moveLimit` | Raw lock enums retained; -1 move sentinel -> None. INDIVIDUAL_GAME setting is not per-player verified lock state or future permission. |
| `rosterSettings.isUsingUndroppableList` | Nullable LeagueRules enablement/source. False differs from unknown; known player status still needs understood mapping when enabled. |
| `scoringSettings.scoringItems[].statId`, `.points`, `.pointsOverrides` | Sorted ScoringRule IDs, finite signed points and sorted finite override pairs; absent overrides normalize to empty tuple, raw absence remains in captured response. Research scoring signature separately hashes currently returned scoring context. |
| `acquisitionSettings.acquisitionType`, `isUsingAcquisitionBudget` | AcquisitionRules raw type/budget flag; traditional_waiver_priority understood only for WAIVERS_TRADITIONAL. FAAB/other valid types remain consumer-unsupported rather than relabeled. |
| `acquisitionLimit`, `matchupAcquisitionLimit` | Independent season/matchup limits; -1 -> None. Integral float matchup limit is normalized to integer; malformed/other negative values fail. Limits do not prove current usage counts. |
| `waiverHours`, `waiverProcessDays`, `waiverProcessHour`, `waiverOrderReset` | Delay, raw process-day list/hour and Boolean reset. Hour timezone, clearance and multiple-claim ordering remain unverified; team waiverRank is mutable state, not the reset rule. |
| `tradeSettings.max`, `deadlineDate`, `revisionHours`, `vetoVotesRequired` | TradeRules enabled (max!=0), limit (-1 -> None), epoch-ms UTC deadline, review duration and threshold. Threshold/delay do not identify review workflow or acceptance probability. |
| `scoringSettings.scoringType`, `scheduleSettings.playoffSeedingRule` | StandingsRules type/raw first tiebreak; TOTAL_POINTS_SCORED -> points_for interpretation. Secondary sequence remains unresolved. |
| `scoringSettings.matchupTieRule`, `playoffMatchupTieRule` | Raw NONE retained; owner-confirmed normalization allow_ties / higher_seed. Other values stay unverified/missing, not current-league defaults. |

#### Calendar, brackets and NFL evidence

| Raw source | Canonical destination / normalization |
|---|---|
| `scheduleSettings.matchupPeriodCount`, `matchupPeriods` | Regular-end period ID and ordered period-to-scoring-week mapping. MatchupPeriod calendar phase regular/postseason is separate from bracket. Full source-backed matchup_period_configuration interpretation preserves earlier current-period weeks outside the simulation horizon. |
| `schedule[].id`, `.matchupPeriodId`, `.home.teamId`, `.away.teamId` | FantasyMatchup ID/period/sides. Ordinary regular rows need complete pairs. Adapter postseason rows classify two sides scheduled, one partial, none placeholder, bracket_type postseason_unresolved; no inferred future participants/bracket membership. Canonical format also supports explicit bye/known bracket records when evidenced. |
| `scheduleSettings.playoffTeamCount`, `playoffReseed`, `playoffMatchupPeriodLengthByRound` | ChampionshipRules qualifier count, reseed, ordered PostseasonRound references. 0 disables, 1 invalid, count cannot exceed teams. Durations must agree with period weeks; do not hardcode six qualifiers/two byes/two-week final. |
| `scheduleSettings.consolationLadderDisabled` | Explicit Boolean inverted; missing/null stays unknown. Participant count derives only when enablement known. Default adapter rounds empty; championship periods cannot silently supply consolation membership. |
| audited `consolation_structure` manual value | bounded_winner_up_loser_down_v1 plus nonempty unique integer round_matchup_period_ids, all canonical postseason IDs with strictly increasing scoring weeks. Raw evidence/manual digest/approval remain separate. |
| season `settings.proTeams[].id`, `.abbrev`, `.byeWeek` | NFLTeam ID/nullable abbreviation/bye. Ignore unassigned ID 0; enforce the separately verified supported NFL universe count 32, not a fantasy-league-size rule. |
| `.proGamesByScoringPeriod[week][]`: id, scoringPeriodId, homeProTeamId, awayProTeamId, date | NFLGame string ID/week/team references and optional epoch-ms UTC kickoff. Duplicate team-side copies agree exactly. At most one game per team/week; each required week has game or explicit bye, not both. |
| game status if supplied; otherwise scoreboard event id, status.type.name/completed/state; otherwise statsOfficial | Supported explicit status branch is Verified by tests. Actual schedule status field was absent live. Scoreboard exact-ID join supplies scheduled/in-progress/completed status with consistent pre/in/post and completed flags. statsOfficial=true supports completed; false alone -> unknown. Conflicts fail, unknown tokens are not guessed. |
| repository request capture | SourceReference fields source_id, HTTPS endpoint, view, parameters, retrieved_at_utc and payload_sha256. Retrieval interval bounds requests but is not an ESPN transaction timestamp. AdapterReport retains library context; no invented canonical field for an old proposed dictionary name. |

### Generalized redraft setting evidence

Saved canonical league rules retain authoritative raw acquisition mode, scoring
IDs/overrides, capacity, division and postseason configuration. Nontraditional
market interpretation, budgets, arrival sequence and tiebreaks supplied to the
offline market are modeled assumptions requiring review. They do not authenticate
ESPN behavior. Unknown scoring components and rules are withheld.

### Rules and manual authority

| Source/evidence | Consumer boundary (algorithms owned elsewhere) |
|---|---|
| Dynamic roster/scoring/eligibility/period records | No fantasy team/slot/bracket template; malformed structure rejects ingestion. |
| Traditional type, budget flag, limits/reset/priority | Only verified non-budget traditional execution is supported. FAAB/alternative formats, unknown resets/usage and timing remain gated. |
| Raw injury/IR/lock settings | OUT/IR placement and two modeled IR modes belong to Transactions; no current provider authenticates arbitrary future strict IR or real per-player lock permission. |
| Undroppable setting and nullable player Boolean | League false does not prohibit by this rule; true/protected prohibits; true/unknown or unknown enablement cannot authorize automatic drop. Even known unprotected needs understood polarity and all other legality checks. |
| Raw NONE ties and TOTAL_POINTS_SCORED | Owner UI confirmation on 18 October 2026 supports allow_ties/higher_seed and PF-first for equivalent records. Alternate/deeper rules remain unsupported, not guessed. |
| Championship/consolation metadata | Fixed no-reseed title graph, independent rounds and placement/odd-reentry limitations belong to Season. Explicit enablement is separate from mapping/movement. |
| Postseason acquisition permission | No universal verified ESPN field/provider. Named all-team V1 assumption or provenance-validated configuration belongs to Season/Transactions, not a source claim. |

`load_manual_rule_config()` allows only audited fillable gaps with exact league/season, rule_id/gap_id/config_key, approved_value, expected_raw_value, approval and HTTPS evidence_url. Validate identity, duplicates, finite structure and agreement with existing ESPN evidence; no manual override of known contradictory facts. File SHA-256 and evidence URL become separate source provenance; original raw interpretation remains. Profile availability is not proof a rule applied. Proposed keys in old M0 reports are not an accepted universal schema. Current browser/CLI rule-path precedence is in USER_GUIDE.

M8.2's retained 2026 evidence had common periods 15/16/17 (weeks 15,16,17-18), championship durations, but no future postseason rows or separate consolation-period field. An audited manual mapping bound the retained periods; retranslation/publish appended a new UUID without another ESPN refresh or changing prior snapshots. These numbers are historical context, not defaults. The source observation is Verified live for the retained response; mapping is separately approved configuration. [M8.2 source record](https://github.com/tdkelley2001/fantasy_football/blob/14fd6dba46cfe5827c0b3da110bfefa4a683b647/docs/M8_2_REAL_LEAGUE_VALIDATION.md) is preserved in immutable Git history; DATA owns this current interpretation, not its old explicit-browser-week recipe or numerical optimization chronology.

## Offline play intake

nfl_play_intake pins the participation receipt and four annual files.
Preserve attribution and the reviewed CC BY-SA 4.0 restrictions, including
the NGS to FTN source transition in 2023. No redistribution. Independently
inventory game/play keys, possession and disjoint team rosters. Require
semicolon-delimited unique side IDs and exact declared counts. This proposed
schema is **Verified by tests** only. Actual columns, exceptions and population
remain **Unverified**. Stop on mismatch. Independently inventory every raw
regular-season play and the eligible subset before calling reviewed_game.
A successful filter alone cannot establish coverage.

## Quality, canonical invariants and immutable publication

### Canonical validation and serialization

The December 8, 2026 saved ESPN evidence and roster UI showed eight bench
assignments against seven configured bench slots and a vacant TE slot. The
adapter reads `teams[].roster.entries[].lineupSlotId` and
`settings.rosterSettings.lineupSlotCounts` on the [league endpoint](#retrieval-and-provenance).
Canonical validation preserves observed assignments and configured capacities
when a team's total excess bench occupancy is at most its vacant starter
capacity. Eligibility, ownership, configured positive capacities, starter and
reserve occupancy, and position limits remain enforced.

The source-bound current-week companion can preserve every observed lineup
assignment, including a verified overfull bench, after all existing provenance,
lock, starter-score and standings checks pass. It cannot infer a lineup repair.
Unsupported companions remain snapshot capability limitations. See [modeled
state legality](METHODOLOGY.md#legal-state-and-explicit-model-conventions) for
the narrowly scoped carry permission and its retirement at a transaction.


Current canonical schema **4**; supported document reads **2, 3, 4**; new publication requires **4**. SQLite snapshot schema **1** and partial companion artifact **1** are independently versioned. Schema v1 is rejected. [canonical/model.py](../src/fantasy_football/canonical/model.py) uses frozen slotted dataclasses/tuples, stable flat identities and joins. LeagueSnapshot holds rules, teams, players, PlayerWeek, RosterEntry, MatchupPeriod/FantasyMatchup, NFLTeam/NFLGame, sources/interpretations/gaps and nullable LiveScoringState. LeagueRules groups scoring/slots/position limits, acquisition/trade/standings/championship/consolation and protection.

Positive fantasy-team/period/matchup/NFL/source relationships and signed nonzero player IDs reconcile; source/request IDs are nonempty stable strings. RosterEntry is the sole owner relationship; Player does not duplicate owner state. Missing/unknown acquisition states do not imply free agency. EvolvingLeagueState/state_to_json is [transaction audit state](METHODOLOGY.md#roster-evolution-and-transaction-rules), not canonical JSON.

`validate_snapshot()` is pure/deterministic/nonmutating. It rejects incompatible schema/horizon/identity, non-UTC or inconsistent retrieval/source times, duplicate IDs/ownership, invalid capacity/eligibility/position references, missing player-week horizon records, incorrect raw/class/effective/source relationships, nonfinite scoring/standings/overrides, overlapping/incomplete periods, regular pairing gaps, invalid postseason side/status/bracket relationships, NFL game/bye contradictions, source/rule/manual provenance conflicts and malformed rule gaps. Known teams are unique in a period; multiple bracket types can share a postseason calendar period. No silent correction/default/owner creation occurs.

`RuleInterpretation` uses understood/unverified/unsupported/missing. Understood requires normalized meaning; missing has no raw/normalized value. Immutable JsonArray retains order, JsonObject sorted unique keys; nested JSON scalars/arrays/objects round-trip, mutable containers/duplicate unordered keys/nonfinite values fail. `RuleGap` names a unique nonempty ID, reason, source, nonduplicated affected capabilities and manual eligibility. Unknown coherent rules can be published but `require_understood_rules()`/consumer checks block the dependent operation. Structural validity is not execution permission.

`generate_quality_report()` validates first, then reports identity/horizon/entity counts, roster ownership, required/observed player-weeks, overall and per-week/position/ownership projection coverage and rule/capability warnings. Percentages use player-week denominators; explicit zero, missing, negative and observed-only slots are data characteristics, not one warning per player. Coverage is computed, not caller asserted.

`snapshot_to_json()`/`snapshot_from_json()` use deterministic record/key ordering, indented newline-terminated UTF-8 JSON, UTC Z timestamps, explicit null/zero/signed values and no nonfinite numbers; decoding revalidates. v2 omits v3 protection keys; v3 requires them even when null. Pre-v4 omits live/status fields and decodes no live companion/unknown status. Earlier v4 missing optional full-period evidence stays readable but cannot authorize a safe V1 boundary. Reserializing old parsed records can materialize optional defaults; historical byte identity comes from stored original canonical_json, never a new serialization.

### Immutable storage

[SnapshotStore](../src/fantasy_football/snapshot_store.py) stores one authoritative exact canonical JSON BLOB, not competing relational teams/players/rules. SQLite schema **1** contains store_metadata, snapshots (UUID/identity/times/schema/checksum/length/source count), canonical_documents (one per UUID), raw_responses (one per source ID/publication with context, compression/representation/digest/length/payload). Every connection enables foreign keys; update/delete triggers protect published rows. WAL and synchronous=FULL use SQLite commit/crash semantics.

`publish()` prepares everything before BEGIN IMMEDIATE: candidate snapshot_id must be None, assign fresh UUID (or validate explicit lowercase unique UUID), validate/serialize identified snapshot, reconcile exact source IDs/digests/metadata, round-trip canonical bytes, encode parsed raw mappings as deterministic_json_utf8 and gzip level 9 with mtime=0, decompress/check equality. SHA-256 covers exact UTF-8 canonical bytes including UUID; source hash agrees with CapturedResponse/SourceReference. No HTTP call occurs inside the write transaction. Insert complete metadata/document/sources and commit together; any pre-commit exception rolls back only that attempt. Identical content refreshes receive distinct retained publications.

`publish_and_verify()` separately reloads/verifies the committed UUID. A post-commit failure reports the permanent ID and distinct nonzero status, never rollback/deletion/retry. Earlier snapshots are neither overwritten nor hidden. Existing v2/v3/v4 rows/IDs/bytes/digests/raw evidence remain unchanged; new publication is v4. No in-place migration, deduplication, delete/update or snapshot-retention API exists. Application terminal-run deletion is another store.

`load(..., verify_sources=True)`/`verify()` check schema, unique metadata/document, canonical length/hash/validation, UUID/league/season/schema/retrieval agreement, exact source set/count/context, supported encoding/compression, decompression, uncompressed length/hash/reference equality and valid JSON/sanitized metadata. Internal verify_sources=False omits raw decompression/checksum verification, not canonical/source-row consistency checks; it is not full source verification. LoadedSnapshot.canonical_json returns original verified stored bytes. Successful hash checking establishes stored integrity, not independently authentic ESPN semantics.

Routine load/verify are snapshot-specific, not database-wide PRAGMA integrity_check. `check_database_integrity()` explicitly runs integrity_check and foreign_key_check; `require_database_integrity()` raises on either defect. Unrelated database corruption is distinct from requested-snapshot failure. No silent repair is performed.

`list_snapshots()` reads compact metadata/horizon without reconstructing/decompressing every snapshot, newest publication time then UUID descending, with optional league/season filters. `newest_metadata()` is metadata only. `snapshot_cli.select_snapshot()` gives an explicit canonical UUID precedence; invalid/missing/corrupt explicit selection never falls back. Without it, require league+season and fully load newest matching snapshot. CLI list/inspect/verify are read-only; `verify --database-wide` adds explicit diagnostics. Summary uses quality reporting and retrieval-based age without an implicit staleness threshold. Explicit --detail exposes selected canonical records, never raw response bodies. Private database paths/defaults/backups belong to USER_GUIDE.

## Current-week temporal evidence and permissions

### Live and temporal evidence

The authorized 11 November 2026 **unplayed** observation also found seven matchup rows and 233 roster entries; candidate lineupLocked/rosterLocked/tradeLocked fields were Boolean false in all 1,061 player-pool and 233 roster-entry copies. Fourteen matchup sides exposed totalPoints=0, totalProjectedPoints and equal totalProjectedPointsLive; pointsByScoringPeriod and rosterForCurrentScoringPeriod.appliedStatTotal/entries were structurally present. These are **Verified live** presence/type/pregame observations only: active-game lock permission, live-final-versus-remainder meaning, latency/corrections, bench inclusion and multiweek accumulation remain **Unverified**. No live translator promotes these candidate fields.

A scoring week is completed only when every relevant game is explicitly final; unplayed only when every game is explicitly scheduled/not started; mixed scheduled/in-progress/completed is partial; missing/postponed/canceled/unsupported evidence is unresolved. Kickoff/wall clock, actual-record presence/absence and scores (including zero) prove none of completion, participation or fantasy settlement.

Ordinary V1 authorizes only the **current** explicitly unplayed week at the start of its independently supported matchup period. Canonical validation compares stored live membership to full source-backed matchup_period_configuration, retaining preceding weeks even when the simulation horizon omits them. next_fully_unplayed_period is diagnostic, never permission to skip current unsettled work. Manual override obeys the same invariant. Final NFL games still do not establish cumulative fantasy standings cutoff or stat-finality; earlier v4 lacking authority remains readable with its supported boundary suppressed/rejected by consumers.

Player observations keep actual points/source separate from full-game projections; remaining_projection/lineup_locked remain unavailable in live translation. No source observation establishes in-progress remainder, lineup-lock permissions, verified carry, fantasy settlement or stat-correction finalization. [Partial Week](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence) owns detailed validated companion/execution/composition rules, including fixed actuals plus remaining contributions exactly once. DATA does not authorize automatic live translation or new distributions.

### Recent regular-season results

The local recent-results reader uses the initial captured ESPN schedule and the source-bound period configuration on the selected immutable snapshot. It takes the configured regular-season periods ending before the current period and reconciles the full prefix with canonical W/L/T and PF/PA using the same exact standings check as Stage A. The scoreboard receives all reconciled periods in chronological order; the overview receives the latest period from the same projection. Each period carries snapshot and source identity, ESPN winner labels, and original home and away scores. Missing evidence or an empty prefix yields no result. Conflicting, undecided or incomplete evidence yields a typed rejection. This is an as-of observation. WR-010 still covers independent settlement and stat-correction authority.

### Observed assignments and independent authority

For partial-week execution, canonical roster slots establish observed assignments only when snapshot timing reliably represents the current scoring week. [Observed assignments and locks](TECHNICAL_REFERENCE.md#permission-and-realization-interfaces) requires exact player/team/slot reconciliation and configured capacities; individually eligible replacement slots cannot rewrite observed evidence. Independently supported locked/changeable state is separate from slot eligibility or an INDIVIDUAL_GAME setting. Unreliable timing and unresolved locks fail closed.

[Standings and period authority](METHODOLOGY.md#standings-cutoff-period-carry-and-season-integration) requires full current-period membership, including pre-horizon weeks, and verified cutoff/carry evidence. A canonical calendar, stored hash or NFL final flag cannot alone establish historical standings incorporation. M4 explains once-only composition; these constraints alone do not grant execution. The source-bound application translator below supports completed/unstarted Stage A only after independent reconciliation, without conditional in-game distributions.

### Transaction eligibility authority

Source observations do not automatically become transaction permissions. The sole implemented release/strict-IR evidence boundary is `validate_eligibility_evidence_artifact()` in [evolving_state.py](../src/fantasy_football/evolving_state.py). It checks exact artifact bytes against canonical `SourceReference.payload_sha256`, view `transaction_eligibility_evidence_v1`, parameter `evidence_contract=transaction_eligibility_v1`, payload schema `transaction_eligibility_v1` and coherent player, boundary, condition and status claims. Only registered immutable determinations returned by this validator may enter execution; retaining a source label or recomputing a hash is insufficient.

The accepted classification is currently **`verified_by_tests`**, yielding **`validated_fixture`** evidence for controlled sanitized fixtures, not Verified live ESPN permission. `verified_source` is reserved for a future source-specific parser; callers cannot mint it by relabeling a response. `approved_assumption` labels the approved projection-based IR policy and the separate modeled-own-drop future-window convention described below. No approved assumption supplies strict future IR eligibility or releases ESPN waiver holds. Advancing a hypothetical cycle does not clear a source hold; affirmative drop/release authority remains distinct from ownership, slot eligibility and structural completion assumptions. [Roster evolution and transaction rules](METHODOLOGY.md#roster-evolution-and-transaction-rules) explains analytical policy, [Weekly integration and execution boundaries](TECHNICAL_REFERENCE.md#weekly-integration-and-execution-boundaries) the execution boundary, and [transaction methodology](DATA.md#transaction-eligibility-authority) retains current authority. Exact Finite-Score Objective Ordering; Incomplete-Valuation Transaction Selection and unsupported source permissions remain open.

### Automatic roster ownership observations

The opt-in automatic roster policy consumes the raw ESPN
`kona_player_info` player record's `player.ownership.percentOwned` (including the
`players[].player` envelope), expressed on the 0–100 percentage scale. No
`espn-api` transformation or normalization into a probability is applied. A
snapshot-bound companion retains exact captured JSON text and source IDs;
SHA-256 must match the immutable canonical source record. Duplicate/conflicting
observations, malformed percentages or missing percentages needed for a drop
cannot be replaced with zero. Canonical player records, schema versions and
stored snapshot bytes are unchanged. These mappings are **Verified by tests**
using sanitized fixtures; live semantics remain **Unverified** by this integration.

The separate modeled-own-drop release assumption applies only to drops recorded
in this hypothetical path's transaction history and source-supported waiver
hours, at a later modeled cycle. It never clears an original ESPN/source hold,
invents a real clearance time or supplies strict future IR permission. The
registered fixture release provider above remains the only affirmative external
release/strict-IR evidence provider. Its reserved live classification and all
unsupported source gates remain unchanged.

## Complete season evidence and execution periods

**Verified by tests** on synthetic league GET responses through the espn-api
get_league JSON boundary (mSettings). The adapter reads scoringPeriodId as
observed context and settings.scheduleSettings.matchupPeriods as the entire
calendar. matchupPeriodCount supplies the regular-season cutoff and
playoffMatchupPeriodLengthByRound supplies declared championship durations.
No library inference of advancement is used. The source's actual late-season
shape remains **Unverified**. Period IDs through the cutoff are regular.
Require the declared count of regular periods through the cutoff,
unique ordered weeks without internal gaps or overlap, source agreement,
and full duration agreement where supplied. Missing duration evidence cannot
establish rounds. Check audited manual consolation periods against this same
map before intersecting with the stored week window. Preserve the original
confirmation and round indices. A completed NFL schedule cannot prove official
fantasy settlement.

**Unsupported** beyond the configured calendar. If the initial league
scoringPeriodId exceeds the largest configured week, stop before player
pagination. Translation independently rejects that value even with an earlier
requested horizon. Live scoring reports the same boundary. Retain the last
published evidence without clamping, rolling over, or inferring winners.
Provider behavior after the final period is **Unverified**.

## Evidence-role register and verification references

### M0 consumer dependency

`python -m fantasy_football.m0_verification` remains an offline historical evidence/diagnostic-availability verifier, never a current ESPN compatibility or release-readiness certificate. The original disposition is GO_WITH_EXPLICIT_UNRESOLVED_METADATA. Its static unresolved-rule list is historical (some cases are subsequently resolved); provisional M0/M1 permission never authorizes later unsupported capabilities. Current ESPN projections/no unapproved horizon adjustments and capability-specific evidence gates remain binding under the owning contracts.

Evidence-role contract **3** below is executable metadata. Each of seven roles binds required authoritative sections to inspectable implementation definitions and, for the six retired sources, an immutable accepted Git reference plus SHA-256 of the original Git blob bytes at that revision. The verifier checks the exact role set/mapping/identity and declared evidence limits against its accepted contract, unique nonempty section anchors (excluding fenced examples), and Python definitions/annotated canonical fields without importing or running the listed diagnostic implementations. Keep the JSON block within this section; ordering/whitespace of records is immaterial. Changes to role ownership/interfaces or historical identities require a reviewed contract update, not an arbitrary prose phrase match.

Local checks establish section structure, declared evidence limits and implementation-definition availability, not full natural-language correctness or ESPN semantics. Historical **identity/reference** is checked against the recorded pin; the old source bytes are **not inspected or authenticated offline**. No network, Git command, repository history or fallback is used. A shallow/source-only checkout can run with the installed Python source available. Original reports can be inspected separately through the immutable citations, but the verifier never claims to have fetched or authenticated them. The missing-policy role binds DATA source semantics, M2 outcome policy and T2 policy/identity evidence; METHODOLOGY owns generation semantics. Its original dated report is an [immutable historical citation](https://github.com/tdkelley2001/fantasy_football/blob/4eea42d829e066ad9816e77399f09b9e28163de8/docs/MISSING_PROJECTION_POLICY.md), not a locally authenticated artifact; the verifier neither fetches it nor claims its complete bytes were inspected offline.

`evidence_documents` retains its meaning: the local files checked by this run, now DATA, METHODOLOGY, VALIDATION and TECHNICAL_REFERENCE. It no longer lists retired files as though locally present. All other existing report fields/meanings, CLI flags --project-root/--check-config/--json, default offline behavior, optional settings validation and failure exit 2 remain. Additive evidence_role_contract_version/evidence_roles expose section/interface checks and distinguish historical_identity_verified from historical_content_verified=False and not_inspected_or_authenticated_offline. Historical evidence_state/m1_gate/unresolved_rules and live_verification_performed=False are preserved. Diagnostic module availability is checked; reproduction commands are listed, never executed. Config failures are sanitized; detailed local exception values are not echoed. No credentials are required by default.

Contract 3 changes checked-local-document membership and the exact section bindings for historical_projections, data_dictionary, m0_handoff and missing_projection_policy. The first three roles retain their already consolidated DATA sections. All seven names, interfaces, historical URLs/digests/None semantics and evidence limits are unchanged. The register schema_version and report evidence_role_contract_version are 3; version-1/version-2 registers reject explicitly rather than silently acquiring new ownership. Callers pinning the previous version, document list or section arrays must update. Report keys, CLI flags/output meaning, diagnostic availability, unresolved-rule disposition and offline/configuration behavior remain unchanged; this is not an API, canonical, dataset, numerical or checkpoint schema change.

The exact section arrays below are the binding map: connectivity uses D1/D2; future_data D1/D3; league_rules D3/D5; historical_projections D2/V3/T2; data_dictionary D3/D4/T2; m0_handoff D6/M1/V3; missing_projection_policy D3/M2/T2. Each destination contains the substantive source/policy/evidence limits, not a substitute role marker or link-only stub. Local verification still checks nonempty unfenced structure/interfaces and recorded identity, not independent natural-language completeness, historical bytes or real-world source semantics. Source trust is owned by DATA, analytical policy by METHODOLOGY, empirical assurance by VALIDATION and executable identity by TECHNICAL_REFERENCE. The verifier has no dependency on superseded documentation.

```json m0-evidence
{
  "schema_version": 3,
  "roles": [
    {
      "role": "connectivity",
      "sections": [
        "docs/DATA.md#retrieval-and-provenance",
        "docs/DATA.md#source-observations-and-limitations"
      ],
      "interfaces": [
        "fantasy_football.espn_connectivity:audit_league",
        "fantasy_football.espn_connectivity:PlayerOwnership"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/ESPN_CONNECTIVITY.md",
      "historical_sha256": "fce1f7e584368c04867f47763e7bd6bf8fd561c8d0e0ce9eccdb93065cd96834",
      "evidence_limits": {
        "access": "read_only",
        "ownership": "current_roster_reconciled",
        "library_findings": "sparse_slots_and_signed_player_ids"
      }
    },
    {
      "role": "future_data",
      "sections": [
        "docs/DATA.md#retrieval-and-provenance",
        "docs/DATA.md#projection-contract",
        "docs/DATA.md#calendar-brackets-and-nfl-evidence"
      ],
      "interfaces": [
        "fantasy_football.future_data_audit:retrieve_player_pool",
        "fantasy_football.future_data_audit:parse_player_cards",
        "fantasy_football.future_data_audit:parse_pro_team_byes"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/ESPN_FUTURE_DATA_AUDIT.md",
      "historical_sha256": "d981a8558ad8f3e4bb9373104dd0bb5bbe3e787d3ea3409cac51f24551e84fae",
      "evidence_limits": {
        "pagination": "complete_or_fail",
        "ownership": "current_week_only",
        "weekly_projection_source_split": "1/1",
        "missing_and_explicit_zero": "distinct",
        "bye": "explicit_source_only",
        "horizon": "currently_returned_projections"
      }
    },
    {
      "role": "league_rules",
      "sections": [
        "docs/DATA.md#roster-scoring-and-transaction-settings",
        "docs/DATA.md#rules-and-manual-authority",
        "docs/DATA.md#live-and-temporal-evidence"
      ],
      "interfaces": [
        "fantasy_football.league_rules_audit:audit_schedule",
        "fantasy_football.espn_adapter:load_manual_rule_config"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/ESPN_LEAGUE_RULES_AUDIT.md",
      "historical_sha256": "73e8ceb1f73e20be62c66f051c65358109f006517ce2c2d0de9dbead3ac4ddc3",
      "evidence_limits": {
        "rule_authority": "dynamic_source_or_audited_manual",
        "ties": "dated_ui_confirmation_not_universal",
        "bracket": "source_specific",
        "unresolved": "capability_specific_fail_closed"
      }
    },
    {
      "role": "historical_projections",
      "sections": [
        "docs/DATA.md#research-source-trust",
        "docs/VALIDATION.md#evidence-admissibility-before-evaluation",
        "docs/VALIDATION.md#what-the-retained-evidence-supports",
        "docs/VALIDATION.md#temporal-evaluation-and-support",
        "docs/VALIDATION.md#diagnostics-and-recommendation-boundaries",
        "docs/VALIDATION.md#independent-component-specific-promotion",
        "docs/TECHNICAL_REFERENCE.md#research-source-and-dataset-interfaces",
        "docs/TECHNICAL_REFERENCE.md#evaluation-and-report-interfaces"
      ],
      "interfaces": [
        "fantasy_football.historical_projection_audit:parse_historical_player_page",
        "fantasy_football.historical_projection_audit:scoring_signature",
        "fantasy_football.historical_dataset:validate_pregame_capture_manifest"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/ESPN_HISTORICAL_PROJECTION_AUDIT.md",
      "historical_sha256": "d05581849b97cf133c1a64ed20019d3fe01e77b02653ab96813710478509d15c",
      "evidence_limits": {
        "pregame_provenance": "Unverified",
        "forecast_vintages": "Unsupported",
        "capture_authentication": "independent_manifest_payload_and_row_binding",
        "scoring_sampling_revision": "limitations_retained",
        "promotion": "independent_review_required"
      }
    },
    {
      "role": "data_dictionary",
      "sections": [
        "docs/DATA.md#identity-rosters-and-player-weeks",
        "docs/DATA.md#canonical-validation-and-serialization",
        "docs/TECHNICAL_REFERENCE.md#adapter-and-canonical-interfaces"
      ],
      "interfaces": [
        "fantasy_football.canonical.model:SourceReference.payload_sha256",
        "fantasy_football.canonical.model:PlayerWeek.raw_projection",
        "fantasy_football.canonical.model:PlayerWeek.projection_class",
        "fantasy_football.canonical.validation:validate_snapshot",
        "fantasy_football.canonical.validation:require_understood_rules"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/ESPN_DATA_DICTIONARY.md",
      "historical_sha256": "9e9e4ee895df6a73f37127a6b8513ea4a8cccb6eb9c89ea7e837cd731623a7f7",
      "evidence_limits": {
        "namespaces": "position_separate_from_lineup_slot",
        "vocabulary": "implemented_not_historical_proposal",
        "provenance": "source_identity_and_digest",
        "structural_validity": "not_capability_permission"
      }
    },
    {
      "role": "m0_handoff",
      "sections": [
        "docs/DATA.md#m0-consumer-dependency",
        "docs/METHODOLOGY.md#experiment-inputs-and-estimand",
        "docs/VALIDATION.md#diagnostics-and-recommendation-boundaries",
        "docs/VALIDATION.md#independent-component-specific-promotion"
      ],
      "interfaces": [
        "fantasy_football.m0_verification:build_report"
      ],
      "historical_reference": "https://github.com/tdkelley2001/fantasy_football/blob/efa2e0599b4085feef20782b71b3f0b4e1a259c5/docs/M0_FEASIBILITY_AND_M1_HANDOFF.md",
      "historical_sha256": "eb1d1e1ec2f186f11c7a674287253850868cf5be017a7dd777023066a1320cb2",
      "evidence_limits": {
        "disposition": "GO_WITH_EXPLICIT_UNRESOLVED_METADATA",
        "live_verification": false,
        "future_capabilities": "not_authorized_by_M0",
        "projection_basis": "current_no_unapproved_horizon_adjustment",
        "collection": "optional_not_prerequisite"
      }
    },
    {
      "role": "missing_projection_policy",
      "sections": [
        "docs/DATA.md#projection-contract",
        "docs/DATA.md#identity-rosters-and-player-weeks",
        "docs/METHODOLOGY.md#projection-classes-and-complete-outcome-universe",
        "docs/TECHNICAL_REFERENCE.md#missing-projection-policy-and-identity-boundary"
      ],
      "interfaces": [
        "fantasy_football.canonical.model:ProjectionClass",
        "fantasy_football.canonical.model:ProjectionSource",
        "fantasy_football.canonical.model:PlayerWeek.effective_projection"
      ],
      "historical_reference": null,
      "historical_sha256": null,
      "evidence_limits": {
        "raw_missing": "null",
        "classification": "missing",
        "effective_zero_source": "missing_projection_policy",
        "explicit_zero_source": "espn",
        "modeled_missing_outcome": "deterministic_zero"
      }
    }
  ]
}
```

Connectivity preserves read-only identity/ownership and library sparse-slot/signed-ID findings; future-data covers pagination/current authority/raw weekly matching/missing-zero/bye coverage; league-rules preserves settings/ties/bracket/manual provenance and gaps. Historical-projections binds vintage/scoring/selection/revision limitations to DATA's research-source trust, VALIDATION's empirical-validity sections and TECHNICAL_REFERENCE's research interfaces under contract 3; VALIDATION owns empirical assurance; dictionary binds implemented namespaces/provenance and structural-versus-capability validation. Handoff preserves the original provisional disposition/no-horizon assumptions and ongoing gates; the seventh role preserves the current missing policy. The source observations retain their original dates/classifications, not a fresh live verification. [BACKLOG](BACKLOG.md#live-scoring-and-lineup-lock-evidence) retains future evidence gates and the independent review requirement.

### Source and verification

Source: [adapter](../src/fantasy_football/espn_adapter.py), [canonical model](../src/fantasy_football/canonical/model.py), [validation](../src/fantasy_football/canonical/validation.py), [serialization](../src/fantasy_football/canonical/serialization.py), [quality](../src/fantasy_football/quality.py), [store](../src/fantasy_football/snapshot_store.py), [inspection](../src/fantasy_football/snapshot_cli.py), [live resolver](../src/fantasy_football/live_scoring.py), [M0 utility](../src/fantasy_football/m0_verification.py). Tests cover canonical/schema, adapter/pagination/manual/live, storage/CLI/integrity, quality, league discovery, historical parsing and M0. Use [CONTRIBUTING](../CONTRIBUTING.md#change-based-verification-matrix) for exact verification selection; PRs own actual commands/results. No new live retrieval or source-class promotion is claimed. Outstanding mechanics findings remain in METHODOLOGY/VALIDATION and BACKLOG; no new assumption fills them here.

### Current-period execution reconciliation

Application refresh preserves the current ESPN period even when the ordinary fully-unplayed boundary is unavailable; this does not relax canonical validation or grant execution by itself. The source-bound translator checks immutable payload identities, current `mMatchup` sides' `rosterForCurrentScoringPeriod.entries[].lineupSlotId`, nested and current `kona_player_info` `lineupLocked`, source-0 actuals, period-specific totals and historical standings. Current team scores come from `pointsByScoringPeriod`, corroborated by the scoring roster's `appliedStatTotal`; cumulative `totalPoints` is not a current-week actual. Exact decimal-rational source sums are separate from unchanged simulator float arithmetic.

The scoring-roster player field
`rosterForCurrentScoringPeriod.entries[].playerPoolEntry.appliedStatTotal`
can corroborate an explicit zero for a locked bench player whose NFL game is
final and whose player-pool actual is unavailable. Both immutable league
captures must agree on the week, matchup, player, fantasy team, bench slot,
lock, NFL team and numeric zero. The captured initial and reconciliation
requests use the same league endpoint described in the source inventory above.
Their stored view identities are `mTeam,mRoster,mMatchup,mSettings,mStandings`
and `mTeam,mRoster,mStandings` respectively. A reconciliation payload lacking
the scoring-roster row cannot corroborate it. This accepts a source value without creating
a source-0 stat row. Existing team-total reconciliation still applies.

**Verified live:** a Week 12 `mMatchupScore` plus `mScoreboard` response
returned an explicit zero for the observed bench case. The same field was
present in both pinned league captures, and the contemporaneous
`kona_player_info` response had a projection but no source-0 actual.
War Room checked the raw league captures directly. The `espn-api` client
did not translate the score field. The captured period reconciled all 14
team totals using the existing starter evidence. Some displayed numeric
values differ from source-0 scores at floating-point precision, so this
observation supplies no general starter-score authority. **Verified by
tests:** missing, nonzero, unlocked and mismatched copies, and starter rows,
cannot use this exception. The cause of the missing source-0 row is
**Unverified**.

**Verified live:** in the 20 November 2026 capture, all 47 completed-game pool entries were locked, all 557 scheduled-game entries were unlocked, and all 14 current scoring rosters (233 assignments) and historical standings prefixes reconciled. A missing nonstarter score/projection remains unavailable; explicit NFL bye evidence is required for nonparticipating zero contribution. **Verified by tests:** conflicting roster, lock, score, period and cutoff claims reject. **Unsupported:** in-progress remaining-performance inference and automatically inferred current fantasy-bye roster authority. No participation or completion is inferred from a stat row, kickoff time, absent score or today's date. Raw sources remain immutable and private; these counts do not authenticate other leagues or retrievals.

Trade Lab uses the approved modeled individual-game rule with corroborated current player-pool and roster flags. A verified bye has no game lock by itself. A game-related lock can defer the entire exchange to the next supported week. A true trade flag, absent or contradictory copies, and unresolved separate restrictions fail closed. These rules establish modeled eligibility only. ESPN's complete flag semantics and actual approval behavior remain unverified. See [timed trade admission](TECHNICAL_REFERENCE.md#effective-dated-trade-lab-execution).

### Paired CGL live and settlement captures

| Evidence requirement | Disposition |
| --- | --- |
| Pregame status, ordinary lineup locks, numeric actuals and full-game projections | Sufficient for the observed fixtures. The saved Week 13 pregame and active observations joined all 19 active rostered players to their previously changeable assignments. All 19 were verified locked and had separate actual and full-game projection values when active. The player-pool and roster copies passed the existing source-bound reconciliation. |
| Game finality versus fantasy settlement | Partially established. In saved Week 12, NFL statuses were all completed while seven ESPN matchups remained undecided and standings reconciled through Week 11. The later saved capture records winners for all seven and reconciles through Week 12. The transition is bracketed, but the exact rollover window and the ordering of scoreboard, matchup and standings updates still need a closer live observation. |
| Later revisions to player, team or standings totals | Missing paired correction evidence. Preserve a correction if observed. Completion of the ordinary settlement verification does not depend on a correction occurring. |
| Remaining-performance and universal permission inference | Separate obligations. Historical projection datasets and existing captures do not authenticate intragame remaining projections, all ESPN restrictions or universal settlement timing. Existing regression fixtures establish fail-closed parser behavior. |

The unattended collector uses the existing ESPN GET and pagination helpers.
It saves initial and final league views, target-week player pages, NFL schedule
and target-week scoreboard with UTC timestamps, request metadata and payload
digests. The selected week remains fixed even when the league response rolls
to a new scoring period. The compressed JSON contains raw parsed response
payloads and stays in ignored local storage. It does not publish a snapshot,
submit a run or infer a capability from capture timing.

### Prospective checkpoint evidence and settlement preservation

The offline prospective research ledger separately binds reviewed raw schedule,
enrollment and saved ESPN capture bytes to a checkpoint and forecast manifest.
The registered cutoff uses the approved weekly/game offsets; authentic capture
and population review remain external requirements. Store immutable raw bytes
and canonical manifest identities outside the fantasy league snapshot store.
Retain protected raw outcome revisions with original scoring identity, final
settlement and actual kickoff observations and explicit participation/missingness.
A future live source is admitted only under separate rights, scope and operator
approval. Existing capture schedules and snapshot authority are unchanged.


Protected prospective evidence requires an independently trusted, signed,
pre-cutoff final commitment and reviewed raw-source/population evidence. Caller
timestamps and content digests alone establish neither publication time nor
prospective enrollment. Competing commitments and unresolved terminal settlement
revisions withhold protected readout. See
[Trusted prospective commitment](TECHNICAL_REFERENCE.md#trusted-prospective-commitment-and-reusable-statistical-outcomes).
