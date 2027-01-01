"""The evidence read path must validate the same snapshot it returns."""
import json

import pytest

from tools.merge_master.audit import AuditLog, verify


@pytest.mark.parametrize('damage', ['payload', 'sequence', 'extra_field', 'unterminated', 'truncate', 'delete'])
def test_live_reader_rejects_changed_evidence(tmp_path, damage):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    first = audit.append('start', {'pr': 1})
    last = audit.append('decision', {'allowed': False})
    head = audit.head
    if damage == 'delete':
        path.unlink()
    elif damage == 'truncate':
        path.write_text(json.dumps(first) + '\n', encoding='utf-8')
    else:
        if damage == 'payload':
            last['payload']['allowed'] = True
        elif damage == 'sequence':
            last['seq'] = True
        elif damage == 'extra_field':
            last['unhashed'] = 'approval'
        path.write_text(json.dumps(first) + '\n' + json.dumps(last)
                        + ('' if damage == 'unterminated' else '\n'), encoding='utf-8')
    before = path.read_bytes() if path.exists() else None
    assert not verify(str(path), expected_head=head[1])['ok']
    with pytest.raises(ValueError):
        audit.records()
    assert audit.head == head
    assert (path.read_bytes() if path.exists() else None) == before


def test_valid_snapshot_and_empty_reader(tmp_path):
    path = tmp_path / 'audit.jsonl'
    audit = AuditLog(str(path))
    assert audit.records() == []
    rows = [audit.append('decision', {'allowed': False}),
            audit.append('end', {'count': 1})]
    assert audit.records() == rows
    assert AuditLog(str(path)).records() == rows
