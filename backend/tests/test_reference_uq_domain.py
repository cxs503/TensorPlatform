"""Invalid uncertainty magnitudes and coverage factors cannot certify evidence."""
import json
import math
import sys

import pytest

from services.reference_uq_adjudicator import adjudicate


@pytest.mark.parametrize("threshold,u_ref,k", [
    (-1.0, 0.0, 2), (1.0, -0.1, 2), (1.0, 10.0, 0),
    (1.0, 10.0, -1), (1.0, 0.1, 1.5), (1.0, 0.1, True),
    (1.0, 0.1, math.nan), (1.0, 0.1, math.inf),
    (1.0, 0.1, 7), (1.0, 0.1, "2"),
    (sys.float_info.max, sys.float_info.max, 2),
])
def test_invalid_domain_is_gap(threshold, u_ref, k):
    result = adjudicate(threshold, u_ref, k)
    assert result.verdict == "GAP"
    assert result.effective_floor is None


@pytest.mark.parametrize("threshold,u_ref,k,expected", [
    (0.0, 0.0, 1, "PASS"), (1.0, 0.5, 2, "PASS"),
    (1.0, 0.5, 3, "UNACHIEVABLE"), (1.0, 0.1, 6, "PASS"),
    (1.0, None, 2, "GAP"),
])
def test_valid_domain_unchanged(threshold, u_ref, k, expected):
    result = adjudicate(threshold, u_ref, k)
    assert result.verdict == expected
    assert result.effective_floor == (None if u_ref is None else u_ref * k)
    json.dumps(result.as_dict(), allow_nan=False)
