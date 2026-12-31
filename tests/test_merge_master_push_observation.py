"""Controlled evidence-contract regression; no live writes or merge approval."""
import pytest
from tools.merge_master.push_observation import audit_push_observation

SHA = "a" * 40
REPO = "owner/repo"


def row(id=1, **changes):
    return dict({"id": id, "event": "push", "head_sha": SHA,
                 "head_branch": "main", "repository": {"full_name": REPO},
                 "status": "completed", "conclusion": "success"}, **changes)


def audit(rows, total=None):
    return audit_push_observation({"total_count": len(rows) if total is None else total,
                                   "workflow_runs": rows}, repository=REPO, branch="main", sha=SHA)


def test_other_branch_failure_does_not_contaminate_main():
    report = audit([row(), row(2, head_branch="topic", conclusion="cancelled")])
    assert report["all_observed_success"]
    assert report["default_branch_run_ids"] == [1]
    assert report["excluded_other_branch_run_ids"] == [2]
    assert not report["required_policy_verified"] and not report["merge_authorized"]


def test_other_branch_success_does_not_credit_main():
    report = audit([row(head_branch="topic")])
    assert not report["all_observed_success"] and report["observed_count"] == 0


def test_empty_not_green():
    assert not audit([])["all_observed_success"]


@pytest.mark.parametrize("status,conclusion", [("queued", None), ("completed", "failure"), ("completed", "cancelled")])
def test_main_non_success(status, conclusion):
    report = audit([row(status=status, conclusion=conclusion), row(2, head_branch="topic")])
    assert not report["all_observed_success"] and report["non_success_run_ids"] == [1]


@pytest.mark.parametrize("changes", [{"event": "pull_request"}, {"head_sha": "b" * 40},
                                     {"repository": {"full_name": "other/repo"}}, {"head_branch": None}])
def test_wrong_or_missing_identity(changes):
    with pytest.raises(ValueError):
        audit([row(**changes)])


def test_duplicate_and_partial_refused():
    with pytest.raises(ValueError):
        audit([row(), row()])
    with pytest.raises(ValueError):
        audit([row()], total=2)
