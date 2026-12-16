"""Application logging must not become a fake pytest failure node."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ops import red_ratchet as R  # noqa: E402


@pytest.mark.parametrize("failing", [False, True])
def test_actual_pytest_logging_preserves_verdict(tmp_path, failing):
    (tmp_path / "test_case.py").write_text(
        'import logging\n'
        'def test_actual():\n'
        '    logging.getLogger("main").error("application error")\n'
        f'    assert {not failing}\n', encoding="utf-8")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-s", "test_case.py",
         "--log-cli-level=ERROR", "--log-cli-format=%(levelname)s [%(name)s] %(message)s"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    log = proc.stdout + proc.stderr
    print(log)
    assert proc.returncode == int(failing), log
    assert "ERROR [main] application error" in log
    assert R.parse_log(log, proc.returncode) == (
        {"test_case.py::test_actual"} if failing else set())


def test_truncated_failed_run_with_only_logger_line_is_not_complete():
    with pytest.raises(ValueError, match="truncated"):
        R.parse_log("ERROR [main] application error\n", 1)


def test_timestamped_collection_error_and_parameterized_failure_remain_red():
    log = ("2026-12-16T22:40:34.9451974Z ERROR [main] application error\n"
           "2026-12-16T22:40:35.0000000Z ERROR tests/test_collect.py - ImportError\n"
           "FAILED tests/[case].py::test_actual[param] - AssertionError\n"
           "1 failed, 1 error in 0.1s\n")
    assert R.parse_log(log, 1) == {
        "tests/test_collect.py", "tests/[case].py::test_actual[param]"}


def test_path_starting_with_brackets_is_still_a_failure_node():
    assert R.parse_log("FAILED [case].py::test_actual - AssertionError\n", 1) == {
        "[case].py::test_actual"}
