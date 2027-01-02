"""Live REST field projections captured 2027-01-02 UTC, plus boundary mutations.
No live network calls, no claim of required policy or scientific validation.
"""
import pytest
from tools.merge_master.push_observation import audit_push_observation

LBM_SHA = "f64eabb90f380156fe28d5718e75aba7fd6c6a8f"
FEM_SHA = "e6f388775fd24afe746b27315e08affbb2103289"


def observe(repo, sha, rows):
    # Projection of exact REST run identity/lifecycle fields used by the audit.
    runs = [dict(id=i, head_sha=sha, head_branch=branch, event="push",
                 repository={"full_name": repo}, status=status, conclusion=conclusion)
            for i, branch, status, conclusion in rows]
    report = audit_push_observation(dict(total_count=len(runs), workflow_runs=runs),
                                    repository=repo, branch="main", sha=sha)
    assert report["required_policy_verified"] is False
    assert report["merge_authorized"] is False
    return report


def test_real_fem_no_observed_runs():
    r = observe("cxs503/TensorFEM", FEM_SHA, [])
    assert r["observation_state"] == "no_default_branch_runs"
    assert not r["all_observed_success"]


LBM = [(53228956968, "main", "queued", None),
       (53228956930, "main", "queued", None),
       (53228956960, "main", "completed", "success"),
       (53228956947, "main", "completed", "success")]


def test_real_lbm_mixed_pending_and_success():
    r = observe("cxs503/TensorLBM", LBM_SHA, LBM)
    assert r["observation_state"] == "pending"
    assert r["pending_run_ids"] == [53228956930, 53228956968]
    assert r["terminal_non_success_run_ids"] == []
    assert not r["all_observed_success"]


@pytest.mark.parametrize("status,conclusion,expected", [
    ("completed", "failure", "terminal_non_success"),
    ("completed", "cancelled", "terminal_non_success"),
    ("completed", None, "unknown"),
    ("queued", "success", "unknown"),
    ("unexpected", None, "unknown"),
    ("completed", "success", "all_observed_success"),
])
def test_lifecycle_boundaries(status, conclusion, expected):
    r = observe("cxs503/TensorLBM", LBM_SHA, [(53228956968, "main", status, conclusion)])
    assert r["observation_state"] == expected
    assert r["all_observed_success"] == (expected == "all_observed_success")


def test_mixed_terminal_and_waiting_retains_both():
    rows = [(53228956968, "main", "completed", "failure"), *LBM[1:]]
    r = observe("cxs503/TensorLBM", LBM_SHA, rows)
    assert r["observation_state"] == "terminal_non_success"
    assert r["pending_run_ids"] == [53228956930]
    assert r["terminal_non_success_run_ids"] == [53228956968]
    assert sorted(r["non_success_run_ids"]) == sorted(r["pending_run_ids"] + r["terminal_non_success_run_ids"])


def test_other_branch_not_main_evidence():
    r = observe("cxs503/TensorLBM", LBM_SHA, [(53228956968, "dev", "completed", "success")])
    assert r["observation_state"] == "no_default_branch_runs"
    assert r["excluded_other_branch_run_ids"] == [53228956968]
    assert not r["all_observed_success"]
