import json
import socket
import tempfile
from pathlib import Path

from fastapi import HTTPException
import pytest

from services import factory_codex, factory_codex_daemon


def test_daemon_configuration_does_not_require_a_cli_or_credentials_file(monkeypatch, tmp_path):
    # AF_UNIX has a 108-byte path limit; pytest paths can exceed it.
    short = tempfile.TemporaryDirectory(prefix='kd-', dir='/tmp')
    path = Path(short.name) / 'daemon.sock'
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(str(path))
    try:
        monkeypatch.setenv('CODEX_HOME', str(tmp_path))
        monkeypatch.setenv('FACTORY_MODEL_BACKEND', 'codex')
        monkeypatch.setenv('FACTORY_CODEX_TRANSPORT', 'daemon')
        monkeypatch.setenv('FACTORY_CODEX_MODEL', 'gpt-6.1-sol')
        monkeypatch.setenv('FACTORY_CODEX_DAEMON_SOCKET', str(path))
        monkeypatch.setattr(factory_codex.shutil, 'which', lambda _: None)
        result = factory_codex.status()
        assert result['configured']
        assert result['authentication'] == 'codex-daemon-session'
        assert not (tmp_path / 'auth.json').exists()
        assert all(not key.startswith('_') for key in result)
    finally:
        listener.close()
        short.cleanup()


class FakeWebSocket:
    def __init__(self, mode='ok'):
        self.mode = mode
        self.messages = []
        self.sent = []
        self.closed = False

    def send(self, raw):
        request = json.loads(raw)
        self.sent.append(request)
        method = request.get('method')
        if method == 'initialized' or method == 'turn/interrupt':
            return
        result = {}
        if method == 'account/read':
            result = {'account': None if self.mode == 'missing_account' else {'type': 'chatgpt'}}
        elif method == 'thread/start':
            result = {'thread': {'id': 'our-thread'}}
        elif method == 'turn/start':
            result = {'turn': {'id': 'our-turn', 'status': 'inProgress'}}
            # Notifications may arrive before the RPC response. Another thread's
            # completion must never satisfy this inference.
            self.messages.append({'method': 'turn/completed', 'params': {
                'threadId': 'unrelated-thread', 'turn': {'id': 'other-turn', 'status': 'completed'}}})
        self.messages.append({'id': request['id'], 'result': result})
        if method != 'turn/start' or self.mode == 'timeout':
            return
        if self.mode == 'tool':
            self.event('item/started', {'item': {'type': 'mcpToolCall'}})
        text = 'invalid json' if self.mode == 'malformed' else json.dumps(
            {'wrong_field': 'wrong'} if self.mode == 'schema' else {'marker': 'KUNLUN_GPT_OK'})
        self.event('item/completed', {'item': {'type': 'agentMessage', 'text': text}})
        self.event('thread/tokenUsage/updated', {'tokenUsage': {'last': {
            'inputTokens': 100, 'cachedInputTokens': 20, 'outputTokens': 10,
            'secret': 'never-expose'}}})
        self.event('turn/completed', {'turn': {'id': 'our-turn',
            'status': 'failed' if self.mode == 'failed' else 'completed',
            'error': {'message': 'private-provider-secret'} if self.mode == 'failed' else None}})

    def event(self, method, params):
        self.messages.append({'method': method, 'params': {
            'threadId': 'our-thread', 'turnId': 'our-turn', **params}})

    def recv(self, timeout):
        if not self.messages:
            raise TimeoutError
        return json.dumps(self.messages.pop(0))

    def close(self):
        self.closed = True


def prepare(monkeypatch, mode='ok'):
    ws = FakeWebSocket(mode)
    monkeypatch.setattr(factory_codex_daemon, 'unix_connect', lambda *a, **kw: ws)
    monkeypatch.setattr(factory_codex, 'configuration', lambda: {
        'configured': True, 'model': 'gpt-6.1-sol', 'transport': 'daemon',
        '_daemon_socket': '/test/daemon.sock', '_provider_id': 'local', '_provider': {}})
    return ws


def test_existing_daemon_account_is_used_in_a_separate_tool_free_thread(monkeypatch):
    ws = prepare(monkeypatch)
    result = factory_codex.generate('fixed prompt', factory_codex.PROBE_SCHEMA)
    assert result['data'] == {'marker': 'KUNLUN_GPT_OK'}
    assert result['usage'] == {'input_tokens': 100, 'cached_input_tokens': 20, 'output_tokens': 10}
    account = next(x for x in ws.sent if x.get('method') == 'account/read')
    assert account['params'] == {'refreshToken': False}
    thread = next(x for x in ws.sent if x.get('method') == 'thread/start')['params']
    assert thread['ephemeral'] is True
    assert thread['sandbox'] == 'read-only'
    assert thread['config']['features.shell_tool'] is False
    assert thread['config']['features.multi_agent'] is False
    assert thread['baseInstructions'] == factory_codex.INFERENCE_CONTRACT
    assert not any(x.get('method') in {'thread/resume', 'account/login/start'} for x in ws.sent)
    assert ws.closed
    assert not factory_codex._CALL_LOCK.locked()


@pytest.mark.parametrize('mode,status,interrupted', [
    ('tool', 502, True), ('timeout', 504, True), ('failed', 502, True),
    ('malformed', 502, False), ('schema', 502, False), ('missing_account', 503, False)])
def test_daemon_failures_are_bounded_and_cancel_only_their_own_turn(monkeypatch, mode, status, interrupted):
    ws = prepare(monkeypatch, mode)
    with pytest.raises(HTTPException) as caught:
        factory_codex.generate('fixed prompt', factory_codex.PROBE_SCHEMA)
    assert caught.value.status_code == status
    assert 'private-provider-secret' not in caught.value.detail
    cancels = [x for x in ws.sent if x.get('method') == 'turn/interrupt']
    assert bool(cancels) is interrupted
    if cancels:
        assert cancels[0]['params'] == {'threadId': 'our-thread', 'turnId': 'our-turn'}
    assert ws.closed
    assert not factory_codex._CALL_LOCK.locked()
