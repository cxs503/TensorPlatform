"""Optional mixture SST transport for the native polyhedral water/air solver."""

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from .native_sst3d import BETA_STAR, sst2003_closure
from .native_sst_wall3d import area_average_wall_cells, foundation12_blended_omega_wall


@dataclass(frozen=True)
class SSTInlet:
    k: float
    omega: float

    def __post_init__(self):
        if not np.isfinite([self.k, self.omega]).all() or min(self.k, self.omega) <= 0:
            raise ValueError("positive finite initial/inlet k and omega required")


class MixtureSST:
    def __init__(self, solver, inlet):
        self.inlet = inlet
        self.k = np.full(len(solver.V), inlet.k, dtype=float)
        self.omega = np.full(len(solver.V), inlet.omega, dtype=float)
        self.nu_t = self.k / self.omega
        walls = solver.walls
        if not len(walls) or min(solver.fluids.nu_air, solver.fluids.nu_water) <= 0:
            raise ValueError("SST needs a no-slip patch and two viscous fluids")
        # Nearest wall-face centre off the wall, projected distance in the
        # adjacent cells. Wall-cell contributions use actual polygon areas.
        centres = solver.mesh.cell_centers
        self.distance = cKDTree(solver.Cf[walls]).query(centres)[0]
        displacement = solver.Cf[walls] - centres[solver.o[walls]]
        self.wall_distance = np.einsum("ij,ij->i", displacement, solver.normal[walls])
        np.minimum.at(self.distance, solver.o[walls], self.wall_distance)

    def to_device(self, xp):
        for name in ("k", "omega", "nu_t", "distance", "wall_distance"):
            setattr(self, name, xp.asarray(getattr(self, name)))

    def predict(self, solver, rho, mu, mass_flux, dt):
        xp = solver.backend.xp
        nu = mu / rho
        grad_u = xp.stack(
            [
                solver.gradient(
                    solver.U[:, i],
                    solver.bc_velocity[:, i],
                    xp.concatenate((solver.walls, solver.inlets)),
                )
                for i in range(3)
            ],
            axis=1,
        )
        grad_k = solver.gradient(self.k, self.inlet.k, solver.inlets)
        grad_w = solver.gradient(self.omega, self.inlet.omega, solver.inlets)
        cl = sst2003_closure(
            self.k, self.omega, self.distance, nu, grad_u, grad_k, grad_w, rho=rho, xp=xp
        )
        walls = solver.walls
        owner = solver.o[walls]
        speed_gradient = (
            xp.linalg.norm(solver.U[owner] - solver.bc_velocity[walls], axis=1) / self.wall_distance
        )
        shear = cl["nu_t"] * (cl["strain_squared"] - 2 / 3 * cl["velocity_divergence"] ** 2)
        face = foundation12_blended_omega_wall(
            self.k[owner], self.wall_distance, nu[owner], speed_gradient, shear[owner], xp=xp
        )
        wall = area_average_wall_cells(
            owner, solver.area[walls], face["omega"], face["production"], xp=xp
        )
        ids = wall["cells"]
        k_production = cl["production_limited"].copy()
        k_production[ids] = (
            xp.minimum(wall["production"], cl["production_limit"][ids])
            - 2 / 3 * self.k[ids] * cl["velocity_divergence"][ids]
        )
        w_production = cl["omega_production"] + cl["cross_diffusion_source"]
        results = []
        for old, production, destruction, sigma, boundary, constraint in (
            (self.k, k_production, BETA_STAR * self.omega, cl["sigma_k"], self.inlet.k, None),
            (
                self.omega,
                w_production,
                cl["beta"] * self.omega,
                cl["sigma_omega"],
                self.inlet.omega,
                (ids, wall["omega"]),
            ),
        ):
            sink = destruction + xp.maximum(-production, 0) / old
            conductance = solver.tau * solver._face_scalar(mu + sigma * cl["mu_t"])
            value = solver._transport(
                old[:, None],
                mass_flux,
                conductance,
                solver.inlets,
                xp.full((len(solver.o) - solver.m, 1), boundary),
                dt,
                source=(rho * solver.V * xp.maximum(production, 0))[:, None],
                sink=rho * solver.V * sink,
                constraint=constraint,
            )[:, 0]
            if not xp.isfinite(value).all() or value.min() <= 0:
                raise RuntimeError("nonpositive or nonfinite mixture turbulence solution")
            results.append(value)
        # k-based log wall viscosity on the momentum diffusion face.
        yp = face["y_plus_k"]
        wall_ratio = xp.ones_like(yp)
        active = yp > 11.53
        wall_ratio[active] = 0.41 * yp[active] / xp.log(9.8 * yp[active])
        return results[0], results[1], cl["nu_t"], mu[owner] * wall_ratio, grad_u
