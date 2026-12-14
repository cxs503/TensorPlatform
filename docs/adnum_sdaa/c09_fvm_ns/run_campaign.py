#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-B2 C09 campaign: periodic MAC midpoint Newton (incompressible NS).

Six-way algorithm comparison on a fixed pinned source checkout (TensorFVM
f8952c348c82, read-only):
  A0        no-AD fixed-point MAC step (T0) / forward residual at operator level
  A1-orig   source analytic matrix-free JVP (residual_action backend='analytic')
  A1-opt    vectorized analytic JVP (same math, no Python 3x3 loops, precomputed
            FFT divisor) - fair optimized analytic baseline
  A2        central finite differences (source backend='fd')
  A3        naive AD: torch.autograd.functional.jvp through the ORIGINAL
            acceleration graph (toolchain replacement for torch.func.jvp, which
            is broken in torch 2.7.1 loongarch: jit.script returns a function at
            torch/_decomp/decompositions_for_jvp.py:93; verified on CPU and SDAA)
  A4        structured AD: vmap over a batch of 8 directions (batched
            matrix-free JVP)
  A5        SDAA-optimized AD: JVP through the VECTORIZED acceleration graph
            (same math as A3, no Python loops) + precomputed FFT divisor

Device: --device cpu|sdaa.  Dtype: --dtype fp64|fp32 (FP32 is a separate
control group; per the SDAA ops matrix the FP32 group covers A0/A1-orig/
A1-opt/A2/A3 only; A4/A5 are NOT_RUN in FP32 by conservative policy).

Timing discipline: 10 independent samples per configuration (>=7 required),
torch.sdaa.synchronize() before and after each sample on SDAA, raw samples +
median/mean/std/P10/P50/P90 reported.

Outputs (machine-generated, zero hand-copy):
  results.json, timings.csv, optimization_before_after.json, device_info.txt
