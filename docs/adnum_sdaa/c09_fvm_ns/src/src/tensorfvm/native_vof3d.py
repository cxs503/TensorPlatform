"""Transient two-fluid finite volumes on an imported 3-D polyhedral mesh.

Velocity and liquid fraction are cell averages. A variable-density projection
enforces continuity on face volume fluxes. Momentum uses the mass flux from
the same bounded VOF update. SI units; z is positive upwards. Atmospheric pressure anchors the reduced pressure
p - rho*g_z*(z - waterline), including isotropic turbulent stress with SST.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import sparse
from .vof_backend import vof_backend

from .openfoam_polymesh import PolyMesh, _face_data


@dataclass(frozen=True)
class FluidPair:
    rho_water: float = 1025.0
    rho_air: float = 1.225
    nu_water: float = 1.05e-6
    nu_air: float = 1.48e-5
    gravity: float = 9.81
    surface_tension: float = 0.0

    def __post_init__(self):
        values = (
            self.rho_water,
            self.rho_air,
            self.nu_water,
            self.nu_air,
            self.gravity,
            self.surface_tension,
        )
        if not np.isfinite(values).all() or min(values[:2]) <= 0 or min(values[2:]) < 0:
            raise ValueError("invalid density, kinematic viscosity or gravitational acceleration")


@dataclass(frozen=True)
class Boundary:
    """Bulk velocity and incoming fraction for an inlet or a flow-rate outlet."""

    kind: Literal["inlet", "flowOutlet", "atmosphere", "wall", "slip"]
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0)
    alpha: float = 0.0


def _dot(xp, a, b):
    return xp.einsum("ij,ij->i", a, b)


def _cell_sum(xp, cells, weights, minlength):
    # CuPy 13's bincount takes max(cells), including for an empty face list.
    if cells.size == 0:
        return xp.zeros(minlength, dtype=weights.dtype)
    return xp.bincount(cells, weights, minlength=minlength)


class PolyhedralVOF:
    """Bounded VOF advection, implicit momentum transport and pressure projection.

    The alpha scheme blends donor and compressive antidiffusive fluxes with
    cellwise FCT budgets. The pressure Laplacian uses the two-point
    over-relaxed coefficient. Optional terms include CSF capillary stress
    and two-equation mixture SST.
    """

    def __init__(
        self,
        mesh: PolyMesh,
        boundaries: dict[str, Boundary],
        *,
        initial_velocity=(0.0, 0.0, 0.0),
        waterline=0.0,
        fluids=FluidPair(),
        alpha=None,
        pressure_rtol=1e-9,
        compression=1.0,
        sst=None,
        momentum_scheme="upwind",
        backend="cpu",
    ):
        self.backend = vof_backend(backend)
        self.mesh = mesh
        self.cell_centers = mesh.cell_centers
        self.fluids = fluids
        self.waterline = float(waterline)
        if not np.isfinite(waterline) or not 0 < pressure_rtol < 1 or not 0 <= compression <= 2:
            raise ValueError("invalid waterline, pressure tolerance or interface compression")
        if momentum_scheme not in ("upwind", "limitedLinearUpwind"):
            raise ValueError("unknown momentum advection scheme")
        self.momentum_scheme = momentum_scheme
        self.rtol = pressure_rtol
        self.compression = compression
        self.o = mesh.owner
        self.m = mesh.n_internal_faces
        self.n = mesh.neighbour
        self.oi = mesh.owner[: self.m]
        self.V = mesh.cell_volumes
        self.S = mesh.face_area_vectors
        self.Cf = mesh.face_centers
        self.geom = _face_data(mesh)
        self.area = self.geom["area"]
        self.normal = self.S / self.area[:, None]
        self.w = 1.0 - self.geom["w"][: self.m]  # neighbour weight by distance
        self.tau = self.geom["orth"]
        self.gh = -fluids.gravity * (self.Cf[:, 2] - waterline)
        f = np.arange(mesh.n_faces)
        self.div = sparse.csr_matrix(
            (
                np.r_[np.ones(mesh.n_faces), -np.ones(self.m)],
                (np.r_[self.o, self.n], np.r_[f, f[: self.m]]),
            ),
            shape=(mesh.n_cells, mesh.n_faces),
        )
        self.unsigned = abs(self.div)
        self.bc_alpha = np.zeros(mesh.n_faces)
        self.bc_velocity = np.zeros((mesh.n_faces, 3))
        self.patches = []
        groups = {kind: [] for kind in ("inlet", "flowOutlet", "atmosphere", "wall", "slip")}
        if set(boundaries) != {p["name"] for p in mesh.patches}:
            raise ValueError("specify exactly one boundary condition for each named patch")
        for pg in mesh.patches:
            bc = boundaries[pg["name"]]
            if (
                bc.kind not in groups
                or not 0 <= bc.alpha <= 1
                or np.shape(bc.velocity) != (3,)
                or not np.isfinite(bc.velocity).all()
            ):
                raise ValueError(f"invalid data on {pg['name']}")
            ids = np.arange(pg["startFace"], pg["startFace"] + pg["nFaces"])
            groups[bc.kind].append(ids)
            if bc.kind == "flowOutlet" and ids.size:
                self.patches.append((ids, float(np.sum(self.S[ids] @ bc.velocity))))
            self.bc_alpha[ids] = bc.alpha
            self.bc_velocity[ids] = bc.velocity
        groups = {k: np.concatenate(v) if v else np.empty(0, int) for k, v in groups.items()}
        self.inlets = groups["inlet"]
        self.lids = groups["atmosphere"]
        self.walls = groups["wall"]
        self.impermeable = np.r_[self.walls, groups["slip"]]
        if not len(self.lids):
            raise ValueError("an atmospheric pressure reference patch is required")
        # Normal-flux least-squares reconstruction at cell centres.
        face_metric = self.normal[:, :, None] * self.S[:, None, :]
        self.inv_metric = np.linalg.inv(
            (self.unsigned @ face_metric.reshape(-1, 9)).reshape(-1, 3, 3)
        )
        self.alpha = np.array(
            mesh.cell_centers[:, 2] < waterline if alpha is None else alpha, dtype=float
        )
        if (
            self.alpha.shape != self.V.shape
            or not np.isfinite(self.alpha).all()
            or np.any((self.alpha < 0) | (self.alpha > 1))
        ):
            raise ValueError("alpha must be a bounded finite fraction for every mesh cell")
        self.U = np.broadcast_to(initial_velocity, (mesh.n_cells, 3)).astype(float).copy()
        if not np.isfinite(self.U).all():
            raise ValueError("velocity must be finite")
        self.p = np.zeros(mesh.n_cells)
        self.time = 0.0
        self.iterations = 0
        self.alpha_initial_volume = float(self.V @ self.alpha)
        self.alpha_boundary_volume = 0.0
        self.sst = None
        if sst is not None:
            from .vof_sst3d import MixtureSST

            self.sst = MixtureSST(self, sst)
        self.capillary_dt = (
            np.sqrt(
                (fluids.rho_water + fluids.rho_air)
                * self.V.min()
                / (2 * np.pi * fluids.surface_tension)
            )
            if fluids.surface_tension
            else np.inf
        )
        if self.backend.name == "cuda":
            # Polyhedral moments and wall distances are computed once on host.
            xp = self.backend.xp
            for name in (
                "cell_centers",
                "o",
                "n",
                "oi",
                "V",
                "S",
                "Cf",
                "area",
                "normal",
                "w",
                "tau",
                "gh",
                "bc_alpha",
                "bc_velocity",
                "inlets",
                "lids",
                "walls",
                "impermeable",
                "inv_metric",
                "alpha",
                "U",
                "p",
            ):
                setattr(self, name, xp.asarray(getattr(self, name)))
            self.div = self.backend.sparse.csr_matrix(self.div)
            self.unsigned = abs(self.div)
            self.patches = [(xp.asarray(ids), wanted) for ids, wanted in self.patches]
            if self.sst is not None:
                self.sst.to_device(xp)
        self.rho = self._density(self.alpha)
        self.flux, self.U, _, _, _ = self._project(self.U, self.rho, 1.0, with_gravity=False)

    def _density(self, alpha):
        return self.fluids.rho_air + (self.fluids.rho_water - self.fluids.rho_air) * alpha

    def _face_scalar(self, a):
        values = a[self.o].copy()
        values[: self.m] += self.w * (a[self.n] - a[self.oi])
        return values

    def gradient(self, value, boundary_value=None, prescribed=()):
        xp = self.backend.xp
        face = self._face_scalar(value)
        if len(prescribed):
            boundary_value = xp.broadcast_to(xp.asarray(boundary_value), face.shape)
            face[prescribed] = boundary_value[prescribed]
        return (self.div @ (face[:, None] * self.S)) / self.V[:, None]

    def _capillary_jump(self, alpha):
        xp = self.backend.xp
        gradient = self.gradient(alpha, self.bc_alpha, self.inlets)
        gf = xp.column_stack([self._face_scalar(g) for g in gradient.T])
        normal = gf / (xp.linalg.norm(gf, axis=1)[:, None] + 1e-8 / xp.cbrt(self.V.mean()))
        curvature = -(self.div @ _dot(xp, normal, self.S)) / self.V
        return (
            self.fluids.surface_tension
            * self._face_scalar(curvature)[: self.m]
            * (alpha[self.n] - alpha[self.oi])
        )

    def _advect_alpha(self, dt):
        xp = self.backend.xp
        a, q, m = self.alpha, self.flux, self.m
        up = a[self.o].copy()
        up[:m] = xp.where(q[:m] >= 0, a[self.oi], a[self.n])
        up[m:] = xp.where(q[m:] >= 0, up[m:], self.bc_alpha[m:])
        donor = q * up
        low = a - dt * (self.div @ donor) / self.V
        af = self._face_scalar(a)
        grad = (self.div @ (af[:, None] * self.S)) / self.V[:, None]
        ng = grad[self.oi] + grad[self.n]
        align = _dot(xp, ng, self.normal[:m]) / xp.maximum(xp.linalg.norm(ng, axis=1), 1e-24)
        anti = xp.zeros_like(q)
        anti[:m] = (
            q[:m] * (af[:m] - up[:m])
            + self.compression * abs(q[:m]) * af[:m] * (1.0 - af[:m]) * align
        )
        # Each internal correction debits one adjacent cell and credits the other.
        pos = xp.maximum(anti[:m], 0.0)
        neg = xp.maximum(-anti[:m], 0.0)

        def sums(owner_part, neighbour_part):
            return _cell_sum(xp, self.oi, owner_part, minlength=len(a)) + _cell_sum(
                xp, self.n, neighbour_part, minlength=len(a)
            )

        receive = xp.minimum(
            1.0, xp.maximum(0.0, 1.0 - low) * self.V / xp.maximum(dt * sums(neg, pos), 1e-100)
        )
        give = xp.minimum(
            1.0, xp.maximum(0.0, low) * self.V / xp.maximum(dt * sums(pos, neg), 1e-100)
        )
        anti[:m] *= xp.where(
            anti[:m] >= 0,
            xp.minimum(give[self.oi], receive[self.n]),
            xp.minimum(receive[self.oi], give[self.n]),
        )
        qa = donor + anti
        return a - dt * (self.div @ qa) / self.V, qa

    def _project(self, predicted, rho, dt, *, with_gravity, alpha=None):
        xp = self.backend.xp
        m, S = self.m, self.S
        q = _dot(xp, predicted[self.o], S)
        q[:m] += self.w * _dot(xp, predicted[self.n] - predicted[self.oi], S[:m])
        interp_flux = q.copy()
        q[self.impermeable] = 0.0
        q[self.inlets] = _dot(xp, self.bc_velocity[self.inlets], S[self.inlets])
        for ids, wanted in self.patches:
            q[ids] += self.area[ids] * ((wanted - q[ids].sum()) / self.area[ids].sum())
        coeff = self.tau / self._face_scalar(rho)
        if with_gravity:
            q[:m] -= dt * coeff[:m] * self.gh[:m] * (rho[self.n] - rho[self.oi])
            if self.fluids.surface_tension:
                q[:m] += dt * coeff[:m] * self._capillary_jump(alpha)
        diagonal = (
            _cell_sum(xp, self.oi, coeff[:m], minlength=len(rho))
            + _cell_sum(xp, self.n, coeff[:m], minlength=len(rho))
            + _cell_sum(xp, self.o[self.lids], coeff[self.lids], minlength=len(rho))
        )
        cells = xp.arange(len(rho))
        A = self.backend.sparse.csr_matrix(
            (
                xp.concatenate((diagonal, -coeff[:m], -coeff[:m])),
                (
                    xp.concatenate((cells, self.oi, self.n)),
                    xp.concatenate((cells, self.n, self.oi)),
                ),
            ),
            shape=(len(rho), len(rho)),
        )
        rhs = -(self.div @ q) / dt
        p, info = self.backend.pressure(
            A, rhs, diagonal, self.p if with_gravity else None, self.rtol
        )
        if info:
            raise RuntimeError(f"3-D VOF pressure projection failed (CG info {info})")
        q[:m] -= dt * coeff[:m] * (p[self.n] - p[self.oi])
        q[self.lids] += dt * coeff[self.lids] * p[self.o[self.lids]]
        residual_flux = (q - interp_flux)[:, None] * self.normal
        U = predicted + xp.einsum("ijk,ik->ij", self.inv_metric, self.unsigned @ residual_flux)
        return (
            q,
            U,
            p,
            float(xp.max(abs(self.div @ q) / self.V)),
            float(xp.linalg.norm(rhs - A @ p)),
        )

    def _momentum_correction(self, mass_flux, gradient):
        """Conservative deferred linear-upwind correction on internal faces.

        Reconstruct from the upwind gradient and restrict each face component
        to the interval spanned by its two adjacent cells.
        """
        xp = self.backend.xp
        flux = mass_flux[: self.m]
        upstream = xp.where(flux >= 0.0, self.oi, self.n)
        downstream = xp.where(flux >= 0.0, self.n, self.oi)
        displacement = self.Cf[: self.m] - self.cell_centers[upstream]
        extrapolation = xp.einsum("fij,fj->fi", gradient[upstream], displacement)
        difference = self.U[downstream] - self.U[upstream]
        increment = xp.clip(extrapolation, xp.minimum(difference, 0.0), xp.maximum(difference, 0.0))
        correction = xp.zeros_like(self.S)
        correction[: self.m] = flux[:, None] * increment
        return -(self.div @ correction)

    def _transport(
        self,
        old,
        mass_flux,
        conductance,
        prescribed,
        boundary_data,
        dt,
        *,
        source=0.0,
        sink=0.0,
        constraint=None,
    ):
        """Implicit upwind transport after subtracting the discrete mass equation."""
        xp = self.backend.xp
        m = self.m
        from_neighbour = xp.maximum(-mass_flux[:m], 0.0) + conductance[:m]
        from_owner = xp.maximum(mass_flux[:m], 0.0) + conductance[:m]
        boundary = xp.maximum(-mass_flux[m:], 0.0)
        boundary[prescribed - m] += conductance[prescribed]
        storage = self.V * self.rho / dt
        size = len(storage)
        diagonal = (
            storage
            + sink
            + _cell_sum(xp, self.oi, from_neighbour, minlength=size)
            + _cell_sum(xp, self.n, from_owner, minlength=size)
            + _cell_sum(xp, self.o[m:], boundary, minlength=size)
        )
        rhs = storage[:, None] * old + source
        for axis in range(old.shape[1]):
            rhs[:, axis] += _cell_sum(
                xp, self.o[m:], boundary * boundary_data[:, axis], minlength=size
            )
        if constraint is not None:
            ids, values = constraint
            fixed = xp.zeros(size, dtype=bool)
            fixed[ids] = True
            from_neighbour[fixed[self.oi]] = 0
            from_owner[fixed[self.n]] = 0
            rhs[ids, 0] = values * diagonal[ids]
        off = self.backend.sparse.csr_matrix(
            (
                xp.concatenate((from_neighbour, from_owner)),
                (xp.concatenate((self.oi, self.n)), xp.concatenate((self.n, self.oi))),
            ),
            shape=(size, size),
        )
        rhs /= diagonal[:, None]
        matrix = (
            self.backend.sparse.eye(size, format="csr")
            - off.multiply((1 / diagonal)[:, None]).tocsr()
        )
        updated = xp.empty_like(rhs)
        for axis in range(old.shape[1]):
            updated[:, axis], info = self.backend.transport(matrix, rhs[:, axis], old[:, axis])
            if info:
                raise RuntimeError(f"momentum transport did not converge (info {info})")
        return updated

    def stable_dt(self, cfl=0.42):
        xp = self.backend.xp
        if not 0 < cfl <= 1:
            raise ValueError("cfl must lie in (0,1]")
        outgoing = 0.5 * (self.unsigned @ abs(self.flux) + self.div @ self.flux)
        diffusion = self.unsigned @ self.tau * max(self.fluids.nu_water, self.fluids.nu_air)
        return float(
            cfl * min(self.capillary_dt, 1 / max(1e-30, xp.max((outgoing + diffusion) / self.V)))
        )

    def step(self, dt):
        xp = self.backend.xp
        if not np.isfinite(dt) or dt <= 0 or dt > self.stable_dt(1.0) * (1.0 + 1e-10):
            raise ValueError("dt must satisfy the explicit finite-volume stability limit")
        a, qa = self._advect_alpha(dt)
        if not xp.isfinite(a).all() or a.min() < -1e-7 or a.max() > 1.0 + 1e-7:
            raise RuntimeError(f"unbounded liquid fraction: {a.min()}, {a.max()}")
        rho = self._density(a)
        mass_flux = (
            self.fluids.rho_air * self.flux + (self.fluids.rho_water - self.fluids.rho_air) * qa
        )
        mu = (
            a * self.fluids.rho_water * self.fluids.nu_water
            + (1 - a) * self.fluids.rho_air * self.fluids.nu_air
        )
        stress_source = 0.0
        if self.sst is not None:
            k, omega, nut, wall_mu, grad_u = self.sst.predict(self, rho, mu, mass_flux, dt)
            mu = mu + rho * nut
            # Transposed and isotropic-gradient terms in the deviatoric stress.
            # The isotropic k stress is absorbed in the projected pressure.
            left = xp.swapaxes(grad_u, 1, 2).copy()
            left -= (2 / 3 * xp.trace(left, axis1=1, axis2=2))[:, None, None] * xp.eye(3)
            extra = xp.zeros_like(self.S)
            for axis in range(3):
                traction = xp.column_stack([self._face_scalar(mu * g) for g in left[:, axis, :].T])
                extra[:, axis] = _dot(xp, traction, self.S)
            extra[self.m :] = 0.0  # prescribed wall traction and open/symmetry boundaries
            stress_source = self.div @ extra
        conductance = self.tau * self._face_scalar(mu)
        if self.sst is not None:
            conductance[self.walls] = self.tau[self.walls] * wall_mu
        if self.momentum_scheme == "limitedLinearUpwind":
            if self.sst is None:
                grad_u = xp.stack(
                    [
                        self.gradient(
                            self.U[:, i],
                            self.bc_velocity[:, i],
                            xp.concatenate((self.walls, self.inlets)),
                        )
                        for i in range(3)
                    ],
                    axis=1,
                )
            stress_source = stress_source + self._momentum_correction(mass_flux, grad_u)
        predicted = self._transport(
            self.U,
            mass_flux,
            conductance,
            xp.concatenate((self.walls, self.inlets)),
            self.bc_velocity[self.m :],
            dt,
            source=stress_source,
        )
        q, U, p, div_error, residual = self._project(predicted, rho, dt, with_gravity=True, alpha=a)
        if not xp.isfinite(U).all() or not xp.isfinite(p).all():
            raise RuntimeError("non-finite momentum/pressure field")
        self.flux, self.U, self.p, self.rho, self.alpha = q, U, p, rho, a
        if self.sst is not None:
            self.sst.k, self.sst.omega, self.sst.nu_t = k, omega, nut
        self.time += dt
        self.iterations += 1
        self.alpha_boundary_volume += dt * float(qa[self.m :].sum())
        water = float(self.V @ a)
        return dict(
            time=self.time,
            dt=dt,
            water_volume=water,
            alpha_min=float(a.min()),
            alpha_max=float(a.max()),
            max_divergence=div_error,
            pressure_residual=residual,
            water_budget=water - self.alpha_initial_volume + self.alpha_boundary_volume,
        )
