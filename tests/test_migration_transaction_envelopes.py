"""Regression for reviewed historical envelopes, without rewriting SQL assets."""
import hashlib
from pathlib import Path

import pytest

from backend.migrations.transaction_envelopes import LEGACY_ENVELOPES, execution_sql

MIGRATIONS = Path(__file__).resolve().parents[1] / "backend" / "migrations"
SAMPLE = "133_g_sample_base.sql"
SUPERSEDED = {"099_capability_evidence_sql.sql", "113_withheld_gates.sql"}


def test_real_historical_sample():
    raw = (MIGRATIONS / SAMPLE).read_bytes()
    sql = execution_sql(SAMPLE, raw)
    expected = raw.decode("utf-8").replace("BEGIN;\n", "", 1)
    expected = expected[:expected.rindex("COMMIT;")] + expected[expected.rindex("COMMIT;") + len("COMMIT;\n"):]
    assert sql == expected
    assert "CREATE TABLE IF NOT EXISTS g_samples" in sql
    assert (MIGRATIONS / SAMPLE).read_bytes() == raw


def test_modified_known_blob_refuses():
    raw = (MIGRATIONS / SAMPLE).read_bytes()
    with pytest.raises(RuntimeError, match="blob changed"):
        execution_sql(SAMPLE, raw + b"\n-- changed\n")


@pytest.mark.parametrize("sql", ["BEGIN;\nSELECT 1;\nCOMMIT;\n",
                                "-- comment\nBEGIN;\nSELECT 1;",
                                "SELECT 1;\nCOMMIT;\n"])
def test_unreviewed_standalone_outer_boundary_refuses(sql):
    with pytest.raises(RuntimeError, match="Unreviewed"):
        execution_sql("999_unknown.sql", sql.encode())


@pytest.mark.parametrize("sql", ["-- BEGIN;\nSELECT 1;\n-- COMMIT;\n",
                                "DO $$\nBEGIN\nPERFORM 1;\nEND;\n$$;\n",
                                "SELECT 'BEGIN; COMMIT; 100%';\n", ""])
def test_non_envelope_is_byte_preserving(sql):
    assert execution_sql("999_plain.sql", sql.encode()) == sql


def test_repository_migration_corpus():
    for name in LEGACY_ENVELOPES:
        path = MIGRATIONS / name
        raw = path.read_bytes()
        before = hashlib.sha256(raw).hexdigest()
        sql = execution_sql(name, raw)
        lines = raw.decode("utf-8").splitlines(keepends=True)
        significant = [i for i, line in enumerate(lines)
                       if line.strip() and not line.lstrip().startswith("--")]
        expected = "".join(line for i, line in enumerate(lines)
                           if i not in {significant[0], significant[-1]})
        assert sql == expected, name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == before, name
    for path in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
        if path.name in SUPERSEDED or path.name.endswith("_rollback.sql"):
            continue
        execution_sql(path.name, path.read_bytes())
