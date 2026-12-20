# TensorPlatform focused integration replay, 2026-12-20

**Result: 97 passed, one failed, none skipped.** The test process exited 1. The single-service Compose guard detects the existing separate stall detector. This replay changes neither the deployment nor the guard.

A partial checkout at 6892a219 included eleven nonoverlapping changes from #1506, #1507, #1509 and #1510. The inputs file records each head and every one of the 270 Git blobs, with no data copied into this report. The supervisor conflict is still present. These five files are a focused diagnostic. The complete GitHub Actions red ratchet and domain approval remain outstanding.

## Reproduce

Use a disposable, unprivileged Linux environment with an existing clone. Run from the repository root with this evidence branch checked out. Fetch the pinned commits first if the local Git object database lacks the four PR heads. The local run used Python 3.12.16, pgserver 0.1.4 (PostgreSQL 16.2), psycopg2-binary 2.9.13, SQLAlchemy 2.0.51, FastAPI 0.133.1, PyYAML 6.0.3, pytest 9.1.1 and the factory import dependencies. Actions uses its own pinned environment.

```bash
git fetch origin refs/pull/1506/head refs/pull/1507/head refs/pull/1509/head refs/pull/1510/head
report="$PWD/docs/reports/20261220-platform-replay"
work=$(mktemp -d)
python "$report/prepare.py" "$work/source"
cd "$work/source"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=.:backend:tests python -B "$report/verify.py"
```

The runner verifies every selected Git blob, creates an isolated loopback cluster with random temporary credentials, replays the actual PostgreSQL migration checks, runs the five suites, and checks readiness on the same engine after KPI test collection. It writes `observed.json` to the temporary source directory and returns pytest's original status. The committed [machine result](observed.json) was reproduced byte-for-byte after fresh materialization from local Git objects. An identical dependency environment is required for identical version fields.

## Observations

- PostgreSQL rejected both invalid migration records. All 99 forward files, the exact ledger, the users schema and the idempotent second replay passed.
- The database was reachable before schema verification, with degraded health. After verification it was healthy with the schema ready.
- Moving the independent detector into the supervisor would change its lifetime and rollback behavior. No such change was made. This branch records evidence only and carries no approval.
