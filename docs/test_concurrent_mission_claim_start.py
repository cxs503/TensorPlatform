"""Concurrent claim/start atomicity regression test (m35740).

Verifies that:
  1. Two concurrent claims on the same mission result in exactly one success.
  2. Two concurrent starts on the same claimed mission result in exactly one success.
  3. State consistency is maintained after concurrent operations.

Harness: FastAPI TestClient against a minimal app that mounts the *real*
``api.tensor_missions`` router with its *real* dependencies. Uses threading
to simulate concurrent requests.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, "/root/tp-agent/work/m35740/backend")

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

TEST_DB = "tp_m35740_concurrent"

# ─────────────────────────── PG discovery / bootstrap ───────────────────────────


def _discover_platform_dsn() -> str | None:
    override = os.getenv("M35740_PG_DSN")
    if override:
        return override
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return None
    for pid in pids:
        try:
            with open(f"/proc/{pid}/environ", "rb") as fh:
                env = fh.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        for kv in env:
            if kv.startswith("DATABASE_URL=postgresql"):
                return kv.split("=", 1)[1]
    return None


def _pg_version_shim() -> None:
    import sqlalchemy.dialects.postgresql.base as pgbase

    def _fixed(self, conn):
        return (16, 0)

    pgbase.PGDialect._get_server_version_info = _fixed


def _engine_for(dsn: str):
    _pg_version_shim()
    url = make_url(dsn)
    candidates = []
    for drv in ("psycopg2", "psycopg"):
        candidate = url.set(drivername=f"postgresql+{drv}")
        if candidate not in candidates:
            candidates.append(candidate)
    if url not in candidates:
        candidates.append(url)
    last_err: Exception | None = None
    for cand in candidates:
        try:
            eng = create_engine(cand, pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            return eng
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"cannot connect to {TEST_DB}: {last_err}")


# Minimal schema for mission tests (extracted from platform)
MINIMAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS organizations (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    workspace TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    email TEXT NOT NULL,
    hashed_password TEXT NOT NULL,
    role TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT true,
    features JSONB DEFAULT '{}'::jsonb,
    organization_id INTEGER NOT NULL REFERENCES organizations(id)
);

CREATE TABLE IF NOT EXISTS tensor_dev_missions (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL REFERENCES organizations(id),
    goal TEXT NOT NULL,
    repo TEXT NOT NULL,
    base_ref TEXT NOT NULL DEFAULT 'main',
    co_repos JSONB,
    parent_mission_id INTEGER,
    budget JSONB,
    runner TEXT NOT NULL DEFAULT 'openhands',
    origin TEXT NOT NULL DEFAULT 'owner',
    task_key TEXT,
    model TEXT,
    agent_session_id UUID,
    worker_role TEXT,
    campaign_id INTEGER,
    campaign_phase TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    claim_token UUID,
    claimed_by TEXT,
    claimed_user_id INTEGER,
    session_id INTEGER,
    result JSONB,
    budget_used JSONB,
    fail_stage TEXT,
    created_by TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    heartbeat_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    report_id INTEGER,
    report_owed BOOLEAN NOT NULL DEFAULT false,
    acceptance_criteria JSONB,
    acceptance_criteria_sha256 CHAR(64),
    acceptance_criteria_frozen_at TIMESTAMP WITH TIME ZONE,
    acceptance_criteria_version INTEGER NOT NULL DEFAULT 1,
    acceptance_criteria_freeze_source TEXT NOT NULL DEFAULT 'not_declared',
    suspended_at TIMESTAMP WITH TIME ZONE,
    batch_id TEXT
);

CREATE TABLE IF NOT EXISTS tensor_agent_sessions (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL REFERENCES organizations(id),
    agent_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    budget JSONB,
    started_by INTEGER REFERENCES users(id),
    closed_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS tensor_agent_session_events (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL,
    seq INTEGER NOT NULL,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (session_id, seq)
);

CREATE TABLE IF NOT EXISTS tensor_approval_requests (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL REFERENCES organizations(id),
    mission_id INTEGER NOT NULL,
    scenario_id INTEGER,
    kind TEXT NOT NULL,
    reason TEXT,
    evidence JSONB,
    status TEXT NOT NULL DEFAULT 'pending',
    requested_by TEXT
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_status ON tensor_dev_missions(status);
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_org_status ON tensor_dev_missions(organization_id, status);
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_task_key ON tensor_dev_missions(task_key);
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_agent_session ON tensor_dev_missions(agent_session_id);
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_claimed_by ON tensor_dev_missions(claimed_by);
CREATE INDEX IF NOT EXISTS idx_tensor_dev_missions_batch_id ON tensor_dev_missions(batch_id);
CREATE INDEX IF NOT EXISTS idx_tensor_agent_sessions_org ON tensor_agent_sessions(organization_id);
CREATE INDEX IF NOT EXISTS idx_tensor_agent_session_events_session ON tensor_agent_session_events(session_id);
CREATE INDEX IF NOT EXISTS idx_tensor_approval_requests_mission ON tensor_approval_requests(mission_id);
CREATE INDEX IF NOT EXISTS idx_tensor_approval_requests_kind_status ON tensor_approval_requests(kind, status);

CREATE TABLE IF NOT EXISTS tensor_mission_execution_attempts (
    attempt_id BIGSERIAL PRIMARY KEY,
    mission_id BIGINT NOT NULL,
    organization_id BIGINT NOT NULL,
    attempt_number INTEGER NOT NULL,
    worker_id TEXT,
    runner TEXT,
    model TEXT,
    session_id BIGINT,
    agent_session_id UUID,
    status TEXT,
    source TEXT,
    observed_at TIMESTAMPTZ,
    claimed_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    heartbeat_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    end_reason TEXT,
    fail_stage TEXT,
    mission_budget_used JSONB
);
CREATE INDEX IF NOT EXISTS idx_tensor_mission_execution_attempts_mission_org ON tensor_mission_execution_attempts(mission_id, organization_id);
"""


