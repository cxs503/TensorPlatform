# -*- coding: utf-8 -*-
"""
Open Digital Foundation — 冒烟测试
使用 FastAPI TestClient，不需要启动实际后端服务
"""
import os
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key")
os.environ.setdefault("REFRESH_SECRET_KEY", "test-refresh-key")
os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")


def test_torch_is_not_replaced_by_a_global_stub():
    """冒烟测试收集不能污染证据生成器使用的真实 PyTorch。"""
    import torch

    assert torch.tensor([1.0]).item() == 1.0
    assert isinstance(torch.__version__, str)


@pytest.fixture
def client():
    """创建并正确启动 FastAPI 测试客户端。"""
    from fastapi.testclient import TestClient

    # Mock pathlib.Path.mkdir 避免 /app 权限问题；只作用于应用导入阶段。
    def _mock_mkdir(self, *args, **kwargs):
        pass

    with patch.object(__import__("pathlib").Path, "mkdir", _mock_mkdir):
        from main import app

    # Entering the context is required to execute ASGI lifespan startup.
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    """测试 /health 端点返回 healthy 状态。"""
    response = client.get("/health")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    data = response.json()
    assert data["status"] == "healthy", f"Expected healthy, got {data}"
    assert data["version"] == "2.2.0"
    assert "services" in data


def test_root(client):
    """测试根路径返回正确信息。"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "version" in data


def test_mlflow_experiments(client):
    """测试 MLflow 实验列表端点；依赖不可用时允许显式服务不可用响应。"""
    response = client.get("/api/v1/mlflow/experiments")
    assert response.status_code not in (404, 500), (
        f"MLflow endpoint missing or failed internally: {response.status_code} {response.text}"
    )


def test_real_training_health(client):
    """测试 real_training 健康端点可达且没有内部服务器错误。"""
    response = client.get("/api/v1/real-training/health")
    assert response.status_code not in (404, 500), (
        f"real-training health endpoint failed: {response.status_code} {response.text}"
    )


def test_onnx_health(client):
    """测试 ONNX 端点可达且没有内部服务器错误。"""
    response = client.get("/api/v1/onnx/health")
    assert response.status_code not in (404, 500), (
        f"ONNX health endpoint failed: {response.status_code} {response.text}"
    )


def test_metrics_endpoint(client):
    """测试 Prometheus 指标端点返回数据。"""
    response = client.get("/api/v1/metrics")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    text = response.text
    assert "http_requests" in text or "# HELP" in text or "# TYPE" in text, (
        "No metric data in response"
    )


def test_auth_required(client):
    """错误凭据必须得到明确的认证失败，不能把内部错误当作可达。"""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert response.status_code in (401, 422), (
        f"Expected an authentication/validation response, got "
        f"{response.status_code}: {response.text}"
    )


def test_dashboard_endpoint(client):
    """测试仪表盘端点可达且没有内部服务器错误。"""
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code not in (404, 500), (
        f"Dashboard endpoint failed: {response.status_code} {response.text}"
    )


def test_api_docs(client):
    """测试自托管 API 文档入口。"""
    response = client.get("/docs")
    assert response.status_code == 200
    assert "html" in response.text.lower() or "redoc" in response.text.lower()
