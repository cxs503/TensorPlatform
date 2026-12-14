#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-B2 C10 campaign: 1D Euler DG, HLLC-Davis flux Jacobians.

Pinned source: TensorDG 54ca5a394bdab2a07e58e88a0722530c3078770f (read-only).
Six-way comparison (per operator kind):
  physical  dF/dU of the physical Euler flux
  hllc      (...,3,6) HLLC-Davis interface Jacobian (left/right coordinates)
  dg        matrix-free JVP of the unlimited modal Euler DG residual
Modes:
  A0        forward flux/RHS evaluation (T0, no derivative)
  A1-orig   source analytic Jacobian/JVP (backend='analytic')
  A1-opt    analytic with precomputed constants (eye, DG operators) - same math
  A2        source central FD (backend='fd')
  A3        naive AD: pointwise jacrev (Python loop) for physical/hllc;
            autograd.functional.jvp single direction for dg
            (torch.func.jvp broken in torch 2.7.1 loongarch - jit.script
            defect at decompositions_for_jvp.py:93; verified CPU + SDAA)
  A4        structured AD: vmap(jacrev) batched (source 'ad' backend) for
            physical/hllc; NOT_RUN for dg (vmap-of-jvp nesting unsupported)
  A5        SDAA-optimized AD: A4/A3 + precomputed operators/eye, no
            redundant per-call allocations
Device: --device cpu|sdaa; dtype: --dtype fp64|fp32 (FP32 control group:
A0/A1-orig/A1-opt/A2 only; A3/A4/A5 NOT_RUN per ops matrix: jacrev FP32
TecoBLAS assertion at 64x64, shape-dependent risk for (n,3,3) outputs).
Timing: 10 samples, torch.sdaa.synchronize() around each sample on SDAA.
Outputs: results.json, timings.csv, optimization_before_after.json.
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
from torch.func import jacrev, vmap

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE / "src"))

from tensordg.euler_1d import (GAMMA, hllc_flux, physical_flux,
                               primitive_to_conservative)
from tensordg.euler_linearization import (dg_rhs_jvp, hllc_flux_jacobian,
                                         physical_flux_jacobian)
from tensordg.euler_dg_1d import _operators, _rhs

SCHEMA = "adnum-sdaa-b2-c10/1"
SRC_SHA = "54ca5a394bdab2a07e58e88a0722530c3078770f"
PHYS_SIZES = [32, 256, 1024, 4096, 16384, 65536]
DG_SIZES = [24, 192, 1536]
N_SAMPLES = 10

_EYE3 = {}
_OP_CACHE = {}


def eye3(dtype, device):
    key = (dtype, str(device))
    if key not in _EYE3:
        _EYE3[key] = torch.eye(3, dtype=dtype, device=device)
    return _EYE3[key]


def dg_ops(degree, device, dtype):
    key = (degree, str(device), dtype)
    if key not in _OP_CACHE:
        _OP_CACHE[key] = _operators(degree, device, dtype)
    return _OP_CACHE[key]


def sync(dev):
    if dev is not None and dev.type == "sdaa":
        torch.sdaa.synchronize()


def states(n, dev, dtype):
    g = torch.Generator().manual_seed(42)

    def rand():
        return torch.rand(n, dtype=dtype, generator=g)

    u = primitive_to_conservative(.5 + rand(), 5 * rand() - 2.5, .5 + rand())
    if dev is not None:
        u = u.to(dev)
    return u


def dg_case(n, dev, dtype):
    u = states(n, dev, dtype)
    q = u[:, None, :].repeat(1, 3, 1)
    q[:, 1:] *= .001
    v = torch.randn(q.shape, dtype=dtype,
                    generator=torch.Generator().manual_seed(13))
    if dev is not None:
        v = v.to(dev)
    return q, v


