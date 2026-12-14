"""Conservative pressure transmission using locally reconstructed liquid-fraction facets."""

import numpy as np
from scipy.spatial import cKDTree
import torch

from .planar_pressure import (
    _plane_constraints,
    _project_velocity,
    _solve_interface_pressure,
)
from .two_phase_curvature import _facet_geometry


class _PLICInterface:
    # The transmission basis enforces continuous pressure in this formulation.
    pressure_jump = 0.0

    def __init__(self, fraction, h):
        if not np.isfinite(h) or h <= 0.0:
            raise ValueError("spacing must be positive and finite")
        alpha = torch.as_tensor(fraction, dtype=torch.float64, device="cpu").detach()
        if (
            alpha.ndim != 2
            or min(alpha.shape) < 3
            or not torch.isfinite(alpha).all()
            or ((alpha < 0) | (alpha > 1)).any()
        ):
            raise ValueError("liquid fractions must be a finite 2D grid in [0,1]")
        self.alpha = alpha.numpy()
        length, mx, my, nx, ny = (
            val.numpy() for val in _facet_geometry(alpha, h, h, None, False)
        )
        mixed = length > 0
        y, x = (np.indices(self.alpha.shape) + 0.5) * h
        centres = [np.column_stack(((x + h * mx)[mixed], (y + h * my)[mixed]))]
        normals = [-np.column_stack((nx[mixed], ny[mixed]))]
        lengths = [length[mixed] * h]
        # A grid-aligned pure/pure interface has no mixed-cell segment.
        # Place its facet on the shared grid face, with normal from gas to liquid.
        for axis in (0, 1):
            low = self.alpha[:, :-1] if axis == 0 else self.alpha[:-1, :]
            high = self.alpha[:, 1:] if axis == 0 else self.alpha[1:, :]
            jump = high - low
            j, i = np.nonzero(abs(jump) == 1)
            c = np.column_stack((x[j, i], y[j, i]))
            c[:, axis] += h / 2
            normal = np.zeros_like(c)
            normal[:, axis] = jump[j, i]
            centres.append(c)
            normals.append(normal)
            lengths.append(np.full(len(c), h))
        self.centres = np.concatenate(centres)
        self.normals = np.concatenate(normals)
        self.half_lengths = 0.5 * np.concatenate(lengths)
        self.tree = cKDTree(self.centres) if len(self.centres) else None

    def centre_distances(self, x, y, origin):
        if x.shape != self.alpha.shape:
            raise ValueError("liquid fraction and pressure grids must match")
        # For a half-plane clipped by a square, the material at the centre
        # is the majority phase. Only the sign is used in the two-point flux.
        return self.alpha - 0.5

    def patches(
        self, axis, h, x, y, origin, distance, cell_rho, rho, left, right, order
    ):
        centres = np.column_stack(
            (
                (x.ravel()[left] + x.ravel()[right]) / 2,
                (y.ravel()[left] + y.ravel()[right]) / 2,
            )
        )
        if self.tree is None:
            return (), None
        midpoint_distance, _ = self.tree.query(centres)
        opposite = cell_rho.ravel()[left] != cell_rho.ravel()[right]
        longest = self.half_lengths.max()
        candidates = np.flatnonzero((midpoint_distance <= h / 2 + longest) | opposite)
        selected = {}
        for k in candidates:
            # A segment whose midpoint is farther than this radius cannot
            # beat the closest midpoint, even when measured at an endpoint.
            ids = np.sort(
                self.tree.query_ball_point(
                    centres[k], np.nextafter(midpoint_distance[k] + longest, np.inf)
                )
            )
            n = self.normals[ids]
            t = np.column_stack((-n[:, 1], n[:, 0]))
            delta = centres[k] - self.centres[ids]
            tangent = np.clip(
                np.sum(delta * t, axis=1),
                -self.half_lengths[ids],
                self.half_lengths[ids],
            )
            dsq = np.sum((delta - tangent[:, None] * t) ** 2, axis=1)
            nearest = np.argmin(dsq)
            if opposite[k] or dsq[nearest] <= (h / 2) ** 2:
                selected[k] = ids[nearest]

        def fit(k, patch):
            i = selected[k]
            direction = self.normals[i]
            tangent = np.array([-direction[1], direction[0]])
            dx = x.ravel()[patch] - centres[k, 0]
            dy = y.ravel()[patch] - centres[k, 1]
            offset = np.dot(centres[k] - self.centres[i], direction)
            depth = offset + dx * direction[0] + dy * direction[1]
            mass = np.where(depth <= 0, rho[0], rho[1])
            return _plane_constraints(
                axis, h, direction, tangent, dx, dy, depth, mass, offset, rho, order
            )

        return selected, fit


def solve_plic_pressure(
    boundary_pressure, source, spacing, liquid_fraction, densities, *, order=2
):
    """Solve for continuous pressure on a supplied liquid-fraction field, with (gas,liquid) densities.

    ELVIRA reconstructs liquid facets in mixed cells. Near each face the
    closest finite segment supplies its own oriented transmission plane.
    Pass None for sealed walls or prescribe the cell-centre pressure on the outer ring.
    """
    interface = _PLICInterface(liquid_fraction, spacing)
    return _solve_interface_pressure(
        boundary_pressure,
        source,
        spacing,
        (0.0, 0.0),
        None,
        densities,
        order,
        interface,
    )


def project_plic_velocity(u, v, dt, spacing, liquid_fraction, densities, *, order=2):
    """Project a sealed MAC velocity using the supplied instantaneous liquid fractions."""

    def pressure_solve(source):
        return solve_plic_pressure(
            None, source, spacing, liquid_fraction, densities, order=order
        )

    return _project_velocity(u, v, dt, spacing, pressure_solve)
