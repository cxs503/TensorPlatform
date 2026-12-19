"""Standalone real-PostgreSQL check, only for a fresh disposable CI database."""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from tools.audit.audit_rollback_history import EXPECTED, FORWARD, ROLLBACK, inspect


def main():
    url = make_url(os.environ["TENSOR_AUDIT_DATABASE_URL"])
    if (url.get_backend_name() != "postgresql" or url.host != "127.0.0.1"
            or url.database != "tensor_rollback_audit_ci" or os.environ.get("GITHUB_ACTIONS") != "true"):
        raise RuntimeError("disposable GitHub Actions database required")
    engine = create_engine(url)
    try:
        before = inspect(engine)
        assert not before["ledger_present"] and not before["audit_reader_role_present"]
        assert before["missing_or_wrong_kind"] == sorted(EXPECTED)
        assert before["status"] == "REVIEW_REQUIRED"
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE public.schema_migrations (version text PRIMARY KEY)"))
            conn.execute(text("CREATE TABLE public.audit_access_events (id integer)"))
            conn.execute(text("CREATE ROLE audit_reader NOLOGIN"))
            conn.execute(text("""CREATE FUNCTION public.audit_guard() RETURNS trigger
                LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'append-only'; END; $$"""))
            conn.execute(text("""CREATE TRIGGER audit_access_events_append_only
                BEFORE UPDATE OR DELETE ON public.audit_access_events
                FOR EACH ROW EXECUTE FUNCTION public.audit_guard()"""))
            for name in EXPECTED:
                if name.startswith("v_audit_"):
                    conn.execute(text(f"CREATE VIEW public.{name} AS SELECT 1 AS id"))
            conn.execute(text("INSERT INTO public.schema_migrations VALUES (:version)"), {"version": FORWARD})
        assert inspect(engine)["status"] == "STRUCTURE_PRESENT"
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO public.schema_migrations VALUES (:version)"), {"version": ROLLBACK})
        result = inspect(engine)
        assert result["status"] == "REVIEW_REQUIRED" and result["rollback_recorded"]
        assert not result["missing_or_wrong_kind"]
        with engine.connect() as conn:
            assert set(conn.execute(text("SELECT version FROM public.schema_migrations")).scalars()) == {FORWARD, ROLLBACK}
        print("PostgreSQL audit integration: absent, present, recorded rollback, history preserved")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
