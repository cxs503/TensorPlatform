"""Keep the historical registry identity while satisfying its SQL dependency."""
import pytest

from migrations import run_migration as runner

REGISTRY = "999_tensorphysics_run_registry.sql"
CONSOLE = "084_tensor_eco_console.sql"


def _files(tmp_path, monkeypatch, names):
    for name in names:
        (tmp_path / name).write_text("SELECT 1;\n")
    monkeypatch.setattr(runner, "MIGRATIONS_DIR", tmp_path)
    return [path.name for path in runner._migration_files()]


def test_registry_precedes_console_without_reordering_other_files(tmp_path, monkeypatch):
    names = [REGISTRY, "085_tensor_workspace.sql", CONSOLE,
             "083_pipeline_evaluation_record_name.sql", "115_audit_readonly_views_rollback.sql"]
    assert _files(tmp_path, monkeypatch, names) == [
        "083_pipeline_evaluation_record_name.sql", REGISTRY, CONSOLE,
        "085_tensor_workspace.sql"]


def test_missing_registry_fails_closed(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError, match="requires 999_tensorphysics_run_registry.sql"):
        _files(tmp_path, monkeypatch, [CONSOLE])


def test_isolated_checksum_probe_needs_no_console_dependency(tmp_path, monkeypatch):
    assert _files(tmp_path, monkeypatch, ["099_capability_evidence_sql.sql"]) == [
        "099_capability_evidence_sql.sql"]


def test_registry_without_console_keeps_original_order(tmp_path, monkeypatch):
    assert _files(tmp_path, monkeypatch, [REGISTRY, "083_pipeline_evaluation_record_name.sql"]) == [
        "083_pipeline_evaluation_record_name.sql", REGISTRY]
