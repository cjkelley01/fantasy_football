# Automated refresh readiness

## R1 offline implementation and evidence

R1 implements [settlement classification](../src/fantasy_football/settlement.py)
as an offline advisory check. Supply an explicit league, season and target
scoring-week cycle, a capture with verified source roles/digests and an optional
prior observation from the same cycle. R1 reports status and a reason, preserves
observation digests and timestamps, and detects a replayed observation or
overlapping/out-of-order intervals. Keep observation ordering and the last
accepted analytical snapshot separate. No store operation occurs in R1.

The rollover check requires matching league identity, authoritative period
mapping and scoring-week evidence across the two league reads. For the
supported single-week regular-season prefix it verifies complete team coverage,
exact winner/score agreement and cumulative standings on both reads. It does
not support postseason settlement, multiweek carry or ambiguous score-based
ties. In-week source updates can use the existing adapter without waiting for
weekly settlement. R1 classifies an optional candidate as eligible only if
its week and source scope match, both league payloads bind to the observation,
its current player pages and scoreboard match the observed week, and the
existing adapter validates the candidate. This digest is advisory, with
normal publication checks, snapshot identity assignment and analytical
admission still required. An unchanged observation can have a different
verification time. Content equality here is not a cross-snapshot analytical
compatibility contract.

| December 15 Eastern window | R1 replay result |
| --- | --- |
| 12:20 a.m. | Unsettled. Fantasy rollover was not verified. |
| 2:30 a.m. | Unsettled. Fantasy rollover was not verified. |
| 8:30 a.m. | Reconciled rollover. Next-week candidate still required. |

