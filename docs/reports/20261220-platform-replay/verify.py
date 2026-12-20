"""Run the five affected suites against a fresh loopback PostgreSQL cluster."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

import fastapi
import pgserver
import psycopg2
import pytest
import sqlalchemy


class Outcome:
    def __init__(self):
        self.passed = 0
        self.failed = []
        self.skipped = []

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.append(report.nodeid)
        elif report.skipped:
            self.skipped.append(report.nodeid)
        elif report.when == "call":
            self.passed += 1


def main():
    if not __debug__:
        raise RuntimeError("Assertions are required")
    manifest = Path(__file__).with_name("inputs.json").read_bytes()
    inputs = json.loads(manifest)
    for name, expected in inputs["blobs"].items():
        blob = Path(name).read_bytes()
        assert hashlib.sha1(b"blob %d\0" % len(blob) + blob).hexdigest() == expected, name
    from factory_postgres_tcp import TemporaryTcpPostgres
    from tools.audit import full_migration_postgres_ci as replay

    result = {
        "scope": "five backend suites on a partial GitHub checkout",
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "verified_blobs": len(inputs["blobs"]),
        "python": sys.version.split()[0],
        "sqlalchemy": sqlalchemy.__version__,
    }
    binaries = Path(pgserver.__file__).parent / "pginstall/bin"
    with tempfile.TemporaryDirectory() as tmp:
        pg = TemporaryTcpPostgres(Path(tmp) / "pg", binaries=binaries)
        try:
            conn = psycopg2.connect(pg.get_uri())
            try:
                conn.autocommit = True
                with conn.cursor() as cursor:
                    cursor.execute("SHOW server_version")
                    result["postgresql"] = cursor.fetchone()[0]
                    cursor.execute("CREATE DATABASE " + replay.DB)
            finally:
                conn.close()
            dsn = pg.get_uri().rsplit("/", 1)[0] + "/" + replay.DB
            os.environ.update(
                ENVIRONMENT="test", DATABASE_URL=dsn, TENSOR_FULL_REPLAY_DSN=dsn,
                JWT_SECRET_KEY=secrets.token_hex(32), REFRESH_SECRET_KEY=secrets.token_hex(32),
            )
            output = subprocess.check_output(
                [sys.executable, "-m", "tools.audit.full_migration_postgres_ci"], text=True,
            )
            checks = [line for line in output.splitlines() if line.startswith("PASS:")]
            assert len(checks) == 3 and re.match(r"PASS: 99 forward SQL files applied", checks[-1])
            result["migration_checks"] = checks

            from database.config import SessionLocal, engine, Base
            from models import core  # noqa: F401 -- register startup models
            assert engine.dialect.name == "postgresql"
            suites = ["capability_delta", "delivery_semantics_eval", "delivery_state",
                      "kpi_api", "taskplane_infra"]
            outcome = Outcome()
            paths = ["backend/tests/test_" + name + ".py" for name in suites]
            rc = pytest.main(["--noconftest", "-q", "--tb=short", *paths], plugins=[outcome])
            result["pytest"] = dict(files=paths, passed=outcome.passed, failed=outcome.failed,
                                    skipped=outcome.skipped, exit_code=int(rc))

            from database import config
            from migrations import run_migration
            from services.database_readiness import database_health, schema_verification
            assert config.engine is engine is run_migration.engine
            app = fastapi.FastAPI()
            with SessionLocal() as session:
                before = database_health(session, app.state)
                assert before["status"] == "degraded"
                with schema_verification(app.state):
                    Base.metadata.create_all(bind=engine)
                    assert run_migration.run_pending_migrations() == []
                after = database_health(session, app.state)
                assert after["status"] == "healthy" and after["services"]["database_schema"] == "ready"
                result["readiness"] = {"before": before, "after": after}
            engine.dispose()
            assert not outcome.skipped and outcome.passed + len(outcome.failed) == 98
            Path("observed.json").write_text(json.dumps(result, indent=2) + "\n")
            return int(rc)
        finally:
            pg.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
