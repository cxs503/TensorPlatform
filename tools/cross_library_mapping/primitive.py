"""Cross-library conservative mapping primitive (domain-neutral).

Three declared mapping modes, one machine-checkable error, one cross-scale
harness.  The operator is a *redistribution*: every conserved total is preserved
to round-off, positivity is preserved, and the map is the identity on a
coincident mesh (see :mod:`tools.field_mapper.conservative` for the full
guarantees).  This module adds the *mode* vocabulary, the task's
``epsilon_global`` denominator, and the separable box fast path that makes a
1:1 → 1:100 cross-scale study affordable.

Modes
-----
``vwa``    volume-weighted average — intensive fields (value per unit measure);
           target = overlap-weighted average, conserved total ``Q = Σ f·V``.
``flux``   flux conservation — extensive fields (already integrated over the
           cell); target preserves the total flux, ``Q = Σ f``.
``energy`` energy conservation — energy-density fields; target preserves the
           total energy, ``Q = Σ f·V`` (the same redistribution as ``vwa``,
           declared separately so an energy budget can be audited on its own).

Error
-----
``epsilon_global = |Q_target - Q_source| / |Q_source|`` — the task's definition.
The field-mapper reports ``|ΔQ| / max(|Q_src|, tiny)``; this primitive uses the
task's denominator and guards the zero-total case separately (a zero source
total is reported as an absolute difference, which is what criterion C5 asks
for).

Cross-scale
-----------
A ``CrossScaleStudy`` runs the same operator from 1:1 to 1:100 and reports
``epsilon_global`` and ``epsilon_L2`` per ratio.  For box meshes the operator is
*separable* (the 2-D overlap is a product of two 1-D overlaps), so the study
never materialises the dense ``n_src × n_dst`` matrix — the 1:100 row has
``n_src = 100² · n_dst`` cells and still runs in a few milliseconds.
"""

from __future__ import annotations

from dataclasses import dataclass, field as _dc_field
from enum import Enum
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from tools.field_mapper import (
    CellSet,
    ConservativeMap,
    Correction,
    MapAudit,
    MapError,
    MapLaw,
    conserved_total,
    l2_relative_error,
)

__all__ = [
    "MappingMode",
    "CrossLibraryConservativeMap",
    "epsilon_global",
    "separable_box_map",
    "CrossScalePoint",
    "CrossScaleStudy",
    "run_cross_scale_study",
    "VerificationReport",
]


# --------------------------------------------------------------------------- #
# Mode vocabulary
# --------------------------------------------------------------------------- #
class MappingMode(str, Enum):
    """How a field value relates to the conserved total (the three declared modes)."""

    VWA = "vwa"        # volume-weighted average
    FLUX = "flux"      # flux conservation
    ENERGY = "energy"  # energy conservation

    @property
    def law(self) -> MapLaw:
        """The field-mapper law that implements this mode's conservation claim."""
        return {
            MappingMode.VWA: MapLaw.DENSITY,
            MappingMode.FLUX: MapLaw.EXTENSIVE,
            MappingMode.ENERGY: MapLaw.DENSITY,
        }[self]

    @property
    def conserves_total(self) -> bool:
        return True


# --------------------------------------------------------------------------- #
# The task's global-conservation error
# --------------------------------------------------------------------------- #
def epsilon_global(q_source: float, q_target: float) -> float:
    """``|Q_target - Q_source| / |Q_source|`` with a zero-total guard.

    A zero source total is reported as the *absolute* difference (so a zero field
    mapped to a zero field scores ``0.0``, not ``nan`` — criterion C5).
    """
    q_source = float(q_source)
    q_target = float(q_target)
    if abs(q_source) > 0.0:
        return abs(q_target - q_source) / abs(q_source)
    return abs(q_target - q_source)