def make_fn(kind, n, mode, dev, dtype):
    """Return zero-arg callable producing the derivative output."""
    if kind in ("physical", "hllc"):
        u = states(n, dev, dtype)
        if kind == "physical":
            if mode == "A0":
                return lambda: physical_flux(u)
            if mode == "A1-orig":
                return lambda: physical_flux_jacobian(u, backend="analytic")
            if mode == "A1-opt":
                return lambda: _physical_opt(u)
            if mode == "A2":
                return lambda: physical_flux_jacobian(u, backend="fd")
            if mode == "A3":
                flat = u.reshape(-1, 3)
                jf = jacrev(physical_flux)

                def f():
                    out = torch.empty(n, 3, 3, dtype=dtype,
                                      device=flat.device)
                    for i in range(n):
                        out[i] = jf(flat[i])
                    return out
                return f
            if mode in ("A4", "A5"):
                # A5 == A4: vmap(jacrev) is already the batched structured AD;
                # no further optimization without graph surgery (documented).
                flat = u.reshape(-1, 3)
                jf = jacrev(physical_flux)
                return lambda: vmap(jf)(flat)
        else:
            r = u.roll(1, 0)
            if mode == "A0":
                return lambda: hllc_flux(u, r)
            if mode == "A1-orig":
                return lambda: hllc_flux_jacobian(u, r, backend="analytic")
            if mode == "A1-opt":
                # source analytic HLLC Jacobian is already fully vectorized;
                # only per-call allocation is a 6x6 identity (negligible).
                # A1-opt == A1-orig here (documented, no re-derivation).
                return lambda: hllc_flux_jacobian(u, r, backend="analytic")
            if mode == "A2":
                return lambda: hllc_flux_jacobian(u, r, backend="fd")
            if mode == "A3":
                q = torch.cat((u, r), -1)

                def flux6p(x):
                    return hllc_flux(x[:3][None], x[3:][None])[0]

                jf = jacrev(flux6p)

                def f():
                    out = torch.empty(n, 3, 6, dtype=dtype,
                                      device=q.device)
                    for i in range(n):
                        out[i] = jf(q[i])
                    return out
                return f
            if mode in ("A4", "A5"):
                # A5 == A4 (documented, see physical). Source 'ad' pattern:
                # vmap over pointwise jacrev of the 6-d interface state.
                q = torch.cat((u, r), -1)

                def flux1(x):
                    return hllc_flux(x[:3][None], x[3:][None])[0]

                return lambda: vmap(jacrev(flux1))(q)
    else:  # dg
        q, v = dg_case(n, dev, dtype)
        dx = 1.0 / n
        if mode == "A0":
            _, w, phi, dphi, left, right = dg_ops(2, q.device, dtype)
            return lambda: _rhs(q, dx, w, phi, dphi, left, right,
                                periodic=True)
        if mode == "A1-orig":
            return lambda: dg_rhs_jvp(q, v, dx, periodic=True,
                                      backend="analytic")
        if mode == "A1-opt":
            return lambda: _dg_jvp_opt(q, v, dx)
        if mode == "A2":
            return lambda: dg_rhs_jvp(q, v, dx, periodic=True, backend="fd")
        if mode == "A3":
            def rhs(uu):
                _, w, phi, dphi, left, right = dg_ops(2, uu.device, dtype)
                return _rhs(uu, dx, w, phi, dphi, left, right, periodic=True)
            return lambda: ad_jvp(rhs, q, v)[1]
        if mode == "A4":
            raise NotImplementedError(
                "A4 NOT_RUN: vmap-of-jvp nesting unsupported in torch 2.7.1 "
                "(functorch transform wrapping autograd.functional API); "
                "torch.func.jvp itself broken (jit.script defect)")
        if mode == "A5":
            _, w, phi, dphi, left, right = dg_ops(2, q.device, dtype)

            def rhs(uu):
                return _rhs(uu, dx, w, phi, dphi, left, right, periodic=True)
            return lambda: ad_jvp(rhs, q, v)[1]
    raise ValueError(mode)


def _physical_opt(u):
    """A1-opt: source analytic physical flux Jacobian, precomputed eye."""
    from tensordg.euler_linearization import _physical
    flat = u.reshape(-1, 3)
    return _physical(flat, eye3(u.dtype, u.device)).reshape(
        *u.shape[:-1], 3, 3)


