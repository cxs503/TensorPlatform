"""Algebraic VOF transport and two-phase physical properties.

This module provides the core volume-of-fluid (VOF) building blocks that bridge
the single-phase SIMPLE solver toward a two-phase (air-water) capability:

* :class:`VOFTransport` — donor-cell (CICSAM-like) bounded advection of the
  volume fraction ``alpha`` on a staggered MAC grid.  The scheme is
  *geometrically conservative*: the total phase volume is preserved to machine
  precision on any uniform Cartesian mesh.
* :func:`mixture_density` / :func:`mixture_viscosity` — volume-fraction-weighted
  physical properties.  Density uses a linear average; dynamic viscosity uses
  the *harmonic* mean to avoid spurious flux across the interface for large
  viscosity ratios.
* :func:`csf_surface_tension` — Brackbill continuous-surface-force (CSF) source
  term with a curvature computed from the smoothed volume fraction.  Gated by
  an explicit switch so single-phase regressions are bit-for-bit identical.

The transport is *algebraic* (no interface reconstruction / PLIC), matching the
SI-0B-G1 remediation scope: a donor-connection conservative format that is
sufficient for the static-interface, hydrostatic, and low-Re Stokes anchors.

All tensors are ``float64`` to stay consistent with :mod:`tensorfvm.solver`.
"""

from __future__ import annotations

import torch

__all__ = [
    "VOFTransport",
    "TwoPhaseProperties",
    "mixture_density",
    "mixture_viscosity",
    "csf_surface_tension",
    "interface_curvature",
    "interface_normal",
]


def _cell_center_velocity(
    u: torch.Tensor, v: torch.Tensor, ny: int, nx: int
) -> tuple[torch.Tensor, torch.Tensor]:
    """Interpolate staggered face velocities to cell centres."""
    uc = 0.5 * (u[:, :-1] + u[:, 1:])
    vc = 0.5 * (v[:-1, :] + v[1:, :])
    return uc, vc


def mixture_density(
    alpha: torch.Tensor, rho_liquid: float, rho_gas: float
) -> torch.Tensor:
    """Volume-fraction-weighted density:  rho = α·ρ_l + (1−α)·ρ_g."""
    return alpha * rho_liquid + (1.0 - alpha) * rho_gas


def mixture_viscosity(
    alpha: torch.Tensor, mu_liquid: float, mu_gas: float
) -> torch.Tensor:
    """Harmonic-mean dynamic viscosity (robust for large viscosity ratios).

    1/μ = α/μ_l + (1−α)/μ_g  →  μ = (μ_l·μ_g)/(α·μ_g + (1−α)·μ_l).
    """
    if mu_liquid == 0. or mu_gas == 0.:
        # A nonzero fraction of an inviscid phase gives zero harmonic
        # viscosity. A pure cell retains its own material property.
        return torch.where(alpha == 1., mu_liquid,
                           torch.where(alpha == 0., mu_gas, torch.zeros_like(alpha)))
    denom = alpha * mu_gas + (1.0 - alpha) * mu_liquid
    product = mu_liquid * mu_gas
    limits = torch.finfo(denom.dtype)
    if limits.tiny <= product <= limits.max and min(mu_liquid, mu_gas) >= limits.tiny:
        return product / denom

    # Work in units of the less viscous phase when the product cannot be
    # represented normally. Pure cells retain either endpoint even if the
    # ratio of the phase viscosities underflows in the field dtype.
    small, large = min(mu_liquid, mu_gas), max(mu_liquid, mu_gas)
    small_fraction = alpha if mu_liquid == small else 1. - alpha
    resistance = small_fraction + (1. - small_fraction) * (small / large)
    pure_large = small_fraction == 0.
    resistance = torch.where(pure_large, 1., resistance)
    return torch.where(pure_large, large, torch.full_like(resistance, small) / resistance)


def _interface_gradient(alpha: torch.Tensor, dx: float, dy: float):
    gx = torch.zeros_like(alpha)
    gy = torch.zeros_like(alpha)
    # x-derivative (central interior, one-sided at edges)
    gx[:, 1:-1] = (alpha[:, 2:] - alpha[:, :-2]) / (2.0 * dx)
    gx[:, 0] = (alpha[:, 1] - alpha[:, 0]) / dx
    gx[:, -1] = (alpha[:, -1] - alpha[:, -2]) / dx
    # y-derivative
    gy[1:-1, :] = (alpha[2:, :] - alpha[:-2, :]) / (2.0 * dy)
    gy[0, :] = (alpha[1, :] - alpha[0, :]) / dy
    gy[-1, :] = (alpha[-1, :] - alpha[-2, :]) / dy
    return gx, gy


