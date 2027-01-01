"""Real disk regressions for strict audit JSON, including historical evidence."""
import hashlib
import json

import pytest

from tools.merge_master.audit import AuditLog, GENESIS, verify


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_append_rejects_nonfinite_without_changing_chain(tmp_path, value):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(str(path))
    audit.append("good", {"value": 1.5})
    before, head = path.read_bytes(), audit.head
    with pytest.raises(ValueError):
        audit.append("bad", {"nested": [value]})
    assert path.read_bytes() == before
    assert audit.head == head
    audit.append("good", {"value": 2})
    assert verify(str(path), expected_head=audit.head[1])["ok"]


@pytest.mark.parametrize("token,canonical", [("NaN", "NaN"), ("Infinity", "Infinity"),
                                              ("-Infinity", "-Infinity"), ("1e999", "Infinity")])
def test_historical_nonfinite_chain_is_not_verified_or_resumed(tmp_path, token, canonical):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(str(path))
    audit.append("good", {"value": 1})
    seq, prev = audit.head
    ts, kind = "2026-12-31T00:00:00+00:00", "bad"
    payload = '{"value":' + canonical + '}'
    digest = hashlib.sha256(f"{prev}|{seq+1}|{ts}|{kind}|{payload}".encode()).hexdigest()
    row = {"seq": seq+1, "ts": ts, "kind": kind, "payload": None,
           "prev": prev, "hash": digest}
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row).replace('"payload": null', '"payload": {"value":' + token + '}') + "\n")
    before = path.read_bytes()
    assert not verify(str(path))["ok"]
    with pytest.raises(ValueError):
        AuditLog(str(path))
    with pytest.raises(ValueError):
        audit.records()
    assert path.read_bytes() == before


def test_finite_legacy_digest_and_restart_remain_compatible(tmp_path):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(str(path))
    row = audit.append("good", {"value": 1.25, "nested": [None, -2, "中文"]})
    payload = json.dumps(row["payload"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    expected = hashlib.sha256(f'{GENESIS}|1|{row["ts"]}|good|{payload}'.encode()).hexdigest()
    assert row["hash"] == expected
    assert verify(str(path), expected_head=expected)["ok"]
    resumed = AuditLog(str(path))
    assert resumed.records() == [row]
    resumed.append("good", {"value": 0})
    assert verify(str(path), expected_head=resumed.head[1])["ok"]
