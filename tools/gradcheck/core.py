"""Shared gradient-verification core (autodiff wave-3, S1).

Zero domain semantics: this module knows only about scalar-valued functions
of a 1-D parameter vector, central finite differences, and error metrics.
All fixtures are synthetic (see ``synthetic.py``); domain cases are injected
through case-spec JSON files (see ``cases.py``).

Acceptance convention (synthesis.md section 5):
    "relative error of the autograd gradient against central finite
    differences", fp64, threshold 1e-6 unless a case spec says otherwise.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Callable, List, Optional, Sequence

import torch

__all__ = [
    "GradcheckResult",
    "StepRow",
    "central_fd",
    "gradcheck",
    "step_convergence",
    "rel_err_robust",
    "rel_err_strict",
]

DEFAULT_THRESHOLD = 1e-6
DEFAULT_H = 1e-5
DEFAULT_H_LIST = (1e-3, 1e-4, 1e-5, 1e-6, 1e-7)
# components whose |ad| is below this fraction of max|ad| are "near-zero"
NEAR_ZERO_FRACTION = 1e-8


def _as_tensor(x) -> torch.Tensor:
    if isinstance(x, torch.Tensor):
        return x
    return torch.as_tensor(x, dtype=torch.float64)


def rel_err_robust(ad: torch.Tensor, fd: torch.Tensor) -> float:
    """PyTorch-style robust relative error: max_i |ad-fd| / max(1,|ad|,|fd|)."""
    num = (ad - fd).abs()
    den = torch.maximum(torch.tensor(1.0, dtype=ad.dtype), torch.maximum(ad.abs(), fd.abs()))
    return float((num / den).max().item())


def rel_err_strict(ad: torch.Tensor, fd: torch.Tensor) -> float:
    """Strict relative error over components with |ad| > 0 (ill-conditioned
    when the gradient is near zero -- trap 2). Returns inf if any |ad|==0."""
    mask = ad.abs() > 0
    if not bool(mask.any()):
        return float("inf")
    return float(((ad - fd).abs() / ad.abs())[mask].max().item())


def central_fd(
    f: Callable[[torch.Tensor], torch.Tensor],
    x: torch.Tensor,
    h: float,
) -> torch.Tensor:
    """Central finite-difference gradient of scalar f at x, step h.

    f must accept a tensor and return a scalar.
    """
    x = _as_tensor(x).detach().to(torch.float64)
    grad = torch.empty_like(x)
    with torch.no_grad():
        for i in range(x.numel()):
            xp = x.clone()
            xm = x.clone()
            idx = [0] * x.dim()
            idx[-1] = i
            xp[tuple(idx)] = xp[tuple(idx)] + h
            xm[tuple(idx)] = xm[tuple(idx)] - h
            grad[i] = (f(xp) - f(xm)) / (2.0 * h)
    return grad


@dataclass
class GradcheckResult:
    name: str
    n_params: int
    dtype: str
    h: float
    threshold: float
    rel_err: float          # robust (denominator max(1,|ad|,|fd|))
    abs_err: float          # max |ad - fd|
    rel_err_nonzero: float  # strict, over |ad| > 0 components (trap 2)
    abs_err_nonzero: float  # max |ad-fd| over |ad| > 0 components
    n_near_zero: int        # components with |ad| < NEAR_ZERO_FRACTION*max|ad|
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def gradcheck(
    f: Callable[[torch.Tensor], torch.Tensor],
    x: torch.Tensor,
    h: float = DEFAULT_H,
    threshold: float = DEFAULT_THRESHOLD,
    name: str = "case",
    ad_grad: Optional[torch.Tensor] = None,
) -> GradcheckResult:
    """Compare the autograd gradient of f at x against central FD.

    Pass criterion (predeclared): robust relative error < threshold.
    The strict (near-zero-sensitive) relative error and the absolute error
    are always reported as well (trap 2: near-zero gradients make the
    strict relative error ill-conditioned; the absolute error is the
    meaningful quantity there).
    """
    x = _as_tensor(x).to(torch.float64).requires_grad_(True)
    if ad_grad is None:
        y = f(x)
        if not y.requires_grad:
            raise ValueError("objective does not depend on the parameter tensor")
        ad_grad = torch.autograd.grad(y, x, create_graph=False)[0].detach()
    else:
        ad_grad = ad_grad.detach().to(torch.float64)
    fd_grad = central_fd(lambda t: f(t.detach()), x.detach(), h)

    rel = rel_err_robust(ad_grad, fd_grad)
    abs_err = float((ad_grad - fd_grad).abs().max().item())
    nz = ad_grad.abs() > 0
    if bool(nz.any()):
        rel_nz = float(((ad_grad - fd_grad).abs() / ad_grad.abs())[nz].max().item())
        abs_nz = float((ad_grad - fd_grad).abs()[nz].max().item())
    else:
        rel_nz = float("inf")
        abs_nz = abs_err
    scale = float(ad_grad.abs().max().item())
    n_near_zero = int((ad_grad.abs() < NEAR_ZERO_FRACTION * max(scale, 1e-300)).sum().item())

    return GradcheckResult(
        name=name,
        n_params=int(x.numel()),
        dtype=str(x.dtype).replace("torch.", ""),
        h=float(h),
        threshold=float(threshold),
        rel_err=rel,
        abs_err=abs_err,
        rel_err_nonzero=rel_nz,
        abs_err_nonzero=abs_nz,
        n_near_zero=n_near_zero,
        passed=bool(rel < threshold),
        detail="robust rel err < threshold" if rel < threshold else "robust rel err >= threshold",
    )


@dataclass
class StepRow:
    h: float
    rel_err: float
    abs_err: float
    order: Optional[float] = None  # local convergence order vs previous row

    def to_dict(self) -> dict:
        return asdict(self)


def step_convergence(
    f: Callable[[torch.Tensor], torch.Tensor],
    x: torch.Tensor,
    h_list: Sequence[float] = DEFAULT_H_LIST,
    ad_grad: Optional[torch.Tensor] = None,
) -> List[StepRow]:
    """Sweep the FD step h and tabulate the error against the AD gradient.

    Central FD is O(h^2) in the truncation-dominated regime and degrades
    toward the rounding floor as h shrinks (trap 4). The table makes both
    regimes visible and locates the optimal h.
    """
    x = _as_tensor(x).to(torch.float64)
    if ad_grad is None:
        xt = x.clone().requires_grad_(True)
        ad_grad = torch.autograd.grad(f(xt), xt)[0].detach()
    else:
        ad_grad = ad_grad.detach().to(torch.float64)

    rows: List[StepRow] = []
    prev: Optional[StepRow] = None
    for h in sorted(h_list, reverse=True):
        fd = central_fd(lambda t: f(t.detach()), x.detach(), h)
        rel = rel_err_robust(ad_grad, fd)
        abs_err = float((ad_grad - fd).abs().max().item())
        order: Optional[float] = None
        if prev is not None and prev.rel_err > 0 and rel > 0:
            order = math.log(prev.rel_err / rel) / math.log(prev.h / h)
        row = StepRow(h=float(h), rel_err=rel, abs_err=abs_err, order=order)
        rows.append(row)
        prev = row
    return rows
