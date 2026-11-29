# Mission execution supervision: Orca design adoption

## Goal and ownership

The maintainer requested useful improvements from `stablyai/orca` on 2026-11-29.
This change strengthens TensorPlatform's existing domain-neutral mission harness:
observed execution history, cancellation after loss of ownership, and periodic
settlement of expired claims. Numerical validation and other domain acceptance
rules remain with their existing evaluators.

The baseline is TensorPlatform `2058ff23d4ff80c58a9457d4ca96c265350007bf`.
The baseline already had transactional claim tokens, `FOR UPDATE` ownership
checks, suspend/resume, acceptance gates, worktrees, and resident worker loops.
Those are reused. This change does not introduce another mission queue.

## Implemented behavior

| Concern | Change | Acceptance boundary |
|---|---|---|
| Task versus execution | Migration 128 observes each ownership interval in `tensor_mission_execution_attempts`; claim/reclaim return a public `attempt_id` | Public IDs are independent of secret claim tokens; the existing token remains the mutation credential |
| Execution history | `GET /api/v1/tensor/missions/{id}/attempts`, cursor pagination, and `execution_attempt` on mission detail | Tenant-scoped; no raw result payloads or claim tokens; settled history is immutable |
| Legacy work | Existing active execution is recorded when next observed; historical start times remain null | No reconstruction of unobserved history or retroactive success claims |
| Lost ownership | The worker stops local execution on authoritative heartbeat rejection or a stop instruction, and after a bounded heartbeat outage | Native child process groups are cancelled; OpenHands in-flight SDK operations retain SDK-specific limits |
| Startup | A worker must receive a confirmed running response before preparing worktrees or invoking a model | An uncertain start preserves the workspace for later inspection |
| Idle recovery | Both backend applications can run the same bounded PostgreSQL lease supervisor | Expired work becomes failed with audit evidence; it is not automatically retried or approved |
| Operator visibility | Both existing mission detail consoles show execution history and the separate acceptance decision | A submitted execution remains distinct from an accepted task or merged change |

Real integration also exposed three existing fresh-install blockers on this
path. Repository admission now honors the configured factory project path,
including linked Git worktrees. Forward migration 129 reconciles nullable,
undeclared acceptance criteria with the existing API; it preserves the frozen
criteria protection trigger. Migration 130 supplies the existing board-ledger
schema needed by task-key admission, without seeding anchors or modifying an
existing ledger. These fixes retain the existing admission checks.

The versioned additive API contract is
[`mission_execution_attempts.v1.json`](../../backend/contracts/mission_execution_attempts.v1.json).
Existing request bodies and status vocabulary are unchanged. An attempt is an
observed ownership interval; its `mission_budget_used` is a cumulative mission
snapshot and must not be summed across attempts as per-attempt spending.

## Deployment and recovery

Apply reviewed migrations through the existing migration mechanism before
deploying API code that reads the new ledger. Migrations 128–130 are forward,
idempotent migrations. Test database bootstrap discovers them automatically. The lightweight
resident application now mounts the existing lifecycle router, with its original
role and tenant checks, so its suspend/resume endpoints are available too.

The resident supervisor is explicitly enabled:

```text
TP_MISSION_SUPERVISION_ENABLED=true
TP_MISSION_SUPERVISION_POLL_SECONDS=15
TP_MISSION_SUPERVISION_BATCH_LIMIT=100
```

Defaults are disabled / 15 seconds / 100 rows. The existing lazy reap inside
`/claim` remains available. Each supervised sweep skips locked rows, expires
claims after 240 seconds without heartbeat, and writes the mission failure,
session state, lifecycle log, and session event in one transaction. It leaves
queued, suspended, awaiting-acceptance and awaiting-merge work untouched.

The background supervisor waits 300 seconds after startup. After an observed
database failure it performs read-only connection probes; a successful probe
starts a full new 300-second grace period. Both background and `/claim` reaping
respect this guard. It runs no overlapping sweeps.
Shutdown waits for its in-flight transaction. The health endpoint reports enabled,
running, warmup, database recovery, sweep count, last successful sweep, and error class, without
exposing worker payloads or credentials. A service manager must still keep the
backend and worker processes alive; this change does not install a production
service or configure credentials.

Maintenance uses a separate one-connection PostgreSQL pool with five-second
connection/pool waits, ten-second statement and one-second lock timeouts, and a
ten-second batch budget checked between atomic row settlements. These bounds
do not provide a hard client deadline for every possible network black hole.
The application injects its canonical session-event writer; the supervision
service has no dependency on domain API modules and adds no second SQL writer.

The worker's default heartbeat-loss window is 120 seconds. Its configurable
window is capped below the 240-second server timeout; request time counts toward
the window. Brief transport failures can recover, while authoritative rejection
stops work immediately. A lost worker does not submit a fabricated completion or
clean a workspace after observing that it no longer owns the claim.

Rollback: deploy the previous API/worker versions, disable the background
supervisor, and disable the observation trigger if necessary. Preserve the
ledger for audit. No destructive down-migration is supplied.

## Verification commands

