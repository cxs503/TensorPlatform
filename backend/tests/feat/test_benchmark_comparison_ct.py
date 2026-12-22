"""Numerical contract tests for benchmark comparison coefficients (not CFD evidence)."""
import pytest

from api.domain.ship_benchmark import _valid_comparison_ct


@pytest.mark.parametrize("value", [None, True, False, "0.003", [], {}, 0.0, -0.003,
                                    float("nan"), float("inf"), -float("inf"), 10**400])
def test_invalid_coefficients_are_not_comparisons(value):
    assert not _valid_comparison_ct(value)


@pytest.mark.parametrize("value", [0.003, 1, 1e-9])
def test_positive_finite_coefficients_remain_comparable(value):
    assert _valid_comparison_ct(value)
