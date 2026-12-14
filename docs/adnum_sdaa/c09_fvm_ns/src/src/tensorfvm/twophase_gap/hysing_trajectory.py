"""Compare the published SI rising-bubble cases against independent trajectories."""

import argparse
import hashlib
import json
from pathlib import Path

from .hysing_standard import compare_hysing_trajectory, make_hysing_solver


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Hysing trajectory reference JSON")
    parser.add_argument("--case", type=int, choices=(1, 2), required=True)
    parser.add_argument(
        "--cpd", nargs="+", type=int, default=[16], help="cells per initial diameter"
    )
    parser.add_argument(
        "--end", type=float, default=3.0, help="last reference time to include (s)"
    )
    parser.add_argument(
        "--curvature",
        choices=("divergence", "height_function", "adaptive_height", "height_fourth", "height_circular", "height_circular_extended", "height_circular_fitted_extension", "height_circular_resolved_extension", "height_circular_length_extension", "height_circular_angular_extension", "height_circular_local_length_extension", "height_circular_length_weighted_frame_extension", "height_circular_facet_midpoint_extension", "height_circular_integrated_segment_extension", "height_circular_projected_average_extension", "height_circular_limited_extension", "height_circular_tangent_force_extension", "height_circular_arc_average_extension", "height_circular_weighted_frame_extension", "height_circular_opposite_extension",
                 "height_facet", "facet_normal", "oriented_facet", "component_facet", "graph_height", "graph_variational"),
        default="divergence",
        help="curvature used in the balanced surface-tension force",
    )
    parser.add_argument("--mixed-cell-weighting", action="store_true",
                        help="weight face curvature by adjacent mixed fractions")
    parser.add_argument("--pressure", choices=("jacobi", "amg"), default="jacobi")
    parser.add_argument(
        "--momentum", choices=("plic_mass", "plic_fct"), default="plic_mass"
    )
    parser.add_argument(
        "--implicit-viscosity",
        action="store_true",
        help="use backward Euler for the coupled viscous stress",
    )
    parser.add_argument(
        "--dt-factor", type=float, default=1.0, help="fraction of each stable step"
    )
    parser.add_argument(
        "--viscous-theta",
        type=float,
        default=1.0,
        help="implicit stress weight (0.5 for Crank–Nicolson)",
    )
    parser.add_argument("--sdirk2", action="store_true", help="use two-stage L-stable implicit stress")
    parser.add_argument("--linear-face-flux", action="store_true", help="integrate affine face velocity profiles")
    parser.add_argument("--directional-momentum", action="store_true", help="retain opposed affine face transfers")
    parser.add_argument("--reconstruct-counterflow", action="store_true", help="use slope-limited opposed momentum transfers")
    parser.add_argument("--swept-mass-centroids", action="store_true", help="integrate phase-weighted donor positions")
    args = parser.parse_args(argv)
    if args.sdirk2 and args.viscous_theta != 1.0:
        parser.error("--sdirk2 requires the default viscous-theta")
    if args.swept_mass_centroids and not (args.reconstruct_counterflow and args.linear_face_flux):
        parser.error("swept mass centroids require affine faces and counterflow reconstruction")
    if args.reconstruct_counterflow and not (args.directional_momentum and args.momentum == "plic_fct"):
        parser.error("counterflow reconstruction requires directional flux-corrected momentum")
    if args.directional_momentum and not args.linear_face_flux:
        parser.error("directional momentum requires --linear-face-flux")
    if not 0.5 <= args.viscous_theta <= 1.0 or (
        args.viscous_theta != 1.0 and not args.implicit_viscosity
    ):
        parser.error("viscous-theta in [0.5, 1) requires --implicit-viscosity")
    if not 0.0 < args.dt_factor <= 1.0:
        parser.error("dt-factor must lie in (0, 1]")
    if min(args.cpd) < 4 or not 0.0 <= args.end <= 3.0:
        parser.error(
            "use at least four cells per diameter and an end time in [0, 3] seconds"
        )
    reference_bytes = args.reference.read_bytes()
    reference = json.loads(reference_bytes)
    curves = reference["cases"][str(args.case)]
    runs = []
    for cpd in args.cpd:
        solver = make_hysing_solver(
            args.case,
            cpd,
            "plic",
            curvature=args.curvature,
            linear_face_flux=args.linear_face_flux,
            directional_momentum=args.directional_momentum,
            reconstruct_counterflow=args.reconstruct_counterflow,
            swept_mass_centroids=args.swept_mass_centroids,
            mixed_cell_weighting=args.mixed_cell_weighting,
            implicit_viscous_stress=args.implicit_viscosity or args.sdirk2,
            viscous_sdirk2=args.sdirk2,
            viscous_theta=args.viscous_theta,
            mass_momentum=True,
            harmonic_vertex=True,
            conservative_stress=True,
            pressure_preconditioner=args.pressure,
            flux_corrected_momentum=args.momentum == "plic_fct",
        )
        samples = compare_hysing_trajectory(
            solver, curves, args.end, dt_factor=args.dt_factor
        )
        runs.append(
            dict(
                cells_per_diameter=cpd,
                solver_time_s=solver.time,
                steps=len(solver.history),
                viscous_solves=sum("viscous_iterations" in step for step in solver.history)
                * (2 if solver.tp.viscous_sdirk2 else 1),
                viscous_cg_iterations=sum(step.get("viscous_iterations", 0) for step in solver.history),
                samples=samples,
            )
        )
    print(
        json.dumps(
            dict(
                case=args.case,
                source=reference["source"],
                reference_sha256=hashlib.sha256(reference_bytes).hexdigest(),
                momentum=args.momentum,
                curvature=args.curvature,
                linear_face_flux=args.linear_face_flux,
                directional_momentum=args.directional_momentum,
                reconstruct_counterflow=args.reconstruct_counterflow,
                swept_mass_centroids=args.swept_mass_centroids,
                mixed_cell_weighting=args.mixed_cell_weighting,
                pressure=args.pressure,
                implicit_viscosity=args.implicit_viscosity or args.sdirk2,
                viscous_sdirk2=args.sdirk2,
                viscous_theta=args.viscous_theta,
                dt_factor=args.dt_factor,
                requested_end_s=args.end,
                runs=runs,
            ),
            indent=2,
            allow_nan=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
