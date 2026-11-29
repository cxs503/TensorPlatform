"""Shared access is opt-in and uses the selected account's real permissions."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from api.deps import require_auth, require_role
from api.kunlun_access import router
from fastapi import Depends


@pytest.fixture()
def shared_client(factory):
    app = FastAPI()
    app.include_router(router, prefix='/api/v1')

    @app.get('/whoami')
    def whoami(user=Depends(require_auth)):
        return user

    @app.post('/admin-only')
    def admin_only(user=Depends(require_role('ADMIN'))):
        return {'id': user['id']}

    with TestClient(app) as client:
        yield client


def token_headers(response):
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


@pytest.mark.parametrize('flag', [None, '0', 'true'])
def test_shared_access_disabled_by_default(shared_client, monkeypatch, flag):
    monkeypatch.delenv('TP_AUTO_LOGIN', raising=False)
    if flag is not None:
        monkeypatch.setenv('TP_AUTO_LOGIN', flag)
    assert shared_client.post('/api/v1/auth/auto-login').status_code == 404
    assert shared_client.get('/whoami').status_code == 401


def test_shared_access_defaults_to_real_viewer(shared_client, monkeypatch):
    monkeypatch.setenv('TP_AUTO_LOGIN', '1')
    monkeypatch.delenv('TP_AUTO_LOGIN_USER', raising=False)
    response = shared_client.post('/api/v1/auth/auto-login', json={'username': 'admin', 'role': 'ADMIN'})
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert response.json()['user']['username'] == 'viewer'
    assert response.json()['user']['auto_login'] is True
    headers = token_headers(response)
    assert shared_client.get('/whoami', headers=headers).json()['role'] == 'VIEWER'
    assert shared_client.post('/admin-only', headers=headers).status_code == 403


def test_admin_access_requires_server_selected_admin(shared_client, monkeypatch):
    monkeypatch.setenv('TP_AUTO_LOGIN', '1')
    monkeypatch.setenv('TP_AUTO_LOGIN_USER', 'admin')
    response = shared_client.post('/api/v1/auth/auto-login')
    assert response.json()['user']['is_admin'] is True
    assert shared_client.post('/admin-only', headers=token_headers(response)).status_code == 200


@pytest.mark.parametrize('username', ['missing', 'agent'])
def test_unknown_or_worker_identity_rejected(shared_client, monkeypatch, username):
    monkeypatch.setenv('TP_AUTO_LOGIN', '1')
    monkeypatch.setenv('TP_AUTO_LOGIN_USER', username)
    assert shared_client.post('/api/v1/auth/auto-login').status_code == 503


def test_disabled_account_cannot_get_shared_session(shared_client, factory, monkeypatch):
    monkeypatch.setenv('TP_AUTO_LOGIN', '1')
    monkeypatch.setenv('TP_AUTO_LOGIN_USER', 'admin')
    with factory['engine'].begin() as db:
        db.execute(text("UPDATE users SET is_active=0 WHERE username='admin'"))
    assert shared_client.post('/api/v1/auth/auto-login').status_code == 503
