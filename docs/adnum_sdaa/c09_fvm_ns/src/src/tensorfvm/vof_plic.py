"""PLIC (piecewise-linear interface) geometric VOF transport.

Motivation
----------
:mod:`tensorfvm.two_phase_vof` ships an *algebraic* donor-cell transport.  Its own
verification artefacts (``verification/artifacts/vof_rotation``) measure what that
costs on a discontinuous indicator field: on the Zalesak slotted disk the peak
volume fraction is retained to only 19 % / 31 % / 52 % (32²/64²/128²) and the
relative L1 shape error stays in 1.19 … 1.77 — the disk is smeared away.  For
interface-dominated two-phase flow (ship hydrodynamics: free surface, sloshing,
green water on deck) that is the dominant error, not the momentum discretisation.

This module adds the missing *geometric* ingredient: a Piecewise-Linear Interface
Calculation reconstruction (Youngs normal + plane constant) and a flux-form
advection in which every face flux is the **exact volume of the reconstructed
liquid polygon** that crosses the face in one time step.

Mathematical setting
--------------------
Uniform Cartesian cells of size ``dx × dy``; a cell is the unit square
``[0,1]²`` in local coordinates and is described by

* ``n = (n1, n2)``, ``|n| = 1`` — interface *outward* normal, pointing from
  liquid (α = 1) to gas (α = 0);
* ``c`` — plane constant, with liquid occupying ``{x : n·x ≤ c}``.

The reconstruction is volume-consistent: ``c`` is solved from the cell's own α by
inverting the exact cut-area function ``A(n, c)`` (2-D form of the
Scardovelli–Zaleski cube/plane relations, here a closed-form piecewise
polynomial with a vectorised analytic inverse).

The flux through an x-face of a donor cell at directional Courant number
``C = |u| dt/dx ∈ (0, 1]`` is the reconstructed liquid volume inside the *swept
strip* of width ``C`` at the downstream edge::

    Φ = strip(n, c, 1-C, 1)   for u ≥ 0   (leaving through the east face)
    Φ = strip(n, c, 0,   C)   for u < 0   (leaving through the west face)

with ``strip(n, c, a, b) = (b-a) · A(n1 (b-a), n2, c - n1 a)``, obtained from the
cut-area function by the affine substitution ``x1 = a + (b-a) x1'``.

Consequences (measured, not asserted — see
:mod:`tensorfvm.verification.vof_plic_interface`):

* **Boundedness** — a geometric flux never exceeds the donor liquid volume, so no
  compressive limiter is needed and a sweep creates no new extremum.
* **Conservation** — sweeps are written in flux form and each face flux is shared
  by the two cells that own the face, so the global phase volume changes only by
  roundoff (measured per-step relative drift ~1e-16).
* **Sharpness** — the interface stays inside one cell: an advected step keeps a
  10–90 % transition of ~1 cell at every resolution instead of diffusing like
  upwind, whose measured spread follows ``3.62·sqrt(ν t)/Δx`` with
  ``ν = (u Δx/2)(1-C)`` (9 cells at N = 64 for the case in the artefacts).

Splitting: two-dimensional transport uses dimensional (Lie) splitting ``x`` then
``y``; the reconstruction is recomputed between sweeps, as a geometric scheme
requires.  Sweeps are periodic by default (``periodic=True``), which also
guarantees that the two ends of a periodic face share one flux.

Defensive contract (negative tests live in ``tests/test_vof_plic_interface.py``):
:func:`validate_alpha` **rejects** volume fractions outside ``[0, 1]`` instead of
silently clipping them; :func:`validate_velocity` rejects a non-positive ``dt``,
non-finite fields, wrong staggered shapes and a directional Courant number above
1; :func:`validate_directional_speed` rejects a *negative rate magnitude* (the
sign of a magnitude-only API is a caller bug — signed face velocities in
:func:`advect_plic` are physical and remain supported).

All tensors are ``float64``.
"""

from __future__ import annotations

import math

import torch
from .registry import capability

__all__ = [
    "validate_alpha",
    "validate_velocity",
    "validate_directional_speed",
    "cut_area",
    "cut_centered_moments",
    "interface_height_offsets",
    "extend_plic",
    "gas_area_in_trapezoid",
    "common_gas_fraction",
    "nested_common_gas_fraction",
    "nested_band_gas_fraction",
    "restrict_centered_moments",
    "fit_nested_band_moments",
    "youngs_normal",
    "plane_constant",
    "band_plane_constants",
    "estimate_band_normal",
    "centroid_band_normal",
    "moment_aligned_normal",
    "reconstruct",
    "strip_volume",
    "advect_plic",
    "linear_half_face_velocities",
    "shared_gas_apertures",
    "gas_interface_perimeter",
    "shared_band_apertures",
    "translate_periodic_plic",
    "translate_periodic_band",
    "translate_periodic_moments",
    "shear_periodic_moments",
    "moment_face_transfers",
    "advect_1d_step",
    "interface_width_cells",
]

_EPS = 1e-12
#: Roundoff-level tolerance for the intermediate field between two sweeps.  Pure
#: geometry cannot create new extrema, so anything larger is a genuine defect and
#: raises instead of being clipped away.
_ROUNDOFF = 1e-12


# ---------------------------------------------------------------------------
# input validation ("negative evidence": reject, do not silently repair)
# ---------------------------------------------------------------------------
def validate_alpha(
    alpha: torch.Tensor, name: str = "alpha", tol: float = 0.0
) -> torch.Tensor:
    """Reject a volume-fraction field that is not finite and inside ``[0, 1]``.

    Unlike the algebraic transport, which clamps its *output*, this guard refuses
    an *input* field that is already out of range: silently clipping would hide
    the upstream defect (a bad pressure solve, a bad source term) and destroy the
    volume ledger.

    Raises
    ------
    ValueError
        If ``alpha`` is not a tensor, is empty, contains ``nan``/``inf``, or has
        an entry outside ``[-tol, 1+tol]``.
    """
    if not isinstance(alpha, torch.Tensor):
        raise ValueError(f"{name} must be a torch.Tensor, got {type(alpha)!r}")
    if alpha.numel() == 0:
        raise ValueError(f"{name} is empty")
    a = alpha.to(torch.float64)
    if not bool(torch.isfinite(a).all()):
        n_bad = int((~torch.isfinite(a)).sum().item())
        raise ValueError(f"{name} contains {n_bad} non-finite entries")
    lo = float(a.min().item())
    hi = float(a.max().item())
    if lo < -tol:
        n_bad = int((a < -tol).sum().item())
        raise ValueError(
            f"{name} has {n_bad} entries below 0 (min {lo:.6g}); "
            "volume fraction must lie in [0, 1]"
        )
    if hi > 1.0 + tol:
        n_bad = int((a > 1.0 + tol).sum().item())
        raise ValueError(
            f"{name} has {n_bad} entries above 1 (max {hi:.6g}); "
            "volume fraction must lie in [0, 1]"
        )
    return alpha


def validate_velocity(
    u: torch.Tensor,
    v: torch.Tensor,
    dt: float,
    dx: float,
    dy: float,
    cfl_limit: float = 1.0,
) -> float:
    """Validate a staggered velocity field, the time step and the directional CFL.

    * ``dt`` must be finite and **strictly positive** (a zero or negative step is
      not a transport, it is a sign bug).
    * ``u`` (shape ``ny × (nx+1)``) and ``v`` (shape ``(ny+1) × nx``) must be
      finite; **negative values are legal** — they are physical back-flow and the
      geometric flux picks the upwind side accordingly.
    * The directional Courant numbers ``max|u| dt/dx`` and ``max|v| dt/dy`` must
      not exceed ``cfl_limit`` (default 1): the swept strip has to stay inside the
      donor cell, otherwise the geometric flux is undefined.

    Returns
    -------
    float
        The maximum directional Courant number actually used.
    """
    if not isinstance(dt, (int, float, torch.Tensor)):
        raise ValueError(f"dt must be a real number, got {dt!r}")
    dt = float(dt)
    if not torch.isfinite(torch.as_tensor(dt)):
        raise ValueError(f"dt must be finite, got {dt!r}")
    if dt <= 0.0:
        raise ValueError(f"dt must be > 0, got {dt:.6g}")
    dx = float(dx)
    dy = float(dy)
    if dx <= 0.0 or dy <= 0.0:
        raise ValueError(f"cell sizes must be > 0, got dx={dx!r}, dy={dy!r}")
    if not isinstance(u, torch.Tensor) or not isinstance(v, torch.Tensor):
        raise ValueError("u and v must be torch tensors")
    if u.dim() != 2 or v.dim() != 2:
        raise ValueError("u and v must be 2-D staggered fields")
    ny = v.shape[0] - 1
    nx = u.shape[1] - 1
    if u.shape != (ny, nx + 1) or v.shape != (ny + 1, nx) or ny <= 0 or nx <= 0:
        raise ValueError(
            f"staggered shape mismatch: u{u.shape} should be {(ny, nx + 1)}, "
            f"v{v.shape} should be {(ny + 1, nx)}"
        )
    for name, f in (("u", u), ("v", v)):
        if not bool(torch.isfinite(f).all()):
            raise ValueError(f"{name} contains non-finite entries")
    cx = float(u.abs().max().item()) * dt / dx
    cy = float(v.abs().max().item()) * dt / dy
    cour = max(cx, cy)
    if cour > cfl_limit * (1.0 + 1e-12):
        raise ValueError(
            f"directional CFL {cour:.4g} exceeds the geometric-VOF limit "
            f"{cfl_limit:.4g}; reduce dt or split the step"
        )
    return cour


def validate_directional_speed(speed: float) -> float:
    """Reject a negative *transport-rate magnitude* and return it as ``float``.

    The one-dimensional step benchmark and the sweep scheduler take a **rate
    magnitude** (cells per step) plus an explicit direction, because the interface
    front only moves towards +x or -x.  A negative magnitude is therefore a caller
    bug (double negation), not a physical back-flow; the signed case is handled by
    :func:`advect_plic` / :func:`advect_1d_step` with ``direction=-1``, where
    negative face velocities are accepted.
    """
    s = float(speed)
    if not torch.isfinite(torch.as_tensor(s)):
        raise ValueError(f"directional speed must be finite, got {speed!r}")
    if s < 0.0:
        raise ValueError(
            f"directional speed must be >= 0, got {s:.6g}; use direction=-1 for a "
            "leftward sweep instead of a negative rate"
        )
    return s


# ---------------------------------------------------------------------------
# exact cut-area geometry on the unit cell
# ---------------------------------------------------------------------------
def cut_area(n1, n2, c) -> torch.Tensor:
    """Exact area of ``{x ∈ [0,1]² : n1 x1 + n2 x2 ≤ c}``.

    Reflect negative normal components into the positive quadrant. The smaller
    side of a cut is a triangle near a corner and a trapezoid farther in.
    Sorting the coefficients avoids cancellation for almost axis-aligned cuts.
    """
    n1 = torch.as_tensor(n1, dtype=torch.float64)
    n2 = torch.as_tensor(n2, dtype=torch.float64)
    c = torch.as_tensor(c, dtype=torch.float64)
    n1, n2, c = torch.broadcast_tensors(n1, n2, c)
    major = torch.maximum(n1.abs(), n2.abs())
    minor = torch.minimum(n1.abs(), n2.abs())
    lower = n1.clamp_max(0.0) + n2.clamp_max(0.0)
    upper = n1.clamp_min(0.0) + n2.clamp_min(0.0)
    left, right = c - lower, upper - c
    depth = torch.minimum(left, right).clamp_min(0.0)
    safe_major = torch.where(major > 0, major, 1.0)
    safe_minor = torch.where(minor > 0, minor, 1.0)
    triangle = 0.5 * (depth / safe_major) * (depth / safe_minor).clamp_max(1.0)
    trapezoid = (depth - 0.5 * minor) / safe_major
    small_area = torch.where(depth < minor, triangle, trapezoid)
    area = torch.where(left <= right, small_area, 1.0 - small_area)
    return torch.where(major > 0, area, (c > 0).to(c.dtype))


def cut_centered_moments(fraction, normal, *, include_xy=False, include_second=False):
    """First area moments about the unit-cell centre for the occupied PLIC half-plane.

    The unit square has area one. Its occupied side satisfies n·x <= c, with
    c determined by the supplied fraction. Return integrals of (x-.5,y-.5)
    over that side, in unit-cell coordinates, without dividing by its area.
    With include_xy also return the centred xy product integral as a second tensor.
    With include_second return first moments and all three integrals (xx, xy, yy).
    """
    validate_alpha(fraction)
    if normal.shape != (*fraction.shape, 2):
        raise ValueError("normal must have two components for each cell")
    nx, ny = normal.to(torch.float64).unbind(dim=-1)
    major = nx.abs().maximum(ny.abs())
    if not torch.isfinite(major).all() or (major == 0.).any():
        raise ValueError("a PLIC normal must be finite and nonzero")
    slope = nx.abs().minimum(ny.abs()) / major
    alpha = fraction.to(torch.float64)
    small = torch.minimum(alpha, 1. - alpha)
    triangle = small < .5 * slope

    # Reflect into the positive quadrant with the major normal axis first.
    # A triangular cut has centroid at one third of each intercept.
    major_leg = (2.*small*slope).sqrt()
    minor_leg = (2.*small / torch.where(triangle, slope, 1.)).sqrt()
    # Otherwise its width along the major axis is small + slope*(.5-v).
    # Integrating width²/2 and v*width gives the two uncentred moments.
    along = torch.where(triangle, small*major_leg/3., .5*small.square() + slope.square()/24.) - .5*small
    across = torch.where(triangle, small*(minor_leg/3. - .5), -slope/12.)
    # The reflected complement has the same centred moments as the small cut.
    x_major = nx.abs() >= ny.abs()
    first = torch.stack((nx.sign()*torch.where(x_major, along, across),
                         ny.sign()*torch.where(x_major, across, along)), dim=-1)
    if not (include_xy or include_second):
        return first
    # For a triangle E[uv] = a*b/12 on intercepts a,b. For the
    # trapezoid integrate (v-.5)*(width²-width)/2 over the full height.
    triangular_xy = small * (.25 - (major_leg + minor_leg)/6. + major_leg*minor_leg/12.)
    xy = torch.where(triangle, triangular_xy, slope*(.5-small)/12.)
    # Reflecting either coordinate reverses the sign. A 180-degree
    # rotation preserves the product, and the full cell integral is zero.
    xy = nx.sign()*ny.sign()*torch.where(alpha > .5, -xy, xy)
    if not include_second:
        return first, xy
    # E[u²]=a²/6 for a triangular intercept a. For a trapezoid of
    # width w(v), integrate (w³/3 - w²/2 + w/4) across v.
    along2 = torch.where(triangle, small*(major_leg.square()/6. - major_leg/3. + .25),
                         small*(small.square()/3. - small/2. + .25) + slope.square()*(2.*small-1.)/24.)
    across2 = torch.where(triangle, small*(minor_leg.square()/6. - minor_leg/3. + .25), small/12.)
    xx = torch.where(x_major, along2, across2)
    yy = torch.where(x_major, across2, along2)
    return first, torch.stack((torch.where(alpha > .5, 1./12.-xx, xx), xy,
                               torch.where(alpha > .5, 1./12.-yy, yy)), dim=-1)


def _pad_replicate(a: torch.Tensor) -> torch.Tensor:
    """Replicate one row/column of border cells on every side."""
    p = torch.cat((a[:, :1], a, a[:, -1:]), dim=1)
    return torch.cat((p[:1, :], p, p[-1:, :]), dim=0)


def _sobel_gradients(a: torch.Tensor, dx: float, dy: float):
    """Youngs (Sobel-like) 3×3 gradients ``(gx, gy)`` of ``a`` (unit-cell spacing)."""
    p = _pad_replicate(a)
    gx = (
        p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:]
        - p[:-2, :-2] - 2.0 * p[1:-1, :-2] - p[2:, :-2]
    ) / (8.0 * float(dx))
    gy = (
        p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
        - p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:]
    ) / (8.0 * float(dy))
    return gx, gy


def youngs_normal(
    alpha: torch.Tensor, dx: float = 1.0, dy: float = 1.0, eps: float = 1e-10
) -> torch.Tensor:
    """Interface outward normal from the 3×3 Youngs gradient.

    ``g = ∇α`` uses the Sobel stencil ``[[-1,0,1],[-2,0,2],[-1,0,1]] / (8 dx)``
    (transposed in ``y``): compact, second order for smooth fields and much less
    oscillatory than central differences on an indicator field.  The returned
    normal is ``n = -g/|g|`` (from liquid to gas).  Uniform cells (``|g| ≤ eps``)
    have no resolvable interface and get the reference normal ``(1, 0)``, for which
    ``c = α`` is the volume-consistent plane constant (a full cell then fluxes
    ``C`` and an empty one fluxes zero, as required).

    Returns
    -------
    torch.Tensor
        Shape ``(ny, nx, 2)``, float64.
    """
    a = torch.as_tensor(alpha, dtype=torch.float64)
    gx, gy = _sobel_gradients(a, dx, dy)
    mag = torch.sqrt(gx * gx + gy * gy)
    uniform = mag <= eps
    safe = torch.where(uniform, torch.ones_like(mag), mag)
    n = torch.stack((-gx / safe, -gy / safe), dim=-1)
    # Uniform cells have no resolvable interface; use the reference normal (1, 0),
    # for which the bracket is [0, 1] and c = alpha is the volume-consistent
    # solution (a full cell then fluxes C, an empty one zero, as it must).
    fallback = torch.zeros_like(n)
    fallback[..., 0] = 1.0
    return torch.where(uniform.unsqueeze(-1), fallback, n)


