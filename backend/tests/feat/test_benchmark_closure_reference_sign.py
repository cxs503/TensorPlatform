"""Analytic closure must not accept a negative reference denominator."""
import math

import pytest

from services.benchmark_integrity import (
    FAIL,
    PASS,
    WITHHELD,
    check_displacement_closure,
    check_froude_closure,
    check_resistance_closure,
)


def froude(reference):
    return check_froude_closure(2.0, 10.0, reference)


def displacement(reference):
    return check_displacement_closure(10.0, 2.0, 1.0, 0.5, reference, rho=1000.0)


def resistance(reference):
    return check_resistance_closure(0.004, 2.0, reference, 10.0, 2.0,
                                    wetted_surface_m2=30.0, rho=1000.0)


@pytest.mark.parametrize("check", [froude, displacement, resistance])
@pytest.mark.parametrize("reference", [-1.0, float("nan"), float("inf"), -float("inf")])
def test_invalid_reference_is_failed_without_numeric_error(check, reference):
    result = check(reference)
    assert result["status"] == FAIL
    assert "error_pct" not in result


@pytest.mark.parametrize("check,reference", [
    (froude, 2.0 / math.sqrt(9.81 * 10.0)),
    (displacement, 10.0),
    (resistance, 240.0),
])
def test_exact_positive_reference_closes(check, reference):
    result = check(reference)
    assert result["status"] == PASS
    assert result["error_pct"] == pytest.approx(0.0)


@pytest.mark.parametrize("check", [froude, displacement, resistance])
@pytest.mark.parametrize("reference", [None, 0.0])
def test_missing_reference_remains_withheld(check, reference):
    assert check(reference)["status"] == WITHHELD


def test_axisymmetric_displacement_remains_inapplicable():
    result = check_displacement_closure(10.0, 2.0, 1.0, 0.5, None,
                                        form_type="body_of_revolution")
    assert result["status"] == WITHHELD
