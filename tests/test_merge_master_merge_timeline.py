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


# Exact public GitHub REST projection: TensorLBM PR 4053, five first attempts
# observed queued after the merge. These are historical observations, not mocks.
LBM_PR = {"number": 4053, "merged": True, "merged_at": "2026-12-29T18:19:30Z",
          "head": {"sha": "4bed82a3b6636484fbf959da20800e76e2e24897"},
          "base": {"ref": "main", "repo": {"full_name": "cxs503/TensorLBM", "id": 1246436336}},
          "merge_commit_sha": "eae7002249b901a0269ce254ffea2775129727e2"}
LBM_RUNS = [{"id": run_id, "workflow_id": workflow_id, "event": "pull_request",
             "head_sha": LBM_PR["head"]["sha"], "repository": {"full_name": "cxs503/TensorLBM"},
             "status": "queued", "conclusion": None, "run_attempt": 1, "pull_requests": [],
             "created_at": "2026-12-29T18:19:22Z", "updated_at": "2026-12-29T18:19:22Z"}
            for run_id, workflow_id in [(52584251726, 421233679), (52584251845, 425785472),
                                        (52584251757, 466211370), (52584251758, 281422363),
                                        (52584251753, 417363997)]]


def test_real_first_attempts_still_incomplete_after_merge():
    report = audit_merge_timeline(LBM_PR, LBM_RUNS)
    assert len(report["runs"]) == 5
    assert not report["compliance_verified"]
    for row in report["runs"]:
        assert row["association"] == "head_only"
        assert row["timing_evidence"] == "first_attempt_still_incomplete"
        assert row["merge_minus_creation_seconds"] == 8
        assert row["classification"] == "no_failure_proof"


@pytest.mark.parametrize("changes,expected", [
    ({"run_attempt": 2}, "timing_unproven"),
    ({"created_at": "2026-12-29T18:19:31Z", "updated_at": "2026-12-29T18:19:31Z"}, "run_created_after_merge"),
    ({"status": "completed", "conclusion": "success"}, "success_observed_before_merge"),
    ({"status": "completed", "conclusion": "success", "updated_at": LBM_PR["merged_at"]}, "timing_unproven"),
    ({"status": "queued", "conclusion": "success"}, "timing_unproven"),
])
def test_timing_does_not_infer_required_checks_or_merge_authorization(changes, expected):
    report = audit_merge_timeline(LBM_PR, [dict(LBM_RUNS[0], **changes)])
    assert report["runs"][0]["timing_evidence"] == expected
    assert not report["compliance_verified"]
