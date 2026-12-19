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
    schema = "unverified"
    if database == "up" and getattr(state, "database_schema_ready", False) is True:
        try:
            # A startup flag is not enough after schema drift or a database
            # switch. Probe the critical startup contract without reading
            # any user records. Full migration checksums remain a separate gate.
            db.execute(text("SELECT id, username, hashed_password, features FROM users WHERE 1 = 0"))
            recorded = db.execute(text("SELECT version, checksum FROM schema_migrations LIMIT 1")).first()
            if recorded is not None:
                schema = "ready"
        except Exception:
            # A reachable database can still have an unusable schema.
            # The request dependency rolls back the session on exit.
            pass
    return {
        "status": "healthy" if database == "up" and schema == "ready" else "degraded",
        "services": {"api": "up", "database": database, "database_schema": schema},
    }
