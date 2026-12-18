# -*- coding: utf-8 -*-
"""
API 测试
测试 FastAPI 应用的 endpoints
"""
import os

# 导入应用
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Keep test secrets local to this test module. DATABASE_URL must be configured
# by backend/conftest.py before main/database.config are imported; changing it
# here is too late because database.config creates its engine at import time.
os.environ["JWT_SECRET_KEY"] = "test-secret-key"
os.environ["REFRESH_SECRET_KEY"] = "test-refresh-key"


def test_health_endpoint(client):
    """健康检查端点测试"""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "2.2.0"
    assert "services" in data


def test_root_endpoint(client):
    """根端点测试"""
    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "开放数字化底座API"
    assert data["version"] == "2.2.0"


def test_docs_endpoint(client):
    """API 文档测试"""
    response = client.get("/docs")

    # ReDoc 文档应该存在
    assert response.status_code == 200
    assert "redoc" in response.text.lower() or "docs" in response.text.lower()


def test_openapi_endpoint(client):
    """OpenAPI 规范测试"""
    response = client.get("/openapi.json")

    # OpenAPI 规范应该返回有效的 JSON
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert "info" in data
    assert data["info"]["version"] == "2.2.0"
    assert "paths" in data
