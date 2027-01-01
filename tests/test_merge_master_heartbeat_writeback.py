"""Durable mission writeback backlog is not a healthy execution cycle."""
import json

import pytest

from tools.merge_master.engine import CycleReport
from tools.merge_master.heartbeat_report import heartbeat_payload


@pytest.mark.parametrize("pending,discovery,reconcile,expected", [
    (0, False, 0, None),
    (1, False, 0, "mission_writeback_pending"),
    (2, True, 0, "queue_discovery_incomplete"),
    (3, False, 1, "reconciliation_incomplete"),
])
def test_pending_receipts_health(pending, discovery, reconcile, expected):
    rep = CycleReport(cycle=1, generated_at="2027-01-01T00:00:00+00:00",
                      dry_run=False)
    rep.audit = {"seq": 3, "head": "a" * 64}
    if pending:
        rep.audit["writeback_pending_count"] = pending
    if discovery:
        rep.audit["queue_discovery_errors"] = {"RepoA": "unavailable"}
    if reconcile:
        rep.audit["reconciliation_error_count"] = reconcile
    row = heartbeat_payload(rep, pid=123, identity={"mode": "execute"})
    assert row.get("error") == expected
    assert row.get("writeback_pending_count", 0) == pending
    assert row["counts"] == rep.counts()
    assert row["audit_head"] == "a" * 64


@pytest.mark.parametrize("dry_run,expected", [(False, 1), (True, 0)])
def test_durable_backlog_outside_cycle_window(tmp_path, dry_run, expected):
    from tools.merge_master.audit import AuditLog
    from tools.merge_master.engine import Reconciler

    state = tmp_path / "state.json"
    receipts = {"RepoA#1": {"mission_id": 7, "repo": "RepoA", "pr": 1,
                            "sha": "a" * 40, "merge_commit": "b" * 40,
                            "error": "acceptance_invalidated"}}
    state.write_text(json.dumps({"writeback_pending": receipts}), encoding="utf-8")
    engine = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                        merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                        state_path=str(state), dry_run=dry_run)
    report = engine.run_cycle(prs=[])
    assert report.audit.get("writeback_pending_count", 0) == expected
    assert json.loads(state.read_text())["writeback_pending"] == receipts
    row = heartbeat_payload(report, pid=123, identity={"mode": "plan" if dry_run else "execute"})
    assert row.get("error") == ("mission_writeback_pending" if expected else None)
    assert row.get("writeback_pending_count", 0) == expected
