"""Schema-drift guard for the factory test database.

m1625 CI red: ``services.factory_bootstrap.bootstrap_development_database`` applied a
hand-maintained list of migration files (084, 086..093 + soul 094), so
``090_tensor_reports`` / ``095_mission_lifecycle`` / ``096_report_gate`` never reached
the test database although the API already selected
``tensor_dev_missions.report_id`` / ``.fail_stage``:

    psycopg2.errors.UndefinedColumn: column "report_id" of relation
    "tensor_dev_missions" does not exist

These tests pin the invariant instead of the file list: every numbered migration after
the console base is applied, and every column those migrations add to the factory tables
really exists in the bootstrapped schema.
"""
from pathlib import Path
import re
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from mission_goals import regression_goal

from services.factory_bootstrap import (
    BASE_PREFIX,
    MIGRATIONS_DIR,
    PRODUCTION_ONLY,
    REPLACED_MIGRATIONS,
    factory_migration_files,
)

FACTORY_TABLES = ("tensor_dev_missions", "campaign_plans", "feature_ledger")


def _numbered_migrations() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"), key=lambda p: p.name)


def _added_columns(table: str) -> dict[str, str]:
    """{column: migration file} for ``ALTER TABLE <table> ADD COLUMN`` in migrations."""
    added: dict[str, str] = {}
    pattern = re.compile(r"ADD COLUMN IF NOT EXISTS\s+(\w+)")
    for path in _numbered_migrations():
        for statement in path.read_text().split(";"):
            if re.search(rf"ALTER TABLE\s+{table}\b", statement):
                for column in pattern.findall(statement):
                    added.setdefault(column, path.name)
    return added


def _columns(engine, table: str) -> set[str]:
    with engine.begin() as db:
        return {
            row[0]
            for row in db.execute(
                text("SELECT column_name FROM information_schema.columns "
                     "WHERE table_schema = 'public' AND table_name = :t"),
                {"t": table},
            )
        }


def test_every_migration_after_the_console_base_is_applied():
    """A new numbered migration must not be silently skipped by the bootstrap."""
    applied = [path.name for path in factory_migration_files()]
    later = [path.name for path in _numbered_migrations()
             if int(path.name.split("_", 1)[0]) > BASE_PREFIX]
    skipped = [name for name in later if name not in applied]

    allowed_skips = set(PRODUCTION_ONLY) | set(REPLACED_MIGRATIONS)
    assert set(skipped) <= allowed_skips, f"unlisted skip: {skipped}"
    assert all(PRODUCTION_ONLY[name].strip() for name in skipped if name in PRODUCTION_ONLY), \
        "PRODUCTION_ONLY entries must carry a reason"
    assert all(REPLACED_MIGRATIONS[name].strip() for name in skipped if name in REPLACED_MIGRATIONS), \
        "REPLACED_MIGRATIONS entries must carry a reason"
    assert "099_z_capability_evidence_postgres.sql" in applied
    assert "113_z_withheld_gates_repair.sql" in applied
    expected = sorted(name for name in later if name not in allowed_skips)
    assert applied == expected, "factory migrations must run in filename order"


def test_mission_columns_added_by_migrations_exist(factory):
    expected = _added_columns("tensor_dev_missions")
    # columns the control-plane / mission-lifecycle API reads today
    assert {"report_id", "report_owed", "fail_stage"} <= set(expected)
    missing = sorted(set(expected) - _columns(factory["engine"], "tensor_dev_missions"))
    assert not missing, f"tensor_dev_missions missing {missing} (declared by migrations)"


def test_campaign_plan_columns_added_by_migrations_exist(factory):
    expected = _added_columns("campaign_plans")
    assert expected, "campaign_plans migrations should add columns"
    missing = sorted(set(expected) - _columns(factory["engine"], "campaign_plans"))
    assert not missing, f"campaign_plans missing {missing} (declared by migrations)"


def test_factory_tables_exist(factory):
    for table in FACTORY_TABLES:
        assert _columns(factory["engine"], table), f"{table} was not created"


def test_mission_acceptance_snapshot_columns_are_migrated(factory):
    expected = {
        "acceptance_criteria", "acceptance_criteria_sha256",
        "acceptance_criteria_frozen_at", "acceptance_criteria_version",
        "acceptance_criteria_freeze_source",
    }
    missing = sorted(expected - _columns(factory["engine"], "tensor_dev_missions"))
    assert not missing, f"mission acceptance snapshot columns missing: {missing}"


def _replay_migration(engine, filename):
    # Each forward migration owns its BEGIN/COMMIT, just as during bootstrap.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
        db.exec_driver_sql((MIGRATIONS_DIR / filename).read_text(),
                           execution_options={"no_parameters": True})


