"""Reject malformed scientific magnitudes before arithmetic or comparison."""
import sys

import pytest

from services.reference_uq_adjudicator import adjudicate


@pytest.mark.parametrize("threshold,u_ref", [
    (True, 0.0), (1.0, False), ("1", 0.1), (1.0, "0.1"),
    (None, 0.1), ([1.0], 0.1), (1.0, {"value": 0.1}),
    (10**400, 0.1), (1.0, 10**400),
    (sys.float_info.max, int(sys.float_info.max)),
])
def test_malformed_magnitudes_are_gap(threshold, u_ref):
    result = adjudicate(threshold, u_ref, 2)
    assert result.verdict == "GAP"
    assert result.effective_floor is None


@pytest.mark.parametrize("threshold,u_ref,k,expected", [
    (1, 0, 2, "PASS"), (1, 1, 1, "PASS"),
    (1, 1, 2, "UNACHIEVABLE"), (1, None, 2, "GAP"),
])
def test_real_magnitude_behavior_preserved(threshold, u_ref, k, expected):
    assert adjudicate(threshold, u_ref, k).verdict == expected
