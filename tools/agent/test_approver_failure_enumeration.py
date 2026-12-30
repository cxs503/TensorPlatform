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


# Source control-flow regression: no live approvals or substitute API.
import ast
import inspect
import auto_approver


def _main():
    return ast.parse(inspect.getsource(auto_approver.main)).body[0]


def _legacy_guard():
    return next(n for n in _main().body if isinstance(n, ast.If)
                and any(isinstance(x, ast.Name) and x.id == 'PASS_ALL_SWITCH'
                        for x in ast.walk(n.test)))


def test_legacy_marker_cannot_approve():
    guard = _legacy_guard()
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                   and n.func.id == 'decide' for n in ast.walk(guard))


def test_legacy_marker_cannot_clear_parked_evidence():
    assert not any(isinstance(n, ast.Attribute) and n.attr == 'write_text'
                   for n in ast.walk(_legacy_guard()))


def test_legacy_marker_cannot_skip_normal_verification():
    assert not any(isinstance(n, ast.Return) for n in ast.walk(_legacy_guard()))
    assert any(isinstance(n, ast.Name) and n.id == 'verify_dev_acceptance'
               for n in ast.walk(_main()))
    assert any(isinstance(n, ast.Name) and n.id == 'verify_stage_promotion'
               for n in ast.walk(_main()))


def test_off_switch_retains_priority():
    first = _main().body[0]
    assert isinstance(first, ast.If)
    assert any(isinstance(n, ast.Name) and n.id == 'OFF_SWITCH'
               for n in ast.walk(first.test))
    assert isinstance(first.body[-1], ast.Return)
