import numpy as np
import pytest

from services.numpy_compat import trapezoid


@pytest.mark.parametrize("x, expected", [([0., 1., 3.], 12.), ([3., 1., 0.], -12.)])
def test_linear_integral_nonuniform_and_orientation(x, expected):
    x = np.asarray(x)
    assert trapezoid(2*x + 1, x) == pytest.approx(expected)


def test_uniform_spacing():
    assert trapezoid([1., 2., 3.], dx=2.) == pytest.approx(8.)


def test_multiaxis_integral():
    x = np.array([0., 1., 3.])
    y = np.stack([x, 2*x + 1])
    np.testing.assert_allclose(trapezoid(y, x, axis=1), [4.5, 12.])
    np.testing.assert_allclose(trapezoid(y.T, x, axis=0), [4.5, 12.])


def test_nested_integral():
    x = np.array([0., 1., 3.])
    y = np.array([0., 2., 4.])
    f = 2*x[:, None] + y[None, :]
    assert trapezoid(trapezoid(f, y, axis=1), x) == pytest.approx(60.)
