"""Exact-head evidence is not an explicit PR association."""
import pytest
from tools.merge_master.merge_timeline import audit_merge_timeline

PR = {"number": 1502, "merged": True, "merged_at": "2026-12-20T01:39:30Z",
      "head": {"sha": "6e3400a9091fe9a9ee3ea7a49549bf6960818770"},
      "base": {"repo": {"full_name": "cxs503/TensorPlatform", "id": 123}, "ref": "main"},
      "merge_commit_sha": "483edc330453cbddbd3312b04ab8691d8a924f81"}
RUN = {"id": 50564924040, "event": "pull_request", "head_sha": PR["head"]["sha"],
       "repository": {"full_name": "cxs503/TensorPlatform"}, "status": "completed",
       "conclusion": "failure", "created_at": "2026-12-20T01:26:50Z",
       "updated_at": "2026-12-20T01:31:22Z", "run_attempt": 1, "workflow_id": 390141183}
REF = {"number": PR["number"], "head": PR["head"], "base": PR["base"]}

@pytest.mark.parametrize("refs", [None, []])
def test_unassociated_head_evidence(refs):
    row = audit_merge_timeline(PR, [dict(RUN, pull_requests=refs)])["runs"][0]
    assert row["association"] == "head_only"
    assert row["classification"] == "failure_observed_before_merge"


def test_explicit_association():
    report = audit_merge_timeline(PR, [dict(RUN, pull_requests=[REF])])
    assert report["runs"][0]["association"] == "explicit_pr"
    assert not report["compliance_verified"]


@pytest.mark.parametrize("refs", [[dict(REF, number=1503)], [REF, REF],
                                  [dict(REF, head={"sha": "a" * 40})],
                                  [dict(REF, base=dict(PR["base"], ref="other"))],
                                  [dict(REF, base=dict(PR["base"], repo={"id": 456}))],
                                  "invalid"])
def test_inconsistent_associations_refused(refs):
    with pytest.raises(ValueError):
        audit_merge_timeline(PR, [dict(RUN, pull_requests=refs)])
