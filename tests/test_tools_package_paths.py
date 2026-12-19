"""Regression: backend and repository tools must resolve in either import order."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("relative_cwd", [".", "backend"])
def test_tools_resolve_in_both_checkout_entrypoints(relative_cwd):
    cwd = ROOT / relative_cwd
    # Match the backend CI's PYTHONPATH=. and start with an empty module cache.
    # The first import deliberately precedes any later repository path insert.
    code = """
import importlib.util
from pathlib import Path
import sys
import tools
root = Path(sys.argv[1])
first = Path(sys.argv[2]) / 'tools'
assert Path(tools.__path__[0]).resolve() == first.resolve()
for name, relative_path in {
    'audit_benchmark_reference': 'tools/audit_benchmark_reference.py',
    'validate_resistance_benchmark': 'tools/validate_resistance_benchmark.py',
    'compare_resistance_vs_reference': 'tools/compare_resistance_vs_reference.py',
    'goal_lint': 'backend/tools/goal_lint.py',
}.items():
    spec = importlib.util.find_spec('tools.' + name)
    assert spec is not None, name
    assert Path(spec.origin).resolve() == (root / relative_path).resolve(), name
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(ROOT), str(cwd)],
        cwd=cwd, env={**os.environ, "PYTHONPATH": "."},
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
