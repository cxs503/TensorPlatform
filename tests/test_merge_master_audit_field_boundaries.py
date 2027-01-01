"""Regression tests of the legacy audit record field boundaries on real disk."""
import json

import pytest

from tools.merge_master.audit import AuditLog, verify


def test_timestamp_kind_boundary_is_not_malleable(tmp_path):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    row = audit.append('review|approved', {'message': 'a|b'})
    trusted_head = audit.head[1]
    assert verify(str(path), expected_head=trusted_head)['ok']
    # Move a delimiter-separated component without changing the stored digest.
    row['ts'] += '|review'
    row['kind'] = 'approved'
    path.write_text(json.dumps(row) + '\n', encoding='utf-8')
    before = path.read_bytes()
    assert not verify(str(path), expected_head=trusted_head)['ok']
    with pytest.raises(ValueError):
        AuditLog(str(path))
    with pytest.raises(ValueError):
        audit.records()
    assert path.read_bytes() == before


@pytest.mark.parametrize('kind', [None, 123, True])
def test_invalid_kind_cannot_poison_ledger(tmp_path, kind):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    audit.append('good', {'value': 1})
    before, head = path.read_bytes(), audit.head
    with pytest.raises(ValueError):
        audit.append(kind, {'value': 2})
    assert path.read_bytes() == before
    assert audit.head == head
    assert verify(str(path), expected_head=head[1])['ok']


def test_valid_delimiters_in_kind_and_payload_remain_compatible(tmp_path):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    row = audit.append('review|approved', {'message': 'a|b'})
    assert verify(str(path), expected_head=row['hash'])['ok']
    assert AuditLog(str(path)).records() == [row]
