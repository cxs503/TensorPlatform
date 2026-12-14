#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C08 pure-torch, device-agnostic math (m32152, adnum-sdaa-b1-c07-c08-r3).

Periodic 1D modal Burgers DG (degree 2, m=3 modes), Rusanov interface flux.
Bit-for-bit replica of the pinned source (TensorDG @
2aed01c092f0e8d1a1e3970128f74f999c900822, tensordg/burgers_1d.py::_rhs and
tensordg/burgers_implicit.py::BurgersImplicitOperator._analytic).

The quadrature/basis data (nodes, weights, phi, dphi, phi_left, phi_right)
are computed ONCE on CPU (numpy leggauss) and moved to the target device --
this is setup, never inside a timed region. All timed math is pure torch.
"""
from __future__ import annotations

import math

import numpy as np
import torch
from torch.func import jacrev, vmap, vjp

AMPLITUDE = 0.8
MEAN = 0.0


def _operators_cpu(degree: int):
    """Quadrature + basis data on CPU FP64 (one-time setup)."""
    nq = max(2 * degree + 3, 4)
    nodes_np, weights_np = np.polynomial.legendre.leggauss(nq)
    values, derivatives = [], []
    for k in range(degree + 1):
        p = np.zeros(k + 1)
        p[-1] = 1.0
        dp = np.polynomial.legendre.legder(p)
        values.append(np.polynomial.legendre.legval(nodes_np, p))
        derivatives.append(np.polynomial.legendre.legval(nodes_np, dp)
                           if len(dp) else np.zeros_like(nodes_np))
    phi = torch.tensor(np.stack(values, axis=1), dtype=torch.float64)      # (nq, m)
    dphi = torch.tensor(np.stack(derivatives, axis=1), dtype=torch.float64)
    w = torch.tensor(weights_np, dtype=torch.float64)
    nodes = torch.tensor(nodes_np, dtype=torch.float64)
    phi_left = torch.tensor([(-1.0) ** k for k in range(degree + 1)],
                            dtype=torch.float64)
    phi_right = torch.ones(degree + 1, dtype=torch.float64)
    return nodes, w, phi, dphi, phi_left, phi_right


def _cell_colors(ncells: int):
    """Greedy 5-coloring of the periodic cell graph (neighbors +-1, +-2),
    identical to the source BurgersImplicitOperator.__init__."""
    colors = np.full(ncells, -1, dtype=int)
    for i in range(ncells):
        used = {colors[(i + j) % ncells] for j in (-2, -1, 1, 2)}
        colors[i] = next(k for k in range(5) if k not in used)
    return colors


class C08Op:
    """Device-agnostic DG operator + Jacobian arms."""

    def __init__(self, ncells: int, degree: int = 2, dtype=torch.float64,
                 device="cpu"):
        self.n, self.m, self.h = ncells, degree + 1, 1.0 / ncells
        nodes, w, phi, dphi, pl, pr = _operators_cpu(degree)
        self.nodes = nodes.to(dtype=dtype, device=device)
        self.w = w.to(dtype=dtype, device=device)
        self.phi = phi.to(dtype=dtype, device=device)
        self.dphi = dphi.to(dtype=dtype, device=device)
        self.left = pl.to(dtype=dtype, device=device)
        self.right = pr.to(dtype=dtype, device=device)
        self.scale = ((2 * torch.arange(self.m, dtype=dtype, device=device) + 1)
                      / self.h)
        cells = np.arange(ncells)
        self.neighbors = np.stack(((cells - 1) % ncells, cells,
                                   (cells + 1) % ncells), axis=1)
        colors = _cell_colors(ncells)
        self.ncolors = int(colors.max()) + 1
        self.colors = colors
        modes = np.arange(self.m)
        # index tensors live on the target device (acts from vmap is on-device;
        # indexing an on-device tensor requires on-device index tensors)
        self.seed_indices = torch.from_numpy(
            colors[self.neighbors, None] * self.m + modes).to(device)  # (n,3,m)
        self.cell_indices = torch.arange(ncells, device=device)[:, None, None]
        self.row_seed = torch.from_numpy(
            colors[:, None] * self.m + modes[None, :]).to(device)      # (n,m)

    # ---- A0: forward DG spatial operator (source _rhs, vectorized loop) ----
    def rhs(self, u):
        atq = u @ self.phi.T
        pf = 0.5 * atq ** 2
        vol = torch.einsum("cq,q,qk->ck", pf, self.w, self.dphi)
        rt = u @ self.right
        lt = u @ self.left
        nl = torch.roll(lt, -1, 0)
        alpha = torch.maximum(rt.abs(), nl.abs())
        fr = 0.25 * (rt ** 2 + nl ** 2) - 0.5 * alpha * (nl - rt)
        fl = torch.roll(fr, 1, 0)
        # vectorize the source's `for k in range(m)` loop via broadcasting
        vol_t = vol                                   # (n, m)
        fr_b = fr[:, None]                            # (n, 1)
        fl_b = fl[:, None]
        pr_b = self.right[None, :]                     # (1, m)
        pl_b = self.left[None, :]
        out = (self.scale[None, :] * (vol_t - fr_b * pr_b + fl_b * pl_b))
        return out

    # ---- A1_opt: analytic Jacobian blocks (source _analytic) ----
    def analytic_blocks(self, u):
        a = u @ self.right
        b = torch.roll(u @ self.left, -1, 0)
        alpha = torch.maximum(a.abs(), b.abs())
        da = torch.where(a.abs() > b.abs(), 1.,
                         torch.where(a.abs() == b.abs(), .5, 0.)) * a.sign()
        db = torch.where(b.abs() > a.abs(), 1.,
                         torch.where(b.abs() == a.abs(), .5, 0.)) * b.sign()
        fa = .5 * (a + alpha - (b - a) * da)
        fb = .5 * (b - alpha - (b - a) * db)
        vol = torch.einsum("cq,q,qk,ql->ckl", u @ self.phi.T, self.w,
                           self.dphi, self.phi)
        lr = torch.outer(self.left, self.right)
        rl = torch.outer(self.right, self.left)
        ll = torch.outer(self.left, self.left)
        rr = torch.outer(self.right, self.right)
        left = torch.roll(fa, 1, 0)[:, None, None] * lr
        center = vol - fa[:, None, None] * rr + torch.roll(fb, 1, 0)[:, None, None] * ll
        right = -fb[:, None, None] * rl
        return torch.stack((left, center, right), 1) * self.scale[None, None, :, None]

    def _colored_seeds(self):
        n, m = self.n, self.m
        seeds = torch.zeros((self.ncolors * m, n, m),
                            dtype=self.w.dtype, device=self.w.device)
        ar = torch.arange(n, device=self.w.device)
        ct = torch.from_numpy(self.colors).to(self.w.device)
        for j in range(m):
            seeds[ct * m + j, ar, j] = 1.0
        return seeds

    # ---- A2: central FD, colored seeds -> blocks (source JVP recovery) ----
    def fd_blocks(self, u, fd_step=1e-6):
        seeds = self._colored_seeds()
        eps = fd_step * max(1.0, float(u.abs().max()))
        acts = vmap(lambda s: (self.rhs(u + eps * s) - self.rhs(u - eps * s))
                    / (2 * eps))(seeds)                       # (S, n, m) = J s_j
        blocks = acts[self.seed_indices, self.cell_indices, :].transpose(-1, -2)
        return blocks                                          # (n,3,m,m)

    # ---- A4: structured AD, colored VJPs -> blocks (reverse mode) ----
    def vjp_blocks(self, u):
        seeds = self._colored_seeds()
        acts = vmap(lambda s: vjp(self.rhs, u)[1](s)[0])(seeds)  # (S,n,m)=J^T s_j
        n, m = self.n, self.m
        i_idx = torch.arange(n, device=u.device)[:, None, None, None]
        b_idx = torch.arange(3, device=u.device)[None, :, None, None]
        k_idx = torch.arange(m, device=u.device)[None, None, :, None]
        l_idx = torch.arange(m, device=u.device)[None, None, None, :]
        seed_i = self.row_seed[i_idx, k_idx]          # (n,1,m,1)->(n,3,m,m)
        cell_i = torch.from_numpy(self.neighbors).to(u.device)[i_idx, b_idx]
        blocks = acts[seed_i, cell_i, l_idx]          # (n,3,m,m)
        return blocks

    # ---- A5: SDAA-optimized structured AD (fused rhs graph, batched VJP) ----
    def vjp_blocks_opt(self, u):
        seeds = self._colored_seeds()

        def rhs_opt(uu):
            atq = uu @ self.phi.T
            pf = 0.5 * atq ** 2
            vol = torch.einsum("cq,q,qk->ck", pf, self.w, self.dphi)
            rt = uu @ self.right
            lt = uu @ self.left
            nl = torch.roll(lt, -1, 0)
            alpha = torch.maximum(rt.abs(), nl.abs())
            fr = 0.25 * (rt ** 2 + nl ** 2) - 0.5 * alpha * (nl - rt)
            fl = torch.roll(fr, 1, 0)
            return self.scale[None, :] * (vol - fr[:, None] * self.right[None, :]
                                         + fl[:, None] * self.left[None, :])

        def one_vjp(s):
            return vjp(rhs_opt, u)[1](s)[0]

        acts = vmap(one_vjp)(seeds)
        n, m = self.n, self.m
        i_idx = torch.arange(n, device=u.device)[:, None, None, None]
        b_idx = torch.arange(3, device=u.device)[None, :, None, None]
        k_idx = torch.arange(m, device=u.device)[None, None, :, None]
        l_idx = torch.arange(m, device=u.device)[None, None, None, :]
        seed_i = self.row_seed[i_idx, k_idx]
        cell_i = torch.from_numpy(self.neighbors).to(u.device)[i_idx, b_idx]
        return acts[seed_i, cell_i, l_idx]

    # ---- A3: native autograd, full dense Jacobian ----
    def jacrev_full(self, u):
        return jacrev(self.rhs)(u)

    # ---- dense Jacobian from blocks (for verification / direct solve) ----
    def blocks_to_dense(self, blocks):
        n, m = self.n, self.m
        J = torch.zeros(n * m, n * m, dtype=blocks.dtype, device=blocks.device)
        cells = torch.arange(n, device=blocks.device)
        k = torch.arange(m, device=blocks.device)
        for b in range(3):
            nb = torch.from_numpy(self.neighbors[:, b]).to(blocks.device)
            rows = (cells[:, None, None] * m + k[None, :, None]).expand(n, m, m)
            cols = (nb[:, None, None] * m + k[None, None, :]).expand(n, m, m)
            J[rows, cols] = blocks[:, b]
        return J


def initial_profile(x):
    return MEAN + AMPLITUDE * torch.sin(2.0 * math.pi * x)


def c08_initial(op: C08Op, dtype, device):
    """Same initial condition as the source solve_burgers_implicit."""
    x = (torch.arange(op.n, dtype=dtype, device=device) + .5) * op.h
    initial = initial_profile(x[:, None] + .5 * op.h * op.nodes[None])
    w = op.w
    phi = op.phi
    u = ((initial * w) @ phi) * (op.scale * op.h / 2)
    return u
