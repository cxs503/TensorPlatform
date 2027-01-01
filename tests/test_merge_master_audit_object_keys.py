"""Exercise non-JSON object keys against the actual append/fsync/restart path."""
import pytest

from tools.merge_master.audit import AuditLog, verify


@pytest.mark.parametrize('payload', [
    {2: 'two', 10: 'ten'},
    {'nested': [{2: 'two', 10: 'ten'}]},
    {'nested': {None: 'null'}},
    {'nested': {True: 'boolean'}},
])
def test_non_string_keys_rejected_before_mutation(tmp_path, payload):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    audit.append('valid', {'value': 1})
    before, head = path.read_bytes(), audit.head
    with pytest.raises(ValueError):
        audit.append('invalid', payload)
    assert path.read_bytes() == before
    assert audit.head == head
    assert verify(str(path), expected_head=head[1])['ok']
    resumed = AuditLog(str(path))
    resumed.append('valid', {'nested': [{'10': 'ten', '2': 'two'}]})
    assert verify(str(path), expected_head=resumed.head[1])['ok']


def test_nested_string_keys_remain_valid(tmp_path):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    row = audit.append('valid', {'nested': [{'10': '十', '2': '二'}]})
    assert verify(str(path), expected_head=row['hash'])['ok']
    assert AuditLog(str(path)).records() == [row]
