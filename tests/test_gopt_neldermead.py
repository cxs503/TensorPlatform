"""G-OPT Nelder-Mead kernel tests: every assertion is anchored on a known optimum.

Run: ``pytest tests/test_gopt_neldermead.py -q``
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from optimizer.gopt import benchmarks as B  # noqa: E402
from optimizer.gopt.neldermead import (  # noqa: E402
    NelderMeadOptimizer,
    NelderMeadResult,
    minimize_neldermead,
    _builtin_objective,
)


# ---------------------------------------------------------------------------
# Unconstrained problems with known optima
# ---------------------------------------------------------------------------

def test_sphere2_converges_to_origin():
    """Sphere(2): global minimum at x=0, f=0."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=1000,
    )
    assert res.converged, f"not converged: {res.termination}"
    assert res.fun <= 1e-8, f"f={res.fun:.3e} not at optimum 0"
    assert np.max(np.abs(res.x - np.zeros(2))) <= 1e-4


def test_sphere10_converges_to_origin():
    """Sphere(10): global minimum at x=0, f=0."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=10,
        bounds=np.tile([-5.0, 5.0], (10, 1)),
        seed=1,
        max_evals=3000,
    )
    assert res.converged, f"not converged: {res.termination}"
    assert res.fun <= 1e-6, f"f={res.fun:.3e} not at optimum 0"
    assert np.max(np.abs(res.x - np.zeros(10))) <= 1e-3


def test_rosenbrock2_converges():
    """Rosenbrock(2): global minimum at x=(1,1), f=0."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(100.0 * (x[1:] - x[:-1] ** 2) ** 2 + (1 - x[:-1]) ** 2)),
        dim=2,
        bounds=np.array([[-2.0, 2.0], [-2.0, 2.0]]),
        x0=[-1.0, 2.0],
        seed=2,
        max_evals=5000,
    )
    assert res.converged, f"not converged: {res.termination}"
    assert res.fun <= 1e-4, f"f={res.fun:.3e} not at optimum 0"
    assert np.max(np.abs(res.x - np.ones(2))) <= 1e-2


def test_rastrigin5_reaches_global_minimum():
    """Rastrigin(5): global minimum at x=0, f=0 (multimodal)."""
    res = minimize_neldermead(
        fun=lambda x: float(10 * 5 + np.sum(x ** 2 - 10 * np.cos(2 * np.pi * x))),
        dim=5,
        bounds=np.tile([-4.0, 4.0], (5, 1)),
        seed=3,
        max_evals=8000,
    )
    assert res.converged, f"not converged: {res.termination}"
    assert res.fun <= 1e-3, f"f={res.fun:.3e} not at optimum 0"


def test_ackley2_converges():
    """Ackley(2): global minimum at x=0, f=0."""
    res = minimize_neldermead(
        fun=lambda x: float(
            -20 * np.exp(-0.2 * np.sqrt(np.sum(x ** 2) / 2))
            - np.exp(np.sum(np.cos(2 * np.pi * x)) / 2) + 20 + np.e
        ),
        dim=2,
        bounds=np.array([[-32.0, 32.0], [-32.0, 32.0]]),
        seed=4,
        max_evals=3000,
    )
    assert res.converged, f"not converged: {res.termination}"
    assert res.fun <= 1e-3, f"f={res.fun:.3e} not at optimum 0"


# ---------------------------------------------------------------------------
# Box constraints
# ---------------------------------------------------------------------------

def test_box_constraint_respected():
    """Optimum outside box should be clipped to boundary."""
    # min (x-3)^2 s.t. x in [-1, 1] -> optimum at x=1, f=4
    res = minimize_neldermead(
        fun=lambda x: float((x[0] - 3.0) ** 2),
        dim=1,
        bounds=np.array([[-1.0, 1.0]]),
        seed=5,
        max_evals=500,
    )
    assert res.x[0] == pytest.approx(1.0, abs=1e-2)
    assert res.fun == pytest.approx(4.0, abs=1e-2)


def test_box_constraint_2d():
    """min (x1-2)^2 + (x2-1)^2 s.t. x in [-1,1]^2 -> x*=(1,1), f*=1."""
    res = minimize_neldermead(
        fun=lambda x: float((x[0] - 2.0) ** 2 + (x[1] - 1.0) ** 2),
        dim=2,
        bounds=np.array([[-1.0, 1.0], [-1.0, 1.0]]),
        seed=6,
        max_evals=1000,
    )
    assert np.allclose(res.x, 1.0, atol=1e-2)
    assert res.fun == pytest.approx(1.0, abs=1e-2)


def test_sampling_never_leaves_the_box():
    """Every evaluated candidate must satisfy the box."""
    seen = []

    def objective(x):
        seen.append(np.array(x, float))
        return float(np.sum((x - 3.0) ** 2))

    bounds = np.array([[-1.0, 1.0], [-1.0, 1.0]])
    minimize_neldermead(objective, dim=2, bounds=bounds, seed=11, max_evals=400)
    arr = np.array(seen)
    assert np.all(arr >= bounds[:, 0] - 0.0) and np.all(arr <= bounds[:, 1] + 0.0)


