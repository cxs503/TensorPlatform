"""Explicit pytest error counts must not be hidden by a green check."""
import pytest

from tools.merge_master.gates import gate_tests, MissionRecord, Reason


def check(**changes):
    return dict({"id": 1, "name": "unit-tests", "head_sha": "sha1",
                 "status": "completed", "conclusion": "success"}, **changes)


@pytest.mark.parametrize("summary,expected", [
    ("12 passed, 0 failed, 1 error", 1),
    ("12 passed, 0 failed, 0 errors\n3 errors", 3),
    ("12 passed, 2 errors\n0 errors", 2),
    ("12 passed, 2 errors\n4 errors\n4 errors", 4),
    ("12 passed, 1 ERROR", 1),
    ("7524 passed, 0 failed, 50 errors, 61 skipped", 50),
])
def test_reported_errors_block_green_check(summary, expected):
    result = gate_tests(MissionRecord(checks_text=summary), [check()], head_sha="sha1")
    assert not result.ok
    assert result.evidence["pytest_errors"] == expected
    assert result.evidence["reason"] == Reason.TESTS_MISSING


@pytest.mark.parametrize("summary", ["12 passed, 0 errors", "12 passed", ""])
def test_no_errors_preserves_current_ci_gate(summary):
    assert gate_tests(MissionRecord(checks_text=summary), [check()], head_sha="sha1").ok


@pytest.mark.parametrize("checks", [[], [check(head_sha="old")], [check(conclusion="failure")]])
def test_zero_errors_does_not_replace_current_ci(checks):
    assert not gate_tests(MissionRecord(checks_text="12 passed, 0 errors"),
                          checks, head_sha="sha1").ok


def test_existing_failed_count_remains_blocking():
    assert not gate_tests(MissionRecord(checks_text="12 passed, 1 failed, 0 errors"),
                          [check()], head_sha="sha1").ok


@pytest.mark.parametrize("name", [
    "latest package", "inspect metadata", "special build", "contest publish",
    "attestation signing", ["tests"], {"tests": True},
])
def test_non_test_check_name_does_not_supply_test_evidence(name):
    result = gate_tests(MissionRecord(checks_text="12 passed"),
                        [check(name=name)], head_sha="sha1")
    assert not result.ok
    assert result.evidence["test_checks_green"] == []
    assert result.evidence["reason"] == Reason.TESTS_MISSING


@pytest.mark.parametrize("name", [
    "unit-tests", "contract tests", "backend suite", "pytest main",
    "tests (3.11)", "test_cpu", "Spec", "unittest", "TESTS / linux",
])
def test_explicit_test_tokens_preserve_current_ci_evidence(name):
    assert gate_tests(MissionRecord(checks_text="12 passed"),
                      [check(name=name)], head_sha="sha1").ok
