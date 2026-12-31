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

## FantasyOS-Server release gate

Pin the authoritative merge commit. Confirm it contains the reviewed candidate as an ancestor and compare their trees before staging. Record the exact accepted upstream main commit and tree, build digest, lockfile hashes and rollback revision in the operator receipt. Refuse a moving branch or a mismatch. The six reviewed changes introduce no application dependency lock or SQLite migration. Keep the research decoder outside the application. Verify both prior and candidate recovery imports with their absolute interpreters. Follow USER_GUIDE, Final weeks and release rehearsal, for the offline paired backup, isolated stage, authenticated stop and rollback. Preserve restricted server configuration and protected credential storage separately. Never copy secrets into a build, logs or a recovery report.

After separate live validation approval, allow one operator-initiated read-only ESPN refresh against an isolated staged pair with protected configuration. Keep scheduling, automatic refresh and baseline off. Reconcile league and season, complete ordered calendar, cutoff, byes, actual pairings and round durations against the initial and reconciliation responses and audited manual rules. For the reviewed CGL configuration verify rounds 15, 16 and 17 with the last spanning weeks 17 and 18. Do not impose this shape elsewhere. Reject unverified advancement and missing carry scores. A period after the last configured week must preserve the prior publication without inferring settlement. Verify weekly capability separately.

Confirm one matching publication or an explained refusal, surviving historical identities and unchanged retained runs. Verify health, listener and owning process, stop and restart through the supported launcher, then recheck build, saved identity, archive and absence of automatic work. On failure stop, preserve evidence and restore the previously verified build and coherent pair under operator control. Do not cut over on unexplained data differences.

## Private host rehearsal checklist

Planning only. Before lifecycle integration prepare identity and ACL matrices, signed build inventory, offline recovery fixtures, access tests and a rollback manifest. Do not run against the deployed host without authorization. Use absolute paths from the approved host manifest. Never log credential values.

1. Under the intended operator and service identities record `whoami /all`, `Get-Acl -LiteralPath $Path | Format-List Owner,AccessToString,AreAccessRulesProtected` and `icacls.exe $Path /verify` for each parent, executable, config, store, logs, runtime and backup. ACL syntax alone cannot establish effective access. On isolated fixtures verify service read-only executable/config access and create, read, rename and delete only inside granted writable roots. Require denied read and write canaries for an unrelated principal and denied service modification of code. Stop on unexpected inheritance, reparse points, owner or group access.
2. Keep loopback only. Review a private TLS gateway with named identity, MFA, revocation, expiry, protected cookies, CSRF defense, origin validation and application checks on league, manager, run and export ownership. Deny anonymous, wrong-manager, spoofed-header and direct backend attempts. Confirm intended browser access without RDP. Gateway access alone cannot establish API authorization.
3. After approval rehearse an unattended dedicated account with explicit working directory, no interactive login, absolute interpreter and auto actions disabled. Against an isolated fixture use the commands below. Require one listener on loopback, correct revision, PID and launch identity, UI assets and recognized fixture snapshot. A health response alone is insufficient.
4. Exercise clean shutdown and separately authorized interruption on disposable data. Verify bounded restart, no duplicate writers, interrupted-run accounting, stale lease rejection and no partial promotion. Block retries on uncertain ownership.
5. Only after publication acceptance rehearse scheduled acquisition using fake inputs first. Require single-flight exclusion, freshness, bounded backoff and a durable failure record. Separately gate baseline admission on compatible evidence, resource and freshness limits. No action on passive browsing.
6. Quiesce the service and verify no writers, outstanding jobs or leases. Back up both stores to a fresh destination, verify, copy encrypted to independently restricted off-device storage, compare independently held digests and rehearse isolated restore. Verify identifiers, counts and recovery time. Protect configuration separately. Never overwrite the last good pair.
7. Pin immutable build and dependency hashes, record the prior build and compatible data pair. Stage side by side. On a failed check stop the candidate, select the prior build and its compatible isolated pair and reverify before releasing access. Preserve failed evidence. No in-place downgrade.

