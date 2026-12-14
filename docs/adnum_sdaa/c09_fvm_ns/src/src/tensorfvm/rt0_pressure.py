"""Sealed Cartesian RT0 projection with kinetic energy integrated over PLIC phases."""

from dataclasses import dataclass
from functools import lru_cache
from numbers import Integral

import numpy as np
from scipy.sparse import block_diag, coo_matrix
from scipy.sparse.linalg import spsolve
import torch

from .planar_pressure import PlanarProjectionResult
from .rt0_velocity_state import RefinedVelocityState, prolong_velocity
from .vof_plic import cut_area, cut_centered_moments, plane_constant, reconstruct


@dataclass
class RT0SubfaceProjection(PlanarProjectionResult):
    """Normal velocity on equal strips, sorted by increasing tangential coordinate."""

    subface_u: np.ndarray
    subface_v: np.ndarray


@dataclass
class RT0RefinedProjection(RT0SubfaceProjection):
    """Include all accepted child face velocities for the next refined pressure step."""

    refined_velocity: RefinedVelocityState


@lru_cache(maxsize=4)
def _vertex_curl(ny, nx):
    # Differences of a streamfunction on interior vertices give every
    # solenoidal free-face field in a simply connected sealed rectangle.
    j, i = np.indices((ny - 1, nx - 1))
    n_u = ny * (nx - 1)
    bottom = j * (nx - 1) + i
    left = n_u + j * nx + i
    rows = np.concatenate([r.ravel() for r in (bottom, bottom + nx - 1, left, left + 1)])
    return coo_matrix((np.repeat([1., -1., -1., 1.], i.size),
                       (rows, np.tile(np.arange(i.size), 4))),
                      shape=(n_u + (ny - 1) * nx, i.size)).tocsr()


def _component_mass(average, first, second):
    # Assemble along the last array axis. The two RT0 basis functions in
    # each cell are 1/2 - xi and 1/2 + xi in centred unit coordinates.
    low = average / 4. - first + second
    high = average / 4. + first + second
    cross = average / 4. - second
    diagonal = high[:, :-1] + low[:, 1:]
    ids = np.arange(diagonal.size).reshape(diagonal.shape)
    left, right = ids[:, :-1].ravel(), ids[:, 1:].ravel()
    interior_cross = cross[:, 1:-1].ravel()
    matrix = coo_matrix((np.r_[diagonal.ravel(), interior_cross, interior_cross],
                         (np.r_[ids.ravel(), left, right], np.r_[ids.ravel(), right, left])),
                        shape=(ids.size, ids.size)).tocsr()
    # A uniform body force also loads free basis functions in wall cells.
    load = (average / 2. + first)[:, :-1] + (average / 2. - first)[:, 1:]
    return matrix, load


def _subdivide(alpha, normal, cut, u, v, refinement, previous_velocity=None):
    # Clip the original half-plane by each child square. Its normal is the
    # parent normal, so subdivision introduces no new interface reconstruction.
    ny, nx = alpha.shape
    sub = torch.arange(refinement, dtype=alpha.dtype)
    x, y = normal.unbind(dim=-1)
    local_cut = (refinement * cut[:, None, :, None]
                 - x[:, None, :, None] * sub - y[:, None, :, None] * sub[None, :, None, None])
    fine_alpha = cut_area(x[:, None, :, None], y[:, None, :, None], local_cut)
    fine_alpha = fine_alpha.reshape(ny * refinement, nx * refinement)
    fine_normal = normal.repeat_interleave(refinement, dim=0).repeat_interleave(refinement, dim=1)

    if previous_velocity is None:
        fine_u, fine_v = prolong_velocity(u, v, refinement)
    else:
        fine_u, fine_v = previous_velocity.rebase(u, v, refinement)
    return fine_alpha, fine_normal, fine_u, fine_v


