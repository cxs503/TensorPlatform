"""Published two-dimensional rising-bubble cases of Hysing et al. (2009)."""

from dataclasses import dataclass
import math
from numbers import Integral

import torch

from ..two_phase_solver import GridConfig, TwoPhaseConfig, TwoPhaseSolver
from ..two_phase_vof import TwoPhaseProperties
from .hysing_gate import HysingCase, bubble_metrics
from .wall_pressure import tank_pressure_load


@dataclass(frozen=True)
class HysingUnitScales:
    """SI value of one computational length, velocity and mass-density unit."""

    length_m: float
    velocity_m_s: float
    density_kg_m3: float

    def __post_init__(self):
        if not all(math.isfinite(x) and x > 0 for x in
                   (self.length_m, self.velocity_m_s, self.density_kg_m3)):
            raise ValueError("unit scales must be positive and finite")


def hysing_si_materials(case_number):
    """Return Table I phase properties in SI before any unit conversion."""
    if case_number not in (1, 2):
        raise ValueError("Hysing case must be 1 or 2")
    gas_density, gas_viscosity, sigma = (
        (100.0, 1.0, 24.5) if case_number == 1 else (1.0, 0.1, 1.96)
    )
    return TwoPhaseProperties(1000., gas_density, 10., gas_viscosity, sigma, True)


