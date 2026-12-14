"""Sparse implicit Crank--Nicolson for the existing periodic modal Burgers DG.

Smooth pre-shock CPU/FP64 reference. All derivative backends use the same
Rusanov RHS, residual, sparse direct linear solve and Newton stopping rule.
The AD and FD backends use stencil coloring, never a global dense Jacobian.
"""
from __future__ import annotations

import math
import time

import numpy as np
import torch
from torch.func import jvp, vmap

from .burgers_1d import AMPLITUDE, _operators, _rhs, initial_profile

__all__ = ["BurgersImplicitOperator", "solve_burgers_implicit"]


class BurgersImplicitOperator:
    """CPU FP64 periodic nearest-neighbor DG operator and sparse linearization."""

    def __init__(self, ncells: int, degree: int = 2):
        if ncells < 3 or degree not in (0, 1, 2, 3):
            raise ValueError("require ncells >= 3 and degree in [0,3]")
        self.n, self.m, self.h = ncells, degree + 1, 1 / ncells
        self.nodes, self.w, self.phi, self.dphi, self.left, self.right = _operators(
            degree, torch.device("cpu"), torch.float64
        )
        self.scale = (2 * torch.arange(self.m, dtype=torch.float64) + 1) / self.h
        cells = np.arange(ncells)
        self.neighbors = np.stack(((cells - 1) % ncells, cells, (cells + 1) % ncells), axis=1)
        colors = np.full(ncells, -1, dtype=int)
        for i in range(ncells):
            used = {colors[(i + j) % ncells] for j in (-2, -1, 1, 2)}
            colors[i] = next(k for k in range(5) if k not in used)
        if np.any(np.diff(np.sort(colors[self.neighbors], axis=1), axis=1) == 0):
            raise RuntimeError("invalid coloring")
        modes = np.arange(self.m)
        self.ncolors = int(colors.max()) + 1
        self.colors = colors
        self._seeds = None
        self.seed_indices = torch.from_numpy(colors[self.neighbors, None] * self.m + modes)
        self.cell_indices = torch.arange(ncells)[:, None, None]
        self._rows = self._cols = None

    def _ensure_sparse_indices(self):
        if self._rows is None:
            cells, modes = np.arange(self.n), np.arange(self.m)
            shape = (self.n, 3, self.m, self.m)
            self._rows = np.broadcast_to((cells[:, None] * self.m + modes)[:, None, :, None],
                                         shape).reshape(-1)
            self._cols = np.broadcast_to((self.neighbors[:, :, None] * self.m + modes)[:, :, None, :],
                                         shape).reshape(-1)

    @property
    def rows(self):
        self._ensure_sparse_indices()
        return self._rows

    @property
    def cols(self):
        self._ensure_sparse_indices()
        return self._cols

    def _colored_seeds(self):
        if self._seeds is None:
            self._seeds = torch.zeros((self.ncolors * self.m, self.n, self.m), dtype=torch.float64)
            for j in range(self.m):
                self._seeds[self.colors * self.m + j, np.arange(self.n), j] = 1
        return self._seeds

    def rhs(self, u):
        """The existing DG spatial operator; no alternative discretization."""
        return _rhs(u, self.h, self.w, self.phi, self.dphi, self.left, self.right)

    def _analytic(self, u, *, diagonal_only=False):
        a = u @ self.right
        b = torch.roll(u @ self.left, -1, 0)
        alpha = torch.maximum(a.abs(), b.abs())
        # Same active-branch convention as torch.maximum/abs at ties.
        da = torch.where(a.abs() > b.abs(), 1., torch.where(a.abs() == b.abs(), .5, 0.)) * a.sign()
        db = torch.where(b.abs() > a.abs(), 1., torch.where(a.abs() == b.abs(), .5, 0.)) * b.sign()
        fa = .5 * (a + alpha - (b - a) * da)
        fb = .5 * (b - alpha - (b - a) * db)
        vol = torch.einsum("cq,q,qk,ql->ckl", u @ self.phi.T, self.w, self.dphi, self.phi)
        ll = torch.outer(self.left, self.left)
        rr = torch.outer(self.right, self.right)
        center = vol - fa[:, None, None] * rr + torch.roll(fb, 1, 0)[:, None, None] * ll
        if diagonal_only:
            return center * self.scale[None, :, None]
        lr = torch.outer(self.left, self.right)
        rl = torch.outer(self.right, self.left)
        left = torch.roll(fa, 1, 0)[:, None, None] * lr
        right = -fb[:, None, None] * rl
        return torch.stack((left, center, right), 1) * self.scale[None, None, :, None]

    def jacobian(self, u, *, backend="analytic", fd_step=1e-6):
        """Return sparse CSR d(rhs)/du. FD and AD share the colored seed pattern."""
        from scipy.sparse import coo_matrix

        if u.shape != (self.n, self.m) or u.dtype != torch.float64 or u.device.type != "cpu":
            raise ValueError("expected CPU FP64 modal coefficients")
        if backend == "analytic":
            blocks = self._analytic(u)
        else:
            if backend == "fd":
                if not math.isfinite(fd_step) or fd_step <= 0:
                    raise ValueError("positive finite fd_step required")
                eps = fd_step * max(1., float(u.abs().max()))
                actions = vmap(lambda s: (self.rhs(u + eps*s) - self.rhs(u - eps*s))/(2*eps))(self._colored_seeds())
            elif backend == "ad":
                actions = vmap(lambda s: jvp(self.rhs, (u,), (s,))[1])(self._colored_seeds())
            else:
                raise ValueError("backend must be analytic, fd or ad")
            blocks = actions[self.seed_indices, self.cell_indices, :].transpose(-1, -2)
        n = self.n * self.m
        return coo_matrix((blocks.detach().numpy().reshape(-1), (self.rows, self.cols)),
                          shape=(n, n)).tocsr()