```powershell
$env:WAR_ROOM_AUTO_REFRESH='false'
$env:WAR_ROOM_AUTO_BASELINE='false'
.\scripts\start-local.ps1 -NoBrowser -Port $Port -Database $FixtureDb -LogDirectory $Logs -RuntimeDirectory $Runtime -PythonExecutable $Python
Invoke-RestMethod "http://127.0.0.1:$Port/api/v1/health"
Get-NetTCPConnection -LocalPort $Port -State Listen
.\scripts\stop-local.ps1 -RuntimeDirectory $Runtime
# Separate offline phase after confirmed shutdown
& $Python -m fantasy_football.app.local_recovery backup $FixtureDb $FixtureRuns $NewBundle
if ($LASTEXITCODE) { throw 'Backup failed' }
& $Python -m fantasy_football.app.local_recovery verify $NewBundle
if ($LASTEXITCODE) { throw 'Verification failed' }
& $Python -m fantasy_football.app.local_recovery stage-restore $NewBundle $NewRehearsal
if ($LASTEXITCODE) { throw 'Restore rehearsal failed' }
```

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

The five existing December 21-22 Eastern capture windows remain authorized for
private observation only. Their existing task and dedicated capture worktree are
outside this change. Captures do not publish or authorize analysis. Report
missing and contradictory observations individually. No positive authentic
Week 15 publication or unattended delivery acceptance is established here.
Package 1 unattended operation and Package 2C integration remain open.
Package 3 proceeds under separate research authorization.

### January operational milestone

