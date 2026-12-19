"""Database health must distinguish connectivity from verified schema startup."""
from contextlib import contextmanager

from sqlalchemy import text


@contextmanager
def schema_verification(state):
    """Only successful ORM initialization and migration mark this startup ready."""
    state.database_schema_ready = False
    yield
    state.database_schema_ready = True


def database_health(db, state):
    """Keep liveness HTTP semantics; do not claim readiness on SELECT 1 alone."""
    try:
        db.execute(text("SELECT 1"))
        database = "up"
    except Exception:
        database = "down"
    schema = "ready" if getattr(state, "database_schema_ready", False) is True else "unverified"
    return {
        "status": "healthy" if database == "up" and schema == "ready" else "degraded",
        "services": {"api": "up", "database": database, "database_schema": schema},
    }
