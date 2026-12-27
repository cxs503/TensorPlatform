"""Regression: malformed check entries must hold a PR, not abort G3."""
import pytest

from tools.merge_master import gates as G
from tools.merge_master.model import Reason

HEAD = "a" * 40


def green():
    return {"name": "contract tests", "head_sha": HEAD,
            "status": "completed", "conclusion": "success"}


@pytest.mark.parametrize("bad", [None, 1, "test", [], {}, {"name": None},
                                 {"name": 5}, {"name": "   "}])
def test_malformed_ci_does_not_abort_or_pass_test_gate(bad):
    checks = [green(), bad]
    assert not G.gate_quality(checks, head_sha=HEAD).ok
    result = G.gate_tests(None, checks, head_sha=HEAD)
    assert not result.ok
    assert result.evidence["reason"] == Reason.TESTS_MISSING
    assert result.evidence["ci"] == "invalid_check_identity"


def test_valid_current_check_is_still_eligible():
    assert G.gate_quality([green()], head_sha=HEAD).ok
    assert G.gate_tests(None, [green()], head_sha=HEAD).ok


def test_empty_evidence_still_holds():
    assert not G.gate_tests(None, [], head_sha=HEAD).ok