# --------------------------------------------------------------------------- #
# The primitive
# --------------------------------------------------------------------------- #
class CrossLibraryConservativeMap:
    """A conservative mapping primitive between two discretisations.

    Wraps :class:`tools.field_mapper.conservative.ConservativeMap` with the
    three declared mapping modes and the task's ``epsilon_global`` definition.
    The operator is ``"overlap"`` (exact intersection, conservative by
    construction); the ``"nearest"`` control arm lives in the field-mapper and
    is deliberately *not* exposed here — a primitive that claims conservation
    must not offer a non-conservative default.

    Parameters
    ----------
    src, dst
        :class:`CellSet` descriptions of the two sides.
    mode
        One of :class:`MappingMode` (``vwa`` / ``flux`` / ``energy``).
    """

    def __init__(self, src: CellSet, dst: CellSet, mode: "MappingMode | str" = MappingMode.VWA):
        self.mode = MappingMode(mode)
        self.src = src
        self.dst = dst
        self._map = ConservativeMap(src, dst, operator="overlap")

    # ------------------------------------------------------------------ laws
    @property
    def law(self) -> MapLaw:
        return self.mode.law

    @property
    def matrix(self) -> np.ndarray:
        """Dense ``(n_dst, n_src)`` intersection operator (audit-friendly)."""
        return self._map.matrix

    @property
    def weights(self) -> np.ndarray:
        return self._map.weights

    # ------------------------------------------------------------------ apply
    def apply(
        self,
        values,
        correction: "Correction | str" = Correction.NONE,
    ) -> np.ndarray:
        """Map a scalar field under the declared mode."""
        return self._map.apply(values, law=self.law, correction=correction)

    def apply_vector(
        self,
        values,
        correction: "Correction | str" = Correction.NONE,
    ) -> np.ndarray:
        """Map a vector field component-wise (same weights on every component)."""
        return self._map.apply_vector(values, law=self.law, correction=correction)

    # ------------------------------------------------------------- the error
    def epsilon_global(self, src_values, dst_values) -> float:
        """``|Q_target - Q_source| / |Q_source|`` under the declared mode."""
        q_src = conserved_total(src_values, self.src.measure, self.law)
        q_dst = conserved_total(dst_values, self.dst.measure, self.law)
        return epsilon_global(q_src, q_dst)

    def audit(
        self,
        src_values,
        dst_values,
        reference: Optional[Callable[[np.ndarray], np.ndarray]] = None,
        src_reference_values=None,
        extra: Optional[Dict[str, float]] = None,
    ) -> MapAudit:
        """Measure what the operation actually did (conservation + accuracy)."""
        return self._map.audit(
            src_values,
            dst_values,
            law=self.law,
            reference=reference,
            src_reference_values=src_reference_values,
            extra=dict(extra or {}),
        )


# --------------------------------------------------------------------------- #
# Separable box fast path (makes 1:1 → 1:100 affordable)
# --------------------------------------------------------------------------- #
def _overlap_1d(src_lo: np.ndarray, src_hi: np.ndarray, dst_lo: np.ndarray, dst_hi: np.ndarray) -> np.ndarray:
    """``S[i, j] = max(0, min(src_hi[i], dst_hi[j]) - max(src_lo[i], dst_lo[j]))``."""
    return np.maximum(
        0.0,
        np.minimum(src_hi[:, None], dst_hi[None, :]) - np.maximum(src_lo[:, None], dst_lo[None, :]),
    )


def _cartesian_factors(cells: CellSet) -> Tuple[int, int]:
    """Recover ``(n_x, n_y)`` from a box mesh that is a Cartesian product (x slowest)."""
    lo = np.asarray(cells.lo, dtype=float)
    n_x = int(np.unique(lo[:, 0]).size)
    n_y = cells.n_cells // n_x
    if n_x * n_x != cells.n_cells and n_x * n_y != cells.n_cells:
        raise MapError("box mesh is not a Cartesian product (cannot be separated)")
    return n_x, n_y


