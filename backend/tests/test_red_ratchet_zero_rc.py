"""A successful exit code must agree with captured pytest evidence."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ops import red_ratchet as R  # noqa: E402


@pytest.fixture(scope="module")
def real_logs(tmp_path_factory):
    root = tmp_path_factory.mktemp("zero-rc-pytest")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_CURRENT_TEST", None)
    logs = {}
    cases = {"pass": "assert True", "fail": "assert False",
             "skip": "import pytest; pytest.skip('control')"}
    for name, statement in cases.items():
        target = root / f"test_{name}.py"
        target.write_text(f"def test_actual():\n    {statement}\n", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--color=no", target.name],
            cwd=root, env=env, capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode == int(name == "fail"), proc.stdout + proc.stderr
        logs[name] = proc.stdout
        print(f"{name}: actual pytest rc={proc.returncode}\n{proc.stdout}")
    return logs


@pytest.mark.parametrize("name", ["pass", "skip"])
def test_actual_zero_rc_completed_run(real_logs, name):
    assert R.parse_log(real_logs[name], 0) == set()


def test_actual_failure_with_incorrect_zero_rc_is_rejected(real_logs):
    with pytest.raises(ValueError, match="contradicts"):
        R.parse_log(real_logs["fail"], 0)


def test_failed_summary_without_nodes_is_rejected(real_logs):
    summary = real_logs["fail"].strip().splitlines()[-1]
    with pytest.raises(ValueError, match="contradicts"):
        R.parse_log(summary, 0)


def test_truncated_passing_log_is_rejected(real_logs):
    truncated = "\n".join(real_logs["pass"].strip().splitlines()[:-1])
    assert truncated.strip()
    with pytest.raises(ValueError, match="terminal summary"):
        R.parse_log(truncated, 0)


def test_unrelated_nonempty_output_is_rejected():
    with pytest.raises(ValueError, match="terminal summary"):
        R.parse_log("setup completed in 0.2s\n", 0)


def test_positive_error_count_without_nodes_is_rejected():
    with pytest.raises(ValueError, match="contradicts"):
        R.parse_log("1 passed, 2 errors in 0.3s\n", 0)


def test_timestamped_verbose_long_runtime_summary_is_accepted():
    assert R.parse_log(
        "2026-12-19T21:00:00.000Z === 2 passed, 1 warning in 61.23s (0:01:01) ===\n",
        0,
    ) == set()


def test_existing_failed_run_without_final_stats_keeps_red(real_logs):
    truncated = "\n".join(real_logs["fail"].strip().splitlines()[:-1])
    assert R.parse_log(truncated, 1) == {"test_fail.py::test_actual"}