def plane_constant(
    alpha: torch.Tensor, normal: torch.Tensor, iters: int = 44, eps: float = _EPS
) -> torch.Tensor:
    """Solve the plane constant ``c`` from the cell volume fraction (exact inverse).

    ``c`` is defined by ``A(n, c) = α`` with ``A`` the exact cut area of
    :func:`cut_area`. Invert the triangle or trapezoid on the smaller side of
    the cut. Bulk cells within ``eps`` of pure are pinned to the bracket ends.
    The analytic solution accepts ``iters`` for compatibility with older callers.
    """
    a = torch.as_tensor(alpha, dtype=torch.float64)
    n = torch.as_tensor(normal, dtype=torch.float64)
    n1, n2 = n.unbind(dim=-1)
    n1 = torch.where((n1 == 0) & (n2 == 0), 1.0, n1)
    lower = n1.clamp_max(0.0) + n2.clamp_max(0.0)
    upper = n1.clamp_min(0.0) + n2.clamp_min(0.0)
    major = torch.maximum(n1.abs(), n2.abs())
    minor = torch.minimum(n1.abs(), n2.abs())
    fraction = torch.minimum(a, 1.0 - a).clamp_min(0.0)
    triangle = fraction < 0.5 * (minor / major)
    depth = torch.where(triangle,
                        (2.0 * fraction).sqrt() * minor.sqrt() * major.sqrt(),
                        fraction * major + 0.5 * minor)
    depth = torch.where(fraction <= eps, 0.0, depth)
    return torch.where(a <= 0.5, lower + depth, upper - depth)


def moment_aligned_normal(fraction, moments, fallback):
    """Orient a single half-plane so its centred moment points along the supplied moment.

    At fixed fraction the half-plane moment turns monotonically with the
    normal inside each octant. A vanishing moment has no identifiable
    direction and uses the supplied fallback. The occupied side is n·x <= c.
    """
    validate_alpha(fraction)
    if moments.shape != (*fraction.shape,2) or fallback.shape != moments.shape:
        raise ValueError("supply two moment and fallback components per fraction")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype,device=f.device)
    backup = fallback.to(dtype=f.dtype,device=f.device)
    if not bool(torch.isfinite(m).all() and torch.isfinite(backup).all()) or bool((backup.abs().amax(-1)==0.).any()):
        raise ValueError("moments must be finite and fallback normals finite and nonzero")
    small = f.minimum(1.-f)
    x,y = m.abs().unbind(-1)
    target = x.minimum(y)/x.maximum(y).clamp_min(torch.finfo(f.dtype).tiny)
    # With slope s in [0,1], the trapezoid moments satisfy
    # target*s² + 2*s - 12*target*small*(1-small) = 0.
    # Rationalize the positive root to retain near-axis directions.
    product = 12. * small * (1. - small)
    trapezoid = target * product / (1. + torch.sqrt(1. + product * target.square()))
    # In the triangular corner the equation is quadratic in sqrt(s).
    # Switch branches at s=2*small, where the two moment formulae agree.
    scale = torch.sqrt(2. * small) / 3.
    offset = .5 * (1. - target)
    denominator = offset + torch.sqrt(offset.square() + 4. * target * scale.square())
    triangle = (2. * scale / denominator.clamp_min(torch.finfo(f.dtype).tiny)).square()
    slope = torch.where(trapezoid <= 2. * small, trapezoid, triangle).clamp(0., 1.)
    one = torch.ones_like(f)
    normal = -m.sign()*torch.stack((torch.where(x>=y,one,slope),torch.where(x>=y,slope,one)),dim=-1)
    usable = (small>0.) & (x.maximum(y)>8*torch.finfo(f.dtype).eps)
    return torch.nn.functional.normalize(torch.where(usable[...,None],normal,backup),dim=-1)


def centroid_band_normal(fraction, moments, fallback, *, periodic=False):
    """Fit a band normal perpendicular to the local line of occupied centroids.

    A weighted orthogonal regression uses the area and centred first moment of
    each nonempty cell in a 3 x 3 stencil. Coordinates are in cell units.
    Outside-domain cells carry zero weight unless periodic wrapping is requested.
    Return a unit normal and a mask
    identifying stencils with a resolved principal direction.
    """
    normal, resolved, _ = _centroid_band_fit(fraction, moments, fallback, periodic=periodic)
    return normal, resolved


def _centroid_band_fit(fraction, moments, fallback, *, periodic):
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape, 2) or fallback.shape != moments.shape:
        raise ValueError("supply a 2-D fraction and two moment/normal components per cell")
    f = fraction.to(torch.float64)
    m = moments.to(f)
    backup = fallback.to(f)
    if not torch.isfinite(m).all() or not torch.isfinite(backup).all() or (backup.abs().amax(-1) == 0.).any():
        raise ValueError("moments and fallback normals must be finite with nonzero fallback normals")

    def patch(values):
        mode = "circular" if periodic else "constant"
        padded = torch.nn.functional.pad(values[None, None], (1, 1, 1, 1), mode=mode)[0, 0]
        return padded.unfold(0, 3, 1).unfold(1, 3, 1)

    weight = patch(f)
    offsets = torch.arange(-1, 2, dtype=f.dtype, device=f.device)
    denominator = torch.where(f > 0., f, 1.)
    x = patch(m[..., 0]/denominator) + offsets
    y = patch(m[..., 1]/denominator) + offsets[:, None]
    total = weight.sum(dim=(-1, -2), keepdim=True)
    weight = weight / torch.where(total > 0., total, 1.)
    x = x - (weight*x).sum(dim=(-1, -2), keepdim=True)
    y = y - (weight*y).sum(dim=(-1, -2), keepdim=True)
    xx = (weight*x.square()).sum(dim=(-1, -2))
    yy = (weight*y.square()).sum(dim=(-1, -2))
    xy = (weight*x*y).sum(dim=(-1, -2))
    angle = .5*torch.atan2(2.*xy, xx-yy)
    gap = torch.hypot(xx-yy, 2.*xy)
    trace = xx+yy
    resolved = gap > 64*torch.finfo(f.dtype).eps*trace
    anisotropy = (gap/torch.where(trace > 0., trace, 1.)).clamp(0., 1.)
    normal = torch.stack((-angle.sin(), angle.cos()), dim=-1)
    return torch.where(resolved[..., None], normal, torch.nn.functional.normalize(backup, dim=-1)), resolved, anisotropy


def estimate_band_normal(fraction, moments, *, periodic=False, tolerance=1.e-8, local_tangent=False):
    """Estimate straight-band normals from complete cross sections of a 7×7 patch.

    Moments are relative to each cell centre, in unit-cell coordinates. Return
    the normal and a mask of successful fits. A zero normal marks an unresolved
    cell. With local_tangent, estimate the tangent of a curved centreline
    from the central section and its two nearest complete neighbours. The
    central section then sets the width. The tolerance controls relative section-area variation and absolute
    centroid deviations in cells. Nonperiodic boundary patches are excluded.
    """
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape,2):
        raise ValueError("supply a 2-D fraction field and two first moments per cell")
    if not math.isfinite(tolerance) or tolerance <= 0. or not bool(torch.isfinite(moments).all()):
        raise ValueError("supply finite moments and a finite positive tolerance")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype,device=f.device)
    shifts = torch.arange(-3,4,dtype=f.dtype,device=f.device)
    def patches(a):
        if periodic:
            y = torch.arange(-3,f.shape[0]+3,device=f.device) % f.shape[0]
            x = torch.arange(-3,f.shape[1]+3,device=f.device) % f.shape[1]
            a = a.index_select(0,y).index_select(1,x)
        else:
            a = torch.nn.functional.pad(a,(3,3,3,3))
        return a.unfold(0,7,1).unfold(1,7,1)

    mass = patches(f)
    mx,my = patches(m[...,0]),patches(m[...,1])
    def section_fit(vol, along, across):
        total = vol.sum(dim=-2)
        valid = (total > 1.e-12) & (vol[...,0,:] <= 1.e-12) & (vol[...,-1,:] <= 1.e-12)
        denom = total.clamp_min(1.e-30)
        x = shifts + along.sum(dim=-2)/denom
        y = (vol*shifts[:,None]+across).sum(dim=-2)/denom
        count = valid.sum(dim=-1,keepdim=True).clamp_min(1)
        def mean(value):
            return torch.where(valid,value,0.).sum(dim=-1,keepdim=True)/count
        dx,dy = x-mean(x),y-mean(y)
        spread = mean(dx.square())
        slope = mean(dx*dy)/spread.clamp_min(1.e-30)
        max_error = torch.where(valid,(dy-slope*dx).abs(),0.).amax(dim=-1)
        mass_error = torch.where(valid,(total-mean(total)).abs(),0.).amax(dim=-1)
        ok = ((count[...,0] >= 2) & (spread[...,0] > .1) & (max_error <= tolerance)
              & (mass_error <= tolerance*mean(total)[...,0]))
        intercept = mean(y-slope*x)[...,0]
        thickness = mean(total)[...,0]
        if local_tangent:
            # Differentiate the quadratic interpolant at the centroid of the
            # middle section. This allows both section mass and slope to vary.
            idx = torch.arange(7,device=f.device)
            left = torch.where(valid & (idx < 3),idx,0).amax(dim=-1,keepdim=True)
            right = torch.where(valid & (idx > 3),idx,6).amin(dim=-1,keepdim=True)
            x0,y0 = x[...,3:4],y[...,3:4]
            dl = x0-x.gather(-1,left)
            dr = x.gather(-1,right)-x0
            sl = (y0-y.gather(-1,left))/dl.clamp_min(1.e-30)
            sr = (y.gather(-1,right)-y0)/dr.clamp_min(1.e-30)
            slope = (sl*dr+sr*dl)/(dl+dr).clamp_min(1.e-30)
            ok = valid[...,3] & valid[...,:3].any(-1) & valid[...,4:].any(-1)
            ok &= (dl[...,0] > .1) & (dr[...,0] > .1)
            intercept = (y0-slope*x0)[...,0]
            thickness = total[...,3]
            spread = torch.minimum(dl,dr)
        # Check that the fitted strip actually explains the central cell.
        # In this frame the complete vertical section length is mean(total).
        a = -slope[...,0]
        b = torch.ones_like(a)
        offset = intercept + .5*(a+b)
        half = .5*thickness
        low = cut_area(a,b,offset-half)
        high = cut_area(a,b,offset+half)
        direction = torch.stack((a,b),dim=-1)
        expected = cut_centered_moments(high,direction)-cut_centered_moments(low,direction)
        local = torch.stack((along[...,3,3],across[...,3,3]),dim=-1)
        ok &= ((high-low-f).abs() <= tolerance) & ((expected-local).abs().amax(dim=-1) <= tolerance)
        return slope[...,0],torch.where(ok,spread[...,0],-1.)

    sy,qx = section_fit(mass,mx,my)
    sx,qy = section_fit(mass.transpose(-2,-1),my.transpose(-2,-1),mx.transpose(-2,-1))
    one = torch.ones_like(f)
    normal = torch.where((qx >= qy)[...,None],torch.stack((-sy,one),dim=-1),torch.stack((one,-sx),dim=-1))
    resolved = (qx.maximum(qy) >= 0.) & (f > 1.e-12) & (f < 1.-1.e-12)
    if not periodic:
        interior = torch.zeros_like(resolved)
        interior[3:-3,3:-3] = True
        resolved = resolved & interior
    return torch.where(resolved[...,None],torch.nn.functional.normalize(normal,dim=-1),0.),resolved


def band_plane_constants(fraction, normal, projected_moment):
    """Fit a parallel band to its cell area and normal first moment.

    Return lower and upper offsets for the supplied normal in unit-cell
    coordinates. The supplied moment is the integral over the band of
    (x - cell centre) projected onto the *unit* normal, without division by
    area. A pure empty cell returns a zero-width band at the lower corner.
    """
    validate_alpha(fraction)
    if normal.shape != (*fraction.shape, 2) or projected_moment.shape != fraction.shape:
        raise ValueError("supply one normal and one projected first moment per fraction")
    f = fraction.to(torch.float64)
    n = normal.to(dtype=torch.float64, device=f.device)
    target = projected_moment.to(dtype=torch.float64, device=f.device)
    if not bool(torch.isfinite(target).all()):
        raise ValueError("the projected moment must be finite")
    # The validation in cut_centered_moments also rejects zero or nonfinite normals.
    minimum_moment = cut_centered_moments(f, n)
    unit = torch.nn.functional.normalize(n / n.abs().amax(dim=-1,keepdim=True),dim=-1)
    minimum = (minimum_moment*unit).sum(dim=-1)
    tolerance = 32*torch.finfo(f.dtype).eps
    if bool(((target < minimum-tolerance) | (target > -minimum+tolerance)).any()):
        raise ValueError("projected moment is outside the attainable range for this fraction")

    # beta is the area below the lower plane. Keeping the upper cumulative
    # area at beta+f preserves f throughout bisection. Moving beta to the
    # right strictly increases the projected moment for a mixed cell.
    lo, hi = torch.zeros_like(f), 1.-f
    for _ in range(54):
        beta = .5*(lo+hi)
        lower = cut_centered_moments(beta, n)
        upper = cut_centered_moments((beta+f).clamp_max(1.), n)
        below = ((upper-lower)*unit).sum(dim=-1) < target
        lo = torch.where(below, beta, lo)
        hi = torch.where(below, hi, beta)
    beta = .5*(lo+hi)
    # At a corner a roundoff-sized area has a square-root-sized cut depth.
    # Snap a moment indistinguishable from the one-plane limit to that limit.
    endpoint_tol = 8*torch.finfo(f.dtype).eps*f
    beta = torch.where(target <= minimum+endpoint_tol, 0.,
                       torch.where(target >= -minimum-endpoint_tol, 1.-f, beta))
    beta = torch.where(f == 0., 0., beta)
    return plane_constant(beta,n,eps=0.), plane_constant((beta+f).clamp_max(1.),n,eps=0.)


def _quadratic_roots(a, b, c, missing):
    """Real roots of a quadratic or linear field, using the given endpoint for absent roots."""
    disc = b.square()-4*a*c
    # A signed radical avoids cancellation. Recover the second root from the product.
    q = -.5*(b + torch.copysign(disc.clamp_min(0.).sqrt(), b))
    curved = (a != 0.) & (disc >= 0.)
    linear = -c / torch.where(b != 0., b, 1.)
    first = torch.where(curved, q / torch.where(a != 0., a, 1.),
                        torch.where((a == 0.) & (b != 0.), linear, missing))
    second = torch.where(curved & (q != 0.), c / torch.where(q != 0., q, 1.), missing)
    return first, second


def _clipped_quadratic_integrals(offset, slope, quadratic):
    """Area, centered moments and d(area)/d(offset) of a clipped height graph."""
    def crossings(level):
        return _quadratic_roots(quadratic, slope, offset - quadratic / 12 - level, .5)

    edge = torch.full_like(offset, .5)
    breaks = torch.stack((-edge, *crossings(0.), *crossings(1.), edge), -1).clamp(-.5, .5).sort().values
    half = breaks.diff(dim=-1) / 2
    mid = (breaks[..., 1:] + breaks[..., :-1]) / 2
    # Three Gauss nodes integrate H² (degree four) exactly on each piece.
    nodes = offset.new_tensor([-(3/5)**.5, 0., (3/5)**.5])
    x = mid[..., None] + half[..., None] * nodes
    height = (offset[:, None, None] + slope[:, None, None]*x +
              quadratic[:, None, None]*(x.square() - 1/12)).clamp(0., 1.)
    weights = half[..., None] * offset.new_tensor([5/9, 8/9, 5/9])
    area = (weights * height).sum((-2, -1))
    moment = torch.stack(((weights*x*height).sum((-2, -1)),
                          (weights*height*(height - 1)).sum((-2, -1))/2), -1)
    derivative = (half * ((height[..., 1] > 0) & (height[..., 1] < 1))).sum(-1) * 2
    return area, moment, derivative


def _fit_clipped_height(area, offset, slope, quadratic):
    """Shift a clipped quadratic vertically until its cell area matches the input."""
    variation = slope.abs()/2 + quadratic.abs()/6
    lower, upper = -variation, 1 + variation
    offset = offset.clamp(lower, upper)
    tolerance = 8 * torch.finfo(area.dtype).eps
    for _ in range(48):
        predicted, moments, derivative = _clipped_quadratic_integrals(offset, slope, quadratic)
        residual = predicted - area
        converged = residual.abs() <= tolerance
        if bool(converged.all()):
            break
        lower = torch.where(residual < 0, offset, lower)
        upper = torch.where(residual > 0, offset, upper)
        trial = offset - residual / torch.where(derivative > 0, derivative, 1.)
        inside = (derivative > 0) & (trial > lower) & (trial < upper)
        offset = torch.where(converged, offset, torch.where(inside, trial, (lower + upper)/2))
    return moments, converged


def parabolic_height_moments(fraction: torch.Tensor, *, clip_faces: bool = False) -> tuple[torch.Tensor, torch.Tensor]:
    """Centered unit-cell moments of a reconstructed quadratic height graph.

    Fit three column integrals on a 5-by-3 stencil. The validity mask
    excludes boundaries and folded profiles. With clip_faces, intersect graphs
    crossing cell faces with the cell and match its measured volume. Unresolved
    cells have zero output and require a separate donor fit.
    """
    f = validate_alpha(fraction, "fraction").to(torch.float64)
    if f.ndim != 2:
        raise ValueError("parabolic height moments require a 2-D fraction field")

    def vertical(field):
        moments = field.new_zeros((*field.shape, 2))
        slope_size = torch.full_like(field, torch.inf)
        if field.shape[0] < 5 or field.shape[1] < 3:
            return moments, slope_size
        patch = field.unfold(0, 5, 1).unfold(1, 3, 1)
        # Orient the vertical coordinate so occupied material lies below the graph.
        below = patch[..., 0, 1] > patch[..., -1, 1]
        columns = torch.where(below[..., None, None], patch, patch.flip(-2))
        heights = columns.sum(dim=-2)
        left, centre, right = heights.unbind(-1)
        slope = (right - left) * 0.5
        quadratic = (left + right) * 0.5 - centre
        area = columns[..., 2, 1]
        graph = ((area > 0) & (area < 1)
                 & (columns[..., 0, :] == 1).all(-1) & (columns[..., -1, :] == 0).all(-1)
                 & (columns[..., 1:, :] <= columns[..., :-1, :]).all(-1).all(-1))
        valid = graph & (columns[..., 1, 1] == 1) & (columns[..., 3, 1] == 0)
        # H(x) = area + slope*x + quadratic*(x² - 1/12), -1/2 <= x <= 1/2.
        endpoint = area + quadratic / 6
        vertex = (-slope / (2 * torch.where(quadratic != 0, quadratic, 1))).clamp(-0.5, 0.5)
        interior = area + slope * vertex + quadratic * (vertex.square() - 1/12)
        valid &= ((endpoint - slope.abs()/2 >= 0) & (endpoint + slope.abs()/2 <= 1)
                  & (interior >= 0) & (interior <= 1))
        vertical_moment = (area.square() - area + slope.square()/12 + quadratic.square()/180) / 2
        fitted = torch.stack((slope/12, torch.where(below, vertical_moment, -vertical_moment)), dim=-1)
        if clip_faces:
            cut = graph & ~valid
            if bool(cut.any()):
                clipped, converged = _fit_clipped_height(area[cut], centre[cut] - 2,
                                                          slope[cut], quadratic[cut])
                clipped[:, 1] = torch.where(below[cut], clipped[:, 1], -clipped[:, 1])
                fitted[cut] = clipped
                valid[cut] = converged
        moments[2:-2, 1:-1] = torch.where(valid[..., None], fitted, 0.)
        slope_size[2:-2, 1:-1] = torch.where(valid, slope.abs(), torch.inf)
        return moments, slope_size

    along_y, slope_y = vertical(f)
    along_x, slope_x = vertical(f.T)
    along_x, slope_x = along_x.transpose(0, 1).flip(-1), slope_x.T
    selected = torch.where((slope_x < slope_y)[..., None], along_x, along_y)
    # Equal slopes have no preferred coordinate axis.
    selected = torch.where((slope_x == slope_y)[..., None], (along_x + along_y)/2, selected)
    return selected, torch.isfinite(torch.minimum(slope_x, slope_y))


