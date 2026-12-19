"""A forward migration scan must never select an operator rollback script."""
from migrations import run_migration


def test_forward_scan_excludes_audit_rollback(monkeypatch, tmp_path):
    names = [
        "115_audit_readonly_views.sql",
        "115_audit_readonly_views_rollback.sql",
        "115_self_heal_ledger.sql",
        "116_future_rollback.sql",
        "117_rollback_policy.sql",
        "add_indexes.sql",
    ]
    for name in names:
        (tmp_path / name).touch()
    monkeypatch.setattr(run_migration, "MIGRATIONS_DIR", tmp_path)
    assert [p.name for p in run_migration._migration_files()] == [
        "115_audit_readonly_views.sql",
        "115_self_heal_ledger.sql",
        "117_rollback_policy.sql",
    ]
    assert all((tmp_path / name).is_file() for name in names)


def test_rollback_only_directory_has_no_forward_migrations(monkeypatch, tmp_path):
    rollback = tmp_path / "115_audit_readonly_views_rollback.sql"
    rollback.touch()
    monkeypatch.setattr(run_migration, "MIGRATIONS_DIR", tmp_path)
    assert run_migration._migration_files() == []
    assert rollback.is_file()


def test_forward_migration_sort_order_is_preserved(monkeypatch, tmp_path):
    names = ["130_new.sql", "008_first.sql", "099_z_replacement.sql", "099_old.sql"]
    for name in names:
        (tmp_path / name).touch()
    monkeypatch.setattr(run_migration, "MIGRATIONS_DIR", tmp_path)
    assert [p.name for p in run_migration._migration_files()] == sorted(names)