def _gradient_magnitude(gx, gy):
    # Retain the usual sum-of-squares result whenever the square is normal.
    # hypot also resolves finite gradients whose squares underflow or overflow.
    squared = gx * gx + gy * gy
    ordinary = (squared >= torch.finfo(gx.dtype).tiny) & torch.isfinite(squared)
    nonzero = (gx != 0.) | (gy != 0.)
    use_hypot = nonzero & ~ordinary
    root = torch.sqrt(torch.where(ordinary, squared, 1.))
    robust = torch.hypot(torch.where(use_hypot, gx, 1.), torch.where(use_hypot, gy, 0.))
    return torch.where(nonzero, torch.where(ordinary, root, robust), 0.)


def _normalize_gradient(gx, gy, magnitude):
    denominator = torch.where(magnitude > 0., magnitude, 1.)
    return torch.stack((-gx / denominator, -gy / denominator), dim=-1)


def interface_normal(alpha: torch.Tensor, dx: float, dy: float) -> torch.Tensor:
    """Outward unit normal of the liquid phase via central differences.

    The normal points from liquid (α≈1) toward gas (α≈0):  n = −∇α/|∇α|.
    Edge differences use first-order one-sided stencils.
    """
    gx, gy = _interface_gradient(alpha, dx, dy)
    return _normalize_gradient(gx, gy, _gradient_magnitude(gx, gy))


def interface_curvature(alpha: torch.Tensor, dx: float, dy: float) -> torch.Tensor:
    """Mean curvature κ = ∇·n computed from the interface normal.

    Returns a (ny,nx) tensor.  Where |∇α|≈0 (pure phase) the curvature is 0.
    """
    gx, gy = _interface_gradient(alpha, dx, dy)
    grad_alpha = _gradient_magnitude(gx, gy)
    n = _normalize_gradient(gx, gy, grad_alpha)
    nx = n[..., 0]
    ny = n[..., 1]
    # ∂n_x/∂x
    dnx = torch.zeros_like(alpha)
    dnx[:, 1:-1] = (nx[:, 2:] - nx[:, :-2]) / (2.0 * dx)
    dnx[:, 0] = (nx[:, 1] - nx[:, 0]) / dx
    dnx[:, -1] = (nx[:, -1] - nx[:, -2]) / dx
    # ∂n_y/∂y
    dny = torch.zeros_like(alpha)
    dny[1:-1, :] = (ny[2:, :] - ny[:-2, :]) / (2.0 * dy)
    dny[0, :] = (ny[1, :] - ny[0, :]) / dy
    dny[-1, :] = (ny[-1, :] - ny[-2, :]) / dy
    div_n = dnx + dny
    # Zero curvature in pure-phase regions (where gradient is negligible)
    grad_mag_max = float(grad_alpha.max())
    if grad_mag_max > 0:
        mask = grad_alpha > (1e-8 * grad_mag_max)
        div_n = div_n * mask
    return div_n


def csf_surface_tension(
    alpha: torch.Tensor,
    sigma: float,
    dx: float,
    dy: float,
    enabled: bool = True,
) -> torch.Tensor:
    """Brackbill continuous-surface-force source:  f = σ·κ·∇α.

    Returns a (ny, nx, 2) body-force array.  When *enabled* is False (or
    *sigma* is zero) returns zeros — guaranteeing single-phase bit-identical
    behaviour.
    """
    ny, nx = alpha.shape
    if not enabled or sigma == 0.0:
        return torch.zeros(ny, nx, 2, dtype=alpha.dtype, device=alpha.device)
    kappa = interface_curvature(alpha, dx, dy)
    grad = torch.zeros(ny, nx, 2, dtype=alpha.dtype, device=alpha.device)
    gx = torch.zeros_like(alpha)
    gy = torch.zeros_like(alpha)
    gx[:, 1:-1] = (alpha[:, 2:] - alpha[:, :-2]) / (2.0 * dx)
    gx[:, 0] = (alpha[:, 1] - alpha[:, 0]) / dx
    gx[:, -1] = (alpha[:, -1] - alpha[:, -2]) / dx
    gy[1:-1, :] = (alpha[2:, :] - alpha[:-2, :]) / (2.0 * dy)
    gy[0, :] = (alpha[1, :] - alpha[0, :]) / dy
    gy[-1, :] = (alpha[-1, :] - alpha[-2, :]) / dy
    grad[..., 0] = gx
    grad[..., 1] = gy
    force = sigma * kappa[..., None] * grad
    return force


