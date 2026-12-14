"""Conservative pressure fluxes through a fixed straight interface on a square-cell grid."""

from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


@dataclass
class PlanarPressureResult:
    pressure: np.ndarray
    acceleration_x: np.ndarray
    acceleration_y: np.ndarray


def _plane_constraints(
    axis, spacing, direction, tangent, dx, dy, depth_m, mass, face_offset, rho, order
):
    normal_column = mass * depth_m
    basis = np.column_stack(
        (
            np.ones(len(mass)),
            (dx * tangent[0] + dy * tangent[1]) / spacing,
            normal_column / (max(rho) * spacing),
        )
    )
    length_across = spacing * abs(direction[1 - axis])
    fraction = (
        np.clip(0.5 - face_offset / length_across, 0.0, 1.0)
        if length_across
        else float(face_offset <= 0.0)
    )
    parallel = fraction / rho[0] + (1 - fraction) / rho[1]
    exact = np.array(
        [
            0.0,
            -tangent[axis] * parallel / spacing,
            -direction[axis] / (max(rho) * spacing),
        ]
    )
    if order == 2:
        # Quadratic traces share their value and normal mobility at all
        # points on the plane. Normal curvature can differ by material.
        along = basis[:, 1]
        depth = depth_m / spacing
        basis = np.column_stack(
            (
                basis,
                along**2,
                along * basis[:, 2],
                np.minimum(depth, 0.0) ** 2,
                np.maximum(depth, 0.0) ** 2,
            )
        )
        across = direction[1 - axis]
        depth0 = face_offset / spacing
        split = np.clip(-depth0 / across, -0.5, 0.5) if across else 0.0
        moment = np.zeros(4)
        for lo, hi in ((-0.5, split), (split, 0.5)):
            mid = (lo + hi) / 2
            d_mid = depth0 + mid * across
            t_mid = mid * tangent[1 - axis]
            phase = int(d_mid > 0.0)
            moment[0] += (hi - lo) * 2 * t_mid * tangent[axis] / rho[phase]
            moment[1] += (
                (hi - lo) * (t_mid * direction[axis] + d_mid * tangent[axis]) / max(rho)
            )
            moment[2 + phase] += (hi - lo) * 2 * d_mid * direction[axis] / rho[phase]
        exact = np.r_[exact, -moment / spacing]
    return basis, exact


def solve_planar_pressure(
    boundary_pressure, source, spacing, interface_point, normal, densities, *, order=1
):
    """Solve −div(grad(p)/ρ) = source, prescribing pressure at outer-ring cell centres.

    With boundary_pressure=None the wall-normal pressure flux is zero. Its
    source must sum to zero; the returned pressure has zero mean.

    Cell (j,i) is centred at spacing*(i+.5,j+.5). The unit normal points from
    fluid 0 to fluid 1, and densities are given in that order. Return the cell
    pressure and the shared normal accelerations on interior x and y faces.
    On cuts the local fit enforces pressure and normal acceleration continuity.
    Order 1 reproduces affine transmission fields. Order 2 also fits quadratic
    fields wherever the stencil resolves both phase curvatures. The matrix can be nonsymmetric and uses a sparse direct solve.
    """
    return _solve_interface_pressure(
        boundary_pressure,
        source,
        spacing,
        interface_point,
        normal,
        densities,
        order,
        None,
    )


