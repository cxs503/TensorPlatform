"""Archive parser regression: exact prior LBM run identity, malformed JSON mutations."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = "cxs503/TensorLBM"
SHA = "f64eabb90f380156fe28d5718e75aba7fd6c6a8f"
ROW = dict(id=53228956960, event="push", head_sha=SHA, head_branch="main",
           repository={"full_name": REPO}, status="completed", conclusion="success")
VALID = json.dumps(dict(total_count=1, workflow_runs=[ROW]))


def run(tmp_path, raw, module=True):
    path = tmp_path / "snapshot.json"
    path.write_text(raw, encoding="utf-8")
    entry = ["-m", "tools.merge_master.push_observation"] if module else [str(ROOT / "tools/merge_master/push_observation.py")]
    return subprocess.run([sys.executable, *entry, str(path), REPO, "main", SHA],
                          cwd=ROOT, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("raw", [
    VALID.replace('"total_count": 1', '"total_count": 2, "total_count": 1'),
    VALID.replace('"conclusion": "success"', '"conclusion": "failure", "conclusion": "success"'),
    VALID.replace('"head_branch": "main"', '"head_branch": "other", "head_branch": "main"'),
    VALID.replace('"full_name": "cxs503/TensorLBM"', '"full_name": "other/repo", "full_name": "cxs503/TensorLBM"'),
    VALID[:-1] + ', "extra": NaN}',
    VALID[:-1] + ', "extra": Infinity}',
    VALID[:-1] + ', "extra": 1e999}',
])
def test_ambiguous_archive_refused(tmp_path, raw):
    result = run(tmp_path, raw)
    assert result.returncode == 2, result.stdout + result.stderr
    assert not result.stdout


@pytest.mark.parametrize("module", [True, False])
def test_valid_cli_modes(tmp_path, module):
    result = run(tmp_path, VALID, module)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["all_observed_success"]
    assert not report["merge_authorized"] and not report["required_policy_verified"]


def test_pending_remains_non_green(tmp_path):
    result = run(tmp_path, json.dumps(dict(total_count=1, workflow_runs=[dict(ROW, status="queued", conclusion=None)])))
    assert result.returncode == 1
    assert json.loads(result.stdout)["observation_state"] == "pending"