```bash
python -m pytest -q tests/test_mission_attempts_standalone.py
python -m pytest -q tools/agent/test_worker_mission_supervision.py
python -m pytest -q tests/factory/test_mission_execution_attempts.py \
  tests/factory/test_mission_supervision.py \
  tests/factory/test_agent_control_plane.py \
  tests/factory/test_schema_migrations.py
python -m pytest -q tests/factory tests/test_mission_attempts_standalone.py \
  tools/agent/test_worker_mission_supervision.py

# On hosts where Unix-domain sockets are unavailable:
FACTORY_TEST_PG_TRANSPORT=tcp python -m pytest -q tests/factory \
  tests/test_mission_attempts_standalone.py tools/agent/test_worker_mission_supervision.py
```

`tests/test_mission_attempts_standalone.py` runs the real PostgreSQL migration and
trigger invariants in PostgreSQL single-user mode, without a listening socket.
The factory tests use an isolated PostgreSQL server and the actual FastAPI
routers; they cover tenant isolation, claim/reclaim races, stop/suspend,
transaction rollback, and settlement without incoming claim requests. The
worker tests run production control methods with HTTP/clock fault injection,
an actual slow-stream HTTP endpoint, and real native subprocess cancellation.
The opt-in TCP test fixture initializes a new temporary PostgreSQL cluster,
listens only on loopback with generated credentials, and accepts no external DSN.
Optional OpenHands imports are interface
stubs in that suite; these tests do not certify a live SDK/model integration.

The existing `Resident community` workflow runs the complete factory suite plus
the standalone PostgreSQL and worker supervision tests. A build matrix checks
both frontends with `npm ci` and `npm run build`. Production deployment and a
paid model run are separate gates.

### Observed local results (2026-11-29)

| Evidence | Result |
|---|---|
| Complete resident CI test command, TCP PostgreSQL transport | 263 passed, 0 failed, 0 errors, 0 skipped; 19.85 seconds |
| Composition of that run | 221 factory tests, 11 standalone PostgreSQL trigger tests, 31 worker supervision tests |
| Status vocabulary and canonical event-writer audit (`tools/contracts/vocab_contract_audit.py --dry-run`) | 22/22 checks, zero contract differences |
| Both production frontend builds | Passed; console 8.54 seconds, factory 6.91 seconds |
| Vue component-script behavior checks with fixture APIs | Five scenarios per console: refresh, pagination, routing, error retention, acceptance state |
| Full-project `vue-tsc` | Nine existing diagnostics in each console, identical to the exported baseline; not a passing full typecheck |
| Structural domain-surface gate | Two pre-existing dependency findings, reproduced at the baseline; no new finding after injecting the event writer |
| Production / live OpenHands SDK or paid model run | Not performed |

The local combined run uses Python 3.12 and bundled PostgreSQL 16.2. Repository
CI uses its configured Python 3.11 environment and remains a separate check.
Independent review covers the ledger's immutability and tenant/token boundary,
worker cancellation, supervisor recovery, and forward-schema compatibility.

## Provenance and review

- Accountable human maintainer: `cxs503`.
- Producer: ChatGPT / GPT-6 Astra Pro; task `/root` with delegated implementation
  tasks `/root/mission_attempts`, `/root/platform_inventory`, and
  `/root/orca_alternatives`. Exact provider build identifier: unknown.
- Risk: R2, additive platform capability and database observation migration.
  The maintainer's request authorizes implementation; merge/release follows the
  repository's [Agent Contribution Policy](../governance/AGENT_CONTRIBUTION_POLICY.md).
- Upstream reference: Orca commit
  [`9f6effb781c69a731f51912fdb509aa9cab2dafa`](https://github.com/stablyai/orca/tree/9f6effb781c69a731f51912fdb509aa9cab2dafa),
  MIT license. Design reference only; no upstream source was copied or vendored,
  and no new runtime dependency was added.
- Relevant upstream design: [task/dispatch ownership and heartbeat](https://orca.dev/docs/cli/orchestration),
  [worker report settlement](https://github.com/stablyai/orca/blob/9f6effb781c69a731f51912fdb509aa9cab2dafa/src/main/runtime/orchestration/db/dispatch-context/worker-report-settlement.ts),
  [task start/claim](https://github.com/stablyai/orca/blob/9f6effb781c69a731f51912fdb509aa9cab2dafa/src/main/runtime/orchestration/db/tasks/task-start-claim.ts).
- Separate agent review found and corrected missing final-heartbeat capture in
  the ledger, an SDK executor-wrapper compatibility risk in the worker, and
  recovery grace that could be bypassed or exhausted during a long DB outage.
  Source review, tests, integration, and production status must be reported
  separately in the PR; agent review is not a human signature.

## Deliberate limits

This increment does not implement provider switching, event-source webhook
subscriptions, automatic side-effect retries, arbitrary process checkpoints,
cross-host workspace fencing, or scientific acceptance. It supplies the observed
execution and stop/recovery foundation on which those capabilities can safely
build. In-flight external side effects cannot in general be rolled back by
cancelling a local process.
