"""Fresh PostgreSQL replay of the actual ORM and all forward migrations.

This entrypoint is restricted to a fresh disposable loopback CI database.
It never baselines an existing schema or changes historical SQL files.
"""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url

DB = "tensor_full_migration_replay_ci"
SUPERSEDED = {"099_capability_evidence_sql.sql", "113_withheld_gates.sql"}


def main():
    dsn = os.environ["TENSOR_FULL_REPLAY_DSN"]
    url = make_url(dsn)
    if (url.get_backend_name() != "postgresql"
            or url.host not in {"127.0.0.1", "localhost"}
            or url.database != DB
            or os.environ.get("DATABASE_URL") != dsn):
        raise RuntimeError("Only the explicit disposable local PostgreSQL CI database is supported")

    from database.config import Base, engine
    from migrations import run_migration as runner
    from models import core  # noqa: F401 -- register startup ORM metadata

    with engine.connect() as conn:
        assert conn.scalar(text("SELECT current_database()")) == DB
        assert not inspect(conn).get_table_names(schema="public"), "Database must be empty"

    original_dir = runner.MIGRATIONS_DIR
    # Check the production runner against a deliberately incorrect ledger row,
    # with actual historical bytes in a temporary directory. No historical file
    # or production ledger is modified. Remove the disposable probe table only.
    version = "099_capability_evidence_sql.sql"
    with tempfile.TemporaryDirectory() as directory:
        probe = Path(directory)
        shutil.copyfile(original_dir / version, probe / version)
        with engine.begin() as conn:
            runner._ensure_version_table(conn)
            conn.execute(text("INSERT INTO schema_migrations (version, checksum) VALUES (:v, :c)"),
                         {"v": version, "c": "0" * 64})
        runner.MIGRATIONS_DIR = probe
        try:
            try:
                runner.run_pending_migrations()
            except RuntimeError as exc:
                assert f"Applied migration checksum changed: {version}" in str(exc)
            else:
                raise AssertionError("Superseded recorded checksum mismatch was not rejected")
            print("PASS: actual PostgreSQL runner rejects superseded recorded checksum mismatch", flush=True)
            # Keep the ledger row but remove only the temporary copy of its
            # historical file. Missing history must also block execution.
            (probe / version).unlink()
            try:
                runner.run_pending_migrations()
            except RuntimeError as exc:
                assert f"Applied migration files missing: {version}" in str(exc)
            else:
                raise AssertionError("Missing recorded migration was not rejected")
            print("PASS: actual PostgreSQL runner rejects missing recorded migration", flush=True)
        finally:
            runner.MIGRATIONS_DIR = original_dir
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE schema_migrations"))

    # Match the production application's startup order. Do not execute
    # baseline=True; all forward SQL must really execute.
    Base.metadata.create_all(bind=engine)
    expected = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(original_dir.glob("[0-9][0-9][0-9]_*.sql"))
        if not path.name.endswith("_rollback.sql") and path.name not in SUPERSEDED
    }
    assert expected, "No migrations discovered"
    print(f"Replaying {len(expected)} actual forward migrations", flush=True)
    applied = runner.run_pending_migrations()
    # Independently state the one reviewed historical dependency; do not
    # derive the oracle from the runner's own ordering helper.
    order = sorted(expected)
    order.remove("999_tensorphysics_run_registry.sql")
    order.insert(order.index("084_tensor_eco_console.sql"), "999_tensorphysics_run_registry.sql")
    assert applied == order
    with engine.connect() as conn:
        actual = dict(conn.execute(text("SELECT version, checksum FROM schema_migrations")).fetchall())
        assert actual == expected, "Version or SHA256 ledger mismatch"
        columns = {item["name"] for item in inspect(conn).get_columns("users")}
        assert {"id", "username", "hashed_password", "features"} <= columns
    assert runner.run_pending_migrations() == [], "Second replay must be a no-op"
    with engine.connect() as conn:
        assert dict(conn.execute(text("SELECT version, checksum FROM schema_migrations")).fetchall()) == expected
    print(f"PASS: {len(expected)} forward SQL files applied, exact SHA256 ledger, users schema, idempotent replay")
    engine.dispose()


if __name__ == "__main__":
    main()