def _uniform_mesh(n: int, name: str = "mesh") -> CellSet:
    """Uniform ``n x n`` box mesh on the unit square (vectorised, x slowest)."""
    edges = np.linspace(0.0, 1.0, int(n) + 1)
    lo_x, hi_x = edges[:-1], edges[1:]
    xs, ys = np.meshgrid(lo_x, lo_x, indexing="ij")
    lo = np.stack([xs.ravel(), ys.ravel()], axis=1)
    xs_h, ys_h = np.meshgrid(hi_x, hi_x, indexing="ij")
    hi = np.stack([xs_h.ravel(), ys_h.ravel()], axis=1)
    return CellSet.from_boxes(lo, hi, name=name)


def separable_box_map(
    src: CellSet,
    dst: CellSet,
    values: np.ndarray,
    mode: "MappingMode | str" = MappingMode.VWA,
) -> np.ndarray:
    """Separable 1-D-based conservative map for box meshes.

    For axis-aligned boxes the 2-D overlap is a product of two 1-D overlaps,
    ``S[i, j] = Sx[i_x, j_x] · Sy[i_y, j_y]``, so the map can be applied as two
    matrix products along the two axes without ever materialising the dense
    ``n_src × n_dst`` matrix.  This is the fast path used by the cross-scale
    study at 1:100 (where ``n_src = 100² · n_dst``).

    The result is *mathematically identical* to the dense
    :class:`CrossLibraryConservativeMap` on the same boxes (verified in the
    test suite at 1:1 and 1:4).

    ``values`` is a flat array of length ``n_src`` in the same row-major order
    as :class:`CellSet.from_boxes` (x slowest); it is reshaped internally to
    ``(n_src_x, n_src_y)``.
    """
    mode = MappingMode(mode)
    if src.family != "box" or dst.family != "box":
        raise MapError("separable_box_map is only defined for box families")
    if src.dim != 2 or dst.dim != 2:
        raise MapError("separable_box_map is only defined for 2-D box meshes")

    values = np.asarray(values, dtype=float).reshape(-1)
    if values.size != src.n_cells:
        raise MapError(f"expected {src.n_cells} source values, got {values.size}")

    n_src_x, n_src_y = _cartesian_factors(src)
    n_dst_x, n_dst_y = _cartesian_factors(dst)

    # 1-D edges along each axis (unique lo/hi — the box mesh is a Cartesian product).
    src_lo = np.asarray(src.lo, dtype=float)
    src_hi = np.asarray(src.hi, dtype=float)
    dst_lo = np.asarray(dst.lo, dtype=float)
    dst_hi = np.asarray(dst.hi, dtype=float)
    src_x_edges = np.unique(np.concatenate([src_lo[:, 0], src_hi[:, 0]]))
    src_y_edges = np.unique(np.concatenate([src_lo[:, 1], src_hi[:, 1]]))
    dst_x_edges = np.unique(np.concatenate([dst_lo[:, 0], dst_hi[:, 0]]))
    dst_y_edges = np.unique(np.concatenate([dst_lo[:, 1], dst_hi[:, 1]]))

    # 1-D overlap matrices.
    Sx = _overlap_1d(src_x_edges[:-1], src_x_edges[1:], dst_x_edges[:-1], dst_x_edges[1:])
    Sy = _overlap_1d(src_y_edges[:-1], src_y_edges[1:], dst_y_edges[:-1], dst_y_edges[1:])

    # Cell measures along each axis.
    src_dx = np.diff(src_x_edges)
    src_dy = np.diff(src_y_edges)
    dst_dx = np.diff(dst_x_edges)
    dst_dy = np.diff(dst_y_edges)

    # Reshape the source field to (n_src_x, n_src_y) — row-major, x slowest.
    f_src = values.reshape(n_src_x, n_src_y)

    if mode is MappingMode.VWA or mode is MappingMode.ENERGY:
        # f_dst[j] = Σ_i (S[i,j]/V_j)·f_src[i]
        #          = (1/Δx_j)·Σ_{i_x} Sx[i_x,j_x]·[(1/Δy_j)·Σ_{i_y} Sy[i_y,j_y]·f_src[i_x,i_y]]
        Sy_norm = Sy / dst_dy[None, :]          # (n_src_y, n_dst_y)
        g = f_src @ Sy_norm                     # (n_src_x, n_dst_y)
        Sx_norm = Sx / dst_dx[None, :]          # (n_src_x, n_dst_x)
        f_dst = Sx_norm.T @ g                   # (n_dst_x, n_dst_y)
    else:  # FLUX — extensive: f_dst[j] = Σ_i (S[i,j]/V_i)·f_src[i]
        Sy_norm = Sy / src_dy[:, None]          # (n_src_y, n_dst_y)
        g = f_src @ Sy_norm                     # (n_src_x, n_dst_y)
        Sx_norm = Sx / src_dx[:, None]          # (n_src_x, n_dst_x)
        f_dst = Sx_norm.T @ g                   # (n_dst_x, n_dst_y)

    return f_dst.reshape(-1)


