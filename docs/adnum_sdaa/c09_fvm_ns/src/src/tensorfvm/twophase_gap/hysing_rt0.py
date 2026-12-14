"""Coupled RT0 Stokes pressure and capillary projection for sealed Hysing benchmark cases."""
from copy import copy
from functools import partial
from numbers import Integral
import math

import torch

from tensorfvm.rt0_interface import vertex_jump
from tensorfvm.rt0_pressure import project_rt0_velocity
from tensorfvm.plic_pressure import project_plic_velocity
from tensorfvm.twophase_gap.hysing_standard import HysingUnitScales, hysing_pressure_scales, hysing_reference_quantities, hysing_rise_groups, hysing_si_materials, make_hysing_solver
from tensorfvm.two_phase_solver import TwoPhaseSolver
from tensorfvm.two_phase_vof import TwoPhaseProperties


class MovingPressureTrial(TwoPhaseSolver):
    """Sealed explicit benchmark, using the original momentum and capillary forces."""

    def __init__(self, *args, normalize_density=False, projection=project_plic_velocity, **kwargs):
        super().__init__(*args, **kwargs)
        self.normalize_density = normalize_density
        self.projection = projection

    def _projection_step(self, dt):
        # A total-pressure projection needs a pressure-free predictor.
        # The parent step then adds the returned total pressure to zero.
        previous = self.p
        self.p = torch.zeros_like(previous)
        try:
            return super()._projection_step(dt)
        except Exception:
            self.p = previous
            raise
        finally:
            self._trial_velocity = None

    def _projection_pressure(self, u_star, v_star, dt):
        scale = self.props.rho_liquid if self.normalize_density else 1.
        result = self.projection(
            u_star.numpy(), v_star.numpy(), dt, self.dx, self.alpha,
            (self.props.rho_gas / scale, self.props.rho_liquid / scale), order=2,
        )
        u, v = torch.from_numpy(result.u), torch.from_numpy(result.v)
        divergence = (u.diff(dim=1) / self.dx + v.diff(dim=0) / self.dy).abs().max().item()
        if not divergence < 1e-6:
            raise ArithmeticError(f"projected divergence {divergence} at step start {self.time}")
        self.cg_diagnostics = dict(converged=True, iterations=1, residual=divergence)
        self._trial_velocity = (u, v)
        return torch.from_numpy(result.pressure) * scale

    def _velocity_correction(self, u_star, v_star, dp, dt):
        return self._trial_velocity


class RT0PressureTrial(MovingPressureTrial):
    retain_subfaces = False

    def __init__(self, *args, refinement=1, planar_viscous_stress=False, parent_viscosity=False, pressure_aligned_stress=False, match_transport_normal=False, symmetric_ordering=False, **kwargs):
        self.symmetric_ordering = symmetric_ordering
        self.match_transport_normal = match_transport_normal
        self.pressure_aligned_stress = pressure_aligned_stress
        self.parent_viscosity = parent_viscosity
        self.planar_viscous_stress = planar_viscous_stress
        self.refinement = refinement
        self._rt0_jump = None
        self._rt0_face_force = None
        self._rt0_viscosities = None
        super().__init__(*args, projection=self._project_rt0, **kwargs)

    def _project_rt0(self, u, v, dt, spacing, fraction, densities, *, order, **projection_options):
        # Replace the explicit uniform interior gravity kick with the
        # integrated load on the RT0 face basis, including support at walls.
        tentative = v.copy()
        tentative[1:-1] += dt * self.tp.gravity
        if self._rt0_jump is not None:
            projection_options["interface_pressure_jump"] = self._rt0_jump
        return project_rt0_velocity(u, tentative, dt, spacing, fraction, densities,
                                    body_acceleration=(0., -self.tp.gravity), refinement=self.refinement,
                                    face_force_density=self._rt0_face_force, dynamic_viscosities=self._rt0_viscosities,
                                    planar_viscous_stress=self.planar_viscous_stress, pressure_aligned_stress=self.pressure_aligned_stress, parent_viscosity=self.parent_viscosity, retain_subfaces=self.retain_subfaces,
                                    symmetric_ordering=self.symmetric_ordering,
                                    pressure_reconstruction=self.tp.plic_reconstruction if self.match_transport_normal else "elvira",
                                    **projection_options)


