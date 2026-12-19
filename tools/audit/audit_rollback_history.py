"""Read-only inspection of migration 115; never repair or alter history."""
import json
import os

FORWARD = "115_audit_readonly_views.sql"
ROLLBACK = "115_audit_readonly_views_rollback.sql"
EXPECTED = {
    "audit_access_events": ("r", "p"),
    **{f"v_audit_{name}": ("v",) for name in (
        "campaign_plans", "campaign_nodes", "missions", "reports",
        "capability_deltas", "capability_registry",
    )},
}


def assess(*, ledger_present, versions, relations, trigger_enabled, role_present):
    missing = sorted(name for name, kinds in EXPECTED.items()
                     if relations.get(name) not in kinds)
    reasons = []
    if not ledger_present:
        reasons.append("migration_ledger_missing")
    if FORWARD not in versions:
        reasons.append("forward_record_missing")
    if ROLLBACK in versions:
        reasons.append("historical_rollback_record_present")
    if missing:
        reasons.append("audit_relations_missing_or_wrong_kind")
    if not trigger_enabled:
        reasons.append("append_only_trigger_missing_or_disabled")
    if not role_present:
        reasons.append("audit_reader_role_missing")
    return {
        "status": "REVIEW_REQUIRED" if reasons else "STRUCTURE_PRESENT",
        "reasons": reasons,
        "ledger_present": ledger_present,
        "forward_recorded": FORWARD in versions,
        "rollback_recorded": ROLLBACK in versions,
        "missing_or_wrong_kind": missing,
        "append_only_trigger_enabled": trigger_enabled,
        "audit_reader_role_present": role_present,
        "historical_data_integrity": "NOT_VERIFIED",
        "permissions_and_trigger_behavior": "NOT_VERIFIED",
    }


def inspect(engine):
    from sqlalchemy import text

    if engine.dialect.name != "postgresql":
        raise ValueError("PostgreSQL required; no compatibility emulation")
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        if conn.execute(text("SHOW transaction_read_only")).scalar_one() != "on":
            raise RuntimeError("read-only transaction not confirmed")
        relations = dict(conn.execute(text("""
            SELECT c.relname, c.relkind FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
        """)).tuples().all())
        ledger = relations.get("schema_migrations") in ("r", "p")
        versions = set()
        if ledger:
            versions = set(conn.execute(text("""
                SELECT version FROM public.schema_migrations
                WHERE version IN (:forward, :rollback)
            """), {"forward": FORWARD, "rollback": ROLLBACK}).scalars())
        trigger = conn.execute(text("""
            SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_trigger t
            JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = 'audit_access_events'
              AND t.tgname = 'audit_access_events_append_only'
              AND NOT t.tgisinternal AND t.tgenabled IN ('O', 'A'))
        """)).scalar_one()
        role = conn.execute(text("""
            SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'audit_reader')
        """)).scalar_one()
        return assess(ledger_present=ledger, versions=versions, relations=relations,
                      trigger_enabled=trigger, role_present=role)


def main():
    from sqlalchemy import create_engine

    url = os.environ.get("TENSOR_AUDIT_DATABASE_URL")
    if not url:
        print(json.dumps({"status": "WITHHELD", "reason": "explicit audit DSN required"}))
        return 2
    engine = None
    try:
        engine = create_engine(url, hide_parameters=True)
        result = inspect(engine)
    except Exception as exc:
        # Do not emit database URLs, SQL parameters, or exception payloads.
        print(json.dumps({"status": "WITHHELD", "error_type": type(exc).__name__}))
        return 2
    finally:
        if engine is not None:
            engine.dispose()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "STRUCTURE_PRESENT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