def test_acceptance_compatibility_migration_preserves_snapshots_and_trigger_on_replay(factory):
    for criteria in (None, [{"statement": "Retain this declared acceptance contract"}]):
        response = factory["client"].post(
            "/api/v1/tensor/missions", headers=factory["headers"](2), json={
                "goal": regression_goal(
                    "Preserve acceptance snapshots and the integrity trigger on migration replay.",
                    test_acceptance_compatibility_migration_preserves_snapshots_and_trigger_on_replay,
                ),
                "repo": "factory-project",
                "acceptance_criteria": criteria,
            },
        )
        assert response.status_code == 200, response.text
    with factory["engine"].begin() as db:
        # Preserve the pre-111-compatible default as well as the two API contracts.
        db.execute(text("""INSERT INTO tensor_dev_missions (organization_id, goal, repo)
                           VALUES (1, 'Legacy default acceptance snapshot', 'factory-project')"""))
    snapshot_sql = text("""
        SELECT id, acceptance_criteria, acceptance_criteria_sha256,
               acceptance_criteria_frozen_at, acceptance_criteria_version,
               acceptance_criteria_freeze_source
        FROM tensor_dev_missions ORDER BY id
    """)
    trigger_sql = text("""
        SELECT oid, tgenabled, pg_get_triggerdef(oid) FROM pg_trigger
        WHERE tgrelid = 'tensor_dev_missions'::regclass
          AND tgname = 'trg_protect_frozen_mission_acceptance_criteria'
    """)
    with factory["engine"].connect() as db:
        before = db.execute(snapshot_sql).all()
        trigger_before = db.execute(trigger_sql).one()
    assert {row.acceptance_criteria_freeze_source for row in before} == {
        "not_declared", "mission_created", "legacy_unfrozen",
    }
    assert trigger_before.tgenabled == "O"
    for _ in range(2):
        _replay_migration(factory["engine"], "129_mission_undeclared_acceptance.sql")
        with factory["engine"].connect() as db:
            assert db.execute(snapshot_sql).all() == before
            assert db.execute(trigger_sql).one() == trigger_before
            assert db.execute(text("""
                SELECT is_nullable FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'tensor_dev_missions'
                  AND column_name = 'acceptance_criteria'
            """)).scalar_one() == "YES"

    with pytest.raises(DBAPIError, match="acceptance_criteria_freeze_source_check"):
        with factory["engine"].begin() as db:
            db.execute(text("""
                UPDATE tensor_dev_missions SET acceptance_criteria_freeze_source = 'invented_source'
                WHERE acceptance_criteria_freeze_source = 'not_declared'
            """))


def test_feature_ledger_schema_and_existing_rows_survive_migration_replay(factory):
    expected = {
        "id": ("integer", "NO"), "slug": ("text", "NO"), "title": ("text", "NO"),
        "domain": ("text", "NO"), "source": ("text", "NO"), "acceptance": ("text", "NO"),
        "ledger_group": ("text", "YES"), "status": ("text", "NO"),
        "evidence": ("text", "YES"), "mission_id": ("bigint", "YES"),
        "created_at": ("timestamp with time zone", "YES"),
        "done_at": ("timestamp with time zone", "YES"),
    }
    slug = "schema-replay-" + uuid4().hex
    try:
        with factory["engine"].begin() as db:
            columns = {row.column_name: (row.data_type, row.is_nullable) for row in db.execute(text("""
                SELECT column_name, data_type, is_nullable FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'feature_ledger'
            """))}
            assert columns == expected
            row = db.execute(text("""
                INSERT INTO feature_ledger (slug, title, domain, source, acceptance)
                VALUES (:slug, 'Schema replay fixture', 'platform', 'test fixture', 'Preserve ledger data')
                RETURNING *
            """), {"slug": slug}).mappings().one()
            before = dict(row)
            oid = db.execute(text("SELECT 'feature_ledger'::regclass::oid")).scalar_one()
        assert isinstance(before["id"], int)
        assert before["status"] == "planned"
        assert before["created_at"] is not None
        assert all(before[key] is None for key in ("ledger_group", "evidence", "mission_id", "done_at"))
        for _ in range(2):
            _replay_migration(factory["engine"], "130_feature_ledger_base.sql")
            with factory["engine"].connect() as db:
                assert db.execute(text("SELECT 'feature_ledger'::regclass::oid")).scalar_one() == oid
                assert dict(db.execute(text("SELECT * FROM feature_ledger WHERE slug = :slug"),
                                       {"slug": slug}).mappings().one()) == before
        with pytest.raises(DBAPIError, match="feature_ledger_slug_key"):
            with factory["engine"].begin() as db:
                db.execute(text("""
                    INSERT INTO feature_ledger (slug, title, domain, source, acceptance)
                    VALUES (:slug, 'Duplicate', 'platform', 'test fixture', 'Must be rejected')
                """), {"slug": slug})
    finally:
        with factory["engine"].begin() as db:
            db.execute(text("DELETE FROM feature_ledger WHERE slug = :slug"), {"slug": slug})


