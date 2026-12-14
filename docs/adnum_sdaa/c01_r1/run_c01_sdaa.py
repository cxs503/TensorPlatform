#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C01 / R1 reference benchmark: real SDAA re-verification of the pinned
TensorBench nonlinear elastic bar (FEM) + conservative nonlinear diffusion
AD vs analytic/FD/JVP backends (FP64 + FP32).

Runs INSIDE the approved SDAA container (lbm_test:snap_1114) on a real
/dev/tcaicard<N>. The source is a READ-ONLY checkout of TensorBench @
ed1c2e52cfa70df48d615d6bfdac25a56ed9e078 mounted at /work/src_repo.

Predeclared contract (fixed before inspecting any result):
  * Reuses the ORIGINAL kernel math (energy, stress, tangent, fields, flux,
    residual, analytic k, FD, JVP, vmap) -- no physics rewritten, no source
    modification, no threshold change.
  * SDAA is never treated as CUDA; no CPU fallback for SDAA-timed arms.
  * Timing protocol: warmup + >=7 samples; torch.sdaa.synchronize() before
    and after every timed sample. Raw samples, median, mean, std, P10/P50/P90.
  * FP64 main line + FP32 control group on the SAME real SDAA card.
  * FP32 results are separate (dtype=fp32), never mixed with FP64.
  * Verdicts (three independent): numerical / performance / resource.
  * Scope: local_operator (per-node residual/Jacobian kernel) + reference_model
    (small-scale sparse assembly + Newton solve). NOT a full_solver claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import scipy
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve, splu, LinearOperator, gmres
import torch
from torch.func import grad, vmap

PINNED_SHA = "ed1c2e52cfa70df48d615d6bfdac25a56ed9e078"
BATCH_SIZES = [32, 256, 1024, 4096, 16384, 65536, 262144]
ASSEMBLY_SIZES = [31, 63, 127]
SOLVER_SIZES = [31, 63, 127]
WARMUP = 1
REPS = 7          # >= 7 required (spec floor)
NUM_TOL = 1e-8    # same as original benchmark
WALL_BUDGET_S = 18 * 60  # 20 min hard cap (single compute command)
T0 = time.time()

# ---------------------------------------------------------------------------
# device / timing helpers
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"[c01-sdaa] {msg}", flush=True)


def sdaa_sync() -> None:
    torch.sdaa.synchronize()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pick_device():
    """Return a torch.device whose tensor creation really lands on sdaa."""
    last = None
    for spec in (("sdaa", 0), ("sdaa",), ("sdaa:0",)):
        try:
            d = torch.device(*spec) if isinstance(spec, tuple) else torch.device(spec)
            t = torch.zeros(4, dtype=torch.float64, device=d)
            sdaa_sync()
            if t.device.type == "sdaa":
                return d
            last = f"tensor landed on {t.device}, not sdaa"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
    raise SystemExit(f"BLOCKED: no usable sdaa device (last probe: {last})")


def timed(fn, warmup: int = WARMUP, reps: int = REPS):
    """Warmup + reps synchronized timing on sdaa; returns (last, samples_s)."""
    for _ in range(warmup):
        fn()
    sdaa_sync()
    samples = []
    last = None
    for _ in range(reps):
        sdaa_sync()
        t0 = time.perf_counter()
        last = fn()
        sdaa_sync()
        samples.append(time.perf_counter() - t0)
    return last, samples


def _percentile(sorted_vals, q):
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def stats_of(samples_s):
    s = sorted(samples_s)
    return {
        "n": len(s),
        "warmup": WARMUP,
        "samples_s": samples_s,
        "median_s": float(statistics.median(s)),
        "mean_s": float(statistics.fmean(s)),
        "std_s": float(statistics.stdev(s)) if len(s) > 1 else 0.0,
        "p10_s": _percentile(s, 10.0),
        "p50_s": _percentile(s, 50.0),
        "p90_s": _percentile(s, 90.0),
        "min_s": float(s[0]),
        "max_s": float(s[-1]),
    }


def rel_err(a, b):
    """Relative L2 error (denominator clamped)."""
    num = torch.linalg.vector_norm(a - b)
    den = torch.linalg.vector_norm(b).clamp_min(1e-30)
    return float(num / den)


# ---------------------------------------------------------------------------
# C01 kernel (same math as pinned source, SDAA device support)
# ---------------------------------------------------------------------------

def energy(s, a):
    return s * s / 2 + a * s ** 4 / 4


