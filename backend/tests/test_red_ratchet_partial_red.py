import os
import subprocess
import sys
import pytest

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ops import red_ratchet as R

@pytest.fixture(scope='module')
def real_red(tmp_path_factory):
    root = tmp_path_factory.mktemp('real-red')
    (root/'test_two.py').write_text('def test_a():\n    assert False\ndef test_b():\n    assert False\n')
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    env.pop('PYTEST_ADDOPTS', None)
    proc = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--color=no'], cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    return proc.stdout

def test_actual_two_reds(real_red):
    assert R.parse_log(real_red, 1) == {'test_two.py::test_a', 'test_two.py::test_b'}

def test_partial_capture_rejected(real_red):
    log = '\n'.join(line for line in real_red.splitlines() if not line.startswith('FAILED test_two.py::test_b'))
    with pytest.raises(ValueError, match='inconsistent'):
        R.parse_log(log, 1)

def test_duplicate_summary_does_not_hide_missing_node(real_red):
    log = '\n'.join(line.replace('FAILED test_two.py::test_b', 'FAILED test_two.py::test_a') for line in real_red.splitlines())
    with pytest.raises(ValueError, match='inconsistent'):
        R.parse_log(log, 1)

def test_status_counts_must_match():
    with pytest.raises(ValueError, match='inconsistent'):
        R.parse_log('FAILED tests/test_a.py::test_x\n1 error in 0.1s\n', 1)

def test_fail_and_teardown_error_same_node():
    assert R.parse_log('FAILED test_a.py::test_x\nERROR test_a.py::test_x\n1 failed, 1 error in 0.1s\n', 1) == {'test_a.py::test_x'}

def test_missing_stats_legacy_still_supported():
    assert R.parse_log('FAILED test_a.py::test_x\n', 1) == {'test_a.py::test_x'}
