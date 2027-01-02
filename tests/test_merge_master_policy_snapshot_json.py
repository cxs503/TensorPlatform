"""Reject ambiguous archived policy observations without changing merge gates."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = "cxs503/TensorPlatform"
SHA = "2fab2175f352f6a28a59285f7719394411b435eb"
RUN = dict(id=53242104963, workflow_id=420974145, event="pull_request",
           head_sha=SHA, repository={"full_name": REPO},
           status="completed", conclusion="success")
CHECK = dict(id=123, name="test", head_sha=SHA,
             status="completed", conclusion="success")
WORKFLOWS = json.dumps(dict(total_count=1, workflow_runs=[RUN]))
CHECKS = json.dumps(dict(total_count=1, check_runs=[CHECK]))


def run(tmp_path, workflows=WORKFLOWS, checks=CHECKS):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"TensorPlatform": {"workflow_ids": [420974145],
                                                        "required_checks": ["test"]}}))
    wf = tmp_path / "workflows.json"
    wf.write_text(workflows)
    ck = tmp_path / "checks.json"
    ck.write_text(checks)
    return subprocess.run([sys.executable, "-m", "tools.merge_master.policy_observation",
                           str(manifest), REPO, "--policy-owner", "cxs503", SHA,
                           str(wf), str(ck)], cwd=ROOT, capture_output=True, text=True)


@pytest.mark.parametrize("field, replacement", [
    ('"total_count": 1', '"total_count": 2, "total_count": 1'),
    ('"conclusion": "success"', '"conclusion": "failure", "conclusion": "success"'),
    ('"head_sha":', '"head_sha": "wrong", "head_sha":'),
])
@pytest.mark.parametrize("which", ["workflows", "checks"])
def test_duplicate_evidence_refused(tmp_path, which, field, replacement):
    raw = {"workflows": WORKFLOWS, "checks": CHECKS}[which]
    result = run(tmp_path, **{which: raw.replace(field, replacement)})
    assert result.returncode == 2, result.stdout + result.stderr
    assert not result.stdout


@pytest.mark.parametrize("which", ["workflows", "checks"])
@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999"])
def test_nonfinite_evidence_refused(tmp_path, which, value):
    raw = {"workflows": WORKFLOWS, "checks": CHECKS}[which]
    result = run(tmp_path, **{which: raw[:-1] + ', "extra": ' + value + '}'})
    assert result.returncode == 2, result.stdout + result.stderr
    assert not result.stdout


def test_valid_observation_remains_read_only(tmp_path):
    result = run(tmp_path)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["observations_match_manifest"]
    assert not report["approval_verified"] and not report["merge_authorized"]


def test_real_failure_remains_non_green(tmp_path):
    result = run(tmp_path, checks=CHECKS.replace('"success"', '"failure"'))
    assert result.returncode == 1, result.stderr
    assert not json.loads(result.stdout)["observations_match_manifest"]
