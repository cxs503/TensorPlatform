"""Pressure transmission across a prescribed circular interface on a square-cell MAC grid."""

import numpy as np

from .planar_pressure import _project_velocity, _solve_interface_pressure


class _CircularCut:
    def __init__(self, radius, spacing, surface_tension):
        if not np.isfinite(radius) or not np.isfinite(spacing) or radius <= spacing:
            raise ValueError("circle radius must be finite and exceed one grid spacing")
        if not np.isfinite(surface_tension) or surface_tension < 0.0:
            raise ValueError("surface tension must be finite and nonnegative")
        self.pressure_jump = surface_tension / radius
        self.radius = radius
        self.nodes, self.weights = np.polynomial.legendre.leggauss(5)

    def centre_distances(self, x, y, origin):
        return np.hypot(x - origin[0], y - origin[1]) - self.radius

    def patches(
        self, axis, h, x, y, origin, distance, cell_rho, rho, left, right, order
    ):
        """Return the near-interface faces and their fitted flux constraints."""
        rx = x.ravel() - origin[0]
        ry = y.ravel() - origin[1]
        cx = (rx[left] + rx[right]) / 2
        cy = (ry[left] + ry[right]) / 2
        radial = np.hypot(cx, cy)
        crossed = np.flatnonzero(abs(radial - self.radius) <= h / 2)

        def fit(k, patch):
            centre = np.array([cx[k], cy[k]])
            n = centre / radial[k]
            depth = distance.ravel()[patch] / h
            along = (
                self.radius
                / h
                * np.arctan2(
                    n[0] * ry[patch] - n[1] * rx[patch],
                    n[0] * rx[patch] + n[1] * ry[patch],
                )
            )
            weighted_depth = cell_rho.ravel()[patch] / max(rho) * depth
            columns = [np.ones(len(patch)), along, weighted_depth]
            if order == 2:
                columns.extend(
                    [
                        along**2,
                        along * weighted_depth,
                        np.minimum(depth, 0.0) ** 2,
                        np.maximum(depth, 0.0) ** 2,
                    ]
                )
            basis = np.column_stack(columns)

            # Split the MAC face at both exact circle intersections. Integrate
            # gradients of the distance and arc-length basis in each fluid.
            edges = [-0.5, 0.5]
            if abs(centre[axis]) < self.radius:
                chord = np.sqrt(self.radius**2 - centre[axis] ** 2)
                edges.extend(
                    np.clip(
                        (np.array([-chord, chord]) - centre[1 - axis]) / h, -0.5, 0.5
                    )
                )
            edges = np.unique(edges)
            flux = np.zeros(len(columns))
            for lo, hi in zip(edges[:-1], edges[1:]):
                pos = np.tile(centre, (len(self.nodes), 1))
                pos[:, 1 - axis] += h * ((hi + lo) + (hi - lo) * self.nodes) / 2
                length = np.linalg.norm(pos, axis=1)
                local = pos / length[:, None]
                dn = local[:, axis]
                ds = (-local[:, 1] if axis == 0 else local[:, 0]) * self.radius / length
                d = (length - self.radius) / h
                s = (
                    self.radius
                    / h
                    * np.arctan2(n[0] * pos[:, 1] - n[1] * pos[:, 0], pos @ n)
                )
                mass = np.where(d <= 0, rho[0], rho[1])
                derivatives = [np.zeros(len(pos)), ds / mass, dn / max(rho)]
                if order == 2:
                    derivatives.extend(
                        [
                            2 * s * ds / mass,
                            (s * dn + d * ds) / max(rho),
                            2 * np.minimum(d, 0.0) * dn / mass,
                            2 * np.maximum(d, 0.0) * dn / mass,
                        ]
                    )
                flux -= (hi - lo) / (2 * h) * (np.array(derivatives) @ self.weights)
            return basis, flux

        return crossed, fit


def solve_circular_pressure(
    boundary_pressure,
    source,
    spacing,
    centre,
    radius,
    densities,
    *,
    order=2,
    surface_tension=0.0,
):
    """Solve for a fixed disk using (inside, outside) densities and arc-length transmission fits.

    The disk radius must exceed one grid spacing so that no quadrature point
    on a near-interface face samples the polar singularity. Supply an outer
    ring of physical cell-centre pressures or None for sealed walls and zero-mean
    physical pressure. Positive surface tension imposes p_inside − p_outside = σ/R
    (the 2D Young–Laplace law). The pressure solve balances the singular surface
    traction, and face acceleration uses the remaining continuous pressure.
    """
    cut = _CircularCut(radius, spacing, surface_tension)
    return _solve_interface_pressure(
        boundary_pressure, source, spacing, centre, None, densities, order, cut
    )


def project_circular_velocity(
    u, v, dt, spacing, centre, radius, densities, *, order=2, surface_tension=0.0
):
    """Project a sealed-tank MAC velocity with a fixed circular density discontinuity."""

    def pressure_solve(source):
        return solve_circular_pressure(
            None,
            source,
            spacing,
            centre,
            radius,
            densities,
            order=order,
            surface_tension=surface_tension,
        )

    return _project_velocity(u, v, dt, spacing, pressure_solve)
