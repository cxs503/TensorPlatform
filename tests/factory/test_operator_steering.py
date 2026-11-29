import json
import time

import pytest

from services import factory_native_agent as native


def test_steer_uses_exact_active_identity_without_resume_or_interrupt(tmp_path, monkeypatch):
    folder = tmp_path / '.runtime/sessions/agent-a'
    folder.mkdir(parents=True)
    path = folder / 'native-thread.json'
    state = {'resident_session_id': 'agent-a', 'provider_id': 'local',
             'thread_id': 'thread-a', 'active_turn_id': 'turn-a'}
    path.write_text(json.dumps(state))
    calls = []
    class Connection:
        def __init__(self, *args): self.ws = self
        def call(self, method, params):
            calls.append((method, params))
            return {'turnId': 'turn-a'} if method == 'turn/steer' else {}
        def send(self, raw): pass
        def close(self): pass
    monkeypatch.setattr(native, 'Connection', Connection)
    config = {'_provider_id': 'local', '_daemon_socket': 'fixture'}
    result = native.steer(config, 'Reassess the current approach', root=tmp_path,
                          session_id='agent-a', deadline=time.monotonic()+10)
    assert result['expected_turn_id'] == 'turn-a'
    assert [x[0] for x in calls] == ['initialize', 'turn/steer']
    assert calls[-1][1]['expectedTurnId'] == 'turn-a'
    assert json.loads(path.read_text()) == state
    state['active_turn_id'] = None
    path.write_text(json.dumps(state))
    with pytest.raises(ValueError, match='no active'):
        native.steer(config, 'new input', root=tmp_path, session_id='agent-a', deadline=time.monotonic()+10)
    state['resident_session_id'] = 'agent-b'
    path.write_text(json.dumps(state))
    with pytest.raises(ValueError, match='identity'):
        native.steer(config, 'new input', root=tmp_path, session_id='agent-a', deadline=time.monotonic()+10)
    with pytest.raises(ValueError, match='invalid resident'):
        native.steer(config, 'new input', root=tmp_path, session_id='../agent-a', deadline=time.monotonic()+10)