All three accepted private captures passed role and digest checks in the
offline replay, and their compressed bytes remained unchanged. The capture
targets Week 14 player evidence. It does not establish a translated Week 15
publication. Sanitized fixtures verify candidate eligibility, wrong-week and
incomplete candidate rejection, source reread contradictions, deterministic
replay, and preservation of an existing disposable snapshot.
[Acceptance checks](VALIDATION.md#offline-settlement-classification-r1)

## R2 durable offline publication and recovery

R1 was accepted for the December 15 offline replay, including the two
unsettled observations, the reconciled rollover without an authorized Week 15
publication and preservation of source bytes. The R2
[settlement lifecycle](../src/fantasy_football/settlement_lifecycle.py)
extends that scope with an explicitly initialized journal in the same SQLite
snapshot store. It has no scheduler, network or forecast hook.

Each entry records league/season/target week, verified observation interval
and digests when available, classification/reason, previous snapshot ID,
exact unpublished candidate digest, duplicate-detection key and optional
authoritative snapshot reference. Reopening retains prior observation order
and permits a separately supplied candidate to advance the latest reconciled
observation. If interrupted during classification, there is no committed
new entry and the caller can replay. Advisory eligibility persists before
publication. After restart the caller resupplies the original candidate,
which is translated and bound to the recorded digest. The journal does not
store another copy of raw source or canonical data.

Explicit publication prepares the snapshot using the existing store's
validation and compression. In one SQLite write transaction, it inserts
the canonical snapshot and raw sources using the normal store writer and
links the journal receipt to the authoritative snapshot ID. A failure before
commit rolls back both. After commit, a readback failure raises `CommittedPublicationUnverified`
with the observation and snapshot IDs. If acknowledgement is lost, reopening
the receipt distinguishes a committed publication from a rolled-back
transaction. A retry verifies the same snapshot. Persistent corruption or a
contradictory scope gives an unverified committed state with no verified result
for downstream use. Reconciliation performs no new publication. A committed snapshot with
a missing journal link cannot arise from this transaction. Existing manual
publications remain separate. A newer incompatible head or later ordered
observation can supersede a pending candidate.

Repeat publication of the same staged observation reopens the receipt.
A later observation with the same source bytes, source identities and canonical
inputs may reuse the current journal-published head. The duplicate key
ignores retrieval and validation timestamps only. The original snapshot
and provenance remain immutable. Changed evidence, including an in-week
waiver change or reconciled score revision, can publish separately under
existing source rules. This deduplication applies to the offline journal
path. No general guarantee is made across legacy/manual publishers,
different databases or unverified power-loss/storage behavior.
[Recovery tests](VALIDATION.md#offline-settlement-lifecycle-r2)

## R3 supervised desktop service replay

R2 is accepted for its offline scope. Publication and fault injection used
synthetic candidates. The three authentic Week 14 captures established
durable observation replay with preserved source bytes, while the candidate
and unattended gates remained open.

R3 adds the offline [replay service](../src/fantasy_football/app/settlement_replay.py).
An operator or test supplies one saved observation, a cycle, a scheduled
instant and a clock with UTC offsets. The service waits until the observation
and any supplied candidate are available. It returns the next eligible time
or a terminal window status at cutoff. There is no internal waiting task,
retry loop, pending queue or timer. The caller supplies the next input.
Classification and validated candidate status expose the durable R2 receipt.
Publication requires an explicit per-call request. Reconciliation reopens a
cycle-scoped receipt and verifies the exact authoritative snapshot through
the existing store. The service reports an unavailable receipt, stale
candidate, uncommitted publication or failed committed readback separately.
It is not wired into browser startup, a production service route or the
existing automatic-baseline offer.

The source-to-computation handoff is a committed receipt with verified
canonical snapshot readback and the prior accepted identity. An observation
received is raw evidence. A classified observation records only what the
rules support. A validated candidate is advisory. A verified publication is
an immutable source record. Future event detection will compare exactly
bound prior/new publications before confirming a change. Dependency
invalidation and computation requests follow only where separately approved.
The production refresh path shares the existing store/publish-and-verify
boundary. R3 adds no event detection or analytical scheduling. [Acceptance checks](VALIDATION.md#supervised-settlement-service-replay-r3)

### Startup and monitoring integration

R3 supervised replay and startup monitoring are accepted offline. The
default-off [settlement monitoring configuration](../src/fantasy_football/app/settlement_monitoring.py)
uses the existing FastAPI lifecycle and the snapshot store owned by the
application service. With an injected service, that store is authoritative for
journal initialization and readback. Otherwise the factory constructs the service
from the supplied database path. Disabled monitoring leaves the journal untouched.
The GET-only
`/api/v1/refresh/settlement` endpoint reports cycle status, eligibility,
outstanding evidence, latest valid observation, next advisory window,
prior/accepted snapshot, publication readback and recovery or failure. It does
not schedule, authorize publication or enable automatic operation.

The observation ID and observation publication snapshot ID bind the displayed
state and recovery status to the latest receipt. An unpublished or incomplete
observation cannot inherit a verified state. The last verified publication
observation ID, last publication snapshot ID and successful publication time
form a separate historical record for the same cycle. If the latest committed
receipt fails verification, monitoring can still report an earlier verified
publication with its own receipt identity. The last accepted snapshot ID is
the store head and does not independently certify verification.

The startup and process-exit acceptance evidence remains synthetic for
publication and recovery. [Validation](VALIDATION.md#settlement-startup-and-monitoring)

### Registered Week 15 to 16 capture

The five existing December 21?22 Eastern capture windows remain authorized for
private observation only. Their existing task and dedicated capture worktree are
outside this change. Captures do not publish or authorize analysis. Report
missing and contradictory observations individually. No positive authentic
Week 15 publication or unattended delivery acceptance is established here.
Package 1 unattended operation and Package 2C integration remain open.
Package 3 remains paused.

## R4A verified source-change comparison

[PR #296](https://github.com/tdkelley2001/fantasy_football/pull/296) integrated
the independently reviewed offline R1?R3 scope. At the accepted head, 72 local
tests passed, zero failed and three optional private replays were skipped.
Ruff, offline M0 contract 3 and diff checks passed. GitHub reported no CI
check runs or commit statuses. Authentic positive publication and unattended
operational acceptance remain open.

The offline [R4A detector](../src/fantasy_football/source_changes.py) accepts a
durable settlement observation ID and requires its eligible, committed
publication receipt. It reopens both immutable snapshots and raw source
digests through the existing store. A valid pair has the same league, season
and supported canonical schema, a receipt-linked predecessor that is also
the immediate previous publication, strictly increasing publication time,
and non-overlapping retrieval intervals. Only same-week and adjacent-week
observations are admitted. The complete ESPN period mapping, team identities,
scoring, acquisition and lineup slot rules used by the detector must agree.
A receipt reusing its current head yields no changes. Neither an unstaged
capture nor an arbitrary pair supplied by a caller has publication authority.

Roster and slot evidence comes from the two reconciled league roster reads
(`mTeam/mRoster/mMatchup/mSettings/mStandings`) and corroborating current
`kona_player_info` ownership where applicable. Both canonical slot IDs and
their league rule meanings are preserved. Acquisition and injury observations
come from the current player pool. Weekly projections come from complete,
verified future `kona_player_info` pages keyed by player, season and week
using the adapter's existing source-1/split-1 projection semantics. Missing
source roles, inconsistent canonical/raw values or missing required
pagination fail closed. Non-overlapping player IDs are disclosed without
inferring removals. Loss of a known injury designation is withheld. For a
verified player-week, missing projection and explicit zero remain distinct.
A projection becoming missing describes coverage, with no deletion cause
inferred. Drop out-of-scope weeks from comparison and suppress lineup and
IR comparisons across a scoring-week boundary, where assignments can reset.
Stat revisions can publish under existing rules and retain their provenance.
R4A does not emit fantasy score or stat-correction events.

Events are ordered by player ID, fixed category order and scoring week within
projections. A versioned publication receipt key binds both exact snapshot
IDs and canonical digests. Each event ID also binds category, player, week,
prior/current teams and values. The envelope carries league, season, pair and
receipt identity. Each event carries normalized values and exact supporting
source IDs, digests and observation timestamps. Observed time is the latest
current supporting read. Transaction effective time is unknown. Ownership and
roster membership are represented together. An acquisition with a drop, a
transfer with a lineup move, or several projection revisions can legitimately
produce multiple records. They describe observed state, with transaction
attribution marked unsupported. The pair key is the consolidation boundary
and player/week keys allow finer grouping without dropping evidence.

### R4B authentic publication and attribution assessment

R4A is accepted for the demonstrated offline scope. Its 172 reported checks
established deterministic comparison, source provenance, rollover and
missing-value behavior on synthetic publication pairs. The authentic Week 14
observations previously established the refusal boundary for absent
publication lineage. Unattended Package 1 acceptance remains open.

A read-only inventory opened 1,681 accessible local SQLite files after
excluding obvious test paths. It found 86 saved stores with the matching
CGL league and season and 1,232 snapshot rows, including copies. It found
no matching R2 journal with a committed receipt linking two snapshots.
One preview database with a nonempty WAL was excluded from the immutable
scan. Its base schema lacked the journal and a separate stable read of the
WAL found no journal schema marker. That is corroboration, rather than a
transaction-consistent review of the preview store. Production and prior
evidence bytes were left untouched.

The previously accepted Week 13 snapshot passed canonical ID, raw digest,
roster/ownership and projection rechecks in a read-only store. The R4A
snapshot-side roster check verified 14 teams and 232 roster rows against
1,064 players. The existing source checks reconciled 6,384 player-week
projection records across six weeks. The three authentic Week 14 captures
also replayed through the refusal gate. Two were unsettled and one established
reconciled rollover without a committed new-week publication. Integrity and
usable data on one side do not establish an eligible predecessor/successor
receipt. No positive authentic event chain or attributed transaction was
demonstrated. Existing hypothetical trade, search and modeled ledger receipts
are not ESPN transaction records.

The verified adapter saves league roster/settings/standings/matchup views,
current and future `kona_player_info` pages and NFL schedule/scoreboard roles.
It does not capture a transaction-specific role. The installed espn-api
wrapper exposes the league endpoint's `mTransactions2` view scoped by
`scoringPeriodId`, and `/communication/` with the
`kona_league_communication` transaction-topic filter. Its transaction object
maps raw `id`, `status`, `type`, `relatedTransactionId` and item legs, and
coalesces `processDate`, `acceptedDate` and `proposedDate` into a display
date. The trade helper can backfill missing legs from player cards. The
communication wrapper emits message-derived activity rows. These are
candidate sources found by offline inspection. Completeness, account
visibility, raw status meanings and timestamps are **Unverified** in the
saved CGL evidence. The repository makes no authoritative transaction
transformation from either view.

| Classification | What verified inputs support today | Authority still required |
| --- | --- | --- |
| Free-agent acquisition | Ownership gained and prior free-agent status if present. | A source ID, completed FA operation, matching owner and player and authoritative action time. |
| Waiver claim | Status changed or ownership gained. A former waiver status does not establish a successful claim. | Verified pending, failed and successful claim states, item coverage and corroborated roster transition. |
| Waiver processing | Priority/status changes can be clues. R4A emits player status and ownership, with no processing-window event. | Verified processing-cycle authority and scoped completed/failed claims, independent of priority resets. |
| Roster drop | Verified ownership/roster membership lost. | Source operation identity and disposition to establish the cause, including drops associated with acquisitions. |
| Pending trade | No transaction classification. Ownership remains as observed. | Verified pending lifecycle state, all applicable legs, timing and status revision. |
| Processed trade | Ownership transfers and supported slot changes can be observed. | Verified completed transaction ID, item legs corroborated across both teams, effective time and a distinction from acceptance alone. |
| IR transaction | Verified same-period movement into or out of an IR slot. | Official transaction source, when needed to attribute a discrete operation and effective time. |

Positive attribution for all listed types remains **Unsupported** by the
repository. With no authorized transaction-specific source evidence, R4B
adds no attribution adapter or synthetic confirmation path. Tests use
synthetic unverified pending/processed rows, repeated, missing and conflicting
IDs and a later correction. They verify that direct changes survive and
that attribution stays unsupported with unknown effective time. If a
transaction source is separately verified, bind deduplication to league,
season, transaction ID and authoritative status/version, preserve all legs
under that identity, and keep exact raw source provenance. Source
disagreement should withhold attribution while retaining independently
corroborated observations. A display or retrieval timestamp is not proof
of execution. [R4B verification](VALIDATION.md#authentic-publication-and-attribution-assessment-r4b)

### R4C verified NFL game-state detection

R4B is accepted as an evidence assessment. The inventory of 86 matching
stores, including copies, found no authentic committed predecessor-successor
receipt. Week 13 source integrity was verified and Week 14 exercised the
refusal gate. Candidate transaction views remain unauthenticated. The 178
reported checks and synthetic attribution guards do not establish authentic
positive replay or authoritative transaction attribution.

R4C adds [game-state source checks](../src/fantasy_football/source_game_states.py)
to the [verified-pair detector](../src/fantasy_football/source_changes.py).
R4A still verifies the publication receipt, source chronology, predecessor,
scope and canonical compatibility before emitting changes. R4C compares
games in the prior and current observed scoring weeks. It binds game ID,
scoring week and NFL team pair to exact prior/current source digests and
canonical statuses. An explicit pro-schedule or week-bound NFL scoreboard
status can supply authority through existing adapter semantics. If available
sources disagree, required scope is missing, or the canonical status source
cannot be corroborated, the game receives an indeterminate issue and other
verified changes remain visible. Scheduled kickoff, a score and
`statsOfficial` alone do not establish a transition.

Supported observations include scheduled to started, started to completed,
direct observation of a completed game after a scheduled observation, and
supported postponed transitions. A scheduled-to-completed pair does not
manufacture the intermediate start. A coherent backward status change is
reported as a source revision, with no inferred cause or effective time.
Unrecognized delay/cancellation transitions remain unsupported. Identical
observations emit no duplicate event. Event identity extends the R4
publication-pair key with typed status change, scoring week, game ID,
and NFL participants. Game events are sorted by scoring week and game ID
after the existing R4A player events. No result is admitted for analytical
execution by this detector. Player locks, source-0 actuals, partial weeks,
fantasy settlement, stat-correction attribution, advancement and multiweek
or final-season outcomes retain the separate evidence gates below.

All three authentic Week 14 compressed captures independently verified
15 scoreboard finals each and retained their original bytes. They contain
no observed game-state transition and no eligible authentic publication
pair. Synthetic published pairs exercise positive and negative transitions.
The five authorized Week 15 captures stay in place. Their late-game and
overnight windows may capture game progress, completion, fantasy settlement
and first-round playoff advancement. A missing pre-start observation can
leave the start unverified. Target-week capture alone grants neither
new-week candidate authority nor a committed publication receipt.
[R4C verification](VALIDATION.md#verified-nfl-game-state-detection-r4c)

### Remaining R4C game-day and postseason evidence

Start with normalized NFL game status in a verified pair, keyed by game ID
and scoring week. Admit only corroborated transitions and distinguish unknown,
postponed and canceled states. Later source-specific extensions should add
locks and scores only within their existing evidence contracts.

| Event | Evidence required and interpretation limit |
| --- | --- |
| Game start and individual game completion | Existing NFL schedule and scoreboard status keyed by game ID and period. A scheduled kickoff timestamp does not certify actual start. A final NFL game does not certify fantasy settlement. |
| Player lock | Current player and scoring-roster lock fields, source scope and existing lineup/roster rules. Missing fields or conflicting game and lock evidence withhold the event. |
| Live score change | Period-specific source-0 actuals, scoring roster, `pointsByScoringPeriod` and matching league/team totals where required. Keep missing and explicit zero distinct. |
| Completed fantasy matchup and weekly settlement | Reconciled side IDs, winners, period scores and standings with authoritative period mapping. Require completed fantasy evidence rather than inferred finality from the NFL slate. |
| Stat correction | Consecutive authoritative score revisions with same period and identity. A numeric revision can be observed without calling it a stat correction unless source authority establishes that cause. |
| Postseason advancement | Completed prior pairing and verified next participant identities joined to imported rules and bracket routing. Withhold unresolved routing rather than predict an opponent. |
| Multi-week championship continuation | Same participants and matchup period across component weeks, known prior contributions and distinct new-week lock state. Continuation is separate from advancement or finalization. |
| Final season settlement | Final component weeks and matchup totals, official outcome or placement, final week/season authority and corroborated later results where applicable. No calendar transition alone establishes this. |

Use source-bound replay for each supported subtype. Analytical eligibility is a
separate decision. Existing partial-week, lock, remainder, reconciliation
and postseason requirements govern whether any current forecast can consume
it. The approved Week 15 task remains enabled at its five documented
triggers. Its outputs may bracket first-round finality, semifinal routing
and source revisions, subject to the actual observed states. It targets the
Week 15 player pool and collects evidence without publishing. It cannot by
itself guarantee an R2 receipt or a complete Week 16 candidate. No task
changes were made in R4B. [Existing capture authorization](#registered-week-15-to-16-capture) · [Source contracts](DATA.md)
