"""Sealed PLIC velocity projection with a face-mass kinetic-energy constraint."""

from dataclasses import dataclass

import numpy as np
import torch
from scipy.sparse import diags, eye, kron, vstack
from scipy.sparse.linalg import spsolve

from .plic_pressure import project_plic_velocity
from .planar_pressure import PlanarProjectionResult


@dataclass
class BoundedProjectionResult(PlanarProjectionResult):
    interface_weight: float


def _edge_differences(size, spacing):
    ones = np.ones(size - 1) / spacing
    return diags((-ones, ones), (0, 1), shape=(size - 1, size))


def _free_faces(u, v):
    return np.concatenate((u[:, 1:-1].ravel(), v[1:-1].ravel()))


def project_bounded_plic_velocity(u, v, dt, spacing, liquid_fraction, densities, *, order=2):
    """Apply as much of the PLIC projection as the incoming kinetic energy allows.

    Unit-depth square MAC cells use arithmetic face masses from cell phase
    fractions. Both endpoints of the blend satisfy sealed-wall continuity.
    The result includes the PLIC weight and the same blend of zero-mean
    pressure fields. The velocity applies each endpoint's own pressure flux.
    """
    trial = project_plic_velocity(u, v, dt, spacing, liquid_fraction, densities, order=order)
    alpha = torch.as_tensor(liquid_fraction, dtype=torch.float64, device="cpu").detach().numpy()
    gas, liquid = densities
    mass = (1. - alpha) * gas + alpha * liquid
    face_x = (mass[:, :-1] + mass[:, 1:]) / 2.
    face_y = (mass[:-1] + mass[1:]) / 2.
    face_mass = np.r_[face_x.ravel(), face_y.ravel()]
    incoming = _free_faces(np.asarray(u), np.asarray(v))
    candidate = _free_faces(trial.u, trial.v)
    if np.dot(face_mass * candidate, candidate) <= np.dot(face_mass * incoming, incoming):
        return BoundedProjectionResult(trial.u, trial.v, trial.pressure, 1.)

    ny, nx = alpha.shape
    grad = vstack((
        kron(eye(ny), _edge_differences(nx, spacing)),
        kron(_edge_differences(ny, spacing), eye(nx)),
    )).tocsr()
    accel = diags(1. / face_mass) @ grad
    system = (grad.T @ accel).tocsc()
    rhs = grad.T @ incoming
    impulse = np.zeros(nx * ny)
    impulse[1:] = spsolve(system[1:, 1:], rhs[1:])
    removed = accel @ impulse
    orthogonal = incoming - removed
    direction = candidate - orthogonal
    # The removed gradient is mass-orthogonal to the feasible velocity. Its
    # norm is therefore the energy available above the orthogonal endpoint.
    budget = np.dot(face_mass * removed, removed)
    square = np.dot(face_mass * direction, direction)
    cross = np.dot(face_mass * orthogonal, direction)
    root = np.hypot(cross, np.sqrt(square) * np.sqrt(budget))
    if square == 0:
        weight = 1.
    elif cross > 0:
        weight = budget / (root + cross)
    else:
        weight = (root - cross) / square
    weight = float(np.clip(weight, 0., 1.))
    corrected = orthogonal + weight * direction
    u_out, v_out = trial.u.copy(), trial.v.copy()
    u_out[:, 1:-1] = corrected[:face_x.size].reshape(face_x.shape)
    v_out[1:-1] = corrected[face_x.size:].reshape(face_y.shape)
    base_pressure = ((impulse - impulse.mean()) / dt).reshape(alpha.shape)
    pressure = base_pressure + weight * (trial.pressure - base_pressure)
    return BoundedProjectionResult(u_out, v_out, pressure, weight)
