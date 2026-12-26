"""Deterministic parser regression; no network provider is replaced."""
import pytest
from tools.merge_master.legacy_status import legacy_status_blockers

SHA = "a" * 40

def response(statuses=(), *, state="pending", count=None, sha=SHA):
    return {"status": 200, "json": {"sha": sha, "state": state,
            "total_count": len(statuses) if count is None else count,
            "statuses": [{"context": c, "state": s} for c, s in statuses]}}

@pytest.mark.parametrize("payload,expected", [
    (response(), None),
    (response([("external/test", "success")], state="success"), None),
    (response([("external/test", "failure")], state="failure"), "combined_status_not_successful:failure"),
    (response([("external/test", "error")], state="failure"), "combined_status_not_successful:failure"),
    (response([("external/test", "pending")]), "combined_status_not_successful:pending"),
    (response([("external/test", "failure")], state="success"), "inconsistent_combined_status_state"),
    (response(sha="b" * 40), "invalid_combined_status_identity"),
    (response(count=1), "incomplete_combined_status_page"),
    (response([("A", "success"), ("a", "success")], state="success"), "duplicate_status_context"),
    ({"status": 403}, "combined_status_unavailable"),
    (response([("external/test", "unknown")]), "invalid_status_context"),
])
def test_status_evidence(payload, expected):
    result = legacy_status_blockers([payload], SHA)
    assert result == ([] if expected is None else [{"name": "legacy-status-evidence", "head_sha": SHA,
            "status": "completed", "conclusion": "failure", "error": expected}])


def test_second_page_failure_cannot_hide_behind_first_page():
    first = response([(f"job/{i}", "success") for i in range(100)], count=101, state="failure")
    second = response([("job/100", "failure")], count=101, state="failure")
    assert legacy_status_blockers([first, second], SHA)[0]["error"] == "combined_status_not_successful:failure"


def test_full_green_snapshot_does_not_supply_test_credit():
    first = response([(f"job/{i}", "success") for i in range(100)], count=101, state="success")
    second = response([("job/100", "success")], count=101, state="success")
    assert legacy_status_blockers([first, second], SHA) == []
    assert legacy_status_blockers([first], SHA)[0]["error"] == "incomplete_combined_status_snapshot"
