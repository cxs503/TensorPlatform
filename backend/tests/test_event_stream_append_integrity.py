import json

import pytest

from tools.event_stream.log import AuditLog


def test_input_mutation_does_not_change_committed_event(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    source = {'event_id': 'one', 'payload': {'values': [1]}}
    log.append(source)
    source['payload']['values'].append(2)
    assert log.verify_integrity()
    assert log.replay() == AuditLog(str(path)).replay()


def test_return_value_cannot_mutate_committed_event(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    saved = log.append({'event_id': 'one', 'payload': {'values': [1]}})
    saved['payload']['values'].append(2)
    saved['event_hash'] = '0' * 64
    log.append({'event_id': 'two'})
    assert log.verify_integrity()
    assert log.replay() == AuditLog(str(path)).replay()


def test_replay_cannot_mutate_committed_event(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    log.append({'event_id': 'one', 'payload': {'values': [1]}})
    log.replay()[0]['payload']['values'].append(2)
    assert log.verify_integrity()
    assert log.replay() == AuditLog(str(path)).replay()


def test_failed_append_leaves_no_phantom_predecessor(tmp_path):
    path = tmp_path / 'missing' / 'audit.jsonl'
    log = AuditLog(str(path))
    with pytest.raises(FileNotFoundError):
        log.append({'event_id': 'not-written'})
    assert log.replay() == []
    path.parent.mkdir()
    saved = log.append({'event_id': 'written'})
    assert saved['prev_hash'] is None
    assert AuditLog(str(path)).verify_integrity()


def test_failed_append_preserves_existing_in_memory_history(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    log.append({'event_id': 'one'})
    original = path.read_bytes()
    backup = tmp_path / 'backup.jsonl'
    path.rename(backup)
    path.mkdir()
    with pytest.raises(IsADirectoryError):
        log.append({'event_id': 'not-written'})
    path.rmdir()
    backup.rename(path)
    assert path.read_bytes() == original
    assert len(log.replay()) == 1
    log.append({'event_id': 'two'})
    assert log.verify_integrity()
    assert log.replay() == AuditLog(str(path)).replay()


def test_unserializable_cycle_does_not_change_existing_log(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    log.append({'event_id': 'one'})
    original = path.read_bytes()
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError):
        log.append({'event_id': 'bad', 'payload': cycle})
    assert path.read_bytes() == original
    assert log.replay() == AuditLog(str(path)).replay()
    assert log.verify_integrity()


def test_normal_append_preserves_jsonl_format_and_chain(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    first = log.append({'event_id': 'one', 'payload': {'value': 1}})
    second = log.append({'event_id': 'two'})
    assert second['prev_hash'] == first['event_hash']
    assert [json.loads(line) for line in path.read_text().splitlines()] == log.replay()
    assert AuditLog(str(path)).verify_integrity()
