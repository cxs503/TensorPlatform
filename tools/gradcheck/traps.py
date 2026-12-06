"""The five finite-difference-comparison traps (synthesis.md section 4).

Each check is a pure diagnostic on tensors / step tables / dtypes. None of
them encodes domain semantics; the *interpretation* of a flag is given in
the ``detail`` string. All checks return a :class:`TrapFinding`.

Trap catalogue (as hit by the seven solver repos):
  1. mechanism        -- under-constrained state map; perturbations are
                         amplified by the operator condition number, so the
                         FD comparison is distorted. Use well-posed
                         constraints for differentiability checks.
  2. near-zero grad   -- strict relative error is ill-conditioned when the
                         gradient is near zero; the absolute error is the
                         meaningful quantity. Always report both.
  3. true zero grad   -- some gradients are exactly zero by symmetry /
                         invariance (e.g. a saturated response, a net force
                         that sums to zero). Do not declare gradient
                         failure before changing the objective.
  4. FD floor        -- the FD reference itself has a rounding floor; the
                         step table (1e-3 .. 1e-7) locates the optimal h
                         and the floor level.
  5. fp32 geometry   -- geometric / learned parameters must be checked in
                         fp64; fp32 comparisons stop at ~1e-4.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Optional, Sequence

import torch

from .core import StepRow

__all__ = [
    "TrapFinding",
    "trap1_mechanism",
    "trap2_near_zero",
    "trap3_zero_grad",
    "trap4_fd_floor",
    "trap5_dtype",
    "run_all_traps",
]

COND_THRESHOLD = 1e6      # trap 1: operator condition number flag level
FLOOR_RATIO = 2.0         # trap 4: smallest-h error > ratio * min error => floor
FLOOR_TOLERANCE = 10.0    # trap 2: abs err > tol * best FD error => real discrepancy


@dataclass
class TrapFinding:
    trap: int
    name: str
    flagged: bool
    detail: str
    evidence: dict

    def to_dict(self) -> dict:
        return asdict(self)


def trap1_mechanism(
    operator: torch.Tensor,
    cond_threshold: float = COND_THRESHOLD,
) -> TrapFinding:
    """Trap 1: mechanism / under-constrained state map.

    ``operator`` is the (square) linear operator that maps the parameter
    perturbation to the state response (e.g. a stiffness matrix). A huge
    condition number means the constraint set is under-determined
    (mechanism): a tiny parameter perturbation produces a huge state
    response and the FD comparison is distorted.
    """
    op = operator.detach().to(torch.float64)
    if op.dim() != 2 or op.shape[0] != op.shape[1]:
        return TrapFinding(1, "mechanism", False,
                           "operator is not square; check not applicable",
                           {"shape": list(op.shape)})
    s = torch.linalg.svdvals(op)
    s_max = float(s.max().item())
    s_min = float(s.min().item())
    cond = s_max / s_min if s_min > 0 else float("inf")
    flagged = cond > cond_threshold
    return TrapFinding(
        1, "mechanism", flagged,
        ("under-constrained (mechanism): perturbation amplification ~ cond; "
         "use well-posed constraints for the gradient check"
         if flagged else
         "well-posed: condition number below threshold"),
        {"cond": cond, "s_max": s_max, "s_min": s_min,
         "threshold": cond_threshold},
    )


def trap2_near_zero(
    ad_grad: torch.Tensor,
    fd_grad: torch.Tensor,
    near_zero_fraction: float = 1e-8,
    abs_floor: Optional[float] = None,
) -> TrapFinding:
    """Trap 2: near-zero gradient components make the strict relative error
    ill-conditioned. Report the absolute error; flag only when the absolute
    error is *above* the FD truncation floor (if given)."""
    ad = ad_grad.detach().to(torch.float64).reshape(-1)
    fd = fd_grad.detach().to(torch.float64).reshape(-1)
    scale = float(ad.abs().max().item())
    nz_mask = ad.abs() >= near_zero_fraction * max(scale, 1e-300)
    n_nz = int(nz_mask.sum().item())
    n_total = int(ad.numel())
    abs_err = float((ad - fd).abs().max().item())
    if n_nz:
        rel_nz = float(((ad - fd).abs() / ad.abs())[nz_mask].max().item())
    else:
        rel_nz = float("inf")
    if abs_floor is None:
        flagged = False
        floor_note = "no FD floor supplied; absolute error reported only"
    else:
        flagged = abs_err > FLOOR_TOLERANCE * abs_floor
        floor_note = ("absolute error more than an order of magnitude above "
                      "the best FD error -> investigate: real AD/FD mismatch "
                      "or a badly chosen h (the step table disambiguates)"
                      if flagged else
                      "absolute error within tolerance of the best FD error "
                      "-> FD-limited, not a gradient failure")
    return TrapFinding(
        2, "near_zero_grad", flagged,
        (f"strict rel err {rel_nz:.3e} is ill-conditioned whenever the "
         f"gradient magnitude approaches the FD floor; {floor_note}"),
        {"n_near_zero": n_total - n_nz, "n_total": n_total,
         "rel_err_nonzero": rel_nz, "abs_err": abs_err,
         "abs_floor": abs_floor},
    )


def trap3_zero_grad(
    ad_grad: torch.Tensor,
    fd_grad: torch.Tensor,
    atol: float = 1e-10,
    expect_zero: bool = False,
    zero_mask: Optional[torch.Tensor] = None,
) -> TrapFinding:
    """Trap 3: physically correct zero gradient (symmetry / invariance).

    If the objective is invariant under the perturbation (or invariant on a
    subset of components), the true gradient is exactly 0 there. Both AD
    and FD must be ~0; that is a PASS, not a failure.

    ``expect_zero=True``  -> the whole gradient must be ~0.
    ``zero_mask``         -> only the masked components must be ~0
                             (partial invariance, e.g. a saturated region).
    Neither given         -> check not applicable (no flag).
    Flag (as a problem) only when a declared zero region is non-zero."""
    ad = ad_grad.detach().to(torch.float64).reshape(-1)
    fd = fd_grad.detach().to(torch.float64).reshape(-1)
    if zero_mask is not None:
        m = zero_mask.detach().to(torch.bool).reshape(-1)
        if not bool(m.any()):
            return TrapFinding(3, "true_zero_grad", False,
                               "zero mask empty; check not applicable", {})
        ad_max = float(ad[m].abs().max().item())
        fd_max = float(fd[m].abs().max().item())
        n_zero = int(m.sum().item())
    elif expect_zero:
        ad_max = float(ad.abs().max().item()) if ad.numel() else 0.0
        fd_max = float(fd.abs().max().item()) if fd.numel() else 0.0
        n_zero = int(ad.numel())
    else:
        return TrapFinding(3, "true_zero_grad", False,
                           "no invariance declared; check not applicable",
                           {})
    is_zero = ad_max < atol and fd_max < atol
    return TrapFinding(
        3, "true_zero_grad", not is_zero,
        ("declared zero-gradient region is exactly zero: correct, do not "
         "declare failure" if is_zero else
         "declared zero-gradient region is non-zero: investigate before "
         "changing the objective"),
        {"ad_max": ad_max, "fd_max": fd_max, "atol": atol,
         "n_zero_components": n_zero},
    )


def trap4_fd_floor(rows: Sequence[StepRow]) -> TrapFinding:
    """Trap 4: FD rounding floor.

    Given the step-convergence table (h descending), the error should fall
    ~O(h^2) until the rounding floor, then rise. Flag when the smallest-h
    error exceeds FLOOR_RATIO * the minimum error (floor reached)."""
    if not rows:
        return TrapFinding(4, "fd_floor", False, "empty step table", {})
    rels = [r.rel_err for r in rows]
    min_rel = min(rels)
    min_h = min(r.h for r in rows if r.rel_err == min_rel)
    smallest_h_row = min(rows, key=lambda r: r.h)
    flagged = smallest_h_row.rel_err > FLOOR_RATIO * min_rel
    return TrapFinding(
        4, "fd_floor", flagged,
        ("rounding floor reached: smallest-h error above the minimum; "
         "optimal h located" if flagged else
         "no floor visible in the swept range; error still decreasing"),
        {"min_rel_err": min_rel, "optimal_h": min_h,
         "smallest_h": smallest_h_row.h,
         "smallest_h_rel_err": smallest_h_row.rel_err,
         "ratio": FLOOR_RATIO},
    )


def trap5_dtype(dtype) -> TrapFinding:
    """Trap 5: fp32 is insufficient for geometric / learned parameters.

    Flag when the check runs in anything but float64."""
    dt = str(dtype)
    is_fp64 = ("float64" in dt) or ("double" in dt)
    return TrapFinding(
        5, "fp32_geometry", not is_fp64,
        ("fp64: acceptable for geometric/learned parameters"
         if is_fp64 else
         f"dtype {dt}: geometric/learned parameters must be checked in fp64 "
         "(fp32 comparisons stop at ~1e-4)"),
        {"dtype": dt, "is_fp64": is_fp64},
    )


def run_all_traps(
    ad_grad: torch.Tensor,
    fd_grad: torch.Tensor,
    rows: Sequence[StepRow],
    dtype,
    operator: Optional[torch.Tensor] = None,
    abs_floor: Optional[float] = None,
    zero_atol: float = 1e-10,
    expect_zero: bool = False,
    zero_mask: Optional[torch.Tensor] = None,
) -> List[TrapFinding]:
    """Run the five checks; returns findings in trap order 1..5."""
    findings: List[TrapFinding] = []
    if operator is not None:
        findings.append(trap1_mechanism(operator))
    else:
        findings.append(TrapFinding(1, "mechanism", False,
                                    "no operator supplied; check skipped", {}))
    findings.append(trap2_near_zero(ad_grad, fd_grad, abs_floor=abs_floor))
    findings.append(trap3_zero_grad(ad_grad, fd_grad, atol=zero_atol,
                                    expect_zero=expect_zero,
                                    zero_mask=zero_mask))
    findings.append(trap4_fd_floor(rows))
    findings.append(trap5_dtype(dtype))
    return findings