def smooth_alpha(alpha: torch.Tensor, iterations: int = 3) -> torch.Tensor:
    """Brackbill--Kothe--Zemach (1992) interface smoothing of the colour field.

    One pass is the separable kernel ``[1/4, 1/2, 1/4]`` in each direction, i.e.
    the discrete approximation of a Gaussian of width ``~sqrt(iterations/2)``
    cells.  Brackbill et al. recommend convolving the colour function before
    differentiating it because the grid-scale ``alpha`` profile makes the
    normals -- and therefore the curvature ``kappa = div n`` -- a grid-noise
    amplifier.  ``iterations=0`` returns the input unchanged (legacy path).
    Edges use a zero-gradient copy so the total volume fraction is unchanged in
    the interior and pure-phase cells stay exactly 0/1.
    """
    if iterations < 0:
        raise ValueError("iterations must be >= 0")
    out = alpha
    for _ in range(iterations):
        b = out.clone()
        b[:, 1:-1] = 0.25 * out[:, :-2] + 0.5 * out[:, 1:-1] + 0.25 * out[:, 2:]
        b[1:-1, :] = 0.25 * b[:-2, :] + 0.5 * b[1:-1, :] + 0.25 * b[2:, :]
        out = b
    return out


def facet_surface_stress_forces(alpha, sigma, dx, dy, *, phase_moments=None, align_moment_normals=False):
    """MAC divergence of the reconstructed interfacial stress σ t⊗t per cell area.

    Normal stresses live at cell centres and shear stress is shared at vertices.
    Boundary vertices carry zero tangential traction. An isolated closed interface
    therefore exchanges no total linear or angular momentum with the domain.
    """
    from .two_phase_curvature import _facet_geometry

    length, _, _, nx, ny = _facet_geometry(alpha, dx, dy, phase_moments, align_moment_normals)
    density = sigma * min(dx, dy) / (dx * dy) * length
    xx = density * ny.square()
    yy = density * nx.square()
    xy = -density * nx * ny
    vertex = alpha.new_zeros((alpha.shape[0] + 1, alpha.shape[1] + 1), dtype=xy.dtype)
    vertex[1:-1, 1:-1] = .25 * (xy[:-1, :-1] + xy[:-1, 1:] + xy[1:, :-1] + xy[1:, 1:])
    fx = xx.diff(dim=1) / dx + vertex[:, 1:-1].diff(dim=0) / dy
    fy = yy.diff(dim=0) / dy + vertex[1:-1, :].diff(dim=1) / dx
    return fx, fy


def sharp_facet_pressure_forces(alpha, sigma, dx, dy, *, phase_moments=None,
                                align_moment_normals=False, facet_radius=2):
    """Apply a sharp pressure jump on MAC faces that separate unlike phase centres.

    A liquid fraction of 1/2 places the centre on the interface and splits the jump.
    Interpolate the fitted curvature to the half-fraction crossing of the two
    cell averages. Each centre-to-centre segment carries at most one jump.
    """
    from .two_phase_curvature import facet_normal_curvature

    curvature = facet_normal_curvature(alpha, dx, dy, preserve_enclosed=True,
                                        phase_moments=phase_moments, align_moment_normals=align_moment_normals,
                                        facet_radius=facet_radius)
    liquid = .5 * ((alpha > .5).to(curvature.dtype) + (alpha >= .5).to(curvature.dtype))
    forces = []
    for axis, spacing in ((1, dx), (0, dy)):
        size = alpha.shape[axis] - 1
        first = alpha.narrow(axis, 0, size)
        change = alpha.diff(dim=axis)
        jump = liquid.diff(dim=axis)
        fraction = (.5 - first) / torch.where(jump != 0., change, 1.)
        face = torch.lerp(curvature.narrow(axis, 0, size), curvature.narrow(axis, 1, size),
                          fraction.to(curvature.dtype).clamp(0., 1.))
        forces.append(sigma * face * jump / spacing)
    return tuple(forces)


