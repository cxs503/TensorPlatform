import numpy as np
import pytest

from modules.uq.pce import adaptive_pce_order, fit_pce


def test_adaptive_model_refits_all_samples():
    x = np.linspace(-1, 1, 17).reshape(-1, 1)
    y = 2 + x[:, 0] + 3*x[:, 0]**2
    model, order = adaptive_pce_order(x, y, ['uniform'], max_order=2, n_folds=4)
    assert order == 2
    assert model.n_samples == len(y)
    np.testing.assert_allclose(model.predict(x), y, atol=1e-12)


def test_adaptive_order_agrees_with_independent_held_out_error():
    x = np.linspace(-1, 1, 23).reshape(-1, 1)
    y = np.sin(5*x[:, 0]) + 0.1*np.cos(23*x[:, 0])
    folds = np.array_split(np.random.default_rng(0).permutation(len(y)), 4)
    errors = []
    for order in range(1, 5):
        predictions = np.empty_like(y)
        for held_out in folds:
            train = np.setdiff1d(np.arange(len(y)), held_out)
            model = fit_pce(x[train], y[train], ['uniform'], order=order)
            predictions[held_out] = model.predict(x[held_out])
        errors.append(np.mean((predictions-y)**2))
    model, selected = adaptive_pce_order(x, y, ['uniform'], max_order=4, n_folds=4)
    assert selected == 1 + np.argmin(errors)
    full = fit_pce(x, y, ['uniform'], order=selected)
    np.testing.assert_allclose(model.predict(x), full.predict(x), atol=1e-12)


@pytest.mark.parametrize('n_folds', [1, 9, True, 2.5])
def test_invalid_fold_count_rejected(n_folds):
    x = np.arange(8.0).reshape(-1, 1)
    with pytest.raises(ValueError):
        adaptive_pce_order(x, x[:, 0], ['uniform'], max_order=2, n_folds=n_folds)


def test_no_order_with_enough_training_rows_is_rejected():
    x = np.arange(8.0).reshape(4, 2)
    with pytest.raises(ValueError):
        adaptive_pce_order(x, x[:, 0], ['uniform', 'uniform'], max_order=3, n_folds=2)