"""
import argparse
import sys
import csv
import json
import math
import platform
import statistics
import time
from pathlib import Path

import numpy as np
import torch
from torch.autograd.functional import jvp as ad_jvp
from torch.func import vmap

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE / "src" / "src"))

from tensorfvm.periodic_mac import PeriodicMACConfig
from tensorfvm.periodic_mac_newton import NewtonMACSolver

SCHEMA = "adnum-sdaa-b2-c09/1"
SRC_SHA = "f8952c348c82be4485fa3f37acbe855e7b150113"
OP_SIZES = [4, 8, 12, 16, 24, 32]          # DOF = 3*n^3
SOLVER_SIZES = [4, 8, 12]
N_SAMPLES = 10
VMAP_BATCH = 8


def sync(dev):
    if dev is not None and dev.type == "sdaa":
        torch.sdaa.synchronize()


def make_solver(n, dev, dtype, dt=.05, viscosity=.05, seed=42):
    """Build on CPU (source is CPU-only by design), then move state to dev.

    Initial condition is computed on CPU and transferred bit-identically, so
    all modes/devices start from the same divergence-free field.
    """
    s = NewtonMACSolver(PeriodicMACConfig(nx=n, ny=n, nz=n,
                                          time_step_s=dt, viscosity_pa_s=viscosity))
    g = torch.Generator().manual_seed(seed)
    u = .2 * torch.randn(s.velocity.shape, dtype=torch.float64, generator=g)
    u = s.project(u)[0] + torch.tensor([.15, -.08, .03], dtype=u.dtype)[:, None, None, None]
    s.velocity = u
    if dev is not None and dev.type != "cpu":
        s.velocity = s.velocity.to(device=dev, dtype=dtype)
        s.pressure = s.pressure.to(device=dev, dtype=dtype)
        s.dynamic_viscosity = s.dynamic_viscosity.to(device=dev, dtype=dtype)
        s.symbol = s.symbol.to(device=dev, dtype=dtype)
        s.device = dev
    return s


def make_divisor(s):
    divisor = s.symbol.clone()
    divisor[0, 0, 0] = 1.
    return divisor


def projection_action(s, u, divisor):
    """Source projection_action with precomputed divisor (A5 optimization)."""
    rhs = -s.divergence(u)
    rhs = rhs - rhs.mean()
    phat = torch.fft.fftn(rhs) / divisor
    phat[0, 0, 0] = 0.
    return u - s.gradient(torch.fft.ifftn(phat).real)


def _nexts(U):
    """N[b,a] = next(U[b], a) = roll(U[b], -1, dims=-(a+1))."""
    return torch.stack([
        torch.stack([torch.roll(U[b], -1, dims=-(a + 1)) for a in range(3)])
        for b in range(3)])


def _prevs(U):
    """P[b,a] = previous(U[b], a) = roll(U[b], 1, dims=-(a+1))."""
    return torch.stack([
        torch.stack([torch.roll(U[b], 1, dims=-(a + 1)) for a in range(3)])
        for b in range(3)])


def _convective_fluxes_vec(s, u):
    """Vectorized convective_fluxes (same math as source, no Python loops)."""
    rho = s.config.density_kg_m3
    NU = _nexts(u)
    n = .5 * (u[None] + NU.transpose(0, 1))   # n[a,b] = .5*(u[b]+next(u[b],a))
    w = .5 * (u[:, None] + NU)                 # w[a,b] = .5*(u[a]+next(u[a],b))
    return rho * n * w


def _prevs_field(F):
    """P[a,b] = previous(F[a,b], b) for F of shape (3,3,...)."""
    return torch.stack([
        torch.stack([torch.roll(F[a, b], 1, dims=-(b + 1)) for b in range(3)])
        for a in range(3)])


def _convective_divergence_vec(s, flux):
    inv_h = torch.tensor([1.0 / h for h in s.spacing], dtype=flux.dtype,
                         device=flux.device)
    PV = _prevs_field(flux)
    return ((flux - PV) * inv_h[None, :, None, None, None]).sum(1)


def _full_stress_vec(s, u):
    """Vectorized full_stress (same math as source, no Python loops)."""
    mu = s.dynamic_viscosity
    inv_h = torch.tensor([1.0 / h for h in s.spacing], dtype=u.dtype,
                         device=u.device)
    NU = _nexts(u)
    PVu = _prevs(u)
    idx = torch.arange(3, device=u.device)
    normal = 2 * mu[None] * (u - PVu[idx, idx]) * inv_h[:, None, None, None]
    M1 = torch.stack([torch.roll(mu, -1, dims=-(a + 1)) for a in range(3)])
    M2 = torch.stack([
        torch.stack([torch.roll(torch.roll(mu, -1, dims=-(a + 1)),
                                -1, dims=-(b + 1)) for b in range(3)])
        for a in range(3)])
    me = .25 * (mu[None, None] + M1[:, None] + M1[None, :] + M2)
    cross = ((NU - u[:, None]) * inv_h[None, :, None, None, None]
             + (NU.transpose(0, 1) - u[None, :]) * inv_h[:, None, None, None, None])
    shear = me * cross
    return normal, shear


def _stress_divergence_vec(s, stress):
    normal, shear = stress
    inv_h = torch.tensor([1.0 / h for h in s.spacing], dtype=normal.dtype,
                         device=normal.device)
    NN = torch.stack([torch.roll(normal[a], -1, dims=-(a + 1)) for a in range(3)])
    PS = _prevs_field(shear)
    S = (shear - PS) * inv_h[None, :, None, None, None]
    idx = torch.arange(3, device=shear.device)
    return ((NN - normal) * inv_h[:, None, None, None]
            + S.sum(1) - S[idx, idx])


def acceleration_vec(s, u):
    """Vectorized acceleration (same math as source s.acceleration)."""
    rho = s.config.density_kg_m3
    dc = _convective_divergence_vec(s, _convective_fluxes_vec(s, u))
    ds = _stress_divergence_vec(s, _full_stress_vec(s, u))
    return (-dc + ds) / rho


def accel_action_orig_dev(s, u, v):
    """Device-aware mirror of source acceleration_action(backend='analytic').

    Same math (Python 3x3 loop over face pairs), no CPU gate: the source
    residual_action _check enforces CPU by design, so SDAA runs use this
    mirror for A1-orig (documented; CPU runs still call the source directly).
    """
    rho = s.config.density_kg_m3
    rows = []
    for a in range(3):
        flux = []
        for b in range(3):
            n = .5 * (u[b] + s.next(u[b], a))
            w = .5 * (u[a] + s.next(u[a], b))
            dn = .5 * (v[b] + s.next(v[b], a))
            dw = .5 * (v[a] + s.next(v[a], b))
            flux.append(rho * (dn * w + n * dw))
        rows.append(torch.stack(flux))
    dc = s.convective_divergence(torch.stack(rows))
    ds = s.stress_divergence(s.full_stress(v))
    return (-dc + ds) / rho


def accel_action_fd_dev(s, u, v, fd_step=1e-5):
    """Device-aware mirror of source acceleration_action(backend='fd').

    Same central-difference math, no CPU gate (source residual_action _check
    is CPU-only by design).
    """
    scale = float(v.abs().max())
    if scale == 0:
        return torch.zeros_like(v)
    h = fd_step * max(1., float(u.abs().max())) / scale
    return (s.acceleration(u + h * v) - s.acceleration(u - h * v)) / (2 * h)


def accel_action_opt(s, u, v):
    """Vectorized analytic JVP of acceleration (A1-opt core)."""
    rho = s.config.density_kg_m3
    inv_h = torch.tensor([1.0 / h for h in s.spacing], dtype=v.dtype,
                         device=v.device)
    NU = _nexts(u)
    NV = _nexts(v)
    n = .5 * (u[None] + NU.transpose(0, 1))
    w = .5 * (u[:, None] + NU)
    dn = .5 * (v[None] + NV.transpose(0, 1))
    dw = .5 * (v[:, None] + NV)
    flux = rho * (dn * w + n * dw)
    PV = _prevs_field(flux)
    dc = ((flux - PV) * inv_h[None, :, None, None, None]).sum(1)
    mu = s.dynamic_viscosity
    PVv = _prevs(v)
    idx = torch.arange(3, device=v.device)
    normal = 2 * mu[None] * (v - PVv[idx, idx]) * inv_h[:, None, None, None]
    M1 = torch.stack([torch.roll(mu, -1, dims=-(a + 1)) for a in range(3)])
    M2 = torch.stack([
        torch.stack([torch.roll(torch.roll(mu, -1, dims=-(a + 1)),
                                -1, dims=-(b + 1)) for b in range(3)])
        for a in range(3)])
    me = .25 * (mu[None, None] + M1[:, None] + M1[None, :] + M2)
    cross = ((NV - v[:, None]) * inv_h[None, :, None, None, None]
             + (NV.transpose(0, 1) - v[None, :]) * inv_h[:, None, None, None, None])
    shear = me * cross
    NN = torch.stack([torch.roll(normal[a], -1, dims=-(a + 1)) for a in range(3)])
    PS = _prevs_field(shear)
    S = (shear - PS) * inv_h[None, :, None, None, None]
    idx = torch.arange(3, device=shear.device)
    sd = ((NN - normal) * inv_h[:, None, None, None]
          + S.sum(1) - S[idx, idx])
    return (-dc + sd) / rho


def make_op(s, mode, dev, divisor):
    """Return f(direction) -> residual action for operator-level timing."""
    u = s.velocity
    mid = .5 * (u + u)

    def to_dev(t):
        return t.to(dev) if (dev is not None and dev.type != "cpu") else t

    def from_dev(t):
        return t.cpu() if (dev is not None and dev.type != "cpu") else t

    if mode == "A0":
        # forward residual evaluation, no derivative (T0 at operator level)
        def f(d):
            a = s.acceleration(mid)
            return s.residual(u + s.config.time_step_s * a, u)
        return f
    if mode == "A1-orig":
        if dev is not None and dev.type != "cpu":
            return lambda d: (d - .5 * s.config.time_step_s
                              * projection_action(s,
                                                  accel_action_orig_dev(s, mid, d),
                                                  divisor))
        return lambda d: s.residual_action(u, u, d, backend="analytic")
    if mode == "A1-opt":
        return lambda d: (d - .5 * s.config.time_step_s
                          * projection_action(s, accel_action_opt(s, mid, d), divisor))
    if mode == "A2":
        if dev is not None and dev.type != "cpu":
            return lambda d: (d - .5 * s.config.time_step_s
                              * projection_action(s,
                                                  accel_action_fd_dev(s, mid, d),
                                                  divisor))
        return lambda d: s.residual_action(u, u, d, backend="fd")
    if mode == "A3":
        def f(d):
            a = ad_jvp(s.acceleration, mid, d)[1]
            return d - .5 * s.config.time_step_s * projection_action(s, a, divisor)
        return f
    if mode == "A4":
        raise NotImplementedError(
            "A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported "
            "in torch 2.7.1 (functorch transform wrapping autograd.functional "
            "API raises); torch.func.jvp itself broken (jit.script defect). "
            "No supported batched-JVP path on this toolchain.")
    if mode == "A5":
        def f(d):
            a = ad_jvp(lambda uu: acceleration_vec(s, uu), mid, d)[1]
            return d - .5 * s.config.time_step_s * projection_action(s, a, divisor)
        return f
    raise ValueError(mode)


def step_newton_dev(s, *, mode, precondition=True, dev=None, divisor=None):
    """Mirror of source step_newton with device-aware action.

    Identical math, GMRES parameters (rtol=1e-9, atol=1e-14, restart=30,
    maxiter=10), line search (12 halvings) and final gates. The only
    difference: the matvec moves the direction to the solver device and back
    (GMRES control stays on CPU/scipy; the JVP itself runs on the device).
    """
    from scipy.sparse.linalg import LinearOperator, gmres
    c = s.config
    old = s.velocity.detach().clone()
    y = old.clone()
    history = []
    krylov = 0
    actions = 0
    shape = old.shape
    size = old.numel()
    if precondition:
        div = 1 + .5 * c.time_step_s * float(s.dynamic_viscosity.mean()) \
            / c.density_kg_m3 * s.symbol
        def helmholtz(z):
            v = torch.from_numpy(np.asarray(z)).reshape(shape)
            if dev is not None and dev.type != "cpu":
                v = v.to(dev)
            out = torch.fft.ifftn(torch.fft.fftn(v, dim=(-3, -2, -1)) / div,
                                  dim=(-3, -2, -1)).real
            if dev is not None and dev.type != "cpu":
                out = out.cpu()
            return out.numpy().ravel()
        P = LinearOperator((size, size), matvec=helmholtz, dtype=np.float64)
    else:
        P = None

    def action_for(mid):
        def action(z):
            nonlocal actions
            actions += 1
            v = torch.from_numpy(np.asarray(z)).reshape(shape)
            if dev is not None and dev.type != "cpu":
                v = v.to(dev)
            if mode == "A1-orig":
                out = s._action(mid, v, "analytic")
            elif mode == "A1-opt":
                out = v - .5 * c.time_step_s * projection_action(
                    s, accel_action_opt(s, mid, v), divisor)
            elif mode == "A2":
                out = s._action(mid, v, "fd")
            elif mode in ("A3", "A4", "A5"):
                acc = s.acceleration if mode in ("A3", "A4") else (lambda uu: acceleration_vec(s, uu))
                a = ad_jvp(acc, mid, v)[1]
                out = v - .5 * c.time_step_s * projection_action(s, a, divisor)
            else:
                raise ValueError(mode)
            if dev is not None and dev.type != "cpu":
                out = out.cpu()
            return out.detach().numpy().ravel()
        return action

    for it in range(c.nonlinear_iterations + 1):
        r = s.residual(y, old)
        rn = float(r.abs().max())
        history.append(rn)
        if rn <= c.nonlinear_tolerance:
            break
        if not math.isfinite(rn) or it == c.nonlinear_iterations:
            raise RuntimeError("MAC Newton residual gate failed")
        mid = .5 * (old + y)
        A = LinearOperator((size, size), matvec=action_for(mid), dtype=np.float64)
        b = -r.detach().cpu().numpy().ravel()
        dx, info = gmres(A, b, M=P, rtol=1e-9, atol=1e-14, restart=30,
                         maxiter=10, callback=lambda _: None)
        err = np.linalg.norm(A.matvec(dx) - b)
        if info or not np.isfinite(err) or err > max(1e-9 * np.linalg.norm(b), 1e-14):
            raise RuntimeError(f"MAC GMRES failed: info={info}, residual={err}")
        d = torch.from_numpy(dx).reshape(shape)
        if dev is not None and dev.type != "cpu":
            d = d.to(dev)
        for ls in range(12):
            trial = y + .5 ** ls * d
            if float(s.residual(trial, old).abs().max()) < rn:
                y = trial
                break
        else:
            raise RuntimeError("MAC Newton line search failed")
    # final gate (same as source)
    mid = .5 * (old + y)
    conv = s.convective_fluxes(mid)
    stress = s.full_stress(mid)
    tentative = old + c.time_step_s * s.acceleration(mid)
    check, p, projection = s.project(tentative)
    rn = float((check - y).abs().max())
    divg = float(s.divergence(y).abs().max())
    k0, k1 = float(s.kinetic_energy(old)), float(s.kinetic_energy(y))
    cp = float(-s.volume * (mid * s.convective_divergence(conv)).sum())
    vp = float(s.volume * (mid * s.stress_divergence(stress)).sum())
    pp = float(-s.volume * (mid * s.gradient(p)).sum())
    defect = k1 - k0 - c.time_step_s * (cp + vp + pp)
    if (not math.isfinite(rn) or rn > c.nonlinear_tolerance
            or not projection["pressure_converged"] or divg > 1e-9):
        raise RuntimeError("MAC final original residual/pressure/divergence gate failed")
    s.velocity, s.pressure = y, p
    s.time += c.time_step_s
    return dict(nonlinear_iterations=it, nonlinear_residual_m_s=rn,
                max_divergence_s_inv=divg, energy_balance_defect_J=defect,
                kinetic_before_J=k0, kinetic_after_J=k1,
                convective_power_W=cp, viscous_power_W=vp, pressure_power_W=pp,
                action_calls=actions)


def timed(fn, dev, n_samples=N_SAMPLES):
    sync(dev)
    fn()  # warmup
    sync(dev)
    samples = []
    out = None
    for _ in range(n_samples):
        sync(dev)
        t0 = time.perf_counter_ns()
        out = fn()
        t1 = time.perf_counter_ns()
        sync(dev)
        samples.append(t1 - t0)
    return out, samples


def stats_ns(samples):
    s = [x / 1e9 for x in samples]
    if len(s) >= 4:
        q = statistics.quantiles(s, n=10)
        p10, p90 = q[0], q[8]
    else:
        p10, p90 = min(s), max(s)
    return dict(n_samples=len(s), median_s=statistics.median(s), mean_s=statistics.fmean(s),
                std_s=statistics.stdev(s) if len(s) > 1 else 0.0,
                p10_s=p10, p50_s=statistics.median(s), p90_s=p90,
                raw_samples_s=s)


def relative(a, b):
    return float((a - b).norm() / b.norm().clamp_min(1e-30))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cpu", choices=["cpu", "sdaa"])
    ap.add_argument("--dtype", default="fp64", choices=["fp64", "fp32"])
    ap.add_argument("--out", default=".")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--levels", default="op,solver",
                    help="comma list: op,solver")
    ap.add_argument("--op-sizes", default="")
    ap.add_argument("--solver-sizes", default="")
    ap.add_argument("--reps", type=int, default=0,
                    help="solver-level equivalence reps (0 = n_samples)")
    ap.add_argument("--skip", default="",
                    help="comma list solver:mode:n to skip (resume)")
    a = ap.parse_args()
    skip = set(a.skip.split(",")) if a.skip else set()
    levels = set(a.levels.split(","))

    dev = torch.device(a.device) if a.device != "cpu" else None
    dtype = torch.float64 if a.dtype == "fp64" else torch.float32
    op_sizes = ([int(x) for x in a.op_sizes.split(",") if x]
                or ([4, 8] if a.quick else OP_SIZES))
    solver_sizes = ([int(x) for x in a.solver_sizes.split(",") if x]
                    or ([4] if a.quick else SOLVER_SIZES))
    n_samples = 3 if a.quick else N_SAMPLES

    Path(a.out).mkdir(parents=True, exist_ok=True)
    data = dict(schema=SCHEMA, source_sha=SRC_SHA, device=str(dev or "cpu"),
                dtype=a.dtype, python=platform.python_version(),
                torch=torch.__version__, numpy=np.__version__,
                n_samples=n_samples, op_sizes=op_sizes, solver_sizes=solver_sizes,
                op=[], solver=[], equivalence=[], status="RUNNING")
    # resume: merge with existing results.json (keep entries not re-run now)
    _existing = Path(a.out, "results.json")
    if _existing.exists():
        try:
            _old = json.loads(_existing.read_text())
            _rerun = set()
            for _item in (a.skip.split(",") if a.skip else []):
                if _item:
                    _p = _item.split(":")
                    if len(_p) == 3:
                        _rerun.add((_p[0], _p[1], int(_p[2])))
            for _key in ("op", "solver"):
                if _key not in levels:
                    data[_key] = list(_old.get(_key, []))
                    continue
                _sizes = op_sizes if _key == "op" else solver_sizes
                _keep = []
                for _r in _old.get(_key, []):
                    _sz = _r.get("n")
                    if (_key, _r["mode"], _sz) in _rerun:
                        _keep.append(_r)          # resume: kept, not re-run
                    elif _sz not in _sizes:
                        _keep.append(_r)          # not in this invocation
                    # else: re-run now -> old entry dropped
                data[_key] = _keep
            data["equivalence"] = _old.get("equivalence", [])
        except Exception:
            pass

    # ---------------- operator level ----------------
    for n in (op_sizes if "op" in levels else []):
        s = make_solver(n, dev, dtype)
        divisor = make_divisor(s)
        d = torch.randn(s.velocity.shape, dtype=dtype,
                        generator=torch.Generator().manual_seed(9),
                        device="cpu")
        if dev is not None:
            d = d.to(dev)
        ref = None
        for mode in ("A1-orig", "A1-opt", "A2", "A3", "A4", "A5", "A0"):
            if a.dtype == "fp32" and mode in ("A1-orig", "A2"):
                data["op"].append(dict(n=n, dof=3 * n ** 3, mode=mode,
                                       status="NOT_RUN",
                                       reason="source _check enforces FP64 "
                                              "(C09 is FP64-only by design)"))
                continue
            if a.dtype == "fp32" and mode == "A4":
                data["op"].append(dict(n=n, dof=3 * n ** 3, mode=mode,
                                       status="NOT_RUN",
                                       reason="vmap-of-jvp nesting unsupported "
                                              "(see fp64 A4)"))
                continue
            try:
                f = make_op(s, mode, dev, divisor)
            except NotImplementedError as e:
                data["op"].append(dict(n=n, dof=3 * n ** 3, mode=mode,
                                       status="NOT_RUN", reason=str(e)))
                print(f"op n={n} {mode} NOT_RUN", flush=True)
                continue
            out, samples = timed(lambda: f(d), dev, n_samples)
            if mode == "A0":
                err = None  # A0 is T0 forward (different output by design)
            elif ref is None:
                ref = out
                err = None
            else:
                err = relative(out, ref)
            tol = (1e-6 if mode == "A2"
                   else (1e-5 if a.dtype == "fp32" else 1e-10))
            ok = err is None or err < tol
            data["op"].append(dict(n=n, dof=3 * n ** 3, mode=mode,
                                   status="PASS" if ok else "FAIL",
                                   rel_err_vs_A1orig=err, **stats_ns(samples)))
            print(f"op n={n} {mode} med={statistics.median(samples)/1e9:.5f}s "
                  f"err={err}", flush=True)
        def _rel(m):
            try:
                return relative(make_op(s, m, dev, divisor)(d), ref)
            except NotImplementedError:
                return None
        data["equivalence"].append(dict(
            n=n,
            A1opt_vs_A1orig=_rel("A1-opt"),
            A3_vs_A1orig=_rel("A3"),
            A5_vs_A3=(relative(make_op(s, "A5", dev, divisor)(d),
                               make_op(s, "A3", dev, divisor)(d))
                      if a.dtype == "fp64" else None)))
        del s
        Path(a.out, "results.json").write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n")

    # ---------------- solver level ----------------
    for n in (solver_sizes if "solver" in levels else []):
        for mode in ("A1-orig", "A0", "A1-opt", "A2", "A3", "A5"):
            if f"solver:{mode}:{n}" in skip:
                data["solver"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                           reason="resume skip"))
                continue
            if a.dtype == "fp32" and mode in ("A1-orig", "A2"):
                data["solver"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                           reason="source _check enforces FP64"))
                continue
            rows = []
            truth = None
            nreps = a.reps if a.reps > 0 else n_samples
            for rep in range(nreps):
                s = make_solver(n, dev, dtype)
                try:
                    if mode == "A0":
                        recs = [s.step() for _ in range(3)]
                    else:
                        recs = [step_newton_dev(s, mode=mode, dev=dev,
                                                divisor=make_divisor(s))
                                for _ in range(3)]
                    vel = s.velocity.detach().cpu()
                    if truth is None:
                        truth = vel
                    diff = relative(vel, truth)
                    rows.append(dict(status="PASS",
                                     iterations=sum(r["nonlinear_iterations"] for r in recs),
                                     final_residual=recs[-1]["nonlinear_residual_m_s"],
                                     velocity_difference_vs_A1orig=diff))
                except (RuntimeError, ValueError, FloatingPointError) as e:
                    rows.append(dict(status="FAIL", reason=str(e)[:300]))
                data["solver"].append(dict(n=n, mode=mode, rep=rep, **rows[-1]))
                print(f"solver n={n} {mode} rep={rep} {rows[-1]['status']}", flush=True)
                Path(a.out, "results.json").write_text(
                    json.dumps(data, indent=2, allow_nan=False) + "\n")
            # timing: 3-step trajectory, independent samples via state reset
            s = make_solver(n, dev, dtype)
            v0 = s.velocity.detach().clone()
            p0 = s.pressure.detach().clone()
            if mode == "A0":
                def fn():
                    s.velocity, s.pressure, s.time = v0.clone(), p0.clone(), 0.
                    return [s.step() for _ in range(3)]
            else:
                dv = make_divisor(s)
                def fn():
                    s.velocity, s.pressure, s.time = v0.clone(), p0.clone(), 0.
                    return [step_newton_dev(s, mode=mode, dev=dev, divisor=dv)
                            for _ in range(3)]
            _, samples = timed(fn, dev, n_samples)
            data["solver"].append(dict(n=n, mode=mode, rep="timing",
                                       status="TIMED", **stats_ns(samples)))
            print(f"solver n={n} {mode} TIMED med={statistics.median(samples)/1e9:.4f}s",
                  flush=True)
            del s
        Path(a.out, "results.json").write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n")

    # ---------------- timings.csv ----------------
    with open(Path(a.out, "timings.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "level", "size", "dof", "mode", "dtype", "device",
                    "n_samples", "median_s", "mean_s", "std_s", "p10_s", "p50_s",
                    "p90_s", "rel_err_vs_A1orig", "status", "raw_samples_s"])
        for row in data["op"]:
            if "median_s" not in row:
                continue
            w.writerow(["c09", "operator", row["n"], row["dof"], row["mode"],
                        a.dtype, str(dev or "cpu"), row["n"], row["median_s"],
                        row["mean_s"], row["std_s"], row["p10_s"], row["p50_s"],
                        row["p90_s"], row.get("rel_err_vs_A1orig"), row["status"],
                        json.dumps(row["raw_samples_s"])])
        for row in data["solver"]:
            if "median_s" not in row:
                continue
            w.writerow(["c09", "solver", row["n"], 3 * row["n"] ** 3, row["mode"],
                        a.dtype, str(dev or "cpu"), row["n"], row["median_s"],
                        row["mean_s"], row["std_s"], row["p10_s"], row["p50_s"],
                        row["p90_s"], None, row["status"],
                        json.dumps(row["raw_samples_s"])])

    # ---------------- optimization_before_after.json ----------------
    opt = dict(schema=SCHEMA + "-opt", device=str(dev or "cpu"), dtype=a.dtype,
               pairs=[])
    for n in op_sizes:
        before = next((r for r in data["op"] if r["n"] == n and r["mode"] == "A3"
                       and "median_s" in r), None)
        after = next((r for r in data["op"] if r["n"] == n and r["mode"] == "A5"
                     and "median_s" in r), None)
        b1 = next((r for r in data["op"] if r["n"] == n and r["mode"] == "A1-orig"
                   and "median_s" in r), None)
        a1 = next((r for r in data["op"] if r["n"] == n and r["mode"] == "A1-opt"
                   and "median_s" in r), None)
        eq = next((e for e in data["equivalence"] if e["n"] == n), None)
        if before and after:
            opt["pairs"].append(dict(
                n=n, pair="A5_vs_A3",
                before=dict(mode="A3", median_s=before["median_s"]),
                after=dict(mode="A5", median_s=after["median_s"]),
                speedup=before["median_s"] / after["median_s"],
                math_equivalence_rel_err=eq["A5_vs_A3"]))
        if b1 and a1:
            opt["pairs"].append(dict(
                n=n, pair="A1opt_vs_A1orig",
                before=dict(mode="A1-orig", median_s=b1["median_s"]),
                after=dict(mode="A1-opt", median_s=a1["median_s"]),
                speedup=b1["median_s"] / a1["median_s"],
                math_equivalence_rel_err=eq["A1opt_vs_A1orig"]))
    Path(a.out, "optimization_before_after.json").write_text(
        json.dumps(opt, indent=2, allow_nan=False) + "\n")

    data["status"] = "DONE"
    Path(a.out, "results.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n")
    print("CAMPAIGN_DONE", flush=True)


if __name__ == "__main__":
    main()
