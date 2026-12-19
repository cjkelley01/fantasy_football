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
