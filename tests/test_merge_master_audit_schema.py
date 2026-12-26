"""Real file regression: every decoded audit field must be unambiguous."""
import json

import pytest

from tools.merge_master.audit import AuditLog, verify


@pytest.mark.parametrize("damage", ["duplicate_top", "duplicate_nested", "unhashed_field"])
def test_reject_ambiguous_or_unhashed_fields(tmp_path, damage):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(str(path))
    log.append("decision", {"action": "HOLD"})
    original = path.read_text(encoding="utf-8")
    if damage == "duplicate_top":
        changed = original.replace('"kind":"decision"', '"kind":"merge","kind":"decision"')
    elif damage == "duplicate_nested":
        changed = original.replace('"action":"HOLD"', '"action":"MERGE","action":"HOLD"')
    else:
        changed = '{"unhashed_approval":true,' + original[1:]
    assert changed != original
    path.write_text(changed, encoding="utf-8")
    assert not verify(str(path))["ok"]
    with pytest.raises(ValueError, match="invalid audit chain"):
        AuditLog(str(path))
    assert path.read_text(encoding="utf-8") == changed


def test_writer_format_remains_compatible(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(str(path))
    record = log.append("decision", {"action": "HOLD", "detail": {"reasons": []}})
    assert verify(str(path))["head"] == record["hash"]
    assert AuditLog(str(path)).records() == [record]
    assert set(json.loads(path.read_text())) == {"seq", "ts", "kind", "payload", "prev", "hash"}