def balanced_csf_face_forces(
    alpha: torch.Tensor,
    sigma: float,
    dx: float,
    dy: float,
    *,
    smoothing: int = 3,
    curvature: str = "divergence",
    right_angle_sidewalls: bool = False,
    mixed_cell_weighting: bool = False,
    phase_moments: torch.Tensor | None = None,
    align_moment_normals: bool = False,
    facet_radius: int = 2,
) -> tuple:
    """Balanced-force (Francois et al. 2006) CSF force sampled on MAC faces.

    Returns ``(f_u, f_v)`` of shapes ``(ny, nx-1)`` and ``(ny-1, nx)`` -- the
    same face layout the projection's ``(1/rho) dp/dx`` correction uses.

    The legacy path averaged the *cell-centred* force
    ``sigma*kappa*grad(alpha)`` onto the faces.  That average is not
    proportional to the two-point face difference ``alpha_R - alpha_L`` the
    pressure gradient is built from, so the discrete surface force has a
    non-zero curl and the projection cannot cancel it: the residual drives
    spurious currents that grow with the resolution.  Here the force on a face
    is ``sigma * kappa_face * (alpha_R - alpha_L)/dx`` with the *same* two-point
    stencil as the pressure gradient, so for a uniform ``kappa`` the pressure
    field ``p = sigma*kappa*alpha`` cancels it exactly and the interface stays
    at rest to round-off (``docs/two-phase-csf-balance/``).
    When right_angle_sidewalls is enabled, the phase field is reflected evenly
    about each vertical wall for curvature reconstruction (90-degree contact).
    The force is still applied on the original interior MAC faces.
    With mixed_cell_weighting, interpolate curvature with cell weights
    alpha*(1-alpha). If both cells are pure, use their arithmetic mean.
    Facet models optionally use phase_moments[..., 0:2], the centred unit-cell
    first moments of the alpha phase, to orient the reconstructed facets.
    align_moment_normals reduces the influence of directions that disagree
    with the volume-fraction reconstruction.
    """
    if facet_radius != 2 and curvature not in ("facet_normal", "oriented_facet", "component_facet"):
        raise ValueError("facet_radius applies to facet curvature models")
    physical_alpha = alpha
    if align_moment_normals and phase_moments is None:
        raise ValueError("moment-normal alignment requires phase moments")
    if phase_moments is not None:
        if curvature not in ("facet_normal", "oriented_facet", "component_facet"):
            raise ValueError("phase moments require a facet curvature model")
        if phase_moments.shape != (*alpha.shape, 2):
            raise ValueError("supply two centred phase moments per cell")
    if right_angle_sidewalls:
        # Repeat the cell-centred even reflection for domains narrower than
        # the stencil. Include smoothing and the following normal derivatives.
        width = max(6 if curvature == "component_facet" else 5, smoothing+3)
        nx = alpha.shape[1]
        columns = torch.arange(-width, nx+width, device=alpha.device).remainder(2*nx)
        source = torch.minimum(columns, 2 * nx - 1 - columns)
        alpha = alpha.index_select(1, source)
        if phase_moments is not None:
            phase_moments = phase_moments.to(device=alpha.device).index_select(1, source)
            phase_moments[..., 0] *= torch.where(columns < nx, 1., -1.)
    if curvature in ("graph_height", "graph_variational"):
        from .two_phase_curvature import graph_height_curvature
        kappa = graph_height_curvature(alpha, dx, dy, smoothing=smoothing,
                                      variational=curvature == "graph_variational")
    elif curvature in ("facet_normal", "oriented_facet", "component_facet"):
        from .two_phase_curvature import facet_normal_curvature
        kappa = facet_normal_curvature(alpha, dx, dy, smoothing=smoothing,
                                      oriented=curvature == "oriented_facet",
                                      preserve_enclosed=curvature == "component_facet", phase_moments=phase_moments,
                                      align_moment_normals=align_moment_normals, facet_radius=facet_radius)
    elif curvature in ("adaptive_height", "height_facet", "height_fourth", "height_circular", "height_circular_extended", "height_circular_fitted_extension", "height_circular_resolved_extension", "height_circular_length_extension", "height_circular_angular_extension", "height_circular_local_length_extension", "height_circular_length_weighted_frame_extension", "height_circular_weighted_frame_extension", "height_circular_facet_midpoint_extension", "height_circular_integrated_segment_extension", "height_circular_projected_average_extension", "height_circular_limited_extension", "height_circular_tangent_force_extension", "height_circular_arc_average_extension", "height_circular_opposite_extension", "height_variational", "height_parabola", "height_bracketed", "height_weighted_parabola"):
        from .two_phase_curvature import adaptive_height_curvature
        kappa = adaptive_height_curvature(alpha, dx, dy, smoothing=smoothing,
                                          facet_fallback=curvature in ("height_facet","height_variational","height_parabola", "height_bracketed", "height_weighted_parabola"),
                                          weighted_frame=curvature in ("height_weighted_parabola", "height_circular_weighted_frame_extension",
                                                                       "height_circular_length_weighted_frame_extension"),
                                          bracketed=curvature == "height_bracketed",
                                          parabola_fallback=curvature in ("height_parabola", "height_circular", "height_circular_extended", "height_circular_fitted_extension", "height_circular_resolved_extension"),
                                          circular_graph=curvature == "height_circular",
                                          extend_circular_graph=curvature == "height_circular_extended",
                                          fitted_donors=curvature == "height_circular_fitted_extension",
                                          facet_midpoint=curvature in ("height_circular_facet_midpoint_extension", "height_circular_integrated_segment_extension"),
                                          limited_extension=curvature == "height_circular_limited_extension",
                                          tangent_force=curvature == "height_circular_tangent_force_extension",
                                          arc_average=curvature == "height_circular_arc_average_extension",
                                          projected_average=curvature == "height_circular_projected_average_extension",
                                          integrate_segments=curvature == "height_circular_integrated_segment_extension",
                                          resolved_donors=curvature in ("height_circular_resolved_extension", "height_circular_weighted_frame_extension", "height_circular_facet_midpoint_extension", "height_circular_integrated_segment_extension"),
                                          length_weighted_donors=curvature in ("height_circular_length_extension",
                                                                              "height_circular_length_weighted_frame_extension"),
                                          angular_donors=curvature == "height_circular_angular_extension",
                                          include_receiver_facet=curvature == "height_circular_local_length_extension",
                                          opposite_donors=curvature == "height_circular_opposite_extension",
                                          fourth_order=curvature == "height_fourth", variational=curvature == "height_variational")
    elif curvature in ("height_function", "hf"):
        from .two_phase_curvature import height_function_curvature
        kappa = height_function_curvature(alpha, dx, dy)
    elif curvature in ("divergence", "div_n", "legacy"):
        kappa = interface_curvature(smooth_alpha(alpha, smoothing), dx, dy)
    else:
        raise ValueError(
            f"unknown curvature model {curvature!r}; "
            "expected 'divergence', 'height_function', 'adaptive_height', 'facet_normal', 'oriented_facet', 'component_facet', 'height_fourth', 'height_circular', 'height_circular_extended', 'height_circular_fitted_extension', 'height_circular_resolved_extension', 'height_circular_length_weighted_frame_extension', 'height_circular_weighted_frame_extension', 'height_circular_length_extension', 'height_circular_angular_extension', 'height_circular_local_length_extension', 'graph_height', 'graph_variational', 'height_variational', 'height_parabola', 'height_weighted_parabola', 'height_bracketed' or 'height_facet'")
    if right_angle_sidewalls:
        kappa = kappa[:, width:width+nx]
        alpha = physical_alpha
    if mixed_cell_weighting:
        weights = alpha * (1.0 - alpha)

        def force(left, right, spacing):
            wl, wr = weights[left], weights[right]
            total = wl + wr
            valid = total > 0
            # Barycentric form preserves a constant curvature exactly.
            fraction = torch.where(valid, wr / torch.where(valid, total, 1.0), 0.5)
            face_curvature = torch.lerp(kappa[left], kappa[right], fraction)
            return sigma * face_curvature * (alpha[right] - alpha[left]) / spacing

        fx = force((slice(None), slice(None, -1)), (slice(None), slice(1, None)), dx)
        fy = force(slice(None, -1), slice(1, None), dy)
        return fx, fy
    f_u = sigma * 0.5 * (kappa[:, :-1] + kappa[:, 1:]) * (alpha[:, 1:] - alpha[:, :-1]) / dx
    f_v = sigma * 0.5 * (kappa[:-1, :] + kappa[1:, :]) * (alpha[1:, :] - alpha[:-1, :]) / dy
    return f_u, f_v


