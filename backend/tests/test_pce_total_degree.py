"""Analytic polynomial reproduction; no statistical or CFD claim."""
from math import comb

import numpy as np
import pytest

from modules.uq.pce import PCEModel, fit_pce


@pytest.mark.parametrize("dimension,order", [(1, 0), (1, 3), (2, 3), (3, 4)])
def test_total_degree_basis_includes_all_lower_degrees(dimension, order):
    indices = PCEModel(dimension, order)._get_multinomial_indices(order, dimension)
    assert len(indices) == len(set(indices)) == comb(dimension + order, order)
    assert indices[0] == (0,) * dimension
    assert all(len(alpha) == dimension and sum(alpha) <= order for alpha in indices)


def test_exact_mixed_polynomial_predictions_on_unseen_points():
    rng = np.random.default_rng(122)
    x = rng.uniform(-2, 3, (100, 2))
    holdout = rng.uniform(-2, 3, (25, 2))

    def polynomial(z):
        a, b = z.T
        return 5 + 2*a - 3*b + a*b + 0.5*a*a + b**3

    model = fit_pce(x, polynomial(x), ['uniform', 'uniform'], order=3)
    np.testing.assert_allclose(model.predict(holdout), polynomial(holdout), rtol=1e-11, atol=1e-11)


def test_constant_and_linear_reproduction_with_higher_order():
    x = np.linspace(-2, 2, 41).reshape(-1, 1)
    for y in (np.full(41, 4.0), 2*x[:, 0] + 3):
        model = fit_pce(x, y, ['normal'], order=3)
        np.testing.assert_allclose(model.predict(x), y, rtol=1e-12, atol=1e-12)


def test_fit_order_override_matches_prediction_order():
    x = np.linspace(-1, 1, 21).reshape(-1, 1)
    model = PCEModel(1, max_order=4)
    model.fit_regression(x, 1 + x[:, 0], ['uniform'], order=1)
    np.testing.assert_allclose(model.predict(x), 1 + x[:, 0], rtol=1e-12, atol=1e-12)


def test_empirical_statistics_are_not_changed_to_intercept():
    x = np.linspace(-1, 1, 21).reshape(-1, 1)
    y = 1 + x[:, 0]**2
    model = fit_pce(x, y, ['uniform'], order=2)
    assert model.get_statistics()['mean'] == pytest.approx(np.mean(y))
    assert model.get_statistics()['variance'] == pytest.approx(np.var(y))


def test_integer_prediction_inputs_do_not_truncate_standardization():
    x = np.linspace(-2, 4, 31).reshape(-1, 1)
    model = fit_pce(x, 2*x[:, 0] + 3, ['uniform'], order=2)
    holdout = np.array([[0], [1], [2]], dtype=int)
    np.testing.assert_allclose(model.predict(holdout), 2*holdout[:, 0] + 3, atol=1e-12)
