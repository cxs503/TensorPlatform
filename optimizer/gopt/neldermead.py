"""G-OPT Nelder-Mead: simplex-based derivative-free optimization.

A direct-search method that requires only function evaluations — no gradients.
Well-suited for ship-design problems where the objective is a black-box
simulation (resistance, seakeeping, etc.) and derivatives are unavailable or
expensive.

What this module provides
-------------------------
* ``NelderMeadOptimizer`` — bounded Nelder-Mead with reflection, expansion,
  contraction, and shrink steps; box constraints enforced by clipping.
* ``NelderMeadResult`` — result dataclass with converged flag, termination
  reason, iteration history, and diagnostics.
* ``minimize_neldermead`` — convenience function wrapping the class.

Termination criteria
--------------------
* ``max_evals`` — hard budget on function evaluations.
* ``x_tol`` — simplex diameter (max edge length) below tolerance.
* ``fun_tol`` — range of function values at simplex vertices below tolerance.

Reference
---------
Nelder, J. A. & Mead, R. (1965) "A simplex method for function minimization",
Computer Journal 7(4):308–313.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

__all__ = [
    "NelderMeadResult",
    "NelderMeadOptimizer",
    "minimize_neldermead",
    "_builtin_objective",
]


@dataclass
class NelderMeadResult:
    """Result of a Nelder-Mead optimisation run."""
    x: np.ndarray
    fun: float
    n_eval: int
    n_iter: int
    converged: bool
    termination: str
    history: List[Dict[str, float]] = field(default_factory=list)
    diagnostics: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "x": np.asarray(self.x, float).tolist(),
            "fun": float(self.fun),
            "n_eval": int(self.n_eval),
            "n_iter": int(self.n_iter),
            "converged": bool(self.converged),
            "termination": self.termination,
            "history": self.history,
            "diagnostics": self.diagnostics,
        }


class NelderMeadOptimizer:
    """Bounded Nelder-Mead simplex optimizer.

    Parameters
    ----------
    dim : int
        Dimension of the design space.
    bounds : array-like, shape (dim, 2), optional
        Lower and upper bounds for each variable.  ``None`` means unbounded.
    x0 : array-like, shape (dim,), optional
        Initial guess.  If ``None`` the simplex is built around the box centre.
    alpha : float, default 1.0
        Reflection coefficient.
    gamma : float, default 2.0
        Expansion coefficient.
    rho : float, default 0.5
        Contraction coefficient.
    sigma : float, default 0.5
        Shrink coefficient.
    max_evals : int, default 2000
        Maximum number of function evaluations.
    x_tol : float, default 1e-8
        Simplex diameter tolerance.
    fun_tol : float, default 1e-10
        Function-value range tolerance.
    seed : int, default 0
        Random seed for initial simplex perturbation.
    verbose : bool, default False
        Print progress to stdout.
    """

    def __init__(
        self,
        dim: int,
        bounds: Optional[np.ndarray] = None,
        x0: Optional[Sequence[float]] = None,
        alpha: float = 1.0,
        gamma: float = 2.0,
        rho: float = 0.5,
        sigma: float = 0.5,
        max_evals: int = 2000,
        x_tol: float = 1e-8,
        fun_tol: float = 1e-10,
        seed: int = 0,
        verbose: bool = False,
    ) -> None:
        self.n = int(dim)
        self.bounds = None if bounds is None else np.asarray(bounds, float).reshape(self.n, 2)
        if self.bounds is not None and np.any(self.bounds[:, 0] >= self.bounds[:, 1]):
            raise ValueError("bounds must satisfy lower < upper in every coordinate")
        self.x0 = None if x0 is None else np.asarray(x0, float).reshape(self.n)
        self.alpha = float(alpha)
        self.gamma = float(gamma)
        self.rho = float(rho)
        self.sigma = float(sigma)
        self.max_evals = int(max_evals)
        self.x_tol = float(x_tol)
        self.fun_tol = float(fun_tol)
        self.seed = int(seed)
        self.verbose = verbose

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _clip(self, x: np.ndarray) -> np.ndarray:
        """Clip x to bounds if bounds are set."""
        if self.bounds is not None:
            return np.clip(x, self.bounds[:, 0], self.bounds[:, 1])
        return x

    def _fun(self, x: np.ndarray) -> float:
        """Evaluate objective, clipping to bounds if needed."""
        return float(self._objective(self._clip(x)))

    def _build_initial_simplex(self) -> tuple:
        """Build an initial simplex of size (n+1, n)."""
        if self.x0 is not None:
            x0 = self._clip(self.x0.copy())
        elif self.bounds is not None:
            x0 = 0.5 * (self.bounds[:, 0] + self.bounds[:, 1])
        else:
            x0 = np.zeros(self.n)

        simplex = np.zeros((self.n + 1, self.n))
        simplex[0] = x0

        rng = np.random.default_rng(self.seed)
        for i in range(self.n):
            step = 0.05 * max(1.0, abs(x0[i]))
            if self.bounds is not None:
                lo, hi = self.bounds[i]
                step = min(step, 0.25 * (hi - lo))
            simplex[i + 1] = x0.copy()
            simplex[i + 1, i] += step

        # Evaluate
        fvals = np.array([self._fun(s) for s in simplex])
        return simplex, fvals

    def _simplex_diameter(self, simplex: np.ndarray) -> float:
        """Max edge length of the simplex."""
        diffs = simplex[0] - simplex[1:]
        return float(np.max(np.linalg.norm(diffs, axis=1)))

    # ------------------------------------------------------------------
    # Main optimisation loop
    # ------------------------------------------------------------------
    def optimize(self, objective: Callable[[np.ndarray], float]) -> NelderMeadResult:
        """Run Nelder-Mead optimisation.

        Parameters
        ----------
        objective : callable
            Scalar objective function ``f(x) -> float``.

        Returns
        -------
        NelderMeadResult
        """
        self._objective = objective
        n = self.n

        simplex, fvals = self._build_initial_simplex()
        n_eval = self.n + 1
        n_iter = 0
        history: List[Dict[str, float]] = []
        termination = "MaxEvals"
        converged = False

        while n_eval < self.max_evals:
            n_iter += 1
            diameter = self._simplex_diameter(simplex)
            f_range = float(np.max(fvals) - np.min(fvals))

            # Record history
            history.append({
                "iter": n_iter,
                "f_best": float(np.min(fvals)),
                "f_worst": float(np.max(fvals)),
                "f_range": f_range,
                "diameter": diameter,
                "n_eval": n_eval,
            })

            # Check termination
            if diameter < self.x_tol and f_range < self.fun_tol:
                termination = "TolX+TolFun"
                converged = True
                break

            # Sort by function value
            idx = np.argsort(fvals)
            simplex = simplex[idx]
            fvals = fvals[idx]

            # Centroid of all but worst
            x_center = simplex[:-1].mean(axis=0)
            x_worst = simplex[-1]

            # Reflection
            x_reflected = self._clip(x_center + self.alpha * (x_center - x_worst))
            f_reflected = self._fun(x_reflected)
            n_eval += 1

            if fvals[0] <= f_reflected < fvals[-2]:
                simplex[-1] = x_reflected
                fvals[-1] = f_reflected
                continue

            # Expansion
            if f_reflected < fvals[0]:
                x_expanded = self._clip(x_center + self.gamma * (x_reflected - x_center))
                f_expanded = self._fun(x_expanded)
                n_eval += 1
                if f_expanded < f_reflected:
                    simplex[-1] = x_expanded
                    fvals[-1] = f_expanded
                else:
                    simplex[-1] = x_reflected
                    fvals[-1] = f_reflected
                continue

            # Contraction
            if f_reflected < fvals[-1]:
                # Outside contraction
                x_contracted = self._clip(x_center + self.rho * (x_reflected - x_center))
            else:
                # Inside contraction
                x_contracted = self._clip(x_center + self.rho * (x_worst - x_center))
            f_contracted = self._fun(x_contracted)
            n_eval += 1

            if f_contracted < min(f_reflected, fvals[-1]):
                simplex[-1] = x_contracted
                fvals[-1] = f_contracted
                continue

            # Shrink all vertices toward the best
            x_best = simplex[0]
            for i in range(1, self.n + 1):
                simplex[i] = self._clip(x_best + self.sigma * (simplex[i] - x_best))
                fvals[i] = self._fun(simplex[i])
                n_eval += 1

            if self.verbose:
                print(f"  iter {n_iter:5d}  f_best={np.min(fvals):.6e}  "
                      f"diam={diameter:.2e}  evals={n_eval}")

        # Final sort
        idx = np.argsort(fvals)
        simplex = simplex[idx]
        fvals = fvals[idx]

        best_x = self._clip(simplex[0])
        best_f = float(fvals[0])

        if not converged:
            if diameter < self.x_tol:
                termination = "TolX"
                converged = True
            elif f_range < self.fun_tol:
                termination = "TolFun"
                converged = True
            else:
                termination = "MaxEvals"

        return NelderMeadResult(
            x=best_x,
            fun=best_f,
            n_eval=n_eval,
            n_iter=n_iter,
            converged=converged,
            termination=termination,
            history=history,
            diagnostics={
                "final_diameter": float(self._simplex_diameter(simplex)),
                "final_f_range": float(np.max(fvals) - np.min(fvals)),
                "alpha": self.alpha,
                "gamma": self.gamma,
                "rho": self.rho,
                "sigma": self.sigma,
            },
        )


def minimize_neldermead(
    fun: Callable[[np.ndarray], float],
    x0: Optional[Sequence[float]] = None,
    bounds: Optional[np.ndarray] = None,
    dim: Optional[int] = None,
    max_evals: int = 2000,
    x_tol: float = 1e-8,
    fun_tol: float = 1e-10,
    seed: int = 0,
    verbose: bool = False,
    alpha: float = 1.0,
    gamma: float = 2.0,
    rho: float = 0.5,
    sigma: float = 0.5,
) -> NelderMeadResult:
    """Convenience wrapper for Nelder-Mead optimisation.

    Parameters
    ----------
    fun : callable
        Scalar objective function.
    x0 : array-like, optional
        Initial guess.
    bounds : array-like, optional
        ``(dim, 2)`` array of ``(lower, upper)`` pairs.
    dim : int, optional
        Dimension (inferred from ``x0`` or ``bounds`` if omitted).
    max_evals : int, default 2000
    x_tol, fun_tol : float
        Convergence tolerances.
    seed : int, default 0
    verbose : bool, default False
    alpha, gamma, rho, sigma : float
        Nelder-Mead step parameters.

    Returns
    -------
    NelderMeadResult
    """
    if dim is None:
        if x0 is not None:
            dim = len(x0)
        elif bounds is not None:
            dim = len(bounds)
        else:
            raise ValueError("must specify dim or x0")

    optimizer = NelderMeadOptimizer(
        dim=dim,
        x0=x0,
        bounds=bounds,
        alpha=alpha,
        gamma=gamma,
        rho=rho,
        sigma=sigma,
        max_evals=max_evals,
        x_tol=x_tol,
        fun_tol=fun_tol,
        seed=seed,
        verbose=verbose,
    )
    return optimizer.optimize(fun)


def _builtin_objective(name: str, dim: int):
    """Return a built-in test function.

    Parameters
    ----------
    name : str
        Function name: 'sphere', 'rosenbrock', 'rastrigin', 'ackley', 'cigar', 'tablet'.
    dim : int
        Dimension of the function.

    Returns
    -------
    callable
        Objective function ``f(x) -> float``.
    """
    if name == "sphere":
        def fun(x):
            return float(np.sum(x ** 2))
        return fun

    elif name == "rosenbrock":
        def fun(x):
            return float(np.sum(100.0 * (x[1:] - x[:-1] ** 2) ** 2 + (1 - x[:-1]) ** 2))
        return fun

    elif name == "rastrigin":
        def fun(x):
            return float(10 * dim + np.sum(x ** 2 - 10 * np.cos(2 * np.pi * x)))
        return fun

    elif name == "ackley":
        def fun(x):
            n = len(x)
            sum_sq = np.sum(x ** 2)
            sum_cos = np.sum(np.cos(2 * np.pi * x))
            return float(-20 * np.exp(-0.2 * np.sqrt(sum_sq / n)) - np.exp(sum_cos / n) + 20 + np.e)
        return fun

    elif name == "cigar":
        def fun(x):
            return float(x[0] ** 2 + 1e5 * np.sum(x[1:] ** 2))
        return fun

    elif name == "tablet":
        def fun(x):
            return float(1e5 * x[0] ** 2 + np.sum(x[1:] ** 2))
        return fun

    else:
        raise ValueError(f"Unknown builtin function: {name!r}")