def make_hysing_solver(
    case_number,
    cpd,
    vof_scheme,
    *,
    bubble_units=False,
    unit_scales: HysingUnitScales | None = None,
    conservative_stress=False,
    harmonic_vertex=False,
    plic_vertex=False,
    plic_normal=False,
    planar_shear=False,
    curvature="divergence",
    mixed_cell_weighting=False,
    record_plic_fluxes=False,
    reconstruction="youngs",
    exact_disc=False,
    mass_momentum=False,
    solver_type=TwoPhaseSolver,
    pressure_preconditioner="jacobi",
    stress_reconstruction=None,
    half_face_velocities=False,
    linear_face_flux=False,
    directional_momentum=False,
    reconstruct_counterflow=False,
    swept_mass_centroids=False,
    right_angle_sidewalls=False,
    plic_gravity=False,
    flux_corrected_momentum=False,
    unsplit_momentum=False,
    bound_throughflow=False,
    material_momentum=False,
    implicit_viscous_stress=False,
    viscous_theta=1.0,
    viscous_sdirk2=False,
    pressure_rtol=1e-10,
    surface_tension=True,
    pressure_link_width=None,
    material_fraction_rms_floor=0.,
    symmetry_half_domain=False,
    plic_reflect_x_walls=False,
    complementary_split_flux=False, direct_phase_flux=False, isolated_disk_flux=False,
    material_right_symmetry=False,
    relative_material_momentum=False,
    material_affine_background=False,
    pressure_parallel_paths=False,
    pressure_face_flux_matvec=False,
    advect_material_slip=False,
    pressure_link_energy_bound=None,
    viscous_bound_iterations=0,
):
    """Initialize Hysing Case 1 or 2 at rest on a sealed rectangular MAC grid.

    `cpd` is the initial bubble diameter in cells. By default length, time,
    mass density, viscosity and surface tension use SI units. Set
    surface_tension=False for the gravity-only impulse control. With
    `bubble_units=True` use D, sqrt(gD), and liquid density as base scales.
    Alternatively supply unit_scales for an explicit set of SI base values.
    The reference PLIC runs enable mass_momentum, conservative_stress and
    harmonic_vertex. AMG is optional and requires the tensorfvm[amg] extra.
    symmetry_half_domain advances the left half of the tank with a free-slip
    plane through the initial disk centre and even capillary extension at the
    vertical walls. Reflect its fields before measuring
    whole-bubble observables. The symmetry plane excludes asymmetric modes.
    """
    if case_number not in (1, 2):
        raise ValueError("Hysing case must be 1 or 2")
    if isinstance(cpd, bool) or not isinstance(cpd, Integral) or cpd < 1:
        raise ValueError("cells per diameter must be a positive integer")
    if material_right_symmetry and not symmetry_half_domain:
        raise ValueError("right-plane material symmetry requires a half tank")
    if symmetry_half_domain and cpd < 2:
        raise ValueError("a half-domain run requires at least two cells per diameter")
    # Hysing et al. 2009, Table I, DOI 10.1002/fld.1934. The common scales
    # are bubble diameter, liquid density, and the gravity velocity sqrt(gD).
    diameter, gravity = 0.5, 0.98
    materials = hysing_si_materials(case_number)
    speed = math.sqrt(gravity * diameter)
    length, density, velocity = (
        (diameter, materials.rho_liquid, speed) if bubble_units else (1.0, 1.0, 1.0)
    )
    if unit_scales is not None:
        if bubble_units:
            raise ValueError("choose bubble_units or explicit unit_scales")
        length = unit_scales.length_m
        velocity = unit_scales.velocity_m_s
        density = unit_scales.density_kg_m3
    full_width = 1 / length
    mesh = GridConfig(nx=cpd if symmetry_half_domain else 2*cpd, ny=4*cpd,
                      length=full_width/2 if symmetry_half_domain else full_width, height=2/length)
    scheme = "plic_mass" if mass_momentum else "upwind"
    if flux_corrected_momentum:
        scheme = "plic_fct"
    if unsplit_momentum or bound_throughflow or material_momentum:
        if flux_corrected_momentum:
            raise ValueError("select one of split and unsplit flux-corrected momentum")
        scheme = "plic_bounded_fct" if bound_throughflow else "plic_unsplit_fct"
    if material_momentum:
        scheme = "plic_material_fct"
    config = TwoPhaseConfig(
        enabled=True,
        top_atmosphere=False,
        sealed_pressure_gauge=True,
        hysing_walls=True,
        conservative_viscous_stress=conservative_stress,
        viscous_bound_iterations=viscous_bound_iterations,
        implicit_viscous_stress=implicit_viscous_stress,
        viscous_theta=viscous_theta,
        viscous_sdirk2=viscous_sdirk2,
        harmonic_vertex_viscosity=harmonic_vertex or plic_vertex or planar_shear,
        plic_vertex_fraction=plic_vertex or planar_shear,
        planar_shear_viscosity=planar_shear,
        plic_normal_viscosity=plic_normal,
        csf_curvature=curvature,
        csf_mixed_cell_weighting=mixed_cell_weighting,
        momentum_advection_scheme=scheme,
        record_plic_fluxes=record_plic_fluxes,
        plic_reconstruction=reconstruction,
        plic_reflect_x_walls=plic_reflect_x_walls,
        plic_complementary_split_flux=complementary_split_flux, plic_direct_phase_flux=direct_phase_flux, plic_isolated_disk_flux=isolated_disk_flux,
        material_right_symmetry=material_right_symmetry,
        plic_half_face_velocities=half_face_velocities,
        plic_linear_face_flux=linear_face_flux,
        directional_plic_momentum=directional_momentum,
        reconstruct_counterflow=reconstruct_counterflow,
        swept_mass_centroids=swept_mass_centroids,
        csf_right_angle_sidewalls=right_angle_sidewalls or symmetry_half_domain,
        plic_gravity_potential=plic_gravity,
        pressure_link_width=pressure_link_width,
        pressure_parallel_paths=pressure_parallel_paths,
        pressure_face_flux_matvec=pressure_face_flux_matvec,
        pressure_link_energy_bound=pressure_link_energy_bound,
        relative_material_momentum=relative_material_momentum,
        material_affine_background=material_affine_background,
        advect_material_slip=advect_material_slip,
        material_fraction_rms_floor=material_fraction_rms_floor,
        pressure_preconditioner=pressure_preconditioner,
        pressure_rtol=pressure_rtol,
        # In two dimensions cell area times divergence divided by dt scales as U².
        projection_atol=TwoPhaseConfig.projection_atol / velocity**2,
        stress_reconstruction=stress_reconstruction,
        rho_liquid=materials.rho_liquid / density,
        rho_gas=materials.rho_gas / density,
        mu_liquid=materials.mu_liquid / (density * velocity * length),
        mu_gas=materials.mu_gas / (density * velocity * length),
        sigma=materials.sigma / (density * velocity**2 * length),
        gravity=gravity * length / velocity**2,
        surface_tension=surface_tension,
        momentum_advection=True,
        vof_scheme=vof_scheme,
    )
    solver = solver_type(mesh, config)
    solver.hysing_symmetry_half_domain = symmetry_half_domain
    solver.hysing_unit_scales = HysingUnitScales(length, velocity, density)
    geometry = HysingCase(
        domain_width=full_width,
        domain_height=mesh.height,
        diameter=diameter / length,
        start_y=0.5 / length,
    )
    solver.hysing_initial_diameter = geometry.diameter
    initial = geometry.initial_alpha(2*cpd, mesh.ny, solver.dx, solver.dy,
                                     subcell=None if exact_disc else 4)
    solver.set_alpha(initial[:, :mesh.nx].contiguous())
    return solver


