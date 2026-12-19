"""Disposable PostgreSQL regression using actual migration 133 and actual runner.

No default database, no production data, no SQLite substitutes.
"""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path

import psycopg2
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

LOCK = "hashtext('foundation_schema_migrations')"
DB = "tensor_migration_atomicity_ci"
SAMPLE = "133_g_sample_base.sql"


def main():
    dsn = os.environ["TENSOR_MIGRATION_TEST_DSN"]
    url = make_url(dsn)
    if url.database != DB or url.host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Only the disposable local CI database is supported")
    if os.environ.get("DATABASE_URL") != dsn:
        raise RuntimeError("Runner and explicit disposable DSN must match")
    from migrations import run_migration as runner

    engine = runner.engine
    source = runner.MIGRATIONS_DIR / SAMPLE
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT current_database()")) == DB
        assert conn.scalar(text("SELECT to_regclass('public.g_samples')")) is None
        assert conn.scalar(text("SELECT to_regclass('public.schema_migrations')")) is None

    def other_session_can_lock():
        with engine.begin() as observer:
            return observer.scalar(text(f"SELECT pg_try_advisory_xact_lock({LOCK})"))

    # Reproduce the original raw cursor path in a separate test-only schema.
    class IntentionalRollback(Exception):
        pass

    try:
        with engine.begin() as conn:
            conn.execute(text(f"SELECT pg_advisory_xact_lock({LOCK})"))
            assert other_session_can_lock() is False
            conn.execute(text("CREATE SCHEMA baseline_probe"))
            conn.execute(text("SET LOCAL search_path TO baseline_probe"))
            cursor = conn.connection.cursor()
            try:
                cursor.execute(source.read_text(encoding="utf-8"))
            finally:
                cursor.close()
            assert other_session_can_lock() is True, "Expected raw COMMIT to release lock"
            raise IntentionalRollback
    except IntentionalRollback:
        pass
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('baseline_probe.g_samples')")) is not None
    print("BASELINE: historical raw COMMIT released advisory lock and persisted DDL")

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        shutil.copyfile(source, path / SAMPLE)
        bad = path / "134_intentional_failure.sql"
        bad.write_text("SELECT 1 / 0;\n", encoding="utf-8")
        runner.MIGRATIONS_DIR = path

        try:
            runner.run_pending_migrations()
        except (DBAPIError, psycopg2.Error) as exc:
            assert getattr(getattr(exc, "orig", exc), "pgcode", None) == "22012"
        else:
            raise AssertionError("Intentional SQL failure did not occur")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT to_regclass('public.g_samples')")) is None
            assert conn.scalar(text("SELECT to_regclass('public.schema_migrations')")) is None
        print("FIXED: later SQL failure rolled back real DDL and migration ledger")

        bad.unlink()
        observed = []

        def before_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("INSERT INTO schema_migrations"):
                observed.append(other_session_can_lock())
                assert observed[-1] is False, "Lock must survive historical SQL execution"

        event.listen(engine, "before_cursor_execute", before_insert)
        try:
            assert runner.run_pending_migrations() == [SAMPLE]
        finally:
            event.remove(engine, "before_cursor_execute", before_insert)
        assert observed == [False]
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT to_regclass('public.g_samples')")) is not None
            actual = conn.scalar(text("SELECT checksum FROM schema_migrations WHERE version=:v"), {"v": SAMPLE})
            assert actual == hashlib.sha256(source.read_bytes()).hexdigest()
        assert runner.run_pending_migrations() == []
        assert other_session_can_lock() is True
        print("FIXED: advisory lock held through ledger insert, original SHA256 recorded, replay idempotent")
    engine.dispose()


if __name__ == "__main__":
    main()
