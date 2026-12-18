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
from models.core import User, UserRole
from utils.jwt_utils import get_password_hash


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
    # Provision a real admin only inside the disposable test database. Public
    # registration must never grant admin privileges; use the actual ORM here.
    with isolated_request_db(app) as private_engine:
        with sessionmaker(bind=private_engine)() as db:
            db.add(User(
                username="new_modules_test_admin",
                email="new_modules_test_admin@example.com",
                hashed_password=get_password_hash("ModulesTest123!"),
                role=UserRole.ADMIN,
                is_active=True,
            ))
            db.commit()
        with TestClient(app) as test_client:
            login = test_client.post("/api/v1/auth/login", json={
                "username": "new_modules_test_admin",
                "password": "ModulesTest123!",
            })
            assert login.status_code == 200, login.status_code
            token = login.json()["access_token"]
            assert token
            test_client.headers["Authorization"] = f"Bearer {token}"
            yield test_client


def test_organizations_require_authentication(client):
    # Keep the middleware and route permissions live, not overridden.
    response = client.get("/api/v1/organizations", headers={"Authorization": ""})
    assert response.status_code == 401


def test_viewer_cannot_create_organization(client):
    registration = client.post("/api/v1/auth/register", json={
        "username": "new_modules_test_viewer",
        "email": "new_modules_test_viewer@example.com",
        "password": "ModulesViewer123!",
        "role": "ADMIN",
    })
    assert registration.status_code == 200, registration.status_code
    assert registration.json()["role"] == "VIEWER"
    token = registration.json()["access_token"]
    response = client.post(
        "/api/v1/organizations",
        json={"name": "must not be created"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert client.get("/api/v1/organizations").json()["total"] == 0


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
        # a2127a01887fba4b1b50e88a933355bdc3ed65ea deliberately
        # removed the steel-specific catalog row. Pin the remaining independent
        # identities AND thresholds, not a count derived from production data.
        expected = {
            ("ENB2012 能源效率", "regression", "R²", 0.75, 0.95),
            ("AI4I 预测性维护", "classification", "accuracy", 0.85, 0.97),
            ("联合循环电厂", "regression", "R²", 0.60, 0.90),
            ("SECOM 半导体故障", "classification", "accuracy", 0.70, 0.93),
            ("家电能耗预测", "regression", "R²", 0.40, 0.85),
            ("住宅建筑数据", "regression", "R²", 0.50, 0.88),
            ("燃机排放数据", "regression", "R²", 0.55, 0.90),
            ("城市电力消费", "regression", "R²", 0.45, 0.85),
        }
        payload = r.json()
        rows = payload["baselines"]
        assert payload["total"] == len(rows) == len(expected)
        assert {
            (row["dataset"], row["task"], row["metric"],
             row["baseline"], row["excellent"])
            for row in rows
        } == expected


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
