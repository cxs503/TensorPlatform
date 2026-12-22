import json

import pytest

from tools.event_stream.hash_chain import compute_event_hash, verify_hash_chain
from tools.event_stream.log import AuditLog


def make_log(path):
    log = AuditLog(str(path))
    for i in range(4):
        log.append({'event_id': str(i), 'payload': {'index': i}})
    return log


@pytest.mark.parametrize('cut', [1, 2, 3])
def test_reloaded_truncated_prefix_rejected(tmp_path, cut):
    path = tmp_path / 'audit.jsonl'
    make_log(path)
    lines = path.read_text().splitlines(keepends=True)
    path.write_text(''.join(lines[cut:]))
    assert AuditLog(str(path)).verify_integrity() is False


def test_foreign_genesis_rejected_even_with_valid_digest():
    event = {'event_id': 'foreign', 'prev_hash': 'a' * 64}
    event['event_hash'] = compute_event_hash(event)
    assert verify_hash_chain([event]) is False


def test_append_controls_genesis(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = AuditLog(str(path))
    event = log.append({'event_id': 'first', 'prev_hash': 'b' * 64})
    assert event['prev_hash'] is None
    assert AuditLog(str(path)).verify_integrity() is True


def test_complete_chain_and_legacy_genesis(tmp_path):
    path = tmp_path / 'audit.jsonl'
    log = make_log(path)
    assert log.verify_integrity() is True
    assert AuditLog(str(path)).verify_integrity() is True
    event = {'event_id': 'legacy'}
    event['event_hash'] = compute_event_hash(event)
    assert verify_hash_chain([event]) is True
    assert verify_hash_chain([]) is True


def test_payload_tampering_still_rejected(tmp_path):
    path = tmp_path / 'audit.jsonl'
    make_log(path)
    events = [json.loads(line) for line in path.read_text().splitlines()]
    events[1]['payload']['index'] = -1
    assert verify_hash_chain(events) is False