def _stencil_residual(fractions, patches, candidates):
    offset = plane_constant(fractions[:, None], candidates)
    nx, ny = candidates.unbind(dim=2)
    shifts = torch.arange(-1, 2, dtype=fractions.dtype, device=fractions.device)
    local = offset[..., None, None] - nx[..., None, None]*shifts - ny[..., None, None]*shifts[:, None]
    return cut_area(nx[..., None, None], ny[..., None, None], local) - patches[:, None]


def _absolute_fit_step(residual, derivative):
    """Minimize the linearized absolute volume residual by a weighted median."""
    slope = derivative.flatten(1)
    weights = slope.abs()
    active = weights > 0.
    roots = -residual.flatten(1) / torch.where(active, slope, 1.)
    roots, order = roots.sort(dim=1)
    ordered = weights.gather(1, order)
    cumulative = ordered.cumsum(dim=1)
    half = cumulative[:, -1:] * .5
    # Choose the midpoint if the entire interval between two roots minimizes
    # the objective. Zero-slope terms do not constrain the increment.
    # The slopes come from finite differences. Equal half-weights can differ
    # in their last digits under reflection or a phase swap.
    tolerance = half * math.sqrt(torch.finfo(weights.dtype).eps)
    left = (cumulative < half - tolerance).sum(dim=1, keepdim=True)
    right = (cumulative <= half + tolerance).sum(dim=1, keepdim=True).clamp_max(roots.shape[1]-1)
    mid = .5 * (roots.gather(1, left) + roots.gather(1, right))
    return torch.where(half > 0., mid, 0.).squeeze(1)


def _refine_volume_fit(fractions, patches, normal, *, absolute_residual=False):
    """Minimize the 3x3 volume residual locally in the plane-normal angle."""
    angle = torch.atan2(normal[:, 1], normal[:, 0])
    probe = fractions.new_tensor([-1.e-5, 1.e-5])
    scales = fractions.new_tensor([0., .5, 1.])
    for _ in range(4):
        neighbours = angle[:, None] + probe
        sampled = torch.stack((neighbours.cos(), neighbours.sin()), dim=-1)
        residual = _stencil_residual(fractions, patches, normal[:, None])[:, 0]
        plus_minus = _stencil_residual(fractions, patches, sampled)
        derivative = (plus_minus[:, 1] - plus_minus[:, 0])/(probe[1]-probe[0])
        if absolute_residual:
            direction = _absolute_fit_step(residual, derivative)
        else:
            curvature = derivative.square().sum(dim=(-1, -2))
            direction = -(residual*derivative).sum(dim=(-1, -2))/curvature.clamp_min(1.e-20)
        trials = angle[:, None] + direction.clamp(-.4, .4)[:, None]*scales
        candidates = torch.stack((trials.cos(), trials.sin()), dim=-1)
        candidates[:, 0] = normal
        trial_residual = _stencil_residual(fractions, patches, candidates)
        error = (trial_residual.abs() if absolute_residual else trial_residual.square()).sum(dim=(-1, -2))
        if absolute_residual:
            tolerance = 256 * torch.finfo(error.dtype).eps
            best = (error <= error.amin(dim=1, keepdim=True) + tolerance).long().argmax(dim=1)
        else:
            best = error.argmin(dim=1)
        index = torch.arange(len(best), device=fractions.device)
        angle, normal = trials[index, best], candidates[index, best]
    return normal


def _elvira_normal(alpha, refine=False, *, absolute_residual=False):
    """Fit line cuts to a 3x3 stencil in unit-cell coordinates.

    Column and row sums supply forward, backward and centred slope candidates
    (Pilliod & Puckett, JCP 199, 2004). Include the Youngs estimate as a
    fallback when no single line describes the neighbourhood well.
    """
    youngs = youngs_normal(alpha)
    active = (alpha > _EPS) & (alpha < 1.0 - _EPS)
    if not active.any():
        return youngs
    patches = _pad_replicate(alpha).unfold(0, 3, 1).unfold(1, 3, 1)[active]
    initial = youngs[active]

    def slopes(heights):
        left, middle, right = heights.unbind(dim=1)
        return torch.stack((middle-left, 0.5*(right-left), right-middle), dim=1)

    col_slope = slopes(patches.sum(dim=1))
    row_slope = slopes(patches.sum(dim=2))
    sign_x = torch.where(initial[:, :1] < 0, -1., 1.).expand_as(row_slope)
    sign_y = torch.where(initial[:, 1:] < 0, -1., 1.).expand_as(col_slope)
    candidates = torch.cat((initial[:, None, :], torch.stack((-col_slope, sign_y), dim=2),
                            torch.stack((sign_x, -row_slope), dim=2)), dim=1)
    candidates = candidates / candidates.norm(dim=2, keepdim=True)
    fractions = alpha[active]
    residual = _stencil_residual(fractions, patches, candidates)
    error = (residual.abs() if absolute_residual else residual.square()).sum(dim=(-1, -2))
    # At a reflection-symmetric unresolved interface two distinct slopes
    # may have indistinguishable 3x3 residuals. Preserve that symmetry when
    # roundoff perturbs the squared residual instead of switching slopes.
    minimum = error.amin(dim=1, keepdim=True)
    residual_tol = 256.*torch.finfo(error.dtype).eps
    tolerance = residual_tol if absolute_residual else residual_tol*(minimum.sqrt() + residual_tol)
    tied = error <= minimum + tolerance
    mean = (candidates*tied.unsqueeze(-1)).sum(dim=1)
    magnitude = mean.norm(dim=1, keepdim=True)
    fitted = torch.where(magnitude > residual_tol, mean/magnitude.clamp_min(residual_tol), initial)
    best = error.argmin(dim=1)
    selected = candidates[torch.arange(len(best), device=alpha.device), best]
    result = youngs.clone()
    normal = torch.where((tied.sum(dim=1) > 1)[:, None], fitted, selected)
    if refine:
        normal = _refine_volume_fit(fractions, patches, normal, absolute_residual=absolute_residual)
    if refine and absolute_residual:
        # A single reflection plane with a resolved axial gradient identifies
        # an axial normal. The candidate sign of a zero transverse gradient
        # otherwise selects one of two equally valid, mirrored orientations.
        symmetric_x = (patches[:, :, 0]-patches[:, :, 2]).abs().amax(dim=1) <= residual_tol
        symmetric_y = (patches[:, 0, :]-patches[:, 2, :]).abs().amax(dim=1) <= residual_tol
        axial_x = symmetric_y & ~symmetric_x & (initial[:, 0].abs() > .5)
        axial_y = symmetric_x & ~symmetric_y & (initial[:, 1].abs() > .5)
        axis = torch.stack((torch.where(axial_x, initial[:, 0].sign(), 0.),
                            torch.where(axial_y, initial[:, 1].sign(), 0.)), dim=1)
        normal = torch.where((axial_x | axial_y)[:, None], axis, normal)
    result[active] = normal
    return result


@capability('fvm.freesurface.plic_geometry',
            kind='free_surface',
            maturity='mature',
            test_path='tests/test_vof_plic_interface.py',
            wired=True,
            tested=True,
            verified=True,
            evidence={
             'grade': 'CONSERVATION',
             'max_error_pct': 0.0,
             'reference': 'algebraic identity A(n, c(alpha)) == alpha (exact cut area)',
             'band_script': 'scripts/m23215_error_bands.py',
         })
