"""Integration builder: TensorLBM differentiable BGK rollout, dLoss/dtau.

12-step collide->stream rollout of a decaying shear wave on a 32x32 d2q9
grid (CPU, fp64 -- trap 5: fp32 rollouts accumulate rounding noise and the
FD comparison degrades to ~1e-2). Loss: mean squared deviation of the
streamwise velocity from the analytic decay envelope. Parameter: the scalar
relaxation time tau.
"""

from __future__ import annotations

import math

import torch


def build():
    from tensorlbm.d2q9 import equilibrium, macroscopic
    from tensorlbm.solver import collide_bgk, stream

    n, steps, tau0, u0 = 32, 12, 0.8, 0.05
    k = 2.0 * math.pi / n
    nu = (tau0 - 0.5) / 3.0
    dtype = torch.float64
    y, _x = torch.meshgrid(torch.arange(n, dtype=dtype),
                           torch.arange(n, dtype=dtype), indexing="ij")
    ux_target = u0 * torch.sin(k * y) * math.exp(-nu * k * k * steps)

    def J(tau_vec):
        tau = tau_vec.reshape(-1)[0]
        ux0 = u0 * torch.sin(k * y)
        f = equilibrium(torch.ones_like(ux0), ux0, torch.zeros_like(ux0))
        for _ in range(steps):
            f = collide_bgk(stream(f), tau)
        _rho, ux, _uy = macroscopic(f)
        return ((ux - ux_target) ** 2).mean()

    x0 = torch.tensor([tau0], dtype=dtype)
    return J, x0, {
        "repo": "TensorLBM",
        "module": "tensorlbm.solver (eager differentiable path)",
        "n": n, "steps": steps, "tau0": tau0, "u0": u0,
        "setup": "12-step BGK d2q9 shear-wave rollout, CPU fp64",
    }