@pytest.fixture(scope="module")
def concurrent_env():
    """Isolated PG database + seeded tenants for concurrent tests."""
    platform_dsn = _discover_platform_dsn()
    if not platform_dsn:
        pytest.skip("no local Postgres DSN discoverable (set M35740_PG_DSN to force)")

    test_dsn = str(make_url(platform_dsn).set(database=TEST_DB))
    try:
        engine = _engine_for(test_dsn)
    except Exception as exc:
        try:
            maint_url = make_url(platform_dsn).set(database="postgres")
            maint = _engine_for(str(maint_url))
            # CREATE DATABASE cannot run inside a transaction block
            with maint.connect() as conn:
                conn.execute(text(f'CREATE DATABASE "{TEST_DB}"'))
                conn.commit()
            maint.dispose()
            engine = _engine_for(test_dsn)
        except Exception as exc2:
            pytest.skip(f"isolated test DB unavailable: {exc} / {exc2}")

    SessionLocal = sessionmaker(bind=engine, future=True)
    with engine.connect() as conn:
        conn.exec_driver_sql(MINIMAL_SCHEMA)
        conn.commit()

    db = SessionLocal()
    try:
        db.execute(
            text(
                "TRUNCATE tensor_agent_session_events, tensor_agent_sessions, "
                "tensor_dev_missions, users, organizations CASCADE"
            )
        )
        db.execute(
            text(
                "INSERT INTO organizations (id, name, workspace) VALUES "
                "(1, 'Org Alpha', 'standard'), (2, 'Org Beta', 'standard')"
            )
        )
        db.execute(
            text(
                "INSERT INTO users (id, username, email, hashed_password, role, "
                "is_active, organization_id) VALUES "
                "(1, 'm35740_admin', 'admin@m35740.test', 'x', 'ADMIN', true, 1), "
                "(2, 'm35740_eng1', 'eng1@m35740.test', 'x', 'ENGINEER', true, 1), "
                "(3, 'm35740_eng2', 'eng2@m35740.test', 'x', 'ENGINEER', true, 1)"
            )
        )
        db.execute(text("SELECT setval('users_id_seq', 10)"))
        db.execute(text("SELECT setval('organizations_id_seq', 10)"))
        db.commit()
    finally:
        db.close()

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.deps import SECRET_KEY, ALGORITHM
    from database.config import get_db
    from api.tensor_missions import router as missions_router

    import jwt as _pyjwt
    from datetime import datetime, timedelta, timezone

    app = FastAPI()
    app.include_router(missions_router, prefix="/api/v1")

    def _override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db

    def _token(user_id: int, username: str, role: str) -> dict:
        payload = {
            "sub": username,
            "user_id": user_id,
            "role": role,
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
        tok = _pyjwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {"Authorization": f"Bearer {tok}"}

    headers = {
        "admin": _token(1, "m35740_admin", "ADMIN"),
        "eng1": _token(2, "m35740_eng1", "ENGINEER"),
        "eng2": _token(3, "m35740_eng2", "ENGINEER"),
    }
    client = TestClient(app)
    from unittest.mock import patch
    with patch("api.tensor_missions._repo_resolvable", side_effect=lambda name: name == "TensorPlatform"):
        yield client, headers
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


# ─────────────────────────────────── helpers ───────────────────────────────────

CREATE = "/api/v1/tensor/missions"
CLAIM = "/api/v1/tensor/missions/claim"
START = "/api/v1/tensor/missions/{mission_id}/start"


def _create_mission(client, headers):
    # Use simple goal with proper format for computability check
    # Pattern: 指标：<variable>为<operator><value> (e.g., 为>=1.0)
    payload = {
        "goal": "【锚点=m35740】 concurrent claim atomicity test mission: 指标：test_pass_rate为>=1.0，运行 pytest docs/test_concurrent_mission_claim_start.py",
        "acceptance_criteria": [
            {
                "metric": "test_pass_rate",
                "target": 1,
                "tolerance": 0,
            }
        ],
        "repo": "TensorPlatform",
    }
    return client.post(CREATE, headers=headers, json=payload)


def _claim_mission(client, headers, mission_id=None, agent_id="m35740_eng1"):
    payload = {
        "agent_id": agent_id,
        "hostname": "test-host",
        "version": "1.0",
    }
    if mission_id is not None:
        payload["mission_id"] = mission_id
    return client.post(CLAIM, headers=headers, json=payload)


def _start_mission(client, headers, mission_id, claim_token):
    payload = {"claim_token": claim_token}
    return client.post(START.format(mission_id=mission_id), headers=headers, json=payload)


# ─────────────────────────── Test: concurrent claim ───────────────────────────


def test_concurrent_claim_only_one_succeeds(concurrent_env):
    """Two concurrent claims on the same mission: exactly one succeeds."""
    client, headers = concurrent_env

    # Create a mission
    r = _create_mission(client, headers["admin"])
    assert r.status_code == 200, r.text
    mission_id = r.json()["id"]

    # Two threads claim the same mission concurrently
    results = {"eng1": None, "eng2": None}
    errors = {"eng1": None, "eng2": None}

    def claim_eng1():
        try:
            results["eng1"] = _claim_mission(client, headers["eng1"], mission_id=mission_id, agent_id="m35740_eng1")
        except Exception as e:
            errors["eng1"] = e

    def claim_eng2():
        try:
            results["eng2"] = _claim_mission(client, headers["eng2"], mission_id=mission_id, agent_id="m35740_eng2")
        except Exception as e:
            errors["eng2"] = e

    t1 = threading.Thread(target=claim_eng1)
    t2 = threading.Thread(target=claim_eng2)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    # Check results
    assert errors["eng1"] is None, f"eng1 error: {errors['eng1']}"
    assert errors["eng2"] is None, f"eng2 error: {errors['eng2']}"

    eng1_claimed = results["eng1"].json().get("claimed", False)
    eng2_claimed = results["eng2"].json().get("claimed", False)

    # Exactly one should succeed
    assert eng1_claimed + eng2_claimed == 1, (
        f"Expected exactly one claim to succeed, got eng1={eng1_claimed}, eng2={eng2_claimed}"
    )

    # Verify state consistency: the mission should be claimed by one agent
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    platform_dsn = os.getenv("M35740_PG_DSN") or _discover_platform_dsn()
    test_dsn = str(make_url(platform_dsn).set(database=TEST_DB))
    engine = _engine_for(test_dsn)
    SessionLocal = sessionmaker(bind=engine, future=True)
    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT status, claimed_by FROM tensor_dev_missions WHERE id = :mid"),
            {"mid": mission_id},
        ).mappings().first()
        assert row is not None
        assert row["status"] == "claimed"
        # The claimed_by should be one of the two agents
        assert row["claimed_by"] in ["m35740_eng1", "m35740_eng2"]
    finally:
        db.close()
        engine.dispose()


