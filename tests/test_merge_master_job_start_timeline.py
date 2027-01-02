"""Public LBM #4795 actual REST projection; mutations test temporal boundaries."""
import pytest
from tools.merge_master.merge_timeline import audit_merge_job_timeline

SHA = "0aff28670621949174e24114fe3849da61a41d9c"
PR = {"number": 4795, "merged": True, "merged_at": "2027-01-02T00:48:09Z",
      "head": {"sha": SHA}, "base": {"ref": "main", "repo": {
          "id": 1246436336, "full_name": "cxs503/TensorLBM"}},
      "merge_commit_sha": "c707e3a4417a7237f5ed8dba63f01f38aebea236"}
RUN = {"id": 53225185915, "workflow_id": 466211370, "run_attempt": 1,
       "event": "pull_request", "head_sha": SHA,
       "repository": {"full_name": "cxs503/TensorLBM"}, "status": "in_progress",
       "conclusion": None, "created_at": "2027-01-02T00:48:07Z",
       "updated_at": "2027-01-02T01:22:12Z", "pull_requests": []}
JOB = {"id": 164825004640, "run_id": RUN["id"], "run_attempt": 1,
       "head_sha": SHA, "name": "kernel-inventory", "status": "in_progress",
       "conclusion": None, "started_at": "2027-01-02T01:22:11Z", "completed_at": None}


def report(run=RUN, **changes):
    return audit_merge_job_timeline(PR, run, {"total_count": 1, "jobs": [dict(JOB, **changes)]})


def test_actual_first_attempt_started_after_merge():
    out = report()
    j = out["jobs"][0]
    assert j["first_attempt_job_incomplete_at_merge"]
    assert j["start_timing_evidence"] == "started_after_merge"
    assert j["start_minus_merge_seconds"] == 2042
    assert j["timing_evidence"] == "completion_unproven"
    assert not out["required_policy_verified"] and not out["compliance_verified"]


@pytest.mark.parametrize("stamp,expected", [("2027-01-02T00:48:08Z", "started_before_merge"),
                                            (PR["merged_at"], "same_second_unproven"),
                                            (None, "start_unproven")])
def test_start_at_or_before_merge_not_late_start_proof(stamp, expected):
    j = report(started_at=stamp)["jobs"][0]
    assert j["start_timing_evidence"] == expected
    assert not j["first_attempt_job_incomplete_at_merge"]


def test_rerun_not_first_attempt():
    j = report(dict(RUN, run_attempt=2), run_attempt=2)["jobs"][0]
    assert j["start_timing_evidence"] == "started_after_merge"
    assert not j["first_attempt_job_incomplete_at_merge"]


def test_queued_timestamp_not_execution_start():
    j = report(status="queued")["jobs"][0]
    assert j["start_timing_evidence"] == "start_unproven"
    assert not j["first_attempt_job_incomplete_at_merge"]


def test_inconsistent_start_refused():
    with pytest.raises(ValueError, match="inconsistent job timestamps"):
        report(started_at="2027-01-02T01:22:13Z")


def test_run_created_after_merge_not_first_attempt_at_merge():
    j = report(dict(RUN, created_at="2027-01-02T00:48:10Z"))["jobs"][0]
    assert j["start_timing_evidence"] == "started_after_merge"
    assert not j["first_attempt_job_incomplete_at_merge"]