def solve_burgers_implicit(ncells=32, degree=2, final_time=.1, nsteps=64, *,
                           derivative_backend="analytic", tolerance=1e-11, max_iterations=15,
                           linear_backend="direct"):
    """Crank--Nicolson with fixed time steps and fail-closed Newton iterations.

    CPU FP64 reference with sparse-direct or matrix-free GMRES corrections,
    not a shock-capturing solver. The
    initial sine profile is the same as solve_burgers. SciPy is required.
    """
    from scipy.sparse import eye
    from scipy.sparse.linalg import spsolve

    if not (0 < final_time < 1 / (2 * math.pi * AMPLITUDE)) or nsteps < 1:
        raise ValueError("positive pre-shock time and nsteps required")
    if not math.isfinite(tolerance) or tolerance <= 0 or max_iterations < 1:
        raise ValueError("invalid Newton controls")
    if derivative_backend not in {"analytic", "fd", "ad"}:
        raise ValueError("invalid derivative_backend")
    if linear_backend not in {"direct", "matrixfree"}:
        raise ValueError("invalid linear_backend")
    from .burgers_matrixfree import matrixfree_correction
    krylov_iterations = 0
    op = BurgersImplicitOperator(ncells, degree)
    x = (torch.arange(ncells, dtype=torch.float64) + .5) * op.h
    initial = initial_profile(x[:, None] + .5 * op.h * op.nodes[None])
    u = ((initial * op.w) @ op.phi) * (op.scale * op.h / 2)
    mass0 = float(u[:, 0].mean())
    dt = final_time / nsteps
    I = eye(ncells * op.m, format="csr") if linear_backend == "direct" else None
    histories, jac_time, linear_time = [], 0., 0.
    for step in range(nsteps):
        previous = u.clone()
        old_rhs = op.rhs(previous)
        candidate = previous.clone()
        hist = []

        def residual(y):
            return y - previous - .5 * dt * (op.rhs(y) + old_rhs)

        for it in range(max_iterations + 1):
            r = residual(candidate)
            rn = float(r.abs().max())
            hist.append(rn)
            if rn <= tolerance:
                break
            if it == max_iterations or not math.isfinite(rn):
                raise RuntimeError(f"Newton failed at step {step}, residual {rn}")
            t = time.perf_counter()
            if linear_backend == "direct":
                J = I - .5 * dt * op.jacobian(candidate, backend=derivative_backend)
                jac_time += time.perf_counter() - t
                t = time.perf_counter()
                du = torch.from_numpy(spsolve(J, -r.numpy().reshape(-1))).reshape_as(candidate)
            else:
                du, count, _ = matrixfree_correction(op, candidate, r, dt,
                                                     backend=derivative_backend)
                krylov_iterations += count
            linear_time += time.perf_counter() - t
            for ls in range(12):
                trial = candidate + (0.5**ls) * du
                if float(residual(trial).abs().max()) < rn:
                    candidate = trial
                    break
            else:
                raise RuntimeError(f"Newton line search failed at step {step}")
        u = candidate
        histories.append(hist)
    return x, u, {"ncells": ncells, "degree": degree, "final_time": final_time,
                  "derivative_backend": derivative_backend, "linear_backend": linear_backend,
                  "krylov_iterations": krylov_iterations, "steps": nsteps,
                  "dt": dt, "dt_last": dt, "dt_mean": dt, "corrections": sum(len(h)-1 for h in histories),
                  "max_final_residual": max(h[-1] for h in histories),
                  "mass_drift": abs(float(u[:, 0].mean()) - mass0),
                  "jacobian_seconds": jac_time, "linear_seconds": linear_time,
                  "histories": histories, "colors": op.ncolors,
                  "jacobian_structural_nnz": ncells * 3 * op.m**2,
                  "assembled_jacobian_nnz": ncells * 3 * op.m**2 if linear_backend == "direct" else 0}