def _solve_interface_pressure(
    boundary_pressure,
    source,
    spacing,
    interface_point,
    normal,
    densities,
    order,
    interface_geometry,
):
    if isinstance(order, bool) or order not in (1, 2):
        raise ValueError("transmission fit order must be 1 or 2")
    rim = (
        None
        if boundary_pressure is None
        else np.asarray(boundary_pressure, dtype=float)
    )
    rhs = np.asarray(source, dtype=float)
    origin = np.asarray(interface_point, dtype=float)
    direction = np.asarray(normal, dtype=float)
    rho = np.asarray(densities, dtype=float)
    if (
        rhs.ndim != 2
        or min(rhs.shape) < 3
        or (rim is not None and rhs.shape != rim.shape)
    ):
        raise ValueError(
            "pressure and source need matching two-dimensional grids of at least 3 by 3"
        )
    if (
        not np.isfinite(spacing)
        or spacing <= 0
        or rho.shape != (2,)
        or not np.all(np.isfinite(rho) & (rho > 0))
    ):
        raise ValueError("spacing and both densities must be positive and finite")
    if origin.shape != (2,) or not np.isfinite(origin).all():
        raise ValueError("interface point must be a finite 2D vector")
    if interface_geometry is None:
        if direction.shape != (2,) or not np.isfinite(direction).all():
            raise ValueError("interface normal must be a finite 2D vector")
        length = np.hypot(*direction)
        if length == 0 or not np.isfinite(length):
            raise ValueError("interface normal must have positive finite length")
        direction = direction / length
        tangent = np.array([-direction[1], direction[0]])
    ny, nx = rhs.shape
    ids = np.arange(rhs.size).reshape(rhs.shape)
    boundary = np.zeros(rhs.shape, dtype=bool)
    if rim is None:
        if not np.isfinite(rhs).all():
            raise ValueError("sealed pressure source must be finite")
        magnitude = np.max(np.abs(rhs))
        if magnitude:
            scaled = rhs / magnitude
            if abs(scaled.sum()) > 64 * np.finfo(float).eps * np.sum(np.abs(scaled)):
                raise ValueError("sealed pressure source must have zero net integral")
        boundary[0, 0] = True
    else:
        boundary[:] = True
        boundary[1:-1, 1:-1] = False
        if (
            not np.isfinite(rim[boundary]).all()
            or not np.isfinite(rhs[~boundary]).all()
        ):
            raise ValueError("boundary pressure and interior source must be finite")
    interior = ids[~boundary]
    y, x = (np.indices(rhs.shape) + 0.5) * spacing
    if interface_geometry is None:
        distance = (x - origin[0]) * direction[0] + (y - origin[1]) * direction[1]
    else:
        distance = interface_geometry.centre_distances(x, y, origin)
    cell_rho = np.where(distance <= 0, rho[0], rho[1])

    def flux_matrix(axis):
        left = (ids[:, :-1] if axis == 0 else ids[:-1, :]).ravel()
        right = left + (1 if axis == 0 else nx)
        face_id = np.arange(len(left))
        mobility = 2 / (cell_rho.ravel()[left] + cell_rho.ravel()[right])
        grad = mobility / spacing
        rows, cols, values = [face_id, face_id], [left, right], [grad, -grad]

        def planar_patch(k, patch):
            # Work relative to the face centre to avoid a distant tangential origin.
            dx = x.ravel()[patch] - 0.5 * (x.ravel()[left[k]] + x.ravel()[right[k]])
            dy = y.ravel()[patch] - 0.5 * (y.ravel()[left[k]] + y.ravel()[right[k]])
            return _plane_constraints(
                axis,
                spacing,
                direction,
                tangent,
                dx,
                dy,
                distance.ravel()[patch],
                cell_rho.ravel()[patch],
                dist[k],
                rho,
                order,
            )

        if interface_geometry is None:
            dist = (distance.ravel()[left] + distance.ravel()[right]) / 2
            reaches = 0.5 * spacing * max(abs(direction))
            crossed = np.flatnonzero(abs(dist) <= reaches)
            make_patch = planar_patch
        else:
            crossed, make_patch = interface_geometry.patches(
                axis, spacing, x, y, origin, distance, cell_rho, rho, left, right, order
            )
        if rho[0] == rho[1]:
            crossed = ()
        for k in crossed:
            j, i = np.unravel_index(right[k], rhs.shape)
            size = min(2 * order + 1, nx, ny)
            j0, i0 = (
                min(max(j - size // 2, 0), ny - size),
                min(max(i - size // 2, 0), nx - size),
            )
            patch = ids[j0 : j0 + size, i0 : i0 + size].ravel()
            basis, exact = make_patch(k, patch)
            li, ri = (
                np.flatnonzero(patch == left[k])[0],
                np.flatnonzero(patch == right[k])[0],
            )
            # Retain the two-point flux on the reconstruction residual.
            defect = exact - grad[k] * (basis[li] - basis[ri])
            # Scale pressure residuals by local density for the quadratic
            # reconstruction. A given pressure error has a much larger
            # acceleration effect in the light phase.
            scale = (
                min(rho) / cell_rho.ravel()[patch]
                if order == 2 or interface_geometry is not None
                else np.ones(len(patch))
            )
            weights, _, rank, _ = np.linalg.lstsq(
                (scale[:, None] * basis).T, defect, rcond=None
            )
            weights *= scale
            if rank < basis.shape[1]:
                # A cut near a corner can have too few samples in one phase
                # to distinguish its separate normal curvature.
                weights, _, rank, _ = np.linalg.lstsq(
                    basis[:, :3].T, defect[:3], rcond=None
                )
                if rank != 3:
                    raise ValueError("cut-face pressure fit is rank deficient")
            weights[li] -= weights.sum()
            rows.append(np.full(len(patch), k))
            cols.append(patch)
            values.append(weights)
        flux = coo_matrix(
            (np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))),
            shape=(len(left), rhs.size),
        ).tocsr()
        scatter = coo_matrix(
            (
                np.r_[np.ones(len(left)), -np.ones(len(left))] / spacing,
                (np.r_[left, right], np.r_[face_id, face_id]),
            ),
            shape=(rhs.size, len(left)),
        ).tocsr()
        return flux, scatter

    fx, dx = flux_matrix(0)
    fy, dy = flux_matrix(1)
    operator = (dx @ fx + dy @ fy)[interior].tocsr()
    pressure = np.zeros(rhs.size)
    # A constant Laplace jump has zero gradient inside each material. Apply
    # boundary data to the continuous part; restore the jump for physical pressure.
    jump = None
    if interface_geometry is not None and interface_geometry.pressure_jump:
        jump = np.where(distance <= 0.0, interface_geometry.pressure_jump, 0.0)
        if rim is not None:
            rim = rim - jump
    # Assemble pressure differences around a prescribed datum before multiplying.
    datum = 0.0
    if rim is not None:
        datum = rim[0, 0]
        pressure[boundary.ravel()] = rim[boundary] - datum
    pressure[interior] = spsolve(
        operator[:, interior].tocsc(), rhs.ravel()[interior] - operator @ pressure
    )
    if not np.all(np.isfinite(pressure)):
        raise ArithmeticError("interface pressure solve failed")
    physical = (
        pressure.reshape(rhs.shape)
        if jump is None
        else pressure.reshape(rhs.shape) + jump
    )
    if rim is None:
        datum = -physical.mean()
    return PlanarPressureResult(
        physical + datum,
        (fx @ pressure).reshape(ny, nx - 1),
        (fy @ pressure).reshape(ny - 1, nx),
    )


@dataclass
class PlanarProjectionResult:
    u: np.ndarray
    v: np.ndarray
    pressure: np.ndarray


def project_planar_velocity(
    u, v, dt, spacing, interface_point, normal, densities, *, order=1
):
    """Project staggered velocities in a sealed rectangular tank with a fixed planar density jump.

    Supply x velocities of shape (ny,nx+1) and y velocities of shape (ny+1,nx).
    The outer normal velocities must vanish. Return new velocities and the
    zero-mean pressure increment. The inputs are left available for reuse.
    """

    def pressure_solve(source):
        return solve_planar_pressure(
            None, source, spacing, interface_point, normal, densities, order=order
        )

    return _project_velocity(u, v, dt, spacing, pressure_solve)


def _project_velocity(u, v, dt, spacing, pressure_solve):
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    if (
        u.ndim != 2
        or v.ndim != 2
        or v.shape != (u.shape[0] + 1, u.shape[1] - 1)
        or min(v.shape[1], u.shape[0]) < 3
    ):
        raise ValueError("expected MAC velocities for a grid of at least 3 by 3")
    if not np.isfinite(dt) or dt <= 0 or not np.isfinite(spacing) or spacing <= 0:
        raise ValueError("time step and spacing must be positive and finite")
    if not np.isfinite(u).all() or not np.isfinite(v).all():
        raise ValueError("face velocities must be finite")
    if u[:, [0, -1]].any() or v[[0, -1], :].any():
        raise ValueError("sealed wall-normal velocities must vanish")
    divergence = (np.diff(u, axis=1) + np.diff(v, axis=0)) / spacing
    # The summed divergence telescopes for sealed face data. Remove its
    # floating-point mean before solving the compatible Neumann system.
    source = -(divergence - divergence.mean()) / dt
    correction = pressure_solve(source)
    u = u.copy()
    v = v.copy()
    u[:, 1:-1] += dt * correction.acceleration_x
    v[1:-1, :] += dt * correction.acceleration_y
    return PlanarProjectionResult(u, v, correction.pressure)