class TwoPhaseProperties:
    """Container for two-phase physical-property pairs and CSF switch."""

    def __init__(
        self,
        rho_liquid: float,
        rho_gas: float,
        mu_liquid: float,
        mu_gas: float,
        sigma: float = 0.0,
        surface_tension: bool = False,
    ):
        self.rho_liquid = float(rho_liquid)
        self.rho_gas = float(rho_gas)
        self.mu_liquid = float(mu_liquid)
        self.mu_gas = float(mu_gas)
        self.sigma = float(sigma)
        self.surface_tension = bool(surface_tension)

    def density(self, alpha: torch.Tensor) -> torch.Tensor:
        return mixture_density(alpha, self.rho_liquid, self.rho_gas)

    def viscosity(self, alpha: torch.Tensor) -> torch.Tensor:
        return mixture_viscosity(alpha, self.mu_liquid, self.mu_gas)

    def csf(self, alpha: torch.Tensor, dx: float, dy: float) -> torch.Tensor:
        return csf_surface_tension(
            alpha, self.sigma, dx, dy, enabled=self.surface_tension
        )


class VOFTransport:
    """Donor-cell (contribution-acceptor) conservative VOF advection.

    The volume fraction ``alpha`` is stored at cell centres on the same
    (ny, nx) grid as the pressure in :class:`~tensorfvm.solver.SimpleSolver`.
    Face fluxes are computed from the staggered face velocities ``u`` (east
    faces, shape (ny, nx+1)) and ``v`` (north faces, shape (ny+1, nx)).

    Two face-value options are available via ``scheme``:

    ``scheme="blend"`` (default, historical behaviour, kept bit-for-bit):

        f_face = f_donor + C·(f_acceptor − f_donor)

    where C is the local Courant number.  For a smooth field the discrete symbol
    of this stencil is  G = (1−C+2C²) + (C−2C²)cosθ − iC sinθ, with
    |G|² = 1 + (3C²−C)θ² + O(θ⁴).  It is therefore **von Neumann stable only for
    C ≤ 1/3**, and its effective numerical diffusion is (uΔx/2)(1−3C) — i.e.
    anti-diffusive for C > 1/3.  The α∈[0,1] clip and the pure-donor pinning act as
    a hard limiter that keeps sharp interfaces bounded, but they cannot preserve
    accuracy (nor exact conservation) for smooth fields above that limit.
    See ``tensorfvm.verification.vof_transport_audit`` for the measurements.

    ``scheme="upwind"`` (classical donor-cell / first-order upwind):

        f_face = f_donor

    G = 1 − C(1−cosθ) − iC sinθ, stable for all 0 ≤ C ≤ 1, exact at C = 1, with
    numerical diffusion (uΔx/2)(1−C).  Recommended whenever the VOF Courant
    number can exceed 1/3 (the two-phase solver default is 0.5).

    Both options are conservative in flux form and preserve total phase volume to
    machine precision when the velocity field is divergence-free and the clip is
    inactive (sharp interfaces can activate the clip; see the audit for measured
    drift).
    """

    def __init__(
        self,
        ny: int,
        nx: int,
        dx: float,
        dy: float,
        device: str = "cpu",
        scheme: str = "blend",
    ):
        if scheme not in ("blend", "upwind"):
            raise ValueError(
                f"unknown VOF scheme {scheme!r}; expected 'blend' or 'upwind'"
            )
        self.ny = ny
        self.nx = nx
        self.dx = float(dx)
        self.dy = float(dy)
        self.device = device
        self.scheme = scheme
        # Face-value blend weight: 1 = Courant-weighted donor/acceptor blend (legacy
        # default, bit-for-bit unchanged), 0 = classic donor-cell (first-order upwind).
        self._blend = 1.0 if scheme == "blend" else 0.0
        self._dt = None

    def face_flux_x(self, u: torch.Tensor) -> torch.Tensor:
        """Volumetric flux through east faces:  F_e = u·dy."""
        return u * self.dy

    def face_flux_y(self, v: torch.Tensor) -> torch.Tensor:
        """Volumetric flux through north faces:  F_n = v·dx."""
        return v * self.dx

    def _donor_face_alpha_x(
        self, alpha: torch.Tensor, flux: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Donor/acceptor face values for x-faces (shape ny×(nx+1)).

        Returns (donor, acceptor, cour) where each has shape (ny, nx+1).
        face j lies between cell j-1 (west) and cell j (east).
        """
        ny, nx = alpha.shape
        west = torch.empty((ny, nx + 1), dtype=alpha.dtype, device=alpha.device)
        east = torch.empty((ny, nx + 1), dtype=alpha.dtype, device=alpha.device)
        west[:, 1:] = alpha  # west cell of face j is cell j-1
        west[:, 0] = alpha[:, 0]  # ghost (zero-gradient)
        east[:, :-1] = alpha  # east cell of face j is cell j
        east[:, -1] = alpha[:, -1]  # ghost
        pos = (flux >= 0).to(alpha.dtype)
        donor = pos * west + (1.0 - pos) * east
        acceptor = pos * east + (1.0 - pos) * west
        return donor, acceptor, pos

    def _donor_face_alpha_y(
        self, alpha: torch.Tensor, flux: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Donor/acceptor face values for y-faces (shape (ny+1)×nx).

        Returns (donor, acceptor, pos) where each has shape (ny+1, nx).
        face i lies between cell i-1 (south) and cell i (north).
        """
        ny, nx = alpha.shape
        south = torch.empty((ny + 1, nx), dtype=alpha.dtype, device=alpha.device)
        north = torch.empty((ny + 1, nx), dtype=alpha.dtype, device=alpha.device)
        south[1:, :] = alpha
        south[0, :] = alpha[0, :]
        north[:-1, :] = alpha
        north[-1, :] = alpha[-1, :]
        pos = (flux >= 0).to(alpha.dtype)
        donor = pos * south + (1.0 - pos) * north
        acceptor = pos * north + (1.0 - pos) * south
        return donor, acceptor, pos

    def advect(
        self,
        alpha: torch.Tensor,
        u: torch.Tensor,
        v: torch.Tensor,
        dt: float,
    ) -> torch.Tensor:
        """Advance alpha by one explicit donor-cell step.

        Conservation:  α_new = α_old − (dt/V)·[ΣF_face·α_face]

        where V = dx·dy is the cell volume and F_face is the volumetric
        face flux.  Stability: ``scheme="blend"`` (default) is von Neumann stable only for
        CFL ≤ 1/3; ``scheme="upwind"`` is stable for CFL ≤ 1 (exact at CFL = 1).
        """
        cell_vol = self.dx * self.dy
        Fe = u * self.dy  # east-face volumetric flux (ny, nx+1)
        Fn = v * self.dx  # north-face volumetric flux (ny+1, nx)

        # --- x-direction face values (east faces, nx+1) ---
        donor_x, acceptor_x, pos_x = self._donor_face_alpha_x(alpha, Fe)
        cour_x = (Fe * dt / cell_vol).abs()
        af_x = donor_x + self._blend * cour_x * (acceptor_x - donor_x)
        # Pin face value to donor when donor is pure (α=0 or 1) to prevent
        # spurious mixing at sharp interfaces that breaks global conservation.
        pure_x = (donor_x <= 0.0) | (donor_x >= 1.0)
        af_x = torch.where(pure_x, donor_x, af_x)
        af_x = af_x.clamp(0.0, 1.0)

        # --- y-direction face values (north faces, ny+1) ---
        donor_y, acceptor_y, pos_y = self._donor_face_alpha_y(alpha, Fn)
        cour_y = (Fn * dt / cell_vol).abs()
        af_y = donor_y + self._blend * cour_y * (acceptor_y - donor_y)
        pure_y = (donor_y <= 0.0) | (donor_y >= 1.0)
        af_y = torch.where(pure_y, donor_y, af_y)
        af_y = af_y.clamp(0.0, 1.0)

        # Net outflux: east - west + north - south
        # Cell j: east face j+1, west face j, north face j, south face j
        net_flux_x = Fe[:, 1:] * af_x[:, 1:] - Fe[:, :-1] * af_x[:, :-1]
        net_flux_y = Fn[1:, :] * af_y[1:, :] - Fn[:-1, :] * af_y[:-1, :]
        alpha_new = alpha - dt / cell_vol * (net_flux_x + net_flux_y)
        return alpha_new.clamp(0.0, 1.0)

    def total_volume(self, alpha: torch.Tensor) -> float:
        """Total liquid volume:  V = Σ α·dx·dy."""
        return float(alpha.sum().item() * self.dx * self.dy)

    def volume_drift(
        self, alpha: torch.Tensor, initial_volume: float
    ) -> float:
        """Absolute volume drift relative to the initial value."""
        return abs(self.total_volume(alpha) - initial_volume)
