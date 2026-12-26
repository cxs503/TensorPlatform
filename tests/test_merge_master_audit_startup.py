"""Real JSONL files: do not restart Merge Master on an invalid audit chain."""
import json

import pytest

from tools.merge_master.audit import AuditLog, GENESIS, verify


def _written(path):
    log = AuditLog(str(path))
    log.append("cycle_start", {"cycle": 1})
    log.append("decision", {"action": "LEAVE"})
    log.append("cycle_end", {"cycle": 1})
    return log.head


@pytest.mark.parametrize("damage", ["payload", "prefix", "tail_hash", "malformed_middle",
                                    "no_final_newline", "wrong_type", "invalid_utf8"])
def test_startup_refuses_invalid_history(tmp_path, damage):
    path = tmp_path / "audit.jsonl"
    _written(path)
    lines = path.read_bytes().splitlines(keepends=True)
    if damage == "payload":
        record = json.loads(lines[0])
        record["payload"]["cycle"] = 999
        lines[0] = (json.dumps(record) + "\n").encode()
    elif damage == "prefix":
        lines = lines[1:]
    elif damage == "tail_hash":
        record = json.loads(lines[-1])
        record["hash"] = "a" * 64
        lines[-1] = (json.dumps(record) + "\n").encode()
    elif damage == "malformed_middle":
        lines[1] = b'{"seq":\n'
    elif damage == "no_final_newline":
        lines[-1] = lines[-1].rstrip(b"\n")
    elif damage == "wrong_type":
        lines[1] = b'[]\n'
    else:
        lines[1] = b'\xff\n'
    damaged = b"".join(lines)
    path.write_bytes(damaged)
    with pytest.raises(ValueError, match="invalid audit chain"):
        AuditLog(str(path))
    assert path.read_bytes() == damaged
    result = verify(str(path))
    assert result["ok"] is False
    assert result["head"] is None
    assert result["first_bad"] is not None


def test_verified_restart_and_append(tmp_path):
    path = tmp_path / "audit.jsonl"
    head = _written(path)
    # Blank lines are legacy-compatible and not part of sequence numbering.
    path.write_bytes(b"\n" + path.read_bytes() + b"\n")
    restarted = AuditLog(str(path))
    assert restarted.head == head
    rec = restarted.append("cycle_start", {"cycle": 2})
    assert rec["seq"] == 4 and rec["prev"] == head[1]
    assert verify(str(path))["ok"] is True


@pytest.mark.parametrize("exists", [False, True])
def test_new_or_empty_log_starts_at_genesis(tmp_path, exists):
    path = tmp_path / "audit.jsonl"
    if exists:
        path.touch()
    log = AuditLog(str(path))
    assert log.head == (0, GENESIS)
    assert log.append("cycle_start", {})["seq"] == 1
    assert verify(str(path))["ok"] is True


def test_live_boundary_lexicon_content_drift(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import (
        boundary_policy_identity, require_live_boundary_identity,
    )

    path = tmp_path / "lexicon.json"
    path.write_text(json.dumps({"schema": "tp.boundary.pr_gate_lexicon/v1",
                                "version": "first"}), encoding="utf-8")
    args = SimpleNamespace(lexicon=str(path))
    pinned = boundary_policy_identity(args)
    require_live_boundary_identity(args, pinned)
    path.write_text(json.dumps({"schema": "tp.boundary.pr_gate_lexicon/v1",
                                "version": "second"}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="boundary policy changed"):
        require_live_boundary_identity(args, pinned)
    path.unlink()
    with pytest.raises(RuntimeError, match="boundary policy identity unavailable"):
        require_live_boundary_identity(args, pinned)


def test_boundary_scanner_bytes_are_part_of_identity(tmp_path):
    import hashlib
    from tools.merge_master.runtime_identity import _boundary_policy_digest

    source = tmp_path / "scan.py"
    source.write_bytes(b"verdict = 'FAIL'\n")
    lexicon_sha = hashlib.sha256(b"policy").hexdigest()
    initial = _boundary_policy_digest(source, lexicon_sha)
    assert initial == _boundary_policy_digest(source, lexicon_sha)
    source.write_bytes(b"verdict = 'PASS'\n")
    assert initial != _boundary_policy_digest(source, lexicon_sha)
    with pytest.raises(ValueError):
        _boundary_policy_digest(source, "")
