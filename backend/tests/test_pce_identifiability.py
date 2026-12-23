"""Rank and sample-count gates for an identifiable polynomial surrogate."""
import numpy as np
import pytest

from modules.uq.pce import PCEModel, fit_pce


def test_underdetermined_basis_rejected():
    x = np.array([[0., 0.], [1., 0.], [0., 1.], [1., 1.]])
    with pytest.raises(ValueError, match="Insufficient samples"):
        fit_pce(x, x[:, 0] + x[:, 1], ['uniform', 'uniform'], order=2)


def test_collinear_dimensions_rejected_even_with_many_rows():
    t = np.linspace(-1., 1., 40)
    x = np.column_stack([t, 2*t + 1])
    with pytest.raises(ValueError, match="Rank-deficient"):
        fit_pce(x, t**2, ['uniform', 'uniform'], order=2)


def test_repeated_rows_rejected_even_when_sample_count_is_sufficient():
    x = np.tile(np.array([[0.], [1.]]), (20, 1))
    with pytest.raises(ValueError, match="Rank-deficient"):
        fit_pce(x, x[:, 0]**2, ['uniform'], order=2)


def test_failed_refit_cannot_publish_stale_coefficients():
    x = np.linspace(-1., 1., 20).reshape(-1, 1)
    model = PCEModel(1, 2).fit_regression(x, x[:, 0]**2, ['uniform'])
    with pytest.raises(ValueError, match="Rank-deficient"):
        model.fit_regression(np.ones_like(x), np.ones(len(x)), ['uniform'])
    with pytest.raises(ValueError, match="not fitted"):
        model.predict(x)
    with pytest.raises(ValueError, match="not fitted"):
        model.get_statistics()


def test_identifiable_polynomial_recovers_unseen_points():
    rng = np.random.default_rng(126)
    x = rng.uniform(-2., 3., (40, 2))
    held_out = rng.uniform(-2., 3., (20, 2))

    def f(z):
        a, b = z.T
        return 2 + a - b + a*b + b*b

    model = fit_pce(x, f(x), ['uniform', 'uniform'], order=2)
    np.testing.assert_allclose(model.predict(held_out), f(held_out), rtol=1e-11, atol=1e-11)


def test_constant_basis_remains_identifiable_on_repeated_rows():
    x = np.ones((4, 1))
    model = fit_pce(x, np.full(4, 3.), ['uniform'], order=0)
    np.testing.assert_allclose(model.predict(x), 3., atol=1e-12)
