"""Synthetic fixtures for the shared gradient-verification package.

Zero domain semantics by construction: every fixture is a scalar-valued
function of a 1-D parameter vector built from generic linear algebra
(quadratic forms, linear solves, saturated responses, chain operators).
Names are synthetic; no domain vocabulary appears here.

Each builder returns ``(f, x0, meta)`` where ``f(x) -> scalar`` is
differentiable through torch autograd and ``x0`` is the base point.
"""

from __future__ import annotations

from typing import Callable, Dict, Tuple

import torch

__all__ = [
    "quadratic_form",
    "linear_solve",
    "saturated_response",
    "chain_operator",
    "BUILDER_REGISTRY",
]


def _spd(n: int, seed: int) -> torch.Tensor:
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(n, n, generator=g, dtype=torch.float64)
    return a @ a.T + n * torch.eye(n, dtype=torch.float64)


def quadratic_form(n: int = 8, seed: int = 7) -> Tuple[Callable, torch.Tensor, Dict]:
    """J(x) = 0.5 x^T A x + b^T x with A SPD.  dJ/dx = A x + b (exact)."""
    a = _spd(n, seed)
    g = torch.Generator().manual_seed(seed + 1)
    b = torch.randn(n, generator=g, dtype=torch.float64)

    def f(x: torch.Tensor) -> torch.Tensor:
        x = x.reshape(-1)
        return 0.5 * x @ a @ x + b @ x

    x0 = torch.randn(n, generator=torch.Generator().manual_seed(seed + 2),
                     dtype=torch.float64)
    return f, x0, {"n": n, "seed": seed, "kind": "quadratic_form"}


def linear_solve(n: int = 6, seed: int = 11) -> Tuple[Callable, torch.Tensor, Dict]:
    """J(x) = c^T A^{-1} x.  dJ/dx = A^{-T} c (exact, well-posed)."""
    a = _spd(n, seed)
    g = torch.Generator().manual_seed(seed + 1)
    c = torch.randn(n, generator=g, dtype=torch.float64)

    def f(x: torch.Tensor) -> torch.Tensor:
        x = x.reshape(-1)
        y = torch.linalg.solve(a, x)
        return c @ y

    x0 = torch.randn(n, generator=torch.Generator().manual_seed(seed + 2),
                     dtype=torch.float64)
    return f, x0, {"n": n, "seed": seed, "kind": "linear_solve"}


def saturated_response(n: int = 8, seed: int = 13,
                       frac_saturated: float = 0.5
                       ) -> Tuple[Callable, torch.Tensor, Dict]:
    """J(x) = sum_i clamp(x_i, lo, hi).

    Hard clamp: in the saturated region the gradient is *exactly* zero by
    construction (trap 3 fixture: a physically correct zero gradient).
    The base point is chosen so a fraction of the components saturates.
    """
    g = torch.Generator().manual_seed(seed)
    lo = torch.full((n,), -1.0, dtype=torch.float64)
    hi = torch.full((n,), 1.0, dtype=torch.float64)
    x0 = torch.randn(n, generator=g, dtype=torch.float64) * 2.0
    # push a fraction of the components past the upper cap
    k = max(1, int(n * frac_saturated))
    x0[:k] = x0[:k].abs() + 1.5

    def f(x: torch.Tensor) -> torch.Tensor:
        x = x.reshape(-1)
        return torch.clamp(x, lo, hi).sum()

    return f, x0, {"n": n, "seed": seed, "kind": "saturated_response",
                   "saturated_indices": list(range(k))}


def chain_operator(n: int = 12, k: float = 1.0,
                   fixed_ends: bool = True,
                   eps: float = 1e-12
                   ) -> Tuple[Callable, torch.Tensor, Dict]:
    """Tridiagonal chain operator (synthetic stand-in for a constrained
    state map).

    fixed_ends=True  -> both ends anchored: well-posed, moderate cond.
    fixed_ends=False -> free-free chain: a rigid-body null mode makes the
    operator singular; a tiny regularization eps keeps it invertible and
    exposes the mechanism through its condition number (trap 1 fixture).

    Returns (f, x0, meta) with J(x) = 0.5 x^T K x + p^T x, K the chain
    operator, p a fixed load vector.
    """
    kt = _chain_k(n, k, fixed_ends, eps)
    g = torch.Generator().manual_seed(17)
    p = torch.randn(n, generator=g, dtype=torch.float64)

    def f(x: torch.Tensor) -> torch.Tensor:
        x = x.reshape(-1)
        return 0.5 * x @ kt @ x + p @ x

    x0 = torch.randn(n, generator=torch.Generator().manual_seed(19),
                     dtype=torch.float64)
    return f, x0, {"n": n, "k": k, "fixed_ends": fixed_ends, "eps": eps,
                   "kind": "chain_operator", "operator": kt}




def _chain_k(n: int = 12, k: float = 1.0,
             fixed_ends: bool = True,
             eps: float = 1e-12) -> torch.Tensor:
    """The tridiagonal chain operator matrix (for trap 1 diagnostics).

    fixed_ends=True:  every node anchored (diagonal 2k) -> well-posed.
    fixed_ends=False: end nodes carry a single link (diagonal k), the
    interior carries two (2k) -> rigid-body null mode, singular; the tiny
    eps*I regularization exposes the mechanism via the condition number.
    """
    kt = torch.zeros(n, n, dtype=torch.float64)
    for i in range(n):
        kt[i, i] = (1.0 if (not fixed_ends and i in (0, n - 1)) else 2.0) * k
        if i > 0:
            kt[i, i - 1] = -k
            kt[i - 1, i] = -k
    if not fixed_ends:
        kt = kt + eps * torch.eye(n, dtype=torch.float64)
    return kt




def nonlinear_response(n: int = 8, seed: int = 23) -> Tuple[Callable, torch.Tensor, Dict]:
    """J(x) = sum_i sin(x_i) + 0.5 sum_i x_i^2.

    Smooth, non-polynomial: central FD carries a genuine O(h^2)
    truncation error on top of the rounding floor, so the step table
    shows the classic V-shape (trap 4 fixture).
    """
    g = torch.Generator().manual_seed(seed)
    x0 = torch.randn(n, generator=g, dtype=torch.float64)

    def f(x: torch.Tensor) -> torch.Tensor:
        x = x.reshape(-1)
        return torch.sin(x).sum() + 0.5 * (x * x).sum()

    return f, x0, {"n": n, "seed": seed, "kind": "nonlinear_response"}


def _saturated_mask(n: int = 8, seed: int = 13,
                    frac_saturated: float = 0.5) -> torch.Tensor:
    """Boolean mask of the saturated components (for trap 3)."""
    k = max(1, int(n * frac_saturated))
    mask = torch.zeros(n, dtype=torch.bool)
    mask[:k] = True
    return mask


BUILDER_REGISTRY: Dict[str, Callable] = {
    "quadratic_form": quadratic_form,
    "linear_solve": linear_solve,
    "nonlinear_response": nonlinear_response,
    "saturated_response": saturated_response,
    "chain_operator": chain_operator,
}
