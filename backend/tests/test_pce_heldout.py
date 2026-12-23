import numpy as np
import pytest
from modules.uq.distributions import UniformRV
from modules.uq.engine import UQEngine


@pytest.mark.parametrize('n_folds', [3, 5])
def test_heldout_error_matches_independent_monomial_fit(n_folds):
    engine = UQEngine()
    rvs = [UniformRV('x', -1, 1)]
    func = lambda x: np.sin(8 * x[0])
    n_samples = 17
    result = engine.pce_cross_validation_error(func, rvs, max_order=4,
                                              n_samples=n_samples, seed=42, n_folds=n_folds)
    x = engine.sample(rvs, n_samples, method='lhs', seed=42)[:, 0]
    y = np.sin(8 * x)
    folds = np.array_split(np.random.default_rng(0).permutation(n_samples), n_folds)
    expected = []
    for order in result['orders']:
        prediction = np.empty_like(y)
        for held_out in folds:
            train = np.setdiff1d(np.arange(n_samples), held_out)
            coefficients = np.polynomial.polynomial.polyfit(x[train], y[train], order)
            prediction[held_out] = np.polynomial.polynomial.polyval(x[held_out], coefficients)
        expected.append(np.mean((prediction - y)**2))
    np.testing.assert_allclose(result['errors'], expected, rtol=1e-10, atol=1e-12)


@pytest.mark.parametrize('n_folds', [1, 18, True, 2.5])
def test_invalid_fold_count(n_folds):
    with pytest.raises(ValueError):
        UQEngine().pce_cross_validation_error(lambda x: x[0], [UniformRV('x', -1, 1)],
                                              n_samples=17, max_order=1, n_folds=n_folds)


def test_reject_underdetermined_fold():
    with pytest.raises(ValueError, match='Insufficient training samples'):
        UQEngine().pce_cross_validation_error(lambda x: x[0], [UniformRV('x', -1, 1)],
                                              n_samples=6, max_order=4, n_folds=3)