def reconstruct(
    alpha: torch.Tensor, dx: float = 1.0, dy: float = 1.0, *, method: str = "youngs",
    plane_tolerance: float = _EPS,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return unit-cell plane coefficients for the liquid volume fraction.

    The plane uses coordinates (x/dx, y/dy) relative to the cell origin.
    Divide the two normal components by dx and dy and renormalize to obtain
    a physical unit normal. ELVIRA and LVIRA fit cell volumes in this same frame.
    elvira_l1 ranks candidates by absolute fraction residual. lvira_l1 then
    refines the angle locally with the same absolute-residual objective.
    """
    if not (math.isfinite(dx) and dx > 0 and math.isfinite(dy) and dy > 0):
        raise ValueError("cell spacings must be finite and positive")
    validate_alpha(alpha, "alpha")
    if method in ("elvira", "lvira", "elvira_l1", "lvira_l1"):
        n = _elvira_normal(alpha.to(torch.float64), refine=method in ("lvira", "lvira_l1"),
                           absolute_residual=method in ("elvira_l1", "lvira_l1"))
    elif method == "youngs":
        # In unit-cell coordinates, the chain-rule factors dx and dy
        # cancel the physical gradient's inverse spacings componentwise.
        n = youngs_normal(alpha)
    else:
        raise ValueError(f"unknown PLIC reconstruction {method!r}")
    return n, plane_constant(alpha, n, eps=plane_tolerance)


def reconstruct_gas_moments(alpha: torch.Tensor, *, method: str = "youngs") -> torch.Tensor:
    """Integrate centered (x, y) over gas in each unit cell given liquid fractions.

    The height methods fit a local parabola. Cells without a valid height
    stencil use Youngs PLIC. Pure cells have zero centered first moment.
    """
    if method in ("height_quadratic", "height_clipped"):
        fitted, valid = parabolic_height_moments(1. - alpha, clip_faces=method == "height_clipped")
        return torch.where(valid[..., None], fitted, reconstruct_gas_moments(alpha))
    normal, _ = reconstruct(alpha, method=method, plane_tolerance=0.)
    # Integrating centered coordinates over both phases gives zero.
    return -cut_centered_moments(alpha, normal)


def shared_gas_apertures(alpha, normal, cut):
    """Common gas length on each interior x and y face, divided by face length.

    Each incident unit-cell PLIC represents liquid by n·x <= cut. The
    intersection of its two gas traces has positive length for a shared
    open passage. Contact only at a point has zero aperture.
    """
    return _shared_phase_apertures(1.-alpha,normal,cut,None)


def shared_band_apertures(fraction, normal, lower, upper):
    """Common occupied fraction on interior faces of adjacent parallel bands."""
    if upper.shape != fraction.shape or bool((upper < lower).any()):
        raise ValueError("upper band offsets must match the grid and bound the lower offsets")
    return _shared_phase_apertures(fraction,normal,lower,upper)


def _phase_face_traces(fraction, normal, lower_cut, upper_cut):
    if fraction.ndim != 2 or lower_cut.shape != fraction.shape or normal.shape != (*fraction.shape, 2):
        raise ValueError("expected cell fractions and matching 2-D PLIC planes")

    def interval(tangent, offset):
        root = (offset / torch.where(tangent != 0., tangent, 1.)).clamp(0., 1.)
        lo = torch.where(tangent > 0., root, 0.)
        hi = torch.where(tangent < 0., root, 1.)
        outside = offset >= 0. if upper_cut is None else offset > 0.
        return lo, torch.where((tangent == 0.) & outside, 0., hi)

    def trace(tangent, position):
        lo, hi = interval(tangent, lower_cut-position)
        if upper_cut is not None:
            ulo, uhi = interval(-tangent, position-upper_cut)
            lo, hi = lo.maximum(ulo), hi.minimum(uhi)
        lo = torch.where(fraction >= 1., 0., lo)
        hi = torch.where(fraction >= 1., 1., hi)
        return lo, torch.where(fraction <= 0., 0., hi)

    nx, ny = normal.unbind(-1)
    return trace(ny, 0.), trace(ny, nx), trace(nx, 0.), trace(nx, ny)


def _common_trace(first, second, dim):
    size = first[0].shape[dim] - 1
    lo = first[0].narrow(dim, 0, size).maximum(second[0].narrow(dim, 1, size))
    hi = first[1].narrow(dim, 0, size).minimum(second[1].narrow(dim, 1, size))
    return (hi-lo).clamp_min(0.)


def _shared_phase_apertures(fraction, normal, lower_cut, upper_cut):
    left, right, bottom, top = _phase_face_traces(fraction, normal, lower_cut, upper_cut)
    return _common_trace(right, left, 1), _common_trace(top, bottom, 0)


def gas_interface_perimeter(alpha, normal, cut, dx, dy):
    """Return (in-cell facet length, internal face mismatch length) in physical units.

    Their sum is the boundary length of the reconstructed gas inside the open
    rectangular domain. Wall contact is excluded. Each mixed cell contains
    a single straight interface in local unit-cell coordinates.
    """
    if dx <= 0 or dy <= 0:
        raise ValueError("cell dimensions must be positive")
    # A cut pinned to a bracket endpoint leaves one full-dimensional phase.
    gas = torch.where(cut <= normal.clamp_max(0.).sum(-1), 1., 1.-alpha)
    gas = torch.where(cut >= normal.clamp_min(0.).sum(-1), 0., gas)
    faces = _phase_face_traces(gas, normal, cut, None)
    left, right, bottom, top = [(hi-lo).clamp_min(0.) for lo,hi in faces]
    # The outward normals of a closed polygon, weighted by edge length, sum
    # to zero. The four face traces give the normal vector of the missing cut.
    facets = torch.hypot((right-left)*dy, (top-bottom)*dx).sum()
    common_x = _common_trace(faces[1], faces[0], 1)
    common_y = _common_trace(faces[3], faces[2], 0)
    mismatch_x = ((right[:, :-1]-common_x) + (left[:, 1:]-common_x)).sum()
    mismatch_y = ((top[:-1]-common_y) + (bottom[1:]-common_y)).sum()
    return facets, dy*mismatch_x + dx*mismatch_y


def _triangle_gas_fraction(a, b, c, offset):
    """Fraction above the PLIC cut in a triangle given its three vertex projections."""
    low, middle, high = torch.stack((a, b, c)).sort(dim=0).values.unbind()
    span = high - low
    def ratio(value, width):
        return (value / torch.where(width > 0., width, 1.)).clamp(0., 1.)

    # A linear cut next to either extreme vertex encloses a similar triangle.
    above = ratio(high - offset, span) * ratio(high - offset, high - middle)
    below = ratio(offset - low, span) * ratio(offset - low, middle - low)
    fraction = torch.where(offset < middle, 1. - below, above)
    return torch.where(offset < low, 1., torch.where(offset >= high, 0., fraction))


def gas_area_in_trapezoid(bottom_left, bottom_right, top_left, top_right, bottom, top,
                          nx, ny, offset):
    """Area above the PLIC cut in a horizontal-sided trapezoid in unit-cell coordinates.

    The first four arguments are x coordinates. Triangulate along the diagonal
    from bottom left to top right, and integrate the linear cut on each triangle.
    """
    a = nx*bottom_left + ny*bottom
    b = nx*bottom_right + ny*bottom
    c = nx*top_right + ny*top
    d = nx*top_left + ny*top
    lower = (bottom_right-bottom_left)*_triangle_gas_fraction(a, b, c, offset)
    upper = (top_right-top_left)*_triangle_gas_fraction(a, c, d, offset)
    return .5*(top-bottom)*(lower+upper)


def common_gas_fraction(alpha, other, *, reconstruction="youngs", other_reconstruction=None):
    """Intersection of two reconstructed gas regions per cell on the same grid."""
    if alpha.shape != other.shape or alpha.device != other.device:
        raise ValueError("both liquid fractions must be on the same grid and device")
    normal, offset = reconstruct(alpha, method=reconstruction, plane_tolerance=0.)
    other_normal, other_cut = reconstruct(other, method=other_reconstruction or reconstruction,
                                          plane_tolerance=0.)
    return _common_reconstructed_gas(alpha, normal, offset, other, other_normal, other_cut)


def restrict_centered_moments(fraction, moments, refinement):
    """Conservatively restrict occupied fraction and centred moments to parent cells.

    Components are integrals of (x−1/2, y−1/2) over the occupied region of
    each unit cell. Refinement is (children along y, children along x).
    """
    validate_alpha(fraction)
    ry, rx = refinement
    if (fraction.ndim != 2 or moments.shape != (*fraction.shape, 2)
            or fraction.device != moments.device or not torch.isfinite(moments).all()):
        raise ValueError("supply two finite moment components per cell on the same grid")
    if any(type(r) is not int or r < 1 for r in (ry, rx)) or fraction.shape[0] % ry or fraction.shape[1] % rx:
        raise ValueError("refinement factors must divide the fine grid")
    ny, nx = fraction.shape[0]//ry, fraction.shape[1]//rx
    blocks = fraction.to(torch.float64).reshape(ny, ry, nx, rx)
    mx, my = moments.to(torch.float64).reshape(ny, ry, nx, rx, 2).unbind(-1)
    x = (torch.arange(rx, dtype=blocks.dtype, device=blocks.device) + .5)/rx - .5
    y = (torch.arange(ry, dtype=blocks.dtype, device=blocks.device) + .5)/ry - .5
    mx = (mx/rx + blocks*x).mean(dim=(1, 3))
    my = (my/ry + blocks*y[None, :, None, None]).mean(dim=(1, 3))
    return blocks.mean(dim=(1, 3)), torch.stack((mx, my), dim=-1)


def fit_nested_band_moments(fine_fraction, normal):
    """Estimate parent first moments for parallel sheets with supplied normals.

    Each parent normal is expressed in unit parent-cell coordinates. Fractions
    are on a nested uniform rectangular mesh. Candidates use a child fraction
    to place one boundary and the parent area to place the opposite boundary.
    Select the smallest mean squared child-fraction residual. Return the parent
    area, centred first moments and child-fraction RMS residual. A zero residual
    need not uniquely determine the sheet when child areas are underresolved.
    """
    validate_alpha(fine_fraction)
    if fine_fraction.ndim != 2 or normal.ndim != 3 or normal.shape[-1] != 2:
        raise ValueError("expected fine fractions and two normal components per parent cell")
    ny, nx = normal.shape[:2]
    fy, fx = fine_fraction.shape
    if not (ny and nx and fy and fx) or fy % ny or fx % nx:
        raise ValueError("fine dimensions must be positive integer multiples of the parent grid")
    f = fine_fraction.to(torch.float64)
    n = normal.to(device=f.device, dtype=f.dtype)
    norm = n.abs().amax(-1, keepdim=True)
    if not bool(torch.isfinite(norm).all() and (norm > 0.).all()):
        raise ValueError("parent normals must be finite and nonzero")
    # A pair of parallel cuts is unchanged by normal reversal. Canonicalize
    # its sign so underdetermined cells also use the same candidate order.
    dominant = n.gather(-1, n.abs().argmax(-1, keepdim=True))
    n = n / dominant
    ry, rx = fy // ny, fx // nx
    child = f.reshape(ny, ry, nx, rx).permute(0, 2, 1, 3).reshape(ny, nx, ry*rx)
    area = child.mean(-1)
    j, i = torch.meshgrid(torch.arange(ry, device=f.device), torch.arange(rx, device=f.device), indexing="ij")
    child_n = n / n.new_tensor((rx, ry))
    ax, ay = child_n.unbind(-1)
    offsets = ax[..., None]*i.flatten() + ay[..., None]*j.flatten()
    ax, ay = ax[..., None], ay[..., None]

    def residual(lower_mass):
        low = plane_constant(lower_mass, n, eps=0.)[..., None] - offsets
        high = plane_constant((lower_mass+area).clamp_max(1.), n, eps=0.)[..., None] - offsets
        return ((cut_area(ax, ay, high) - cut_area(ax, ay, low) - child)**2).mean(-1)

    # For ambiguous data start with the band centred in cumulative area.
    best = .5*(1.-area)
    best_error = residual(best)
    for upper_boundary in (False, True):
        # In a child crossed by a single boundary, its occupied fraction is
        # either the lower half-plane area or its complement.
        local = plane_constant(child if upper_boundary else 1.-child, child_n[..., None, :], eps=0.)
        cumulative = cut_area(n[..., 0, None], n[..., 1, None], local + offsets)
        candidates = cumulative - area[..., None] if upper_boundary else cumulative
        for candidate in candidates.unbind(-1):
            candidate = torch.minimum(candidate.clamp_min(0.), 1.-area)
            error = residual(candidate)
            improved = error < best_error
            best = torch.where(improved, candidate, best)
            best_error = torch.minimum(error, best_error)
    moment = cut_centered_moments((best+area).clamp_max(1.), n) - cut_centered_moments(best, n)
    return area, moment, best_error.sqrt()


def nested_common_gas_fraction(coarse, fine, *, reconstruction="youngs", fine_reconstruction=None,
                               coarse_gas_moments=None):
    """Area of both reconstructed gas regions in units of each coarse cell.

    The grids share their physical domain, axis orientation and boundary faces.
    Each coarse cell must contain an integer number of fine cells in each axis.
    Reconstruction uses the native stencil of each field. Optional centred
    gas moments orient the parent planes at fixed parent volumes.
    """
    ry, rx = _nested_refinement(coarse, fine)
    normal, offset = reconstruct(coarse, method=reconstruction, plane_tolerance=0.)
    if coarse_gas_moments is not None:
        normal = moment_aligned_normal(coarse, -coarse_gas_moments, normal)
        offset = plane_constant(coarse, normal, eps=0.)
    fine_normal, fine_cut = reconstruct(fine, method=fine_reconstruction or reconstruction, plane_tolerance=0.)
    return _intersect_nested_plane(coarse, normal, offset, fine, fine_normal, fine_cut, ry, rx)


def nested_band_gas_fraction(gas, normal, projected_moment, fine_liquid, *, fine_reconstruction="youngs"):
    """Intersect an area/moment-fitted parent gas band with native fine PLIC gas.

    The supplied moment is the centred gas integral projected on the unit
    band normal. Return the common gas area as a fraction of each parent.
    """
    ry, rx = _nested_refinement(gas, fine_liquid)
    lower, upper = band_plane_constants(gas, normal, projected_moment)
    normal = normal.to(device=gas.device, dtype=torch.float64)
    fine_normal, fine_cut = reconstruct(fine_liquid, method=fine_reconstruction, plane_tolerance=0.)
    areas = []
    for cut in (lower, upper):
        below = cut_area(*normal.unbind(-1), cut)
        areas.append(_intersect_nested_plane(below, normal, cut, fine_liquid, fine_normal, fine_cut, ry, rx))
    return (areas[0] - areas[1]).clamp_min(0.)


def _nested_refinement(coarse, fine):
    if coarse.ndim != 2 or fine.ndim != 2 or coarse.device != fine.device or min(*coarse.shape, *fine.shape) < 1:
        raise ValueError("expected two nonempty aligned two-dimensional grids on one device")
    ny, nx = coarse.shape
    ry, rem_y = divmod(fine.shape[0], ny)
    rx, rem_x = divmod(fine.shape[1], nx)
    if min(ry, rx) < 1 or rem_y or rem_x:
        raise ValueError("fine grid must be an integer refinement on each axis")
    return ry, rx


def _intersect_nested_plane(coarse, normal, offset, fine, fine_normal, fine_cut, ry, rx):
    ny, nx = coarse.shape
    # Express the parent plane in each child's local unit square.
    ax, ay = normal.unbind(dim=-1)
    ax, ay = ax/rx, ay/ry
    child_x = torch.arange(rx, device=coarse.device)
    child_y = torch.arange(ry, device=coarse.device)
    cuts = (offset[:, None, :, None] - ay[:, None, :, None]*child_y[None, :, None, None]
            - ax[:, None, :, None]*child_x)
    child_cut = cuts.reshape(fine.shape)
    child_normal = torch.stack((ax, ay), dim=-1).repeat_interleave(ry, 0).repeat_interleave(rx, 1)
    liquid = cut_area(*child_normal.unbind(dim=-1), child_cut)
    parent = coarse.repeat_interleave(ry, 0).repeat_interleave(rx, 1)
    liquid = torch.where((parent == 0.) | (parent == 1.), parent, liquid)
    shared = _common_reconstructed_gas(liquid, child_normal, child_cut, fine, fine_normal, fine_cut)
    return shared.reshape(ny, ry, nx, rx).mean(dim=(1, 3))


def _common_reconstructed_gas(alpha, normal, offset, other, other_normal, other_cut):
    ax, ay = normal.unbind(dim=-1)
    bx, by = other_normal.unbind(dim=-1)
    zero, one = torch.zeros_like(offset), torch.ones_like(offset)
    # Where the first plane meets the vertical cell sides, its occupied x
    # interval changes slope. Between two such levels it forms a trapezoid.
    safe_y = torch.where(ay != 0., ay, one)
    levels = torch.stack((zero, (offset/safe_y).clamp(0., 1.),
                          ((offset-ax)/safe_y).clamp(0., 1.), one)).sort(dim=0).values
    safe_x = torch.where(ax != 0., ax, one)
    common = zero
    for bottom, top in zip(levels[:-1], levels[1:]):
        xb = ((offset-ay*bottom)/safe_x).clamp(0., 1.)
        xt = ((offset-ay*top)/safe_x).clamp(0., 1.)
        # For a horizontal cut the whole band is either occupied or empty.
        horizontal = (ay*(.5*(bottom+top)) > offset).to(offset.dtype)
        lb = torch.where(ax > 0., xb, zero)
        lt = torch.where(ax > 0., xt, zero)
        rb = torch.where(ax < 0., xb, torch.where(ax > 0., one, horizontal))
        rt = torch.where(ax < 0., xt, torch.where(ax > 0., one, horizontal))
        common = common + gas_area_in_trapezoid(lb, rb, lt, rt, bottom, top, bx, by, other_cut)
    # Pure-cell endpoints have an exact known area and need no geometry.
    upper = torch.minimum(1.-alpha.to(torch.float64), 1.-other.to(torch.float64))
    pure = (alpha == 0.) | (other == 0.) | (alpha == 1.) | (other == 1.)
    return torch.where(pure, upper, common)


def _translation_gas_faces(nx, ny, offset, x_cells, y_cells, weight=None):
    """Integrate straight particle paths across physical periodic faces."""
    width, height = abs(x_cells), abs(y_cells)
    right, top = int(x_cells > 0.), int(y_cells > 0.)
    sx = 1 if right else -1
    sy = 1 if top else -1
    left = right - width if right else 0.
    bottom = top - height if top else 0.
    gas_x = width * (1. - cut_area(nx*width, ny, offset - nx*left))
    gas_y = height * (1. - cut_area(nx, ny*height, offset - ny*bottom))

    if weight is not None:
        gas_x = gas_x * weight
        gas_y = gas_y * weight

    if width and height:
        # Particles in the downstream corner cross two faces. The diagonal of
        # this rectangle separates particles crossing x first from y first.
        corner = nx*right + ny*top
        inner_x = corner - nx*x_cells
        inner_y = corner - ny*y_cells
        opposite = inner_x - ny*y_cells
        half_area = .5 * width * height
        x_first = half_area * _triangle_gas_fraction(corner, inner_y, opposite, offset)
        y_first = half_area * _triangle_gas_fraction(corner, inner_x, opposite, offset)
        if weight is not None:
            x_first = x_first * weight
            y_first = y_first * weight
        gas_x = gas_x - y_first + y_first.roll(sy, 0)
        gas_y = gas_y - x_first + x_first.roll(sx, 1)

    # Staggered index i is the left face of cell i. Repeat the seam face.
    x_faces = sx * gas_x.roll(right, 1)
    y_faces = sy * gas_y.roll(top, 0)
    return dict(gas_flux_x=torch.cat((x_faces, x_faces[:, :1]), dim=1),
                gas_flux_y=torch.cat((y_faces, y_faces[:1]), dim=0))


def translate_periodic_plic(alpha, x_cells, y_cells, *, reconstruction="youngs", flux_ledger=None):
    """Unsplit remap of a fraction field by a uniform displacement in cell units.

    Periodic integer shifts are exact. The fractional shift transports one
    reconstructed polygon into as many as four receiving cells. An optional
    flux_ledger receives signed gas volumes (in cell volumes) on staggered
    faces for straight-line displacements of at most one cell per axis.
    """
    validate_alpha(alpha)
    if alpha.ndim != 2 or not alpha.is_floating_point():
        raise ValueError("alpha must be a two-dimensional floating-point field")
    if reconstruction not in ("youngs", "elvira", "lvira", "elvira_l1", "lvira_l1"):
        raise ValueError(f"unknown PLIC reconstruction {reconstruction!r}")
    if not math.isfinite(x_cells) or not math.isfinite(y_cells):
        raise ValueError("translation must be finite")
    ix, iy = math.floor(x_cells), math.floor(y_cells)
    fx, fy = x_cells-ix, y_cells-iy
    ny, nx = alpha.shape
    shifts = (iy % ny, ix % nx)
    if flux_ledger is not None and max(abs(x_cells), abs(y_cells)) > 1.:
        raise ValueError("face flux measurement requires displacement of at most one cell per axis")
    if fx == 0. and fy == 0. and flux_ledger is None:
        return torch.roll(alpha, shifts, dims=(0, 1))

    halo = torch.nn.functional.pad(alpha[None, None], (1, 1, 1, 1), mode="circular")[0, 0]
    normal, offset = reconstruct(halo, method=reconstruction, plane_tolerance=0.)
    px, py = normal[1:-1, 1:-1].unbind(dim=-1)
    c = offset[1:-1, 1:-1]
    if flux_ledger is not None:
        flux_ledger.update(_translation_gas_faces(px, py, c, x_cells, y_cells))
        if fx == 0. and fy == 0.:
            return torch.roll(alpha, shifts, dims=(0, 1))
    result = torch.zeros_like(c)
    for j, (bottom, height) in enumerate(((0., 1.-fy), (1.-fy, fy))):
        for i, (left, width) in enumerate(((0., 1.-fx), (1.-fx, fx))):
            if width and height:
                area = width*height*cut_area(px*width, py*height, c-px*left-py*bottom)
                result += torch.roll(area, (shifts[0]+j, shifts[1]+i), dims=(0, 1))
    return result.clamp(0., 1.).to(alpha.dtype)


def translate_periodic_band(fraction, normal, projected_moment, x_cells, y_cells):
    """Translate reconstructed parallel bands on a periodic uniform mesh.

    Inputs use the unit-cell area and projected moment convention of
    band_plane_constants. Return double-precision occupied fractions and
    both first moments about the centres of the *receiving* cells.
    """
    if fraction.ndim != 2 or not all(math.isfinite(d) for d in (x_cells,y_cells)):
        raise ValueError("expected a 2-D fraction field and finite cell displacements")
    lower, upper = band_plane_constants(fraction,normal,projected_moment)
    n = normal.to(dtype=torch.float64,device=fraction.device)
    area, moments = _translate_band_region(n,lower,upper,x_cells,y_cells)
    return area.clamp(0.,1.),moments


def _translate_band_region(n, lower, upper, x_cells, y_cells, weight=None, crossings=None):
    ix,iy = math.floor(x_cells),math.floor(y_cells)
    fx,fy = x_cells-ix,y_cells-iy
    result = torch.zeros_like(lower)
    moments = torch.zeros_like(n)
    ny,nx = lower.shape
    for j,(bottom,height) in enumerate(((0.,1.-fy),(1.-fy,fy))):
        for i,(left,width) in enumerate(((0.,1.-fx),(1.-fx,fx))):
            if width == 0. or height == 0.:
                continue
            scale = n.new_tensor((width,height))
            rect_normal = n*scale
            rx,ry = rect_normal.unbind(-1)
            origin = n[...,0]*left + n[...,1]*bottom
            low = cut_area(rx,ry,lower-origin)
            high = cut_area(rx,ry,upper-origin)
            area = (high-low)*width*height
            local = cut_centered_moments(high,rect_normal)-cut_centered_moments(low,rect_normal)
            # Transform the rectangle moment into the receiving cell's frame.
            offset = n.new_tensor((left+.5*width+fx-i-.5,bottom+.5*height+fy-j-.5))
            contribution = local*(width*height)*scale + area[...,None]*offset
            if weight is not None:
                area = area*weight
                contribution = contribution*weight[...,None]
            if crossings is not None:
                kx = (torch.arange(nx,device=n.device)+ix+i) // nx
                ky = (torch.arange(ny,device=n.device)+iy+j) // ny
                crossings[0] += (area*kx).sum()
                crossings[1] += (area*ky[:,None]).sum()
            shift = ((iy+j)%ny,(ix+i)%nx)
            result += torch.roll(area,shift,(0,1))
            moments += torch.roll(contribution,shift,(0,1))
    return result, moments


def translate_periodic_moments(fraction, moments, x_cells, y_cells, *, detect_bands=True, flux_ledger=None,
                               face_fluxes=False, uniform_residual=False):
    """Conservatively translate arbitrary realizable cell area and vector moments.

    A moment-aligned half-plane and its reflection have the same area and
    opposite moments. A convex mixture realizes any feasible moment on this
    radial line and has density between zero and one. When a straight band
    reproduces the measured moments, its two interfaces can be used instead.
    With uniform_residual, mix the supporting half-plane with constant cell
    density instead of its reflection where a fitted band is unavailable.
    Each occupied part is remapped into the receiving cell frame. An optional
    ledger records signed x and y periodic crossings in cell volumes. Set
    face_fluxes=True for the signed occupied-phase transfer on each staggered
    face (gas_flux_x/y for a gas fraction) for displacements up to one cell.
    """
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape,2) or not all(
            math.isfinite(v) for v in (x_cells,y_cells)):
        raise ValueError("expected a 2-D phase field, vector moments, and finite displacements")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype,device=f.device)
    if not bool(torch.isfinite(m).all()):
        raise ValueError("first moments must be finite")
    regions = _moment_regions(f,m,detect_bands,uniform_residual)
    if face_fluxes and (flux_ledger is None or max(abs(x_cells),abs(y_cells)) > 1.):
        raise ValueError("face fluxes require a ledger and displacement of at most one cell per axis")
    crossings = None if flux_ledger is None else f.new_zeros(2)
    area = torch.zeros_like(f)
    first = torch.zeros_like(m)
    if face_fluxes:
        rows, cols = f.shape
        face_totals = dict(gas_flux_x=f.new_zeros((rows, cols+1)), gas_flux_y=f.new_zeros((rows+1, cols)))
    for normal,lower,upper,weight in regions:
        part,part_m = _translate_band_region(normal,lower,upper,x_cells,y_cells,weight,crossings)
        area += part
        first += part_m
        if face_fluxes:
            nx, ny = normal.unbind(-1)
            lower_faces = _translation_gas_faces(nx, ny, lower, x_cells, y_cells, weight)
            upper_faces = _translation_gas_faces(nx, ny, upper, x_cells, y_cells, weight)
            for key in lower_faces:
                face_totals[key] += lower_faces[key] - upper_faces[key]
    if flux_ledger is not None:
        flux_ledger["periodic_crossings"] = crossings
        if face_fluxes:
            flux_ledger.update(face_totals)
    return area.clamp(0.,1.),first


def translate_periodic_isolated_disk_moments(fraction, moments, displacement, *, axis=1):
    """Translate phase area and first moments by at most one cell along one axis.

    An isolated occupied donor surrounded by eight empty cells is reconstructed
    as a disk if its area and centroid fit within that cell. Other occupied
    cells use the ordinary moment remap. Coordinates and displacement are in
    cell units; the vector moment components are ordered (x, y).
    """
    if axis not in (0, 1) or not math.isfinite(displacement) or abs(displacement) > 1.:
        raise ValueError("expected one axis and a displacement of at most one cell")
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape, 2):
        raise ValueError("expected a 2-D phase field with two moment components")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype, device=f.device)
    if not bool(torch.isfinite(m).all()):
        raise ValueError("first moments must be finite")
    isolated = (f > 0.) & (f <= math.pi/4)
    for j, i in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
        isolated &= torch.roll(f, (j, i), (0, 1)) == 0.
    centre = .5 + m / torch.where(f > 0., f, 1.)[..., None]
    clearance = torch.minimum(centre, 1.-centre).amin(dim=-1)
    selected = isolated & ((f / math.pi).sqrt() <= clearance)
    dx, dy = (displacement, 0.) if axis == 1 else (0., displacement)
    if not bool(selected.any()):
        return translate_periodic_moments(f, m, dx, dy)

    # Remove compact donors before remapping the rest. Restore the two disk
    # pieces with each first moment expressed about its receiving cell centre.
    area, first = translate_periodic_moments(f.masked_fill(selected, 0.),
                                             m.masked_fill(selected[..., None], 0.), dx, dy)
    disk = f[selected]
    sign = 1 if displacement >= 0. else -1
    cap, cap_moment = disk_strip_moments(disk, centre[selected], abs(displacement),
                                         axis=axis, positive=sign > 0)
    shift = m.new_tensor([dx, dy])
    next_centre = m.new_tensor([sign, 0.] if axis == 1 else [0., sign])
    area[selected] += disk - cap
    first[selected] += m[selected] - cap_moment + (disk-cap)[:, None] * shift
    # Roll source-indexed pieces across the periodic seam into their receivers.
    moved = torch.zeros_like(f)
    moved_moment = torch.zeros_like(m)
    moved[selected] = cap
    moved_moment[selected] = cap_moment + cap[:, None]*(shift-next_centre)
    area += torch.roll(moved, sign, axis)
    first += torch.roll(moved_moment, sign, axis)
    return area, first


def _moment_regions(f,m,detect_bands,uniform_residual=False):
    backup = f.new_tensor([1.,0.]).expand(*f.shape,2)
    normal = moment_aligned_normal(f,m,backup)
    extreme = cut_centered_moments(f,normal)
    maximum = extreme.norm(dim=-1)
    magnitude = m.norm(dim=-1)
    if bool((magnitude > maximum+64*torch.finfo(f.dtype).eps).any()):
        raise ValueError("vector first moment is outside the attainable range for this area")
    radial = (magnitude / maximum.clamp_min(torch.finfo(f.dtype).tiny)).clamp_max(1.)
    mix = radial if uniform_residual else .5*(1.+radial)
    mix = torch.where((f==0.) | (f==1.),1.,mix)
    low = normal.clamp_max(0.).sum(-1)
    high = plane_constant(f,normal,eps=0.)
    other = -normal
    if detect_bands:
        est,valid = estimate_band_normal(f,m,periodic=True)
        if bool(valid.any()):
            direction = est[valid]
            lower,upper = band_plane_constants(f[valid],direction,(m[valid]*direction).sum(-1))
            nx,ny = direction.unbind(-1)
            fitted = (cut_centered_moments(cut_area(nx,ny,upper),direction)
                      -cut_centered_moments(cut_area(nx,ny,lower),direction))
            accept = (fitted-m[valid]).abs().amax(-1) <= 32*torch.finfo(f.dtype).eps
            selected = valid.clone()
            selected[valid] = accept
            normal = torch.where(selected[...,None],est,normal)
            low[selected],high[selected] = lower[accept],upper[accept]
            mix[selected] = 1.
    if uniform_residual:
        # Mixing a supporting cut with constant density f preserves the
        # prescribed area and scales its extreme moment by the radial weight.
        residual = (backup,torch.zeros_like(f),torch.ones_like(f),f*(1.-mix))
    else:
        residual = (other,other.clamp_max(0.).sum(-1),plane_constant(f,other,eps=0.),1.-mix)
    return (normal,low,high,mix),residual


def _centroid_transport_regions(f, m, uniform_residual, *, detect_bands=False, periodic=False, anisotropic_bands=False):
    """Mix a centroid-oriented strip with a realizable residual at fixed area."""
    backup = f.new_tensor([1., 0.]).expand(*f.shape, 2)
    aligned = moment_aligned_normal(f, m, backup)
    direction, resolved, anisotropy = _centroid_band_fit(f, m, aligned, periodic=periodic)
    if detect_bands:
        section_normal, section_valid = estimate_band_normal(f, m, periodic=periodic)
        direction = torch.where(section_valid[..., None], section_normal, direction)
        resolved = resolved | section_valid
        anisotropy = torch.where(section_valid, 1., anisotropy)
    lower, upper = band_plane_constants(f, direction, (m*direction).sum(dim=-1))
    nx, ny = direction.unbind(-1)
    strip_m = (cut_centered_moments(cut_area(nx, ny, upper), direction)
               - cut_centered_moments(cut_area(nx, ny, lower), direction))
    # At each area, realizable moments fill a convex set. On the ray
    # from the band's moment through the target, its boundary is a PLIC cut.
    tolerance = 8*torch.finfo(f.dtype).eps
    exact = resolved & ((strip_m-m).abs().amax(-1) < tolerance)
    mixed = resolved & ~exact & (f > 0.) & (f < 1.)
    weight = exact.to(f.dtype)
    if bool(mixed.any()):
        fm, target, band = f[mixed], m[mixed], strip_m[mixed]
        fallback = aligned[mixed]
        lo, hi = torch.zeros_like(fm), torch.ones_like(fm)
        for _ in range(28):
            trial = .5*(lo+hi)
            required = (target-trial[:, None]*band)/(1.-trial[:, None])
            normal = moment_aligned_normal(fm, required, fallback)
            bound = cut_centered_moments(fm, normal).norm(dim=-1)
            inside = required.norm(dim=-1) <= bound
            lo, hi = torch.where(inside, trial, lo), torch.where(inside, hi, trial)
        weight[mixed] = lo
    if anisotropic_bands:
        # Eigenvalue contrast is zero in an isotropic patch and one on a line.
        # The fixed-area residual stays feasible as the strip weight decreases.
        weight = weight*anisotropy
    remainder = 1.-weight
    residual_m = (m-weight[..., None]*strip_m)/torch.where(remainder > 0., remainder, 1.)[..., None]
    # The fitted strip already has the target moment in exact cells. Avoid
    # subtracting near-equal moments when the remaining weight is tiny.
    residual_m = torch.where(exact[..., None], torch.where(remainder[..., None] > 0., m, 0.), residual_m)
    residual = _moment_regions(f, residual_m, False, uniform_residual)
    return [(direction, lower, upper, weight)] + [
        (n, low, high, w*remainder) for n, low, high, w in residual
    ]


def _sheared_band_piece(normal, lower, upper, displacement, slope, shift):
    """Integrate one donor contribution in the frame of its receiving cell."""
    nx,ny = normal.unbind(-1)
    zero = torch.zeros_like(nx)
    one = torch.ones_like(nx)
    side = torch.where(nx != 0.,nx,1.)
    a,b = lower/side,upper/side
    # Each pair gives x = intercept + gradient*y in donor unit coordinates.
    left = [(zero,zero),(shift-displacement,-slope),(torch.where(nx!=0.,a.minimum(b),zero),torch.where(nx!=0.,-ny/side,zero))]
    right = [(one,zero),(shift+1.-displacement,-slope),(torch.where(nx!=0.,a.maximum(b),one),torch.where(nx!=0.,-ny/side,zero))]
    ymin,ymax = zero,one
    vertical = torch.where(ny!=0.,ny,1.)
    c,d = lower/vertical,upper/vertical
    ymin = torch.where(nx==0.,c.minimum(d).clamp(0.,1.),ymin)
    ymax = torch.where(nx==0.,c.maximum(d).clamp(0.,1.),ymax)
    edges = left+right
    levels = [ymin,ymax]
    for i,(p,g) in enumerate(edges):
        for q,h in edges[:i]:
            delta = g-h
            root = (q-p)/torch.where(delta!=0.,delta,1.)
            levels.append(torch.where(delta!=0.,root,0.).maximum(ymin).minimum(ymax))
    cuts = torch.stack(levels).sort(dim=0).values
    mid,half = .5*(cuts[1:]+cuts[:-1]),.5*(cuts[1:]-cuts[:-1])
    area = torch.zeros_like(nx)
    mx,my = torch.zeros_like(nx),torch.zeros_like(nx)
    # Width is affine between consecutive crossings. First moment integrands
    # have degree at most two and are exact with two Gauss points.
    for t in (mid-half/math.sqrt(3.),mid+half/math.sqrt(3.)):
        lo = torch.maximum(left[0][0],left[1][0]+left[1][1]*t).maximum(left[2][0]+left[2][1]*t)
        hi = torch.minimum(right[0][0],right[1][0]+right[1][1]*t).minimum(right[2][0]+right[2][1]*t)
        volume = half*(hi-lo).clamp_min(0.)
        area += volume.sum(dim=0)
        mx += (volume*(.5*(lo+hi)+displacement+slope*t-shift-.5)).sum(dim=0)
        my += (volume*(t-.5)).sum(dim=0)
    return area,torch.stack((mx,my),dim=-1)


def moment_face_transfers(fraction, moments, face_displacements, *, axis, detect_bands=True,
                          uniform_residual=False, centroid_bands=False, anisotropic_bands=False):
    """Integrate two signed streams on interior MAC faces of an occupied phase.

    Displacements are normal Courant numbers at both endpoints, in increasing
    tangential coordinate, with magnitude at most one. Include both domain
    boundary faces in the input. Each returned area is a nonnegative fraction
    of a cell volume and its vector moment is measured about the donor centre
    in unit-cell x,y coordinates. Boundary transfers are outside this API.
    With centroid_bands, a line fitted through neighbouring centroids orients
    a gas strip. With detect_bands enabled, identified complete band cross
    sections take precedence. With anisotropic_bands the covariance eigenvalue
    contrast weights the centroid fit; recognized complete sections keep full weight.
    A bounded convex mixture preserves both first moments.
    """
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape,2) or axis not in (0,1):
        raise ValueError("expected 2-D fractions, vector first moments and a spatial axis")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype,device=f.device)
    disp = torch.as_tensor(face_displacements,dtype=f.dtype,device=f.device)
    if axis==0:
        f,m = f.T,m.transpose(0,1).flip((-1,))
        disp = disp.transpose(0,1) if disp.ndim==3 else disp
    ny,nx = f.shape
    if disp.shape != (ny,nx+1,2) or not bool(torch.isfinite(disp).all()) or bool((disp.abs()>1.).any()):
        raise ValueError("supply two finite Courant numbers in [-1,1] on each staggered face")
    first,last = disp[:,1:-1].unbind(-1)
    slope = last-first
    result = {}
    regions = (_centroid_transport_regions(f, m, uniform_residual, detect_bands=detect_bands,
                                          anisotropic_bands=anisotropic_bands) if centroid_bands or anisotropic_bands
               else _moment_regions(f, m, detect_bands, uniform_residual))
    for name,donor,shift in (("positive",slice(None,-1),1),("negative",slice(1,None),-1)):
        area = torch.zeros_like(first)
        moment = torch.zeros((*area.shape,2),dtype=f.dtype,device=f.device)
        for normal,lower,upper,weight in regions:
            active = (weight[:,donor]>0.) & (f[:,donor]>0.) & (first.maximum(last)>0. if shift==1 else first.minimum(last)<0.)
            a,v = _sheared_band_piece(normal[:,donor][active],lower[:,donor][active],upper[:,donor][active],
                                      first[active],slope[active],shift)
            w = weight[:,donor][active]
            area[active] += w*a
            # Remove the affine displacement and change from receiver to donor frame.
            v[...,0] += (shift-first[active]-.5*slope[active])*a-slope[active]*v[...,1]
            moment[active] += w[...,None]*v
        result[name] = area if axis==1 else area.T
        result[name+"_donor_moment"] = moment if axis==1 else moment.transpose(0,1).flip((-1,))
    return result


def shear_periodic_moments(fraction, moments, edge_displacements, *, axis=1, detect_bands=True, flux_ledger=None,
                           face_fluxes=False, uniform_residual=False, centroid_bands=False, anisotropic_bands=False):
    """Remap area and vector moments by a conservative piecewise-affine shear.

    For axis=1 the x displacement in cell units is specified on each of
    the ny+1 horizontal grid lines and interpolated linearly across each
    row. For axis=0 exchange x and y. The normal coordinate stays fixed.
    Transport wraps periodically along the direction of displacement. An
    optional ledger records signed x and y wrap flux in cell volumes.
    For displacements up to one cell, face_fluxes also records net and
    positive occupied and complementary volumes across each staggered face. Opposing flows
    within a row may cross the same face during one step. centroid_bands
    selects a centroid-oriented strip with a moment-preserving residual.
    anisotropic_bands weights this strip by the centroid covariance anisotropy.
    """
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape,2) or axis not in (0,1):
        raise ValueError("expected 2-D fractions, vector moments and a spatial axis")
    f = fraction.to(torch.float64)
    m = moments.to(dtype=f.dtype,device=f.device)
    if axis==0:
        f,m = f.T,m.transpose(0,1).flip((-1,))
    ny,nx = f.shape
    edges = torch.as_tensor(edge_displacements,dtype=f.dtype,device=f.device)
    if edges.shape != (ny+1,) or not bool(torch.isfinite(edges).all()):
        raise ValueError("supply a finite displacement on every tangential grid line")
    if face_fluxes:
        if flux_ledger is None or bool((edges.abs()>1.).any()):
            raise ValueError("face fluxes require a ledger and displacement of at most one cell per edge")
        positive = torch.zeros_like(f)
        negative = torch.zeros_like(f)
        forward_volume = f.new_zeros((ny,1))
    left = edges[:-1,None]
    slope = edges.diff()[:,None]
    first = left.minimum(edges[1:,None]).floor().long()
    last = left.maximum(edges[1:,None]).ceil().long()
    area = torch.zeros_like(f)
    moment = torch.zeros_like(m)
    cols = torch.arange(nx,device=f.device)
    regions = (_centroid_transport_regions(f, m, uniform_residual, detect_bands=detect_bands, periodic=True,
                                          anisotropic_bands=anisotropic_bands) if centroid_bands or anisotropic_bands
               else _moment_regions(f, m, detect_bands, uniform_residual))
    full = f==1.
    crossings = f.new_zeros(2) if flux_ledger is not None else None
    unit_n = torch.stack((torch.ones_like(left),torch.zeros_like(left)),dim=-1)
    for k in range(int((last-first).max())+1):
        shift = first+k
        full_area,full_m = _sheared_band_piece(unit_n,torch.zeros_like(left),torch.ones_like(left),left,slope,shift)
        a = full*full_area
        v = full[...,None]*full_m
        for normal,lower,upper,weight in regions:
            mixed = (f>0.) & (f<1.) & (weight>0.) & (shift<=last)
            rows,cols_active = mixed.nonzero(as_tuple=True)
            pts = (rows,cols_active)
            part,part_m = _sheared_band_piece(normal[pts],lower[pts],upper[pts],
                                               left[rows,0],slope[rows,0],shift[rows,0])
            a[pts] += weight[pts]*part
            v[pts] += weight[pts][:,None]*part_m
        if crossings is not None:
            crossings[1-axis] += (a*((cols+shift)//nx)).sum()
        if face_fluxes:
            forward_volume += torch.where(shift == 1, full_area, 0.)
            positive += torch.where(shift == 1, a, 0.).roll(1,1)
            negative += torch.where(shift == -1, a, 0.)
        idx = (cols-shift)%nx
        area += a.gather(1,idx)
        moment += v.gather(1,idx[...,None].expand_as(v))
    area = area.clamp(0.,1.)
    if flux_ledger is not None:
        flux_ledger["periodic_crossings"] = crossings
    if face_fluxes:
        # Repeat the periodic seam face. Return a staggered zero field
        # on the transverse faces, which no parcel crosses in this sweep.
        positive = torch.cat((positive,positive[:,:1]),dim=1)
        negative = torch.cat((negative,negative[:,:1]),dim=1)
        along, across = ("x","y") if axis == 1 else ("y","x")
        cross = f.new_zeros((ny+1,nx))
        flux_ledger["gas_flux_"+along] = positive-negative if axis==1 else (positive-negative).T
        flux_ledger["gas_positive_"+along] = positive if axis==1 else positive.T
        liquid = (forward_volume-positive).clamp_min(0.)
        flux_ledger["liquid_positive_"+along] = liquid if axis==1 else liquid.T
        flux_ledger["gas_flux_"+across] = cross if axis==1 else cross.T
        flux_ledger["gas_positive_"+across] = torch.zeros_like(flux_ledger["gas_flux_"+across])
        flux_ledger["liquid_positive_"+across] = torch.zeros_like(flux_ledger["gas_flux_"+across])
    if axis==0:
        return area.T,moment.transpose(0,1).flip((-1,))
    return area,moment


def rotate_periodic_moments(
    fraction,
    moments,
    angle,
    centre_cells,
    *,
    cell_size=(1.0, 1.0),
    max_edge_displacement=0.75,
    uniform_residual=False,
    flux_ledger=None,
):
    """Transport area and centred unit-cell moments by rigid rotation in a padded periodic box.

    Angle is counterclockwise in radians, centre_cells is (x,y) from the lower
    left grid corner in cell units, and cell_size is physical (dx,dy). Three
    affine shears compose each rotation of at most a quarter turn. The ledger
    accumulates transfers along the split shear paths, including repeated seam
    faces and signed wraps. Material crossing the grid boundary wraps during
    each shear. Use sufficient padding for free-space rotation.
    """
    validate_alpha(fraction)
    if fraction.ndim != 2 or moments.shape != (*fraction.shape, 2):
        raise ValueError("expected 2-D fractions and vector moments")
    cx, cy = centre_cells
    dx, dy = cell_size
    if (
        not all(
            math.isfinite(v) for v in (angle, cx, cy, dx, dy, max_edge_displacement)
        )
        or min(dx, dy, max_edge_displacement) <= 0.0
        or max_edge_displacement > 1.0
    ):
        raise ValueError(
            "use a finite rotation, positive cell dimensions and a step limit in (0,1]"
        )
    area = fraction.to(torch.float64)
    first = moments.to(device=area.device, dtype=area.dtype)
    if not bool(torch.isfinite(first).all()):
        raise ValueError("first moments must be finite")
    ny, nx = area.shape
    x = torch.arange(nx + 1, device=area.device, dtype=area.dtype) - cx
    y = torch.arange(ny + 1, device=area.device, dtype=area.dtype) - cy
    if flux_ledger is not None:
        total = {"periodic_crossings": area.new_zeros(2)}
        for key in ("gas_flux_", "gas_positive_", "liquid_positive_"):
            total[key + "x"] = area.new_zeros((ny, nx + 1))
            total[key + "y"] = area.new_zeros((ny + 1, nx))
    count = max(1, math.ceil(abs(angle) / (math.pi / 2)))
    theta = angle / count
    along_x = -math.tan(theta / 2) * (dy / dx) * y
    along_y = math.sin(theta) * (dx / dy) * x
    steps = 0
    for _ in range(count):
        for axis, displacement in ((1, along_x), (0, along_y), (1, along_x)):
            substeps = math.ceil(
                float(displacement.abs().max()) / max_edge_displacement
            )
            if substeps == 0:
                continue
            increment = displacement / substeps
            for _ in range(substeps):
                ledger = {} if flux_ledger is not None else None
                area, first = shear_periodic_moments(
                    area,
                    first,
                    increment,
                    axis=axis,
                    flux_ledger=ledger,
                    face_fluxes=ledger is not None,
                    uniform_residual=uniform_residual,
                )
                if ledger is not None:
                    for key in total:
                        total[key] += ledger[key]
            steps += substeps
    if flux_ledger is not None:
        flux_ledger.update(total, shear_steps=steps)
    return area, first


def extend_plic(alpha, x_stretch, centre_cells, *, reconstruction="youngs", outside_liquid_fraction=1.):
    """Remap PLIC under planar extension about (cx, cy) in cell coordinates.

    The map multiplies horizontal displacements by x_stretch and vertical
    displacements by its reciprocal. Material leaving the domain is lost.
    The incoming footprint has the specified constant liquid fraction.
    """
    validate_alpha(alpha)
    if alpha.ndim != 2 or not alpha.is_floating_point():
        raise ValueError("alpha must be a two-dimensional floating-point field")
    cx, cy = centre_cells
    if not (math.isfinite(x_stretch) and x_stretch > 0. and math.isfinite(1./x_stretch)
            and math.isfinite(cx) and math.isfinite(cy) and 0. <= outside_liquid_fraction <= 1.):
        raise ValueError("use a finite positive stretch, finite centre and exterior fraction in [0,1]")
    normal, cut = reconstruct(alpha, method=reconstruction, plane_tolerance=0.)
    ny, nx = alpha.shape

    def intervals(size, scale, centre):
        # Partition the image into strips bounded by a receiver or mapped donor edge.
        edges = torch.arange(size+1, dtype=cut.dtype, device=cut.device)
        mapped = edges*scale+centre*(1.-scale)
        levels = torch.unique(torch.cat((edges, mapped.clamp(0., size))), sorted=True)
        start = levels[:-1]
        # Each strip begins on a donor or receiver edge and lies to its right.
        donor = torch.searchsorted(mapped, start, right=True)-1
        valid = (donor >= 0) & (donor < size)
        donor = donor[valid]
        origin = ((start[valid]-mapped[donor])/scale).clamp(0., 1.)
        return start[valid].long(), donor, origin, levels.diff()[valid]

    rx, sx, left, width = intervals(nx, x_stretch, cx)
    ry, sy, bottom, height = intervals(ny, 1./x_stretch, cy)
    donors = (sy[:, None], sx[None, :])
    ax, ay = normal[donors].unbind(dim=-1)
    fraction = cut_area(ax*(width/x_stretch), ay*(height*x_stretch)[:, None],
                        cut[donors]-ax*left-ay*bottom[:, None])
    cell = alpha[donors]
    fraction = torch.where((cell == 0.) | (cell == 1.), cell, fraction)
    # Start with the exterior everywhere. Replace each covered area once.
    correction = (fraction-outside_liquid_fraction)*width*height[:, None]
    result = cut.new_full((ny, nx), outside_liquid_fraction)
    result.view(-1).index_add_(0, (ry[:, None]*nx+rx).flatten(), correction.flatten())
    return result.clamp(0., 1.).to(alpha.dtype)


def interface_height_offsets(alpha, dy, *, method="youngs", length_weighted=False, dx=None):
    """Height of the adjacent PLIC facets relative to each interior MAC face.

    Return signed vertical displacements in physical units. Average the
    segment midpoints when both neighbours are mixed. An unresolved jump
    between pure cells is placed on their shared face. With length_weighted,
    integrate elevation along both segments using their physical lengths.
    Supply dx for rectangular cells (the default assumes dx equals dy).
    """
    normal, cut = reconstruct(alpha, method=method)
    nx, ny = normal.unbind(dim=-1)
    # The y-projection of the segment is the interval between its two
    # side intersections clipped to [0,1]. A vertical segment spans the cell.
    divisor = torch.where(ny != 0., ny, 1.)
    y0 = (cut/divisor).clamp(0., 1.)
    y1 = ((cut-nx)/divisor).clamp(0., 1.)
    midpoint = torch.where(ny != 0., .5*(y0+y1), .5)
    weight = ((alpha > _EPS) & (alpha < 1.-_EPS)).to(midpoint.dtype)

    if length_weighted:
        if dx is None:
            dx = dy
        divisor_x = torch.where(nx != 0., nx, 1.)
        x0 = (cut/divisor_x).clamp(0., 1.)
        x1 = ((cut-ny)/divisor_x).clamp(0., 1.)
        span_x = torch.where(nx != 0., (x1-x0).abs(), 1.)
        span_y = torch.where(ny != 0., (y1-y0).abs(), 1.)
        weight = weight * torch.hypot(dx*span_x, dy*span_y)

    def average(a, wa, b, wb):
        total = wa + wb
        return dy*(wa*a+wb*b)/torch.where(total > 0., total, 1.)

    x_offset = average(midpoint[:, :-1]-.5, weight[:, :-1], midpoint[:, 1:]-.5, weight[:, 1:])
    y_offset = average(midpoint[:-1]-1., weight[:-1], midpoint[1:], weight[1:])
    return x_offset, y_offset


def centreline_liquid_fractions(alpha, *, method="youngs", plane=None):
    """PLIC liquid lengths along the horizontal and vertical cell midlines."""
    normal, offset = reconstruct(alpha, method=method) if plane is None else plane
    nx, ny = normal.unbind(dim=-1)

    def length(coefficient, transverse):
        # On the midline the liquid satisfies coefficient*s <= rhs, 0<=s<=1.
        rhs = offset - .5 * transverse
        magnitude = coefficient.abs()
        fraction = (rhs - coefficient.clamp_max(0.)) / torch.where(magnitude > 0., magnitude, 1.)
        parallel = torch.where(rhs == 0., .5, (rhs > 0.).to(rhs.dtype))
        return torch.where(magnitude > 0., fraction.clamp(0., 1.), parallel)

    return length(nx, ny), length(ny, nx)


def pressure_link_liquid_fractions(alpha, *, method="youngs", width=0.):
    """Liquid fractions on links, optionally averaged across a transverse cell-width fraction."""
    if not 0. <= width <= 1.:
        raise ValueError("pressure-link width must lie in [0, 1]")
    normal, offset = reconstruct(alpha, method=method)
    nx, ny = normal.unbind(dim=-1)

    def half_length(direction, transverse, lo):
        if width > 0.:
            cut = offset - lo*direction - (.5-.5*width)*transverse
            area = cut_area(.5*direction, width*transverse, cut)
            if width < 1.:
                # A parallel cut's area is its occupied transverse width.
                # Subtract the centre before dividing: forming .5-.5*width
                # can round both edges onto the centre of a very thin strip.
                magnitude = transverse.abs()
                delta = (offset - .5*transverse) / torch.where(magnitude > 0., magnitude, 1.)
                parallel = (.5 + delta/width).clamp(0., 1.)
                area = torch.where((direction == 0.) & (magnitude > 0.), parallel, area)
            return .5*area
        rhs = offset - .5 * transverse
        cut = (rhs / torch.where(direction != 0., direction, 1.)).clamp(lo, lo+.5)
        parallel = torch.where(rhs == 0., .25, .5*(rhs > 0.).to(rhs.dtype))
        return torch.where(direction > 0., cut-lo, torch.where(direction < 0., lo+.5-cut, parallel))

    x = half_length(nx, ny, .5)[:, :-1] + half_length(nx, ny, 0.)[:, 1:]
    y = half_length(ny, nx, .5)[:-1, :] + half_length(ny, nx, 0.)[1:, :]
    return x, y


def pressure_strip_face_densities(alpha, rho_liquid, rho_gas, *, width, method="youngs"):
    """Average parallel pressure conductances across a PLIC strip on interior faces.

    Along each path the two cell halves act in series. Its mean density is
    piecewise linear in the transverse position. Integrate its reciprocal
    between the projected facet endpoints, then invert the strip mean.
    """
    if not 0. <= width <= 1.:
        raise ValueError("pressure-link width must lie in [0, 1]")
    if not all(math.isfinite(rho) and rho > 0. for rho in (rho_liquid, rho_gas)):
        raise ValueError("pressure-path densities must be positive and finite")
    # An absolute mobility may overflow although the equivalent face density
    # is representable. Move only the binary exponent before taking reciprocals.
    # Select the exponent nearest zero inside the two phase exponents, so a
    # density range already spanning unity retains its original representation.
    low_exp = math.frexp(min(rho_liquid, rho_gas))[1] - 1
    high_exp = math.frexp(max(rho_liquid, rho_gas))[1] - 1
    scale = math.ldexp(1., min(max(0, low_exp), high_exp))
    rho_liquid, rho_gas = rho_liquid / scale, rho_gas / scale
    if width == 0.:
        fractions = pressure_link_liquid_fractions(alpha, method=method, width=0.)
        return tuple((rho_liquid*f + rho_gas*(1.-f))*scale for f in fractions)
    normal, offset = reconstruct(alpha, method=method)

    def density(direction, transverse, left, right):
        def segment(cells, start):
            axial = direction[cells]
            slope = width * transverse[cells]
            cut = offset[cells] - .5*transverse[cells] - start*axial
            filled = alpha[cells]
            safe_slope = torch.where(slope != 0., slope, 1.)
            # Parallel-to-axis facets never change crossing regime transversely.
            def knot(value):
                return torch.where(slope != 0., (value/safe_slope).clamp(-.5, .5), -.5)
            def length(position, mid):
                along = (cut - position*slope)/torch.where(axial != 0., axial, 1.)
                forward = along.clamp(0., .5)
                # A transverse jump is constant on the open interval. Evaluate
                # it at the midpoint so endpoints have no quadrature weight.
                flat_cut = cut - mid*slope
                flat = torch.where(flat_cut == 0., .25, .5*(flat_cut > 0.).to(cut.dtype))
                value = torch.where(axial > 0., forward, torch.where(axial < 0., .5-forward, flat))
                return torch.where((filled == 0.) | (filled == 1.), .5*filled, value)
            return knot(cut), knot(cut-.5*axial), length

        a, b, first = segment(left, .5)
        c, d, second = segment(right, 0.)
        bounds = torch.sort(torch.stack([torch.full_like(a,-.5),a,b,c,d,torch.full_like(a,.5)]), dim=0).values
        low, high = bounds[:-1], bounds[1:]
        mid = .5*(low+high)
        def path_mass(position):
            f = first(position, mid) + second(position, mid)
            return rho_liquid*f + rho_gas*(1.-f)
        m0, m1 = path_mass(low), path_mass(high)
        smaller = torch.minimum(m0,m1)
        ratio = (m0-m1).abs()/smaller
        # log1p(x)/x tends to one at equal endpoint masses.
        log_mean = torch.where(ratio > 0., torch.log1p(ratio)/torch.where(ratio > 0., ratio, 1.), 1.)
        return ((high-low)*log_mean/smaller).sum(dim=0).reciprocal()*scale

    nx, ny = normal.unbind(dim=-1)
    x = density(nx, ny, (slice(None),slice(None,-1)), (slice(None),slice(1,None)))
    y = density(ny, nx, (slice(None,-1),slice(None)), (slice(1,None),slice(None)))
    return x, y


def planar_shear_fraction(alpha, *, method="youngs", plane=None):
    """Effective phase fraction for a constant-traction planar shear on a square mesh.

    The two MAC derivatives span differently projected segments. For a plane
    with a=max(|nx|,|ny|), b=min(|nx|,|ny|), their combined strain samples
    the central interval with weight b/(a+b) and each wing with a/(2*(a+b)).
    This positive form also has a finite limit for a diagonal plane.
    """
    normal, offset = reconstruct(alpha, method=method) if plane is None else plane
    nx, ny = normal.unbind(dim=-1)
    a = nx.abs().maximum(ny.abs())
    b = nx.abs().minimum(ny.abs())

    def occupied(cut, lo, hi):
        width = hi-lo
        length = ((cut-lo) / torch.where(width > 0., width, 1.)).clamp(0., 1.)
        point = torch.where(cut == lo, .5, (cut > lo).to(cut.dtype))
        return torch.where(width > 0., length, point)

    # Extrapolate each neighbouring mixed cell's plane to the vertex.
    # Their contributions agree for an exact plane. For a curved interface
    # average with alpha*(1-alpha) so vanishing slivers lose influence.
    # plane_constant pins roundoff-sized slivers to the pure-cell bracket.
    # Such cells have no fitted interface to extrapolate to a vertex.
    mixed = (alpha > _EPS) & (alpha < 1.-_EPS)
    weights = torch.where(mixed, alpha*(1.-alpha), 0.)
    total = torch.zeros_like(alpha[:-1, :-1])
    numerator = torch.zeros_like(total)
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        col = slice(None, -1) if x else slice(1, None)
        row = slice(None, -1) if y else slice(1, None)
        cut = offset[row, col] - x*nx[row, col] - y*ny[row, col]
        major, minor = a[row, col], b[row, col]
        middle = occupied(cut, -.5*minor, .5*minor)
        wings = occupied(cut, -.5*major, -.5*minor) + occupied(cut, .5*minor, .5*major)
        fraction = (minor*middle + .5*major*wings)/(major+minor)
        w = weights[row, col]
        numerator += fraction*w
        total += w
    pure = .25*(alpha[:-1, :-1]+alpha[:-1, 1:]+alpha[1:, :-1]+alpha[1:, 1:])
    return torch.where(total > 0., numerator/torch.where(total > 0., total, 1.), pure).clamp(0., 1.)


def vertex_liquid_fraction(alpha, *, method="youngs"):
    """Mean liquid fraction in each interior vertex-centred dual rectangle."""
    # The plane coefficients and integration bounds both use unit-cell
    # coordinates, including on a mesh with unequal physical spacings.
    normal, offset = reconstruct(alpha, method=method)
    nx, ny = normal.unbind(dim=-1)
    def quadrant(x0, y0, rows, cols):
        x, y = nx[rows, cols], ny[rows, cols]
        c = offset[rows, cols] - x0*x - y0*y
        return cut_area(.5*x, .5*y, c)

    lower, upper = slice(None, -1), slice(1, None)
    return .25 * (quadrant(.5, .5, lower, lower) + quadrant(0., .5, lower, upper)
                  + quadrant(.5, 0., upper, lower) + quadrant(0., 0., upper, upper))


def phase_strip_moment_bounds(fraction, centred_moment, width):
    """Sharp bounds on phase area in the rightmost strip of a unit square.

    The supplied first moment is the integral of (x-1/2) over the phase.
    Reflect its sign to query the left strip, or use the y moment for a
    horizontal strip. Inputs are broadcast in float64 on the fraction device.
    """
    gas = torch.as_tensor(fraction, dtype=torch.float64)
    moment = torch.as_tensor(centred_moment, dtype=gas.dtype, device=gas.device)
    width = torch.as_tensor(width, dtype=gas.dtype, device=gas.device)
    gas, moment, width = torch.broadcast_tensors(gas, moment, width)
    capacity = gas * (1. - gas) / 2.
    tol = 32 * torch.finfo(gas.dtype).eps * gas
    valid = ((gas >= 0.) & (gas <= 1.) & (width >= 0.) & (width <= 1.)
             & (moment.abs() <= capacity + tol))
    if not bool(valid.all()):
        raise ValueError("phase fraction, moment, or strip width is outside its physical range")
    moment = moment.clamp(-capacity, capacity)
    high = torch.minimum(gas, width)
    low = (high - (1. - torch.maximum(gas, width))).clamp_min(0.)

    # For a given exported area, the minimum first moment packs both
    # compartments to their left edges. Packing to the right gives the
    # maximum. Invert the two monotone quadratics from the endpoints.
    def increment(delta, slope):
        divisor = slope + (slope.square() + 4. * delta).sqrt()
        return 2. * delta / torch.where(divisor > 0., divisor, 1.)

    upper = low + increment(capacity + moment, (1. - width - gas + 2.*low).clamp_min(0.))
    lower = high - increment(capacity - moment, (width + gas - 2.*high).clamp_min(0.))
    lower = lower.clamp(min=low, max=high)
    return lower, upper.clamp(min=lower, max=high)


def strip_volume(normal, c, a, b, axis: int = 1) -> torch.Tensor:
    """Reconstructed liquid volume inside ``x_axis ∈ [a, b]`` of the unit cell.

    ``axis=1`` sweeps in ``x``, ``axis=0`` in ``y``.  The affine substitution
    ``x_axis = a + (b-a) x'`` reduces this to :func:`cut_area`, so no polygon
    clipping is needed and the operation stays fully vectorised.
    """
    n = torch.as_tensor(normal, dtype=torch.float64)
    c = torch.as_tensor(c, dtype=torch.float64)
    a = torch.as_tensor(a, dtype=torch.float64)
    b = torch.as_tensor(b, dtype=torch.float64)
    w = (b - a).clamp_min(0.0)
    if axis == 1:
        n_axis, n_other = n[..., 0], n[..., 1]
    else:
        n_axis, n_other = n[..., 1], n[..., 0]
    return (w * cut_area(n_axis * w, n_other, c - n_axis * a)).clamp_min(0.0)


# ---------------------------------------------------------------------------
# geometric advection
# ---------------------------------------------------------------------------
def _repair_bounds(a: torch.Tensor, target: float, rounds: int = 4) -> torch.Tensor:
    """Clip into ``[0, 1]`` and hand the removed volume back, conserving the sum.

    A *directional split* sweep advects with a field that is not solenoidal in
    that direction alone (``∂u/∂x ≠ 0`` even when ``∇·u = 0``), so a cell in a
    locally converging region can accept slightly more liquid than it has room
    for: the geometric flux is exact, the capacity is not.  The measured
    excursion of one sweep at Courant 1e-2 is ~1e-3 in the few interface cells —
    far above roundoff, far below anything physical.

    Clipping alone would turn that into a volume sink (a mass leak that
    accumulates over thousands of steps), so the clipped volume is redistributed
    over the two-phase cells with weight ``α(1-α)`` (zero inside either pure
    phase, where there is no room) and the clip/redistribute is repeated until
    the integral matches ``target`` to roundoff.  Both properties are then
    exact: ``0 ≤ α ≤ 1`` and ``Σα·ΔV = target``.
    """
    a = a.clamp(0.0, 1.0)
    tol = 1e-14 * max(1.0, abs(float(target)))
    for _ in range(rounds):
        deficit = float(target) - float(a.sum())
        if abs(deficit) <= tol:
            break
        weight = a * (1.0 - a)
        total = float(weight.sum())
        if total <= 0.0:
            break
        a = (a + deficit * weight / total).clamp(0.0, 1.0)
    return a


def linear_half_face_velocities(u: torch.Tensor, v: torch.Tensor, *, endpoints=False):
    """Estimate normal speeds at the two half-face centroids on a uniform MAC mesh.

    A monotonized central slope along each face preserves its mean and resolves
    affine shear. Use one-sided secants at the ends of each tangential row.
    The two values are ordered by increasing tangential coordinate. With
    endpoints=True return the two end values of the same affine profile.
    """
    if u.ndim != 2 or v.shape != (u.shape[0]+1, u.shape[1]-1) or u.shape[0] < 1 or u.shape[1] < 2:
        raise ValueError("expected a matching pair of 2-D staggered velocity fields")

    def halves(values):
        slope = torch.zeros_like(values)
        if len(values) > 1:
            delta = values.diff(dim=0)
            slope[0], slope[-1] = delta[0], delta[-1]
            left, right = delta[:-1], delta[1:]
            central = .5*(left+right)
            magnitude = torch.minimum(central.abs(), 2.*torch.minimum(left.abs(), right.abs()))
            slope[1:-1] = torch.where(left*right > 0., central.sign()*magnitude, 0.)
        delta = (.5 if endpoints else .25) * slope
        return torch.stack((values-delta, values+delta), dim=-1)

    return halves(u), halves(v.T).transpose(0, 1)


def _swept_depth_moment(first, last, bottom, top, along, across, cut):
    """Integral of inward face distance in the liquid part of an affine swept strip."""
    # At height y the swept depth ranges from zero to first+(last-first)*y.
    # Split where the PLIC plane intersects either of those two boundaries.
    slope = last-first
    def crossing(numerator, denominator):
        root = numerator / torch.where(denominator != 0., denominator, 1.)
        return torch.where(denominator != 0., root, bottom).clamp(bottom, top)

    levels = torch.stack((bottom, crossing(cut, across),
                          crossing(cut-along*first, across+along*slope), top)).sort(dim=0).values
    lower, upper = levels[:-1], levels[1:]
    mid, half = .5*(upper+lower), .5*(upper-lower)
    depth = torch.zeros_like(mid)
    for location in (mid-half/math.sqrt(3.), mid+half/math.sqrt(3.)):
        width = (first+slope*location).clamp_min(0.)
        level = cut-across*location
        edge = (level/torch.where(along != 0., along, 1.)).clamp_min(0.).minimum(width)
        # Twice the integral of d over a liquid interval [0,edge] or [edge,width].
        wet = torch.where(along > 0., edge.square(), width.square()-edge.square())
        depth += torch.where(along == 0., torch.where(level >= 0., width.square(), 0.), wet)
    return (.5*half*depth).sum(dim=0)


def _linear_face_transfer(first, last, normal, cut, *, forward, moments=False):
    """Integrate one sign of an affine Courant profile over its donor PLIC cut."""
    # first/last are signed widths towards this side. Split the face at
    # the zero of the velocity when the two ends have opposite donors.
    difference = first - last
    zero = (first / torch.where(difference != 0., difference, 1.)).clamp(0., 1.)
    bottom = torch.where(first < 0., zero, 0.)
    top = torch.where(last < 0., zero, 1.)
    bottom_width, top_width = first.clamp_min(0.), last.clamp_min(0.)
    height = (top - bottom).clamp_min(0.)
    total = 0.5 * height * (bottom_width + top_width)
    if forward:
        bottom_left, top_left = 1. - bottom_width, 1. - top_width
        bottom_right = top_right = 1.
    else:
        bottom_left = top_left = 0.
        bottom_right, top_right = bottom_width, top_width
    nx, ny = normal.unbind(-1)
    liquid = gas_area_in_trapezoid(bottom_left, bottom_right, top_left, top_right,
                                   bottom, top, -nx, -ny, -cut)
    depth = None
    if moments:
        total_depth = height*(bottom_width.square()+bottom_width*top_width+top_width.square())/6.
        full = cut >= nx.clamp_min(0.) + ny.clamp_min(0.)
        mixed = ~full & (cut > nx.clamp_max(0.) + ny.clamp_max(0.)) & (total_depth > 0.)
        liquid_depth = torch.where(full, total_depth, 0.)
        along, intercept = (-nx, cut-nx) if forward else (nx, cut)
        value = _swept_depth_moment(first[mixed], last[mixed], bottom[mixed], top[mixed],
                                    along[mixed], ny[mixed], intercept[mixed])
        liquid_depth[mixed] = value.clamp_min(0.).minimum(total_depth[mixed])
        depth = torch.stack((liquid_depth, total_depth-liquid_depth),dim=-1)
    return liquid, total, depth


def _quadratic_coefficients(values):
    first, middle, last = values.unbind(-1)
    square = 2.*(last - middle + first - middle)
    return square, last - first - square, first


def _quadratic_peak(values):
    a, b, c = _quadratic_coefficients(values)
    vertex = (-.5*b / torch.where(a != 0., a, 1.)).clamp(0., 1.)
    return torch.maximum(values.abs().amax(-1), ((a*vertex+b)*vertex+c).abs())


def _quadratic_face_transfer(profile, normal, cut, *, forward):
    """Positive swept liquid and total area of a parabolic strip clipped by a PLIC plane."""
    a, b, c = _quadratic_coefficients(profile)
    nx, across = normal.unbind(-1)
    along, intercept = (-nx, cut-nx) if forward else (nx, cut)
    # At depth d from this face the donor liquid obeys
    # along*d <= intercept - across*y. Split where the velocity, the
    # face-plane distance, or the distance at the outer strip boundary vanishes.
    plane = (intercept / torch.where(across != 0., across, 1.)).clamp(0., 1.)
    plane = torch.where(across != 0., plane, 0.)
    knots = torch.stack((torch.zeros_like(c), *_quadratic_roots(a, b, c, 0.), plane,
                         *_quadratic_roots(along*a, along*b+across, along*c-intercept, 0.),
                         torch.ones_like(c))).clamp(0., 1.).sort(dim=0).values
    half = .5*knots.diff(dim=0)
    mid = knots[:-1]+half
    liquid, total = torch.zeros_like(c), torch.zeros_like(c)
    # Inside each interval the wet and total widths are at most quadratic.
    for y in (mid-half/math.sqrt(3.), mid+half/math.sqrt(3.)):
        width = ((a*y+b)*y+c).clamp_min(0.)
        level = intercept-across*y
        edge = (level / torch.where(along != 0., along, 1.)).clamp_min(0.).minimum(width)
        wet = torch.where(along > 0., edge, width-edge)
        wet = torch.where(along == 0., torch.where(level >= 0., width, 0.), wet)
        liquid += (half*wet).sum(dim=0)
        total += (half*width).sum(dim=0)
    return liquid, total


def _direct_phase_fluxes(nw, cw, ne, ce, courant):
    """Integrate both half-planes using distance from the upwind face."""
    east = courant >= 0.
    normal = torch.where(east[..., None], nw, ne)
    offset = torch.where(east, cw, ce)
    nx, ny = normal.unbind(dim=-1)
    # For eastward transfer use x = 1 - |C| s; for westward use x = |C| s.
    # Retain the supplied width even when 1 - |C| rounds to one.
    slope = -nx * courant
    intercept = torch.where(east, offset - nx, offset)
    liquid = courant * cut_area(slope, ny, intercept)
    gas = courant * cut_area(-slope, -ny, -intercept)
    return liquid, gas


def _disk_cap_area(area, radius, distance, width):
    ratio = (distance / radius.clamp_min(torch.finfo(area.dtype).tiny)).clamp(-1., 1.)
    cap = area / math.pi * (torch.acos(ratio) - ratio * (1. - ratio.square()).clamp_min(0.).sqrt())
    cap = torch.where(distance >= radius, 0., torch.where(distance <= -radius, area, cap))
    return cap.clamp_min(0.).minimum(width).minimum(area)


def disk_strip_moments(fraction, centre, width, *, axis=1, positive=True):
    """Area and vector first moment of an inscribed disk swept across one face.

    The donor is the unit square. The centre uses (x, y) in [0, 1] and the
    returned moment is integrated about the cell centre, in the same order.
    Axis 1 sweeps x and axis 0 sweeps y; positive selects the high face.
    """
    if axis not in (0, 1):
        raise ValueError("axis must be 0 (y) or 1 (x)")
    area = torch.as_tensor(fraction, dtype=torch.float64)
    position = torch.as_tensor(centre, dtype=area.dtype, device=area.device)
    if position.ndim == 0 or position.shape[-1] != 2:
        raise ValueError("disk centre must have two coordinates")
    width = torch.as_tensor(width, dtype=area.dtype, device=area.device)
    area, width, x, y = torch.broadcast_tensors(area, width, *position.unbind(-1))
    radius = torch.sqrt(area / math.pi)
    clearance = torch.minimum(torch.minimum(x, 1.-x), torch.minimum(y, 1.-y))
    if not bool(((radius <= clearance) & (width >= 0.) & (width <= 1.)).all()):
        raise ValueError("expected a disk contained in the unit cell and a width in [0, 1]")
    along = x if axis == 1 else y
    distance = (1.-along if positive else along) - width
    cap = _disk_cap_area(area, radius, distance, width)
    # The first moment about the disk centre follows by integrating
    # s * 2 sqrt(r² - s²) between the cut and the rim.
    first = (2./3.) * (radius.square() - distance.square()).clamp_min(0.).pow(1.5)
    if not positive:
        first = -first
    mx, my = cap * (x - .5), cap * (y - .5)
    if axis == 1:
        mx = mx + first
    else:
        my = my + first
    return cap, torch.stack((mx, my), dim=-1)


def _isolated_disk_fluxes(work, courant, liquid_flux, gas_flux):
    """Sweep a centred disk when all eight measured neighbours are the same pure phase."""
    centre = work[1:-1, 1:-1]
    surrounded_by_liquid = torch.ones_like(centre, dtype=torch.bool)
    surrounded_by_gas = surrounded_by_liquid.clone()
    for j, i in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 2)):
        neighbour = work[j:j + centre.shape[0], i:i + centre.shape[1]]
        surrounded_by_liquid &= neighbour == 1.
        surrounded_by_gas &= neighbour == 0.
    inclusion = torch.where(surrounded_by_liquid, 1. - centre, centre)
    eligible = ((surrounded_by_liquid | surrounded_by_gas)
                & (inclusion > 0.) & (inclusion <= math.pi / 4))
    if not eligible.any():
        return liquid_flux, gas_flux

    # A positive velocity exports across the cell's right face, a negative
    # velocity across its left face. At a shared face exactly one cell donates.
    rows, cols = torch.where(eligible)
    area = inclusion[rows, cols]
    is_gas = surrounded_by_liquid[rows, cols]
    radius = torch.sqrt(area / math.pi)
    for shift, sign in ((1, 1), (0, -1)):
        face = (rows + 1, cols + 1 + shift)
        width = (sign * courant[face]).clamp(0., 1.)
        distance = .5 - width
        cap = _disk_cap_area(area, radius, distance, width)
        liquid = sign * torch.where(is_gas, width - cap, cap)
        gas = sign * torch.where(is_gas, cap, width - cap)
        liquid_flux[face] = torch.where(width > 0., liquid, liquid_flux[face])
        gas_flux[face] = torch.where(width > 0., gas, gas_flux[face])
    return liquid_flux, gas_flux


def _sweep_impl(
    alpha: torch.Tensor,
    face_velocity: torch.Tensor,
    dt: float,
    h: float,
    axis: int,
    strict: bool,
    ledger: dict | None,
    reconstruction: str,
    half_velocity: torch.Tensor | None = None,
    linear_face_flux: bool = False,
    swept_depth_moments: bool = False,
    quadratic_face_flux: bool = False,
    reflect_x_walls: bool = False,
    compression_phase: torch.Tensor | None = None,
    direct_phase_flux: bool = False,
    isolated_disk_flux: bool = False,
) -> torch.Tensor:
    work = alpha if axis == 1 else alpha.T.contiguous()
    vel = face_velocity if axis == 1 else face_velocity.T.contiguous()
    ny, nx = work.shape
    lo = float(work.min().item())
    hi = float(work.max().item())
    if strict and (lo < -_ROUNDOFF or hi > 1.0 + _ROUNDOFF):
        raise ValueError(
            f"volume fraction left [0,1] between sweeps (min {lo:.6g}, max {hi:.6g}); "
            "this is a scheme defect, not roundoff"
        )
    if ledger is not None:
        ledger["gas_bounds_change"] += alpha - alpha.clamp(0., 1.)
    work = work.clamp(0.0, 1.0)
    if vel.shape != (ny, nx + 1):
        raise ValueError(f"face velocity shape {vel.shape} != {(ny, nx + 1)}")
    if reflect_x_walls and axis == 1:
        padded = torch.cat((work[:, :1], work, work[:, -1:]), dim=1)
    else:
        padded = torch.cat((work[:, -1:], work, work[:, :1]), dim=1)
    n_p, c_p = reconstruct(padded, method=reconstruction,
                           plane_tolerance=0. if direct_phase_flux else _EPS)
    cour = vel.to(torch.float64) * float(dt) / float(h)
    cmax = float(cour.abs().max().item())
    if cmax > 1.0 + 1e-12:
        raise ValueError(
            f"directional CFL {cmax:.4g} > 1: the swept strip must stay inside "
            "the donor cell"
        )
    C = cour.abs()
    nw, cw = n_p[:, :-1, :], c_p[:, :-1]  # west cell of each face
    ne, ce = n_p[:, 1:, :], c_p[:, 1:]  # east cell of each face
    # Signed flux: positive = crossing the face towards +x.  The magnitude is the
    # reconstructed liquid volume in the swept strip of the *upwind* cell.
    gas_flux = None
    if direct_phase_flux:
        flux, gas_flux = _direct_phase_fluxes(nw, cw, ne, ce, cour)
    elif half_velocity is None:
        flux = torch.where(
            cour >= 0.0,
            strip_volume(nw, cw, 1.0 - C, 1.0, axis=1),
            -strip_volume(ne, ce, 0.0, C, axis=1),
        )
    elif quadratic_face_flux:
        profile = half_velocity if axis == 1 else half_velocity.transpose(0, 1)
        profile = profile.to(torch.float64)*(dt/h)
        eastward, total = _quadratic_face_transfer(profile, nw, cw, forward=True)
        westward, _ = _quadratic_face_transfer(-profile, ne, ce, forward=False)
        flux = eastward-westward
        if ledger is not None:
            tag = "x" if axis == 1 else "y"
            gas = (total-eastward).clamp_min(0.)
            ledger["gas_positive_"+tag] = gas if axis == 1 else gas.T.contiguous()
            ledger["liquid_positive_"+tag] = eastward if axis == 1 else eastward.T.contiguous()
    elif linear_face_flux:
        endpoints = half_velocity if axis == 1 else half_velocity.transpose(0, 1)
        first, last = (endpoints.to(torch.float64) * (dt/h)).unbind(-1)
        eastward, total, pos_depth = _linear_face_transfer(first, last, nw, cw, forward=True, moments=swept_depth_moments)
        westward, _, neg_depth = _linear_face_transfer(-first, -last, ne, ce, forward=False, moments=swept_depth_moments)
        flux = eastward - westward
        if ledger is not None:
            tag = "x" if axis == 1 else "y"
            if swept_depth_moments:
                ledger["positive_depth_"+tag] = pos_depth if axis == 1 else pos_depth.transpose(0,1).contiguous()
                ledger["negative_depth_"+tag] = neg_depth if axis == 1 else neg_depth.transpose(0,1).contiguous()
            gas = (total - eastward).clamp_min(0.)
            ledger["gas_positive_"+tag] = gas if axis == 1 else gas.T.contiguous()
            ledger["liquid_positive_"+tag] = eastward if axis == 1 else eastward.T.contiguous()
    else:
        halves = half_velocity if axis == 1 else half_velocity.transpose(0, 1)
        speed = halves.to(torch.float64) * (dt/h)
        positive = speed >= 0.
        width = speed.abs()
        # Each equal-width strip selects its own donor from the local normal speed.
        normal = torch.where(positive[..., None], nw.unsqueeze(-2), ne.unsqueeze(-2))
        along, across = normal.unbind(dim=-1)
        offset = torch.where(positive, cw[..., None], ce[..., None])
        count = speed.shape[-1]
        height = 1. / count
        lower = torch.arange(count, dtype=speed.dtype, device=speed.device) * height
        offset = offset - along*torch.where(positive, 1.-width, 0.) - across*lower
        strip_liquid = height*speed*cut_area(along*width, height*across, offset)
        flux = strip_liquid.sum(dim=-1)
        if ledger is not None:
            tag = "x" if axis == 1 else "y"
            gas_positive = (height*speed-strip_liquid).clamp_min(0.).sum(dim=-1)
            liquid_positive = strip_liquid.clamp_min(0.).sum(dim=-1)
            ledger["gas_positive_"+tag] = gas_positive if axis == 1 else gas_positive.T.contiguous()
            ledger["liquid_positive_"+tag] = liquid_positive if axis == 1 else liquid_positive.T.contiguous()
    if isolated_disk_flux:
        if gas_flux is None:
            gas_flux = cour - flux
        flux, gas_flux = _isolated_disk_fluxes(work, cour, flux, gas_flux)
    if compression_phase is not None:
        # A full upwind cell contributes the entire face volume. Cancelling
        # two independently rounded volumes can leave a spurious gas sliver.
        left, right = padded[:, :-1], padded[:, 1:]
        if half_velocity is None:
            donor = torch.where(cour >= 0., left, right)
            pure_liquid, pure_gas = donor == 1., donor == 0.
        else:
            # Opposing subface velocities may select different donors.
            pure_liquid = (left == 1.) & (right == 1.)
            pure_gas = (left == 0.) & (right == 0.)
        flux = torch.where(pure_liquid, cour, torch.where(pure_gas, 0., flux))
        if gas_flux is not None:
            gas_flux = torch.where(pure_gas, cour, torch.where(pure_liquid, 0., gas_flux))
    if gas_flux is None and (ledger is not None or compression_phase is not None):
        gas_flux = cour - flux
    if ledger is not None:
        if half_velocity is not None:
            # Stored on the physical MAC faces, including the transposed sweep.
            tag = "x" if axis == 1 else "y"
            peak = _quadratic_peak(half_velocity) if quadratic_face_flux else half_velocity.abs().amax(dim=-1)
            ledger["peak_courant_"+tag] = peak * (dt/h)
        if axis == 1:
            ledger["gas_flux_x"] = gas_flux
        else:
            ledger["gas_flux_y"] = gas_flux.T.contiguous()
    # original cell j is padded cell j+1: west face = flux[j], east face = flux[j+1]
    # (inflow through the west face, outflow through the east face)
    net = flux[:, 1 : nx + 1] - flux[:, 0:nx]
    out = work - net
    if compression_phase is not None:
        mask = compression_phase if axis == 1 else compression_phase.T
        # alpha - div(liquid) + div(total) = alpha + div(gas).
        # Form the complement at each face before differencing.
        out = torch.where(mask.bool(), work + gas_flux.diff(dim=1), out)
    return out if axis == 1 else out.T.contiguous()


def advect_plic(
    alpha: torch.Tensor,
    u: torch.Tensor,
    v: torch.Tensor,
    dt: float,
    dx: float,
    dy: float,
    order: str = "xy",
    clip: bool = True,
    conservative_bounds: bool = False,
    diagnostics: dict | None = None,
    split_compression: bool | torch.Tensor = False,
    flux_ledger: dict | None = None,
    reconstruction: str = "youngs",
    *,
    half_face_velocities: bool = False,
    linear_face_flux: bool = False,
    swept_depth_moments: bool = False,
    subface_velocities: bool = False,
    quadratic_face_flux: bool = False,
    reflect_x_walls: bool = False,
    complementary_split_flux: bool = False,
    direct_phase_flux: bool = False,
    isolated_disk_flux: bool = False,
) -> torch.Tensor:
    """Advance ``alpha`` one step with PLIC geometric advection (dimensional split).

    Set reflect_x_walls for impermeable sidewalls and even scalar extension
    in the horizontal Youngs reconstruction stencil.

    With complementary_split_flux, apply split compression in liquid-dominant
    cells by differencing gas fluxes on the faces. Pure donor cells contribute
    their exact phase volume. With direct_phase_flux, integrate the liquid and gas
    strips separately for face-constant velocities, retaining nonzero donor fractions. Both options require split_compression.

    Parameters
    ----------
    alpha : (ny, nx) tensor
        Volume fraction; entries outside ``[0, 1]`` by more than ``1e-12``
        (roundoff) are **rejected**.
    u : (ny, nx+1) tensor — staggered x-face velocity (signed; back-flow is legal).
    v : (ny+1, nx) tensor — staggered y-face velocity.
    dt, dx, dy : floats; ``dt > 0`` and directional CFL ≤ 1 are enforced.
    order : ``"xy"`` or ``"yx"`` — sweep order.  Alternate it across steps to make
        the directional splitting symmetric in time (Strang-like).
    clip : bool
        Clamp roundoff-level excursions into ``[0, 1]``.  Pure geometry creates no
        new extremum, so any residual is ``~1e-16``; pass ``False`` to inspect the
        raw field (the negative-evidence tests do).
    conservative_bounds : bool
        Bound the field *between* the two directional sweeps instead of rejecting
        it, and repair the volume removed by the clipping (see
        :func:`_repair_bounds`).  Needed whenever the split velocity is not
        solenoidal in each direction alone — i.e. for any real flow field — and
        required by the bubble-rise benchmark, whose mass-conservation criterion
        is ``1e-6`` over the whole run.  Default ``False`` reproduces the
        historical strict behaviour (used by the interface-transport tests).
    split_compression : bool or boolean cell mask, optional
        For solenoidal velocities with conservative bounds, include the
        directional compression term with a phase indicator frozen for both
        sweeps. This preserves a pure phase under directional divergence. A
        cell mask restricts this correction to cells with solenoidal face fluxes.
    reconstruction : {"youngs", "elvira", "lvira", "elvira_l1", "lvira_l1"}, optional
        Select the interface normal estimator for each directional sweep.
    isolated_disk_flux : bool, optional
        For interior mixed cells surrounded by eight identical pure cells,
        sweep a centred circular inclusion in unit-cell coordinates if it fits.
        Re-evaluate eligibility each sweep. Requires face-constant velocities.
    half_face_velocities : bool, optional
        Supply two signed normal speeds per face as a final axis of length two,
        ordered by increasing tangential coordinate. Each speed sweeps one
        half-face rectangle. Their mean sets the mixture flux and compression.
        Each half-face must satisfy the directional CFL limit.
    subface_velocities : bool, optional
        Supply means on N equal-width strips per face (N ≥ 1), in increasing
        tangential order. Every strip has its own donor and CFL check.
    linear_face_flux : bool, optional
        Supply the two endpoint velocities on each face. Integrate the affine
        velocity profile against each donor plane, splitting at sign changes.
    quadratic_face_flux : bool, optional
        Supply speeds at the two endpoints and the midpoint, in the order
        lower, middle, upper. Integrate the quadratic profile over each donor
        PLIC cut and enforce the CFL bound at any interior extremum.
    swept_depth_moments : bool, optional
        Record the integrals of inward distance from the face for liquid and
        gas in each signed affine sweep, in unit-cell coordinates.
    flux_ledger : dict, optional
        Receive signed gas volumes crossing each face in one step, divided
        by cell volume (``gas_flux_x``, ``gas_flux_y``). Positive flux points
        along the positive coordinate. The local gas change equals minus
        their discrete differences plus ``gas_compression`` and
        ``gas_bounds_change``. The ledger also records ``first_axis`` and
        ``first_sweep_alpha`` for momentum transport on the same sweeps.
        Half-face transport additionally records the positive-direction
        gas and liquid volumes on each axis (gas_positive_x/y and liquid_positive_x/y).
    diagnostics : dict, optional
        Filled with ``sweeps`` (per-sweep clipped volume, ``|ΔV|/Σα``) and
        ``final_imbalance`` when ``conservative_bounds`` is on.

    Returns
    -------
    torch.Tensor
        Updated volume fraction, same shape/dtype/device as ``alpha``.
    """
    if reflect_x_walls and reconstruction != "youngs":
        raise ValueError("reflected x walls require Youngs reconstruction")
    # Strict guard: a field outside [0, 1] by more than roundoff is a defect and
    # is rejected; the ~1e-16 excursions a previous geometric step may leave are
    # projected, not used to mask an upstream error.
    validate_alpha(alpha, "alpha", tol=_ROUNDOFF)
    half_u = half_v = None
    if swept_depth_moments and (not linear_face_flux or flux_ledger is None):
        raise ValueError("swept depth moments require affine face flux and a flux ledger")
    if quadratic_face_flux and (linear_face_flux or half_face_velocities or subface_velocities):
        raise ValueError("select one face velocity representation")
    if subface_velocities and (linear_face_flux or half_face_velocities):
        raise ValueError("select one face velocity representation")
    if linear_face_flux and half_face_velocities:
        raise ValueError("choose endpoint or half-face centroid velocities")
    if quadratic_face_flux:
        if any(not isinstance(f, torch.Tensor) or f.ndim != 3 or f.shape[-1] != 3 for f in (u, v)):
            raise ValueError("quadratic face flux requires lower, middle and upper speeds")
        half_u, half_v = u.to(torch.float64), v.to(torch.float64)
        validate_velocity(_quadratic_peak(half_u), _quadratic_peak(half_v), dt, dx, dy)
        u = (half_u[..., 0] + 4*half_u[..., 1] + half_u[..., 2])/6
        v = (half_v[..., 0] + 4*half_v[..., 1] + half_v[..., 2])/6
    elif half_face_velocities or linear_face_flux or subface_velocities:
        if subface_velocities:
            if (any(not isinstance(f, torch.Tensor) or f.ndim != 3 or f.shape[-1] < 1 for f in (u, v))
                    or u.shape[-1] != v.shape[-1]):
                raise ValueError("supply the same positive strip count for both staggered components")
        elif any(not isinstance(f, torch.Tensor) or f.ndim != 3 or f.shape[-1] != 2 for f in (u, v)):
            raise ValueError("half-face velocities require two normal speeds per staggered face")
        validate_velocity(u.abs().amax(dim=-1), v.abs().amax(dim=-1), dt, dx, dy)
        half_u, half_v = u, v
        u, v = u.to(torch.float64).mean(dim=-1), v.to(torch.float64).mean(dim=-1)
    else:
        validate_velocity(u, v, dt, dx, dy, cfl_limit=1.0)
    if reflect_x_walls:
        wall_speeds = u if half_u is None else half_u
        if torch.any(wall_speeds[:, 0] != 0.) or torch.any(wall_speeds[:, -1] != 0.):
            raise ValueError("reflected x walls require zero normal face speeds")
    if order not in ("xy", "yx"):
        raise ValueError(f"order must be 'xy' or 'yx', got {order!r}")
    a = alpha.to(torch.float64)
    uu = u.to(torch.float64)
    vv = v.to(torch.float64)
    eligible = None
    if isinstance(split_compression, torch.Tensor):
        eligible = split_compression
        if eligible.dtype != torch.bool or eligible.shape != a.shape or eligible.device != a.device:
            raise ValueError("split compression mask must be boolean and match the phase grid and device")
        split_compression = True
    if isolated_disk_flux and half_u is not None:
        raise ValueError("isolated disk flux requires face-constant velocities")
    if direct_phase_flux and half_u is not None:
        raise ValueError("direct phase integration requires face-constant velocities")
    complementary_split_flux = complementary_split_flux or direct_phase_flux
    if complementary_split_flux and not split_compression:
        raise ValueError("complementary flux requires split compression")
    if split_compression and not conservative_bounds:
        raise ValueError("split compression requires conservative_bounds")
    ledger = None
    if flux_ledger is not None:
        ledger = dict(gas_compression=torch.zeros_like(a), gas_bounds_change=torch.zeros_like(a))
    compression = (a >= .5).to(a.dtype) if split_compression else None
    if eligible is not None:
        compression = compression*eligible
    target = float(a.sum()) if conservative_bounds else None
    moved = []
    axes = (1, 0) if order == "xy" else (0, 1)
    for axis in axes:
        faces, spacing = (uu, dx) if axis == 1 else (vv, dy)
        swept = _sweep_impl(a, faces, dt, spacing, axis, strict=not conservative_bounds,
                            ledger=ledger, reconstruction=reconstruction, half_velocity=half_u if axis == 1 else half_v,
                            linear_face_flux=linear_face_flux, swept_depth_moments=swept_depth_moments,
                            quadratic_face_flux=quadratic_face_flux, reflect_x_walls=reflect_x_walls,
                            compression_phase=compression if complementary_split_flux else None,
                            direct_phase_flux=direct_phase_flux, isolated_disk_flux=isolated_disk_flux)
        sweep_target = target
        if compression is not None or ledger is not None:
            divergence = faces.diff(dim=axis) * (dt/spacing)
            if ledger is not None:
                ledger["gas_compression"] += (divergence if compression is None
                                              else (1.0 - compression) * divergence)
            if compression is not None:
                change = compression * divergence
                if not complementary_split_flux:
                    swept = swept + change
                sweep_target = float(a.sum()) + float(change.sum())
        if conservative_bounds:
            bounded = _repair_bounds(swept, sweep_target)
            if ledger is not None:
                ledger["gas_bounds_change"] += swept - bounded
            moved.append(abs(float(bounded.sum()) - float(swept.sum()))
                         / max(float(target), 1e-300))
            a = bounded
        else:
            a = swept
        if ledger is not None and axis == axes[0]:
            ledger["first_axis"] = axis
            ledger["first_sweep_alpha"] = a
    if conservative_bounds and diagnostics is not None:
        diagnostics["sweeps"] = moved
        diagnostics["final_imbalance"] = abs(float(a.sum()) - target) / max(target, 1e-300)
    if clip and not conservative_bounds:
        bounded = a.clamp(0., 1.)
        if ledger is not None:
            ledger["gas_bounds_change"] += a - bounded
        a = bounded
    if ledger is not None:
        for axis_tag in ("x", "y"):
            for prefix in ("gas_positive_", "liquid_positive_", "peak_courant_", "positive_depth_", "negative_depth_"):
                key = prefix + axis_tag
                if key not in ledger:
                    flux_ledger.pop(key, None)
        flux_ledger.update(ledger)
    return a.to(dtype=alpha.dtype, device=alpha.device)


def advect_1d_step(
    alpha: torch.Tensor, speed: float, dt: float, dx: float, direction: int = 1
) -> torch.Tensor:
    """One-dimensional geometric transport step (periodic grid).

    This is the 1-D case of :func:`advect_plic`: it builds ``u = ±speed`` on a
    single-row grid and delegates to the same geometric sweep, so the interface
    orientation is inferred from the field itself.

    ``speed`` is a **magnitude** and must be ≥ 0 (:func:`validate_directional_speed`);
    ``direction`` (``+1`` / ``-1``) selects the sweep sense.

    Why not a closed-form flux ``Φ = clamp(α + C − 1, 0, C)``?  That formula
    hard-codes "liquid upstream of the face", which is right for the leading
    transition of a step but wrong for its trailing one (periodic domain or a
    finite band): there the liquid sits *downstream*, the strip at the downstream
    edge is empty, and the trailing interface is smeared by ``C·Δx`` per step
    (measured: 10–90 % width 24/48/96 cells at N = 32/64/128, and the band loops
    into the grid).  Letting the Youngs normal decide the orientation removes the
    assumption and gives a fixed one-cell transition at every resolution.
    """
    a = validate_alpha(alpha, "alpha").to(torch.float64)
    sp = validate_directional_speed(speed)
    if direction not in (1, -1):
        raise ValueError(f"direction must be +1 or -1, got {direction!r}")
    if float(dt) <= 0.0:
        raise ValueError(f"dt must be > 0, got {float(dt):.6g}")
    if float(dx) <= 0.0:
        raise ValueError(f"dx must be > 0, got {float(dx):.6g}")
    C = sp * float(dt) / float(dx)
    if C > 1.0 + 1e-12:
        raise ValueError(f"CFL {C:.4g} > 1 for a single 1-D geometric step")
    shape = a.shape
    flat = a.reshape(1, -1)
    n = flat.shape[1]
    u = torch.full((1, n + 1), float(direction) * sp, dtype=torch.float64)
    v = torch.zeros((2, n), dtype=torch.float64)
    out = advect_plic(flat, u, v, dt, dx, dx, order="xy", clip=True)
    return out.reshape(shape) if len(shape) > 1 else out.reshape(-1)


def interface_width_cells(
    alpha: torch.Tensor, axis: int = 0, lo: float = 0.1, hi: float = 0.9
) -> float:
    """Width (in cells) of a single 10 %–90 % transition band.

    Quantifies interface sharpness of a 1-D profile (or of the column-wise mean of
    a 2-D field).  The returned value is the length of the **longest contiguous
    run** of cells whose volume fraction is strictly inside ``(lo, hi)``: ``0`` for
    an unresolved step, ``1``–``2`` for a scheme that keeps the transition inside
    one cell, and growing as ``sqrt(t)`` for a diffusing scheme.

    Counting *contiguous* runs matters: a periodic grid carrying one step has two
    transitions (the step itself and the wrap-around), and summing their bands
    would double the measured width.
    """
    a = torch.as_tensor(alpha, dtype=torch.float64)
    if a.dim() == 2:
        a = a.mean(dim=axis)
    a = a.reshape(-1)
    inside = ((a > lo) & (a < hi)).tolist()
    best = run = 0
    for flag in inside:
        run = run + 1 if flag else 0
        best = max(best, run)
    return float(best)