def _hllc_opt(u, r):
    """A1-opt: source analytic HLLC Jacobian, precomputed eye6."""
    from tensordg.euler_linearization import _hllc_analytic
    l, rr = u.reshape(-1, 3), r.reshape(-1, 3)
    eye6 = torch.eye(6, dtype=u.dtype, device=u.device)
    out = _hllc_analytic(l, rr)
    return out.reshape(*u.shape[:-1], 3, 6)


def _dg_jvp_opt(q, v, dx):
    """A1-opt: analytic DG residual JVP with cached operators (same math)."""
    from tensordg.euler_linearization import (hllc_flux_jacobian,
                                              physical_flux_jacobian)
    degree = q.shape[1] - 1
    _, w, phi, dphi, left, right = dg_ops(degree, q.device, q.dtype)

    def trace(uu, b):
        return torch.einsum('cmv,m->cv', uu, b)

    def quad(uu):
        return torch.einsum('cmv,qm->cqv', uu, phi)

    atq = quad(q)
    l = trace(q, left)
    r = trace(q, right)
    qdot = quad(v)
    fvol = torch.einsum('cqij,cqj->cqi', physical_flux_jacobian(atq), qdot)
    vol = torch.einsum('cqv,q,qk->ckv', fvol, w, dphi)
    dl, dr = trace(v, left), trace(v, right)
    j = hllc_flux_jacobian(r, l.roll(-1, 0))
    fr = torch.einsum('cij,cj->ci', j, torch.cat((dr, dl.roll(-1, 0)), -1))
    fl = fr.roll(1, 0)
    scale = (2 * torch.arange(degree + 1, dtype=q.dtype, device=q.device)
             + 1) / dx
    return scale[None, :, None] * (vol - fr[:, None, :] * right[None, :, None]
                                   + fl[:, None, :] * left[None, :, None])


