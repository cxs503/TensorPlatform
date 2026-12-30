"""Public REST observations of TensorPhysics PR 825 on 2026-12-30.

The workflow IDs are observed IDs, not an approved required-workflow policy.
No simulated transport or merge execution; perturbations are unit tests.
"""
import pytest
from tools.merge_master.merge_timeline import audit_merge_timeline

PR = {"number": 825, "merged": True, "merged_at": "2026-12-30T08:39:40Z",
      "head": {"sha": "1858bac650fa32772f6668fb7e53669c1dc2da2d"},
      "base": {"ref": "main", "repo": {"full_name": "cxs503/TensorPhysics", "id": 1414092451}},
      "merge_commit_sha": "53d84c6be3601bfa96e1afe8354a9a9e5debd03a"}
RUNS = [dict(id=i, workflow_id=w, status=s, conclusion=c,
             created_at="2026-12-30T08:28:37Z", updated_at=t, run_attempt=1,
             head_sha=PR["head"]["sha"], event="pull_request",
             repository={"full_name": "cxs503/TensorPhysics"}, pull_requests=[])
        for i, w, s, c, t in [
            (52711973360, 381108319, "in_progress", None, "2026-12-30T08:41:02Z"),
            (52711973237, 382011502, "completed", "success", "2026-12-30T08:33:34Z"),
            (52711973245, 382021170, "completed", "success", "2026-12-30T08:35:30Z"),
            (52711973308, 382063745, "completed", "failure", "2026-12-30T08:35:49Z"),
        ]]


def test_real_failure_timing_consistent():
    report = audit_merge_timeline(PR, RUNS)
    row = report["runs"][-1]
    assert row["classification"] == row["timing_evidence"] == "failure_observed_before_merge"
    assert row["merge_minus_update_seconds"] == 231
    assert report["compliance_verified"] is False


@pytest.mark.parametrize("conclusion", ["cancelled", "timed_out", "action_required", "neutral", "skipped", "stale", "startup_failure"])
def test_terminal_non_success_before_merge(conclusion):
    row = audit_merge_timeline(PR, [dict(RUNS[-1], conclusion=conclusion)])["runs"][0]
    assert row["timing_evidence"] == "terminal_non_success_observed_before_merge"


@pytest.mark.parametrize("updated_at", [PR["merged_at"], "2026-12-30T08:40:00Z"])
def test_terminal_non_success_late_or_equal_unproven(updated_at):
    row = audit_merge_timeline(PR, [dict(RUNS[-1], conclusion="cancelled", updated_at=updated_at)])["runs"][0]
    assert row["timing_evidence"] == "timing_unproven"


def test_pending_and_success_unchanged():
    report = audit_merge_timeline(PR, RUNS[:3])
    assert [r["timing_evidence"] for r in report["runs"]] == [
        "first_attempt_still_incomplete", "success_observed_before_merge", "success_observed_before_merge"]
    assert not report["compliance_verified"]


def test_unknown_conclusion_is_not_terminal_proof():
    row = audit_merge_timeline(PR, [dict(RUNS[-1], conclusion="unknown")])["runs"][0]
    assert row["timing_evidence"] == "timing_unproven"
