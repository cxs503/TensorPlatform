"""Read-only policy evidence must be pinned to the exact authorized scope."""
import hashlib
import json

import pytest

from tools.merge_master.policy_audit import audit_policy_coverage, main


def policy(tmp_path):
    p = tmp_path / "policy.json"
    p.write_text(json.dumps({n: {"workflow_ids": [i], "required_checks": ["test"]}
                             for i, n in enumerate(["A", "B"], 1)}))
    return p


def test_inventory_identity_is_canonical_and_case_preserving(tmp_path):
    p = policy(tmp_path)
    a = audit_policy_coverage(p, ["A", "B"])
    b = audit_policy_coverage(p, ["B", "A"])
    expected = hashlib.sha256(b'["A","B"]').hexdigest()
    assert a["inventory_sha256"] == b["inventory_sha256"] == expected
    assert audit_policy_coverage(p, ["a", "B"])["inventory_sha256"] != expected
    assert not a["approval_verified"]


def test_reject_same_count_scope_substitution(tmp_path):
    p = policy(tmp_path)
    pin = hashlib.sha256(b'["A","B"]').hexdigest()
    with pytest.raises(ValueError, match="inventory SHA-256 mismatch"):
        audit_policy_coverage(p, ["A", "C"], expected_inventory_sha256=pin)


def test_reject_policy_byte_change(tmp_path):
    p = policy(tmp_path)
    pin = hashlib.sha256(p.read_bytes()).hexdigest()
    p.write_bytes(p.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="policy SHA-256 mismatch"):
        audit_policy_coverage(p, ["A", "B"], expected_policy_sha256=pin)


def test_both_pins_match_without_granting_approval(tmp_path):
    p = policy(tmp_path)
    report = audit_policy_coverage(p, ["B", "A"],
        expected_policy_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        expected_inventory_sha256=hashlib.sha256(b'["A","B"]').hexdigest())
    assert report["coverage_complete"] is True
    assert report["approval_verified"] is False


def test_cli_pin_failure_returns_two(tmp_path, monkeypatch, capsys):
    p = policy(tmp_path)
    inv = tmp_path / "inventory.json"
    inv.write_text('["A", "B"]')
    monkeypatch.setattr("sys.argv", ["policy_audit", str(p), str(inv),
                                    "--expected-inventory-sha256", "0" * 64])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "inventory SHA-256 mismatch" in capsys.readouterr().err
