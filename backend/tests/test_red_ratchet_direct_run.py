"""Direct ratchet modes must not treat failed pytest execution as fixed reds."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
RATCHET = ROOT / "tools" / "ops" / "red_ratchet.py"


def _call(mode, suite, baseline):
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [sys.executable, str(RATCHET), mode, "--suite", str(suite),
         "--baseline", str(baseline)],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=60,
    )


@pytest.mark.parametrize("mode", ["measure", "check"])
@pytest.mark.parametrize("kind", ["empty", "missing"])
def test_invalid_direct_run_does_not_clear_baseline(tmp_path, mode, kind):
    suite = tmp_path / "test_target.py"
    if kind == "empty":
        suite.write_text("# intentionally no tests\n", encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    original = json.dumps({"total_red": 1, "suites": {
        str(suite): ["old::test_failure"]}}).encode()
    baseline.write_bytes(original)
    result = _call(mode, suite, baseline)
    assert result.returncode == 2, result.stdout + result.stderr
    assert baseline.read_bytes() == original


@pytest.mark.parametrize("failing", [False, True])
def test_completed_direct_run_keeps_real_verdict(tmp_path, failing):
    suite = tmp_path / "test_target.py"
    suite.write_text("def test_actual():\n    assert " +
                     ("False" if failing else "True") + "\n", encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"total_red": 0, "suites": {
        str(suite): []}}), encoding="utf-8")
    result = _call("check", suite, baseline)
    assert result.returncode == int(failing), result.stdout + result.stderr
    if failing:
        assert "test_actual" in result.stdout
    else:
        assert "0 red" in result.stdout
