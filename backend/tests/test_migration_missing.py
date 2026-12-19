"""An applied ledger row must still have its immutable source file."""
import hashlib
import sqlite3

import pytest

from migrations.run_migration import _reject_missing_recorded_migrations


@pytest.mark.parametrize("version", ["084_tensor_eco_console.sql", "099_capability_evidence_sql.sql"])
def test_missing_recorded_file_is_rejected(tmp_path, version):
    path = tmp_path / version
    path.write_bytes(b"SELECT 1;\n")
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    with sqlite3.connect(tmp_path / "ledger.db") as db:
        db.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, checksum TEXT NOT NULL)")
        db.execute("INSERT INTO schema_migrations VALUES (?, ?)", (version, checksum))
        existing = dict(db.execute("SELECT version, checksum FROM schema_migrations"))
        _reject_missing_recorded_migrations([path], existing)
        path.unlink()
        with pytest.raises(RuntimeError, match="Applied migration files missing: " + version):
            _reject_missing_recorded_migrations(list(tmp_path.glob("*.sql")), existing)


def test_unrecorded_forward_files_are_allowed(tmp_path):
    _reject_missing_recorded_migrations([tmp_path / "084_tensor_eco_console.sql"], {})


def test_missing_names_are_deterministic():
    with pytest.raises(RuntimeError, match="Applied migration files missing: a.sql, z.sql"):
        _reject_missing_recorded_migrations([], {"z.sql": "a" * 64, "a.sql": "b" * 64})