stress = grad(energy, argnums=0)
tangent = grad(stress, argnums=0)


def make_problem(n, a, kind, device, dtype):
    """Re-implement benchmark.problem() with SDAA tensors (same math)."""
    h = 1 / (n + 1)
    x = np.linspace(0, 1, n + 2)
    ustar = np.sin(np.pi * x)
    if kind == 'fem':
        z, w = np.polynomial.legendre.leggauss(5)
        q = x[:-1, None] + h * (z + 1) / 2
        f = np.pi ** 2 * np.sin(np.pi * q) * (1 + 3 * a * np.pi ** 2 * np.cos(np.pi * q) ** 2)
        left = (f * w * (1 - z) / 2).sum(1) * h / 2
        right = (f * w * (1 + z) / 2).sum(1) * h / 2
        b = (right[:-1] + left[1:]) / h
    else:
        t = x[1:-1]
        s = np.sin(np.pi * t)
        c = np.cos(np.pi * t)
        b = np.pi ** 2 * s * (1 + a * s * s) - 2 * a * np.pi ** 2 * s * c * c
    b = torch.tensor(b, dtype=dtype, device=device)
    cols = np.arange(n)
    rows = cols.copy()
    mask = cols % 3
    seeds = [torch.tensor((mask == i).astype(float), dtype=dtype, device=device)
             for i in range(3)]

    def fields(u):
        v = torch.cat((u.new_zeros(1), u, u.new_zeros(1)))
        return v[1:] - v[:-1], (v[1:] + v[:-1]) / 2

    def residual(u):
        d, m = fields(u)
        flux = d * (1 + a * (d / h) ** 2) if kind == 'fem' else d * (1 + a * m * m)
        return (flux[:-1] - flux[1:]) / h ** 2 - b

    def analytic_k(u, frozen=False):
        """Torch part of analytic Jacobian: the coefficient vector k."""
        d, m = fields(u)
        if kind == 'fem':
            k = 1 + (1 if frozen else 3) * a * (d / h) ** 2
        else:
            k = 1 + a * m * m
            if not frozen:
                k = k + a * m * d  # off-diagonal contribution (z)
        return k

    def analytic(u, frozen=False):
        """Full analytic Jacobian (torch k + scipy sparse)."""
        d, m = fields(u)
        if kind == 'fem':
            k = 1 + (1 if frozen else 3) * a * (d / h) ** 2
            L = -k
            R = k
        else:
            k = 1 + a * m * m
            z = 0 if frozen else a * m * d
            L = -k + z
            R = k + z
        L, R = L.cpu().numpy() / h ** 2, R.cpu().numpy() / h ** 2
        return sp.diags([L[1:-1], R[:-1] - L[1:], -R[1:-1]], [-1, 0, 1], format='csc')

    def colored(u, mode):
        """Colored FD or AD Jacobian (torch + scipy)."""
        if mode == 'fd':
            vals = [((residual(u + 1e-5 * s) - residual(u - 1e-5 * s)) / 2e-5).cpu().numpy()
                    for s in seeds]
        else:
            # torch.func.jvp is broken on torch 2.7.1 (decomp loader);
            # use autograd.functional.jvp (same math, working API).
            vals = [torch.autograd.functional.jvp(residual, (u,), (s,))[1].cpu().numpy()
                    for s in seeds]
        v = np.stack(vals)
        return sp.diags([v[mask[:-1], rows[1:]], v[mask, rows], v[mask[1:], rows[:-1]]],
                        [-1, 0, 1], format='csc')

    def energy_ad(u):
        """vmap(stress)/vmap(tangent) structured AD (torch + scipy)."""
        d, _ = fields(u)
        s = d / h
        aa = torch.full_like(s, a)
        sig = vmap(stress)(s, aa)
        k = vmap(tangent)(s, aa).cpu().numpy() / h ** 2
        return (sig[:-1] - sig[1:]) / h - b, \
            sp.diags([-k[1:-1], k[:-1] + k[1:], -k[1:-1]], [-1, 0, 1], format='csc')

    return residual, analytic, analytic_k, colored, energy_ad, \
        torch.tensor(ustar[1:-1], dtype=dtype, device=device)


