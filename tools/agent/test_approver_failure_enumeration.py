"""Real pytest subprocess regressions; no replacement of the subprocess/API."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_approver import enumerate_failures


@pytest.mark.parametrize(('source', 'expected'), [
    ('def test_ok():\n    assert True\n', []),
    ('def test_bad():\n    assert False\n', ['tests/test_actual.py::test_bad']),
    ('# no tests collected\n', None),
    ('import nonexistent_tensor_governance_dependency_123456\n', None),
    ('def test_broken(\n', None),
])
def test_real_pytest_exit(tmp_path, source, expected):
    tests = tmp_path / 'tests'
    tests.mkdir()
    (tests / 'test_actual.py').write_text(source, encoding='utf-8')
    assert enumerate_failures(str(tmp_path), sys.executable) == expected


def test_missing_tests_directory(tmp_path):
    assert enumerate_failures(str(tmp_path), sys.executable) is None


def test_unavailable_interpreter(tmp_path):
    assert enumerate_failures(str(tmp_path), str(tmp_path / 'missing-python')) is None