# ---------------------------------------------------------------------------
# Termination criteria
# ---------------------------------------------------------------------------

def test_max_evals_stops():
    """Optimizer must stop at max_evals."""
    eval_count = 0

    def counting_objective(x):
        nonlocal eval_count
        eval_count += 1
        return float(np.sum(x ** 2))

    res = minimize_neldermead(
        fun=counting_objective,
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=100,
    )
    assert res.n_eval <= 100


def test_fun_tol_stops():
    """Optimizer stops when function range is below tol."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=10000,
        fun_tol=1e-12,
    )
    assert res.converged
    assert res.termination in ("TolX+TolFun", "TolFun", "TolX")


def test_x_tol_stops():
    """Optimizer stops when simplex diameter is below tol."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=10000,
        x_tol=1e-10,
    )
    assert res.converged


# ---------------------------------------------------------------------------
# Result structure
# ---------------------------------------------------------------------------

def test_result_to_dict():
    """Result.to_dict() must return a serialisable dict."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        seed=0,
        max_evals=200,
    )
    d = res.to_dict()
    assert "x" in d
    assert "fun" in d
    assert "n_eval" in d
    assert "n_iter" in d
    assert "converged" in d
    assert "termination" in d
    assert "history" in d
    assert "diagnostics" in d
    assert isinstance(d["x"], list)
    assert isinstance(d["fun"], float)


def test_history_records_iterations():
    """History must contain at least one entry."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        seed=0,
        max_evals=200,
    )
    assert len(res.history) > 0
    assert "iter" in res.history[0]
    assert "f_best" in res.history[0]
    assert "diameter" in res.history[0]


def test_diagnostics_contains_parameters():
    """Diagnostics must contain optimizer parameters."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        seed=0,
        max_evals=200,
    )
    diag = res.diagnostics
    assert "alpha" in diag
    assert "gamma" in diag
    assert "rho" in diag
    assert "sigma" in diag


# ---------------------------------------------------------------------------
# Class interface
# ---------------------------------------------------------------------------

def test_neldermead_optimizer_class():
    """Test the NelderMeadOptimizer class directly."""
    opt = NelderMeadOptimizer(
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=1000,
    )
    res = opt.optimize(lambda x: float(np.sum(x ** 2)))
    assert res.converged
    assert res.fun <= 1e-8


def test_invalid_bounds_rejected():
    """Invalid bounds (lo >= hi) must raise ValueError."""
    with pytest.raises(ValueError):
        NelderMeadOptimizer(dim=2, bounds=np.array([[1.0, 0.0], [0.0, 1.0]]))


def test_custom_parameters():
    """Custom alpha, gamma, rho, sigma must be respected."""
    res = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        bounds=np.array([[-5.0, 5.0], [-5.0, 5.0]]),
        seed=0,
        max_evals=500,
        alpha=0.5,
        gamma=2.0,
        rho=0.5,
        sigma=0.5,
    )
    assert res.converged
    assert res.diagnostics["alpha"] == 0.5


# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------

def test_bitwise_reproducibility():
    """Same seed must produce identical results."""
    r1 = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        seed=42,
        max_evals=200,
    )
    r2 = minimize_neldermead(
        fun=lambda x: float(np.sum(x ** 2)),
        dim=2,
        seed=42,
        max_evals=200,
    )
    assert r1.fun == r2.fun
    assert np.array_equal(r1.x, r2.x)
    assert r1.history == r2.history


# ---------------------------------------------------------------------------
# Builtin function integration
# ---------------------------------------------------------------------------

def test_builtin_sphere():
    """Test builtin sphere function."""
    fun = _builtin_objective("sphere", 3)
    res = minimize_neldermead(fun, dim=3, seed=0, max_evals=500)
    assert res.fun <= 1e-8


def test_builtin_rosenbrock():
    """Test builtin rosenbrock function."""
    fun = _builtin_objective("rosenbrock", 2)
    res = minimize_neldermead(fun, dim=2, x0=[-1.0, 2.0], seed=2, max_evals=5000)
    assert res.fun <= 1e-3


def test_builtin_rastrigin():
    """Test builtin rastrigin function."""
    fun = _builtin_objective("rastrigin", 5)
    res = minimize_neldermead(fun, dim=5, seed=3, max_evals=8000)
    assert res.fun <= 1e-3


def test_builtin_ackley():
    """Test builtin ackley function."""
    fun = _builtin_objective("ackley", 2)
    res = minimize_neldermead(fun, dim=2, seed=4, max_evals=3000)
    assert res.fun <= 1e-3


def test_builtin_cigar():
    """Test builtin cigar function."""
    fun = _builtin_objective("cigar", 5)
    res = minimize_neldermead(fun, dim=5, seed=0, max_evals=3000)
    assert res.fun <= 1e-4


def test_builtin_tablet():
    """Test builtin tablet function."""
    fun = _builtin_objective("tablet", 5)
    res = minimize_neldermead(fun, dim=5, seed=0, max_evals=3000)
    assert res.fun <= 1e-4


def test_unknown_builtin_raises():
    """Unknown builtin function name must raise ValueError."""
    with pytest.raises(ValueError, match="Unknown builtin function"):
        _builtin_objective("bogus", 2)