def hysing_reference_quantities(solver):
    """Compute Table I similitude groups and physical scales from configured inputs.

    The reference pressure is liquid density times gD. The Eötvös number
    uses liquid density, following the Hysing benchmark convention. An
    undefined gravity time or zero-tension Eötvös number is returned as None.
    """
    units = solver.hysing_unit_scales
    diameter = solver.hysing_initial_diameter
    materials = solver.props
    speed = math.sqrt(solver.tp.gravity * diameter)
    pressure = materials.rho_liquid * speed**2
    return dict(
        diameter_m=diameter * units.length_m,
        gravity_velocity_m_s=speed * units.velocity_m_s,
        gravity_time_s=(diameter / speed) * (units.length_m / units.velocity_m_s) if speed else None,
        liquid_inertial_pressure_Pa=pressure * (units.density_kg_m3 * units.velocity_m_s**2),
        reynolds=materials.rho_liquid * speed * diameter / materials.mu_liquid,
        eotvos=pressure * diameter / materials.sigma if materials.sigma else None,
        liquid_to_gas_density=materials.rho_liquid / materials.rho_gas,
        liquid_to_gas_viscosity=materials.mu_liquid / materials.mu_gas,
        computational_time_unit_s=units.length_m / units.velocity_m_s,
        computational_pressure_unit_Pa=units.density_kg_m3 * units.velocity_m_s**2,
    )


def hysing_rise_groups(solver, rise_speed_m_s):
    """Dimensionless rise-speed magnitudes using liquid properties and initial diameter.

    The input is signed SI gas-phase velocity. A disabled force or zero
    denominator leaves its corresponding normalization undefined.
    """
    if not math.isfinite(rise_speed_m_s):
        raise ValueError("rise speed must be finite")
    speed = abs(rise_speed_m_s) / solver.hysing_unit_scales.velocity_m_s
    diameter = solver.hysing_initial_diameter
    props = solver.props
    gravity_speed = math.sqrt(solver.tp.gravity * diameter)
    sigma = props.sigma if props.surface_tension else 0.
    return dict(rise_speed_m_s=rise_speed_m_s,
                reynolds=props.rho_liquid * speed * diameter / props.mu_liquid if props.mu_liquid else None,
                weber=props.rho_liquid * speed**2 * diameter / sigma if sigma else None,
                capillary=props.mu_liquid * speed / sigma if sigma else None,
                froude=speed / gravity_speed if gravity_speed else None)


def hysing_pressure_scales(solver):
    """Return driving pressure scales in Pa from the active geometry and forces.

    The Young–Laplace jump uses the curvature of a two-dimensional circle.
    The full-height head assumes liquid throughout the tank. The buoyancy
    scale uses the density difference across one initial bubble diameter.
    """
    units = solver.hysing_unit_scales
    pressure_unit = units.density_kg_m3 * units.velocity_m_s**2
    diameter = solver.hysing_initial_diameter
    gravity = solver.tp.gravity
    props = solver.props
    height = solver.alpha.shape[0] * solver.dy
    return dict(liquid_inertial_pressure_Pa=props.rho_liquid * gravity * diameter * pressure_unit,
                full_liquid_head_Pa=props.rho_liquid * gravity * height * pressure_unit,
                diameter_buoyancy_pressure_Pa=(props.rho_liquid-props.rho_gas) * gravity * diameter * pressure_unit,
                initial_laplace_jump_Pa=(2. * props.sigma / diameter * pressure_unit if props.surface_tension else 0.))


def _reflect_even(field):
    return torch.cat((field, field.flip((1,))), dim=1)


def reflect_hysing_half_fields(alpha, u, v):
    """Reflect a left half-tank onto the full staggered grid about its right wall."""
    ny, nx = alpha.shape
    if u.shape != (ny, nx+1) or v.shape != (ny+1, nx):
        raise ValueError("expected left-domain cell fractions and staggered MAC face velocities")
    if torch.any(u[:, -1] != 0.):
        raise ValueError("normal velocity must vanish on the symmetry plane")
    return (_reflect_even(alpha),
            torch.cat((u, -u[:, :-1].flip((1,))), dim=1),
            _reflect_even(v))


