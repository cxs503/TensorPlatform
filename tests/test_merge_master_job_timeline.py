"""Exact job timing regressions; controlled fixtures are not live CI evidence."""
import pytest
from tools.merge_master.merge_timeline import audit_merge_job_timeline

SHA = "a" * 40
PR = {"number": 17, "merged": True, "merged_at": "2026-12-31T03:51:30Z",
      "merge_commit_sha": "b" * 40, "head": {"sha": SHA},
      "base": {"ref": "main", "repo": {"full_name": "cxs503/Example", "id": 12}}}
RUN = {"id": 101, "workflow_id": 2, "run_attempt": 1, "head_sha": SHA,
       "repository": {"full_name": "cxs503/Example"}, "event": "pull_request",
       "status": "completed", "conclusion": "success", "pull_requests": [],
       "created_at": "2026-12-31T03:25:22Z", "updated_at": "2026-12-31T03:56:21Z"}


def job(**changes):
    return dict({"id": 11, "name": "backend", "head_sha": SHA, "run_id": 101,
                 "run_attempt": 1, "status": "completed", "conclusion": "success",
                 "started_at": "2026-12-31T03:50:38Z",
                 "completed_at": "2026-12-31T03:56:20Z"}, **changes)


def snapshot(*jobs):
    return {"total_count": len(jobs), "jobs": list(jobs)}


def test_first_attempt_finishing_after_merge():
    out = audit_merge_job_timeline(PR, RUN, snapshot(job()))
    j = out["jobs"][0]
    assert j["completion_minus_merge_seconds"] == 290
    assert j["first_attempt_job_incomplete_at_merge"]
    assert not out["all_observed_jobs_succeeded_before_merge"]
    assert not out["compliance_verified"] and not out["required_policy_verified"]
    assert out["association"] == "head_only"


def test_prior_attempt_not_inferred_on_rerun():
    out = audit_merge_job_timeline(PR, dict(RUN, run_attempt=2), snapshot(job(run_attempt=2)))
    assert not out["jobs"][0]["first_attempt_job_incomplete_at_merge"]
    assert out["jobs"][0]["timing_evidence"] == "completed_after_merge"


@pytest.mark.parametrize("finish,expected", [("2026-12-31T03:51:29Z", True),
                                            ("2026-12-31T03:51:30Z", False)])
def test_before_and_same_second(finish, expected):
    out = audit_merge_job_timeline(PR, RUN, snapshot(job(completed_at=finish)))
    assert out["all_observed_jobs_succeeded_before_merge"] is expected
    assert not out["compliance_verified"]


@pytest.mark.parametrize("change", [{"run_id": 102}, {"run_attempt": 2},
                                    {"head_sha": "c" * 40}, {"id": 0},
                                    {"completed_at": None},
                                    {"completed_at": "2026-12-31T03:50:00Z"},
                                    {"completed_at": "2026-12-31T03:57:00Z"},
                                    {"status": "queued"}])
def test_invalid_job_rejected(change):
    with pytest.raises(ValueError):
        audit_merge_job_timeline(PR, RUN, snapshot(job(**change)))


def test_duplicate_and_incomplete_and_empty():
    with pytest.raises(ValueError):
        audit_merge_job_timeline(PR, RUN, snapshot(job(), job()))
    with pytest.raises(ValueError):
        audit_merge_job_timeline(PR, RUN, {"total_count": 2, "jobs": [job()]})
    assert not audit_merge_job_timeline(PR, RUN, snapshot())["all_observed_jobs_succeeded_before_merge"]