def test_task_key_report_debt_gate_remains_enforced_and_tenant_scoped(factory):
    slug = "report-debt-" + uuid4().hex
    # An isolated prior terminal mission is scenario setup, not a fabricated
    # acceptance result. Its large ID avoids unrelated reports left by old fixtures.
    prior_id = 1_000_000_000 + uuid4().int % 1_000_000_000
    report_id = None
    try:
        with factory["engine"].begin() as db:
            db.execute(text("""
                INSERT INTO feature_ledger (slug, title, domain, source, acceptance)
                VALUES (:slug, 'Debt gate fixture', 'platform', 'test fixture', 'Require prior report')
            """), {"slug": slug})
            db.execute(text("""
                INSERT INTO tensor_dev_missions
                    (id, organization_id, goal, repo, task_key, status, finished_at)
                VALUES (:id, 1, 'Prior anchored mission fixture', 'factory-project',
                        :key, 'succeeded', now())
            """), {"id": prior_id, "key": slug + "-previous"})
        body = {
            "goal": regression_goal(
                "Continue anchored work only after clearing report debt in the correct tenant.",
                test_task_key_report_debt_gate_remains_enforced_and_tenant_scoped,
            ),
            "repo": "factory-project", "task_key": slug + "-next",
        }
        denied = factory["client"].post("/api/v1/tensor/missions",
                                        headers=factory["headers"](2), json=body)
        assert denied.status_code == 422, denied.text
        assert denied.json()["detail"]["report_debt"] == [
            {"mission_id": prior_id, "task_key": slug + "-previous"},
        ]
        with factory["engine"].connect() as db:
            assert db.execute(text("""
                SELECT count(*) FROM tensor_dev_missions
                WHERE organization_id = 1 AND task_key = :key
            """), {"key": body["task_key"]}).scalar_one() == 0

        other_tenant = factory["client"].post("/api/v1/tensor/missions",
                                              headers=factory["headers"](7), json=body)
        assert other_tenant.status_code == 200, other_tenant.text
        with factory["engine"].begin() as db:
            report_id = db.execute(text("""
                INSERT INTO tensor_reports
                    (organization_id, title, markdown, mission_id, created_by)
                VALUES (1, 'Prior mission report fixture', 'Recorded evidence for the prior mission', :mid, 2)
                RETURNING id
            """), {"mid": prior_id}).scalar_one()
        admitted = factory["client"].post("/api/v1/tensor/missions",
                                          headers=factory["headers"](2), json=body)
        assert admitted.status_code == 200, admitted.text
        retried = factory["client"].post("/api/v1/tensor/missions",
                                         headers=factory["headers"](2), json=body)
        assert retried.status_code == 200, retried.text
        assert retried.json()["id"] == admitted.json()["id"]
        assert retried.json()["idempotent"] is True
    finally:
        with factory["engine"].begin() as db:
            db.execute(text("DELETE FROM feature_ledger WHERE slug = :slug"), {"slug": slug})
            if report_id is not None:
                db.execute(text("DELETE FROM tensor_reports WHERE id = :id"), {"id": report_id})


def test_withheld_gate_repair_corrects_plpgsql_raise_contract():
    repair = (MIGRATIONS_DIR / "113_z_withheld_gates_repair.sql").read_text()
    assert "withheld audit rows are append-only (% refused on gate_id=%)" in repair
    assert "%% refused on gate_id=%" not in repair


def test_rbac_bootstrap_precedes_audit_view_migration():
    names = [path.name for path in factory_migration_files()]
    assert names.index("114_withheld_closure_binding.sql") < names.index("114_z_rbac_bootstrap.sql")
    assert names.index("114_z_rbac_bootstrap.sql") < names.index("115_audit_readonly_views.sql")


def test_capability_registry_postgres_replacement_satisfies_audit_dependency():
    replacement = (MIGRATIONS_DIR / "099_z_capability_evidence_postgres.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS capability_registry" in replacement
    assert "GENERATED BY DEFAULT AS IDENTITY" in replacement
    assert "CREATE OR REPLACE VIEW v_capability_trace" in replacement
    names = [path.name for path in factory_migration_files()]
    assert names.index("099_z_capability_evidence_postgres.sql") < names.index("115_audit_readonly_views.sql")


def test_demand_intake_base_precedes_audit_extension():
    base = (MIGRATIONS_DIR / "123_z_demand_intake_base.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS demand_intake_log" in base
    assert "CREATE TABLE IF NOT EXISTS demand_backlog" in base
    names = [path.name for path in factory_migration_files()]
    assert names.index("123_agent_health_meter.sql") < names.index("123_z_demand_intake_base.sql")
    assert names.index("123_z_demand_intake_base.sql") < names.index("124_demand_intake_audit.sql")
