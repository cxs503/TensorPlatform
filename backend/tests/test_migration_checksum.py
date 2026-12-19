"""Checksum regression: historical superseded records remain immutable."""
import hashlib
import sqlite3

import pytest

from migrations.run_migration import _recorded_checksum_matches


@pytest.mark.parametrize('version', ['099_capability_evidence_sql.sql', '113_withheld_gates.sql', '133_g_sample_base.sql'])
def test_ledger_checksum(version, tmp_path):
    path = tmp_path / version
    path.write_bytes(b'SELECT 1;\n')
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    with sqlite3.connect(tmp_path / 'ledger.db') as db:
        db.execute('CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, checksum TEXT NOT NULL)')
        assert not _recorded_checksum_matches(version, sha, dict(db.execute('SELECT version, checksum FROM schema_migrations')))
        db.execute('INSERT INTO schema_migrations VALUES (?, ?)', (version, sha))
        ledger = dict(db.execute('SELECT version, checksum FROM schema_migrations'))
        assert _recorded_checksum_matches(version, sha, ledger)
        path.write_bytes(b'SELECT 2;\n')
        with pytest.raises(RuntimeError, match='Applied migration checksum changed'):
            _recorded_checksum_matches(version, hashlib.sha256(path.read_bytes()).hexdigest(), ledger)


def test_empty_record_is_not_unrecorded():
    with pytest.raises(RuntimeError):
        _recorded_checksum_matches('x', 'a'*64, {'x': ''})
