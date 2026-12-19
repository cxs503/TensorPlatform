"""Real SQLite transactions exercise the database health verdict, not PG replay."""
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from starlette.datastructures import State

from services.database_readiness import database_health, schema_verification


@pytest.fixture
def engine(tmp_path):
    db = create_engine(f"sqlite:///{tmp_path / 'health.db'}")
    try:
        yield db
    finally:
        db.dispose()


def _create_schema(db):
    db.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, hashed_password TEXT, features TEXT)"))
    db.execute(text("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, checksum TEXT NOT NULL)"))
    db.execute(text("INSERT INTO schema_migrations VALUES ('001_test.sql', :checksum)"), {"checksum": "a" * 64})


def test_connected_but_unverified(engine):
    with engine.connect() as db:
        assert database_health(db, State()) == {
            "status": "degraded",
            "services": {"api": "up", "database": "up", "database_schema": "unverified"},
        }


def test_successful_schema_startup(engine):
    state = State()
    with schema_verification(state), engine.begin() as db:
        _create_schema(db)
    with engine.connect() as db:
        assert database_health(db, state) == {
            "status": "healthy",
            "services": {"api": "up", "database": "up", "database_schema": "ready"},
        }


def test_actual_migration_failure_is_not_healthy(engine):
    state = State()
    with pytest.raises(OperationalError):
        with schema_verification(state), engine.begin() as db:
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext('foundation_schema_migrations'))"))
    with engine.connect() as db:
        result = database_health(db, state)
        assert result["status"] == "degraded"
        assert result["services"]["database"] == "up"
        assert result["services"]["database_schema"] == "unverified"


def test_failed_restart_invalidates_previous_success(engine):
    state = State()
    with schema_verification(state), engine.begin() as db:
        _create_schema(db)
    with pytest.raises(OperationalError):
        with schema_verification(state), engine.begin() as db:
            assert state.database_schema_ready is False
            db.execute(text("SELECT * FROM missing_table"))
    with engine.connect() as db:
        assert database_health(db, state)["status"] == "degraded"


def test_closed_connection_is_not_healthy(engine):
    state = State({"database_schema_ready": True})
    with engine.connect() as db:
        db.execute(text("SELECT 1"))
    result = database_health(db, state)
    assert result["status"] == "degraded"
    assert result["services"]["database"] == "down"


@pytest.mark.parametrize("ddl", [
    "DROP TABLE users",
    "ALTER TABLE users DROP COLUMN features",
    "DROP TABLE schema_migrations",
    "DELETE FROM schema_migrations",
])
def test_runtime_schema_regression_is_not_healthy(engine, ddl):
    state = State()
    with schema_verification(state), engine.begin() as db:
        _create_schema(db)
    with engine.connect() as db:
        assert database_health(db, state)["status"] == "healthy"
    with engine.begin() as db:
        db.execute(text(ddl))
    with engine.connect() as db:
        result = database_health(db, state)
        assert result["status"] == "degraded"
        assert result["services"]["database"] == "up"
        assert result["services"]["database_schema"] == "unverified"
