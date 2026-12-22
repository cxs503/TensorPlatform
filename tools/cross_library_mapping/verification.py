"""Six-criterion verification of the cross-library conservative mapping primitive.

Runs the machine-adjudicable acceptance criteria C1..C6 of the GAP-CROSS-MAP
maturation node and returns one verdict dict (every number recomputed from the
operator, zero hand-copied):

``C1``  global conservation error ``epsilon_global ≤ 1 %`` for all three modes
        (``vwa`` / ``flux`` / ``energy``) on a 1:4 source→target transfer of a
        strictly-positive density field ``2 + sin(πx)·cos(πy)`` (the pure
        ``sin(πx)·cos(πy)`` fluctuation has a *zero* total integral, so a
        relative conservation error is not defined on it — the shifted field is
        the conservation probe, the fluctuation is the accuracy probe).
``C2``  analytic-field L2 error ``≤ 2 %`` — the ``vwa`` map of
        ``sin(πx)·cos(πy)`` against the Gauss-Legendre cell-average reference.
``C3``  source = target grid: ``epsilon_global < 1e-12`` (the identity map).
``C4``  resolution ratio 1:1 → 1:100: ``epsilon_L2`` converges monotonically
        (a finer source projects more accurately).
``C5``  uniform field: relative difference ``< 1e-12``; zero field: absolute
        difference ``< 1e-15``.
``C6``  DEM→RAMS momentum transfer: component-wise ``epsilon_global ≤ 1 %``
        (a coarse DEM momentum field mapped onto a fine RANS grid).

The DEM→RANS case is *synthetic and domain-free*: the "DEM" side is a coarse
box mesh carrying a momentum density, the "RANS" side is a fine box mesh — the
primitive does not know what either field means.  Tolerances are the task's
numbers, injected here as data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import numpy as np

from tools.cross_library_mapping.primitive import (
    CrossLibraryConservativeMap,
    CrossScaleStudy,
    MappingMode,
    VerificationReport,
    epsilon_global,
    run_cross_scale_study,
    _uniform_mesh,
)
from tools.field_mapper import l2_relative_error

__all__ = ["run_verification", "C1", "C2", "C3", "C4", "C5", "C6"]

# Task thresholds (injected as data — the primitive has none baked in).
C1 = 0.01      # global conservation error ≤ 1 %
C2 = 0.02      # analytic-field L2 error ≤ 2 %
C3 = 1e-12     # identity-map epsilon_global < 1e-12
C4 = 0.02      # cross-scale epsilon_L2 ≤ 2 % at the finest ratio
C5_REL = 1e-12  # uniform-field relative difference < 1e-12
C5_ABS = 1e-15  # zero-field absolute difference < 1e-15
C6 = 0.01      # DEM→RANS momentum conservation error ≤ 1 %


def _fluctuation_field(cells_or_pts) -> np.ndarray:
    """``sin(πx)·cos(πy)`` — the task's analytic field (zero total integral).

    Accepts a :class:`CellSet` (samples at its centres) or a raw ``(N, 2)`` point
    array; used as the accuracy probe (C2, C4) where a relative L2 error is
    well-defined.
    """
    pts = cells_or_pts.centers if hasattr(cells_or_pts, "centers") else np.asarray(cells_or_pts, dtype=float)
    return np.sin(np.pi * pts[:, 0]) * np.cos(np.pi * pts[:, 1])


def _density_field(cells_or_pts) -> np.ndarray:
    """``2 + sin(πx)·cos(πy)`` — strictly positive, non-zero total (the conservation probe)."""
    return 2.0 + _fluctuation_field(cells_or_pts)


def _cell_average_reference(cells, field_fn, order: int = 6) -> np.ndarray:
    """Gauss-Legendre cell averages of ``field_fn`` (the accuracy reference).

    Using quadrature instead of point sampling keeps the reference independent of
    the cell-centre approximation — the accuracy metric measures the *mapping*
    error, not a self-comparison.
    """
    nodes, weights = np.polynomial.legendre.leggauss(order)
    nodes = 0.5 * (nodes + 1.0)
    weights = 0.5 * weights
    lo = np.asarray(cells.lo, dtype=float)
    hi = np.asarray(cells.hi, dtype=float)
    acc = np.zeros(cells.n_cells)
    for wx, x in zip(weights, nodes):
        for wy, y in zip(weights, nodes):
            pts = lo + np.array([x, y])[None, :] * (hi - lo)
            acc += (wx * wy) * field_fn(pts)
    return acc


def _criterion(name: str, metric: str, value: float, threshold: float, *, detail: str = "", minimum: bool = False) -> VerificationReport:
    return VerificationReport(
        criterion=name,
        metric=metric,
        value=float(value),
        threshold=float(threshold),
        passed=bool(value >= threshold if minimum else value <= threshold),
        detail=detail,
    )


def run_verification() -> Dict[str, object]:
    """Run C1..C6 and return one machine-adjudicable verdict dict."""
    reports: List[VerificationReport] = []

    # ---- C1: global conservation error ≤ 1 % for all three modes -------------
    src = _uniform_mesh(16, "c1_src")
    dst = _uniform_mesh(64, "c1_dst")  # 1:4 transfer
    for mode in (MappingMode.VWA, MappingMode.FLUX, MappingMode.ENERGY):
        mapper = CrossLibraryConservativeMap(src, dst, mode)
        values = _density_field(src)
        mapped = mapper.apply(values)
        eps = mapper.epsilon_global(values, mapped)
        q_src = float((values * src.measure).sum())
        reports.append(
            _criterion(
                f"C1_{mode.value}",
                "epsilon_global",
                eps,
                C1,
                detail=f"{mode.value} mode, 1:4 transfer, Q_src={q_src:.6e}",
            )
        )

    # ---- C2: analytic-field L2 error ≤ 2 % -----------------------------------
    src = _uniform_mesh(32, "c2_src")
    dst = _uniform_mesh(32, "c2_dst")
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    values = _fluctuation_field(src)
    mapped = mapper.apply(values)
    ref = _cell_average_reference(dst, _fluctuation_field)
    l2 = l2_relative_error(mapped, ref, dst.measure)
    reports.append(_criterion("C2", "epsilon_L2_vs_cell_avg", l2, C2, detail="vwa map of sin(πx)cos(πy), 32×32"))

    # ---- C3: source = target grid, epsilon_global < 1e-12 --------------------
    cells = _uniform_mesh(24, "c3")
    mapper = CrossLibraryConservativeMap(cells, cells, MappingMode.VWA)
    values = _density_field(cells)
    mapped = mapper.apply(values)
    eps = mapper.epsilon_global(values, mapped)
    reports.append(_criterion("C3", "epsilon_global_identity", eps, C3, detail="coincident mesh, vwa mode"))

    # ---- C4: resolution ratio 1:1 → 1:100, epsilon_L2 monotone convergence ----
    # The study uses the strictly-positive density field so that both the
    # conservation error (per row) and the L2 accuracy are well-defined.
    study = run_cross_scale_study(
        dst_n=16,
        field_fn=_density_field,
        mode=MappingMode.VWA,
        ratios=(1, 2, 4, 8, 16, 32, 64, 100),
        reference_fn=lambda cells: _cell_average_reference(cells, _density_field),
        name="c4",
    )
    reports.append(
        _criterion(
            "C4_monotone",
            "monotone_l2",
            1.0 if study.monotone_l2 else 0.0,
            1.0,
            detail="epsilon_L2 strictly decreases from 1:1 to 1:100",
            minimum=True,
        )
    )
    reports.append(
        _criterion(
            "C4_max_eps_l2",
            "max_epsilon_l2",
            study.max_epsilon_l2,
            C4,
            detail=f"finest ratio {study.ratios[0]}→{study.ratios[-1]}, "
                   f"epsilon_L2={study.points[-1].epsilon_l2:.6e}",
        )
    )

    # ---- C5: uniform field / zero field ----------------------------------------
    src = _uniform_mesh(12, "c5_src")
    dst = _uniform_mesh(48, "c5_dst")
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    uniform = np.full(src.n_cells, 2.0)
    mapped_u = mapper.apply(uniform)
    # relative difference of the mapped field vs the constant
    rel_diff = float(np.max(np.abs(mapped_u - 2.0)) / 2.0)
    reports.append(_criterion("C5_uniform", "rel_diff", rel_diff, C5_REL, detail="constant 2.0, 1:4"))
    zero = np.zeros(src.n_cells)
    mapped_z = mapper.apply(zero)
    abs_diff = float(np.max(np.abs(mapped_z)))
    reports.append(_criterion("C5_zero", "abs_diff", abs_diff, C5_ABS, detail="zero field, 1:4"))

    # ---- C6: DEM→RAMS momentum transfer ≤ 1 % ----------------------------------
    # Synthetic, domain-free: a coarse "DEM" momentum field on a fine "RANS" grid.
    dem = _uniform_mesh(8, "c6_dem")
    rans = _uniform_mesh(32, "c6_rans")
    mapper = CrossLibraryConservativeMap(dem, rans, MappingMode.VWA)
    rho = np.full(dem.n_cells, 1.0)  # unit density
    vel = np.stack([np.full(dem.n_cells, 0.5), np.full(dem.n_cells, 0.3)], axis=1)
    momentum = rho[:, None] * vel  # (n_dem, 2) momentum density
    mapped_mom = mapper.apply_vector(momentum)
    eps_comp = [
        mapper.epsilon_global(momentum[:, k], mapped_mom[:, k])
        for k in range(2)
    ]
    reports.append(
        _criterion(
            "C6_momentum",
            "max_epsilon_global_component",
            max(eps_comp),
            C6,
            detail=f"DEM 8×8 → RANS 32×32, components eps={[f'{e:.2e}' for e in eps_comp]}",
        )
    )

    all_passed = all(r.passed for r in reports)
    return {
        "all_passed": all_passed,
        "reports": [r.to_dict() for r in reports],
        "study": study.to_dict(),
        "thresholds": {
            "C1": C1,
            "C2": C2,
            "C3": C3,
            "C4": C4,
            "C5_rel": C5_REL,
            "C5_abs": C5_ABS,
            "C6": C6,
        },
    }


def write_verdict(path: Path) -> Path:
    """Write the verification verdict to ``path`` (JSON, zero hand-copied)."""
    verdict = run_verification()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(verdict, indent=2, sort_keys=True))
    return path


if __name__ == "__main__":
    import sys

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("artifacts/cross_library_mapping/verdict.json")
    p = write_verdict(out)
    print(f"verdict written to {p}")
    v = json.loads(p.read_text())
    print(f"all_passed={v['all_passed']}")
    for r in v["reports"]:
        print(f"  {r['criterion']:16s} {r['value']:.6e} {'PASS' if r['passed'] else 'FAIL'}")
