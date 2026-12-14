#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C07 pure-torch, device-agnostic math (m32152, adnum-sdaa-b1-c07-c08-r3).

Nonlinear conservative diffusion, 1D, zero Dirichlet boundary:
    flux = du/dx * (1 + a * mean(u)^2),  residual = d(flux)/dx - b
Exact solution u* = sin(pi x) on (0,1); b is the exact source for u*.

Every formula is a bit-for-bit replica of the pinned source
(TensorBench @ ed1c2e52cfa70df48d615d6bfdac25a56ed9e078,
benchmarks/reference/adnum_wave1/benchmark.py, kind='diffusion'):
    fields(u):   v=cat(0,u,0); d=v[1:]-v[:-1]; m=(v[1:]+v[:-1])/2
    residual(u): flux=d*(1+a*m*m); (flux[:-1]-flux[1:])/h^2 - b
    analytic(u): k=1+a*m*m; z=a*m*d; L=(-k+z)/h^2; R=(k+z)/h^2
                 tridiag: sub=L[1:-1]; diag=R[:-1]-L[1:]; sup=-R[1:-1]
No scipy / numpy / .numpy() -- runs identically on CPU and SDAA.
"""
from __future__ import annotations

import math

import torch
from torch.func import jacrev, vmap, vjp


def c07_setup(n: int, a: float, dtype, device):
    h = 1.0 / (n + 1)
    x = torch.linspace(0.0, 1.0, n + 2, dtype=dtype, device=device)
    t = x[1:-1]
    s = torch.sin(math.pi * t)
    c = torch.cos(math.pi * t)
    b = math.pi ** 2 * s * (1 + a * s * s) - 2 * a * math.pi ** 2 * s * c * c
    truth = torch.sin(math.pi * t)
    idx = torch.arange(n, device=device)

    def fields(u):
        v = torch.cat((u.new_zeros(1), u, u.new_zeros(1)))
        return v[1:] - v[:-1], (v[1:] + v[:-1]) / 2

    def residual(u):
        d, m = fields(u)
        flux = d * (1 + a * m * m)
        return (flux[:-1] - flux[1:]) / h ** 2 - b

    # ---- A1_opt: vectorized analytic tridiagonal (source formula) ----
    def analytic_tridiag(u):
        d, m = fields(u)
        k = 1 + a * m * m
        z = a * m * d
        L = (-k + z) / h ** 2
        R = (k + z) / h ** 2
        return L[1:-1], R[:-1] - L[1:], -R[1:-1]

    def frozen_tridiag(u):
        """Frozen-coefficient tridiagonal (source: analytic(u, frozen=True))."""
        d, m = fields(u)
        k = 1 + a * m * m
        L = -k / h ** 2
        R = k / h ** 2
        return L[1:-1], R[:-1] - L[1:], -R[1:-1]

    def tridiag_matvec(sub, diag, sup, v):
        out = diag * v
        if n > 1:
            out = out.clone()
            out[:-1] += sup * v[1:]
            out[1:] += sub * v[:-1]
        return out

    def colored_seeds():
        return [torch.where(idx % 3 == i, torch.ones_like(idx),
                            torch.zeros_like(idx)).to(dtype) for i in range(3)]

    def _recover(acts):
        """Recover tridiagonal from 3 actions acts[j] = J s_j (FD) or
        acts[j] = J^T s_j (VJP). Caller passes a 'kind' via closure choice."""
        raise NotImplementedError

    # ---- A2: central FD, 3 colored seeds -> tridiagonal ----
    def fd_tridiag(u, eps_scale=1e-6):
        seeds = colored_seeds()
        eps = eps_scale * max(1.0, float(u.abs().max()))
        acts = [((residual(u + eps * s) - residual(u - eps * s)) / (2 * eps))
                for s in seeds]
        diag = torch.empty(n, dtype=dtype, device=device)
        sup = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        sub = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        for i in range(3):
            diag[idx % 3 == i] = acts[i][idx % 3 == i]
            if n > 1:
                sup[(idx[:-1] + 1) % 3 == i] = acts[i][idx[:-1][(idx[:-1] + 1) % 3 == i]]
                sub[(idx[:-1] % 3) == i] = acts[i][idx[1:][(idx[:-1] % 3) == i]]
        return sub, diag, sup

    # ---- A4: structured AD, 3 reverse-mode VJPs (colored) -> tridiagonal ----
    def vjp_tridiag(u):
        seeds = colored_seeds()
        acts = [vjp(residual, u)[1](s)[0] for s in seeds]  # J^T s_j
        diag = torch.empty(n, dtype=dtype, device=device)
        sup = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        sub = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        for i in range(3):
            diag[idx % 3 == i] = acts[i][idx % 3 == i]
            if n > 1:
                # sub[k]=J[k+1,k] = (J^T s_{(k+1)%3})[k];  sup[k]=J[k,k+1]=(J^T s_{k%3})[k+1]
                sub[idx[1:] % 3 == i] = acts[i][idx[1:][idx[1:] % 3 == i] - 1]
                sup[idx[:-1] % 3 == i] = acts[i][idx[:-1][(idx[:-1] % 3 == i)] + 1]
        return sub, diag, sup

    # ---- A5: SDAA-optimized structured AD (batched VJP, fused residual) ----
    def vjp_tridiag_opt(u):
        seeds = torch.stack(colored_seeds())  # (3, n)

        def residual_opt(uu):
            v = torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))
            d = v[1:] - v[:-1]
            m = 0.5 * (v[1:] + v[:-1])
            flux = d * (1 + a * m * m)
            return (flux[:-1] - flux[1:]) / h ** 2 - b

        def one_vjp(s):
            return vjp(residual_opt, u)[1](s)[0]

        acts = vmap(one_vjp)(seeds)  # (3, n)
        diag = torch.empty(n, dtype=dtype, device=device)
        sup = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        sub = torch.empty(max(n - 1, 0), dtype=dtype, device=device)
        for i in range(3):
            diag[idx % 3 == i] = acts[i][idx % 3 == i]
            if n > 1:
                sub[idx[1:] % 3 == i] = acts[i][idx[1:][idx[1:] % 3 == i] - 1]
                sup[idx[:-1] % 3 == i] = acts[i][idx[:-1][(idx[:-1] % 3 == i)] + 1]
        return sub, diag, sup

    # ---- A3: native autograd, full dense Jacobian ----
    def jacrev_full(u):
        return jacrev(residual)(u)

    return dict(h=h, b=b, truth=truth, residual=residual,
                analytic_tridiag=analytic_tridiag, frozen_tridiag=frozen_tridiag,
                tridiag_matvec=tridiag_matvec, fd_tridiag=fd_tridiag,
                vjp_tridiag=vjp_tridiag, vjp_tridiag_opt=vjp_tridiag_opt,
                jacrev_full=jacrev_full, colored_seeds=colored_seeds)


# ---------------------------------------------------------------------------
# pure-torch Thomas algorithm (tridiagonal direct solve) -- preconditioner
# ---------------------------------------------------------------------------

def thomas_solve(sub, diag, sup, rhs):
    n = rhs.shape[0]
    if n == 1:
        return rhs / diag
    cp = torch.empty(n - 1, dtype=rhs.dtype, device=rhs.device)
    dp = torch.empty(n, dtype=rhs.dtype, device=rhs.device)
    cp[0] = sup[0] / diag[0]
    dp[0] = rhs[0] / diag[0]
    for i in range(1, n):
        m = diag[i] - sub[i - 1] * cp[i - 1]
        if i < n - 1:
            cp[i] = sup[i] / m
        dp[i] = (rhs[i] - sub[i - 1] * dp[i - 1]) / m
    x = torch.empty(n, dtype=rhs.dtype, device=rhs.device)
    x[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


# ---------------------------------------------------------------------------
# pure-torch right-preconditioned GMRES -- device-agnostic
# ---------------------------------------------------------------------------

def gmres(matvec, b, precond, restart=30, maxiter=10, rtol=1e-7, atol=1e-10):
    """Right-preconditioned restarted GMRES. Returns (x, info, krylov_iters)."""
    n = b.shape[0]
    x = torch.zeros_like(b)
    r = b - matvec(x)
    rn0 = float(r.norm())
    if rn0 <= atol:
        return x, 0, 0
    rn = rn0
    kt = 0
    for _ in range(maxiter):
        V = []
        F = torch.zeros(restart + 1, restart + 1, dtype=b.dtype, device=b.device)
        w = torch.zeros(restart + 1, dtype=b.dtype, device=b.device)
        v0 = precond(r / rn)
        V.append(v0)
        m = 0
        for j in range(restart):
            wj = float(V[j].norm())
            if wj <= atol:
                break
            V[j] = V[j] / wj
            w[j] = wj
            kt += 1
            KtV = matvec(V[j])
            for i in range(j + 1):
                F[i, j] = float(KtV @ V[i])
                KtV = KtV - F[i, j] * V[i]
            F[j + 1, j] = float(KtV.norm())
            m = j + 1
            if F[j + 1, j] <= atol or j + 1 >= restart:
                break
            V.append(KtV / F[j + 1, j])
        H = F[:m + 1, :m + 1]
        A = H.T @ H
        rhs_ls = H.T @ w[:m + 1]
        try:
            y = torch.linalg.solve(A, rhs_ls)
        except Exception:
            y = torch.linalg.solve(A + 1e-12 * torch.eye(m + 1, dtype=b.dtype,
                                                         device=b.device), rhs_ls)
        xs = torch.zeros_like(b)
        for i in range(m + 1):
            xs = xs + y[i] * V[i]
        x_new = x + xs
        r_new = b - matvec(x_new)
        rn_new = float(r_new.norm())
        if rn_new < rn * (1 - 1e-4) or rn_new < atol:
            x, r, rn = x_new, r_new, rn_new
            if rn <= atol or rn / rn0 <= rtol:
                return x, 0, kt
        else:
            break
    return x, (0 if (rn <= atol or rn / rn0 <= rtol) else 1), kt


# ---------------------------------------------------------------------------
# Newton-Krylov solver (source algorithm: GMRES + frozen Thomas preconditioner
# + backtracking line search), pure torch.
# ---------------------------------------------------------------------------

def newton_krylov(P, u0, max_newton=151, rtol_res=1e-8, use_gmres=False):
    """Solve R(u)=0. P = c07_setup dict. Returns dict with solution + stats.

    use_gmres=False (default): direct Thomas solve on the analytic tridiagonal
    (exact, O(n)) -- we HAVE the explicit Jacobian, so a direct solve is exact
    and faster than the source's matrix-free GMRES. use_gmres=True replicates
    the source's right-preconditioned GMRES (frozen Thomas preconditioner)."""
    n = u0.shape[0]
    u = u0.clone()
    hist = []
    kt_total = 0
    backtracks = 0
    calls = 0
    for it in range(max_newton):
        r = P["residual"](u)
        calls += 1
        rn = float(r.norm() / math.sqrt(n))
        hist.append(rn)
        if rn < rtol_res or it == max_newton - 1:
            break
        sub, diag, sup = P["frozen_tridiag"](u)
        precond = lambda rr: thomas_solve(sub, diag, sup, rr)
        matvec = lambda vv: _analytic_mv(P, u, vv)
        if use_gmres:
            step, info, kt = gmres(matvec, -r, precond, restart=30, maxiter=10,
                                   rtol=1e-7, atol=1e-10)
            kt_total += kt
            if info:
                break
        else:
            step = thomas_solve(*P["analytic_tridiag"](u), -r)
        accepted = False
        for ls in range(25):
            cand = u + (2.0 ** (-ls)) * step
            trial = float(P["residual"](cand).norm() / math.sqrt(n))
            calls += 1
            if trial < rn * (1 - 1e-4 * 2.0 ** (-ls)):
                u = cand
                backtracks += ls
                accepted = True
                break
        if not accepted:
            break
    return dict(u=u, converged=hist[-1] < rtol_res, iterations=len(hist) - 1,
                krylov=kt_total, residual=hist[-1], backtracks=backtracks,
                residual_calls=calls, history=hist)


def _analytic_mv(P, u, vv):
    """J(u) @ vv using the CURRENT (non-frozen) analytic tridiagonal."""
    sub, diag, sup = P["analytic_tridiag"](u)
    return P["tridiag_matvec"](sub, diag, sup, vv)
