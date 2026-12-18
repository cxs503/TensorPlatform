"""Pytest fixtures."""
import os
import sys

import pytest
from fastapi.testclient import TestClient

# Keep application startup deterministic in tests; request tests do not exercise
# the production background workers.
os.environ.setdefault("SCHEDULER_ENABLED", "false")
os.environ.setdefault("REALTIME_SENSOR_MONITOR_ENABLED", "false")
os.environ.setdefault("ENABLE_JUPYTER", "false")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:  # optional runtime deps (cryptography, ...)
    from main import app
except Exception as exc:  # noqa: BLE001
    _APP_IMPORT_ERROR = exc
    app = None
else:
    _APP_IMPORT_ERROR = None


@pytest.fixture
def client():
    """Run requests inside the FastAPI lifespan so schema setup is deterministic."""
    if app is None:  # pure-module test suites must still collect
        pytest.skip(f"FastAPI app unavailable: {_APP_IMPORT_ERROR}")
    # TestClient(app) without a context manager does not run lifespan startup.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "CHANGE_ME_ADMIN"},
    )
    token = resp.json().get("access_token", "")
    return {"Authorization": f"Bearer {token}"}


# ── built-in async test shim ───────────────────────────────────────────────
# If pytest-asyncio is unavailable, execute coroutine tests with a local loop.
# If the plugin is installed, defer to it.
import asyncio as _asyncio
import inspect as _inspect


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "asyncio: coroutine test executed by the built-in shim"
    )


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem):
    if pyfuncitem.config.pluginmanager.hasplugin("asyncio"):
        return None
    if not _inspect.iscoroutinefunction(pyfuncitem.obj):
        return None
    kwargs = {
        name: pyfuncitem.funcargs[name]
        for name in getattr(pyfuncitem._fixtureinfo, "argnames", ())
    }
    _asyncio.run(pyfuncitem.obj(**kwargs))
    return True