# --------------------------------------------------------------------------- #
# Cross-scale study (1:1 → 1:100)
# --------------------------------------------------------------------------- #
@dataclass
class CrossScalePoint:
    """One row of a cross-scale study."""

    ratio: int          # source : destination resolution ratio (src_n / dst_n)
    src_n: int          # source cell count
    dst_n: int          # destination cell count
    epsilon_global: float
    epsilon_l2: float   # L2 error vs the analytic cell-average reference
    covered_fraction_min: float
    passed: bool

    def to_dict(self) -> Dict[str, float]:
        return {
            "ratio": self.ratio,
            "src_n": self.src_n,
            "dst_n": self.dst_n,
            "epsilon_global": self.epsilon_global,
            "epsilon_l2": self.epsilon_l2,
            "covered_fraction_min": self.covered_fraction_min,
            "passed": self.passed,
        }


@dataclass
class CrossScaleStudy:
    """A 1:1 → 1:100 cross-scale study of one operator (machine-checkable)."""

    mode: str
    ratios: List[int]
    points: List[CrossScalePoint]
    monotone_l2: bool          # epsilon_L2 strictly decreases with the ratio
    max_epsilon_global: float
    max_epsilon_l2: float
    extra: Dict[str, float] = _dc_field(default_factory=dict)

    @property
    def passed(self) -> bool:
        """All rows conserve (≤ 1 %) and the L2 error converges monotonically."""
        return (
            self.monotone_l2
            and self.max_epsilon_global <= 0.01
            and all(p.passed for p in self.points)
        )

    def to_dict(self) -> Dict[str, object]:
        return {
            "mode": self.mode,
            "ratios": self.ratios,
            "points": [p.to_dict() for p in self.points],
            "monotone_l2": self.monotone_l2,
            "max_epsilon_global": self.max_epsilon_global,
            "max_epsilon_l2": self.max_epsilon_l2,
            "passed": self.passed,
            **self.extra,
        }