def project_rt0_velocity(u, v, dt, spacing, liquid_fraction, densities, *, body_acceleration=(0., 0.), refinement=1,
                         face_force_density=None, dynamic_viscosities=None, no_slip_lids=True, interface_pressure_jump=None,
                         planar_viscous_stress=False, parent_viscosity=False, pressure_aligned_stress=False, retain_subfaces=False,
                         previous_velocity=None, retain_refined_velocity=False, pressure_reconstruction="elvira", symmetric_ordering=False):
    """Project MAC velocities in the consistent RT0 kinetic energy on a square-cell grid.

    Supply zero outer normal velocity, liquid volume fractions and (gas, liquid)
    densities. A uniform body acceleration is optional and is integrated over
    the two phases, including the basis support next to the walls. The
    pressure has zero cell mean. Optional integer refinement subdivides the
    pressure grid inside the original PLIC geometry, preserving the RT0 input
    field. pressure_reconstruction selects the PLIC normal used for phase mass,
    body acceleration and interface jump work before subdivision.
    symmetric_ordering uses SuperLU minimum degree on the symmetric sparsity pattern.
    Return parent face averages and parent cell-mean pressure.
    With retain_subfaces=True, also return each child normal velocity on the
    parent faces. Their arithmetic mean is the usual conservative face flux.
    Use previous_velocity from a prior refined solve to carry child velocities
    forward and lift only the change of the parent predictor to the fine grid.
    retain_refined_velocity returns a reusable state and the ordered subfaces.
    Optional face_force_density supplies force per unit volume on the two
    interior parent face arrays. Its work pairs with the parent face mean;
    the transpose of that averaging lifts it to the refined momentum space.
    Optional interface_pressure_jump specifies liquid-minus-gas pressure on
    the parent vertices. Its bilinear extension loads the PLIC phase boundary
    with q grad(alpha) in the distributional sense.
    Supplying dynamic_viscosities=(gas, liquid) advances backward-Euler
    Newtonian stress simultaneously with pressure. Tangential side traction
    vanishes. Horizontal lids are no-slip by default or free-slip on request.
    pressure_aligned_stress integrates the planar stress using the pressure PLIC normals.
    parent_viscosity uses the parent liquid fraction for viscosity on each subcell.
    Inertia and pressure always use the resolved subcell moments.
    planar_viscous_stress reconstructs normal and shear viscosities from PLIC
    for the traction of a piecewise-linear shear across an inclined plane.
    """
    u, v = np.asarray(u, dtype=float), np.asarray(v, dtype=float)
    alpha = torch.as_tensor(liquid_fraction, dtype=torch.float64, device="cpu").detach()
    if alpha.ndim != 2 or min(alpha.shape) < 2:
        raise ValueError("the liquid fraction grid must be at least 2 by 2")
    ny, nx = alpha.shape
    if u.shape != (ny, nx + 1) or v.shape != (ny + 1, nx):
        raise ValueError("face velocities must match the liquid fraction grid")
    if not np.isfinite(u).all() or not np.isfinite(v).all() or u[:, [0, -1]].any() or v[[0, -1]].any():
        raise ValueError("finite MAC velocities with zero normal wall values are required")
    rho = np.asarray(densities, dtype=float)
    force = np.asarray(body_acceleration, dtype=float)
    if rho.shape != (2,) or not np.all(np.isfinite(rho) & (rho > 0.)):
        raise ValueError("both phase densities must be positive and finite")
    if force.shape != (2,) or not np.isfinite(force).all():
        raise ValueError("body acceleration must have two finite components")
    if not np.isfinite([dt, spacing]).all() or min(dt, spacing) <= 0.:
        raise ValueError("time step and spacing must be positive and finite")

    if pressure_aligned_stress:
        planar_viscous_stress = True
    if parent_viscosity and (dynamic_viscosities is None or planar_viscous_stress):
        raise ValueError("parent viscosity requires the mixture viscous stress")
    if planar_viscous_stress and dynamic_viscosities is None:
        raise ValueError("planar viscous stress requires dynamic viscosities")
    if dynamic_viscosities is not None:
        viscosity = np.asarray(dynamic_viscosities, dtype=float)
        if viscosity.shape != (2,) or not np.all(np.isfinite(viscosity) & (viscosity >= 0.)):
            raise ValueError("both dynamic viscosities must be nonnegative and finite")

    if face_force_density is not None:
        fu, fv = (np.asarray(component, dtype=float) for component in face_force_density)
        if fu.shape != (ny, nx - 1) or fv.shape != (ny - 1, nx):
            raise ValueError("force density must match the two interior parent face arrays")
        if not np.isfinite(fu).all() or not np.isfinite(fv).all():
            raise ValueError("face force density must be finite")

    if isinstance(refinement, bool) or not isinstance(refinement, Integral) or refinement < 1:
        raise ValueError("refinement must be a positive integer")
    if (retain_subfaces or retain_refined_velocity or previous_velocity is not None) and refinement < 2:
        raise ValueError("subface velocities and velocity history require a refined pressure grid")
    if interface_pressure_jump is not None:
        from .rt0_interface import jump_force, subdivide_nodes
        nodes = np.asarray(interface_pressure_jump, dtype=float)
        if nodes.shape != (ny + 1, nx + 1) or not np.isfinite(nodes).all():
            raise ValueError("interface pressure jump must be finite on all parent vertices")
        if refinement > 1:
            nodes = subdivide_nodes(nodes, refinement)
    normal, cut = reconstruct(alpha, method=pressure_reconstruction, plane_tolerance=0.)
    parent_ny, parent_nx = ny, nx
    parent_alpha = alpha
    if refinement > 1:
        alpha, normal, u, v = _subdivide(alpha, normal, cut, u, v, refinement, previous_velocity)
        ny, nx = alpha.shape
        spacing /= refinement
    first, second = cut_centered_moments(alpha, normal, include_second=True)
    if interface_pressure_jump is not None:
        jump_u, jump_v = jump_force(nodes, alpha.numpy(), first.numpy(), second[..., 1].numpy(), spacing)
    gas, liquid = rho / rho.max()
    contrast = liquid - gas
    average = gas * (1. - alpha.numpy()) + liquid * alpha.numpy()
    first = contrast * first.numpy()
    second = gas / 12. + contrast * second.numpy()
    mx, fx = _component_mass(average, first[..., 0], second[..., 0])
    my, fy = _component_mass(average.T, first[..., 1].T, second[..., 2].T)
    # y was assembled column by column. Map to the usual row-major MAC layout.
    y_order = np.arange(fy.size).reshape(fy.shape).T.ravel()
    mass = block_diag((mx, my[y_order][:, y_order]), format="csr")
    faces = np.r_[u[:, 1:-1].ravel(), v[1:-1].ravel()]
    momentum = mass @ faces + dt * np.r_[force[0] * fx.ravel(), force[1] * fy.T.ravel()]
    if interface_pressure_jump is not None:
        momentum += (dt / rho.max()) * np.r_[jump_u.ravel(), jump_v.ravel()]
    if face_force_density is not None:
        if refinement > 1:
            # Fine cell area is parent area/r². Each coarse face mean uses
            # 1/r per child. Their product requires r times the coarse load.
            fine_u, fine_v = np.zeros_like(u), np.zeros_like(v)
            fine_u[:, refinement:-1:refinement] = refinement * np.repeat(fu, refinement, axis=0)
            fine_v[refinement:-1:refinement] = refinement * np.repeat(fv, refinement, axis=1)
            fu, fv = fine_u[:, 1:-1], fine_v[1:-1]
        momentum += (dt / rho.max()) * np.r_[fu.ravel(), fv.ravel()]
    curl = _vertex_curl(ny, nx)
    operator = mass
    if dynamic_viscosities is not None and np.any(viscosity):
        from .rt0_stress import viscous_stiffness
        viscous_alpha = alpha
        if parent_viscosity and refinement > 1:
            viscous_alpha = parent_alpha.repeat_interleave(refinement, dim=0).repeat_interleave(refinement, dim=1)
        stress_plane = None
        if pressure_aligned_stress:
            # Match the pressure moments: child cells keep the parent normal,
            # and the child fraction fixes the cut in child coordinates.
            stress_plane = (normal, cut if refinement == 1 else plane_constant(alpha, normal))
        operator = mass + dt * viscous_stiffness(viscous_alpha, viscosity / rho.max(), spacing, no_slip_lids,
                                                planar=planar_viscous_stress, plane=stress_plane)
    system = (curl.T @ (operator @ curl)).tocsc()
    rhs = curl.T @ momentum
    if symmetric_ordering:
        potential = spsolve(system, rhs, permc_spec="MMD_AT_PLUS_A", use_umfpack=False)
    else:
        potential = spsolve(system, rhs)
    corrected = curl @ potential
    u_new, v_new = np.zeros_like(u), np.zeros_like(v)
    u_new[:, 1:-1] = corrected[:fx.size].reshape(fx.shape)
    v_new[1:-1] = corrected[fx.size:].reshape(ny - 1, nx)

    # The RT0 residual annihilates every discrete curl, hence it is a
    # gradient. Integrate pressure jumps first up the wall and then along rows.
    jump = (momentum - operator @ corrected) * (rho.max() * spacing / dt)
    x_jump = jump[:fx.size].reshape(fx.shape)
    y_jump = jump[fx.size:].reshape(ny - 1, nx)
    pressure = np.zeros((ny, nx))
    pressure[1:, 0] = np.cumsum(y_jump[:, 0])
    pressure[:, 1:] = pressure[:, :1] + np.cumsum(x_jump, axis=1)
    if refinement > 1:
        if retain_refined_velocity:
            state = RefinedVelocityState(u_new, v_new)
        strips_u = u_new[:, ::refinement].reshape(parent_ny, refinement, parent_nx + 1)
        strips_v = v_new[::refinement].reshape(parent_ny + 1, parent_nx, refinement)
        u_new = strips_u.mean(axis=1)
        v_new = strips_v.mean(axis=2)
        pressure = pressure.reshape(parent_ny, refinement, parent_nx, refinement).mean(axis=(1, 3))
    pressure -= pressure.mean()
    if retain_refined_velocity:
        return RT0RefinedProjection(u_new, v_new, pressure, strips_u.transpose(0, 2, 1).copy(), strips_v.copy(), state)
    if retain_subfaces:
        return RT0SubfaceProjection(u_new, v_new, pressure, strips_u.transpose(0, 2, 1).copy(), strips_v.copy())
    return PlanarProjectionResult(u_new, v_new, pressure)
