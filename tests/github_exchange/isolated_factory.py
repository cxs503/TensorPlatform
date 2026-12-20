"""One-shot integration runner. Start a fresh TCP PostgreSQL and the real API."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory

import pgserver
from fastapi.testclient import TestClient
from sqlalchemy import text

from factory_postgres_tcp import TemporaryTcpPostgres


@contextmanager
def isolated_factory(projects, evidence_root):
    """Call once per process, before loading the service or any database module."""
    if "database.config" in sys.modules or "factory_app" in sys.modules:
        raise RuntimeError("run the integration in a new process")
    with TemporaryDirectory(prefix="dispatch-factory-") as folder:
        root = Path(folder)
        profile = {
            "schema_version": 1, "state_root": str(root / "state"),
            "name": "Isolated exchange integration",
            "projects": {name: {"path": str(Path(path).resolve())}
                         for name, path in projects.items()},
        }
        config = root / "profile.json"
        config.write_text(json.dumps(profile))
        postgres = TemporaryTcpPostgres(
            root / "pg", binaries=Path(pgserver.__file__).parent / "pginstall" / "bin")
        try:
            os.environ.update(
                DATABASE_URL=postgres.get_uri(), FACTORY_PROFILE=str(config),
                TP_EVIDENCE_ROOT=str(Path(evidence_root).resolve()),
                TP_QUALITY_GATE_ENFORCE="1", JWT_SECRET_KEY=secrets.token_hex(32),
                REFRESH_SECRET_KEY=secrets.token_hex(32))
            from database.config import engine
            from factory_app import app
            from services.factory_bootstrap import bootstrap_development_database, provision_account
            from utils.jwt_utils import create_token_pair

            bootstrap_development_database(engine)
            with engine.begin() as db:
                tenant = db.execute(text(
                    "INSERT INTO organizations (name) VALUES ('integration') RETURNING id"
                )).scalar_one()
                users = {role: provision_account(
                    db, organization_id=tenant, username="integration_" + role.lower(),
                    password=secrets.token_urlsafe(28), role=role)
                    for role in ("ENGINEER", "AGENT", "ADMIN", "VIEWER")}

            def headers(role):
                token = create_token_pair({"user_id": users[role]})["access_token"]
                return {"Authorization": "Bearer " + token}

            with TestClient(app) as client:
                yield client, headers
        finally:
            if "engine" in locals():
                engine.dispose()
            postgres.cleanup()
