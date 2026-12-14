"""Hysing rising-bubble leg: terminal velocity and shape vs the 2-D benchmark.

The Hysing et al. (2009) benchmark is a canonical 2-D rising-bubble test that
exercises surface tension, buoyancy, and interface transport simultaneously.
It is the second half of the ``GAP-FVM-TWOPHASE`` acceptance face (the first
half being the Zalesak slotted disk).

Reference
---------
Hysing et al. (2009), Quantitative benchmark computations of two-dimensional
bubble dynamics, doi:10.1002/fld.1934. Shape is measured by the perimeter of
the equal-area circle divided by the reconstructed interface length.

The run uses the repository's bubble-unit configuration and legacy comparison
constants listed below. Their mapping to the published case and unit system
remains open (docs/GAP-FVM-TWOPHASE/HYSING-DECLARED-RESOLUTION.md, F3).

Gates
-----
======  =============================================================  ==============
id      quantity                                                       criterion
======  =============================================================  ==============
B1      Window-mean velocity vs legacy campaign target                ``<= 10 %``
B2      Minimum circularity vs legacy campaign target                              ``<= 10 %``
B3      Mass conservation (worst per-step |dV|/V0)                     ``<= 1e-6``
B4      Grid convergence: U_T coarse -> fine change                    ``<= 5 %``
======  =============================================================  ==============

The terminal-velocity tolerance is set to 10 % as stated in the node acceptance
criteria.  The circularity tolerance is also 10 % because the reference value
is from a level-set method on a very fine mesh, and our PLIC-VOF on a moderate
grid will have some shape error.

Nondimensionalisation
---------------------
The benchmark runs in bubble units: ``d = 1`` (length), ``g = 1`` (hence
``sqrt(g d) = 1`` for velocity), ``rho_l = 1``.  Then:

* ``sigma = 1 / Eo``
* ``mu_l = (M * sigma^3 / (1 - 1/rho_ratio))^(1/4)``

Reproduce::

    PYTHONPATH=src python -m tensorfvm.twophase_gap --case hysing --out docs/GAP-FVM-TWOPHASE/artifacts
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import torch

from ..two_phase_solver import GridConfig, TwoPhaseConfig, TwoPhaseSolver

__all__ = [
    "run_hysing_leg",
    "HYSING_REF_UT",
    "HYSING_REF_CIRCULARITY",
    "HYSING_REF_YC",
    "TERMINAL_VELOCITY_MAX",
    "CIRCULARITY_MAX",
    "MASS_DRIFT_MAX",
    "CONVERGENCE_MAX",
]

# --------------------------------------------------------------------------- #
# Legacy campaign targets; case and unit provenance is unresolved (F3).
# --------------------------------------------------------------------------- #

#: Declared (gated) resolution in cells per bubble diameter.  The Hysing leg is
#: limited by the *explicit* viscous step of the gas phase --
#: dt ~ 0.25 h^2 / nu_gas with nu_gas = mu_gas/rho_gas ~ 3.2 (d = g = rho_l = 1),
#: so dt scales as h^2 and 64 cells/diameter needs ~3e5 steps (~10 h on one
#: core); 16 cells/diameter is the finest resolution that fits a normal
#: verification budget (~13 min).  B1/B2 are judged on this leg, B4 on the
#: 8 -> 16 pair.
DECLARED_CPD = 16

#: Terminal velocity reference (dimensionless, sqrt(g d) units).
HYSING_REF_UT = 0.2342
#: Minimum circularity reference (at t = 3).
HYSING_REF_CIRCULARITY = 0.4644
#: Centroid y-position reference (at t = 3).
HYSING_REF_YC = 1.984

# --------------------------------------------------------------------------- #
# Gate thresholds
# --------------------------------------------------------------------------- #

#: Max relative error of terminal velocity vs Hysing reference.
TERMINAL_VELOCITY_MAX = 0.10
#: Max relative error of minimum circularity vs Hysing reference.
CIRCULARITY_MAX = 0.10
#: Max per-step relative volume drift.
MASS_DRIFT_MAX = 1e-6
#: Max relative change in U_T between coarse and fine grids.
CONVERGENCE_MAX = 0.05

# --------------------------------------------------------------------------- #
# Case definition
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class HysingCase:
    """Legacy campaign parameters and shared circular initial geometry."""

    eotvos: float = 10.0
    morton: float = 1e-3
    density_ratio: float = 1000.0
    viscosity_ratio: float = 10.0
    cells_per_diameter: int = 32
    domain_width: float = 2.0
    domain_height: float = 4.0
    diameter: float = 1.0
    #: Bubble centre height.  Hysing et al. put the d=0.5 bubble at (0.5, 0.5)
    #: in the [0,1]x[0,2] box, i.e. at (1 d, 1 d) after scaling by d -> the
    #: bottom of the bubble is 0.5 d above the lower wall.  The historic value
    #: 0.5 put the bubble *bottom on the wall* (start_y = r), which is neither
    #: the benchmark geometry nor free of wall contact.
    start_y: float = 1.0
    end_time: float = 3.0
    csf_smoothing: int = 3
    #: Pressure split handed to :class:`TwoPhaseConfig` (see its docstring):
    #: ``"total"`` carries the full gravity head in the pressure, ``"reduced"``
    #: carries the dynamic pressure and the buoyancy acceleration
    #: ``((rho - rho_l)/rho) g``.  The solver documents ``"reduced"`` as the
    #: form to use whenever ``gravity != 0`` and a free surface is present;
    #: ``"total"`` is kept as the default so that the historic artefacts stay
    #: bit-for-bit reproducible and the two forms can be compared directly.
    pressure_form: str = "total"

    @property
    def bubble_radius(self) -> float:
        return 0.5 * self.diameter

    @property
    def sigma(self) -> float:
        """Surface tension: sigma = rho_l * g * d^2 / Eo (rho_l=g=d=1)."""
        return 1.0 / self.eotvos

    @property
    def mu_liquid(self) -> float:
        """Liquid viscosity from Morton number."""
        delta_rho = 1.0 - 1.0 / self.density_ratio
        return (self.morton * self.sigma ** 3 / delta_rho) ** 0.25

    @property
    def mu_gas(self) -> float:
        return self.mu_liquid / self.viscosity_ratio

    @property
    def rho_gas(self) -> float:
        return 1.0 / self.density_ratio

    def solve_config(self) -> tuple[GridConfig, TwoPhaseConfig]:
        """Build the solver configuration."""
        # ``cells_per_diameter`` is a *resolution*, not a cell count: the
        # historic code used nx = cells_per_diameter, which put only
        # nx/domain_width = cpd/2 cells across one diameter (cpd=16 resolved the
        # bubble with 8 cells).  h = d / cpd keeps the bubble spanning cpd cells.
        h = self.diameter / self.cells_per_diameter
        nx = int(round(self.domain_width / h))
        ny = int(round(self.domain_height / h))
        grid = GridConfig(
            nx=nx, ny=ny,
            length=self.domain_width, height=self.domain_height,
        )
        tp = TwoPhaseConfig(
            enabled=True,
            rho_liquid=1.0, rho_gas=self.rho_gas,
            mu_liquid=self.mu_liquid, mu_gas=self.mu_gas,
            sigma=self.sigma, gravity=1.0,
            surface_tension=True,
            csf_smoothing=self.csf_smoothing,
            momentum_advection=True,
            pressure_form=self.pressure_form,
        )
        return grid, tp

    def initial_alpha(self, nx: int, ny: int, dx: float, dy: float,
                      subcell: int | None = 4) -> torch.Tensor:
        """Initial volume fraction field.

        The solver convention: ``alpha = 1`` is liquid, ``alpha = 0`` is gas.
        The bubble is gas, so alpha = 0 inside the bubble, alpha = 1 outside.

        ``subcell > 1`` builds the field from the *area fraction* of each cell
        covered by the gas disc (``subcell x subcell`` sub-samples): a
        cell-centre mask quantises the initial bubble area by O(dx) (at 8
        cells/diameter the area came out 3.4 % high, and with it the buoyancy
        force that drives the whole benchmark).  ``subcell=1`` reproduces the
        historic sharp mask. Use subcell=None for disk/cell intersection areas.
        """
        xc, yc = self.domain_width / 2.0, self.start_y
        r = self.bubble_radius
        if subcell is None:
            from tensorfvm.vof_verification.geometry import circle_alpha
            return 1. - circle_alpha(nx, ny, nx*dx, ny*dy, (xc, yc), r)
        alpha = np.ones((ny, nx), dtype=np.float64)
        if subcell <= 1:
            xs = (np.arange(nx) + 0.5) * dx
            ys = (np.arange(ny) + 0.5) * dy
            alpha[(xs[None, :] - xc) ** 2 + (ys[:, None] - yc) ** 2 < r ** 2] = 0.0
            return torch.from_numpy(alpha)
        offs = (np.arange(subcell) + 0.5) / subcell
        x = (np.arange(nx)[None, :] + offs[:, None]) * dx      # (subcell, nx)
        y = (np.arange(ny)[:, None] + offs[None, :]) * dy      # (ny, subcell)
        gas = np.zeros((ny, nx), dtype=np.float64)
        # fully vectorised: sum over the subcell lattice
        for i in range(subcell):
            for j in range(subcell):
                dx2 = (x[j, :][None, :] - xc) ** 2
                dy2 = (y[:, i][:, None] - yc) ** 2
                gas += (dx2 + dy2 < r * r)
        alpha -= gas / float(subcell * subcell)
        return torch.from_numpy(alpha)


# --------------------------------------------------------------------------- #
# Bubble metrics
# --------------------------------------------------------------------------- #


def _interface_perimeter(field: np.ndarray, dx: float, dy: float, level: float = 0.5) -> float:
    """Length of the ``field = level`` contour by marching squares.

    The stair-case perimeter of a thresholded mask (edge-count estimator) is
    orientation biased and over-estimates by up to ~40 % on a coarse circle,
    which corrupts the circularity gate.  Here the contour is reconstructed on
    the *node* field (cell-corner average of the cell-centred data) with linear
    edge interpolation, i.e. the usual 16-case marching-squares table, and the
    segment lengths are summed.
    """
    ny, nx = field.shape
    if ny < 2 or nx < 2:
        return 0.0
    pad = np.pad(field, 1, mode="edge")
    nodes = 0.25 * (pad[:-1, :-1] + pad[:-1, 1:] + pad[1:, :-1] + pad[1:, 1:])
    a = nodes[:-1, :-1]          # SW corner of each cell
    b = nodes[:-1, 1:]           # SE
    c = nodes[1:, 1:]            # NE
    d = nodes[1:, :-1]           # NW

    def _frac(v0, v1):
        # Degenerate edge (both endpoints exactly at the level) is ambiguous for
        # a *binary* indicator -- whole node plateaus sit at 0.5 when two of the
        # four averaged cells are inside.  Taking t -> 0 there (as a bare
        # np.clip((l-v0)/den) does) throws the contour onto one endpoint and
        # inflates the length by ~1.4 % even on a perfect disc; the midpoint is
        # the neutral choice.
        den = v1 - v0
        flat = np.abs(den) < 1e-300
        den = np.where(flat, 1.0, den)
        return np.where(flat, 0.5, np.clip((level - v0) / den, 0.0, 1.0))

    idx_row, idx_col = np.meshgrid(np.arange(ny), np.arange(nx), indexing="ij")
    x0 = idx_col * dx
    y0 = idx_row * dy
    # crossing points of the four cell edges
    px = (
        x0 + _frac(a, b) * dx,        # bottom edge (a -> b)
        x0 + dx,
        x0 + _frac(d, c) * dx,        # top edge (d -> c)
        x0,
    )
    py = (
        y0,
        y0 + _frac(b, c) * dy,        # right edge (b -> c)
        y0 + dy,
        y0 + _frac(a, d) * dy,        # left edge (a -> d)
    )
    case = (8 * (a > level) + 4 * (b > level) + 2 * (c > level) + 1 * (d > level)).astype(np.int64)

    # edge-pair connectivity per case; saddles (5, 10) resolved by the centre value
    pairs = {
        0: (), 15: (),
        1: ((2, 3),), 2: ((1, 2),), 3: ((1, 3),), 4: ((0, 1),),
        5: ((0, 1), (2, 3)), 6: ((0, 2),), 7: ((0, 3),),
        8: ((0, 3),), 9: ((0, 2),), 10: ((0, 3), (1, 2)),
        11: ((0, 1),), 12: ((1, 3),), 13: ((1, 2),), 14: ((2, 3),),
    }
    total = 0.0
    for k, segs in pairs.items():
        if not segs:
            continue
        sel = case == k
        if not sel.any():
            continue
        if k in (5, 10):
            centre = 0.25 * (a + b + c + d)
            inside = sel & (centre > level)
            outside = sel & ~(centre > level)
            use_in = ((0, 3), (1, 2)) if k == 5 else ((0, 1), (2, 3))
            use_out = ((0, 1), (2, 3)) if k == 5 else ((0, 3), (1, 2))
            for mask_sel, seg_pair in ((inside, use_in), (outside, use_out)):
                if not mask_sel.any():
                    continue
                for e0, e1 in seg_pair:
                    total += _segment_lengths(
                        px[e0][mask_sel], py[e0][mask_sel], px[e1][mask_sel], py[e1][mask_sel])
            continue
        for e0, e1 in segs:
            total += _segment_lengths(px[e0][sel], py[e0][sel], px[e1][sel], py[e1][sel])
    return float(total)


def _segment_lengths(x1, y1, x2, y2) -> float:
    return float(np.hypot(x2 - x1, y2 - y1).sum())


def directional_cut_transport(gas_flux, velocity, dx, dy, dt):
    """Integrate positive and negative PLIC gas and mixture fluxes per unit depth."""
    mixture = velocity*(dt*dx)
    gas = gas_flux*(dx*dy)
    return dict(upward_gas_m2=float(gas.clamp_min(0.).sum()),
                downward_gas_m2=float(-gas.clamp_max(0.).sum()),
                upward_mixture_m2=float(mixture.clamp_min(0.).sum()),
                downward_mixture_m2=float(-mixture.clamp_max(0.).sum()))


def gas_inventory_below(alpha, dx, dy, cut):
    """Integrate cell-average gas over the portion of each row below cut."""
    if not 0. < cut <= alpha.shape[0] * dy:
        raise ValueError("cut must lie within the domain above the bottom face")
    gas = (1.0 - alpha).detach().cpu().numpy()
    row_heights = np.clip(cut - np.arange(gas.shape[0]) * dy, 0., dy)
    weights = row_heights[:, None] * dx
    below = row_heights > 0
    return dict(total_gas_m2=float(gas.sum() * dx * dy),
                gas_below_cut_m2=float(np.sum(weights * gas)),
                gas_below_cut_in_gas_majority_cells_m2=float(np.sum(weights * gas * (gas >= 0.5))),
                peak_gas_fraction_below_cut=float(gas[below].max()))


def interface_contours(alpha: torch.Tensor, dx: float, dy: float, *, level: float = 0.5):
    """Return all contours at a selected liquid fraction in physical coordinates."""
    if not 0. < level < 1.:
        raise ValueError("liquid fraction level must be in (0, 1)")
    from contourpy import contour_generator

    ny, nx = alpha.shape
    x = (np.arange(nx) + 0.5) * dx
    y = (np.arange(ny) + 0.5) * dy
    return contour_generator(x=x, y=y, z=alpha.detach().cpu().numpy()).lines(level)


def interface_geometry(alpha: torch.Tensor, dx: float, dy: float, *, enclosed_shape: bool = False) -> dict:
    """Measure the cell-centred 0.5 contour, retaining each closed loop.

    With enclosed_shape, also use the traced polygon for both the gas area
    and perimeter. The gas must be surrounded by liquid on the sampled grid.
    """
    lines = interface_contours(alpha, dx, dy)
    if not lines:
        raise ValueError("no bubble interface at level 0.5")
    points = np.concatenate(lines)
    bounds = dict(x_min=float(points[:, 0].min()), x_max=float(points[:, 0].max()),
                  y_min=float(points[:, 1].min()), y_max=float(points[:, 1].max()))
    areas = []
    gas_loops = []
    for line in lines:
        if np.array_equal(line[0], line[-1]):
            # Shift to a local origin before the shoelace sum for small fragments.
            local = line - line[0]
            xx, yy = local.T
            # ContourPy keeps high alpha on the left. A clockwise loop
            # encloses gas, while a counterclockwise loop encloses liquid.
            area = float(0.5 * (xx[:-1] @ yy[1:] - yy[:-1] @ xx[1:]))
            areas.append(area)
            if area < 0.:
                cross = xx[:-1]*yy[1:] - xx[1:]*yy[:-1]
                centroid = line[0] + ((local[:-1]+local[1:]).T @ cross)/(6.*area)
                gas_loops.append(dict(area_m2=-area, centroid_x_m=float(centroid[0]),
                                      centroid_y_m=float(centroid[1])))

    perimeter = sum(float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum()) for line in lines)
    open_traces = len(lines) - len(areas)
    gas_area = float((1.-alpha).sum()) * dx * dy
    circularity = (2.*math.sqrt(math.pi*gas_area)/perimeter
                   if open_traces == 0 and perimeter > 0. else None)
    result = dict(bounds_m=bounds, gas_loops=sorted(gas_loops, key=lambda loop: -loop["area_m2"]),
                closed_loop_areas_m2=sorted(map(abs, areas), reverse=True),
                gas_loop_areas_m2=sorted((-area for area in areas if area < 0.), reverse=True),
                liquid_loop_areas_m2=sorted((area for area in areas if area > 0.), reverse=True),
                contour_length_m=perimeter, gas_area_m2=gas_area, circularity=circularity,
                open_traces=open_traces)
    if enclosed_shape:
        boundary = torch.cat((alpha[0], alpha[-1], alpha[1:-1, 0], alpha[1:-1, -1]))
        enclosed = open_traces == 0 and bool(torch.all(boundary > 0.5))
        polygon_area = -math.fsum(areas) if enclosed else None
        result["enclosed_area_m2"] = polygon_area
        result["enclosed_circularity"] = (2.0 * math.sqrt(math.pi * polygon_area) / perimeter
                                          if polygon_area is not None and polygon_area > 0.0 else None)
    return result


def interface_bounds(alpha: torch.Tensor, dx: float, dy: float) -> dict:
    """Return extents of all cell-centred 0.5 contours in physical coordinates."""
    return interface_geometry(alpha, dx, dy)["bounds_m"]


def row_adjusted_phase_pressure(alpha: torch.Tensor, pressure: torch.Tensor) -> float:
    """Fit gas-minus-liquid pressure contrast with an independent offset per row.

    On a uniform Cartesian grid fit p[j,i] = a[j] + jump * (1 - alpha[j,i])
    in least squares, including mixed cells. Return jump in the input pressure
    units. A row-constant pressure field contributes zero contrast.
    """
    if alpha.ndim != 2 or alpha.shape != pressure.shape or alpha.numel() == 0:
        raise ValueError("expected nonempty matching pressure and liquid fraction grids")
    if (not torch.isfinite(pressure).all() or not torch.isfinite(alpha).all()
            or ((alpha < 0.) | (alpha > 1.)).any()):
        raise ValueError("expected finite pressure and liquid fractions in [0, 1]")
    # Contrasts are within rows. Use the first column as a shift before
    # averaging so an exactly constant row produces an exact zero predictor.
    liquid = alpha.to(dtype=torch.float64)
    p = pressure.to(dtype=torch.float64)
    gas_shift = liquid[:, :1] - liquid
    p_shift = p - p[:, :1]
    gas_centered = gas_shift - gas_shift.mean(dim=1, keepdim=True)
    denominator = gas_centered.square().sum()
    if denominator == 0.:
        raise ValueError("phase contrast requires within-row variation in volume fraction")
    p_centered = p_shift - p_shift.mean(dim=1, keepdim=True)
    return ((gas_centered * p_centered).sum() / denominator).item()


def gas_centroid_height_bounds(alpha: torch.Tensor, dy: float) -> tuple[float, float]:
    """Sharp vertical centroid interval for given cell-average liquid fractions.

    Positions are measured from the bottom of a uniform rectangular grid.
    Each cell may contain an arbitrary gas subset with its prescribed area.
    """
    if alpha.ndim != 2 or not np.isfinite(dy) or dy <= 0:
        raise ValueError("expected a two-dimensional fraction field and positive row height")
    liquid = alpha.detach().to(dtype=torch.float64)
    if not torch.isfinite(liquid).all() or ((liquid < 0) | (liquid > 1)).any():
        raise ValueError("liquid fractions must be finite and within [0, 1]")
    gas = 1. - liquid
    volume = gas.sum()
    if volume == 0:
        raise ValueError("empty gas has no centroid")
    rows = torch.arange(alpha.shape[0], dtype=gas.dtype, device=gas.device)[:, None]
    # Bottom-filled strips attain the minimum. Filling from the top instead
    # shifts each strip by the local liquid fraction times the row height.
    lower = (gas * (rows + gas/2)).sum() * dy / volume
    span = (gas * liquid).sum() * dy / volume
    return lower.item(), (lower + span).item()


def bubble_metrics(alpha: torch.Tensor, dx: float, dy: float, *, vertical_face_velocity=None,
                   compute_circularity: bool = True, subcell_reconstruction: str | None = None,
                   centered_gas_moments: torch.Tensor | None = None,
                   centered_gas_xy_moment: torch.Tensor | None = None) -> dict:
    """Compute bubble shape and position metrics from the liquid fraction field.

    The solver stores ``alpha = liquid fraction``, so the bubble is ``1 - alpha``.
    Optionally supply the staggered y-face velocity (ny+1, nx) to measure
    the gas-volume-weighted rise velocity. Alternatively supply the two
    horizontal-face endpoint speeds (ny+1, nx, 2), ordered left to right.
    With subcell moments these also integrate the transverse gradient of an
    affine velocity. Empty gas has no mean velocity.
    Set subcell_reconstruction to youngs, elvira, lvira, height_quadratic or
    height_clipped to integrate position and affine MAC velocity over the gas.
    Alternatively supply dimensionless centered gas first moments (ny, nx, 2)
    from phase transport to integrate the same affine fields directly.
    With supplied first moments and endpoint speeds, centered_gas_xy_moment
    integrates the bilinear interpolant between the two face profiles. Supply
    the integral of centred unit-cell x times y over gas, per unit cell area.
    Set compute_circularity=False to omit contour extraction and its result.
    """
    bubble = 1.0 - alpha
    bubble_np = bubble.detach().cpu().numpy()

    # Volume (area in 2D)
    volume = float(bubble_np.sum()) * dx * dy

    # Centroid
    xs = (np.arange(bubble_np.shape[1]) + 0.5) * dx
    ys = (np.arange(bubble_np.shape[0]) + 0.5) * dy
    total = bubble_np.sum()
    metrics = {"volume": volume, "xc": 0.0, "yc": 0.0}
    gas_moments = None
    if centered_gas_moments is not None:
        if subcell_reconstruction is not None:
            raise ValueError("select reconstruction or supplied gas moments")
        if centered_gas_moments.shape != (*alpha.shape, 2) or not torch.isfinite(centered_gas_moments).all():
            raise ValueError("centered gas moments must be finite with shape (ny, nx, 2)")
        gas_moments = centered_gas_moments.detach().cpu().numpy()
    if subcell_reconstruction is not None:
        from tensorfvm.vof_plic import reconstruct_gas_moments

        gas_moments = reconstruct_gas_moments(alpha, method=subcell_reconstruction).detach().cpu().numpy()
    if centered_gas_xy_moment is not None:
        if (centered_gas_moments is None or vertical_face_velocity is None
                or vertical_face_velocity.shape != (alpha.shape[0]+1, alpha.shape[1], 2)):
            raise ValueError("bilinear gas observation requires supplied first moments and face endpoints")
        if centered_gas_xy_moment.shape != alpha.shape or not torch.isfinite(centered_gas_xy_moment).all():
            raise ValueError("mixed gas moment must be finite with shape (ny, nx)")
    if compute_circularity:
        metrics["circularity"] = 0.0
    if vertical_face_velocity is not None:
        ny, nx = bubble_np.shape
        v = vertical_face_velocity.detach().cpu().numpy()
        transverse = None
        if v.shape == (ny+1, nx, 2):
            # First-order expansion about the cell centre. The two opposing
            # face profiles give the tangential velocity jump across one cell.
            jump = v[..., 1] - v[..., 0]
            transverse = 0.5*(jump[:-1] + jump[1:])
            v = 0.5*(v[..., 0] + v[..., 1])
        elif v.shape != (ny+1, nx):
            raise ValueError("vertical_face_velocity must have shape (ny+1, nx) or (ny+1, nx, 2)")
        metrics["rise_velocity"] = (float(np.sum(bubble_np*(v[:-1]+v[1:])*.5)/total)
                                    if total >= 1e-12 else None)
        if gas_moments is not None and total >= 1e-12:
            metrics["rise_velocity"] += float(np.sum(gas_moments[..., 1]*(v[1:]-v[:-1]))/total)
            if transverse is not None:
                metrics["rise_velocity"] += float(np.sum(gas_moments[..., 0]*transverse)/total)
                if centered_gas_xy_moment is not None:
                    xy = centered_gas_xy_moment.detach().cpu().numpy()
                    metrics["rise_velocity"] += float(np.sum(xy * (jump[1:] - jump[:-1])) / total)
    if total < 1e-12:
        return metrics

    xc = float((bubble_np * xs[None, :]).sum() / total)
    yc = float((bubble_np * ys[:, None]).sum() / total)

    if gas_moments is not None:
        xc += dx*float(gas_moments[..., 0].sum()/total)
        yc += dy*float(gas_moments[..., 1].sum()/total)
    metrics.update(xc=xc, yc=yc)

    # Hysing circularity is the equal-area circle perimeter divided by the
    # measured bubble perimeter (Hysing et al., doi:10.1002/fld.1934).
    if not compute_circularity:
        return metrics
    if (bubble_np > 0.5).sum() < 4:
        return metrics
    area = volume
    # One Laplacian pass before contouring: a *binary* indicator has whole node
    # plateaus pinned at the 0.5 level, so the raw marching-squares length is
    # biased on a digital disc. Smooth the contour input but retain the
    # volume fraction integral for the equal-area reference circle.
    smooth = bubble_np
    for _ in range(1):
        pad = np.pad(smooth, 1, mode="edge")
        smooth = 0.25 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
    perimeter = _interface_perimeter(smooth, dx, dy, level=0.5)
    # Circularity is dimensionless. A resolved perimeter stays valid in any length unit.
    if perimeter == 0.:
        circularity = 0.0
    else:
        circularity = 2.0 * math.sqrt(math.pi * area) / perimeter

    metrics["circularity"] = circularity
    return metrics


def compute_terminal_velocity(history: list[dict], window_frac: float = 0.25, *,
                              window_duration: float | None = None) -> float:
    """Mean centroid velocity over a final window.

    Campaign histories default to a fraction of the sample count. Supply a
    duration in the same units as history times for a physical-time window.
    Its left endpoint is linearly interpolated between adjacent observations.
    """
    if window_duration is not None:
        if not math.isfinite(window_duration) or window_duration <= 0 or len(history) < 2:
            raise ValueError("a duration window requires positive duration and at least two observations")
        time = np.asarray([row["time"] for row in history])
        height = np.asarray([row["yc"] for row in history])
        start = time[-1] - window_duration
        if (not np.isfinite(time).all() or not np.isfinite(height).all()
                or not np.all(np.diff(time) > 0) or not time[0] <= start < time[-1]):
            raise ValueError("duration window must be covered by a finite, strictly increasing history")
        return float((height[-1] - np.interp(start, time, height)) / window_duration)

    if len(history) < 4:
        return 0.0
    n_window = max(2, int(len(history) * window_frac))
    window = history[-n_window:]
    dt = window[-1]["time"] - window[0]["time"]
    if dt <= 0.0:
        return 0.0
    dy = window[-1]["yc"] - window[0]["yc"]
    return dy / dt


# --------------------------------------------------------------------------- #
# Main leg runner
# --------------------------------------------------------------------------- #


def run_hysing_leg(
    cells_per_diameter: int = 32,
    *,
    end_time: float = 3.0,
    csf_smoothing: int = 3,
    pressure_form: str = "total",
) -> dict:
    """Run the legacy bubble-unit campaign and return its metrics.

    Parameters
    ----------
    cells_per_diameter:
        Grid resolution (cells per bubble diameter).
    end_time:
        Simulation end time (dimensionless, in units of sqrt(d/g)).
    csf_smoothing:
        Number of smoothing iterations for the CSF surface tension force.

    Returns
    -------
    dict
        JSON-serialisable record with terminal velocity, circularity,
        mass conservation, and the full history.
    """
    case = HysingCase(
        cells_per_diameter=cells_per_diameter,
        end_time=end_time,
        csf_smoothing=csf_smoothing,
        pressure_form=pressure_form,
    )
    grid, tp = case.solve_config()
    solver = TwoPhaseSolver(grid, tp)
    alpha0 = case.initial_alpha(grid.nx, grid.ny, solver.dx, solver.dy)
    solver.set_alpha(alpha0)  # alpha=1 liquid, alpha=0 gas (bubble)

    dx, dy = solver.dx, solver.dy
    volume0 = float((1.0 - solver.alpha).sum()) * dx * dy

    history: list[dict] = []
    worst_step_drift = 0.0
    volume_prev = volume0
    diverged = False

    while solver.time < end_time:
        dt = solver.stable_time_step()
        if solver.time + dt > end_time:
            dt = end_time - solver.time
        try:
            solver.step(dt)
        except (RuntimeError, ValueError, FloatingPointError):
            diverged = True
            break

        if not torch.isfinite(solver.alpha).all():
            diverged = True
            break

        vol = float((1.0 - solver.alpha).sum()) * dx * dy
        step_drift = abs(vol - volume_prev) / max(volume0, 1e-12)
        worst_step_drift = max(worst_step_drift, step_drift)
        volume_prev = vol

        m = bubble_metrics(solver.alpha, dx, dy, vertical_face_velocity=solver.v)
        m["time"] = float(solver.time)
        m["volume_drift"] = (vol - volume0) / max(volume0, 1e-12)
        m["umax"] = float(max(solver.u.abs().max(), solver.v.abs().max()))
        history.append(m)

    # Terminal velocity from the last 25% of the history
    u_t = compute_terminal_velocity(history, window_frac=0.25)

    # Retain the original centroid-difference peak for archived campaigns.
    peak_velocity = 0.0
    for prev, cur in zip(history[:-1], history[1:]):
        dt = cur["time"] - prev["time"]
        if dt > 0.0:
            peak_velocity = max(peak_velocity, (cur["yc"] - prev["yc"]) / dt)

    # Minimum circularity over the run
    circularities = [m["circularity"] for m in history if m["circularity"] > 0]
    min_circularity = min(circularities) if circularities else 0.0

    record = {
        "case": "hysing",
        "cells_per_diameter": cells_per_diameter,
        "pressure_form": case.pressure_form,
        "material_case": "legacy_campaign",
        "density_ratio": case.density_ratio,
        "viscosity_ratio": case.viscosity_ratio,
        "time_unit": "sqrt(diameter/gravity)",
        "eotvos": case.eotvos,
        "morton": case.morton,
        "end_time": end_time,
        "terminal_velocity": u_t,
        "peak_velocity": peak_velocity,
        "peak_gas_rise_velocity": max((m["rise_velocity"] for m in history
                                       if m["rise_velocity"] is not None), default=None),
        "min_circularity": min_circularity,
        "circularity_definition": "equal_area_circle_perimeter_over_interface_perimeter",
        "worst_step_drift": worst_step_drift,
        "total_volume_drift": history[-1]["volume_drift"] if history else 0.0,
        "diverged": diverged,
        "steps": len(history),
        "declared": cells_per_diameter == DECLARED_CPD,
        "reference": {
            "source": "Legacy campaign targets; published case and unit mapping unverified (F3)",
            "terminal_velocity": HYSING_REF_UT,
            "min_circularity": HYSING_REF_CIRCULARITY,
            "centroid_y_at_t3": HYSING_REF_YC,
        },
        "terminal_velocity_rel_error": abs(u_t - HYSING_REF_UT) / HYSING_REF_UT,
        "circularity_rel_error": abs(min_circularity - HYSING_REF_CIRCULARITY) / HYSING_REF_CIRCULARITY,
    }
    return {"record": record, "history": history}


def convergence_order(coarse_ut: float, fine_ut: float, ratio: float = 2.0) -> float:
    """Observed order from two terminal velocities."""
    coarse_ut = max(float(coarse_ut), 1e-16)
    fine_ut = max(float(fine_ut), 1e-16)
    return math.log(coarse_ut / fine_ut) / math.log(ratio)