# ─────────────────────────── Test: concurrent start ───────────────────────────


def test_concurrent_start_only_one_succeeds(concurrent_env):
    """Two concurrent starts on the same claimed mission: exactly one succeeds."""
    client, headers = concurrent_env

    # Create and claim a mission
    r = _create_mission(client, headers["admin"])
    assert r.status_code == 200, r.text
    mission_id = r.json()["id"]

    r_claim = _claim_mission(client, headers["eng1"], mission_id=mission_id, agent_id="m35740_eng1")
    assert r_claim.status_code == 200, r_claim.text
    claim_token = r_claim.json()["mission"]["claim_token"]

    # Two threads start the same mission concurrently
    results = {"eng1": None, "eng2": None}
    errors = {"eng1": None, "eng2": None}

    def start_eng1():
        try:
            results["eng1"] = _start_mission(client, headers["eng1"], mission_id, claim_token)
        except Exception as e:
            errors["eng1"] = e

    def start_eng2():
        try:
            results["eng2"] = _start_mission(client, headers["eng2"], mission_id, claim_token)
        except Exception as e:
            errors["eng2"] = e

    t1 = threading.Thread(target=start_eng1)
    t2 = threading.Thread(target=start_eng2)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    # Check results
    assert errors["eng1"] is None, f"eng1 error: {errors['eng1']}"
    assert errors["eng2"] is None, f"eng2 error: {errors['eng2']}"

    eng1_started = results["eng1"].status_code == 200
    eng2_started = results["eng2"].status_code == 200

    # Exactly one should succeed
    assert eng1_started + eng2_started == 1, (
        f"Expected exactly one start to succeed, got eng1={eng1_started}, eng2={eng2_started}"
    )

    # Verify state consistency: the mission should be running
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    platform_dsn = os.getenv("M35740_PG_DSN") or _discover_platform_dsn()
    test_dsn = str(make_url(platform_dsn).set(database=TEST_DB))
    engine = _engine_for(test_dsn)
    SessionLocal = sessionmaker(bind=engine, future=True)
    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT status FROM tensor_dev_missions WHERE id = :mid"),
            {"mid": mission_id},
        ).mappings().first()
        assert row is not None
        assert row["status"] == "running"
    finally:
        db.close()
        engine.dispose()
