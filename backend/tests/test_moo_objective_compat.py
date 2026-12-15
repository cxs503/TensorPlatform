"""Objective evaluation must not require NumPy's two-None clip extension."""
import math

import numpy as np
import pytest

from services.moo_validation.problems import BenchmarkProblem, get_problem


@pytest.mark.parametrize("name", ["ZDT1", "ZDT2", "ZDT3"])
def test_objectives_match_scalar_reference_without_unbounded_clip(name, monkeypatch):
    # Emulate only the documented NumPy 1.x API restriction, not the math.
    clip = np.clip

    def strict_clip(a, a_min, a_max, *args, **kwargs):
        if a_min is None and a_max is None:
            raise ValueError("One of max or min must be given")
        return clip(a, a_min, a_max, *args, **kwargs)

    monkeypatch.setattr(np, "clip", strict_clip)
    rng = np.random.default_rng(712)
    X = np.vstack([np.array([[0.85, 0., 0., 0., 0.],
                             [0., 0., 0., 0., 0.],
                             [1., 1., 1., 1., 1.]]), rng.random((128, 5))])
    expected = []
    for row in X:
        f = float(row[0])
        g = 1. + 9. * math.fsum(row[1:]) / 4.
        if name == "ZDT2":
            second = g - f * f / g
        else:
            second = g - math.sqrt(g * f)
            if name == "ZDT3":
                second -= f * math.sin(10. * math.pi * f)
        expected.append([f, second])
    actual = get_problem(name, n_var=5).evaluate(X)
    assert actual.shape == (131, 2)
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)
    if name == "ZDT3":
        assert actual[0, 1] < 0.0


def test_result_keeps_signed_values_and_does_not_alias_callback_array():
    values = np.array([[2., -3.]])
    problem = BenchmarkProblem("custom", n_var=2, _evaluate_fn=lambda x: values)
    result = problem.evaluate([0., 1.])
    np.testing.assert_array_equal(result, values)
    assert not np.shares_memory(result, values)


def test_invalid_decision_width_is_still_rejected():
    with pytest.raises(ValueError, match="expected 5 variables"):
        get_problem("ZDT1", n_var=5).evaluate([0., 1.])
