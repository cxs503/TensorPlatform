"""
C16: SPH Pairwise Force / Energy / Density Local Operator
Device-agnostic PyTorch implementation matching TensorSPH src/tensorsph/threed/operators3.py
"""
import torch
import math

# 3-D Cubic Spline Kernel
def cubic_spline_kernel(r, h):
    q = r / h
    if q < 1.0:
        return (1.0 - 1.5 * q**2 + 0.75 * q**3)
    elif q < 2.0:
        return 0.25 * (2.0 - q)**3
    else:
        return 0.0

def cubic_spline_gradient(r, h):
    """Radial gradient dW/dr."""
    q = r / h
    if q < 1.0:
        return -3.0 * q + 2.25 * q**2
    elif q < 2.0:
        return -0.75 * (2.0 - q)**2
    else:
        return 0.0

def cubic_spline_laplacian(r, h):
    """Radial Laplacian (1/r^2) d/dr (r^2 dW/dr)."""
    q = r / h
    if q < 1.0:
        return -6.0 / h + 6.75 * q / h
    elif q < 2.0:
        return 2.25 / h * (2.0 - q)
    else:
        return 0.0

def pair_geometry(pos, pairs, h, box=None):
    """Compute delta, distance, gradient vector, laplacian scalar for all pairs."""
    i, j = pairs[:, 0], pairs[:, 1]
    delta = pos[j] - pos[i]
    if box is not None:
        box = torch.as_tensor(box, dtype=pos.dtype, device=pos.device)
        delta = delta - torch.round(delta / box) * box
    dist = torch.linalg.vector_norm(delta, dim=1)
    # Avoid division by zero
    safe_dist = dist.clamp_min(1e-12)
    grad_mag = cubic_spline_gradient(dist, h)
    lap = cubic_spline_laplacian(dist, h)
    # Gradient vector: grad_i W = (dW/dr) * (delta / r)
    grad_vec = delta * (grad_mag / safe_dist).unsqueeze(-1)
    return delta, dist, grad_vec, lap

def summation_density(pos, mass, h, pairs, box=None):
    """rho_i = sum_j m_j W_ij"""
    _, _, _, lap = pair_geometry(pos, pairs, h, box)
    i, j = pairs[:, 0], pairs[:, 1]
    out = torch.zeros(pos.shape[0], dtype=pos.dtype, device=pos.device)
    out = out.index_add(0, i, mass[j] * cubic_spline_kernel(torch.linalg.vector_norm(pos[j] - pos[i], dim=1), h))
    return out

def pressure_acceleration(pos, mass, rho, pressure, h, pairs, box=None):
    """a_i = -sum_j m_j (p_i/rho_i^2 + p_j/rho_j^2) grad_i W_ij / 2"""
    _, _, grad, _ = pair_geometry(pos, pairs, h, box)
    i, j = pairs[:, 0], pairs[:, 1]
    p_over_rho2 = (pressure / (rho.clamp_min(1e-12)**2)).unsqueeze(-1)
    force_per_mass = (p_over_rho2[i] + p_over_rho2[j]) * 0.5
    out = torch.zeros_like(pos)
    out = out.index_add(0, i, -mass[j].unsqueeze(-1) * force_per_mass * grad)
    out = out.index_add(0, j, mass[i].unsqueeze(-1) * force_per_mass * grad)
    return out

def viscous_acceleration(pos, vel, mass, rho, viscosity, h, pairs, box=None, renormalise=True, order=2):
    """a_i = sum_j m_j (v_j - v_i) lap_i W_ij / rho_j (with renormalization)"""
    _, _, _, lap = pair_geometry(pos, pairs, h, box)
    i, j = pairs[:, 0], pairs[:, 1]
    difference = vel[j] - vel[i]
    out = torch.zeros_like(vel)
    out = out.index_add(0, i, difference * mass[j].unsqueeze(-1) * lap.unsqueeze(-1) / rho[j].unsqueeze(-1))
    out = out.index_add(0, j, -difference * mass[i].unsqueeze(-1) * lap.unsqueeze(-1) / rho[i].unsqueeze(-1))
    if renormalise:
        # Laplacian second moment K_i = (1/3) sum_j V_j r_ij^2 lap_i W_ij
        delta, dist, _, lap = pair_geometry(pos, pairs, h, box)
        r2 = dist**2
        vol = mass / rho.clamp_min(1e-12)
        moment = torch.zeros_like(rho)
        moment = moment.index_add(0, i, r2 * lap * vol[j])
        moment = moment.index_add(0, j, r2 * lap * vol[i])
        moment = moment / 3.0
        out = out * (2.0 / moment.clamp_min(1e-12)).unsqueeze(-1)
    return out

def accelerations(pos, vel, mass, h, pairs, rho0, sound_speed, gamma=7.0, viscosity=0.0, gravity=None, box=None, n_fluid=None, renormalise=True, wall_model="adami", viscous_order=2):
    """Full RHS: density summation + pressure + viscosity + gravity."""
    n = pos.shape[0]
    n_fluid = n if n_fluid is None else n_fluid
    rho = summation_density(pos, mass, h, pairs, box)
    pressure = (rho0 * sound_speed**2 / gamma) * ((rho / rho0)**gamma - 1.0)
    acc = pressure_acceleration(pos, mass, rho, pressure, h, pairs, box)
    acc = acc + viscous_acceleration(pos, vel, mass, rho, viscosity, h, pairs, box, renormalise=renormalise, order=viscous_order)
    if gravity is not None:
        g = torch.as_tensor(gravity, dtype=pos.dtype, device=pos.device).reshape(1, -1)
        acc[:n_fluid] = acc[:n_fluid] + g
    return acc, rho, pressure
