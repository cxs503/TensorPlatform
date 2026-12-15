"""Numerical reference and fail-closed controls for the implicit friction line."""
import math

import pytest

from api.domain.ship_resistance import schoenherr_cf


def independent_newton(re):
    # Transform to x = 1/sqrt(Cf), then solve with Newton, not Cf bisection.
    log_re = math.log10(re)
    x = 10.0
    for _ in range(50):
        f = 0.242 * x + 2 * math.log10(x) - log_re
        if abs(f) < 1e-14:
            return 1 / x**2
        x -= f / (0.242 + 2 / (x * math.log(10)))
    raise AssertionError("independent Newton reference did not converge")


@pytest.mark.parametrize("re", [1e5, 1e6, 1e7, 1e8, 1e9, 1e10])
def test_friction_matches_independent_root(re):
    cf = schoenherr_cf(re)
    assert cf == pytest.approx(independent_newton(re), rel=1e-10)
    assert abs(0.242 / math.sqrt(cf) - math.log10(re * cf)) < 1e-10


@pytest.mark.parametrize("re", [float('nan'), float('inf'), -1.0, 0.0, 100.0, 1e300])
def test_invalid_or_unbracketed_re_is_rejected(re):
    with pytest.raises(ValueError):
        schoenherr_cf(re)


@pytest.mark.parametrize("tol", [0.0, -1.0, float('nan'), float('inf')])
def test_invalid_tolerance_is_rejected(tol):
    with pytest.raises(ValueError):
        schoenherr_cf(1e7, tol=tol)


@pytest.mark.parametrize("max_iter", [0, -1, True, 2.5])
def test_invalid_iteration_budget_is_rejected(max_iter):
    with pytest.raises(ValueError):
        schoenherr_cf(1e7, max_iter=max_iter)


def test_exhausted_iteration_budget_never_returns_a_reference():
    with pytest.raises(RuntimeError, match="did not converge"):
        schoenherr_cf(1e7, max_iter=1)
