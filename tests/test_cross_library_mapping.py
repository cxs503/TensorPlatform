"""Cross-library conservative mapping primitive — machine-adjudicable test suite.

Covers the six acceptance criteria of the GAP-CROSS-MAP maturation node
(IN422-W4-N07) plus the *discrimination* tests that make the criteria
meaningful:

1. the three mapping modes (``vwa`` / ``flux`` / ``energy``) conserve their
   declared total to round-off (C1);
2. the ``vwa`` map of ``sin(πx)·cos(πy)`` is within 2 % of the Gauss-Legendre
   cell-average reference (C2);
3. the identity map on a coincident mesh has ``epsilon_global < 1e-12`` (C3);
4. the 1:1 → 1:100 cross-scale study converges ``epsilon_L2`` monotonically
   (C4);
5. a uniform field maps with relative difference ``< 1e-12`` and a zero field
   with absolute difference ``< 1e-15`` (C5);
6. a coarse DEM momentum field maps onto a fine RANS grid with component-wise
   ``epsilon_global ≤ 1 %`` (C6);
7. the separable box fast path is *mathematically identical* to the dense
   operator (so the 1:100 study is not a different map);
8. ``epsilon_global`` uses the task's denominator and guards the zero-total
   case (a zero field scores ``0.0``, not ``nan``).

The DEM→RANS case is synthetic and domain-free: the "DEM" side is a coarse box
mesh carrying a momentum density, the "RANS" side is a fine box mesh.  No
threshold is baked into the primitive — the numbers below are the task's,
injected as test data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # pragma: no cover - import bootstrap
    sys.path.insert(0, str(ROOT))

from tools.cross_library_mapping import (  # noqa: E402
    CrossLibraryConservativeMap,
    MappingMode,
    epsilon_global,
    run_cross_scale_study,
    separable_box_map,
)
from tools.cross_library_mapping.primitive import _uniform_mesh  # noqa: E402
from tools.field_mapper import l2_relative_error  # noqa: E402


# --------------------------------------------------------------------------- #
# Field probes
# --------------------------------------------------------------------------- #
def _fluctuation(cells_or_pts) -> np.ndarray:
    """``sin(πx)·cos(πy)`` — zero total integral (the accuracy probe).

    Accepts a :class:`CellSet` (samples at its centres) or a raw ``(N, 2)`` point
    array.
    """
    pts = cells_or_pts.centers if hasattr(cells_or_pts, "centers") else np.asarray(cells_or_pts, dtype=float)
    return np.sin(np.pi * pts[:, 0]) * np.cos(np.pi * pts[:, 1])


def _density(cells_or_pts) -> np.ndarray:
    """``2 + sin(πx)·cos(πy)`` — strictly positive, non-zero total (the conservation probe)."""
    return 2.0 + _fluctuation(cells_or_pts)


def _cell_avg(cells, field_fn, order: int = 6) -> np.ndarray:
    """Gauss-Legendre cell averages (the accuracy reference)."""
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


# --------------------------------------------------------------------------- #
# C1 — the three modes conserve their declared total
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", [MappingMode.VWA, MappingMode.FLUX, MappingMode.ENERGY])
def test_c1_global_conservation_error_is_within_one_percent(mode):
    src = _uniform_mesh(16)
    dst = _uniform_mesh(64)  # 1:4 transfer
    mapper = CrossLibraryConservativeMap(src, dst, mode)
    values = _density(src)
    mapped = mapper.apply(values)
    eps = mapper.epsilon_global(values, mapped)
    assert eps <= 0.01
    # the conservative map is exact to round-off — the 1 % threshold is a ceiling
    assert eps <= 1e-12


def test_c1_flux_mode_conserves_the_extensive_total_not_the_density_total():
    """The ``flux`` mode must conserve ``Σ f``, not ``Σ f·V`` (the two differ)."""
    src = _uniform_mesh(4)   # cell measure 1/16
    dst = _uniform_mesh(8)   # cell measure 1/64
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.FLUX)
    density = np.full(src.n_cells, 3.0)
    mapped = mapper.apply(density)
    # extensive law spreads the cell total: 3.0 * (1/16) / (1/64) = 0.75
    np.testing.assert_allclose(mapped, 0.75, rtol=1e-14)
    assert mapper.epsilon_global(density, mapped) <= 1e-14


# --------------------------------------------------------------------------- #
# C2 — analytic-field L2 error
# --------------------------------------------------------------------------- #
def test_c2_analytic_field_l2_error_is_within_two_percent():
    src = _uniform_mesh(32)
    dst = _uniform_mesh(32)
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    values = _fluctuation(src)
    mapped = mapper.apply(values)
    ref = _cell_avg(dst, _fluctuation)
    l2 = l2_relative_error(mapped, ref, dst.measure)
    assert l2 <= 0.02
    assert l2 <= 1e-3  # the actual error is far below the ceiling


# --------------------------------------------------------------------------- #
# C3 — identity map
# --------------------------------------------------------------------------- #
def test_c3_identity_map_epsilon_global_is_below_1e12():
    cells = _uniform_mesh(24)
    mapper = CrossLibraryConservativeMap(cells, cells, MappingMode.VWA)
    values = _density(cells)
    mapped = mapper.apply(values)
    assert mapper.epsilon_global(values, mapped) < 1e-12
    # the identity map is also pointwise exact
    assert l2_relative_error(mapped, values, cells.measure) <= 1e-15


# --------------------------------------------------------------------------- #
# C4 — cross-scale monotone convergence
# --------------------------------------------------------------------------- #
def test_c4_cross_scale_l2_converges_monotonically():
    study = run_cross_scale_study(
        dst_n=16,
        field_fn=_density,
        mode=MappingMode.VWA,
        ratios=(1, 2, 4, 8, 16, 32, 64, 100),
        reference_fn=lambda cells: _cell_avg(cells, _density),
    )
    assert study.monotone_l2
    assert study.passed
    l2s = [p.epsilon_l2 for p in study.points]
    # strictly decreasing from 1:1 to 1:100
    for k in range(1, len(l2s)):
        assert l2s[k] < l2s[k - 1]
    # the finest ratio is well below the 2 % ceiling
    assert l2s[-1] <= 0.02
    # every row conserves to round-off
    assert all(p.epsilon_global <= 1e-12 for p in study.points)


def test_c4_ratio_100_is_a_real_hundredfold_refinement():
    """The 1:100 row must actually have 100² × the destination cells."""
    study = run_cross_scale_study(
        dst_n=8,
        field_fn=_density,
        mode=MappingMode.VWA,
        ratios=(1, 100),
        reference_fn=lambda cells: _cell_avg(cells, _density),
    )
    p1, p100 = study.points
    assert p1.src_n == p1.dst_n == 64
    assert p100.src_n == 64 * 100 * 100
    assert p100.dst_n == 64
    assert p100.epsilon_l2 < p1.epsilon_l2


# --------------------------------------------------------------------------- #
# C5 — uniform / zero field
# --------------------------------------------------------------------------- #
def test_c5_uniform_field_relative_difference_is_below_1e12():
    src = _uniform_mesh(12)
    dst = _uniform_mesh(48)
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    uniform = np.full(src.n_cells, 2.0)
    mapped = mapper.apply(uniform)
    rel = float(np.max(np.abs(mapped - 2.0)) / 2.0)
    assert rel < 1e-12


def test_c5_zero_field_absolute_difference_is_below_1e15():
    src = _uniform_mesh(12)
    dst = _uniform_mesh(48)
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    zero = np.zeros(src.n_cells)
    mapped = mapper.apply(zero)
    assert float(np.max(np.abs(mapped))) < 1e-15


def test_epsilon_global_zero_total_guard():
    """A zero source total is reported as an absolute difference, not nan."""
    assert epsilon_global(0.0, 0.0) == 0.0
    assert epsilon_global(0.0, 1e-16) == 1e-16
    assert epsilon_global(2.0, 2.0) == 0.0
    assert epsilon_global(2.0, 2.0000000001) == pytest.approx(5e-11)


# --------------------------------------------------------------------------- #
# C6 — DEM→RANS momentum transfer
# --------------------------------------------------------------------------- #
def test_c6_dem_to_rans_momentum_conservation_is_within_one_percent():
    dem = _uniform_mesh(8)    # coarse "DEM" grid
    rans = _uniform_mesh(32)  # fine "RANS" grid
    mapper = CrossLibraryConservativeMap(dem, rans, MappingMode.VWA)
    rho = np.full(dem.n_cells, 1.0)
    vel = np.stack([np.full(dem.n_cells, 0.5), np.full(dem.n_cells, 0.3)], axis=1)
    momentum = rho[:, None] * vel
    mapped = mapper.apply_vector(momentum)
    for k in range(2):
        eps = mapper.epsilon_global(momentum[:, k], mapped[:, k])
        assert eps <= 0.01
        assert eps <= 1e-12  # exact to round-off


def test_c6_dem_to_rans_momentum_preserves_total_componentwise():
    """The total momentum in each component is preserved (the physical claim)."""
    dem = _uniform_mesh(8)
    rans = _uniform_mesh(32)
    mapper = CrossLibraryConservativeMap(dem, rans, MappingMode.VWA)
    rho = np.full(dem.n_cells, 1.0)
    vel = np.stack([np.full(dem.n_cells, 0.5625), np.full(dem.n_cells, 0.3125)], axis=1)
    momentum = rho[:, None] * vel
    mapped = mapper.apply_vector(momentum)
    for k in range(2):
        before = float((momentum[:, k] * dem.measure).sum())
        after = float((mapped[:, k] * rans.measure).sum())
        assert abs(after - before) / abs(before) <= 1e-14


# --------------------------------------------------------------------------- #
# Separable fast path == dense operator
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ratio", [1, 4])
@pytest.mark.parametrize("mode", [MappingMode.VWA, MappingMode.FLUX])
def test_separable_box_map_matches_the_dense_operator(ratio, mode):
    """The 1:100 study must not be a different map — the fast path is identical."""
    src = _uniform_mesh(8 * ratio)
    dst = _uniform_mesh(8)
    values = _density(src)
    dense = CrossLibraryConservativeMap(src, dst, mode).apply(values)
    fast = separable_box_map(src, dst, values, mode)
    np.testing.assert_allclose(fast, dense, rtol=1e-12, atol=1e-14)


def test_separable_box_map_rejects_non_box_and_non_2d():
    from tools.field_mapper import CellSet

    with pytest.raises(ValueError):
        # 1-D box mesh
        lo = np.array([[0.0], [0.5]])
        hi = np.array([[0.5], [1.0]])
        cells = CellSet.from_boxes(lo, hi)
        separable_box_map(cells, cells, np.ones(2), MappingMode.VWA)


# --------------------------------------------------------------------------- #
# Guard rails
# --------------------------------------------------------------------------- #
def test_unknown_mode_is_rejected():
    src = _uniform_mesh(4)
    dst = _uniform_mesh(8)
    with pytest.raises(ValueError):
        CrossLibraryConservativeMap(src, dst, "not_a_mode")


def test_mode_law_mapping_is_consistent():
    """The three modes map to the field-mapper laws the documentation declares."""
    assert MappingMode.VWA.law.value == "density"
    assert MappingMode.FLUX.law.value == "extensive"
    assert MappingMode.ENERGY.law.value == "density"
    assert all(m.conserves_total for m in MappingMode)

# Verdict discrimination: a false convergence flag must not pass a lower bound.
@pytest.mark.parametrize("monotone,expected", [(False, False), (True, True)])
def test_c4_monotone_verdict_direction(monotone, expected):
    from tools.cross_library_mapping.verification import _criterion

    result = _criterion("C4_monotone", "monotone_l2", 1.0 if monotone else 0.0,
                        1.0, minimum=True)
    assert result.passed is expected
    assert result.threshold == 1.0
    assert result.value == float(monotone)


@pytest.mark.parametrize("value,expected", [
    (0.01, True), (0.02, True), (0.03, False), (float("nan"), False),
])
def test_existing_upper_bound_direction(value, expected):
    from tools.cross_library_mapping.verification import _criterion

    assert _criterion("C2", "epsilon_L2", value, 0.02).passed is expected
