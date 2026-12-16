"""C4 report controls: no division by zero, no threshold relaxation."""
import json
import math

import pytest

from tools.evidence_pipeline.acceptance import _conservation_separation


@pytest.mark.parametrize("good,bad,passed,ratio,status", [
    (0.0, 0.02, True, None, "zero_reference"),
    (0.0, 0.0, False, None, "zero_reference"),
    (1e-12, 0.01, False, 1e10, "finite"),
    (1e-12, 0.02, True, 2e10, "finite"),
    (1e-12, 0.001, False, 1e9, "finite"),
    (1e-320, 1.0, True, None, "ratio_overflow"),
    (math.nan, 1.0, False, None, "invalid_residual"),
    (0.0, math.inf, False, None, "invalid_residual"),
    (-1.0, 1.0, False, None, "invalid_residual"),
    (0.0, -1.0, False, None, "invalid_residual"),
    (True, 1.0, False, None, "invalid_residual"),
])
def test_c4_conservation_separation(good, bad, passed, ratio, status):
    result = _conservation_separation(good, bad)
    assert result == (passed, ratio, status)
    json.dumps({"ratio": result[1], "ratio_status": result[2]}, allow_nan=False)