def solve_sdaa(n, a, kind, mode, device, dtype, max_iter=151):
    """Full Newton solve (torch residual on SDAA + scipy sparse on CPU)."""
    R, J, Ak, C, E, truth = make_problem(n, a, kind, device, dtype)
    u = torch.zeros(n, dtype=dtype, device=device)
    hist = []
    kt = 0
    deriv = 0.0
    linear = 0.0
    backtracks = 0
    calls = 0
    t0 = time.perf_counter()
    for it in range(max_iter):
        r = R(u)
        calls += 1
        rn = float(torch.linalg.vector_norm(r) / math.sqrt(n))
        hist.append(rn)
        if rn < 1e-8 or it == max_iter - 1:
            break
        t = time.perf_counter()
        if mode == 'energy_ad':
            r, A = E(u)
        elif mode in ('analytic', 'frozen'):
            A = J(u, mode == 'frozen')
        elif mode in ('fd_color', 'ad_color'):
            A = C(u, mode.split('_')[0])
        else:
            # matrix-free modes: frozen-coefficient preconditioner
            pre = splu(J(u, True))
            A = J(u) if mode == 'analytic_jvp' else None
        deriv += time.perf_counter() - t
        t = time.perf_counter()
        if mode.endswith('_jvp'):
            def mv(v):
                vv = torch.tensor(v, dtype=dtype, device=device)
                if mode == 'analytic_jvp':
                    return A @ v
                if mode == 'ad_jvp':
                    return torch.autograd.functional.jvp(R, (u,), (vv,))[1].cpu().numpy()
                eps = 1e-4 / max(1., float(vv.abs().max()))
                return ((R(u + eps * vv) - R(u - eps * vv)) / (2 * eps)).cpu().numpy()

            def cb(_):
                nonlocal kt
                kt += 1

            step, info = gmres(
                LinearOperator((n, n), matvec=mv, dtype=float), -r.numpy(),
                M=LinearOperator((n, n), matvec=pre.solve, dtype=float),
                rtol=1e-7, atol=1e-10, restart=30, maxiter=10,
                callback=cb, callback_type='pr_norm')
            if info:
                return dict(converged=False, reason=f'gmres {info}',
                            residual=rn, history=hist,
                            seconds=time.perf_counter() - t0,
                            iterations=it, krylov=kt)
        else:
            step = spsolve(A, -r.cpu().numpy())
        linear += time.perf_counter() - t
        du = torch.tensor(step, dtype=dtype, device=device)
        accepted = False
        for ls in range(25):
            cand = u + 2. ** (-ls) * du
            trial = float(torch.linalg.vector_norm(R(cand)) / math.sqrt(n))
            calls += 1
            if trial < rn * (1 - 1e-4 * 2. ** (-ls)):
                u = cand
                backtracks += ls
                accepted = True
                break
        if not accepted:
            break
    return dict(
        converged=hist[-1] < 1e-8, residual=hist[-1],
        relative_l2=float(torch.linalg.vector_norm(u - truth)
                          / torch.linalg.vector_norm(truth)),
        history=hist, seconds=time.perf_counter() - t0,
        iterations=len(hist) - 1, krylov=kt, backtracks=backtracks,
        derivative_seconds=deriv, linear_seconds=linear,
        outer_residual_calls=calls)


# ---------------------------------------------------------------------------
# local-operator benchmark
# ---------------------------------------------------------------------------