class CapillaryWorkTrial(RT0PressureTrial):
    """Apply the native continuum surface force as work on the RT0 test faces."""

    def _csf_face_forces(self):
        fu, fv = super()._csf_face_forces()
        self._rt0_face_force = None if fu is None else (fu.numpy(), fv.numpy())
        return None, None


def _floor_physical_step(seconds, bits):
    """Largest binary step no greater than seconds with at most bits significant bits."""
    mantissa, exponent = math.frexp(seconds)
    return math.ldexp(math.floor(math.ldexp(mantissa, bits)), exponent - bits)


class CanonicalCapillaryWorkTrial(CapillaryWorkTrial):
    """Assemble the explicit benchmark in a fixed density unit of 1 kg/m³."""

    def __init__(self, *args, materials_si, scales, si_step_estimator=False, step_significand_bits=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._density_unit = scales.density_kg_m3
        self._scales = scales
        self._materials_si = copy(materials_si)
        self._si_step_estimator = si_step_estimator
        if step_significand_bits is not None and (
                type(step_significand_bits) is not int or not 1 <= step_significand_bits <= 53):
            raise ValueError("step significand must have 1 to 53 bits")
        self._step_significand_bits = step_significand_bits
        self._input_materials = copy(self.props)
        self._canonical_materials = TwoPhaseProperties(
            materials_si.rho_liquid, materials_si.rho_gas,
            materials_si.mu_liquid / (scales.length_m * scales.velocity_m_s),
            materials_si.mu_gas / (scales.length_m * scales.velocity_m_s),
            materials_si.sigma / (scales.length_m * scales.velocity_m_s**2),
            materials_si.surface_tension,
        )

    def _assembly_materials(self, *, physical=False):
        # Take the original coefficients from Table I without a round trip
        # through the caller's density unit. Honour edits to public properties.
        result = copy(self._materials_si if physical else self._canonical_materials)
        units = self._scales
        for key in ("rho_gas", "rho_liquid", "mu_gas", "mu_liquid", "sigma"):
            value = getattr(self.props, key)
            if value != getattr(self._input_materials, key):
                scale = self._density_unit
                if physical and key in ("mu_gas", "mu_liquid"):
                    scale *= units.length_m * units.velocity_m_s
                elif physical and key == "sigma":
                    scale *= units.length_m * units.velocity_m_s**2
                setattr(result, key, value * scale)
        result.surface_tension = self.props.surface_tension
        return result

    def _material_transport_densities(self):
        return self.props.rho_gas, self.props.rho_liquid

    def stable_time_step(self, cfl=0.4, capillary_safety=0.5, viscous_safety=0.25):
        clock = copy(self)
        clock.props = self._assembly_materials(physical=self._si_step_estimator)
        time_unit = 1.
        if self._si_step_estimator:
            units = self._scales
            time_unit = units.length_m / units.velocity_m_s
            clock.dx = self.dx * units.length_m
            clock.dy = self.dy * units.length_m
            clock.u = self.u * units.velocity_m_s
            clock.v = self.v * units.velocity_m_s
            clock.tp = copy(self.tp)
            clock.tp.gravity = self.tp.gravity * units.velocity_m_s**2 / units.length_m
        clock._update_properties()
        dt = TwoPhaseSolver.stable_time_step(clock, cfl, capillary_safety, viscous_safety)
        local_dt = dt / time_unit
        if self._step_significand_bits is None:
            return local_dt
        seconds_per_unit = self._scales.length_m / self._scales.velocity_m_s
        physical_dt = dt if self._si_step_estimator else dt * seconds_per_unit
        rounded = _floor_physical_step(physical_dt, self._step_significand_bits)
        return min(local_dt, rounded / seconds_per_unit)

    def _projection_step(self, dt):
        public = self.props
        self.props = self._assembly_materials()
        try:
            # Material transport updates density and viscosity from the newly
            # advected fraction before explicit stress and total-pressure work.
            result = super()._projection_step(dt)
            self.p = self.p / self._density_unit
            return result
        finally:
            self.props = public
            self._update_properties()


class ImplicitStressWorkTrial(CapillaryWorkTrial):
    """Advance viscous stress in the RT0 projection using the original step controller."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._rt0_viscosities = (self.props.mu_gas, self.props.mu_liquid)

    def _hysing_stress_forces(self, u, v, viscosities=None):
        # This trial uses the same step limits as the explicit control; the
        # actual stress enters once through the coupled velocity operator.
        return 0., 0.


class SpecificStressWorkTrial(ImplicitStressWorkTrial):
    """Assemble viscous and capillary loads per liquid density before face operations."""

    def __init__(self, *args, interface_traction=False, fourth_order_jump=False, smooth_jump=False, graph_vertices=False, cubic_graph_vertices=False, **kwargs):
        self.smooth_jump = smooth_jump
        self.graph_vertices = graph_vertices
        self.cubic_graph_vertices = cubic_graph_vertices
        self.fourth_order_jump = fourth_order_jump
        self.interface_traction = interface_traction
        super().__init__(*args, normalize_density=True, **kwargs)
        scale = self.props.rho_liquid
        self._rt0_viscosities = (self.props.mu_gas / scale, self.props.mu_liquid / scale)

    def _specific_surface_tension(self):
        return self.props.sigma / self.props.rho_liquid

    def _csf_face_forces(self):
        self._rt0_jump = None
        self._rt0_face_force = None
        if not self.props.surface_tension or not self.props.sigma:
            return None, None
        if self.interface_traction:
            self._rt0_jump = vertex_jump(self.alpha, self.dx, self._specific_surface_tension(),
                                         fourth_order=self.fourth_order_jump, smooth_curvature=self.smooth_jump,
                                         graph_vertices=self.graph_vertices, cubic_graph_vertices=self.cubic_graph_vertices)
        else:
            fu, fv = self._balanced_csf_face_forces(self._specific_surface_tension())
            self._rt0_face_force = (fu.numpy(), fv.numpy())
        return None, None


class SpecificClockTrial(SpecificStressWorkTrial):
    """Evaluate the same step limits with material coefficients per liquid density."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        p = self.props
        scale = p.rho_liquid
        self.clock_properties = TwoPhaseProperties(
            1., p.rho_gas / scale, p.mu_liquid / scale, p.mu_gas / scale,
            p.sigma / scale, p.surface_tension,
        )

    def stable_time_step(self, cfl=0.4, capillary_safety=0.5, viscous_safety=0.25):
        # The estimator only reads the current velocity, interface and materials.
        # Keep physical-unit fields intact for stress, momentum and diagnostics.
        clock = copy(self)
        clock.props = self.clock_properties
        clock.rho_field = clock.props.density(self.alpha)
        clock.mu_field = clock.props.viscosity(self.alpha)
        return TwoPhaseSolver.stable_time_step(clock, cfl, capillary_safety, viscous_safety)


class CanonicalMaterialTrial(SpecificClockTrial):
    """Use the published material ratios before converting output density units."""

    def __init__(self, *args, materials_si, scales, **kwargs):
        super().__init__(*args, **kwargs)
        rho = materials_si.rho_liquid
        visc_scale = scales.velocity_m_s * scales.length_m
        tension_scale = scales.velocity_m_s**2 * scales.length_m
        self.clock_properties = TwoPhaseProperties(
            1., materials_si.rho_gas / rho,
            (materials_si.mu_liquid / rho) / visc_scale,
            (materials_si.mu_gas / rho) / visc_scale,
            (materials_si.sigma / rho) / tension_scale, materials_si.surface_tension,
        )
        self._rt0_viscosities = self.clock_properties.mu_gas, self.clock_properties.mu_liquid

    def _material_transport_densities(self):
        return self.clock_properties.rho_gas, self.clock_properties.rho_liquid

    def _specific_surface_tension(self):
        return self.clock_properties.sigma

    def _project_rt0(self, u, v, dt, spacing, fraction, densities, *, order):
        return super()._project_rt0(u, v, dt, spacing, fraction,
                                    self._material_transport_densities(), order=order)


# Names used by the archived full-tank comparisons and the installed CLI.
SPECIFIC_CLOCK_MODELS = ("rt0_specific_clock", "rt0_matched_specific_clock", "rt0_matched_specific_jump")
RT0_PRESSURE_TRIALS = {
    "rt0_subcells2": partial(RT0PressureTrial, refinement=2),
    "rt0_capillary": CapillaryWorkTrial,
    "rt0_matched_capillary": partial(CapillaryWorkTrial, match_transport_normal=True),
}


def with_jump_curvature(factory, formulation, fourth_order_jump, smooth_jump=False, graph_vertices=False, cubic_graph_vertices=False):
    if not (fourth_order_jump or smooth_jump or graph_vertices or cubic_graph_vertices):
        return factory
    if formulation != "rt0_matched_specific_jump":
        raise ValueError("jump curvature requires rt0_matched_specific_jump")
    return partial(factory, fourth_order_jump=fourth_order_jump, smooth_jump=smooth_jump, graph_vertices=graph_vertices, cubic_graph_vertices=cubic_graph_vertices)


def with_pressure_refinement(factory, formulation, refinement):
    """Apply an explicit RT0 pressure resolution without changing the transport grid."""
    if refinement is None:
        return factory
    if isinstance(refinement, bool) or not isinstance(refinement, Integral) or refinement < 1:
        raise ValueError("pressure refinement must be a positive integer")
    if "subcells2" in formulation and refinement != 2:
        raise ValueError("a subcells2 formulation requires pressure refinement 2")
    return partial(factory, refinement=refinement)


def make_hysing_rt0_solver(case_number, cells_per_diameter, *, unit_scales=None, symmetric_ordering=False, planar_viscous_stress=False,
                           canonical_material_units=False, viscous_bound_iterations=0, si_step_estimator=False, step_significand_bits=None, formulation="rt0_specific_clock", transport_reconstruction="youngs", complementary_split_flux=False, direct_phase_flux=False, isolated_disk_flux=False,
                           pressure_refinement=None, fourth_order_jump=False, smooth_jump=False, parent_viscosity=False, pressure_aligned_stress=False, graph_vertices=False, cubic_graph_vertices=False, face_curvature="height_parabola"):
    """Construct the verified CPU Hysing configuration in SI or supplied computational units.

    pressure_refinement sets the number of RT0 pressure subcells per transport
    cell on each axis. Omit it to use the formulation default.
    The initial gas disc is integrated geometrically. By default material momentum is
    transported in the relative frame, with liquid-density-normalized RT0
    stresses, capillary work and step estimates. Use hysing_unit_scales to
    convert the resulting computational fields to physical quantities. Set
    canonical_material_units to form specific coefficients directly from SI.
    With rt0_capillary this option instead assembles explicit stress, material
    transport and surface work in a fixed density unit before restoring pressure.
    rt0_subcells2 uses a 2-by-2 refined pressure grid and a capillary velocity
    increment. rt0_capillary and rt0_matched_capillary apply capillary face work
    with ELVIRA and transport-matched pressure normals respectively. These
    three formulations use the original material momentum and explicit stress.
    transport_reconstruction selects Youngs, ELVIRA, LVIRA or the absolute-residual ELVIRA normal.
    The matched formulations use the selected transport normal in pressure geometry.
    rt0_matched_specific_clock combines this geometry with relative material
    momentum, implicit viscous work and liquid-specific timestep coefficients.
    rt0_matched_specific_jump integrates the reconstructed liquid-specific capillary
    pressure jump against the PLIC interface on that same pressure grid.
    face_curvature selects the continuum-surface-force curvature used for face work or a velocity kick.
    Set fourth_order_jump to differentiate five cell-average heights on
    consistent graphs while retaining the existing fallback elsewhere.
    """
    if formulation == "rt0_matched_specific_jump" and face_curvature != "height_parabola":
        raise ValueError("face curvature requires a continuum-surface-force formulation")
    if si_step_estimator and (formulation != "rt0_capillary" or not canonical_material_units):
        raise ValueError("SI step estimation requires rt0_capillary with canonical material units")
    if step_significand_bits is not None:
        if formulation != "rt0_capillary" or not canonical_material_units:
            raise ValueError("physical step rounding requires canonical capillary material units")
    relative = formulation in SPECIFIC_CLOCK_MODELS
    if not relative and formulation not in RT0_PRESSURE_TRIALS:
        raise ValueError(f"unknown Hysing RT0 formulation {formulation!r}")
    if pressure_aligned_stress:
        planar_viscous_stress = True
    if not relative and (planar_viscous_stress or (canonical_material_units and formulation != "rt0_capillary")):
        raise ValueError("these options require rt0_specific_clock or a matched specific formulation; rt0_capillary also supports canonical material units")
    if parent_viscosity and (not relative or planar_viscous_stress):
        raise ValueError("parent viscosity requires the mixture viscous stress")
    factory = SpecificClockTrial if relative else RT0_PRESSURE_TRIALS[formulation]
    if canonical_material_units:
        canonical = CanonicalMaterialTrial if relative else CanonicalCapillaryWorkTrial
        if si_step_estimator or step_significand_bits is not None:
            canonical = partial(canonical, si_step_estimator=si_step_estimator,
                                step_significand_bits=step_significand_bits)
        factory = partial(canonical, materials_si=hysing_si_materials(case_number),
                          scales=unit_scales or HysingUnitScales(1., 1., 1.))
    if formulation in ("rt0_matched_specific_clock", "rt0_matched_specific_jump"):
        factory = partial(factory, match_transport_normal=True, interface_traction=formulation == "rt0_matched_specific_jump")
    factory = with_jump_curvature(factory, formulation, fourth_order_jump, smooth_jump, graph_vertices, cubic_graph_vertices)
    factory = with_pressure_refinement(factory, formulation, pressure_refinement)
    return make_hysing_solver(
        case_number, cells_per_diameter, "plic", solver_type=partial(factory, symmetric_ordering=symmetric_ordering, planar_viscous_stress=planar_viscous_stress, parent_viscosity=parent_viscosity,
                                                                           pressure_aligned_stress=pressure_aligned_stress),
        exact_disc=True, material_momentum=True, relative_material_momentum=relative,
        conservative_stress=True, harmonic_vertex=True, curvature=face_curvature,
        viscous_bound_iterations=viscous_bound_iterations,
        unit_scales=unit_scales, reconstruction=transport_reconstruction, complementary_split_flux=complementary_split_flux, direct_phase_flux=direct_phase_flux, isolated_disk_flux=isolated_disk_flux,
    )


def main(argv=None):
    """Sample the coupled solver against independently supplied SI trajectories."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from .hysing_standard import compare_hysing_trajectory

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("reference", type=Path, help="Hysing SI trajectory reference JSON")
    parser.add_argument("--case", type=int, choices=(1, 2), required=True)
    parser.add_argument("--cpd", type=int, required=True, help="cells per initial bubble diameter")
    parser.add_argument("--end", type=float, default=3., help="last requested physical sample time (s)")
    parser.add_argument("--rise-speed-groups", action="store_true",
                        help="report Re, We, Ca and Fr for each reference and measured SI rise velocity")
    parser.add_argument("--wall-pressure-loads", action="store_true",
                        help="report fluid-on-wall net force and centre moment per unit depth at each physical sample")
    parser.add_argument("--pressure-scales", action="store_true",
                        help="report the 2-D Laplace jump, liquid heads and buoyancy scale in Pa")
    parser.add_argument("--reference-quantities", action="store_true",
                        help="report physical reference scales and Hysing similitude groups")
    parser.add_argument("--length-unit", type=float, default=1.)
    parser.add_argument("--velocity-unit", type=float, default=1.)
    parser.add_argument("--isolated-disk-flux", action="store_true", help="sweep a centred disk in isolated mixed cells")
    parser.add_argument("--direct-phase-flux", action="store_true", help="integrate each phase directly for uniform face velocities")
    parser.add_argument("--complementary-split-flux", action="store_true", help="difference gas fluxes in liquid-dominant cells")
    parser.add_argument("--transport-reconstruction", choices=("youngs", "elvira", "lvira", "elvira_l1", "lvira_l1"), default="youngs",
                        help="method used to reconstruct transported phase fractions")
    parser.add_argument("--formulation", choices=(*SPECIFIC_CLOCK_MODELS, *RT0_PRESSURE_TRIALS),
                        default="rt0_specific_clock", help="select a verified trajectory formulation")
    parser.add_argument("--pressure-aligned-stress", action="store_true", help="integrate viscous traction using the pressure interface normals")
    parser.add_argument("--parent-viscosity", action="store_true", help="use parent mixture fractions for subcell viscous stress")
    parser.add_argument("--cubic-graph-vertices", action="store_true", help="interpolate vertex curvature along four consistently oriented graph columns")
    parser.add_argument("--symmetric-ordering", action="store_true", help="order the pressure matrix with SuperLU minimum degree on A+Aᵀ")
    parser.add_argument("--face-curvature", choices=("height_parabola", "height_circular", "height_circular_extended", "height_circular_fitted_extension", "height_circular_resolved_extension", "height_circular_length_extension", "height_circular_angular_extension", "height_circular_local_length_extension", "height_circular_length_weighted_frame_extension", "height_circular_facet_midpoint_extension", "height_circular_integrated_segment_extension", "height_circular_projected_average_extension", "height_circular_limited_extension", "height_circular_tangent_force_extension", "height_circular_arc_average_extension", "height_circular_weighted_frame_extension", "height_circular_opposite_extension"),
                        default="height_parabola", help="curvature reconstruction for continuum surface forces")
    parser.add_argument("--graph-vertices", action="store_true", help="average all four incident height curvatures where supported")
    parser.add_argument("--smooth-jump", action="store_true", help="exchange curvature conservatively between neighbouring cut cells")
    parser.add_argument("--fourth-order-jump", action="store_true", help="use five-column height curvature where a consistent interface graph exists")
    parser.add_argument("--pressure-refinement", type=int, help="RT0 pressure subcells per axis within a transport cell")
    parser.add_argument("--planar-viscous-stress", action="store_true", help="reconstruct planar traction viscosities")
    parser.add_argument("--canonical-material-units", action="store_true",
                        help="form specific coefficients directly from the published SI materials")
    parser.add_argument("--step-significand-bits", type=int, help="round stable steps down in physical seconds")
    parser.add_argument("--si-step-estimator", action="store_true",
                        help="evaluate the canonical explicit capillary step estimate in SI")
    parser.add_argument("--viscous-bound-iterations", type=int, default=0,
                        help="positive diagonal rescalings of the explicit viscous step bound")
    parser.add_argument("--density-unit", type=float, default=1.)
    args = parser.parse_args(argv)
    if args.cpd < 4 or not 0. <= args.end <= 3.:
        parser.error("use at least four cells per diameter and an end time in [0, 3] s")
    if args.formulation not in SPECIFIC_CLOCK_MODELS and (args.planar_viscous_stress or (args.canonical_material_units and args.formulation != "rt0_capillary")):
        parser.error("these options require a specific-clock formulation; rt0_capillary also supports --canonical-material-units")
    if args.si_step_estimator and (args.formulation != "rt0_capillary" or not args.canonical_material_units):
        parser.error("--si-step-estimator requires --formulation rt0_capillary and --canonical-material-units")
    scales = HysingUnitScales(args.length_unit, args.velocity_unit, args.density_unit)
    raw = args.reference.read_bytes()
    reference = json.loads(raw)
    solver = make_hysing_rt0_solver(args.case, args.cpd, unit_scales=scales, symmetric_ordering=args.symmetric_ordering,
                                    planar_viscous_stress=args.planar_viscous_stress, viscous_bound_iterations=args.viscous_bound_iterations,
                                    si_step_estimator=args.si_step_estimator, step_significand_bits=args.step_significand_bits,
                                    canonical_material_units=args.canonical_material_units, formulation=args.formulation,
                                    transport_reconstruction=args.transport_reconstruction, complementary_split_flux=args.complementary_split_flux, direct_phase_flux=args.direct_phase_flux, isolated_disk_flux=args.isolated_disk_flux, pressure_refinement=args.pressure_refinement,
                                    fourth_order_jump=args.fourth_order_jump, smooth_jump=args.smooth_jump, parent_viscosity=args.parent_viscosity, pressure_aligned_stress=args.pressure_aligned_stress, graph_vertices=args.graph_vertices, cubic_graph_vertices=args.cubic_graph_vertices, face_curvature=args.face_curvature)
    samples = compare_hysing_trajectory(solver, reference["cases"][str(args.case)], args.end,
                                        wall_pressure_loads=args.wall_pressure_loads)
    report = dict(case=args.case, cells_per_diameter=args.cpd, requested_end_s=args.end,
                          unit_scales=vars(scales), source=reference["source"],
                          reference_sha256=hashlib.sha256(raw).hexdigest(),
                          accepted_steps=len(solver.history),
                          solver_time_s=solver.time * (scales.length_m / scales.velocity_m_s),
                          samples=samples)
    if args.step_significand_bits is not None:
        report["step_significand_bits"] = args.step_significand_bits
    if args.si_step_estimator:
        report["si_step_estimator"] = True
    if args.viscous_bound_iterations:
        report["viscous_bound_iterations"] = args.viscous_bound_iterations
    if args.rise_speed_groups:
        for row in samples:
            if row["observable"] == "rise_velocity_m_s":
                reference_speed = row["reference"]
                row["rise_speed_groups"] = {
                    "reference": hysing_rise_groups(solver, reference_speed),
                    "measured": {
                        method: hysing_rise_groups(solver, reference_speed + error)
                        for method, error in row["signed_errors"].items()
                    },
                }
    if args.pressure_scales:
        report["pressure_scales"] = hysing_pressure_scales(solver)
    if args.reference_quantities:
        report["reference_quantities"] = hysing_reference_quantities(solver)
    if args.pressure_aligned_stress:
        report["pressure_aligned_stress"] = True
    if args.parent_viscosity:
        report["parent_viscosity"] = True
    if args.face_curvature != "height_parabola":
        report["face_curvature"] = args.face_curvature
    if args.cubic_graph_vertices:
        report["cubic_graph_vertices"] = True
    if args.graph_vertices:
        report["graph_vertices"] = True
    if args.smooth_jump:
        report["smooth_jump"] = True
    if args.fourth_order_jump:
        report["fourth_order_jump"] = True
    if args.pressure_refinement is not None:
        report["pressure_refinement"] = solver.refinement
    if args.formulation != "rt0_specific_clock":
        report["formulation"] = args.formulation
    if args.complementary_split_flux:
        report["complementary_split_flux"] = True
    if args.isolated_disk_flux:
        report["isolated_disk_flux"] = True
    if args.direct_phase_flux:
        report["direct_phase_flux"] = True
    if args.transport_reconstruction != "youngs":
        report["transport_reconstruction"] = args.transport_reconstruction
    if args.canonical_material_units:
        report["canonical_material_units"] = True
    if args.planar_viscous_stress:
        report["planar_viscous_stress"] = True
    if args.symmetric_ordering:
        report["pressure_ordering"] = "MMD_AT_PLUS_A"
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
