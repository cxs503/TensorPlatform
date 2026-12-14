"""Conservative transfers between a parent MAC velocity and a uniform refined grid."""
from dataclasses import dataclass

import numpy as np


def prolong_velocity(u, v, ratio):
    """Evaluate the parent-cell RT0 velocity on the refined faces."""
    def component(faces):
        pos = np.arange((faces.shape[1] - 1) * ratio + 1)
        index, remainder = np.divmod(pos, ratio)
        weight = remainder / ratio
        right = np.minimum(index + 1, faces.shape[1] - 1)
        return np.repeat((1. - weight) * faces[:, index] + weight * faces[:, right], ratio, axis=0)

    return component(u), component(v.T).T


@dataclass(frozen=True)
class RefinedVelocityState:
    """Previously accepted full-grid MAC velocities on the pressure grid."""
    u: np.ndarray
    v: np.ndarray

    def rebase(self, u, v, ratio):
        """Replace the previous parent fluxes with a predictor, preserving fine velocity detail."""
        ny, nx = u.shape[0], v.shape[1]
        if self.u.shape != (ny * ratio, nx * ratio + 1) or self.v.shape != (ny * ratio + 1, nx * ratio):
            raise ValueError("refined velocity state must match the pressure grid")
        if not (np.isfinite(self.u).all() and np.isfinite(self.v).all()):
            raise ValueError("refined velocity state must be finite")
        if self.u[:, [0, -1]].any() or self.v[[0, -1], :].any():
            raise ValueError("refined normal wall velocity must be zero")
        previous_u = self.u[:, ::ratio].reshape(ny, ratio, nx + 1).mean(axis=1)
        previous_v = self.v[::ratio, :].reshape(ny + 1, nx, ratio).mean(axis=2)
        change_u, change_v = prolong_velocity(u - previous_u, v - previous_v, ratio)
        return self.u + change_u, self.v + change_v
