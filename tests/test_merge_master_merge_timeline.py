"""Regression from the public TensorPlatform PR 1502 and run 50564924040.

The fixture is a projection of GitHub REST fields; mutations test refusal and
uncertain timestamps, not a simulated GitHub transport or merge execution.
"""
from copy import deepcopy

import pytest

from tools.merge_master.merge_timeline import audit_merge_timeline

PR = {"number": 1502, "merged": True, "merged_at": "2026-12-20T01:39:30Z",
      "head": {"sha": "6e3400a9091fe9a9ee3ea7a49549bf6960818770"},
      "base": {"repo": {"full_name": "cxs503/TensorPlatform"}},
      "merge_commit_sha": "483edc330453cbddbd3312b04ab8691d8a924f81"}
RUN = {"id": 50564924040, "event": "pull_request", "head_sha": PR["head"]["sha"],
       "repository": {"full_name": "cxs503/TensorPlatform"}, "status": "completed",
       "conclusion": "failure", "created_at": "2026-12-20T01:26:50Z",
       "updated_at": "2026-12-20T01:31:22Z", "run_attempt": 1, "workflow_id": 390141183}


def test_real_failure_precedes_merge():
    report = audit_merge_timeline(PR, [RUN])
    assert report["runs"][0]["classification"] == "failure_observed_before_merge"
    assert report["runs"][0]["merge_minus_update_seconds"] == 488
    assert report["compliance_verified"] is False


@pytest.mark.parametrize("stamp", [PR["merged_at"], "2026-12-20T01:40:00Z"])
def test_equal_or_later_update_cannot_prove_failure_before_merge(stamp):
    assert audit_merge_timeline(PR, [dict(RUN, updated_at=stamp)])["runs"][0]["classification"] == "failure_timing_unproven"


@pytest.mark.parametrize("changes", [{"event": "push"}, {"head_sha": "a" * 40},
                                      {"repository": {"full_name": "another/repo"}},
                                      {"run_attempt": True}, {"updated_at": "2026-12-20T01:31:22"},
                                      {"updated_at": "2026-12-20T01:00:00Z"}])
def test_invalid_identity_or_time_refused(changes):
    with pytest.raises(ValueError):
        audit_merge_timeline(PR, [dict(RUN, **changes)])


def test_duplicate_and_unmerged_refused():
    with pytest.raises(ValueError):
        audit_merge_timeline(PR, [RUN, deepcopy(RUN)])
    with pytest.raises(ValueError):
        audit_merge_timeline(dict(PR, merged=False), [RUN])


def test_empty_pending_and_success_are_not_compliance():
    for runs in ([], [dict(RUN, status="queued", conclusion=None)], [dict(RUN, conclusion="success")]):
        report = audit_merge_timeline(PR, runs)
        assert not report["compliance_verified"]
        assert all(row["classification"] == "no_failure_proof" for row in report["runs"])