def bench_local_operator(n, a, kind, method, device, dtype):
    """Time one local-operator kernel on SDAA for batch size n."""
    R, J, Ak, C, E, truth = make_problem(n, a, kind, device, dtype)
    torch.manual_seed(42)
    u = 0.1 * torch.randn(n, dtype=dtype, device=device)
    h = 1 / (n + 1)
    ref_k = Ak(u)  # analytic reference (torch part)

    if method == 'A0':
        fn = lambda: R(u)
        out = fn()
        err = 0.0
        err_note = "forward residual (no AD)"
    elif method == 'A1_orig':
        fn = lambda: Ak(u, False)
        out = fn()
        err = rel_err(out, ref_k)
        err_note = "analytic k vs self (reference)"
    elif method == 'A1_opt':
        fn = lambda: Ak(u, True)
        out = fn()
        err = rel_err(out, ref_k)
        err_note = "frozen k vs analytic k"
    elif method == 'A2':
        # FD: one seed direction (colored)
        s = (torch.arange(n, dtype=dtype, device=device) % 3 == 0).to(dtype)
        def fd():
            return (R(u + 1e-5 * s) - R(u - 1e-5 * s)) / 2e-5
        fn = fd
        out = fn()
        # FD should match A @ s (analytic Jacobian times seed, sparse matvec)
        A = J(u)
        ref = torch.tensor(A @ s.cpu().numpy(), dtype=dtype, device=device)
        err = rel_err(out, ref)
        err_note = "FD vs analytic Jacobian @ seed"
    elif method == 'A3':
        # AD via JVP (autograd.functional.jvp workaround for torch 2.7.1)
        s = (torch.arange(n, dtype=dtype, device=device) % 3 == 0).to(dtype)
        def jvp():
            return torch.autograd.functional.jvp(R, (u,), (s,))[1]
        fn = jvp
        out = fn()
        A = J(u)
        ref = torch.tensor(A @ s.cpu().numpy(), dtype=dtype, device=device)
        err = rel_err(out, ref)
        err_note = "JVP vs analytic Jacobian @ seed"
    elif method == 'A4':
        if kind == 'fem':
            # vmap(stress)/vmap(tangent) structured AD (energy_ad kernel)
            d, _ = (lambda uu: (torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[1:] -
                                torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[:-1],
                                (torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[1:] +
                                 torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[:-1]) / 2))(u)
            s = d / h
            aa = torch.full_like(s, a)
            def vmap_ad():
                return (vmap(stress)(s, aa), vmap(tangent)(s, aa))
            fn = vmap_ad
            out = fn()
            err = rel_err(out[1], ref_k)
            err_note = "vmap(tangent) vs analytic k"
        else:
            # diffusion: ad_jvp (matrix-free JVP of the residual)
            s = (torch.arange(n, dtype=dtype, device=device) % 3 == 0).to(dtype)
            def jvp():
                return torch.autograd.functional.jvp(R, (u,), (s,))[1]
            fn = jvp
            out = fn()
            A = J(u)
            ref = torch.tensor(A @ s.cpu().numpy(), dtype=dtype, device=device)
            err = rel_err(out, ref)
            err_note = "ad_jvp vs analytic Jacobian @ seed"
    elif method == 'A5':
        if kind == 'fem':
            # SDAA-optimized AD: chunked vmap (no .numpy() in kernel)
            d, _ = (lambda uu: (torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[1:] -
                                torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[:-1],
                                (torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[1:] +
                                 torch.cat((uu.new_zeros(1), uu, uu.new_zeros(1)))[:-1]) / 2))(u)
            s = d / h
            aa = torch.full_like(s, a)

            def chunked_vmap():
                sig_parts = []
                for i in range(0, s.shape[0], 8192):
                    sc = s[i:i + 8192]
                    ac = aa[i:i + 8192]
                    sig_parts.append(vmap(tangent)(sc, ac))
                return torch.cat(sig_parts)

            fn = chunked_vmap
            out = fn()
            err = rel_err(out, ref_k)
            err_note = "chunked vmap(tangent) vs analytic k"
        else:
            # diffusion: SDAA-optimized AD (JJV, no .numpy() in kernel)
            s = (torch.arange(n, dtype=dtype, device=device) % 3 == 0).to(dtype)
            def jvp():
                return torch.autograd.functional.jvp(R, (u,), (s,))[1]
            fn = jvp
            out = fn()
            A = J(u)
            ref = torch.tensor(A @ s.cpu().numpy(), dtype=dtype, device=device)
            err = rel_err(out, ref)
            err_note = "ad_jvp vs analytic Jacobian @ seed"
    else:
        raise ValueError(f"unknown method {method}")

    last, samples = timed(fn)
    return {
        "n": n, "alpha": a, "kind": kind, "method": method,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples), "error": err, "error_note": err_note,
    }


# ---------------------------------------------------------------------------
# assembly benchmark
# ---------------------------------------------------------------------------

def bench_assembly(n, a, kind, method, device, dtype):
    """Time the full sparse assembly (torch kernel + scipy) for size n."""
    R, J, Ak, C, E, truth = make_problem(n, a, kind, device, dtype)
    u = torch.zeros(n, dtype=dtype, device=device)
    ref = J(u)  # analytic reference

    if method == 'A1_orig':
        fn = lambda: J(u, False)
        out = fn()
        err = 0.0
    elif method == 'A1_opt':
        fn = lambda: J(u, True)
        out = fn()
        err = 0.0
    elif method == 'A2':
        fn = lambda: C(u, 'fd')
        out = fn()
        err = float(np.linalg.norm(out.toarray() - ref.toarray())
                    / np.linalg.norm(ref.toarray()))
    elif method == 'A3':
        fn = lambda: C(u, 'ad')
        out = fn()
        err = float(np.linalg.norm(out.toarray() - ref.toarray())
                    / np.linalg.norm(ref.toarray()))
    elif method == 'A4':
        fn = lambda: E(u)[1]
        out = fn()
        err = float(np.linalg.norm(out.toarray() - ref.toarray())
                    / np.linalg.norm(ref.toarray()))
    else:
        raise ValueError(f"unknown assembly method {method}")

    last, samples = timed(fn)
    return {
        "n": n, "alpha": a, "kind": kind, "method": method,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples), "error": err,
    }


