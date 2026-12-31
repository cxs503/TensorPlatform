"""A completed cycle can still have incomplete GitHub discovery."""
import json
from types import SimpleNamespace

import pytest

from tools.merge_master.heartbeat_report import heartbeat_payload


@pytest.mark.parametrize("errors", [
    {},
    {"RepoA": "open_pr_snapshot_unavailable"},
    {"RepoA#3": "pr_detail_unavailable_or_wrong_identity"},
    {"RepoA": "open_pr_snapshot_unavailable", "RepoB#4": "pr_detail_exception"},
])
def test_cycle_heartbeat_discovery(tmp_path, errors):
    # Controlled report using the actual CycleReport.audit contract.
    audit = {"seq": 3, "head": "a" * 64}
    if errors:
        audit["queue_discovery_errors"] = errors
    counts = {"total": 1, "merged": 1, "left": 0, "skipped": 0, "planned": 0}
    report = SimpleNamespace(cycle=4, generated_at="2026-12-31T08:00:00+00:00",
                             dry_run=False, audit=audit, counts=lambda: counts)
    identity = {"mode": "execute", "configured_repos": ["RepoA", "RepoB"]}
    path = tmp_path / "heartbeat.json"
    path.write_text(json.dumps(heartbeat_payload(report, pid=123, identity=identity)))
    row = json.loads(path.read_text())
    assert row["counts"] == counts  # preserve successful unrelated work
    assert row["audit_seq"] == 3 and row["audit_head"] == "a" * 64
    assert row["startup_identity"] == identity
    if errors:
        assert row["error"] == "queue_discovery_incomplete"
        assert row["queue_discovery_error_count"] == len(errors)
        assert not any(value in path.read_text() for value in errors.values())
    else:
        assert "error" not in row
        assert "queue_discovery_error_count" not in row
