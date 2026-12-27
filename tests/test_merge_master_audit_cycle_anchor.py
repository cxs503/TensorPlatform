"""Exercise real durable audit files and a no-work production cycle."""
import pytest

from tools.merge_master.audit import AuditLog, verify
from tools.merge_master.cli import main
from tools.merge_master.engine import Reconciler


def test_completed_cycle_publishes_terminal_audit_head(tmp_path):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(str(path))
    rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                     merger=None, audit=audit, state_path=str(tmp_path / "state.json"))
    report = rec.run_cycle(prs=[])
    assert audit.records()[-1]["kind"] == "cycle_end"
    assert (report.audit["seq"], report.audit["head"]) == audit.head
    assert verify(str(path), expected_head=report.audit["head"])["ok"]


def test_pinned_head_detects_valid_prefix_truncation(tmp_path):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(str(path))
    audit.append("cycle_start", {"cycle": 1})
    checkpoint = audit.append("cycle_end", {"cycle": 1})["hash"]
    assert verify(str(path), expected_head=checkpoint)["ok"]
    path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
    assert verify(str(path))["ok"]  # internally valid, but no longer complete
    report = verify(str(path), expected_head=checkpoint)
    assert not report["ok"] and report["error"] == "audit head mismatch"
    assert main(["verify-audit", "--audit", str(path), "--expected-head", checkpoint]) == 2


@pytest.mark.parametrize("bad", ["", "a" * 63, "G" * 64, 1])
def test_invalid_checkpoint_rejected(tmp_path, bad):
    with pytest.raises(ValueError, match="invalid expected audit head"):
        verify(str(tmp_path / "audit.jsonl"), expected_head=bad)