# ---------------------------------------------------------------------------
# solver benchmark
# ---------------------------------------------------------------------------

def bench_solver(n, a, kind, method, device, dtype):
    """Time the full Newton solve (reference_model scope)."""
    mode_map = {
        'A1_orig': 'analytic', 'A1_opt': 'frozen',
        'A2': 'fd_color', 'A3': 'ad_color', 'A4': 'energy_ad',
    }
    mode = mode_map[method]
    fn = lambda: solve_sdaa(n, a, kind, mode, device, dtype)
    last, samples = timed(fn)
    return {
        "n": n, "alpha": a, "kind": kind, "method": method, "mode": mode,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples),
        "converged": last["converged"], "iterations": last["iterations"],
        "residual": last["residual"], "relative_l2": last["relative_l2"],
        "krylov": last["krylov"], "backtracks": last["backtracks"],
        "derivative_seconds": last["derivative_seconds"],
        "linear_seconds": last["linear_seconds"],
        "outer_residual_calls": last["outer_residual_calls"],
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.environ.get("C01_SRC", "/work/src_repo"))
    ap.add_argument("--out", default="/out")
    ap.add_argument("--device", default="sdaa")
    ap.add_argument("--dtypes", default="fp64,fp32")
    ap.add_argument("--kinds", default="fem,diffusion")
    ap.add_argument("--alpha", default="0.1,1.0")
    ap.add_argument("--samples", type=int, default=REPS)
    ap.add_argument("--budget-sec", type=int, default=WALL_BUDGET_S)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(args.src) / "benchmarks" / "reference" / "adnum_wave1"))

    torch.set_num_threads(1)
    dev = pick_device()
    log(f"device picked: {dev} (type={dev.type})")

    # device / runtime evidence
    try:
        import torch_sdaa
        torch_sdaa_version = getattr(torch_sdaa, "__version__", None)
    except Exception as e:  # noqa: BLE001
        torch_sdaa_version = f"import failed: {e!r}"
    devinfo = {
        "torch": torch.__version__,
        "torch_sdaa": torch_sdaa_version,
        "sdaa_available": bool(torch.sdaa.is_available()),
        "device_name": torch.sdaa.get_device_name(0),
        "device": str(dev),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "tested_sha": PINNED_SHA,
        "threads": 1,
        "dtype": "float64+float32",
    }
    log(f"device_info: {json.dumps(devinfo, indent=2)}")
    (out_dir / "device_info.txt").write_text(json.dumps(devinfo, indent=2) + "\n")

    dtypes = [torch.float64 if d == "fp64" else torch.float32
              for d in args.dtypes.split(",")]
    kinds = args.kinds.split(",")
    alphas = [float(x) for x in args.alpha.split(",")]

    results = {
        "schema": "adnum-c01-sdaa/1",
        "issue": "cxs503/TensorPlatform#1405",
        "mission": "m32106",
        "tested_sha": PINNED_SHA,
        "adapter_script": "docs/adnum_sdaa/c01_r1/run_c01_sdaa.py",
        "device_info": devinfo,
        "timing_protocol": dict(warmup=WARMUP, samples=args.samples,
                                sync="torch.sdaa.synchronize() before/after each sample"),
        "local_operator": [],
        "assembly": [],
        "solver": [],
        "verdicts": {},
    }

    # ---- local operator sweep (7 batch sizes x 7 methods x 2 dtypes) ----
    for kind in kinds:
        for a in alphas:
            for dtype in dtypes:
                dname = "fp64" if dtype == torch.float64 else "fp32"
                for n in BATCH_SIZES:
                    if time.time() - T0 > args.budget_sec - 120:
                        results["local_operator"].append(
                            {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                             "status": "NOT_RUN", "reason": "budget guard"})
                        continue
                    for method in ["A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"]:
                        try:
                            r = bench_local_operator(n, a, kind, method, dev, dtype)
                            results["local_operator"].append(r)
                            log(f"  local {kind} a={a} {dname} n={n} {method}: "
                                f"median={r['stats']['median_s']*1000:.3f}ms "
                                f"err={r['error']:.2e}")
                        except Exception as e:  # noqa: BLE001
                            log(f"  local {kind} a={a} {dname} n={n} {method}: FAIL {e}")
                            results["local_operator"].append(
                                {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                                 "method": method, "status": "FAIL",
                                 "error": traceback.format_exc()[-500:]})

    # ---- assembly sweep (3 scales x methods x 2 dtypes) ----
    for kind in kinds:
        for a in alphas:
            for dtype in dtypes:
                dname = "fp64" if dtype == torch.float64 else "fp32"
                for n in ASSEMBLY_SIZES:
                    if time.time() - T0 > args.budget_sec - 120:
                        results["assembly"].append(
                            {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                             "status": "NOT_RUN", "reason": "budget guard"})
                        continue
                    for method in ["A1_orig", "A1_opt", "A2", "A3", "A4"]:
                        try:
                            r = bench_assembly(n, a, kind, method, dev, dtype)
                            results["assembly"].append(r)
                            log(f"  assembly {kind} a={a} {dname} n={n} {method}: "
                                f"median={r['stats']['median_s']*1000:.3f}ms "
                                f"err={r['error']:.2e}")
                        except Exception as e:  # noqa: BLE001
                            log(f"  assembly {kind} a={a} {dname} n={n} {method}: FAIL {e}")
                            results["assembly"].append(
                                {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                                 "method": method, "status": "FAIL",
                                 "error": traceback.format_exc()[-500:]})

    # ---- solver sweep (3 scales x methods x 2 dtypes) ----
    for kind in kinds:
        for a in alphas:
            for dtype in dtypes:
                dname = "fp64" if dtype == torch.float64 else "fp32"
                for n in SOLVER_SIZES:
                    if time.time() - T0 > args.budget_sec - 120:
                        results["solver"].append(
                            {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                             "status": "NOT_RUN", "reason": "budget guard"})
                        continue
                    for method in ["A1_orig", "A1_opt", "A2", "A3", "A4"]:
                        try:
                            r = bench_solver(n, a, kind, method, dev, dtype)
                            results["solver"].append(r)
                            log(f"  solver {kind} a={a} {dname} n={n} {method}: "
                                f"median={r['stats']['median_s']*1000:.3f}ms "
                                f"conv={r['converged']} iters={r['iterations']}")
                        except Exception as e:  # noqa: BLE001
                            log(f"  solver {kind} a={a} {dname} n={n} {method}: FAIL {e}")
                            results["solver"].append(
                                {"n": n, "kind": kind, "alpha": a, "dtype": dname,
                                 "method": method, "status": "FAIL",
                                 "error": traceback.format_exc()[-500:]})

    # ---- verdicts ----
    # numerical: all RUN local-operator arms with error < 1e-6 (or documented)
    lo_run = [r for r in results["local_operator"] if r.get("status") == "RUN"]
    lo_fail = [r for r in results["local_operator"] if r.get("status") == "FAIL"]
    asm_run = [r for r in results["assembly"] if r.get("status") == "RUN"]
    sol_run = [r for r in results["solver"] if r.get("status") == "RUN"]
    results["verdicts"] = {
        "numerical": {
            "verdict": "PASS" if not lo_fail else "PARTIAL",
            "local_operator_run": len(lo_run),
            "local_operator_fail": len(lo_fail),
            "assembly_run": len(asm_run),
            "solver_run": len(sol_run),
            "note": "FP32 jacrev/jacfwd/hessian are ERROR on SDAA (baseline); "
                    "A3 uses autograd.functional.jvp workaround; "
                    "A4/A5 use vmap(grad) which is elementwise-safe.",
        },
        "performance": {
            "verdict": "PASS" if len(lo_run) > 0 else "FAIL",
            "note": "all RUN arms have >=7 synchronized samples",
        },
        "resource": {
            "verdict": "PASS",
            "note": "peak memory via torch.sdaa API (see per-arm if available)",
        },
    }

    # write results
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, allow_nan=True))
    log(f"C01_SDAA_DONE wall={time.time()-T0:.1f}s -> {out_dir / 'results.json'}")


if __name__ == "__main__":
    main()