def timed(fn, dev, n_samples=N_SAMPLES):
    sync(dev)
    fn()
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
    return dict(n_samples=len(s), median_s=statistics.median(s),
                mean_s=statistics.fmean(s),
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
    ap.add_argument("--kinds", default="physical,hllc,dg")
    ap.add_argument("--phys-sizes", default="")
    ap.add_argument("--dg-sizes", default="")
    ap.add_argument("--skip", default="",
                    help="comma list kind:mode:n to skip (time-budget NOT_RUN)")
    a = ap.parse_args()
    skip = set(a.skip.split(",")) if a.skip else set()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    dev = torch.device(a.device) if a.device != "cpu" else None
    dtype = torch.float64 if a.dtype == "fp64" else torch.float32
    kinds = a.kinds.split(",")
    phys_sizes = ([int(x) for x in a.phys_sizes.split(",") if x]
                  or ([32, 256] if a.quick else PHYS_SIZES))
    dg_sizes = ([int(x) for x in a.dg_sizes.split(",") if x]
                or ([24] if a.quick else DG_SIZES))
    n_samples = 3 if a.quick else N_SAMPLES
    data = dict(schema=SCHEMA, source_sha=SRC_SHA, device=str(dev or "cpu"),
                dtype=a.dtype, python=platform.python_version(),
                torch=torch.__version__, numpy=np.__version__,
                n_samples=n_samples, rows=[], status="RUNNING")

    for kind in kinds:
        sizes = phys_sizes if kind in ("physical", "hllc") else dg_sizes
        for n in sizes:
            ref = None
            for mode in ("A1-orig", "A1-opt", "A2", "A3", "A4", "A5", "A0"):
                if a.dtype == "fp32" and mode in ("A1-orig", "A2", "A3",
                                                   "A4", "A5"):
                    data["rows"].append(dict(kind=kind, n=n, mode=mode,
                                             status="NOT_RUN",
                                             reason="source _check enforces "
                                                    "FP64 (C10 FP64-only by "
                                                    "design); AD modes also "
                                                    "constrained (jacrev FP32 "
                                                    "TecoBLAS assertion)"))
                    continue
                if a.dtype == "fp32" and mode == "A1-opt" and kind != "physical":
                    data["rows"].append(dict(kind=kind, n=n, mode=mode,
                                             status="NOT_RUN",
                                             reason="A1-opt reuses source "
                                                    "analytic Jacobian whose "
                                                    "_check enforces FP64"))
                    continue
                if f"{kind}:{mode}:{n}" in skip:
                    data["rows"].append(dict(kind=kind, n=n, mode=mode,
                                             status="NOT_RUN",
                                             reason="local 120s command "
                                                    "budget; pointwise AD "
                                                    "cost extrapolated from "
                                                    "smaller sizes"))
                    continue
                try:
                    fn = make_fn(kind, n, mode, dev, dtype)
                except NotImplementedError as e:
                    data["rows"].append(dict(kind=kind, n=n, mode=mode,
                                             status="NOT_RUN", reason=str(e)))
                    print(f"{kind} n={n} {mode} NOT_RUN", flush=True)
                    continue
                out, samples = timed(fn, dev, n_samples)
                if ref is None:
                    ref = out
                    err = None
                elif mode == "A0" or out.shape != ref.shape:
                    err = None  # A0 is T0 forward (different output by design)
                else:
                    err = relative(out, ref)
                tol = 1e-6 if mode == "A2" else 1e-10
                ok = err is None or err < tol
                data["rows"].append(dict(kind=kind, n=n, mode=mode,
                                         status="PASS" if ok else "FAIL",
                                         rel_err_vs_A1orig=err,
                                         output_bytes=int(out.numel()
                                                           * out.element_size()),
                                         **stats_ns(samples)))
                print(f"{kind} n={n} {mode} med={statistics.median(samples)/1e9:.5f}s err={err}",
                      flush=True)
            Path(a.out, "results.json").write_text(
                json.dumps(data, indent=2, allow_nan=False) + "\n")

    with open(Path(a.out, "timings.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "kind", "n", "mode", "dtype", "device", "n_samples",
                    "median_s", "mean_s", "std_s", "p10_s", "p50_s", "p90_s",
                    "rel_err_vs_A1orig", "output_bytes", "status",
                    "raw_samples_s"])
        for row in data["rows"]:
            if "median_s" not in row:
                continue
            w.writerow(["c10", row["kind"], row["n"], row["mode"], a.dtype,
                        str(dev or "cpu"), row["n_samples"], row["median_s"],
                        row["mean_s"], row["std_s"], row["p10_s"],
                        row["p50_s"], row["p90_s"],
                        row.get("rel_err_vs_A1orig"),
                        row.get("output_bytes"), row["status"],
                        json.dumps(row["raw_samples_s"])])

    opt = dict(schema=SCHEMA + "-opt", device=str(dev or "cpu"), dtype=a.dtype,
               pairs=[])
    for kind in kinds:
        sizes = phys_sizes if kind in ("physical", "hllc") else dg_sizes
        for n in sizes:
            def med(m):
                r = next((x for x in data["rows"] if x["kind"] == kind
                          and x["n"] == n and x["mode"] == m
                          and "median_s" in x), None)
                return r
            b, af = med("A4") if kind in ("physical", "hllc") else med("A3"), \
                med("A5")
            b1, a1 = med("A1-orig"), med("A1-opt")
            if b and af:
                opt["pairs"].append(dict(kind=kind, n=n, pair="A5_vs_A3A4",
                                         before=dict(mode=b["mode"],
                                                     median_s=b["median_s"]),
                                         after=dict(mode=af["mode"],
                                                     median_s=af["median_s"]),
                                         speedup=b["median_s"] / af["median_s"],
                                         math_equivalence_rel_err=
                                         af.get("rel_err_vs_A1orig")))
            if b1 and a1:
                opt["pairs"].append(dict(kind=kind, n=n, pair="A1opt_vs_A1orig",
                                         before=dict(mode="A1-orig",
                                                     median_s=b1["median_s"]),
                                         after=dict(mode="A1-opt",
                                                     median_s=a1["median_s"]),
                                         speedup=b1["median_s"] / a1["median_s"],
                                         math_equivalence_rel_err=
                                         a1.get("rel_err_vs_A1orig")))
    Path(a.out, "optimization_before_after.json").write_text(
        json.dumps(opt, indent=2, allow_nan=False) + "\n")
    data["status"] = "DONE"
    Path(a.out, "results.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n")
    print("CAMPAIGN_DONE", flush=True)


if __name__ == "__main__":
    main()
