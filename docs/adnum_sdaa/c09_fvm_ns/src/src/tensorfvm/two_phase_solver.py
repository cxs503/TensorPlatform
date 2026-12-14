"""Two-phase VOF solver: variable-property SIMPLE with algebraic VOF transport.

This module extends the staggered MAC SIMPLE framework of
:class:`~tensorfvm.solver.SimpleSolver` to handle two-phase (liquid/gas) flows
with volume-of-fluid interface capturing.

Design principles
-----------------
1. **Config-gated single-phase regression**: when ``two_phase=False`` the solver
   delegates to the original :class:`SimpleSolver` path, guaranteeing
   bit-for-bit identical results to the single-phase baseline.

2. **Variable-property momentum**: density and viscosity are computed from the
   volume fraction field ``alpha`` at every SIMPLE step (linear mean for ρ,
   harmonic mean for μ).

3. **VOF transport**: the volume fraction is advected with a donor-cell
   conservative scheme (see :class:`~tensorfvm.two_phase_vof.VOFTransport`)
   after each velocity correction.  Transport is bounded for CFL ≤ 1.

4. **Gravity & hydrostatics**: a body-force source ``ρ·g`` is added to the
   vertical momentum equation, enabling the hydrostatic-pressure and
   static-interface anchors.

5. **Surface tension**: the Brackbill CSF term (see
   :func:`~tensorfvm.two_phase_vof.csf_surface_tension`) is an optional source,
   gated by ``surface_tension`` in :class:`~tensorfvm.two_phase_vof.TwoPhaseProperties`.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

import torch

from .solver import _neighbors
from .two_phase_vof import (
    VOFTransport,
    TwoPhaseProperties,
    balanced_csf_face_forces,
    facet_surface_stress_forces,
    sharp_facet_pressure_forces,
    mixture_density,
    mixture_viscosity,
)
from .free_surface_bc import FreeSurfaceBC
from .vof_plic import (advect_plic, centreline_liquid_fractions, pressure_link_liquid_fractions, pressure_strip_face_densities, interface_height_offsets, linear_half_face_velocities,
                       planar_shear_fraction, vertex_liquid_fraction)
from .registry import capability


@dataclass
class GridConfig:
    """Minimal grid configuration for the two-phase solver.

    This avoids the single-phase :class:`SolverConfig` constraint that
    ``inlet_velocity > 0``, which is inappropriate for closed-domain
    two-phase problems (static interface, hydrostatics, bubble rise).
    """

    nx: int = 40
    ny: int = 40
    length: float = 1.0
    height: float = 1.0
    device: str = "cpu"
    velocity_relaxation: float = 0.7
    pressure_relaxation: float = 0.3
    max_iterations: int = 1000
    tolerance: float = 1e-6
    time_step: float | None = None
    inlet_velocity: float = 0.0  # 0 for closed domains
    cylinder_radius: float | None = None
    cylinder_x: float = 0.5
    cylinder_y: float = 0.5
    density: float = 1.0  # reference density (not used when two_phase enabled)

    def __post_init__(self):
        if self.nx < 2 or self.ny < 2:
            raise ValueError("nx and ny must be >= 2")
        if self.length <= 0 or self.height <= 0:
            raise ValueError("length and height must be positive")


@dataclass
class TwoPhaseConfig:
    """Configuration for the two-phase VOF solver.

    When ``enabled=False``, the solver is single-phase and all two-phase
    fields are dormant — the base :class:`SimpleSolver` path is used.
    """

    enabled: bool = False
    # Phase properties
    rho_liquid: float = 1000.0
    rho_gas: float = 1.0
    mu_liquid: float = 1.0e-3
    mu_gas: float = 1.0e-5
    sigma: float = 0.0  # surface tension coefficient
    surface_tension: bool = False
    # Gravity (m/s²), pointing in −y
    gravity: float = 0.0
    # Free-surface boundary conditions
    top_atmosphere: bool = True
    bottom_wall: bool = True
    side_outlet: bool = False
    # VOF transport
    vof_cfl_limit: float = 0.5
    #: Interface transport scheme.  ``"upwind"`` is the historical donor-cell
    #: blended transport. "donor_cell" selects pure first-order upwind
    #: transport of :class:`~tensorfvm.two_phase_vof.VOFTransport`;
    #: ``"plic"`` uses the geometric PLIC reconstruction of
    #: :mod:`tensorfvm.vof_plic` (sharp interface, conservative, bounded).
    vof_scheme: str = "upwind"
    #: Momentum advection (``u·∇u``) in the transient projection predictor.
    #: The historical predictor carried only diffusion + pressure + gravity +
    #: CSF, i.e. it integrated a Stokes-like momentum balance.  That is
    #: adequate for hydrostatics, capillary and dam-break anchors, but it
    #: cannot represent the inertia that sets the terminal velocity of a rising
    #: bubble (it would return the creeping-flow value instead).  ``False``
    #: (default) keeps every existing caller bit-for-bit unchanged.
    momentum_advection: bool = False
    #: Accuracy of the advective acceleration when ``momentum_advection`` is on.
    #:
    #: * ``"upwind"`` (default, historical): first-order upwind on the MAC
    #:   faces.  Bounded for CFL <= 1 but carries a numerical viscosity of
    #:   ``|u| dx / 2`` on the *advected* velocity, which for a dam-break surge
    #:   at 8 mm resolution is an effective Reynolds number of a few tens --
    #:   enough to hold the front back.
    #: * ``"limited2"``: second-order one-sided (upwind-biased) difference with
    #:   a minmod-class limiter on the reconstruction slope.  Exact for a
    #:   linearly varying face velocity, degrades to ``"upwind"`` at extrema and
    #:   across a sign change, so it cannot create a new extremum next to the
    #:   density jump.  See :meth:`TwoPhaseSolver._advective_accel`.
    #: * ``"plic_mass"``: use the same integrated geometric phase mass fluxes
    #:   for phase transport and donor momentum on the mixed-wall MAC grid.
    #: * "plic_fct" adds bounded shared antidiffusive momentum fluxes to the donor sweeps.
    #: * "plic_unsplit_fct" applies transverse prediction and a shared two-axis limiter.
    #: * "plic_bounded_fct" also mixes incoming momentum into transfers that exceed donor mass.
    #: * "plic_material_fct" fits gas/liquid velocities and transports their momenta separately.
    momentum_advection_scheme: str = "upwind"
    #: How the body force and the pressure are split.
    #:
    #: * ``"total"`` (historical default): the momentum equation carries the
    #:   *total* pressure ``p`` and the full gravitational acceleration ``-g``.
    #: * ``"reduced"``: the momentum equation carries the *dynamic* pressure
    #:   ``p_dyn = p + ρ_ref g y`` and the buoyancy acceleration
    #:   ``((ρ - ρ_ref)/ρ)·g`` with ``ρ_ref = ρ_liquid``.
    #:
    #: The two are algebraically equivalent for the continuous equations, but
    #: not for the discrete incremental-projection scheme used here: the
    #: corrector solves ``∇·(1/ρ ∇φ) = ∇·u*/Δt`` and the update ``p ← p + φ``
    #: annihilates every pressure field whose ``(1/ρ)∇p`` is discretely
    #: divergence-free.  A hydrostatic head over a *uniform* liquid column is
    #: exactly such a field, so with ``"total"`` a pool at rest is not
    #: supported: it free-falls (measured: ``|v|`` grows linearly from rest,
    #: see ``tests/test_bubble_rise.py::test_hydrostatic_pool_stays_at_rest``).
    #: ``"reduced"`` moves the head out of the pressure and leaves a body force
    #: that vanishes in a uniform liquid, so a static pool is an exact solution
    #: and the pressure stays O(dynamic).  Any caller with ``gravity != 0`` and
    #: a free surface should use ``"reduced"``.
    pressure_form: str = "total"
    #: Reuse the previous step's pressure correction as the initial guess of
    #: the CG solve.  Two-phase Poisson systems (1/rho contrast of 10-1000)
    #: need several hundred Jacobi-preconditioned CG iterations from a zero
    #: guess; consecutive time steps differ little, so the warm start removes
    #: most of that cost (measured on a 120x240 bubble grid: 780 -> 45
    #: iterations).  The iterate is *the same* linear system either way — the
    #: flag only changes how many iterations are spent getting there, and the
    #: solve still runs to its own residual target.  ``False`` (default) keeps
    #: every existing caller bit-for-bit unchanged.
    warm_start_pressure: bool = False
    # Surface-tension discretisation.  ``csf_balance="balanced"`` samples the
    # CSF force on the MAC faces with the same two-point alpha difference the
    # pressure gradient uses (Francois et al. 2006); ``"legacy"`` averages the
    # cell-centred force, which leaves a residual curl that drives spurious
    # currents growing with resolution (see docs/two-phase-csf-balance/).
    # "sharp_facet" concentrates the pressure jump on cut centre-to-centre segments.
    # "facet_stress" takes the MAC divergence of shared interfacial stresses.
    csf_balance: str = "balanced"
    #: Brackbill--Kothe--Zemach smoothing passes applied to alpha before the
    #: normals/curvature are differentiated (0 = legacy, unsmoothed).
    csf_smoothing: int = 3
    #: Interface-curvature estimator used by the balanced CSF force:
    #: ``"divergence"`` (default, ``kappa = div n`` on the smoothed colour
    #: field -- existing behaviour, bit-for-bit) or ``"height_function"``
    #: (second-order height-function curvature, see
    #: :mod:`tensorfvm.two_phase_curvature` and
    #: ``docs/height-function-curvature/report.md``).
    #: The adaptive_height option accepts monotone phase-spanning graph stencils.
    #: facet_normal fits curvature to the positions and normals of local PLIC facets.
    #: oriented_facet downweights neighbours with differing normals in thin layers.
    #: component_facet retains all orientations for enclosed satellite interfaces.
    #: graph_height differentiates the full liquid inventory on single-crossing columns.
    #: graph_variational takes the column-volume derivative of polygonal interface length.
    #: height_circular_extended also transfers estimates across one aligned mixed-cell face.
    #: height_circular_fitted_extension restricts donors to converged circular fits.
    #: height_circular_local_length_extension includes the resolved receiving facet in the length average.
    #: height_circular_length_weighted_frame_extension also weights graph donors by their facet lengths.
    #: height_circular_limited_extension applies limited one-sided slopes to aligned curvature donors.
    #: height_circular_tangent_force_extension projects the fitted tangent jump onto the chord normal.
    #: height_circular_arc_average_extension averages fitted curvature along the reconstructed parabolic arc.
    #: height_circular_projected_average_extension averages fitted curvature over the receiving facet projection.
    #: height_circular_integrated_segment_extension fits the squared residual integrated over straight PLIC facets.
    #: height_circular_facet_midpoint_extension evaluates the fitted curvature at the receiving facet midpoint.
    #: height_circular_weighted_frame_extension uses resolved donors with a facet-weighted fallback frame.
    #: height_circular_opposite_extension interpolates between bracketing graph facets.
    #: height_circular_angular_extension blends length-weighted donors with local curvature by normal alignment.
    #: height_circular_length_extension weights resolved donors by PLIC interface length.
    #: height_circular_resolved_extension requires positive-length PLIC facets at both cells.
    #: height_circular fits a circular arc to three column averages on valid graphs.
    #: height_fourth differentiates five cell-average heights on valid graphs.
    #: height_facet uses that fit where the adaptive height graph is unavailable.
    csf_curvature: str = "divergence"
    # Domain boundary type for two-phase (not using inlet/outlet channel)
    # "closed" = all walls except top atmosphere; "channel" = inlet+outlet
    domain_type: str = "closed"
    # For a sealed rectangular transient domain use a zero-mean pressure
    # correction. Leave False to retain the requirement for an open datum.
    sealed_pressure_gauge: bool = False
    # Hysing rectangle: impermeable free-slip sides and stationary no-slip lids.
    hysing_walls: bool = False
    # Full symmetric viscous stress, including wall tractions in the mixed-wall box.
    conservative_viscous_stress: bool = False
    record_plic_fluxes: bool = False
    plic_reconstruction: str = "youngs"

    # Interior shear viscosity at the intersection of four cell quadrants.
    harmonic_vertex_viscosity: bool = False
    # Integrate reconstructed phase volumes on the vertex dual rectangle.
    plic_vertex_fraction: bool = False
    # Evaluate normal stress using material lengths between MAC velocities.
    plic_normal_viscosity: bool = False
    planar_shear_viscosity: bool = False
    #: Evolve wall-adjacent tangential momentum in a rectangular atmospheric
    #: tank, with a no-slip floor, slip sides and zero top tangential gradient.
    atmospheric_tank_walls: bool = False
    #: CPU rectangular-tank pressure PCG preconditioner. AMG uses the optional amg extra.
    pressure_preconditioner: str = "jacobi"
    #: Override the PLIC normal estimator only for geometric viscous stresses.
    stress_reconstruction: str | None = None
    #: Tangential linear reconstruction of the two PLIC half-face transport speeds.
    plic_half_face_velocities: bool = False
    #: Upwind opposing mass transfers separately on staggered momentum cells.
    directional_plic_momentum: bool = False
    #: Impose 90-degree contact at closed vertical walls in balanced CSF.
    csf_right_angle_sidewalls: bool = False
    #: Evaluate the gravity jump at reconstructed facet elevations in a sealed PLIC projection.
    plic_gravity_potential: bool | Literal["length_weighted"] = False
    #: Include frozen-indicator compression on projected atmospheric PLIC cells below the top row.
    atmospheric_plic_compression: bool = False
    #: Reflect tangential velocity evenly at both impermeable horizontal walls.
    free_slip_lids: bool = False
    #: Backward Euler for the full symmetric stress in a sealed MAC predictor.
    implicit_viscous_stress: bool = False
    #: Implicit fraction of frozen viscous stress (0.5 is Crank–Nicolson).
    viscous_theta: float = 1.
    #: Interpolate balanced CSF face curvature using alpha*(1-alpha) weights.
    csf_mixed_cell_weighting: bool = False
    #: Integrate affine tangential normal-speed profiles against donor PLIC planes.
    plic_linear_face_flux: bool = False
    #: Reconstruct tangential and normal donor velocities for opposed MAC mass transfers.
    reconstruct_counterflow: bool = False
    #: Use phase-weighted swept centroids for the two opposed donor traces.
    swept_mass_centroids: bool = False
    #: Radius in cells of the local facet curvature fit (one or two).
    csf_facet_radius: int = 2
    #: Two-stage L-stable SDIRK integration of frozen viscous stress.
    viscous_sdirk2: bool = False
    #: Pressure PCG residual tolerance relative to the RHS norm.
    pressure_rtol: float = 1e-10

    #: Optional sealed pressure-density strip width in cells, from a line (0) to a dual volume (1).
    pressure_link_width: float | None = None
    #: RMS gas mass-fraction contrast used to regularize the material slip fit.
    material_fraction_rms_floor: float = 0.
    #: Even scalar ghosts for Youngs reconstruction at closed x walls.
    plic_reflect_x_walls: bool = False
    #: Mirror material momentum at a free-slip vertical plane on the right.
    material_right_symmetry: bool = False
    #: Absolute transient projection residual in squared velocity units (cell-integrated 2D RHS).
    projection_atol: float = 1e-14
    #: Transport material momentum increments relative to the receiving face velocity.
    relative_material_momentum: bool = False
    #: Fit a common spatial gradient when reconstructing bounded phase velocities.
    material_affine_background: bool = False
    pressure_parallel_paths: bool = False
    pressure_face_flux_matvec: bool = False  # assemble sealed pressure residuals from face jumps

    #: Transport the phase velocity difference to mixed faces at the next accepted step.
    advect_material_slip: bool = False
    #: Upper bound on the sealed projection energy ratio in the dual-volume mass norm.
    pressure_link_energy_bound: float | None = None
    #: Difference gas face fluxes directly in liquid-dominant split-compression cells.
    plic_complementary_split_flux: bool = False
    #: Integrate each phase in the swept face strip using its own half-plane.
    plic_direct_phase_flux: bool = False

    # Positive diagonal rescalings of the explicit full-stress row bound.
    viscous_bound_iterations: int = 0
    #: Fit a centred inclusion in isolated mixed cells for face-constant PLIC fluxes.
    plic_isolated_disk_flux: bool = False

    @property
    def uses_plic_momentum(self):
        return self.momentum_advection_scheme in ("plic_mass", "plic_fct", "plic_unsplit_fct", "plic_bounded_fct", "plic_material_fct")

    def __post_init__(self):
        if not math.isfinite(self.projection_atol) or self.projection_atol < 0.:
            raise ValueError("projection_atol must be finite and nonnegative")
        if not 0. < self.pressure_rtol < 1.:
            raise ValueError("pressure_rtol must be strictly between zero and one")
        if type(self.csf_facet_radius) is not int or self.csf_facet_radius not in (1, 2):
            raise ValueError("csf_facet_radius must be one or two cells")
        if not .5 <= self.viscous_theta <= 1. or (self.viscous_theta != 1. and not self.implicit_viscous_stress):
            raise ValueError("viscous_theta must be in [0.5, 1] and requires implicit stress when below 1")
        if self.viscous_sdirk2 and (not self.implicit_viscous_stress or self.viscous_theta != 1.):
            raise ValueError("viscous_sdirk2 requires implicit stress and is an alternative to theta weighting")
        if type(self.viscous_bound_iterations) is not int or self.viscous_bound_iterations < 0:
            raise ValueError("viscous_bound_iterations must be a nonnegative integer")
        if self.viscous_bound_iterations and not self.conservative_viscous_stress:
            raise ValueError("viscous_bound_iterations requires conservative_viscous_stress")
        if self.implicit_viscous_stress and not self.conservative_viscous_stress:
            raise ValueError("implicit_viscous_stress requires conservative_viscous_stress")
        if self.free_slip_lids and not self.hysing_walls:
            raise ValueError("free_slip_lids requires the sealed rectangular wall configuration")
        if self.pressure_preconditioner not in ("jacobi", "amg"):
            raise ValueError("pressure_preconditioner must be jacobi or amg")
        if self.pressure_preconditioner == "amg" and not (self.sealed_pressure_gauge or self.atmospheric_tank_walls):
            raise ValueError("the AMG pressure preconditioner requires a sealed or atmospheric rectangular tank")
        if self.planar_shear_viscosity and not self.plic_vertex_fraction:
            raise ValueError("planar_shear_viscosity requires plic_vertex_fraction")
        if self.plic_normal_viscosity and not self.conservative_viscous_stress:
            raise ValueError("plic_normal_viscosity requires conservative_viscous_stress")
        if self.plic_vertex_fraction and not self.harmonic_vertex_viscosity:
            raise ValueError("plic_vertex_fraction requires harmonic_vertex_viscosity")
        if self.harmonic_vertex_viscosity and not self.conservative_viscous_stress:
            raise ValueError("harmonic_vertex_viscosity requires conservative_viscous_stress")
        if self.stress_reconstruction not in (None, "youngs", "elvira", "lvira", "elvira_l1", "lvira_l1"):
            raise ValueError("stress_reconstruction must be youngs, elvira, lvira, elvira_l1, lvira_l1 or None")
        if self.stress_reconstruction is not None and not (self.plic_vertex_fraction or self.plic_normal_viscosity):
            raise ValueError("stress_reconstruction requires geometric vertex or normal viscosity")
        if self.atmospheric_plic_compression and not (self.atmospheric_tank_walls and self.vof_scheme == "plic"):
            raise ValueError("atmospheric PLIC compression requires atmospheric tank walls and PLIC transport")
        if self.plic_gravity_potential not in (False, True, "length_weighted"):
            raise ValueError("plic_gravity_potential must be a boolean or length_weighted")
        if self.plic_gravity_potential and not (self.sealed_pressure_gauge and self.vof_scheme == "plic"):
            raise ValueError("PLIC gravity potential requires sealed PLIC projection")
        if self.csf_right_angle_sidewalls and (self.csf_balance != "balanced" or self.side_outlet or self.domain_type != "closed"):
            raise ValueError("right-angle sidewalls require balanced CSF and closed sides")
        if self.swept_mass_centroids and not (self.reconstruct_counterflow and self.plic_linear_face_flux):
            raise ValueError("swept mass centroids require affine faces and counterflow reconstruction")
        if self.reconstruct_counterflow and not (self.directional_plic_momentum and self.momentum_advection_scheme == "plic_fct"):
            raise ValueError("counterflow reconstruction requires directional flux-corrected PLIC momentum")
        if self.directional_plic_momentum and not ((self.plic_half_face_velocities or self.plic_linear_face_flux) and self.uses_plic_momentum):
            raise ValueError("directional PLIC momentum requires PLIC mass transport and resolved face velocities")
        if (self.plic_half_face_velocities or self.plic_linear_face_flux) and self.vof_scheme != "plic":
            raise ValueError("half-face velocities require PLIC transport")
        if self.material_right_symmetry and (self.momentum_advection_scheme != "plic_material_fct"
                                             or self.directional_plic_momentum or self.side_outlet):
            raise ValueError("right symmetry requires non-directional PLIC material momentum and closed sides")
        if self.plic_isolated_disk_flux and (self.vof_scheme != "plic" or self.plic_half_face_velocities or self.plic_linear_face_flux):
            raise ValueError("isolated disk flux requires PLIC with face-constant velocities")
        if self.plic_direct_phase_flux and (self.plic_half_face_velocities or self.plic_linear_face_flux):
            raise ValueError("direct phase integration requires face-constant velocities")
        if (self.plic_complementary_split_flux or self.plic_direct_phase_flux) and (self.vof_scheme != "plic" or not (self.sealed_pressure_gauge or self.atmospheric_plic_compression)):
            raise ValueError("complementary PLIC flux requires split compression")
        if self.plic_reflect_x_walls and (self.vof_scheme != "plic" or self.side_outlet or self.plic_reconstruction != "youngs"):
            raise ValueError("reflected x walls require closed sidewalls and Youngs PLIC")
        if self.plic_reconstruction not in ("youngs", "elvira", "lvira", "elvira_l1", "lvira_l1"):
            raise ValueError("plic_reconstruction must be youngs, elvira, lvira, elvira_l1 or lvira_l1")
        if self.conservative_viscous_stress and not self.hysing_walls:
            raise ValueError("conservative_viscous_stress requires hysing_walls")
        if self.atmospheric_tank_walls and not (
                self.enabled and self.top_atmosphere and self.bottom_wall and
                not self.side_outlet and self.domain_type == "closed"):
            raise ValueError("atmospheric_tank_walls requires an atmospheric tank with closed sides and floor")
        if self.hysing_walls and not self.sealed_pressure_gauge:
            raise ValueError("hysing_walls requires sealed_pressure_gauge")
        if self.sealed_pressure_gauge and (not self.enabled or self.top_atmosphere or self.side_outlet
                                           or not self.bottom_wall or self.domain_type != "closed"):
            raise ValueError("sealed_pressure_gauge requires a closed two-phase box with impermeable walls")
        if self.uses_plic_momentum and not (
                self.momentum_advection and self.hysing_walls and self.vof_scheme == "plic"):
            raise ValueError(f"{self.momentum_advection_scheme} requires momentum_advection, hysing_walls and PLIC transport")
        if self.momentum_advection_scheme not in ("upwind", "limited2", "plic_mass", "plic_fct", "plic_unsplit_fct", "plic_bounded_fct", "plic_material_fct"):
            raise ValueError(
                "momentum_advection_scheme must be 'upwind', 'limited2', 'plic_mass', 'plic_fct', 'plic_unsplit_fct', 'plic_bounded_fct' or 'plic_material_fct', got "
                f"{self.momentum_advection_scheme!r}")
        if self.vof_scheme not in ("upwind", "donor_cell", "plic"):
            raise ValueError(
                f"vof_scheme must be 'upwind', 'donor_cell' or 'plic', got {self.vof_scheme!r}")
        if self.advect_material_slip and self.momentum_advection_scheme != "plic_material_fct":
            raise ValueError("advected phase slip requires PLIC material transport")
        if self.material_affine_background and self.momentum_advection_scheme != "plic_material_fct":
            raise ValueError("material affine background requires PLIC material transport")
        if self.relative_material_momentum and self.momentum_advection_scheme != "plic_material_fct":
            raise ValueError("relative material momentum requires PLIC material transport")
        if not 0. <= self.material_fraction_rms_floor <= 1.:
            raise ValueError("material mass-fraction RMS floor must lie in [0, 1]")
        if self.material_fraction_rms_floor and self.momentum_advection_scheme != "plic_material_fct":
            raise ValueError("mass-fraction RMS floor requires material momentum")
        if self.pressure_face_flux_matvec and not self.sealed_pressure_gauge:
            raise ValueError("pressure_face_flux_matvec requires a sealed pressure gauge")
        if self.pressure_link_energy_bound is not None:
            if not math.isfinite(self.pressure_link_energy_bound) or self.pressure_link_energy_bound < 1.:
                raise ValueError("pressure-link energy bound must be finite and at least one")
            if self.pressure_link_width is None:
                raise ValueError("pressure-link energy bound requires a pressure-link width")
        if self.pressure_parallel_paths and self.pressure_link_width is None:
            raise ValueError("parallel pressure paths require a pressure-link width")
        if self.pressure_link_width is not None and not 0. <= self.pressure_link_width <= 1.:
            raise ValueError("pressure-link width must lie in [0, 1]")
        if self.pressure_link_width is not None and (self.vof_scheme != "plic" or not self.sealed_pressure_gauge or self.top_atmosphere):
            raise ValueError("PLIC pressure links require PLIC in a sealed projection domain")
        if self.rho_liquid <= 0 or self.rho_gas <= 0:
            raise ValueError("phase densities must be positive")
        if self.mu_liquid < 0 or self.mu_gas < 0:
            raise ValueError("phase viscosities must be non-negative")
        if self.pressure_form not in ("total", "reduced"):
            raise ValueError(
                f"pressure_form must be 'total' or 'reduced', got {self.pressure_form!r}")



def dual_donor_increment(
    field,
    component,
    mass_x,
    mass_y,
    new_density,
    *,
    corrected=False,
    multidimensional=False,
    throughflow=False,
    forward=None,
):
    """Transport momentum with the same integrated mass transfers as dual density."""
    if component == 1:
        centre = field[:, 1:-1]
        west, east = field[:, :-2], field[:, 2:]
        south = torch.cat((centre[:1], centre[:-1]), 0)
        north = torch.cat((centre[1:], centre[-1:]), 0)
        qx = 0.5 * (mass_x[:, :-1] + mass_x[:, 1:])
        qy = 0.5 * (mass_y[:, :-1] + mass_y[:, 1:])
    else:
        centre = field[1:-1, :]
        south, north = field[:-2, :], field[2:, :]
        west = torch.cat((centre[:, :1], centre[:, :-1]), 1)
        east = torch.cat((centre[:, 1:], centre[:, -1:]), 1)
        qx = 0.5 * (mass_x[:-1, :] + mass_x[1:, :])
        qy = 0.5 * (mass_y[:-1, :] + mass_y[1:, :])
    if forward is None:
        positive_x, positive_y = qx.clamp_min(0.0), qy.clamp_min(0.0)
    elif component == 1:
        positive_x = 0.5 * (forward[0][:, :-1] + forward[0][:, 1:])
        positive_y = 0.5 * (forward[1][:, :-1] + forward[1][:, 1:])
    else:
        positive_x = 0.5 * (forward[0][:-1, :] + forward[0][1:, :])
        positive_y = 0.5 * (forward[1][:-1, :] + forward[1][1:, :])
    negative_x = (qx - positive_x).clamp_max(0.0)
    negative_y = (qy - positive_y).clamp_max(0.0)
    influx_x = positive_x[:, :-1] * (west - centre) - negative_x[:, 1:] * (
        east - centre
    )
    influx_y = positive_y[:-1, :] * (south - centre) - negative_y[1:, :] * (
        north - centre
    )
    increment = (influx_x + influx_y) / new_density
    if throughflow:
        increment = _throughflow_donor_increment(
            new_density, influx_x + influx_y, positive_x, negative_x, positive_y, negative_y
        )
    if multidimensional:
        donor = centre + increment
        # Bounds of the old face-centre velocities in the donor cross.
        minimum = torch.minimum(
            torch.minimum(west, east), torch.minimum(south, north)
        ).minimum(centre)
        maximum = torch.maximum(
            torch.maximum(west, east), torch.maximum(south, north)
        ).maximum(centre)
        return increment + _unsplit_dual_correction(
            centre,
            donor,
            new_density,
            (qy, qx),
            (influx_x / new_density, influx_y / new_density),
            minimum,
            maximum,
        )
    if corrected:
        donor = centre + increment
        fluxes = (qy, qx)
        # Both orders start from the same unsplit donor balance. Averaging
        # their bounded, conservative corrections preserves both properties.
        correction = torch.zeros_like(donor)
        for first, second in ((0, 1), (1, 0)):
            delta = _limit_dual_momentum_flux(
                centre, donor, new_density, fluxes[first], first
            )
            delta += _limit_dual_momentum_flux(
                centre, donor + delta, new_density, fluxes[second], second
            )
            correction += 0.5 * delta
        increment += correction
    return increment


def _throughflow_donor_increment(
    density, influx_difference, positive_x, negative_x, positive_y, negative_y
):
    """Mix the part of the incoming mass that must immediately leave a dual cell.

    Integrated geometric fluxes can pass more mass through a mixed cell than
    it initially holds. Export its available old mass at its own velocity and
    the remainder at the mass-weighted velocity of the incoming streams.
    Neighbouring pass-through cells share the same corrected face velocity.
    """
    incoming = positive_x[:, :-1] - negative_x[:, 1:] + positive_y[:-1] - negative_y[1:]
    passing = (incoming - density).clamp_min(0.0)
    if not torch.any(passing > 0.0):
        return influx_difference / density
    outgoing = positive_x[:, 1:] - negative_x[:, :-1] + positive_y[1:] - negative_y[:-1]
    eps = torch.finfo(density.dtype).eps
    if torch.any(passing > outgoing + 64 * eps * (density + incoming + outgoing)):
        raise ValueError("dual fluxes imply negative initial mass")
    tiny = torch.finfo(density.dtype).tiny
    weight = (passing / outgoing.clamp_min(tiny)).clamp_max(1.0) / incoming.clamp_min(
        tiny
    )

    def incoming_shift(export):
        # The outer dual faces receive the prescribed boundary donor velocity.
        changes = torch.zeros_like(export)
        changes[:, 1:] += positive_x[:, 1:-1] * export[:, :-1]
        changes[:, :-1] -= negative_x[:, 1:-1] * export[:, 1:]
        changes[1:, :] += positive_y[1:-1] * export[:-1]
        changes[:-1, :] -= negative_y[1:-1] * export[1:]
        return changes

    export = weight * influx_difference
    tolerance = 16 * eps * max(float(export.abs().max()), tiny)
    for _ in range(256):
        received = influx_difference + incoming_shift(export)
        updated = weight * received
        if float((updated - export).abs().max()) <= tolerance:
            # Use the converged face transfers on both sides for conservation.
            return (received - outgoing * export) / density
        export = updated
    raise RuntimeError("dual through-flow momentum iteration did not converge")


def _unsplit_dual_correction(
    old, donor, density, fluxes, transverse_changes, minimum, maximum
):
    """Limit both directions against a common receiving and releasing momentum budget."""
    gains = torch.zeros_like(old)
    losses = torch.zeros_like(old)
    candidates = []
    for axis, (flux, transverse) in enumerate(zip(fluxes, transverse_changes)):
        low = old.transpose(0, axis)
        mass = density.transpose(0, axis)
        across = transverse.transpose(0, axis)
        face = flux.transpose(0, axis)[1:-1]
        donor_mass = torch.where(face >= 0.0, mass[:-1], mass[1:])
        courant = (face.abs() / donor_mass).clamp_max(1.0)
        candidate = 0.5 * face.abs() * (1.0 - courant) * low.diff(
            dim=0
        ) + 0.25 * face * (across[:-1] + across[1:])
        plus, minus = candidate.clamp_min(0.0), (-candidate).clamp_min(0.0)
        gain = gains.transpose(0, axis)
        loss = losses.transpose(0, axis)
        gain[1:] += plus
        gain[:-1] += minus
        loss[:-1] += plus
        loss[1:] += minus
        candidates.append(candidate)
    tiny = torch.finfo(old.dtype).tiny
    accept = (
        (maximum - donor).clamp_min(0.0) * density / gains.clamp_min(tiny)
    ).clamp_max(1.0)
    release = (
        (donor - minimum).clamp_min(0.0) * density / losses.clamp_min(tiny)
    ).clamp_max(1.0)
    net = torch.zeros_like(old)
    for axis, candidate in enumerate(candidates):
        add = accept.transpose(0, axis)
        remove = release.transpose(0, axis)
        factor = torch.where(
            candidate >= 0.0, remove[:-1].minimum(add[1:]), add[:-1].minimum(remove[1:])
        )
        change = candidate * factor
        amount = net.transpose(0, axis)
        amount[1:] += change
        amount[:-1] -= change
    return net / density


def _limit_dual_momentum_flux(velocity, donor_velocity, mass, flux, axis, exchange_delta=None,
                              forward_mass=None, peak_courant=None, mass_depths=None):
    """Return a conservative FCT velocity correction on interior MAC dual faces.

    The candidate adds the Lax–Wendroff correction to the donor flux. At
    variable density the receiving mass sets a local velocity budget. Each
    shared face uses the smaller admissible factor of its two neighbours.
    Boundary momentum fluxes retain the donor treatment.
    """
    old = velocity.transpose(0, axis)
    low = donor_velocity.transpose(0, axis)
    density = mass.transpose(0, axis)
    interior = flux.transpose(0, axis)[1:-1]
    donor_mass = torch.where(interior >= 0., density[:-1], density[1:])
    courant = (interior.abs()/donor_mass).clamp(max=1.)
    candidate = .5*interior.abs()*(1.-courant)*old.diff(dim=0)
    exchange = None if exchange_delta is None else exchange_delta.transpose(0, axis)
    correction = _bounded_dual_flux(old, low, density, candidate, exchange)
    if forward_mass is not None:
        # Limit piecewise-linear donor traces independently of the net-flux
        # correction. A constant plateau has zero slope on both sides of a jump.
        delta = old.diff(dim=0)
        slope = torch.zeros_like(old)
        a, b = delta[:-1], delta[1:]
        centred = .5*(a+b)
        magnitude = centred.abs().minimum(2.*a.abs()).minimum(2.*b.abs())
        slope[1:-1] = torch.where(a*b > 0., centred.sign()*magnitude, 0.)
        positive = forward_mass.transpose(0, axis)[1:-1]
        opposed = positive.minimum((positive-interior).clamp_min(0.))
        # Peak displacement gives a lower bound on the distance from the
        # donor centre to the mean of a swept strip in a constant-speed stream.
        if mass_depths is None:
            peak = peak_courant.transpose(0, axis)[1:-1].clamp(max=1.)
            candidate = .5*opposed*(1.-peak)*(slope[:-1]+slope[1:])
        else:
            def donor_offset(depth, mass):
                depth = depth.transpose(0, axis)[1:-1]
                return .5 - (depth / torch.where(mass > 0., mass, 1.)).clamp(0., 1.)
            left_offset = donor_offset(mass_depths[0], positive)
            right_offset = donor_offset(mass_depths[1], positive-interior)
            candidate = opposed*(left_offset*slope[:-1]+right_offset*slope[1:])
        correction = correction + _bounded_dual_flux(old, low+correction, density, candidate, None)
    return correction.transpose(0, axis)


def _bounded_dual_flux(old, low, density, candidate, exchange):
    """Limit a shared interior momentum flux to both adjacent velocity budgets."""
    zero = torch.zeros_like(old[:1])
    left = torch.cat((zero, candidate))
    right = torch.cat((candidate, zero))
    gain = left.clamp_min(0.) - right.clamp_max(0.)
    loss = right.clamp_min(0.) - left.clamp_max(0.)
    lower = torch.cat((old[:1], old[:-1]))
    upper = torch.cat((old[1:], old[-1:]))
    minimum = old.minimum(lower).minimum(upper)
    maximum = old.maximum(lower).maximum(upper)
    tiny = torch.finfo(old.dtype).tiny
    gain_margin, loss_margin = maximum - low, low - minimum
    if exchange is not None:
        # The limiter for net transport must respect the same bounds before
        # adding the symmetric exchange. Otherwise it can use that physical
        # exchange as a new antidiffusive budget at a discontinuity.
        gain_margin = gain_margin + exchange.clamp_max(0.)
        loss_margin = loss_margin - exchange.clamp_min(0.)
    accept = (gain_margin.clamp_min(0.)*density/gain.clamp_min(tiny)).clamp(max=1.)
    release = (loss_margin.clamp_min(0.)*density/loss.clamp_min(tiny)).clamp(max=1.)
    factor = torch.where(candidate >= 0., release[:-1].minimum(accept[1:]),
                         accept[:-1].minimum(release[1:]))
    shared = candidate*factor
    return ((torch.cat((zero, shared))-torch.cat((shared, zero)))/density)


def _interior_mask(length: int, lo: int, hi: int):
    """Boolean vector of ``length`` entries, ``True`` on ``[lo, hi)``."""
    mask = torch.zeros(max(length, 0), dtype=torch.bool)
    lo = max(lo, 0)
    hi = min(hi, length)
    if hi > lo:
        mask[lo:hi] = True
    return mask


def _replicate_pad(a, pad: int = 2):
    """Edge-replicated padding by ``pad`` rows and columns.

    Written with ``torch.cat`` rather than ``F.pad(mode="replicate")`` because
    the replicate mode is not available for 2-D input in every torch build the
    package supports.
    """
    a = torch.cat([a[:, :1]] * pad + [a] + [a[:, -1:]] * pad, dim=1)
    return torch.cat([a[:1, :]] * pad + [a] + [a[-1:, :]] * pad, dim=0)


def _limited_upwind_difference(c, b1, b2, f1, f2, u_face, h):
    """Limited second-order one-sided difference along one MAC direction.

    Parameters
    ----------
    c
        Value on the face where the derivative is wanted.
    b1, b2
        Values one and two faces in the ``-`` direction.
    f1, f2
        Values one and two faces in the ``+`` direction.
    u_face
        Advecting velocity on the same face; its sign selects the stencil.
    h
        Face spacing along the direction.

    Returns
    -------
    torch.Tensor
        ``∂c/∂x`` (or ``∂/∂y``) with the shape of ``c``.  Exact for a field
        varying linearly along the direction; identical to the first-order
        upwind stencil wherever the limiter switches off.
    """
    dm = c - b1                     # Δ⁻
    dmm = b1 - b2                   # Δ⁻⁻
    dp = f1 - c                     # Δ⁺
    dpp = f2 - f1                   # Δ⁺⁺

    def correction(upwind_slope, far_slope):
        # Clipped van Leer saturates at one for same-sign slopes with
        # |far| >= |upwind|. Bound the ratio before dividing so its
        # evaluation is independent of units and cannot overflow.
        magnitude = upwind_slope.abs()
        denominator = torch.where(magnitude > 0, magnitude, torch.ones_like(magnitude))
        ratio = torch.minimum(far_slope.abs(), magnitude) / denominator
        same_sign = torch.signbit(upwind_slope) == torch.signbit(far_slope)
        psi = torch.where(same_sign, 2.0 * ratio / (1.0 + ratio), 0.0)
        # The anti-diffusive part is capped at the upwind difference itself, so
        # the limited derivative keeps the upwind sign and never doubles: a
        # hard bound that a pure slope-ratio limiter does not give when the
        # far slope is much larger than the near one.
        raw = 0.5 * psi * torch.where(same_sign, upwind_slope - far_slope, 0.0)
        cap = upwind_slope.abs()
        return raw.clamp(min=-cap, max=cap)

    pos = (dm + correction(dm, dmm)) / h
    neg = (dp + correction(dp, dpp)) / h
    return torch.where(u_face >= 0.0, pos, neg)


@capability('fvm.multiphase.solver',
            kind='multiphase',
            maturity='developing',
            test_path='tests/test_two_phase_solver_verification.py',
            wired=True,
            tested=True,
            verified=False,
            endpoint='cli:tensorfvm-twophase-gap',
            evidence={'grade': 'MECHANICS', 'docs': 0})
class TwoPhaseSolver:
    """Variable-property SIMPLE + VOF on a staggered MAC grid.

    The solver mirrors :class:`SimpleSolver` for the velocity-pressure
    coupling but replaces the constant ρ, μ with volume-fraction-weighted
    fields and adds gravity / surface-tension sources.

    Parameters
    ----------
    config : GridConfig
        Grid configuration (resolution, domain size, relaxation, device).
    tp_config : TwoPhaseConfig
        Two-phase parameters.  If ``tp_config.enabled`` is False, the solver
        operates in *single-phase* mode with uniform properties.  In
        single-phase mode the VOF, gravity, and surface-tension code paths
        are fully bypassed — guaranteeing no change to the baseline physics.
    """

    def __init__(self, config: GridConfig, tp_config: TwoPhaseConfig | None = None):
        self.config = config
        self.tp = tp_config or TwoPhaseConfig()
        c = config
        if self.tp.pressure_preconditioner == "amg" and torch.device(c.device).type != "cpu":
            raise ValueError("the AMG pressure preconditioner requires a CPU grid")
        if (self.tp.sealed_pressure_gauge or self.tp.atmospheric_tank_walls) and (c.cylinder_radius or c.inlet_velocity):
            raise ValueError("tank projection requires a rectangular fluid domain with zero imposed inlet flow")
        self.dx, self.dy = c.length / c.nx, c.height / c.ny
        if self.tp.planar_shear_viscosity and not math.isclose(self.dx, self.dy, rel_tol=1e-12):
            raise ValueError("planar_shear_viscosity requires square cells")
        opts = {"dtype": torch.float64, "device": c.device}

        ny, nx = c.ny, c.nx
        self.ny, self.nx = ny, nx

        # Velocity and pressure fields (same layout as SimpleSolver)
        self.u = torch.zeros((ny, nx + 1), **opts)
        self.v = torch.zeros((ny + 1, nx), **opts)
        self.p = torch.zeros((ny, nx), **opts)

        # Fluid mask (all fluid; optional cylinder obstacle)
        self.fluid = torch.ones((ny, nx), dtype=torch.bool, device=c.device)
        if c.cylinder_radius:
            x = (torch.arange(nx, **opts) + 0.5) * self.dx
            y = (torch.arange(ny, **opts) + 0.5) * self.dy
            self.fluid = ((x[None, :] - c.cylinder_x) ** 2
                          + (y[:, None] - c.cylinder_y) ** 2
                          > c.cylinder_radius ** 2)

        # VOF / two-phase fields (dormant in single-phase mode)
        self.alpha = None
        self.rho_field = None
        self.mu_field = None
        self.vof = None
        self.fs_bc = None
        self.props = None
        self._link_densities = None
        self._material_slip = (None, None)

        if self.tp.enabled:
            self.alpha = torch.zeros((ny, nx), **opts)
            self.props = TwoPhaseProperties(
                rho_liquid=self.tp.rho_liquid,
                rho_gas=self.tp.rho_gas,
                mu_liquid=self.tp.mu_liquid,
                mu_gas=self.tp.mu_gas,
                sigma=self.tp.sigma,
                surface_tension=self.tp.surface_tension,
            )
            self._update_properties()
            scheme = "upwind" if self.tp.vof_scheme == "donor_cell" else "blend"
            self.vof = VOFTransport(ny, nx, self.dx, self.dy, device=c.device, scheme=scheme)
            self.fs_bc = FreeSurfaceBC(
                ny, nx, self.dx, self.dy, device=c.device,
                top_atmosphere=self.tp.top_atmosphere,
                bottom_wall=self.tp.bottom_wall,
                side_outlet=self.tp.side_outlet,
            )
        else:
            # Single-phase: uniform properties (no VOF, no gravity, no CSF)
            self.rho_field = torch.full((ny, nx), float(c.density), **opts)
            self.mu_field = torch.full((ny, nx), 1.0, **opts)

        # Active masks for u and v faces
        self._u_active = torch.ones((ny, nx + 1), dtype=torch.bool, device=c.device)
        self._u_active[:, 0] = False  # inlet prescribed (or zero)
        self._v_active = torch.ones((ny + 1, nx), dtype=torch.bool, device=c.device)
        self._v_active[0, :] = False  # bottom wall
        if self.tp.sealed_pressure_gauge or self.tp.atmospheric_tank_walls:
            self._u_active[:, -1] = False
        if self.tp.enabled:
            if not self.tp.top_atmosphere:
                self._v_active[-1, :] = False
        else:
            self._v_active[-1, :] = False  # single-phase: top wall

        self.u[:, 0] = float(c.inlet_velocity)
        self.history = []
        self.time = 0.0
        self._plic_sweeps = 0
        self.plic_diagnostics: dict = {}
        self.plic_flux_ledger = {} if (self.tp.record_plic_fluxes or self.tp.uses_plic_momentum) else None
        self.cg_diagnostics: dict = {}
        self._last_dp = None
        self._current_dt = c.time_step  # may be None

    def _face_mask_u(self):
        """Return boolean mask of interior u-faces (always true for full domain)."""
        return torch.ones((self.ny, self.nx + 1), dtype=torch.bool,
                          device=self.config.device)

    def _update_properties(self):
        """Recompute density and viscosity fields from alpha."""
        self.rho_field = mixture_density(self.alpha, self.props.rho_liquid, self.props.rho_gas)
        self.mu_field = mixture_viscosity(self.alpha, self.props.mu_liquid, self.props.mu_gas)

        if self.tp.pressure_parallel_paths:
            self._link_densities = pressure_strip_face_densities(
                self.alpha, self.props.rho_liquid, self.props.rho_gas,
                method=self.tp.plic_reconstruction, width=self.tp.pressure_link_width,
            )
        elif self.tp.pressure_link_width is not None:
            lengths = pressure_link_liquid_fractions(self.alpha, method=self.tp.plic_reconstruction, width=self.tp.pressure_link_width)
            self._link_densities = tuple(mixture_density(f, self.props.rho_liquid, self.props.rho_gas)
                                         for f in lengths)

        if self.tp.pressure_link_energy_bound is not None:
            # The pressure projection is orthogonal in its own face masses.
            # Bounding the ratio of the two metrics controls the largest
            # possible energy gain measured with dual-volume density.
            bound = self.tp.pressure_link_energy_bound
            factor = math.sqrt(bound) + math.sqrt(bound - 1.)
            bulk = self._dual_volume_face_densities()
            self._link_densities = tuple(link.clamp(min=mass/factor, max=mass*factor)
                                         for link, mass in zip(self._link_densities, bulk))

    def _projection_face_densities(self):
        """Face masses defining both the MAC projection and its transpose."""
        if self.tp.pressure_link_width is not None:
            return self._link_densities
        return self._dual_volume_face_densities()

    def _dual_volume_face_densities(self):
        rho = self.rho_field
        return .5*(rho[:, :-1]+rho[:, 1:]), .5*(rho[:-1]+rho[1:])

    def _projection_inverse_density(self):
        return tuple(r.reciprocal() for r in self._projection_face_densities())

    def set_alpha(self, alpha: torch.Tensor):
        """Set the volume fraction field and update properties."""
        self._material_slip = (None, None)
        self.alpha = alpha.to(dtype=self.alpha.dtype, device=self.alpha.device)
        self._update_properties()

    def initialize_hydrostatic_pressure(self, interface_y: float = 0.5,
                                       *, discrete: bool = False, cell_average: bool = False):
        """Initialise pressure to the analytical hydrostatic profile.

        For a stratified two-phase column with the interface at height
        ``interface_y``:

        * Liquid (y < interface_y):  p = ρ_g · g · (height − interface_y) + ρ_l · g · (interface_y − y)
        * Gas    (y ≥ interface_y):  p = ρ_g · g · (height   − y)

        The top boundary is set to zero (atmospheric gauge). By default the
        profile is sampled at cell centers. Pass cell_average=True to integrate
        it across each row, or discrete=True to integrate face densities.
        """
        if discrete and cell_average:
            raise ValueError("select either the cell-average or discrete face-density pressure")
        if discrete:
            # Well-balanced variant: integrates the *face* densities the
            # momentum equation uses, so dp/dy + rho_face g = 0 holds exactly
            # for any interface position (see discrete_hydrostatic_pressure).
            self.p = self.discrete_hydrostatic_pressure()
            return
        c = self.config
        g = self.tp.gravity
        rho_l, rho_g = self.tp.rho_liquid, self.tp.rho_gas
        y = (torch.arange(self.ny, dtype=self.p.dtype, device=c.device)
             + 0.5).reshape(-1, 1) * self.dy
        y_grid = y.expand(self.ny, self.nx)
        # Pressure is *continuous* across the interface: the liquid branch must
        # carry the weight of the gas column above it, p_i = rho_g g (H - h_i).
        # Dropping that offset leaves a jump of rho_g g (H - h_i) at the
        # interface, i.e. a spurious discrete pressure gradient across the
        # interface cell that drives the resting column.
        p_iface = rho_g * g * (c.height - interface_y)
        self.p = torch.where(
            y_grid < interface_y,
            p_iface + rho_l * g * (interface_y - y_grid),
            rho_g * g * (c.height - y_grid),
        ).to(dtype=self.p.dtype, device=c.device)
        if cell_average:
            # Only the row cut by the density jump has a non-linear profile.
            # The triangular area between the two linear branches supplies
            # its exact mean-minus-midpoint correction.
            short_depth = (0.5*self.dy - (y-interface_y).abs()).clamp_min(0.)
            self.p += (rho_l-rho_g)*g*short_depth.square()/(2*self.dy)
        # No cell-centre pinning here: the atmospheric datum p = 0 is imposed on
        # the top *face* by the projection pressure operator, so the top cell
        # centre carries the discrete-consistent value rho_g g dy/2.

    def initialize_layered_hydrostatic_pressure(
        self, gas_intervals: Iterable[tuple[float, float]]
    ) -> None:
        """Set full cell-average pressure for horizontal gas layers in liquid.

        Supply ordered, nonoverlapping (bottom, top) pairs in solver length
        units. The pressure datum is zero at the top face. Geometry is used
        only for initialization; volume fractions are supplied via set_alpha.
        """
        height = self.config.height
        bottom = torch.arange(self.ny, dtype=self.p.dtype, device=self.p.device) * self.dy
        gas_depth = torch.zeros_like(bottom)
        gas_moment = torch.zeros_like(bottom)
        previous_top = 0.
        for lower, upper in gas_intervals:
            if not previous_top <= lower < upper <= height:
                raise ValueError("gas intervals must be ordered, disjoint and within the tank")
            previous_top = upper
            start = (lower - bottom).clamp(0., self.dy)
            end = (upper - bottom).clamp(0., self.dy)
            depth = end - start
            gas_depth += depth
            gas_moment += depth * (start + end) / 2

        # A density element at height z above the row bottom contributes
        # its weight to the fraction z/dy of that row lying below it.
        liquid_density, gas_density = self.tp.rho_liquid, self.tp.rho_gas
        weights = liquid_density * (self.dy - gas_depth) + gas_density * gas_depth
        overburden = torch.zeros_like(weights)
        overburden[:-1] = weights[1:].flip((0,)).cumsum(0).flip((0,))
        liquid_moment = self.dy**2 / 2 - gas_moment
        within_row = (liquid_density * liquid_moment + gas_density * gas_moment) / self.dy
        row_pressure = self.tp.gravity * (overburden + within_row)
        self.p = row_pressure[:, None].expand(self.ny, self.nx).contiguous()

    def _interface_gravity_correction(self):
        """Correction to the original gravity force density on interior faces."""
        delta_y_x, delta_y_y = interface_height_offsets(
            self.alpha, self.dy, method=self.tp.plic_reconstruction, dx=self.dx,
            length_weighted=self.tp.plic_gravity_potential == "length_weighted")
        factor = self.tp.gravity*(self.tp.rho_liquid-self.tp.rho_gas)
        return (factor*delta_y_x*self.alpha.diff(dim=1)/self.dx,
                factor*delta_y_y*self.alpha.diff(dim=0)/self.dy)

    def _hydrostatic_weight(self):
        weight = self._rho_face_v()*self.tp.gravity
        if self.tp.pressure_link_width is not None:
            weight[1:-1] = self._link_densities[1]*self.tp.gravity
        if self.tp.plic_gravity_potential:
            _, correction = self._interface_gravity_correction()
            weight[1:-1] -= correction
        if (self.tp.plic_gravity_potential or self.tp.pressure_link_width is not None) and self.tp.pressure_form == "reduced":
            weight -= self.tp.rho_liquid*self.tp.gravity
        return weight

    def discrete_hydrostatic_pressure(self) -> torch.Tensor:
        r"""Pressure whose *discrete* gradient balances gravity face by face.

        The momentum equation differentiates the cell-centre pressure with the
        two-point stencil ``(p[j] - p[j-1])/dy`` on the v-faces and multiplies
        the body force by the *face* density ``rho_face_v[j]`` (the arithmetic
        mean of the two adjacent cell densities).  Exact discrete equilibrium
        therefore requires

        .. math::  (p[j] - p[j-1]) / dy = -\rho^{face}_j g

        for every v-face ``j``.  Telescoping that identity upward from the
        atmospheric datum ``p = 0`` on the top face gives

        .. math::  p[j-1] = p[j] + \rho^{face}_j g \, dy ,

        i.e. the hydrostatic head is the *sum of the same face densities the
        momentum equation sees*.  The closed-form profile
        :meth:`initialize_hydrostatic_pressure` instead picks one branch per
        cell centre (``y < y_interface ? liquid : gas``); whenever the interface
        does not coincide with a cell face the interface cell carries a
        fractional density and the two choices disagree, leaving a residual of
        order ``(rho_l - rho_g) g`` on that face.  Measured on the 40x20
        two-layer column of ``docs/vof-chain-anchor``: closed-form residual
        1.13e3-2.45e3 Pa/m with ``|u| -> 5.7e-3 .. 1.9e-2 m/s`` and the interface
        migrating 1.5-3.3 % of a cell, against a discrete-profile residual of
        ~1e-12 Pa/m and ``|u| <= 7.5e-16 m/s``.

        The result is still exactly zero in the gas, continuous across the
        interface, and reduces to ``rho g (H - y)`` for a uniform column, so
        the analytic anchor is preserved to round-off.

        With PLIC gravity potential enabled, integrate the face weight including
        the reconstructed interfacial potential correction. Reduced-pressure
        runs also subtract the reference liquid hydrostatic weight.

        Requires the phase and density fields to be set first.
        """
        if self.rho_field is None or self.v is None:
            raise ValueError("set_alpha() must be called before a discrete "
                             "hydrostatic initialisation")
        dy = self.dy
        weight = self._hydrostatic_weight()
        p = torch.zeros((self.ny, self.nx), dtype=self.p.dtype, device=self.p.device)
        # Top cell centre sits half a cell below the atmospheric datum on the
        # top face; walk down accumulating the face density of each segment.
        p[-1, :] = 0.5 * weight[-1, :] * dy
        for j in range(self.ny - 1, 0, -1):
            p[j - 1, :] = p[j, :] + weight[j, :] * dy
        return p

    def hydrostatic_balance_residual(self) -> dict:
        """Compute the force balance residual at each v-face.

        For a true hydrostatic equilibrium the v-momentum equation reduces
        to:  ∂p/∂y = −ρ·g   (pressure gradient balances gravity).

        Returns the max and RMS of |dp/dy + ρ·g| · dx (per-face residual).
        """
        # Discrete pressure gradient at v-faces: dp/dy ≈ (p_N - p_S) / dy
        dpdy = torch.zeros_like(self.v)
        dpdy[1:-1, :] = (self.p[1:, :] - self.p[:-1, :]) / self.dy
        # Residual: dp/dy + rho*g should be 0 for hydrostatic balance
        residual = dpdy + self._hydrostatic_weight()
        # Only evaluate at active interior v-faces (dpdy is not defined on the
        # two boundary rows, where it is left at zero and would report a
        # spurious rho g residual)
        interior = torch.zeros_like(self.v, dtype=torch.bool)
        interior[1:-1, :] = True
        active = self._v_active & interior
        res_active = residual[active]
        return {
            "max_residual": float(res_active.abs().max()) if active.any() else 0.0,
            "rms_residual": float(
                torch.sqrt(torch.mean(res_active ** 2))) if active.any() else 0.0,
        }

    def _rho_face_u(self) -> torch.Tensor:
        """Density at u-faces (east faces, ny×(nx+1)): average of left/right cell."""
        rho = self.rho_field
        # face j between cell j-1 and j; boundary = one-sided
        rho_face = torch.zeros_like(self.u)
        rho_face[:, 1:-1] = 0.5 * (rho[:, :-1] + rho[:, 1:])
        rho_face[:, 0] = rho[:, 0]
        rho_face[:, -1] = rho[:, -1]
        return rho_face

    def _rho_face_v(self) -> torch.Tensor:
        """Density at v-faces (north faces, (ny+1)×nx): average of bottom/top cell.

        At the liquid-gas interface the arithmetic average creates a
        pressure-gravity imbalance because the discrete pressure jump spans
        two cells with different densities.  Using the *upwind* (below)
        density at the interface face eliminates this artefact for a
        stratified column at rest.
        """
        rho = self.rho_field
        rho_face = torch.zeros_like(self.v)
        rho_face[1:-1, :] = 0.5 * (rho[:-1, :] + rho[1:, :])
        rho_face[0, :] = rho[0, :]
        rho_face[-1, :] = rho[-1, :]
        # At sharp interfaces (alpha jumps), use downwind-corrected density
        # that matches the pressure gradient: if the cell below is liquid
        # (rho_l) and above is gas (rho_g), the v-face density should match
        # the pressure gradient which transitions across the interface.
        # For hydrostatic balance: dp/dy = -rho_face * g, and the discrete
        # p jump is p[j] - p[j-1] where p follows the piecewise profile.
        # Using (rho_below + rho_above)/2 is the standard VOF approach;
        # the residual is a discretisation error O(dx) at the interface.
        return rho_face

    def _mu_face_u(self) -> torch.Tensor:
        """Viscosity at u-faces."""
        mu = self.mu_field
        mu_face = torch.zeros_like(self.u)
        mu_face[:, 1:-1] = 0.5 * (mu[:, :-1] + mu[:, 1:])
        mu_face[:, 0] = mu[:, 0]
        mu_face[:, -1] = mu[:, -1]
        return mu_face

    def _mu_face_v(self) -> torch.Tensor:
        """Viscosity at v-faces."""
        mu = self.mu_field
        mu_face = torch.zeros_like(self.v)
        mu_face[1:-1, :] = 0.5 * (mu[:-1, :] + mu[1:, :])
        mu_face[0, :] = mu[0, :]
        mu_face[-1, :] = mu[-1, :]
        return mu_face

    def _momentum_u(self) -> tuple:
        """Build u-momentum: diagonal, 4 neighbour coeffs, pressure, source, active."""
        dx, dy = self.dx, self.dy
        field = self.u
        rho_face = self._rho_face_u()
        mu_face = self._mu_face_u()
        e, w, _, _ = _neighbors(field)
        # Convective fluxes (upwind implicit via first-order)
        fe = rho_face * dy * (field + e) / 2
        fw = rho_face * dy * (field + w) / 2
        fe[:, -1] = rho_face[:, -1] * dy * field[:, -1]
        # Transverse velocities at u-faces
        vn = torch.zeros_like(field)
        vs = torch.zeros_like(field)
        vn[:, 1:-1] = 0.5 * (self.v[1:, :-1] + self.v[1:, 1:])
        vs[:, 1:-1] = 0.5 * (self.v[:-1, :-1] + self.v[:-1, 1:])
        width = torch.full_like(field, dx)
        fn = rho_face * width * vn
        fs = rho_face * width * vs
        # Diffusion
        de = mu_face * dy / dx
        dw = de.clone()
        dn = mu_face * width / dy
        ds = dn.clone()
        # Pressure gradient: -dp/dx
        pressure = torch.zeros_like(field)
        pressure[:, 1:-1] = dy * (self.p[:, :-1] - self.p[:, 1:])
        pressure[:, -1] = dy * self.p[:, -1]
        # Gravity source (u-component = 0 for vertical gravity)
        source = torch.zeros_like(field)
        active = self._u_active
        # Wall correction for tangential diffusion
        neighbor_open = _neighbors(torch.ones_like(field, dtype=torch.bool))
        fluxes, diffusion = [fe, fw, fn, fs], [de, dw, dn, ds]
        for k in range(4):
            if k >= 2:  # tangential (n, s)
                wall = ~neighbor_open[k]
                diffusion[k] = diffusion[k] * torch.where(wall, 2.0, 1.0)
                fluxes[k] = fluxes[k].masked_fill(wall, 0)
        fe, fw, fn, fs = fluxes
        diagonal = sum(diffusion) + fe.clamp_min(0) + (-fw).clamp_min(0) \
            + fn.clamp_min(0) + (-fs).clamp_min(0)
        coeffs = [diffusion[0] + (-fe).clamp_min(0),
                  diffusion[1] + fw.clamp_min(0),
                  diffusion[2] + (-fn).clamp_min(0),
                  diffusion[3] + fs.clamp_min(0)]
        coeffs = [a.masked_fill(~active, 0) for a in coeffs]
        diagonal = torch.where(active, diagonal, torch.ones_like(diagonal))
        return diagonal, coeffs, pressure, source, active

    def _momentum_v(self) -> tuple:
        """Build v-momentum with gravity body force."""
        dx, dy = self.dx, self.dy
        field = self.v
        rho_face = self._rho_face_v()
        mu_face = self._mu_face_v()
        _, _, n, s = _neighbors(field)
        fn = rho_face * dx * (field + n) / 2
        fs = rho_face * dx * (field + s) / 2
        # Cross velocities
        ue = torch.zeros_like(field)
        uw = torch.zeros_like(field)
        ue[1:-1] = 0.5 * (self.u[:-1, 1:] + self.u[1:, 1:])
        uw[1:-1] = 0.5 * (self.u[:-1, :-1] + self.u[1:, :-1])
        fe = rho_face * dy * ue
        fw = rho_face * dy * uw
        # Diffusion
        de = mu_face * dy / dx
        dw = de.clone()
        dn = mu_face * dx / dy
        ds = dn.clone()
        # Pressure gradient: -dp/dy
        pressure = torch.zeros_like(field)
        pressure[1:-1] = dx * (self.p[:-1] - self.p[1:])
        # Gravity body force: source = -rho*g*vol (gravity in -y, v positive up)
        source = torch.zeros_like(field)
        if self.tp.gravity != 0.0:
            source = -rho_face * self.tp.gravity * dx * dy
        active = self._v_active
        neighbor_open = _neighbors(torch.ones_like(field, dtype=torch.bool))
        fluxes, diffusion = [fe, fw, fn, fs], [de, dw, dn, ds]
        for k in range(2):  # tangential: e, w
            wall = ~neighbor_open[k]
            diffusion[k] = diffusion[k] * torch.where(wall, 2.0, 1.0)
            fluxes[k] = fluxes[k].masked_fill(wall, 0)
        fe, fw, fn, fs = fluxes
        diagonal = sum(diffusion) + fe.clamp_min(0) + (-fw).clamp_min(0) \
            + fn.clamp_min(0) + (-fs).clamp_min(0)
        coeffs = [diffusion[0] + (-fe).clamp_min(0),
                  diffusion[1] + fw.clamp_min(0),
                  diffusion[2] + (-fn).clamp_min(0),
                  diffusion[3] + fs.clamp_min(0)]
        coeffs = [a.masked_fill(~active, 0) for a in coeffs]
        diagonal = torch.where(active, diagonal, torch.ones_like(diagonal))
        return diagonal, coeffs, pressure, source, active

    def _predict(self, component: str) -> torch.Tensor:
        """Jacobi-iterated momentum prediction. Returns d (velocity/relaxed-diagonal)."""
        if component == "u":
            diagonal, coeffs, pressure, source, active = self._momentum_u()
        else:
            diagonal, coeffs, pressure, source, active = self._momentum_v()
        field = self.u if component == "u" else self.v
        old = field.clone()
        alpha_relax = self.config.velocity_relaxation
        # Transient inertia: always active in two-phase mode (pseudo-transient)
        # Uses dt from config or the step() argument.
        dt_eff = self._current_dt
        if dt_eff is not None and dt_eff > 0:
            rho_face = self._rho_face_u() if component == "u" else self._rho_face_v()
            width = self.dy if component == "u" else self.dx
            inertia = rho_face * width * self.dx / dt_eff
            diagonal = diagonal + inertia
            pressure = pressure + inertia * old
        relaxed = diagonal / alpha_relax
        rhs = pressure + source + (1 - alpha_relax) / alpha_relax * diagonal * old
        inner_tol = 1e-8
        for _ in range(200):
            update = (rhs + self._neighbor_sum(field, coeffs)) / relaxed
            error = torch.max(torch.abs(update[active] - field[active]))
            field[active] = 0.9 * update[active] + 0.1 * field[active]
            if error.item() < inner_tol:
                break
        distance_area = self.dy if component == "u" else self.dx
        return torch.where(active, distance_area / relaxed, 0)

    @staticmethod
    def _neighbor_sum(field, coeffs):
        return sum(a * value for a, value in zip(coeffs, _neighbors(field)))

    def _csf_face_forces(self):
        """Brackbill CSF force (N/m³) interpolated to the interior MAC faces.

        Returns ``(f_u, f_v)`` with shapes ``(ny, nx-1)`` and ``(ny-1, nx)``,
        or ``(None, None)`` when surface tension is switched off so that the
        single-phase / sigma=0 behaviour is bit-for-bit unchanged.
        """
        if (self.props is None or not self.props.surface_tension
                or self.props.sigma == 0.0):
            return None, None
        if self.tp.csf_balance == "sharp_facet":
            return sharp_facet_pressure_forces(self.alpha, self.props.sigma, self.dx, self.dy,
                                                facet_radius=self.tp.csf_facet_radius)
        if self.tp.csf_balance == "facet_stress":
            return facet_surface_stress_forces(self.alpha, self.props.sigma, self.dx, self.dy)
        if getattr(self.tp, 'csf_balance', 'balanced') == 'balanced':
            return self._balanced_csf_face_forces(self.props.sigma)
        f = self.props.csf(self.alpha, self.dx, self.dy)      # (ny, nx, 2)
        f_u = 0.5 * (f[:, :-1, 0] + f[:, 1:, 0])
        f_v = 0.5 * (f[:-1, :, 1] + f[1:, :, 1])
        return f_u, f_v

    def _balanced_csf_face_forces(self, sigma):
        """Use the supplied surface-tension coefficient with this phase geometry."""
        return balanced_csf_face_forces(
            self.alpha, sigma, self.dx, self.dy,
            smoothing=getattr(self.tp, 'csf_smoothing', 3),
            curvature=getattr(self.tp, 'csf_curvature', 'divergence'),
            right_angle_sidewalls=self.tp.csf_right_angle_sidewalls,
            mixed_cell_weighting=self.tp.csf_mixed_cell_weighting,
            facet_radius=self.tp.csf_facet_radius)

    def _divergence(self) -> torch.Tensor:
        return ((self.u[:, 1:] - self.u[:, :-1]) / self.dx
                + (self.v[1:] - self.v[:-1]) / self.dy)

    def _pressure_correction(self, du, dv) -> torch.Tensor:
        """Pressure correction equation (Poisson).

        Uses a *reference density* (liquid density) for the pressure-velocity
        coupling coefficients.  This is standard practice for variable-density
        SIMPLE: the pressure correction is a Laplacian-like equation whose
        role is to drive the velocity field toward divergence-free, not to
        transport density.  Using a constant reference density avoids
        ill-conditioning at the density interface.
        """
        if self.tp.enabled and self.props is not None:
            rho_ref = self.props.rho_liquid
        else:
            rho_ref = float(self.config.density)

        cu = rho_ref * self.dy * du
        cv = rho_ref * self.dx * dv
        ce, cw, cn, cs = (torch.zeros_like(self.p) for _ in range(4))
        ce[:, :-1], cw[:, 1:] = cu[:, 1:-1], cu[:, 1:-1]
        cn[:-1], cs[1:] = cv[1:-1], cv[1:-1]

        # Boundary conditions for pressure correction:
        # - Top atmosphere: p'[-1, :] = 0 → remove north coefficient at top row
        # - Side outlet (if any): p'[:, -1] = 0 → remove east coefficient at outlet
        # - Closed domain: include all interior face fluxes
        if self.tp.top_atmosphere:
            cn[-1, :] = 0  # no north neighbour at top (p' fixed = 0)
        if self.tp.side_outlet:
            ce[:, -1] = 0  # no east neighbour at outlet
            # include outlet flux via cu[:, -1] in the correction
        else:
            # Closed domain: east-most face connects to last cell only
            ce[:, -1] = cu[:, -1]  # half-volume at boundary

        diagonal = ce + cw + cn + cs
        # For isolated closed cells (no open faces), set diagonal = 1
        diagonal = torch.where(
            diagonal > 0,
            diagonal,
            torch.ones_like(diagonal))
        diagonal = torch.where(self.fluid, diagonal, torch.ones_like(diagonal))

        coeffs = [ce.clone(), cw, cn, cs]

        def matvec(q):
            return diagonal * q - self._neighbor_sum(q, coeffs)

        # Mass imbalance: b = -rho_ref * div(u*area)
        b = -(rho_ref * self.dx * self.dy * self._divergence()).masked_fill(~self.fluid, 0)

        q = torch.zeros_like(b)
        r = b.clone()
        norm = torch.linalg.vector_norm(b).item()
        if norm == 0:
            return q
        z = r / diagonal
        direction, rz = z.clone(), torch.sum(r * z)
        target = max(norm * self.tp.pressure_rtol, 1e-14)
        for _ in range(max(200, self.config.nx * self.config.ny)):
            ad = matvec(direction)
            denominator = torch.sum(direction * ad)
            if denominator.item() <= 0 or not torch.isfinite(denominator):
                break
            step = rz / denominator
            q += step * direction
            r -= step * ad
            self.cg_diagnostics["residual"] = torch.linalg.vector_norm(r).item()
            if self.cg_diagnostics["residual"] <= target:
                self.cg_diagnostics["converged"] = True
                return q
            z = r / diagonal
            new_rz = torch.sum(r * z)
            direction = z + (new_rz / rz) * direction
            rz = new_rz
        return q

    def _boundaries(self, projection: bool = False):
        """Apply boundary conditions.

        ``projection=True`` is used by the transient Chorin path: the
        atmospheric pressure datum is then imposed on the top *face* inside the
        Poisson operator, so the top cell-centre level must not be overwritten.
        """
        # Inlet
        self.u[:, 0] = self.config.inlet_velocity if self.config.inlet_velocity != 0 else 0.0
        # Bottom wall
        if self.tp.bottom_wall:
            self.v[0, :] = 0.0
        # Top atmosphere
        if self.tp.top_atmosphere:
            if not projection:
                self.v[-1, :] = self.v[-2, :]  # zero gradient (SIMPLE path)
                self.p[-1, :] = 0.0  # atmospheric (SIMPLE path gauge)
            # In the projection path the top face velocity is *corrected* by the
            # pressure datum p=0 imposed on that face; overwriting it with a
            # zero-gradient copy would leave the top cell's divergence
            # uncorrectable and poison the whole elliptic solve.
        # Side outlet
        if self.tp.side_outlet:
            self.u[:, -1] = self.u[:, -2]
            self.p[:, -1] = 0.0
            self.p[:, 0] = 0.0
        # Mask inactive
        self.u.masked_fill_(~self._u_active, 0)
        self.v.masked_fill_(~self._v_active, 0)

    def _stress_viscosities(self):
        """Vertex viscosities inside the box and at its two no-slip lids."""
        mu = self.mu_field
        if self.tp.plic_vertex_fraction:
            estimator = planar_shear_fraction if self.tp.planar_shear_viscosity else vertex_liquid_fraction
            fraction = estimator(self.alpha, method=self.tp.stress_reconstruction or self.tp.plic_reconstruction)
            vertex = mixture_viscosity(fraction, self.props.mu_liquid, self.props.mu_gas)
        elif self.tp.harmonic_vertex_viscosity:
            quadrants = torch.stack((mu[:-1, :-1], mu[1:, :-1], mu[:-1, 1:], mu[1:, 1:]))
            smallest = quadrants.amin(dim=0)
            # Scale the reciprocals and take the zero-viscosity limit explicitly.
            safe = torch.where(quadrants > 0, quadrants, 1.)
            vertex = 4 * smallest / (smallest / safe).sum(dim=0).clamp_min(1.)
        else:
            vertex = 0.25 * (mu[:-1, :-1] + mu[1:, :-1] + mu[:-1, 1:] + mu[1:, 1:])
        lids = 0.5 * (mu[[0, -1], :-1] + mu[[0, -1], 1:])
        if self.tp.free_slip_lids:
            lids = torch.zeros_like(lids)
        return vertex, lids

    def _normal_viscosities(self):
        if not self.tp.plic_normal_viscosity:
            return self.mu_field, self.mu_field
        fx, fy = centreline_liquid_fractions(self.alpha, method=self.tp.stress_reconstruction or self.tp.plic_reconstruction)
        materials = self.props.mu_liquid, self.props.mu_gas
        return mixture_viscosity(fx, *materials), mixture_viscosity(fy, *materials)

    def _stress_viscous_rate(self, *, sufficient=None):
        """Maximum absolute row sum bound for the density-scaled stress operator."""
        mu, rho = self.mu_field, self.rho_field
        vertex, lids = self._stress_viscosities()
        shear_mu = torch.zeros((self.ny+1, self.nx+1), dtype=mu.dtype, device=mu.device)
        shear_mu[1:-1, 1:-1] = vertex
        shear_mu[[0, -1], 1:-1] = lids
        # Each normal stress difference couples two same-component faces per
        # cell. Each shear stress also couples two transverse faces per vertex.
        normal_x, normal_y = self._normal_viscosities()
        mu_x = normal_x[:, :-1] + normal_x[:, 1:]
        mu_y = normal_y[:-1] + normal_y[1:]
        adjacent_y = shear_mu[1:, 1:-1] + shear_mu[:-1, 1:-1]
        adjacent_x = shear_mu[1:-1, 1:] + shear_mu[1:-1, :-1]
        row_u = (4*mu_x/self.dx**2 + 2*adjacent_y*(1/self.dy**2 + 1/(self.dx*self.dy)))
        row_v = (4*mu_y/self.dy**2 + 2*adjacent_x*(1/self.dx**2 + 1/(self.dx*self.dy)))
        mass_u = (rho[:, :-1] + rho[:, 1:]) / 2
        mass_v = (rho[:-1] + rho[1:]) / 2
        bound = max((row_u / mass_u).max().item(), (row_v / mass_v).max().item())
        if (not self.tp.viscous_bound_iterations or bound == 0.
                or (sufficient is not None and sufficient(bound))):
            return bound

        # For K=B.T W B, C=M^-1 |B|.T W |B| dominates |M^-1 K|
        # entrywise. For every positive q, max(Cq/q) bounds the spectral
        # radius by the infinity norm after diagonal similarity scaling.
        # The normal wall velocities are fixed and have no matrix columns.
        qu = torch.ones_like(mass_u)
        qv = torch.ones_like(mass_v)
        for _ in range(self.tp.viscous_bound_iterations):
            u = torch.nn.functional.pad(qu, (1,1))
            v = torch.nn.functional.pad(qv, (0,0,1,1))
            xx = 2*normal_x*(u[:,1:] + u[:,:-1]) / self.dx**2
            yy = 2*normal_y*(v[1:] + v[:-1]) / self.dy**2
            shear = vertex*((qu[1:] + qu[:-1])/self.dy + (qv[:,1:] + qv[:,:-1])/self.dx)
            u_shear = torch.cat((2*lids[:1]*qu[:1]/self.dy, shear,
                                 2*lids[1:]*qu[-1:]/self.dy))
            v_shear = torch.nn.functional.pad(shear, (1,1))
            ru = (xx[:,1:] + xx[:,:-1] + (u_shear[1:] + u_shear[:-1])/self.dy) / mass_u
            rv = (yy[1:] + yy[:-1] + (v_shear[:,1:] + v_shear[:,:-1])/self.dx) / mass_v
            bound = min(bound, max((ru / qu).max().item(), (rv / qv).max().item()))
            if sufficient is not None and sufficient(bound):
                return bound
            scale = torch.maximum(ru.max(), rv.max())
            if scale == 0.:
                return 0.
            # Keep zero-viscosity faces in the positive scaling domain.
            qu = (ru / scale).clamp_min(torch.finfo(ru.dtype).eps)
            qv = (rv / scale).clamp_min(torch.finfo(rv.dtype).eps)
        return bound

    def _hysing_stresses(self, u, v, viscosities=None):
        """Normal stresses at cell centres and shear stress at vertices."""
        if viscosities is None:
            viscosities = (*self._normal_viscosities(), *self._stress_viscosities())
        mu_x, mu_y, vertex_mu, lids = viscosities
        normal_x = 2.0 * mu_x * (u[:, 1:] - u[:, :-1]) / self.dx
        normal_y = 2.0 * mu_y * (v[1:] - v[:-1]) / self.dy
        shear = mu_x.new_zeros((self.ny+1, self.nx+1))
        shear[1:-1, 1:-1] = vertex_mu * ((u[1:, 1:-1] - u[:-1, 1:-1]) / self.dy
                                        + (v[1:-1, 1:] - v[1:-1, :-1]) / self.dx)
        # Vertical walls carry no shear. At the lids the half-cell gradient
        # supplies tangential traction and v vanishes along the whole wall.
        shear[0, 1:-1] = 2*lids[0] * u[0, 1:-1] / self.dy
        shear[-1, 1:-1] = -2*lids[1] * u[-1, 1:-1] / self.dy
        return normal_x, normal_y, shear

    def _hysing_stress_forces(self, u, v, viscosities=None):
        """Full Newtonian stress divergence on evolved faces of the mixed-wall box."""
        normal_x, normal_y, shear = self._hysing_stresses(u, v, viscosities)
        return ((normal_x[:, 1:] - normal_x[:, :-1]) / self.dx
                + (shear[1:, 1:-1] - shear[:-1, 1:-1]) / self.dy,
                (normal_y[1:] - normal_y[:-1]) / self.dy
                + (shear[1:-1, 1:] - shear[1:-1, :-1]) / self.dx)

    def _implicit_stress_predictor(self, rhs_u, rhs_v, rho_u, rho_v, dt):
        """Solve (M - dt L) w = M rhs for the two coupled MAC components.

        L is the discrete symmetric stress divergence with frozen phase
        viscosities. Solve for w - rhs with homogeneous normal wall values.
        """
        viscosities = (*self._normal_viscosities(), *self._stress_viscosities())
        mu_x, mu_y, vertex, lids = viscosities

        def pack(u, v):
            return torch.cat((u.reshape(-1), v.reshape(-1)))

        # Diagonal of M - dt L. Reflection at a no-slip lid gives twice
        # the interior shear coefficient. The side walls have zero shear.
        shear_y = torch.cat((2*lids[:1], vertex, 2*lids[1:]), dim=0)
        shear_x = torch.nn.functional.pad(vertex, (1, 1))
        diagonal = pack(
            rho_u + dt*(2*(mu_x[:, :-1]+mu_x[:, 1:])/self.dx**2
                        + (shear_y[:-1]+shear_y[1:])/self.dy**2),
            rho_v + dt*(2*(mu_y[:-1]+mu_y[1:])/self.dy**2
                        + (shear_x[:, :-1]+shear_x[:, 1:])/self.dx**2),
        )
        mass = pack(rho_u, rho_v)
        residual = dt * pack(*self._hysing_stress_forces(rhs_u, rhs_v, viscosities))
        correction = torch.zeros_like(residual)
        norm = torch.linalg.vector_norm(residual).item()
        if norm == 0.:
            return rhs_u, rhs_v, 0
        direction = residual / diagonal
        rz = torch.dot(residual, direction)
        trial_u, trial_v = torch.zeros_like(rhs_u), torch.zeros_like(rhs_v)
        for iteration in range(1, mass.numel()+1):
            trial_u[:, 1:-1] = direction[:rho_u.numel()].reshape_as(rho_u)
            trial_v[1:-1, :] = direction[rho_u.numel():].reshape_as(rho_v)
            product = mass*direction - dt*pack(*self._hysing_stress_forces(trial_u, trial_v, viscosities))
            denominator = torch.dot(direction, product)
            if not torch.isfinite(denominator) or denominator <= 0:
                break
            step = rz/denominator
            correction += step*direction
            residual -= step*product
            if torch.linalg.vector_norm(residual).item() <= 1.e-10*norm:
                u, v = rhs_u.clone(), rhs_v.clone()
                u[:, 1:-1] += correction[:rho_u.numel()].reshape_as(rho_u)
                v[1:-1, :] += correction[rho_u.numel():].reshape_as(rho_v)
                return u, v, iteration
            z = residual / diagonal
            new_rz = torch.dot(residual, z)
            direction = z + (new_rz/rz)*direction
            rz = new_rz
        raise RuntimeError("implicit viscous stress solve did not converge")

    def _advective_accel(self, order: int = 1):
        """Advective acceleration ``u·∇u`` on the interior MAC faces.

        Written in *advective* (non-conservative) form because that is the form
        of the single-fluid variable-density momentum balance the predictor
        already integrates: ``∂u/∂t = (∇·τ - ∇p)/ρ + g - u·∇u``.

        Two discretisations are available:

        ``order=1`` (``momentum_advection_scheme="upwind"``, default)
            First-order upwind.  The predictor is explicit, so upwind keeps the
            convection bounded for CFL ≤ 1 and cannot create a new extremum
            next to a large density jump.  Its leading error is a numerical
            viscosity ``|u|·Δ/2`` on the advected velocity, which at dam-break
            resolution is an *effective* Reynolds number of a few tens and
            measurably holds a surge front back.

        ``order=2`` (``momentum_advection_scheme="limited2"``)
            Second-order one-sided difference,

            .. math::

                \\partial_x u \\approx \\frac{\\Delta^- + \\tfrac12 \\psi (\\Delta^- - \\Delta^{--})}{\\Delta x},
                \\qquad \\Delta^- = u_i - u_{i-1},\\; \\Delta^{--} = u_{i-1} - u_{i-2},

            with a clipped van Leer limiter ``ψ ∈ [0, 1]`` on the ratio
            ``Δ⁻⁻/Δ⁻`` (and the mirror stencil for ``u < 0``).  The form
            is *exact for a linearly varying face velocity* for any ``ψ``, so
            the scheme is second-order in smooth regions, and ``ψ → 0`` at a
            sign change of ``Δ⁻`` or at a local extremum, where it falls back to
            the bounded first-order upwind stencil exactly.  The limiter is what
            makes the sharper stencil safe across the gas/liquid density jump.

        Index conventions (staggered MAC, ``dx``/``dy`` may differ):

        * ``u[j, i]`` sits at ``(x = i·dx, y = (j + 1/2)·dy)``;
        * ``v[j, i]`` sits at ``(x = (i + 1/2)·dx, y = j·dy)``.

        Returns
        -------
        (adv_u, adv_v)
            ``adv_u`` has the shape of the updated ``u`` block
            ``(ny-2, nx-1)``, ``adv_v`` that of the updated ``v`` block
            ``(ny-1, nx-2)`` — exactly the blocks the predictor adds to.
        """
        ny, nx = self.ny, self.nx
        u, v = self.u, self.v
        dx, dy = self.dx, self.dy

        # --- advecting velocities (same in both orders: they only select the
        # upwind direction, so their own order does not set the scheme order) ---
        v_at_u = 0.25 * (
            v[slice(1, ny - 1), slice(0, nx - 1)] + v[slice(1, ny - 1), slice(1, nx)]
            + v[slice(2, ny), slice(0, nx - 1)] + v[slice(2, ny), slice(1, nx)]
        )
        u_at_v = 0.25 * (
            u[slice(0, ny - 1), slice(1, nx - 1)] + u[slice(0, ny - 1), slice(2, nx)]
            + u[slice(1, ny), slice(1, nx - 1)] + u[slice(1, ny), slice(2, nx)]
        )

        # --- u-momentum: interior faces rows 1..ny-2, cols 1..nx-1 ---
        ri, ci = slice(1, ny - 1), slice(1, nx)
        u_c = u[ri, ci]
        u_w = u[ri, slice(0, nx - 1)]
        u_e = u[ri, slice(2, nx + 1)]
        u_s = u[slice(0, ny - 2), ci]
        u_n = u[slice(2, ny), ci]

        # --- v-momentum: interior faces rows 1..ny-1, cols 1..nx-2 ---
        rj, cj = slice(1, ny), slice(1, nx - 1)
        v_c = v[rj, cj]
        v_s = v[slice(0, ny - 1), cj]
        v_n = v[slice(2, ny + 1), cj]
        v_w = v[rj, slice(0, nx - 2)]
        v_e = v[rj, slice(2, nx)]

        if order <= 1:
            dudx = torch.where(u_c >= 0.0, (u_c - u_w) / dx, (u_e - u_c) / dx)
            dudy = torch.where(v_at_u >= 0.0, (u_c - u_s) / dy, (u_n - u_c) / dy)
            adv_u = u_c * dudx + v_at_u * dudy

            dvdy = torch.where(v_c >= 0.0, (v_c - v_s) / dy, (v_n - v_c) / dy)
            dvdx = torch.where(u_at_v >= 0.0, (v_c - v_w) / dx, (v_e - v_c) / dx)
            adv_v = u_at_v * dvdx + v_c * dvdy
            return adv_u, adv_v

        # --- second order: extend both arrays by two ghost rows/cols
        # (replicate), then index in the *original* index space ---
        up = _replicate_pad(u, 2)
        vp = _replicate_pad(v, 2)

        def sl(arr, r0, r1, c0, c1):
            return arr[2 + r0:2 + r1, 2 + c0:2 + c1]

        dudx = _limited_upwind_difference(
            u_c, sl(up, 1, ny - 1, 0, nx - 1), sl(up, 1, ny - 1, -1, nx - 2),
            sl(up, 1, ny - 1, 2, nx + 1), sl(up, 1, ny - 1, 3, nx + 2), u_c, dx)
        dudy = _limited_upwind_difference(
            u_c, sl(up, 0, ny - 2, 1, nx), sl(up, -1, ny - 3, 1, nx),
            sl(up, 2, ny, 1, nx), sl(up, 3, ny + 1, 1, nx), v_at_u, dy)
        # The two outermost interior faces on each side have no genuine second
        # neighbour (only the replicated ghost), so the limiter there would be
        # fed by phantom curvature.  Those layers are kept first order.
        dudx = torch.where(
            _interior_mask(nx - 1, 1, nx - 2), dudx,
            torch.where(u_c >= 0.0, (u_c - u_w) / dx, (u_e - u_c) / dx))
        dudy = torch.where(
            _interior_mask(ny - 2, 1, ny - 3)[:, None], dudy,
            torch.where(v_at_u >= 0.0, (u_c - u_s) / dy, (u_n - u_c) / dy))
        adv_u = u_c * dudx + v_at_u * dudy

        dvdy = _limited_upwind_difference(
            v_c, sl(vp, 0, ny - 1, 1, nx - 1), sl(vp, -1, ny - 2, 1, nx - 1),
            sl(vp, 2, ny + 1, 1, nx - 1), sl(vp, 3, ny + 2, 1, nx - 1), v_c, dy)
        dvdx = _limited_upwind_difference(
            v_c, sl(vp, 1, ny, 0, nx - 2), sl(vp, 1, ny, -1, nx - 3),
            sl(vp, 1, ny, 2, nx), sl(vp, 1, ny, 3, nx + 1), u_at_v, dx)
        dvdy = torch.where(
            _interior_mask(ny - 1, 1, ny - 2)[:, None], dvdy,
            torch.where(v_c >= 0.0, (v_c - v_s) / dy, (v_n - v_c) / dy))
        dvdx = torch.where(
            _interior_mask(nx - 2, 1, nx - 3), dvdx,
            torch.where(u_at_v >= 0.0, (v_c - v_w) / dx, (v_e - v_c) / dx))
        adv_v = u_at_v * dvdx + v_c * dvdy
        return adv_u, adv_v

    def stable_time_step(
        self,
        cfl: float = 0.4,
        capillary_safety: float = 0.5,
        viscous_safety: float = 0.25,
    ) -> float:
        """Estimate the stable step for the configured two-phase predictor.

        The transient predictor is explicit in convection, diffusion and
        surface tension, so the step respects three limits:

        * CFL on the MAC faces: ``dt ≤ cfl·h/|u|_max``;
        * explicit viscous diffusion: ``dt ≤ 0.25·h²/ν_max`` with
          ``ν = μ/ρ`` taken *per cell* (the gas phase is the restrictive one in
          an air/water pair, its kinematic viscosity is ~30× the liquid's);
        * capillary wave: ``dt ≤ c·sqrt(ρ_l h³/(2πσ))`` (Brackbill et al. 1992).

        Backward-Euler stress removes the explicit viscous stability constraint.
        A quiescent case without surface tension uses the viscous estimate
        for its initial step when available.

        When convection is included in the momentum predictor, the advective
        and diffusive rates share its explicit step budget. The full-stress
        option bounds the density-scaled viscous matrix using its row sums,
        including lid traction and the coupling between velocity components.

        ``h = min(dx, dy)``.  Returns a positive finite float; callers that step
        manually must respect it or the interface transport raises (PLIC
        rejects directional CFL > 1).
        """
        h = min(self.dx, self.dy)
        u, v = self.u, self.v
        u, v = self._plic_transport_velocities(u, v)
        umax = max(float(u.abs().max()), float(v.abs().max()))
        dt_cfl = cfl * h / umax if umax > 0.0 else math.inf
        dt_cap = math.inf
        if (self.props is not None and self.props.surface_tension
                and self.props.sigma > 0.0):
            dt_cap = capillary_safety * math.sqrt(
                self.props.rho_liquid * h ** 3 / (2.0 * math.pi * self.props.sigma))
        dt_visc = math.inf
        if self.tp.implicit_viscous_stress:
            # With a resting interface and no surface tension, use a finite
            # diffusive launch step until the advective speed becomes available.
            if umax == 0. and not (self.props.surface_tension and self.props.sigma > 0.):
                rate = self._stress_viscous_rate()
                if rate > 0.:
                    dt_visc = 8.0 * viscous_safety / rate
        elif self.tp.conservative_viscous_stress:
            # The negative stress operator is self-adjoint in the face mass
            # inner product. Forward Euler's negative-real limit is 2/rate.
            sufficient = None
            if (self.tp.viscous_bound_iterations and 0. < dt_cap <= dt_cfl
                    and math.isfinite(dt_cap) and viscous_safety > 0.):
                # Each rescaling only reduces the bound. Once this candidate
                # admits the capillary step, tighter bounds give the same dt.
                def sufficient(bound):
                    diffusion = 8.0 * viscous_safety / bound if bound else math.inf
                    if self.tp.momentum_advection and umax > 0. and 0. < diffusion < math.inf:
                        return dt_cap <= 1.0 / (1.0 / dt_cfl + 1.0 / diffusion)
                    return dt_cap <= diffusion
            rate = self._stress_viscous_rate(sufficient=sufficient)
            if rate > 0:
                dt_visc = 8.0 * viscous_safety / rate
        elif self.props is not None and self.mu_field is not None:
            nu_max = float((self.mu_field / self.rho_field).max())
            if nu_max > 0.0:
                dt_visc = viscous_safety * h * h / nu_max
        dt = min(dt_cfl, dt_visc, dt_cap)
        if self.tp.implicit_viscous_stress and self.tp.gravity:
            # Limit displacement from gravity during acceleration out of rest.
            dt = min(dt, math.sqrt(cfl*h/abs(self.tp.gravity)))
        if self.tp.momentum_advection and dt > 0.0 and umax > 0.0 and math.isfinite(dt_visc):
            # Both upwind transport and the Laplacian draw from the centre
            # coefficient of the same explicit Euler predictor. Their rates
            # add. Taking only the smaller individual step can make this
            # coefficient negative even when each individual limit holds.
            dt = min(dt, 1.0 / (1.0 / dt_cfl + 1.0 / dt_visc))
        if not math.isfinite(dt) or dt <= 0.0:
            raise ValueError("no finite stable step (check velocities and properties)")
        return float(dt)

    def _plic_transport_velocities(self, u, v):
        """Face velocities used by both the PLIC flux and its Courant estimate."""
        if self.tp.plic_half_face_velocities or self.tp.plic_linear_face_flux:
            return linear_half_face_velocities(u, v, endpoints=self.tp.plic_linear_face_flux)
        return u, v

    def _advect_vof(self, dt: float):
        """Advect the volume fraction with the configured interface scheme."""
        if getattr(self.tp, "vof_scheme", "upwind") == "plic":
            u, v = self.u, self.v
            if not self.tp.side_outlet:
                # Closed walls carry zero phase flux. Reconstruction of nearby
                # interior fluxes uses the separately configured sidewall stencil.
                u = u.clone()
                u[:, 0] = 0.0
                u[:, -1] = 0.0
                v = v.clone()
                v[0, :] = 0.0
                v[-1, :] = 0.0
            # Alternate the sweep order so the Lie splitting is not biased
            # towards +x every step.
            order = "xy" if self._plic_sweeps % 2 == 0 else "yx"
            self._plic_sweeps += 1
            self.plic_diagnostics = {}
            u, v = self._plic_transport_velocities(u, v)
            compression = self.tp.sealed_pressure_gauge
            if self.tp.atmospheric_plic_compression:
                # PLIC closes the upper phase flux while projection leaves the
                # atmospheric normal velocity free. Only the top cell row
                # loses the discrete divergence cancellation between sweeps.
                compression = torch.ones_like(self.alpha, dtype=torch.bool)
                compression[-1] = False
            self.alpha = advect_plic(
                self.alpha, u, v, dt, self.dx, self.dy, order=order,
                conservative_bounds=True, split_compression=compression,
                diagnostics=self.plic_diagnostics, flux_ledger=self.plic_flux_ledger,
                reflect_x_walls=self.tp.plic_reflect_x_walls,
                complementary_split_flux=self.tp.plic_complementary_split_flux,
                direct_phase_flux=self.tp.plic_direct_phase_flux,
                isolated_disk_flux=self.tp.plic_isolated_disk_flux,
                reconstruction=self.tp.plic_reconstruction, half_face_velocities=self.tp.plic_half_face_velocities and not self.tp.plic_linear_face_flux,
                linear_face_flux=self.tp.plic_linear_face_flux, swept_depth_moments=self.tp.swept_mass_centroids)
        else:
            self.alpha = self.vof.advect(self.alpha, self.u, self.v, dt)
        self._update_properties()

    @staticmethod
    def _pressure_amg_preconditioner(diag, east, north, gauge_weight):
        """Construct a symmetric V-cycle on this step's variable-density operator."""
        try:
            import pyamg
            from scipy.sparse import diags
        except ImportError as exc:
            raise ImportError("AMG pressure preconditioning requires tensorfvm[amg]") from exc

        ny, nx = diag.shape
        # Zero entries at the ends of rows prevent spurious wraparound edges.
        horizontal = -east.flatten()[:-1].numpy()
        vertical = -north[:-1].flatten().numpy()
        diagonal = diag.flatten().numpy().copy()
        # Ground the auxiliary operator so the coarse solve is nonsingular.
        # For compatible RHS a grounded solution and a Neumann solution differ
        # only by a constant. Project on both sides to preserve symmetry.
        if gauge_weight is not None:
            diagonal[0] += float(gauge_weight)
        matrix = diags((vertical, horizontal, diagonal, horizontal, vertical),
                       (-nx, -1, 0, 1, nx), shape=(nx*ny, nx*ny), format="csr")
        cycle = pyamg.ruge_stuben_solver(matrix, max_coarse=50).aspreconditioner(cycle="V")

        if gauge_weight is None:
            # The atmospheric top face fixes absolute pressure, including its mean.
            def apply_atmospheric(residual):
                return torch.from_numpy(cycle @ residual.flatten().numpy()).reshape(ny, nx)
            return apply_atmospheric

        def apply(residual):
            mean = residual.mean()
            compatible = (residual - mean).flatten().numpy()
            correction = torch.from_numpy(cycle @ compatible).reshape(ny, nx)
            return correction - correction.mean() + mean / gauge_weight

        return apply

    def __getstate__(self):
        # The CPU AMG cycle contains callables. A restarted solver rebuilds it
        # from its pressure operator on the next nontrivial projection.
        state = self.__dict__.copy()
        state.pop("_uniform_amg_cache", None)
        return state

    def _step_amg_preconditioner(self, diag, east, north, gauge_weight):
        if self.tp.rho_liquid != self.tp.rho_gas:
            return self._pressure_amg_preconditioner(diag, east, north, gauge_weight)
        # Geometry, gauge and manually supplied density fields can change.
        # Reuse only on exact equality of the coefficients used by the V-cycle.
        cache = getattr(self, "_uniform_amg_cache", None)
        gauge = None if gauge_weight is None else float(gauge_weight)
        if cache is not None:
            old_diag, old_east, old_north, old_gauge, cycle = cache
            if (
                gauge == old_gauge
                and diag.dtype == old_diag.dtype
                and diag.device == old_diag.device
                and torch.equal(diag, old_diag)
                and torch.equal(east, old_east)
                and torch.equal(north, old_north)
            ):
                return cycle
        cycle = self._pressure_amg_preconditioner(diag, east, north, gauge_weight)
        # These projection-local tensors are freshly assembled each step.
        self._uniform_amg_cache = (diag, east, north, gauge, cycle)
        return cycle

    @staticmethod
    def _sealed_pressure_flux_sum(q, east, north):
        """Accumulate each interior conductance times its pressure jump on both cells."""
        flux_x = east * (q[:, :-1] - q[:, 1:])
        flux_y = north * (q[:-1, :] - q[1:, :])
        result = torch.zeros_like(q)
        result[:, :-1] += flux_x
        result[:, 1:] -= flux_x
        result[:-1, :] += flux_y
        result[1:, :] -= flux_y
        return result

    def _projection_pressure(self, u_star, v_star, dt):
        """Chorin projection pressure solve for variable-density flow.

        Solves:  ∇·(1/ρ ∇φ) = (1/dt) ∇·u*

        Returns the pressure *correction* φ (not the pressure): the caller
        updates p ← p + φ, so the scheme is the standard incremental-pressure
        projection.  The 1/ρ weighting is the key: it naturally handles density
        jumps. PCG uses Jacobi by default or a CPU AMG cycle for sealed or atmospheric tanks.
        """
        ny, nx = self.ny, self.nx
        # Face inverse density (harmonic mean for sharp interfaces)
        inv_rho_u, inv_rho_v = self._projection_inverse_density()

        # Laplacian coefficients
        ce = inv_rho_u * self.dy / self.dx  # (ny, nx-1)
        cn = inv_rho_v * self.dx / self.dy  # (ny-1, nx)

        # Build diagonal and off-diagonals properly
        # For cell (j,i):
        #   diag = (ce_east if has east) + (ce_west if has west)
        #        + (cn_north if has north) + (cn_south if has south)
        #   east_off = -ce[j,i]   (coeff of q[j,i+1])
        #   west_off = -ce[j,i-1] (coeff of q[j,i-1])
        #   north_off = -cn[j,i]  (coeff of q[j+1,i])
        #   south_off = -cn[j-1,i](coeff of q[j-1,i])

        # Use padding to build full-size arrays
        ce_e = torch.zeros((ny, nx), device=self.config.device, dtype=self.p.dtype)
        ce_e[:, :-1] = ce        # east face of cell (j,i) for i < nx-1
        ce_w = torch.zeros((ny, nx), device=self.config.device, dtype=self.p.dtype)
        ce_w[:, 1:] = ce         # west face of cell (j,i) for i > 0
        cn_n = torch.zeros((ny, nx), device=self.config.device, dtype=self.p.dtype)
        cn_n[:-1, :] = cn        # north face of cell (j,i) for j < ny-1
        cn_s = torch.zeros((ny, nx), device=self.config.device, dtype=self.p.dtype)
        cn_s[1:, :] = cn         # south face of cell (j,i) for j > 0

        diag = ce_e + ce_w + cn_n + cn_s
        # matvec below is  diag*q - sum(off*neighbour); for the standard
        # five-point -Laplacian (diag*q - ce_e*q_E - ...) the off-diagonals
        # must be *positive* here.  Negating them (the previous code) turned
        # the operator into sum(ce*(q + q_neighbour)), a positive-definite
        # Helmholtz-like matrix whose inverse is not the projection: the
        # correction then *amplified* divergence by (1 + 1/(dx dy)).
        off_e = ce_e    # coefficient of east neighbor
        off_w = ce_w    # coefficient of west neighbor
        off_n = cn_n    # coefficient of north neighbor
        off_s = cn_s    # coefficient of south neighbor

        # Boundary conditions.
        # A sealed box has no Dirichlet datum: the pressure operator is a pure
        # Neumann Laplacian, singular up to an additive constant. Require
        # an explicit gauge before solving it.
        if not self.tp.top_atmosphere and not self.tp.side_outlet and not self.tp.sealed_pressure_gauge:
            raise ValueError(
                "two-phase transient projection needs a pressure datum: set "
                "top_atmosphere=True (p=0 on the top face) or "
                "side_outlet=True (p=0 on the side columns). A fully sealed "
                "domain gives an all-Neumann Poisson problem whose pressure "
                "level is not unique. For a sealed rectangular box enable sealed_pressure_gauge."
            )
        # Top atmosphere: p = 0 on the top *face*, i.e. half a cell above the
        # top cell centre.  The half-cell distance is what makes the discrete
        # hydrostatic gradient exact on the topmost interior face:
        #   (p_top - p_below)/dy = -rho_g g   with  p_top = rho_g g dy/2.
        if self.tp.top_atmosphere:
            inv_rho_top = 1.0 / self.rho_field[-1, :]
            diag[-1, :] = diag[-1, :] + 2.0 * inv_rho_top * self.dx / self.dy

        # Bottom wall: no flux (Neumann) → south face already 0 at j=0 (cn_s[0]=0)
        # Side walls: no flux → ce_e[:,-1]=0 and ce_w[:,0]=0 already

        # Replace zero diagonal with 1 (isolated/solid cells)
        diag = torch.where(diag > 0, diag, torch.ones_like(diag))
        diag = torch.where(self.fluid, diag, torch.ones_like(diag))

        coeffs_proj = [off_e, off_w, off_n, off_s]

        gauge_weight = diag.mean() if self.tp.sealed_pressure_gauge else None

        def matvec_proj(q):
            if self.tp.pressure_face_flux_matvec:
                result = self._sealed_pressure_flux_sum(q, ce, cn)
            else:
                result = diag * q - self._neighbor_sum(q, coeffs_proj)
            # A rank-one term fixes the constant mode while preserving the
            # Neumann operator on every zero-mean pressure field.
            if gauge_weight is not None:
                result = result + gauge_weight*q.mean()
            return result

        # RHS: (1/dt) * div(u*) * cell volume.  The volume factor is not
        # cosmetic: the operator columns carry face areas (dy/dx, dx/dy), so
        # omitting V from the right-hand side scales phi by 1/V and the
        # velocity correction over-shoots by a factor 1/(dx dy) = 64 (n=8) --
        # the projection then *amplifies* divergence instead of removing it.
        div = ((u_star[:, 1:] - u_star[:, :-1]) / self.dx
               + (v_star[1:] - v_star[:-1]) / self.dy)
        # Sign: u_new = u* - dt (1/rho) grad(phi) must *remove* the
        # divergence, i.e. matvec(phi) = -V div(u*)/dt with the operator
        # matvec = sum_faces ce (phi - phi_neighbour).  Using +V div/dt
        # doubles the divergence instead (measured amplification 2.000).
        b = (-div * (self.dx * self.dy) / dt).masked_fill(~self.fluid, 0)

        # CG solve (Jacobi preconditioned)
        norm = torch.linalg.vector_norm(b).item()
        if norm == 0:
            self.cg_diagnostics = {"rhs_norm": 0., "iterations": 0, "residual": 0.,
                                   "converged": True, "residual_history": []}
            self._last_dp = None
            return torch.zeros_like(b)
        target = max(norm * self.tp.pressure_rtol, self.tp.projection_atol)
        if (self.tp.warm_start_pressure and self._last_dp is not None
                and self._last_dp.shape == b.shape):
            q = self._last_dp.clone()
            r = b - matvec_proj(q)
            initial_residual = torch.linalg.vector_norm(r).item()
            if initial_residual <= target:
                self.cg_diagnostics = {"rhs_norm": norm, "iterations": 0, "residual": initial_residual,
                                       "converged": True, "residual_history": []}
                return q
        else:
            q = torch.zeros_like(b)
            r = b.clone()
        precondition = None
        if self.tp.pressure_preconditioner == "amg":
            precondition = self._step_amg_preconditioner(diag, ce_e, cn_n, gauge_weight)
        z = r / diag if precondition is None else precondition(r)
        direction, rz = z.clone(), torch.sum(r * z)
        self.cg_diagnostics = {"rhs_norm": norm, "iterations": 0, "residual": norm,
                               "converged": False, "residual_history": []}
        for _ in range(max(500, nx * ny)):
            self.cg_diagnostics["iterations"] += 1
            ad = matvec_proj(direction)
            denominator = torch.sum(direction * ad)
            if denominator.item() <= 0 or not torch.isfinite(denominator):
                break
            step = rz / denominator
            q += step * direction
            r -= step * ad
            residual = torch.linalg.vector_norm(r).item()
            self.cg_diagnostics["residual"] = residual
            self.cg_diagnostics["residual_history"].append(residual / norm)
            if residual <= target:
                self.cg_diagnostics["converged"] = True
                self._last_dp = q
                return q
            z = r / diag if precondition is None else precondition(r)
            new_rz = torch.sum(r * z)
            direction = z + (new_rz / rz) * direction
            rz = new_rz
        self._last_dp = q
        return q

    @torch.no_grad()
    def projected_velocity_weights(self, weight_u, weight_v):
        """Apply the transpose of the current sealed MAC projection to face weights.

        For any tentative field f with zero wall-normal velocities, the dot
        product of these weights with f equals that of the supplied weights
        with the projected f. The density and gauge are those of this solver.
        Wall-normal output weights vanish because those velocities are fixed.
        """
        if not self.tp.sealed_pressure_gauge:
            raise ValueError("projected velocity weights require a sealed pressure gauge")
        if weight_u.shape != self.u.shape or weight_v.shape != self.v.shape:
            raise ValueError("weights must match the two staggered velocity shapes")
        if not torch.isfinite(weight_u).all() or not torch.isfinite(weight_v).all():
            raise ValueError("weights must be finite")
        ru, rv = self._projection_face_densities()
        u, v = torch.zeros_like(self.u), torch.zeros_like(self.v)
        u[:, 1:-1] = weight_u[:, 1:-1].to(u)/ru
        v[1:-1] = weight_v[1:-1].to(v)/rv
        scale = torch.maximum(u.abs().max(), v.abs().max())
        if scale == 0.:
            return u, v
        # M is the diagonal face-density matrix. The projection is
        # M-orthogonal, hence P^T w = M P M^-1 w on the free faces.
        u /= scale
        v /= scale
        aux = copy.copy(self)
        aux._last_dp = None
        dp = aux._projection_pressure(u, v, 1.)
        if not aux.cg_diagnostics["converged"]:
            raise RuntimeError("pressure projection of velocity weights did not converge")
        u, v = aux._velocity_correction(u, v, dp, 1.)
        u[:, 1:-1] *= ru*scale
        v[1:-1] *= rv*scale
        return u, v

    def _velocity_correction(self, u_star, v_star, dp, dt: float) -> tuple:
        """Return ``(u, v)`` after the projection correction with ``dp``.

        ``u = u* - dt (1/rho)_f grad(dp)``, with the *same* face density that the
        operator in :meth:`_projection_pressure` assembles.  Keeping the
        correction as a pure function of ``(u*, v*, dp)`` lets the operator and
        the correction be checked against each other independently (see
        ``tests/test_two_phase_projection_operator.py``); when they disagree the
        solve returns ``dp`` for a different operator and divergence is only
        partly removed.

        Index conventions (staggered MAC grid):
        ``u`` is ``(ny, nx+1)`` with interior faces ``u[:, 1:-1]`` sitting
        between cells ``i-1`` and ``i``; ``v`` is ``(ny+1, nx)`` with interior
        faces ``v[1:-1, :]`` between cells ``j-1`` and ``j``.  The top face
        ``v[-1, :]`` is corrected across the half-cell distance to the
        atmospheric pressure datum.
        """
        inv_rho_u, inv_rho_v = self._projection_inverse_density()

        u = u_star.clone()
        v = v_star.clone()
        u[:, 1:-1] = u_star[:, 1:-1] - dt * inv_rho_u * (dp[:, 1:] - dp[:, :-1]) / self.dx
        v[1:-1, :] = v_star[1:-1, :] - dt * inv_rho_v * (dp[1:, :] - dp[:-1, :]) / self.dy
        # Open top boundary: the atmospheric datum lives on the face, half a
        # cell above the top cell centre, so the top face velocity is corrected
        # with the half-cell gradient.  This is what closes the divergence of
        # the top cell and makes the projection an exact projection.
        if self.tp.top_atmosphere:
            inv_rho_top = 1.0 / self.rho_field[-1, :]
            v[-1, :] = v_star[-1, :] + dt * inv_rho_top * dp[-1, :] / (0.5 * self.dy)
        return u, v

    def _material_carrier_velocity(self, u, v):
        """MAC field used for total volume transfer in material momentum advection."""
        return u, v

    def _material_transport_densities(self):
        return self.tp.rho_gas, self.tp.rho_liquid

    def _plic_momentum_increment(self, u, v, dt, rho_u, rho_v):
        """Transport tangential and normal velocities on their MAC dual cells.

        Averaging adjacent primal mass fluxes gives a shared dual-face flux.
        Subtracting the local velocity from each donor value cancels outgoing
        terms and assigns any PLIC density correction the local velocity.
        All fluxes are integrated over the step per unit cell volume.
        """
        gx, gy = self.plic_flux_ledger["gas_flux_x"], self.plic_flux_ledger["gas_flux_y"]
        if self.tp.momentum_advection_scheme == "plic_material_fct":
            gas, liquid = self._material_transport_densities()
            from .material_momentum import phase_increment
            ledger = self.plic_flux_ledger
            forward = (None, None)
            if self.tp.directional_plic_momentum:
                forward = ((ledger["gas_positive_x"], ledger["gas_positive_y"]),
                           (ledger["liquid_positive_x"], ledger["liquid_positive_y"]))
            carrier_u, carrier_v = self._material_carrier_velocity(u, v)
            args = (ledger["old_gas_fraction"], 1.-self.alpha, (gx, gy),
                    (carrier_u*(dt/self.dx)-gx, carrier_v*(dt/self.dy)-gy), gas, liquid)
            options = dict(fraction_rms_floor=self.tp.material_fraction_rms_floor,
                           relative_momentum=self.tp.relative_material_momentum,
                           affine_background=self.tp.material_affine_background)
            reconstruct = phase_increment
            if self.tp.material_right_symmetry:
                from .material_momentum import symmetry_phase_increment
                reconstruct = symmetry_phase_increment
            else:
                options["forward"] = forward
            if self.tp.advect_material_slip:
                old_u_slip, old_v_slip = self._material_slip
                du, next_u_slip = reconstruct(u, 1, *args, **options, previous_slip=old_u_slip, return_slip=True)
                dv, next_v_slip = reconstruct(v, 0, *args, **options, previous_slip=old_v_slip, return_slip=True)
                self._material_slip = next_u_slip, next_v_slip
                return du, dv
            return reconstruct(u, 1, *args, **options), reconstruct(v, 0, *args, **options)
        liquid, gas = self.tp.rho_liquid, self.tp.rho_gas
        mx = liquid * (u * (dt/self.dx) - gx) + gas * gx
        my = liquid * (v * (dt/self.dy) - gy) + gas * gy

        # Resolve opposed donor transfers in the low-order update. The FCT
        # candidate acts on the net mass flux; equal counterflows retain their
        # physical exchange without an antidiffusive correction.
        forward = None
        if self.tp.directional_plic_momentum:
            ledger = self.plic_flux_ledger
            forward = (liquid*ledger["liquid_positive_x"] + gas*ledger["gas_positive_x"],
                       liquid*ledger["liquid_positive_y"] + gas*ledger["gas_positive_y"])
        if self.tp.momentum_advection_scheme in ("plic_unsplit_fct", "plic_bounded_fct"):
            throughflow = self.tp.momentum_advection_scheme == "plic_bounded_fct"
            return (dual_donor_increment(u, 1, mx, my, rho_u, multidimensional=True, throughflow=throughflow, forward=forward),
                    dual_donor_increment(v, 0, mx, my, rho_v, multidimensional=True, throughflow=throughflow, forward=forward))
        mid = mixture_density(self.plic_flux_ledger["first_sweep_alpha"], liquid, gas)
        return self._split_dual_increment(u, v, mx, my, mid, rho_u, rho_v, forward)

    def _split_dual_increment(self, u, v, mx, my, mid, rho_u, rho_v, forward=None):
        """Use the PLIC sweep order and intermediate face masses for the donors."""
        first = self.plic_flux_ledger["first_axis"]
        mid_u = 0.5*(mid[:, :-1] + mid[:, 1:])
        mid_v = 0.5*(mid[:-1] + mid[1:])
        # A dual face lies midway between two primal faces. The average of
        # their integrated mass fluxes is shared by both adjacent dual cells.
        def dual_fluxes(x, y):
            return ((.5*(y[:, :-1]+y[:, 1:]), .5*(x[:, :-1]+x[:, 1:])),
                    (.5*(y[:-1]+y[1:]), .5*(x[:-1]+x[1:])))

        dual_u, dual_v = dual_fluxes(mx, my)
        forward_u, forward_v = (None, None) if forward is None else dual_fluxes(*forward)
        peak_u = peak_v = None
        if self.tp.reconstruct_counterflow:
            cx = self.plic_flux_ledger["peak_courant_x"]
            cy = self.plic_flux_ledger["peak_courant_y"]
            peak_u = (cy[:, :-1].maximum(cy[:, 1:]), cx[:, :-1].maximum(cx[:, 1:]))
            peak_v = (cy[:-1].maximum(cy[1:]), cx[:-1].maximum(cx[1:]))

        depths_u = depths_v = None
        if self.tp.swept_mass_centroids:
            def dual_depth(direction):
                def mass_depth(axis):
                    depth = self.plic_flux_ledger[f"{direction}_depth_{axis}"]
                    return self.tp.rho_liquid*depth[...,0] + self.tp.rho_gas*depth[...,1]
                return dual_fluxes(mass_depth("x"), mass_depth("y"))

            positive_u, positive_v = dual_depth("positive")
            negative_u, negative_v = dual_depth("negative")
            depths_u = tuple(zip(positive_u, negative_u))
            depths_v = tuple(zip(positive_v, negative_v))

        def transport(field, component, fluxes, forward_fluxes, mass_mid, mass_final, peaks, depths):
            interior = (slice(None), slice(1, -1)) if component == 1 else (slice(1, -1), slice(None))

            def donor_influx(state, axis, mass):
                flux = fluxes[axis].transpose(0, axis)
                centre = state[interior].transpose(0, axis)
                if axis == component:
                    full = state.transpose(0, axis)
                    lower, upper = full[:-2], full[2:]
                else:
                    lower = torch.cat((centre[:1], centre[:-1]), dim=0)
                    upper = torch.cat((centre[1:], centre[-1:]), dim=0)
                from_left, from_right = lower-centre, upper-centre
                exchange_delta = None
                if forward_fluxes is None:
                    positive, negative = flux.clamp_min(0.), flux.clamp_max(0.)
                else:
                    positive = forward_fluxes[axis].transpose(0, axis)
                    negative = (flux-positive).clamp_max(0.)
                    if self.tp.momentum_advection_scheme == "plic_fct":
                        opposed = torch.minimum(positive, -negative)
                        exchange_delta = (opposed[:-1]*from_left + opposed[1:]*from_right).transpose(0, axis)/mass
                influx = (positive[:-1]*from_left - negative[1:]*from_right).transpose(0, axis)
                return influx, exchange_delta

            def correction(old, low, mass, axis, exchange):
                return _limit_dual_momentum_flux(
                    old, low, mass, fluxes[axis], axis, exchange,
                    forward_fluxes[axis] if peaks is not None else None,
                    peaks[axis] if peaks is not None else None,
                    depths[axis] if depths is not None else None,
                )

            influx, exchange = donor_influx(field, first, mass_mid)
            delta = influx / mass_mid
            if self.tp.momentum_advection_scheme == "plic_fct":
                old = field[interior]
                delta += correction(old, old+delta, mass_mid, first, exchange)
            interim = field.clone()
            interim[interior] = field[interior] + delta
            second = 1-first
            # Directional mass sources carry the step-start velocity in
            # both sweeps so their momentum cancels for solenoidal flow.
            source = mass_final - mass_mid + fluxes[second].diff(dim=second)
            # Reconstruct the actual rounded intermediate velocity change.
            delta = interim[interior] - field[interior]
            influx, exchange = donor_influx(interim, second, mass_final)
            increment = delta + (influx - source*delta)/mass_final
            if self.tp.momentum_advection_scheme == "plic_fct":
                increment += correction(interim[interior], field[interior]+increment, mass_final, second, exchange)
            return increment

        return (transport(u, 1, dual_u, forward_u, mid_u, rho_u, peak_u, depths_u),
                transport(v, 0, dual_v, forward_v, mid_v, rho_v, peak_v, depths_v))

    def _projection_step(self, dt: float) -> dict:
        """Chorin projection step for two-phase flow on staggered MAC grid.

        1. Predict velocity (diffusion + gravity + CSF - ∇p^n/ρ)
        2. Solve the pressure-correction Poisson: ∇·(1/ρ ∇φ) = (1/dt) ∇·u*
        3. Correct: u = u* - dt/ρ ∇φ, then p ← p + φ
        4. Advect VOF

        Velocity arrays are MAC staggered:
          u: shape (ny, nx+1)  — east face, column i sits between cell (i-1) and i
          v: shape (ny+1, nx)  — north face, row j sits between cell (j-1) and j
        """
        self._boundaries(projection=True)

        mass_transport = self.tp.uses_plic_momentum
        if mass_transport:
            # Advect the phase once with the step-start projected velocity.
            # Use its new face masses for the momentum update and projection.
            material = self.tp.momentum_advection_scheme == "plic_material_fct"
            old_gas = 1.-self.alpha if material else None
            self._advect_vof(dt)
            if material:
                self.plic_flux_ledger["old_gas_fraction"] = old_gas
        rho, mu = self.rho_field, self.mu_field
        u_old, v_old = self.u.clone(), self.v.clone()
        # The normal boundary faces are prescribed. Tangential faces lie half
        # a cell inside the wall, so the mixed-wall box evolves those as well.
        wall_faces = self.tp.hysing_walls or self.tp.atmospheric_tank_walls
        span = slice(None) if wall_faces else slice(1, -1)
        u = u_old[span, 1:-1]
        v = v_old[1:-1, span]
        if wall_faces:
            # Odd reflection enforces zero wall velocity. Even reflection gives
            # zero tangential derivative at the impermeable vertical sides.
            upper = u_old[-1:] if self.tp.atmospheric_tank_walls or self.tp.free_slip_lids else -u_old[-1:]
            lower = u_old[:1] if self.tp.free_slip_lids else -u_old[:1]
            u_rows = torch.cat((lower, u_old, upper), dim=0)
            v_cols = torch.cat((v_old[:, :1], v_old, v_old[:, -1:]), dim=1)
        else:
            u_rows, v_cols = u_old, v_old
        us, un = u_rows[:-2, 1:-1], u_rows[2:, 1:-1]
        vw, ve = v_cols[1:-1, :-2], v_cols[1:-1, 2:]
        uw, ue = u_old[span, :-2], u_old[span, 2:]
        vs, vn = v_old[:-2, span], v_old[2:, span]
        rho_u = 0.5 * (rho[span, :-1] + rho[span, 1:])
        rho_v = 0.5 * (rho[:-1, span] + rho[1:, span])
        if self.tp.implicit_viscous_stress and self.tp.viscous_theta == 1.:
            visc_u = visc_v = 0.
        elif self.tp.conservative_viscous_stress:
            visc_u, visc_v = self._hysing_stress_forces(u_old, v_old)
            if self.tp.implicit_viscous_stress:
                visc_u *= 1. - self.tp.viscous_theta
                visc_v *= 1. - self.tp.viscous_theta
        else:
            lap_u = (uw - 2*u + ue) / self.dx**2 + (us - 2*u + un) / self.dy**2
            lap_v = (vw - 2*v + ve) / self.dx**2 + (vs - 2*v + vn) / self.dy**2
            visc_u = 0.5 * (mu[span, :-1] + mu[span, 1:]) * lap_u
            visc_v = 0.5 * (mu[:-1, span] + mu[1:, span]) * lap_v
        grad_u = (self.p[span, 1:] - self.p[span, :-1]) / self.dx
        grad_v = (self.p[1:, span] - self.p[:-1, span]) / self.dy
        pressure_u, pressure_v = rho_u, rho_v
        if self.tp.pressure_link_width is not None:
            pressure_u = self._link_densities[0][span, :]
            pressure_v = self._link_densities[1][:, span]
            du_dt = visc_u / rho_u - grad_u / pressure_u
            dv_dt = visc_v / rho_v - grad_v / pressure_v
        else:
            du_dt = (visc_u - grad_u) / rho_u
            dv_dt = (visc_v - grad_v) / rho_v
        if self.tp.pressure_form == "reduced" and self.props is not None:
            dv_dt -= (pressure_v - self.props.rho_liquid) / pressure_v * self.tp.gravity
        else:
            dv_dt -= self.tp.gravity
        if self.tp.plic_gravity_potential and self.tp.gravity != 0.:
            bx, by = self._interface_gravity_correction()
            du_dt += bx[span, :] / pressure_u
            dv_dt += by[:, span] / pressure_v
        f_u, f_v = self._csf_face_forces()
        if f_u is not None:
            du_dt += f_u[span, :] / pressure_u
            dv_dt += f_v[:, span] / pressure_v
        if mass_transport:
            inc_u, inc_v = self._plic_momentum_increment(u_old, v_old, dt, rho_u, rho_v)
            u = u + inc_u
            v = v + inc_v
        elif self.tp.momentum_advection:
            order = 2 if self.tp.momentum_advection_scheme == "limited2" else 1
            if wall_faces:
                v_at_u = 0.25 * (v_old[:-1, :-1] + v_old[:-1, 1:] + v_old[1:, :-1] + v_old[1:, 1:])
                u_at_v = 0.25 * (u_old[:-1, :-1] + u_old[:-1, 1:] + u_old[1:, :-1] + u_old[1:, 1:])
                adv_u = (u * torch.where(u >= 0, u - uw, ue - u) / self.dx
                         + v_at_u * torch.where(v_at_u >= 0, u - us, un - u) / self.dy)
                adv_v = (u_at_v * torch.where(u_at_v >= 0, v - vw, ve - v) / self.dx
                         + v * torch.where(v >= 0, v - vs, vn - v) / self.dy)
                if order == 2:
                    adv_u[1:-1], adv_v[:, 1:-1] = self._advective_accel(order)
            else:
                adv_u, adv_v = self._advective_accel(order)
            du_dt -= adv_u
            dv_dt -= adv_v
        self.u[span, 1:-1] = u + dt * du_dt
        self.v[1:-1, span] = v + dt * dv_dt

        if self.tp.viscous_sdirk2:
            gamma = 1. - 1. / math.sqrt(2.)
            # The nonviscous acceleration is frozen over this predictor.
            stage_rhs_u = torch.lerp(u_old, self.u, gamma)
            stage_rhs_v = torch.lerp(v_old, self.v, gamma)
            stage_u, stage_v, first_iterations = self._implicit_stress_predictor(
                stage_rhs_u, stage_rhs_v, rho_u, rho_v, gamma*dt)
            weight = (1. - gamma) / gamma
            self.u, self.v, last_iterations = self._implicit_stress_predictor(
                self.u + weight*(stage_u-stage_rhs_u), self.v + weight*(stage_v-stage_rhs_v),
                rho_u, rho_v, gamma*dt)
            stress_iterations = first_iterations + last_iterations
        elif self.tp.implicit_viscous_stress:
            self.u, self.v, stress_iterations = self._implicit_stress_predictor(
                self.u, self.v, rho_u, rho_v, self.tp.viscous_theta*dt)
        self._boundaries(projection=True)

        # --- Step 2: Solve pressure-correction Poisson ---
        u_star = self.u.clone()
        v_star = self.v.clone()
        dp = self._projection_pressure(u_star, v_star, dt)
        if (mass_transport or self.tp.implicit_viscous_stress) and not self.cg_diagnostics["converged"]:
            raise RuntimeError("pressure projection did not converge during the momentum step")

        # --- Step 3: Velocity correction ---
        self.u, self.v = self._velocity_correction(u_star, v_star, dp, dt)
        self.p = self.p + dp
        self._boundaries(projection=True)

        # --- Step 4: VOF transport ---
        if dt > 0:
            if not mass_transport:
                self._advect_vof(dt)
            self.time += dt

        # Metrics
        div_max = torch.max(torch.abs(self._divergence())).item()
        vel_change = max(
            torch.max(torch.abs(self.u - u_old)).item(),
            torch.max(torch.abs(self.v - v_old)).item(),
        )
        v_drift = 0.0
        if self.tp.enabled and self.vof is not None:
            v_drift = self.vof.volume_drift(
                self.alpha, self.vof.total_volume(self.alpha))

        item = {
            "iteration": len(self.history) + 1,
            "time": self.time,
            "continuity": div_max,
            "velocity_change": vel_change,
            "volume_drift": v_drift,
        }
        if self.tp.implicit_viscous_stress:
            item["viscous_iterations"] = stress_iterations
        if not torch.isfinite(self.u).all() or not torch.isfinite(self.v).all():
            raise RuntimeError("non-finite iterate")
        self.history.append(item)
        return item

    def _mass_transport_step(self, dt):
        """Commit the phase-first step only after the momentum projection succeeds."""
        # The sealed projection replaces the pressure and material fields.
        # Its boundary/predictor updates write velocity and the ledger in place.
        previous = (self.u, self.v, self.alpha, self.p, self.rho_field, self.mu_field,
                    self.plic_flux_ledger, self.plic_diagnostics, self._plic_sweeps, self._link_densities,
                    self.cg_diagnostics, self._last_dp, self.time, self._current_dt,
                    getattr(self, "_material_slip", (None, None)))
        self.u, self.v = self.u.clone(), self.v.clone()
        self.plic_flux_ledger = {}
        self._current_dt = dt
        try:
            return self._projection_step(dt)
        except Exception:
            (self.u, self.v, self.alpha, self.p, self.rho_field, self.mu_field,
             self.plic_flux_ledger, self.plic_diagnostics, self._plic_sweeps, self._link_densities,
             self.cg_diagnostics, self._last_dp, self.time, self._current_dt, self._material_slip) = previous
            raise

    @torch.no_grad()
    def step(self, dt: float | None = None) -> dict:
        """Perform one step (single-phase or two-phase).

        For two-phase mode, uses a Chorin projection method with
        variable-density pressure Poisson equation.  For single-phase
        mode, uses the original SIMPLE iteration.
        """
        c = self.config
        dt_eff = dt if dt is not None else (c.time_step if c.time_step else 0.0)
        if self.tp.pressure_link_width is not None and dt_eff <= 0.:
            raise ValueError("PLIC pressure links require a positive projection time step")
        if self.tp.plic_gravity_potential and dt_eff <= 0.:
            raise ValueError("PLIC gravity potential requires a positive projection time step")
        if dt_eff > 0 and (self.tp.uses_plic_momentum or self.tp.implicit_viscous_stress):
            return self._mass_transport_step(dt_eff)
        self._current_dt = dt_eff if dt_eff > 0 else None

        if self.tp.enabled and dt_eff > 0:
            return self._projection_step(dt_eff)

        # --- Single-phase SIMPLE path (unchanged from baseline) ---
        self._boundaries()

        old_u = self.u.clone()
        old_v = self.v.clone()

        du = self._predict("u")
        dv = self._predict("v")
        correction = self._pressure_correction(du, dv)

        self.u[:, 1:-1] += du[:, 1:-1] * (correction[:, :-1] - correction[:, 1:])
        if self.tp.side_outlet:
            self.u[:, -1] += du[:, -1] * correction[:, -1]
        self.v[1:-1] += dv[1:-1] * (correction[:-1] - correction[1:])

        self.p += c.pressure_relaxation * correction
        self._boundaries()

        if self.tp.enabled and dt_eff > 0:
            self._advect_vof(dt_eff)
            self.time += dt_eff

        div_max = torch.max(torch.abs(self._divergence())).item()
        vel_change = max(
            torch.max(torch.abs(self.u - old_u)).item(),
            torch.max(torch.abs(self.v - old_v)).item(),
        )
        v_drift = 0.0
        if self.tp.enabled and self.vof is not None:
            v_drift = self.vof.volume_drift(
                self.alpha, self.vof.total_volume(self.alpha))

        item = {
            "iteration": len(self.history) + 1,
            "time": self.time,
            "continuity": div_max,
            "velocity_change": vel_change,
            "volume_drift": v_drift,
        }
        self.history.append(item)

        if not torch.isfinite(self.u).all() or not torch.isfinite(self.v).all():
            raise RuntimeError("non-finite iterate")
        return item

    def solve(self):
        """Run to convergence (steady) or max_iterations."""
        for _ in range(self.config.max_iterations):
            self.step()
            if self.converged:
                break
        return self

    @property
    def converged(self) -> bool:
        if not self.history:
            return False
        last = self.history[-1]
        return last["velocity_change"] < self.config.tolerance