def observations(alpha, v, dx, dy, *, symmetry_half_domain=False):
    if symmetry_half_domain:
        alpha, v = _reflect_even(alpha), _reflect_even(v)
    result = {}
    for method in (None, "youngs", "elvira"):
        values = bubble_metrics(
            alpha,
            dx,
            dy,
            vertical_face_velocity=v,
            subcell_reconstruction=method,
            compute_circularity=False,
        )
        result[method or "cell_centre"] = dict(
            centroid_y_m=values["yc"],
            centroid_x_m=values["xc"],
            rise_velocity_m_s=values["rise_velocity"],
        )
    return result


def compare_hysing_trajectory(solver, curves, end, from_time=0.0, dt_factor=1.0, *, wall_pressure_loads=False):
    """Compare a Hysing solver in its configured units with SI trajectory samples.

    `curves[group][observable]` holds (time, value) pairs. Interpolate
    centroid coordinates and rise speed between enclosing accepted solver
    steps. Each output row retains the reference, bracket and signed errors
    of cell-centre, Youngs and ELVIRA observations. The solver advances in
    place and can stop after the last requested sample, before `end`.
    With wall_pressure_loads, also integrate gauge-invariant full-tank wall
    loads per unit depth at each sample time using the same pressure brackets.
    """
    if not 0.0 <= from_time <= end <= 3.0:
        raise ValueError("the Hysing observation interval must lie in [0, 3] seconds")
    if not 0.0 < dt_factor <= 1.0:
        raise ValueError("dt_factor must lie in (0, 1]")
    scales = getattr(solver, "hysing_unit_scales", HysingUnitScales(1., 1., 1.))
    clock = scales.length_m / scales.velocity_m_s
    final_clock = 3.0 / clock

    def physical_time():
        return 3.0 if solver.time == final_clock else solver.time * clock

    start = max(from_time, physical_time())
    events = {}
    for group, quantities in curves.items():
        for name, points in quantities.items():
            for t, value in points:
                if start <= t <= end:
                    events.setdefault(t, []).append((group, name, value))
    if not events:
        return []
    half = getattr(solver, "hysing_symmetry_half_domain", False)
    def observe_si(alpha, v):
        return observations(alpha, v * scales.velocity_m_s, solver.dx * scales.length_m,
                            solver.dy * scales.length_m, symmetry_half_domain=half)

    times = sorted(events)
    index = 0
    rows = []
    while index < len(times):
        previous = physical_time()
        current = previous
        if times[index] == previous:
            before = after = observe_si(solver.alpha, solver.v)
            if wall_pressure_loads:
                left_pressure = solver.p
        else:
            # Explicit predictors may write into the current fields in place.
            # Preserve the accepted left endpoint for off-step observations.
            alpha, v = solver.alpha.clone(), solver.v.clone()
            if wall_pressure_loads:
                left_pressure = solver.p.clone()
            solver.step(min(final_clock - solver.time, dt_factor * solver.stable_time_step()))
            current = physical_time()
            if times[index] > current:
                continue
            before = observe_si(alpha, v)
            after = observe_si(solver.alpha, solver.v)
        while index < len(times) and times[index] <= current:
            t = times[index]
            weight = 0.0 if t == previous else (t - previous) / (current - previous)
            if wall_pressure_loads:
                pressure = left_pressure.lerp(solver.p, weight)
                if half:
                    pressure = _reflect_even(pressure)
                load = tank_pressure_load(pressure * (scales.density_kg_m3 * scales.velocity_m_s**2),
                                          solver.dx * scales.length_m, solver.dy * scales.length_m)
            for group, name, expected in events[t]:
                errors = {
                    m: (1.0 - weight) * before[m][name]
                    + weight * after[m][name]
                    - expected
                    for m in before
                }
                rows.append(
                    dict(
                        group=group,
                        observable=name,
                        time_s=t,
                        reference=expected,
                        bracket_s=[previous, current],
                        signed_errors=errors,
                        **({"wall_pressure_load": load.copy()} if wall_pressure_loads else {}),
                    )
                )
            index += 1
    return rows
