"""Non-finite inputs must not certify reference-uncertainty feasibility."""
import math

import pytest

from services.reference_uq_adjudicator import adjudicate


@pytest.mark.parametrize("threshold,u_ref", [
    (math.nan, 0.1), (1.0, math.nan),
    (math.inf, 0.1), (-math.inf, 0.1),
    (1.0, math.inf), (1.0, -math.inf),
    (math.inf, math.inf), (math.nan, None),
])
def test_nonfinite_is_gap(threshold, u_ref):
    result = adjudicate(threshold, u_ref)
    assert result.verdict == "GAP"
    assert result.effective_floor is None


@pytest.mark.parametrize("threshold,u_ref,k,expected", [
    (1.0, 0.49, 2, "PASS"),
    (1.0, 0.5, 2, "PASS"),
    (1.0, 0.51, 2, "UNACHIEVABLE"),
    (0.0, 0.0, 2, "PASS"),
    (1.0, None, 2, "GAP"),
])
def test_valid_boundary_unchanged(threshold, u_ref, k, expected):
    result = adjudicate(threshold, u_ref, k)
    assert result.verdict == expected
    assert result.effective_floor == (None if u_ref is None else u_ref * k)