The [January supervised exit](MASTER_PLAN.md#delivery-sequence-and-release)
requires a named mini PC operator and authorized access window, pinned
runtime and code, protected source/run stores and space for stopped backup
and isolated restoration. Identify the qualifying paired next-period
evidence before verified publication and intent. Obtain separate permission
for one named real forecast with host, resource limits and stop controls.
Registered observations remain unchanged. Host recovery, authentic
retained delivery and unattended operation are separate gates. This
milestone assigns no R7 or R8 definitions.

### Single-manager host design

**For review only.** Direct private browser use without Remote Desktop is a
[launch requirement](MASTER_PLAN.md#minimum-private-beta-and-broader-2027-objectives).
Keep the existing loopback listener and Host/Origin policy. No network,
host, service, scheduled task, collection or run changes are approved by this
design. Use the existing [operational gates](VALIDATION.md#exact-operational-and-retention-obligations)
and [private host backlog](BACKLOG.md#private-host-operation).

The operator reports that FantasyOS-Server at fd3b4ba restored 19 snapshots,
19 canonical documents and 863 source responses, verified both databases,
restarted offline and authenticated a settings request. The application
refresh failed during retrieval with a translation error. A separate Week
17 diagnostic rejected configured period 15. Keep the original publication,
approved rules and disabled automatic actions. Establish the exact failing
request before attributing the two errors to one cause. The clean shutdown
power test leaves unexpected interruption untested.

#### Browser and service boundaries

The [shared Serve website](USER_GUIDE.md#private-https-website) has two
equal league readers and analysis users. Only the local operator can perform
administration. The following individually scoped hosting proposal remains
separate and unimplemented. Never use shared mode for partitioned data.

1. Review one private HTTPS origin reachable only from an approved device
   and named private network identity. Reject public ingress and direct
   remote access to the backend. Require application authentication using
   a reviewed identity provider, strong sign-in, a pinned issuer and audience,
   and an explicit subject-to-league/manager grant. Separate operator and
   manager permissions even when one person has both roles.
2. A proposed gateway terminates TLS and forwards only reviewed routes.
   The application verifies authenticated session identity for each request,
   including direct API and retained-link access. Strip client-supplied
   identity headers. Bind gateway requests to a mutually authenticated
   channel or verified per-request proof. Accept no ordinary loopback
   bypass of manager authorization in hosted mode. Keep launcher control
   and process identity local. The current loopback contract cannot be
   published by simply rewriting Host or removing Origin. Review an explicit
   hosted origin contract in TECHNICAL_REFERENCE before implementation.
3. Require short-lived, revocable server-side sessions, secure HttpOnly
   same-site cookies, rotation on login, idle and absolute expiry, logout,
   exact origin and CSRF verification for browser mutations. Deny unknown
   operations, stale grants, mismatched league/season, foreign requests and
   non-owned run, cancellation or export access. A perspective selector
   cannot grant access. Keep credentials, raw evidence, runtime files,
   shutdown controls and private backups off browser routes.
4. Demonstrate the intended manager's browser journey with RDP closed.
   Test denied identity, forged headers, direct API, origin-less writes,
   stale session, copied retained link, revoked device, expired certificate,
   unauthorized network and recovered service. Verify authorization failure
   leaves no job or data mutation. Independently review the actual access
   path against [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
   and [session controls](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

#### Operating controls and acceptance

| Control | Proposed behavior and evidence to retain |
|---|---|
| Files and identity | Inventory effective Windows rights for operator, service, backup identity and an unrelated account. Inspect inherited grants, groups and redirected paths. Prove required operations and denied reads/writes in an isolated rehearsal. Limit service writes to approved stores, runtime and logs. Protect credentials separately, restrict deployment writes to the operator and check restored ACLs again. |
| Startup | After separate approval, supervise one pinned installation under a dedicated noninteractive account. Verify revision, build, paths, storage, free space, environment and disabled action defaults. Use existing launcher ownership and authenticated shutdown. Block a second instance or ambiguous owner. Rehearse cold boot without user login and bounded restart attempts with escalation. |
| Readiness | Separate process health from verified listener and run identity, readable stores, supported league context, last successful publication, current eligibility and retained delivery. Show freshness ages and exact reason codes. Alert on unavailable service, repeated failures, queue stalls, low space, overdue backups or stale observations against approved windows. Redact logs and exercise alert delivery without creating analytical work. |
| Interruption | Inject interruption before and after publication, admission and result commit on disposable copies. Check SQLite integrity and references, ownership and lease state, terminal job status, receipt and intent reconciliation and zero duplicate dispatch. Preserve ambiguous state for the operator. Never delete sidecars or leases by hand. |
| Collection and delivery | Require separate scoped grants for retrieval and analysis. Pin league, season, provider, trigger, time zone, budget and expiry. Deduplicate missed or repeated triggers, bound retries and stop on authorization, rule, identity or translation failure. Require verified publication and apply R6 admission again at dispatch. Defer to foreground work. Preserve the last verified result with stale status. Test manual contention and no work from passive reads. |
| Backup | Approve recovery point, recovery time, cadence, retention and destination before automation. During a maintenance window suspend admission, drain owned work, verify shutdown and use the [paired recovery procedure](USER_GUIDE.md#supervised-backup-and-restore-rehearsal). Verify the sealed local pair, retain configuration and archive identities separately, and use an encrypted off-device copy with independent deletion protection and separately recoverable keys. Verify destination hashes and practice isolated restore from that copy. Record recovery age, duration and exact evidence reopened. |
| Deployment | Keep versioned builds and dependency locks separate from persistent data. Rehearse with an isolated restored pair, disabled actions and a distinct runtime. Verify schema/build compatibility, permissions, frontend, historical identities and rollback before switching. If failure follows new writes, preserve and verify the newer pair first. Roll back only to compatible code or reconcile newer evidence under operator review. Never overwrite newer publications with a rehearsal backup. |

Start with offline design, access tests and disposable recovery after their
respective approvals. Live acceptance requires corrected translation,
authorized refresh and independent verification of old and new identities.
A later real forecast requires an eligible source and a separate run grant.
Rehearse exact unexpired reopening before unattended delivery. Failures block
the affected activation and leave supervised controls in force.

## R4A verified source-change comparison

[PR #296](https://github.com/tdkelley2001/fantasy_football/pull/296) integrated
the independently reviewed offline R1-R3 scope. At the accepted head, 72 local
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

### R5 read-only dependency assessment

Existing reuse is narrower than cross-publication equivalence. The
application loads exact snapshot ID/league/season, retains source digest,
effective request, simulation/engine identity, model/parameters and seed
with exact path coverage, and retains execution and presentation identity
separately. The baseline ensure path deduplicates exact same-snapshot
requests and reuses compatible completed results only when precision and
coverage pass its contract. Shared forecast display can reopen a source-bound,
compatible earlier baseline with its own provenance and unmet precision
disclosure. Earlier evidence does not become a current baseline. Process-local
reference baseline paths reuse an exact engine identity and compatible absolute
indices only. The prepared weekly transition cache compares state, policy,
eligibility and execution mode; lineup preparation uses exact roster/week
context. Neither cache establishes equivalence between published snapshots.
[Application identities](../src/fantasy_football/app/contracts.py) · [Baseline admission](../src/fantasy_football/app/background.py) · [Shared forecast](../src/fantasy_football/app/shared_forecast.py) · [Baseline reuse](../src/fantasy_football/reusable_baseline.py) · [Prepared execution](../src/fantasy_football/prepared_execution.py)

| Workflow and current implementation | Source and analytical dependencies | Compatibility, precision and reuse today |
| --- | --- | --- |
| Roster and weekly lineup guidance, implemented deterministic | Exact selected team, observed roster/slots and ownership, pregame week, verified changeable locks/actual scoring boundary, eligibility, reserve and slot rules, and full-game projections for the ordinary roster. Reuse of current roster facts requires source context. | Exact snapshot plus selected team and scoring week. The existing service validates pregame permission and complete legal assignments. No sampling precision applies. No proved cross-publication result reuse. |
| Free-agent and waiver candidate browsing and evaluation, implemented within eligibility | Current observed pool, roster/ownership, drop and protected-player permissions, holds, acquisition counters, waiver boundary and priority where supported, projections and exact requesting team/candidate universe. Paired full-season evaluation also depends on league-wide state, scoring and postseason inputs. | Deterministic screens have no probability precision. Paired analyses preserve requested coverage, candidate/state identity, matching baseline, precision and uncertainty. Waiver condition is modeled, with no claim success implication. Existing exact retained reopening only. |
| Explicit acquisition/drop scenarios, implemented | Ordered move and effective boundary, affected roster and ownership, source and permissions including observed overflow where allowed, approved acquisition rules, projections and the complete baseline/alternative execution inputs. | Exact scenario or candidate state, simulation configuration and paired paths. Incomplete results and unmet precision stay explicit. Do not reuse on a new roster merely because the selected player was unchanged. |
| Explicit trades and trade search, implemented within eligibility | Both team rosters and all committed legs/steps, timing, holdings, player locks, eligibility, legal roster capacity, deadlines and rules. Evaluated impact depends on full-horizon projections, scoring, model and path inputs. Untimed structural drafts and effective-week plans have different permissions. | Deterministic trade screens have no sampling precision. Retained paired outcomes require exact source, request, ordered state and compatible baseline. Search precision and coverage determine comparison claims. |
| Weekly matchup probabilities, separately gated | Verified matchup/period, both teams, model, locks, actuals/remainder, scoring and appropriate precision. Deterministic compatible pregame projected totals are implemented and have separate dependencies. | No current probabilistic compatibility or reuse contract. Existing lineup or season baseline results cannot fill it. |
| Playoff qualification and championship forecasts, implemented | Full source scope and eligible simulation mode, exact model/parameters, seed and absolute paths, projections, roster/ownership, manager/acquisition and IR policies, matchup periods, standings/scoring and postseason rules. Observed or partial-week mode also needs verified locks and actual/remainder authority. | Exact source/config and result provenance. Precision configuration and achieved coverage are independent of freshness. Eligible earlier display and exact same-request ensure reuse follow separate established gates. |
| No. 1 seed, bye, and extended seeding probabilities, separately gated | Exact format, verified seed and bye logic, authorized output definitions and precision. Deterministic seed display and retained placement distributions provide other evidence. | No promotion or reuse as an unsupported probabilistic estimand. Preserve existing output scopes. |

A directly observed ownership, slot, availability or projection change can
affect the relevant workflow without transaction attribution. A game-state
event should reassess a supported permission boundary or relevant model
input. It cannot imply a lock, score, settled matchup or valid live simulation.
Use existing exact admission when a dependency is unknown. Separate
user-visible source freshness, earlier-result availability and statistical
precision from analytical equivalence. A new publication ID is a signal to
check the dependency contract. Exact, approved equality could permit reuse
in a future narrow route. A recent result or an empty event list cannot
establish that equality.

The first R5 increment should accept one verified pair and one existing
standalone add/drop request or retained result, read the exact published and
retained identities and report only one disposition. Outcomes are
`compatible_reusable` under an existing approved exact contract,
`incompatible_changed_inputs` when a dependency demonstrably changed,
`potentially_affected` when a relevant effect needs further assessment,
`insufficient_evidence` for missing authority/coverage, and
`unsupported_analytical_state` where an existing admission gate disallows
the mode. Historical result availability is orthogonal to that disposition.
Initially require the existing exact identity for positive reuse. For
different snapshots, compare documented action dependencies and withhold
positive reuse until the complete dependency slice is proved and approved.

Use fixtures for an exact result repeat, an observed ownership change
without transaction attribution, a changed drop permission, missing versus
zero projection, changed rules or path/precision configuration, irrelevant
injury news, and a game start without verified locks or remainder. Include an
empty event list with changed evidence, duplicate-content publication
identities, and a remote competitor/standings change that can affect a
season-wide outcome even if the selected roster is identical. Require
deterministic reason codes, original result identity and zero jobs, writes,
cache modifications or policy changes. A later coordinator can consume the
read-only disposition after independent approval. R5 implementation and
Package 2C scheduling are outside R4C.

### R5A explicit standalone add/drop compatibility

R4C is accepted for offline game-state detection. Its 184 reported checks,
the 55-check documentation rerun, Ruff and diff checks support synthetic
publication transitions and authentic Week 14 already-final observations
only. The readiness repair is accepted as a substantive comparison, with
the original byte sequence unavailable. Authentic positive publication
replay, authoritative transaction attribution, authentic game-state
transitions, lock/live scoring and postseason advancement or continuation
remain open. The existing Week 15 task retains its five authorized triggers.

R5A implements the offline [add/drop assessor](../src/fantasy_football/app/add_drop_compatibility.py)
for an exact `ActionSearchRequest` with one requesting team, one incoming
player and one explicit drop. An input reference is either the original
request or the run and candidate IDs of a completed retained search. The
scope excludes candidate rankings, multi-move plans, trades, partial-week
execution and add-only proposals. The assessor uses the shared existing
initial-state preparation, including its overflow authorization, the
existing immediate acquisition enumerator constrained to the explicit move,
the standard simulation configuration constructor and existing request and
engine fingerprints. This work performs legality checks and constructs
configuration only. It does not execute a simulation.

| Disposition | Representative reasons and authority |
| --- | --- |
| `exact_reuse_eligible` | `exact_retained_request_and_source_verified` requires the same request and source, eligible move, exact stored request/result/candidate provenance, compatible build/model/configuration and path identity, and verified coverage and precision. This is an offline finding. No result is reused automatically. |
| `changed_analytical_inputs` | Specific request differences include `acquisition_player_changed`, `drop_player_changed`, `seed_or_path_identity_changed` and `precision_or_coverage_requirements_changed`. Verified source differences include `other_manager_roster_changed`, `projection_changed`, `waiver_priority_changed` and `automatic_manager_percent_owned_changed`. The finding describes inputs and does not predict a numerical result change. |
| `potential_analytical_impact` | `cross_snapshot_reuse_unapproved` when an ordered verified publication pair has no established dependency change. An empty event list does not demonstrate exact equivalence. |
| `insufficient_evidence` | Examples include `verified_publication_lineage_required`, `dependency_coverage_incomplete`, `retained_precision_or_coverage_insufficient` and `snapshot_identity_or_evidence_unverified`. A changed ruleset can cause `league_rules_differ` alongside a rejected comparison because R4A requires comparable rule scope. |
| `unsupported_analytical_state` | `verified_full_week_boundary_required`, `explicit_standalone_add_drop_required` or an existing unsupported authority. No partial-week permission can be inferred from a game event. |
| `invalid_transaction_request` | Examples include `acquisition_player_already_owned`, `drop_player_not_owned`, `drop_player_protected` and `add_drop_not_eligible`. This is separate from whether a completed older analysis remains visible. |

The requesting team's membership and slots are only part of the dependency
surface. Other team rosters and ownership affect modeled waiver, acquisition,
IR and lineup choices. Current player availability, drop authorization,
holds, initialized waiver ordering, acquisition counts and ledger evidence
feed transaction feasibility. The initialized ledger and counts are model
state, with no claim of a verified official transaction history. Current
and future player projections, injury/IR evidence, schedule and scoring
cutoffs, standings, league settings and approved manager behavior all
bound the analytical request. The automatic policy also consumes verified
`percentOwned` from source-linked player pages. A change for a player
outside the explicit move can therefore affect modeling even when the R4
event list is empty. Seed, absolute paths, draw configuration, sampling,
precision and coverage remain separate requirements.

Tests use disposable stores, synthetic source-backed publication pairs and
synthetic retained envelopes. They establish deterministic dispositions,
including exact provenance, failed reuse after a wrong retained candidate,
authorized same-source matching, changed requester/competitor state and
an indirect `percentOwned` dependency. They do not establish authentic
positive replay or actual numerical output differences. Earlier retained
results keep their original source, precision and coverage. No cache,
source, retained result or job is changed by R5A. The five authorized
Week 15 triggers remain in place. [R5A verification](VALIDATION.md#standalone-adddrop-compatibility-r5a)

### R5B compatibility for one explicitly timed trade

R5A was accepted for read-only standalone add/drop assessment. The reported
174 focused checks, subsequent 16-test rerun, Ruff and diff checks were
synthetic for positive publications and retained results. They established
the exact retained identity and precision gate, changed and potential input
dispositions, unsupported or insufficient evidence, and invalid transactions.
A different manager's roster and a non-target player's verified
`percentOwned` revised modeled dependencies, including a case with an empty
event list. Changed inputs do not prove changed numerical outcomes.
Cross-snapshot reuse remains unapproved.

The [R5B assessor](../src/fantasy_football/app/timed_trade_compatibility.py)
takes one `ManualScenarioRequest` with a selected effective week and one
atomic two-team transaction, plus either a reference request or the run ID
of one retained manual scenario. It uses the existing hypothetical transfer
ownership validator, player and roster lock evidence, league timing and
deadline rules, simulation configuration builder, and timed roster/lineup
permission preparation used by the application service. It checks explicit
legs, affected teams, declared changes and protected pins. Finite remaining
trade limits without evidence, unsupported scoring, and conflicting or
incomplete source authority are handled separately from an illegal selected
week, changed ownership, capacity failure or a disabled trade. The validated
boundary is hypothetical timing. It does not verify a pending or processed
ESPN transaction or its execution time.

R5A and R5B share the verified publication-pair comparison and dependency
checks. They cover participants and other teams' roster membership, ownership,
availability, waiver priority, initialized counters and ledger, roster and
IR permissions, standings, schedule/scoring and projections. Existing
initialized state is not authoritative ESPN transaction history. An outside
manager or player's projection, injury or ownership observation can affect
the league-wide model. Request assessment also binds the model and automatic
manager policy, seed, absolute path range, requested precision, ordered
trade legs and week. A source or request change can be consequential without
proving the final forecast differs. Missing lineage, partial scoring
authority, uncovered fields and incomparable rules remain conservative.
An empty change list cannot authorize cross-source reuse.

Exact retained assessment verifies the request, source, effective scenario
hash, affected teams, build, both numerical configurations and engine run
identities, model, seed, path range and requested precision identity. The
existing `ManualScenarioResult` reports matched paths, per-team paired
intervals and a precision configuration digest. It lacks an authoritative
achieved paired-precision flag for reuse assessment. R5B can mark identity
and matched coverage verified while returning
`retained_trade_achieved_precision_unverified`. An exact retained result can
still be reopened through existing history. R5B does not infer satisfaction
from requested precision, count alone or an interval reconstruction. Wrong
retained scenario identity, insufficient coverage and missing evidence
remain distinct findings. No request, cache or retained result is modified.
[Offline verification](VALIDATION.md#explicit-timed-trade-compatibility-r5b)

### R5C retained transaction freshness

R5C adds explicit `GET /api/v1/runs/{run_id}/freshness` for an exact saved
acquisition candidate or timed trade. Saved views can request it without
replacing the retained result. It reports original and latest verified source
identity and retrieval time, separate original coverage and achieved precision,
and the applicable R5 compatibility disposition and reasons. Changed inputs
flag potential impact without estimating it. Missing lineage or unverifiable
source evidence prevents a positive cross-snapshot claim. Unsupported shapes
stay unsupported. Only the saved result's original provenance is displayed as
its provenance. The read grants neither recomputation nor cross-snapshot reuse.

[PR #297](https://github.com/tdkelley2001/fantasy_football/pull/297) integrated
the accepted offline R4A?R4C boundary. Its reviewed head included regression
coverage for conflicting NFL participants even when game status is unchanged.
R5A, R5B and R5C are accepted for their demonstrated offline scopes. An exact
same-source result still requires exact retained identity, coverage and
achieved precision where required. Manual trade achieved precision remains
unverified under Package 2D. Cross-snapshot reuse and unattended operation
remain open.

## R6A advisory baseline admission

[R6A](../src/fantasy_football/app/baseline_admission_assessment.py) evaluates
one exact, opt-in shared baseline. It binds the authorized request to the latest
verified canonical publication for its league and season and to the existing
automatic baseline policy. Exact active and queued records require a live
future owned by the current coordinator and the same build. Matching retained
results must be unexpired, from that build, and pass the existing completeness,
precision and provenance predicate plus exact simulation, run and precision
fingerprints. An exact request from a manual submission can satisfy the same
analytical contract. An attachment does not adopt or change that job's origin,
cancellation authority or scheduling behavior.

| Decision | Representative reason codes |
| --- | --- |
| Attach active or queued | `exact_active_run`, `exact_queued_run` |
| Reuse retained | `exact_precision_satisfied_result` |
| Eligible new computation | `no_equivalent_run`, `existing_result_does_not_satisfy_contract` |
| Defer | `background_queue_full`, `background_result_storage_full`, coordinator resource error code |
| Withhold for evidence | `verified_source_identity_mismatch`, `source_is_not_latest_publication`, `equivalent_run_ownership_unverified` |
| Withhold unsupported or disabled | `request_outside_automatic_baseline_policy`, authoritative configuration error code, `automatic_maintenance_disabled` |

R6A is an internal read-only decision. It does not drive the existing offer,
reserve capacity, submit, retry, claim work or track durable pending intent.
The supervised execution route revalidates authorization, latest source and exact
request, reconciles existing work, checks capacity and records admission using
the coordinator. A prior advisory decision is never a reservation.

[PR #298](https://github.com/tdkelley2001/fantasy_football/pull/298) integrated the
independently reviewed offline R5 scope. R6A retains its offline advisory
acceptance. Package 1 unattended acceptance, Package 2C coordination, and
separately authorized authentic execution acceptance remain open. Package 3 stays paused.

## Remaining automation work and authority

The [2027 delivery targets](MASTER_PLAN.md#delivery-sequence-and-release)
separate supervised maintainer-only operation from unattended delivery.

| Slice | Dependency and acceptance gate |
|---|---|
| R5D shared forecast compatibility | Accepted read-only checks for exact-current, earlier, changed and withheld evidence. Cross-snapshot reuse remains unauthorized. |
| R6B durable maintenance intent | Offline intent storage and restart reconciliation are merged. |
| R6C event consolidation | The supervised workflow reopens the same exact intent for duplicate observations and reconciles older intents against the verified current publication. |
| R6D foreground/background fairness | A supervised maintenance attempt yields while any analysis is queued or running. The operator can recheck the pending intent when the coordinator is idle. |
| R6E atomic execution admission | Admission revalidates source, authorization, equivalent work and resources. An atomic attempt marker prevents duplicate dispatch after interruption, cancellation or result expiry. |
| R6F maintenance policy and monitoring | Explicit saved-observation polling and receipt recovery return settlement, intent, run and eligible retained forecast evidence. Hosted scheduling and authentic publication-to-forecast acceptance remain open. |

[PR #304](https://github.com/tdkelley2001/fantasy_football/pull/304) accepted and
merged the supervised saved-evidence R6C–R6F scope. Its admission cases use
synthetic source evidence and a stub worker. The real forecast and production
operation gates remain open. This acceptance assigns no R7 or R8 definitions.

### Authentic supervised publication and forecast delivery rehearsal

1. **Qualify saved evidence.** In isolated stores, inventory one approved prior
   canonical snapshot and one saved observation with a paired translated
   next-week candidate. Pin the league, season, scoring period, retrieval
   interval, raw-role digests, predecessor ID and canonical digest. Check the
   original copies before and after. The December 15 Week 14 observations prove
   settlement and rollover; their Week 14 player data cannot establish an
   eligible Week 15 publication. If no authorized candidate passes the existing
   classifier, stop at the evidence gate. Request only the specific missing
   evidence in a separate authorization.
2. **Stage and verify publication.** Use the existing supervised service in a
   disposable snapshot store with a separate empty run store. Start with
   `poll(publish=False, execute=False)`. Once the source pair is eligible and
   explicitly authorized for the rehearsal, use `poll(publish=True, execute=False)`
   and verify the receipt and exact canonical readback. Reopen it with
   `resume(observation_id)` and confirm a single exact intent, without creating
   a run. Confirm R6A eligibility, an idle coordinator and active resource policy.
3. **Request a bounded execution grant.** Propose one standard automatic
   baseline for that exact publication on the pinned host with the current
   coordinator policy. The existing request uses a 100-path minimum and
   1,000-path maximum with the existing precision checks and at most two engine
   workers subject to resource policy. Confirm the session stop time and existing
   cancellation control before submission. With authorization, call
   `resume(observation_id, execute=True)` once using the actual application
   service and coordinator. Stop on invalid provenance, unsupported state,
   admission failure, resource breach or a failed attempt. Observe or cancel
   through existing controls. No retry or replacement run is part of this proof.
4. **Verify retained delivery and recovery.** Correlate the receipt, publication,
   canonical digest, intent, attempt, exact request digest and run ID. Record
   completed and incomplete paths, achieved precision, expiry and source
   provenance. Read the exact run result and the shared forecast through the
   existing application endpoints. In an isolated application view verify
   Home and Playoff Race select the same eligible run and disclose source and
   precision. Reopen the stores and verify the same identity and no second
   admission after duplicate observation or replay. Use synthetic fault
   injection for destructive or irreversible failure cases. Preserve the
   receipt privately without extending result retention.
5. **Classify the result.** Report elapsed submit-to-retained time, actual
   worker participation and peak process-tree memory where measured and identify
   missing telemetry. One real run proves the scoped lifecycle only. Repeated
   weekly delivery, target-host restart/rollback, interactive performance,
   representative capacity, statistical sufficiency and formal release
   acceptance retain their separate criteria. Unattended activation and live
   retrieval require their own authorization.

#### Saved-evidence handoff for the operator

Keep the three verified December 15 observations at their original
dispositions: two unsettled observations and one verified rollover awaiting a
next-period candidate. Use the registered Week 15 task's existing read-only
`-Check` mode from its dedicated checkout after the scheduled windows.
The installed task targets Week 15. Its capture includes both league reads,
paginated Week 15 player evidence, the NFL schedule and the Week 15 scoreboard.
It does not supply a paired Week 16 analytical bundle. Check the imported
period and settlement format before proposing any additional collection.

When a separately authorized saved bundle exists, hand the decoded capture
record and original offline `EspnSourceBundle` to `classify_settlement(record,
cycle, candidate=bundle)`. Require `candidate_validated_by_adapter` and save
the candidate digest in the private receipt. Do not splice league reads across
observations. If the evidence fails, record the failed requirement once and
stop at this step. No new execution or publication case is needed to
reproduce an already established missing input.

In a disposable coordinator/store pair, supply
`read_observation=lambda: (record, bundle)` to
`SupervisedForecastMaintenance.poll` with the observed scheduled time,
an explicit session cutoff and the appropriate grant. Use
`publish=False, execute=False` for staging. With publication approval, repeat
with `publish=True, execute=False`, reopen by receipt ID with
`resume(observation_id, execute=False)`, verify the canonical digest and
durable intent, and use the R6A evaluator to record the exact advisory
disposition. Before any real run, return the publication and request digests,
host and code revision, effective worker and resource limits, normal path
budget, observation cutoff, cancellation control, stop conditions and
one-attempt budget for explicit authorization. No retiming or new task is
part of this procedure.
