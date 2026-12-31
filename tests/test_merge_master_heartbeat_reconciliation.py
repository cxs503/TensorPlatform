"""A caught reconciliation exception must not publish a healthy cycle."""
import pytest

from tools.merge_master.engine import CycleReport
from tools.merge_master.heartbeat_report import heartbeat_payload


@pytest.mark.parametrize("count,discovery,expected", [
    (0, False, None),
    (2, False, "reconciliation_incomplete"),
    (0, True, "queue_discovery_incomplete"),
    (2, True, "queue_discovery_incomplete"),
])
def test_cycle_reconciliation_health(count, discovery, expected):
    rep = CycleReport(cycle=1, generated_at="2026-12-31T21:00:00+00:00",
                      dry_run=False)
    rep.audit = {"seq": 3, "head": "a" * 64}
    if count:
        rep.audit["reconciliation_error_count"] = count
    if discovery:
        rep.audit["queue_discovery_errors"] = {"RepoA": "unavailable"}
    row = heartbeat_payload(rep, pid=123, identity={"mode": "execute"})
    assert row.get("error") == expected
    assert row.get("reconciliation_error_count", 0) == count
    assert row.get("queue_discovery_error_count", 0) == int(discovery)
    assert row["audit_seq"] == 3 and row["audit_head"] == "a" * 64
    assert row["counts"] == rep.counts()
