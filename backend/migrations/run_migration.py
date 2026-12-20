"""Versioned PostgreSQL migration runner for the foundation platform."""

from __future__ import annotations

import argparse
import hashlib
import logging
from pathlib import Path

from sqlalchemy import text

from database.config import engine
from migrations.transaction_envelopes import execution_sql


logger = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).resolve().parent
MIGRATION_GLOB = "[0-9][0-9][0-9]_*.sql"

# Invalid historical SQL files are skipped and replaced by idempotent
# forward migrations with new version identifiers.


def _migration_files() -> list[Path]:
    # Rollbacks are operator-only scripts, never forward migrations or baseline
    # entries. Preserve the files and any existing migration history intact.
    files = sorted(
        (path for path in MIGRATIONS_DIR.glob(MIGRATION_GLOB)
         if not path.name.endswith("_rollback.sql")),
        key=lambda path: path.name,
    )
    # 084 seeds from the run registry. Its historical 999 filename cannot
    # be renamed: the filename and original bytes are ledger identities.
    registry = MIGRATIONS_DIR / "999_tensorphysics_run_registry.sql"
    console = MIGRATIONS_DIR / "084_tensor_eco_console.sql"
    if console in files:
        if registry not in files:
            raise RuntimeError("084_tensor_eco_console.sql requires 999_tensorphysics_run_registry.sql")
        files.remove(registry)
        files.insert(files.index(console), registry)
    return files


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _recorded_checksum_matches(version: str, checksum: str, existing: dict[str, str]) -> bool:
    if version not in existing:
        return False
    if existing[version] != checksum:
        raise RuntimeError(
            f"Applied migration checksum changed: {version}. "
            "Create a new numbered migration instead of editing history."
        )
    return True


def _reject_missing_recorded_migrations(files: list[Path], existing: dict[str, str]) -> None:
    missing = sorted(set(existing) - {path.name for path in files})
    if missing:
        raise RuntimeError("Applied migration files missing: " + ", ".join(missing))


def _ensure_version_table(connection) -> None:
    applied_at_type = "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP" if connection.dialect.name == "sqlite" else "TIMESTAMPTZ NOT NULL DEFAULT NOW()"
    connection.execute(text(f"""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version VARCHAR(255) PRIMARY KEY,
            checksum CHAR(64) NOT NULL,
            applied_at {applied_at_type}
        )
    """))


def run_pending_migrations(*, baseline: bool = False) -> list[str]:
    """Apply every unrecorded numbered SQL migration in one transaction.

    PostgreSQL executes each complete SQL file without splitting on semicolons,
    so DO blocks and functions remain valid. Reviewed historical outer transaction
    envelopes are removed in memory, without changing the ledger checksum.
    A transaction-scoped advisory lock
    prevents two backend replicas from migrating concurrently.

    ``baseline=True`` only records the current files. It is intentionally a CLI
    operation for adopting the runner on a database whose schema was previously
    managed manually; application startup never enables it automatically.
    """

    if engine.dialect.name == "sqlite":
        logger.info("SQLite schema is managed by Base.metadata.create_all; skipping PostgreSQL migrations")
        baseline_version = "sqlite_orm_baseline"
        baseline_checksum = hashlib.sha256(baseline_version.encode("utf-8")).hexdigest()
        with engine.begin() as connection:
            _ensure_version_table(connection)
            connection.execute(
                text("INSERT OR IGNORE INTO schema_migrations (version, checksum) VALUES (:version, :checksum)"),
                {"version": baseline_version, "checksum": baseline_checksum},
            )
        return []

    files = _migration_files()
    applied: list[str] = []
    with engine.begin() as connection:
        connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtext('foundation_schema_migrations'))")
        )
        _ensure_version_table(connection)
        existing = {
            row[0]: row[1]
            for row in connection.execute(
                text("SELECT version, checksum FROM schema_migrations")
            ).fetchall()
        }

        _reject_missing_recorded_migrations(files, existing)

        replaced_migrations = {
            "099_capability_evidence_sql.sql": (
                "SQLite AUTOINCREMENT/datetime syntax; replaced by "
                "099_z_capability_evidence_postgres.sql"
            ),
            "113_withheld_gates.sql": (
                "invalid PL/pgSQL RAISE placeholder count; replaced by "
                "113_z_withheld_gates_repair.sql"
            ),
        }
        for path in files:
            version = path.name
            raw = path.read_bytes()
            checksum = hashlib.sha256(raw).hexdigest()
            # Superseded SQL is never executed again, but an existing ledger
            # record must still bind to the original immutable source bytes.
            if _recorded_checksum_matches(version, checksum, existing):
                continue
            if version in replaced_migrations:
                logger.warning("Skipping superseded migration %s: %s", version, replaced_migrations[version])
                continue

            if not baseline:
                logger.info("Applying database migration %s", version)
                # psycopg2 paramstyle interpolation breaks on literal "%"
                # in SQL bodies (e.g. JSON accuracy fields); run through a raw
                # DBAPI cursor with no parameters so "%" passes untouched.
                dbapi_cursor = connection.connection.cursor()
                try:
                    dbapi_cursor.execute(execution_sql(version, raw))
                finally:
                    dbapi_cursor.close()

            connection.execute(
                text(
                    "INSERT INTO schema_migrations (version, checksum) "
                    "VALUES (:version, :checksum)"
                ),
                {"version": version, "checksum": checksum},
            )
            applied.append(version)

    action = "baselined" if baseline else "applied"
    logger.info("Database migrations %s: %s", action, applied or "none")
    return applied


def main() -> None:
    parser = argparse.ArgumentParser(description="Run foundation database migrations")
    parser.add_argument(
        "--baseline-existing",
        action="store_true",
        help="record numbered migrations without executing them",
    )
    args = parser.parse_args()
    applied = run_pending_migrations(baseline=args.baseline_existing)
    print("\n".join(applied) if applied else "No pending migrations")


if __name__ == "__main__":
    main()
