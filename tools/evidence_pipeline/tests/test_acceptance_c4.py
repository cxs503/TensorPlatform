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


@pytest.mark.parametrize("ratio,status,expected", [
    (None, "zero_reference", "undefined (zero reference)"),
    (None, "ratio_overflow", "not representable (overflow)"),
    (None, "invalid_residual", "unavailable (invalid residual)"),
    (2e10, "finite", "2.000e+10"),
])
def test_report_formats_ratio(ratio, status, expected):
    from tools.evidence_pipeline.gen_report import format_conservation_ratio
    assert format_conservation_ratio({"ratio": ratio, "ratio_status": status}) == expected


def test_acceptance_driver_c4_real_controls(tmp_path):
    from tools.evidence_pipeline.acceptance import run_acceptance
    from tools.evidence_pipeline.gen_report import format_conservation_ratio
    report = run_acceptance(tmp_path)
    c4 = next(c for c in report["summary"]["criteria"] if c["id"] == "C4")
    assert c4["passed"] is True, c4
    numbers = c4["numbers"]
    assert numbers["nonconservative_gate_passed"] is False
    assert numbers["nonconservative_sum_rel_residual"] > 1e10 * numbers["conservative_sum_rel_residual"]
    json.dumps(numbers, allow_nan=False)
    assert format_conservation_ratio(numbers)
