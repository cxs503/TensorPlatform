"""
测试新模块: organizations, metering, data-assets, evaluation-center, knowledge-graph
"""
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from database.config import Base, engine, get_db


@contextmanager
def isolated_request_db(application):
    """Use a disposable real SQLite database; never drop the shared schema."""
    private_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(bind=private_engine)
    missing = object()
    previous = application.dependency_overrides.get(get_db, missing)

    def override_get_db():
        with session_factory() as session:
            yield session

    try:
        Base.metadata.create_all(bind=private_engine)
        application.dependency_overrides[get_db] = override_get_db
        yield private_engine
    finally:
        if previous is missing:
            application.dependency_overrides.pop(get_db, None)
        else:
            application.dependency_overrides[get_db] = previous
        private_engine.dispose()


@pytest.fixture
def client():
    with isolated_request_db(app):
        with TestClient(app) as test_client:
            yield test_client


def test_isolated_database_binding_and_cleanup():
    """Verify private schema, request binding and restoration of app override."""
    missing = object()
    previous = app.dependency_overrides.get(get_db, missing)
    with isolated_request_db(app) as private_engine:
        assert private_engine is not engine
        assert inspect(private_engine).has_table("users")
        request_db = app.dependency_overrides[get_db]()
        try:
            assert next(request_db).get_bind() is private_engine
        finally:
            request_db.close()
    assert app.dependency_overrides.get(get_db, missing) is previous


class TestOrganizations:
    def test_create_org(self, client):
        r = client.post("/api/v1/organizations", json={"name": "测试企业", "industry": "制造业", "plan": "free"})
        assert r.status_code == 200
        assert r.json()["name"] == "测试企业"

    def test_list_orgs(self, client):
        client.post("/api/v1/organizations", json={"name": "企业A"})
        r = client.get("/api/v1/organizations")
        assert r.status_code == 200
        assert r.json()["total"] >= 1

    def test_get_org(self, client):
        r = client.post("/api/v1/organizations", json={"name": "企业B"})
        oid = r.json()["id"]
        r = client.get(f"/api/v1/organizations/{oid}")
        assert r.status_code == 200

    def test_stats(self, client):
        client.post("/api/v1/organizations", json={"name": "S1", "industry": "制造业"})
        r = client.get("/api/v1/organizations/stats")
        assert r.status_code == 200
        assert "total" in r.json()


class TestMetering:
    def test_log_call(self, client):
        r = client.post("/api/v1/metering/log", json={
            "endpoint": "/test", "org_id": 1, "latency_ms": 12.5
        })
        assert r.status_code == 200

    def test_stats(self, client):
        client.post("/api/v1/metering/log", json={"endpoint": "/a", "org_id": 1})
        r = client.get("/api/v1/metering/stats")
        assert r.status_code == 200
        assert r.json()["total_calls"] >= 1


class TestDataAssets:
    def test_create(self, client):
        r = client.post("/api/v1/data-assets", json={"name": "行业月报", "category": "能源", "price": 10000})
        assert r.status_code == 200
        assert r.json()["name"] == "行业月报"

    def test_list(self, client):
        client.post("/api/v1/data-assets", json={"name": "P1"})
        r = client.get("/api/v1/data-assets")
        assert r.status_code == 200
        assert r.json()["total"] >= 1

    def test_publish(self, client):
        r = client.post("/api/v1/data-assets", json={"name": "P2"})
        aid = r.json()["id"]
        r = client.put(f"/api/v1/data-assets/{aid}/publish")
        assert r.status_code == 200


class TestEvaluationCenter:
    def test_baselines(self, client):
        r = client.get("/api/v1/evaluation-center/baselines")
        assert r.status_code == 200
        assert r.json()["total"] == 9


class TestKnowledgeGraph:
    def test_domains(self, client):
        r = client.get("/api/v1/knowledge-graph/domains")
        assert r.status_code == 200
        assert len(r.json()["domains"]) >= 3

    def test_search(self, client):
        r = client.get("/api/v1/knowledge-graph/search?keyword=温度")
        assert r.status_code == 200

    def test_match(self, client):
        r = client.post("/api/v1/knowledge-graph/match", json={"values": {"temperature": 460}})
        assert r.status_code == 200
        assert r.json()["total"] >= 1