def run_cross_scale_study(
    dst_n: int,
    field_fn: Callable[[CellSet], np.ndarray],
    mode: "MappingMode | str" = MappingMode.VWA,
    ratios: Sequence[int] = (1, 2, 4, 8, 16, 32, 64, 100),
    reference_fn: Optional[Callable[[CellSet], np.ndarray]] = None,
    name: str = "study",
) -> CrossScaleStudy:
    """Run the operator from 1:1 to 1:100 and report per-ratio errors.

    The destination is fixed at ``dst_n`` cells; the source is ``dst_n · ratio``
    cells (so ``ratio = 1`` is the identity and ``ratio = 100`` is a source a
    hundred times finer than the destination).  ``epsilon_L2`` is measured
    against ``reference_fn`` (the analytic *cell average* at the destination
    cells — the correct reference for a conservative map), so a finer source
    projects more accurately and the error converges monotonically.

    ``field_fn`` maps a :class:`CellSet` to its field values (sampled at the
    cell centres); ``reference_fn`` maps a :class:`CellSet` (the destination) to
    its analytic cell averages.
    """
    mode = MappingMode(mode)
    dst = _uniform_mesh(dst_n, name=f"{name}_dst")
    reference = (
        np.asarray(reference_fn(dst), dtype=float).reshape(-1)
        if reference_fn is not None
        else None
    )
    points: List[CrossScalePoint] = []
    l2_errors: List[float] = []
    for ratio in ratios:
        src_n = int(dst_n * ratio)
        src = _uniform_mesh(src_n, name=f"{name}_src_r{ratio}")
        values = np.asarray(field_fn(src), dtype=float).reshape(-1)
        # Separable fast path (the dense matrix at 1:100 would be n_src × n_dst).
        mapped = separable_box_map(src, dst, values, mode)
        # Recompute the conserved totals from the raw arrays (no hand-copied number).
        q_src = conserved_total(values, src.measure, mode.law)
        q_dst = conserved_total(mapped, dst.measure, mode.law)
        eps_g = epsilon_global(q_src, q_dst)
        eps_l2 = (
            l2_relative_error(mapped, reference, dst.measure)
            if reference is not None
            else 0.0
        )
        l2_errors.append(eps_l2)
        points.append(
            CrossScalePoint(
                ratio=int(ratio),
                src_n=src.n_cells,
                dst_n=dst.n_cells,
                epsilon_global=eps_g,
                epsilon_l2=eps_l2,
                covered_fraction_min=float(_coverage_min(src, dst)),
                passed=eps_g <= 0.01,
            )
        )
    # Monotone convergence: strictly decreasing L2 error (allow round-off plateaus).
    monotone = all(
        l2_errors[k] < l2_errors[k - 1] * (1.0 + 1e-12) or l2_errors[k] <= 1e-15
        for k in range(1, len(l2_errors))
    )
    return CrossScaleStudy(
        mode=mode.value,
        ratios=[int(r) for r in ratios],
        points=points,
        monotone_l2=bool(monotone),
        max_epsilon_global=float(max(p.epsilon_global for p in points)),
        max_epsilon_l2=float(max(l2_errors)),
    )


def _coverage_min(src: CellSet, dst: CellSet) -> float:
    """Minimum destination-cell coverage — computed from the 1-D overlaps (fast)."""
    src_lo = np.asarray(src.lo, dtype=float)
    src_hi = np.asarray(src.hi, dtype=float)
    dst_lo = np.asarray(dst.lo, dtype=float)
    dst_hi = np.asarray(dst.hi, dtype=float)
    sx = np.unique(np.concatenate([src_lo[:, 0], src_hi[:, 0]]))
    sy = np.unique(np.concatenate([src_lo[:, 1], src_hi[:, 1]]))
    dx = np.unique(np.concatenate([dst_lo[:, 0], dst_hi[:, 0]]))
    dy = np.unique(np.concatenate([dst_lo[:, 1], dst_hi[:, 1]]))
    Sx = _overlap_1d(sx[:-1], sx[1:], dx[:-1], dx[1:])
    Sy = _overlap_1d(sy[:-1], sy[1:], dy[:-1], dy[1:])
    # coverage of a destination cell = (Σ_i Sx[i,j]/Δx_j)·(Σ_i Sy[i,j]/Δy_j)
    cov_x = Sx.sum(axis=0) / np.diff(dx)
    cov_y = Sy.sum(axis=0) / np.diff(dy)
    return float(np.min(cov_x * cov_y))


# --------------------------------------------------------------------------- #
# Machine-adjudicable verification report
# --------------------------------------------------------------------------- #
@dataclass
class VerificationReport:
    """One machine-checkable verdict (criterion + number + threshold + pass)."""

    criterion: str
    metric: str
    value: float
    threshold: float
    passed: bool
    detail: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "criterion": self.criterion,
            "metric": self.metric,
            "value": self.value,
            "threshold": self.threshold,
            "passed": self.passed,
            "detail": self.detail,
        }
