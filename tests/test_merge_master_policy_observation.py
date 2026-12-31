"""Public REST projections captured from Platform #1713 and LBM #4345.

Mutations below are negative unit controls, not actual GitHub observations.
"""
from copy import deepcopy
from pathlib import Path

import pytest

from tools.merge_master.policy_observation import audit_observation

MANIFEST = Path(__file__).resolve().parents[1] / "config/merge_master/required_workflows.example.json"
PLATFORM = "cxs503/TensorPlatform"
SHA = "850a171ca7e5458ce5c008f07c01cc28e879a2a7"
LBM = "cxs503/TensorLBM"
LBM_SHA = "1e06f5893f93e971ebf0daf56a3cefadbdd0a327"


def snapshots(repo, sha, run_pairs, check_pairs, status, conclusion):
    runs = [dict(id=i, workflow_id=w, head_sha=sha, event="pull_request",
                 repository={"full_name": repo}, status=status, conclusion=conclusion)
            for i, w in run_pairs]
    checks = [dict(id=i, name=n, head_sha=sha, status=status, conclusion=conclusion)
              for i, n in check_pairs]
    return dict(total_count=len(runs), workflow_runs=runs), dict(total_count=len(checks), check_runs=checks)


def platform():
    return snapshots(PLATFORM, SHA, [(52720767788, 420974145), (52720767716, 413774292),
                                    (52720767940, 414025406), (52720767764, 390141183)],
                     [(163165693463, "boundary gates G1-G3 (baseline, non-blocking)"),
                      (163165693427, "capability audit + regression gate"),
                      (163165693401, "frontend"), (163165693377, "contract tests"),
                      (163165693299, "backend suite"),
                      (163165693071, "capability evidence collection (execution evidence layer)"),
                      (163165692981, "research factory checks"),
                      (163165692829, "merge-master-tests"), (163165692808, "drift")],
                     "completed", "success")


def lbm():
    return snapshots(LBM, LBM_SHA, [(52727883362, 425785472), (52727883283, 421233679),
                                   (52727883284, 281422363), (52727883263, 417363997),
                                   (52727883270, 466211370)],
                     [(163189688096, "package-build"), (163189688058, "platform-test"),
                      (163189688036, "repository-layout"), (163189688013, "test"),
                      (163189687877, "architecture-audit"), (163189687389, "lint"),
                      (163189687141, "structure"), (163189686945, "plan"),
                      (163189686742, "p0-regressions"), (163189686723, "kernel-inventory"),
                      (163189100399, "test"), (163189100284, "platform-test"),
                      (163189100128, "lint"), (163189100082, "repository-layout"),
                      (163189100032, "package-build"), (163189099733, "architecture-audit"),
                      (163189099639, "plan")], "queued", None)


def test_historical_platform_observation_lacks_new_gate_not_authorization():
    report = audit_observation(MANIFEST, PLATFORM, SHA, *platform(), policy_owner="cxs503")
    assert not report["observations_match_manifest"]
    assert report["missing_required_workflow_ids"] == [475694199]
    assert report["missing_required_check_names"] == ["source-tree"]
    assert report["observed_workflow_count"] == 4
    assert report["observed_check_count"] == 9
    assert not report["approval_verified"] and not report["merge_authorized"]


def test_real_lbm_observation_cannot_infer_policy():
    report = audit_observation(MANIFEST, LBM, LBM_SHA, *lbm(), policy_owner="cxs503")
    assert not report["configured_workflow_and_job_policy"]
    assert len(report["non_success_workflow_run_ids"]) == 5
    assert len(report["non_success_check_run_ids"]) == 17
    assert not report["observations_match_manifest"]


def test_missing_required_workflow_and_check():
    w, c = platform()
    w["workflow_runs"].pop(0)
    w["total_count"] -= 1
    c["check_runs"].pop()
    c["total_count"] -= 1
    report = audit_observation(MANIFEST, PLATFORM, SHA, w, c, policy_owner="cxs503")
    assert report["missing_required_workflow_ids"] == [420974145, 475694199]
    assert report["missing_required_check_names"] == ["drift", "source-tree"]
    assert not report["observations_match_manifest"]


@pytest.mark.parametrize("field,value", [("status", "queued"), ("conclusion", "failure")])
def test_non_success_is_not_green(field, value):
    w, c = platform()
    c["check_runs"][0][field] = value
    report = audit_observation(MANIFEST, PLATFORM, SHA, w, c, policy_owner="cxs503")
    assert report["non_success_check_run_ids"] == [163165693463]
    assert not report["observations_match_manifest"]


@pytest.mark.parametrize("kind", ["partial", "duplicate", "wrong_head", "wrong_repo", "wrong_event", "invalid_workflow"])
def test_invalid_evidence_rejected(kind):
    w, c = deepcopy(platform())
    if kind == "partial":
        w["total_count"] += 1
    elif kind == "duplicate":
        c["check_runs"][1]["id"] = c["check_runs"][0]["id"]
    elif kind == "wrong_head":
        c["check_runs"][0]["head_sha"] = LBM_SHA
    elif kind == "wrong_repo":
        w["workflow_runs"][0]["repository"]["full_name"] = LBM
    elif kind == "wrong_event":
        w["workflow_runs"][0]["event"] = "push"
    else:
        w["workflow_runs"][0]["workflow_id"] = None
    with pytest.raises(ValueError):
        audit_observation(MANIFEST, PLATFORM, SHA, w, c, policy_owner="cxs503")


def test_foreign_owner_cannot_reuse_policy():
    w, c = platform()
    foreign = "other-owner/TensorPlatform"
    for run in w["workflow_runs"]:
        run["repository"]["full_name"] = foreign
    with pytest.raises(ValueError, match="policy owner mismatch"):
        audit_observation(MANIFEST, foreign, SHA, w, c, policy_owner="cxs503")


def test_policy_owner_case_insensitive_and_reported():
    report = audit_observation(MANIFEST, PLATFORM, SHA, *platform(), policy_owner="CXS503")
    assert not report["observations_match_manifest"]
    assert report["missing_required_workflow_ids"] == [475694199]
    assert report["declared_policy_owner"] == "CXS503"
    assert not report["merge_authorized"]


@pytest.mark.parametrize("owner", ["", None, "cxs503/TensorPlatform", "other-owner"])
def test_invalid_policy_owner_rejected(owner):
    with pytest.raises(ValueError, match="policy owner mismatch"):
        audit_observation(MANIFEST, PLATFORM, SHA, *platform(), policy_owner=owner)
