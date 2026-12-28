"""API 错误响应信封一致性回归测试（TP-API-ERROR-HANDLING）。

契约：所有 4xx/5xx 响应必须是 JSON（application/json），且信封形状一致：
    {"detail": ..., "status_code": <int 等于 HTTP 状态>, "error_code": <非空字符串>,
     "request_id": <非空字符串>}
覆盖：401（中间件鉴权）· 404（路由未命中，Starlette handler）· 405（方法不匹配）
· 422（请求体校验）· 429（限流 handler）· 500（未捕获异常）。

运行：python3 -m pytest backend/tests/test_api_error_envelope.py -q
"""
from __future__ import annotations

import asyncio
import os
import sys

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_request(path: str = "/", method: str = "GET") -> Request:
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 40000),
        "headers": [],
    }
    return Request(scope)


def _assert_error_envelope(resp, expected_status: int, expected_error_code: str | None = None):
    assert resp.status_code == expected_status, resp.text
    assert resp.headers.get("content-type", "").startswith("application/json"), (
        f"错误响应必须是 JSON，实际 content-type={resp.headers.get('content-type')!r} body={resp.text[:200]}"
    )
    body = resp.json()
    assert isinstance(body, dict), body
    assert set(("detail", "status_code", "error_code", "request_id")).issubset(body.keys()), (
        f"错误信封缺字段: {sorted(body.keys())}"
    )
    assert body["status_code"] == expected_status, body
    assert isinstance(body["error_code"], str) and body["error_code"], body
    assert isinstance(body["request_id"], str) and body["request_id"], body
    if expected_error_code is not None:
        assert body["error_code"] == expected_error_code, body
    return body


@pytest.fixture(scope="module")
def env_client():
    from main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, app


def test_401_from_auth_guard_uses_envelope(env_client):
    client, _ = env_client
    resp = client.get("/api/v1/tensor/missions")
    body = _assert_error_envelope(resp, 401, "UNAUTHORIZED")
    assert isinstance(body["detail"], str) and body["detail"]
    # 既有认证语义不变：Bearer 挑战头仍在
    assert resp.headers.get("www-authenticate") == "Bearer"


def test_404_unknown_route_uses_envelope(env_client):
    client, _ = env_client
    # /api/v1/public 前缀对 GET 免登录（否则 auth_guard 会先给 401）
    resp = client.get("/api/v1/public/__does_not_exist__")
    body = _assert_error_envelope(resp, 404, "NOT_FOUND")
    assert isinstance(body["detail"], str) and body["detail"]


def test_405_method_not_allowed_uses_envelope(env_client):
    client, _ = env_client
    # /api/v1/auth/login 只接受 POST；GET 命中路由但方法不符 → 405
    resp = client.get("/api/v1/auth/login")
    body = _assert_error_envelope(resp, 405, "METHOD_NOT_ALLOWED")
    assert isinstance(body["detail"], str) and body["detail"]
    assert "allow" in {k.lower() for k in resp.headers.keys()}


def test_422_validation_error_uses_envelope_and_keeps_detail_list(env_client):
    client, _ = env_client
    resp = client.post("/api/v1/auth/login", json={"username": "only-user"})
    body = _assert_error_envelope(resp, 422, "VALIDATION_ERROR")
    # 既有契约：字段错误列表仍在 detail（test_issue27_register_422 同形）
    assert isinstance(body["detail"], list) and body["detail"]
    assert all({"loc", "msg", "type"} <= set(item.keys()) for item in body["detail"])


def test_500_uncaught_exception_uses_envelope_without_leaking_internals(env_client):
    client, app = env_client
    path = "/api/v1/public/__error_envelope_boom__"

    def _boom():
        raise RuntimeError("internal-secret-token-should-not-leak")

    before = list(app.router.routes)
    app.add_api_route(path, _boom, methods=["GET"])
    try:
        resp = client.get(path)
    finally:
        app.router.routes[:] = before

    body = _assert_error_envelope(resp, 500, "INTERNAL_ERROR")
    assert "internal-secret-token-should-not-leak" not in resp.text
    assert isinstance(body["detail"], str) and body["detail"]


def test_429_rate_limit_handler_uses_envelope():
    from utils.security_middleware import rate_limit_exception_handler

    class _Exc:
        detail = "1 per 1 minute"

    resp = asyncio.run(rate_limit_exception_handler(_make_request("/api/v1/tensor/missions"), _Exc()))
    assert resp.status_code == 429
    assert resp.headers.get("content-type", "").startswith("application/json")
    import json

    body = json.loads(resp.body)
    assert body["detail"] and body["status_code"] == 429
    assert body["error_code"] == "RATE_LIMIT_EXCEEDED"
    assert body["retry_after"] == "1 per 1 minute"
    assert isinstance(body["request_id"], str) and body["request_id"]


def test_http_exception_handler_preserves_dict_detail_inside_envelope():
    """部分路由以 dict 作为 HTTPException.detail（如 unknown_task_type）；信封不得破坏它。"""
    from main import http_exception_handler

    req = _make_request("/api/v1/contract-sources")
    resp = asyncio.run(
        http_exception_handler(req, HTTPException(status_code=422, detail={"error": "unknown_task_type"}))
    )
    assert resp.status_code == 422
    import json

    body = json.loads(resp.body)
    assert body["detail"] == {"error": "unknown_task_type"}
    assert body["status_code"] == 422
    assert body["error_code"] == "VALIDATION_ERROR"
    assert body["request_id"] == req.state.request_id


def test_error_code_mapping_covers_common_statuses():
    from utils.security_middleware import error_code_for_status

    assert error_code_for_status(400) == "BAD_REQUEST"
    assert error_code_for_status(401) == "UNAUTHORIZED"
    assert error_code_for_status(403) == "FORBIDDEN"
    assert error_code_for_status(404) == "NOT_FOUND"
    assert error_code_for_status(405) == "METHOD_NOT_ALLOWED"
    assert error_code_for_status(409) == "CONFLICT"
    assert error_code_for_status(422) == "VALIDATION_ERROR"
    assert error_code_for_status(500) == "INTERNAL_ERROR"
    assert error_code_for_status(503) == "INTERNAL_ERROR"
    assert error_code_for_status(418) == "HTTP_ERROR"
