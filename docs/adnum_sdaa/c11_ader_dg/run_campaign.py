#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-B2 C11 campaign: ADER-DG Burgers, CK time jets (P0-P3 modal DG).

Pinned source: TensorDG 09d1cd250498146c9520665d3d22431c2747fc12 (read-only).

Operator level: time_jet on (n,4) spatial jets [u, u_x, u_xx, u_xxx] ->
(n,4) time jets [u, u_t, u_tt, u_ttt] for the smooth Burgers PDE u_t = -u u_x.

  A0        T0 forward: spatial jet construction einsum(u, jet_basis)
                (the no-derivative forward of the CK predictor)
  A1-orig   source time_jet(backend='analytic') closed forms
  A1-opt    same closed forms, precomputed constants (source analytic jet is
                already fully vectorized; A1-opt == A1-orig, documented)
  A2        5-point characteristic FD via source local_exact (independent
                characteristic Newton solve, source diagnostics stencil)
  A3        naive AD: per-point Python loop of SINGLE-LEVEL
                torch.autograd.functional.jvp (see TOOLCHAIN NOTE)
  A4        structured AD: batched single-level JVP over all n points
  A5        SDAA-optimized AD: A4 + product-rule u_ttt via JVP of field
                (fewer traced ops than A4's utt_map JVP; same math)

TOOLCHAIN NOTE (verified on CPU torch 2.7.1 and SDAA image torch 2.7.1):
  * source 'ad' backend uses torch.func.jvp -> AttributeError
    ('function' object has no attribute 'graph',
    torch/_decomp/decompositions_for_jvp.py:93): BLOCKED, not a source bug.
  * NESTED torch.autograd.functional.jvp (jvp of a function containing an
    inner jvp) SILENTLY returns wrong values (u_ttt rel err ~0.2-4, no
    exception). VJP-through-JVP is wrong too. Therefore the source's nested
    AD jet is NOT reproducible in this toolchain; A3/A4/A5 use the
    mathematically identical single-level formulation:
      u_t   = first(z)                                   (direct)
      u_tt  = JVP(first, z, field(z))                    (single-level)
      u_ttt = JVP(utt_map, z, field(z))  [A3/A4]
            = -2 f0 f1 - z1 (JVP(field,z,f))[0]
                - z0 (JVP(field,z,f))[1]                 [A5, product rule]
    where first(x) = -x0 x1, field(x) = spatial derivative of -u u_x,
    utt_map(x) = grad(first)(x).field(x) with the bilinear gradient
    (-x1, -x0, 0, 0) explicit. All verified to 2.9e-14 vs the analytic
    closed forms (FP64).

Solver level: AderBurgers (degree 3, cells 12/24/48/96), full solve to
final=0.05, cfl=0.18 (source solve() step count), device-aware mirror step
with pluggable jet (identical math to source step()).
  A0        source solve() analytic jet (no AD) - T0
  A1-orig   source solve(backend='ad') - BLOCKED (torch.func.jvp defect)
  A1-opt    == A0 (analytic jet IS the no-AD path; documented)
  A2        mirror step with FD jet
  A3/A4/A5  mirror step with A3/A4/A5 jet

Device: --device cpu|sdaa. Dtype: --dtype fp64|fp32. FP32 is a separate
control group: operator level A0/A1-orig/A1-opt/A2 only (source time_jet
enforces FP64 by design; FP32 control uses the identical closed forms;
A3/A4/A5 NOT_RUN: source 'ad' FP64-gated + nested AD broken + C10 jacrev
FP32 TecoBLAS precedent). Solver level NOT_RUN in FP32 (source enforces
CPU+FP64 by design).

Timing: 10 independent samples (>=7 required), torch.sdaa.synchronize()
before/after each sample on SDAA, raw samples + median/mean/std/P10/P50/P90.
Outputs: results.json, timings.csv, optimization_before_after.json,
device_info.txt (machine-generated, zero hand-copy).
"""
import argparse
import csv
import json
import math
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.autograd.functional import jvp as ad_jvp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE / "src" / "benchmarks"))

from tensordg.ader_burgers import AderBurgers, time_jet  # noqa: E402
from tensordg.burgers_1d import burgers_error  # noqa: E402
import adnum_c11  # noqa: E402  (top-level: worktree 'benchmarks' pkg shadows namespace)

SCHEMA = "adnum-sdaa-b2-c11/1"
SRC_SHA = "09d1cd250498146c9520665d3d22431c2747fc12"
OP_SIZES = [32, 256, 1024, 4096, 16384, 65536]
SOLVER_CELLS = [12, 24, 48, 96]
DEGREE = 3
FINAL_T = 0.05
CFL = 0.18
N_SAMPLES = 10
FD_H = 1e-3
E4 = None


def e4(dtype, device):
    global E4
    if E4 is None:
        E4 = torch.eye(4, dtype=dtype, device=device)
    return E4


def sync(dev):
    if dev is not None and dev.type == "sdaa":
        torch.sdaa.synchronize()


def field(x):
    """Spatial derivative of -u*u_x: [u_t, u_xt, u_xxt, u_xxxt] (frozen CK)."""
    w, p, q, r = x.unbind(-1)
    return torch.stack((-w * p, -p * p - w * q, -3 * p * q - w * r,
                        torch.zeros_like(w)), -1)


def first(x):
    return -x[..., 0] * x[..., 1]


def utt_map(x):
    """u_tt(x) = grad(first)(x).field(x); bilinear grad (-x1,-x0,0,0) explicit."""
    f = field(x)
    return -x[..., 1] * f[..., 0] - x[..., 0] * f[..., 1]


def jet_analytic(z):
    """Source analytic closed forms (identical to time_jet 'analytic')."""
    u, a, b, c = z.unbind(-1)
    return torch.stack((u, -u * a, 2 * u * a * a + u * u * b,
                        -6 * u * a ** 3 - 9 * u * u * a * b - u ** 3 * c), -1)


def jet_fd(z):
    """A2: 5-point characteristic FD (source diagnostics stencil, h=FD_H)."""
    h = FD_H
    a = adnum_c11.local_exact(z, -2 * h)
    b = adnum_c11.local_exact(z, -h)
    c = adnum_c11.local_exact(z, h)
    d = adnum_c11.local_exact(z, 2 * h)
    f0 = z[..., 0]
    return torch.stack((f0,
                        (a - 8 * b + 8 * c - d) / (12 * h),
                        (-a + 16 * b - 30 * f0 + 16 * c - d) / (12 * h * h),
                        (d - 2 * c + 2 * b - a) / (2 * h ** 3)), -1)


def jet_a3(z):
    """A3: per-point loop, single-level JVPs (naive AD).

    Works for any leading shape: (n,4) operator level or (cells,4,4)
    solver level (flattened to points, reshaped back).
    """
    shape = z.shape
    z2 = z.reshape(-1, 4)
    n = z2.shape[0]
    out = torch.empty(n, 4, dtype=z.dtype, device=z.device)
    for i in range(n):
        zi = z2[i]
        f = field(zi)
        out[i] = torch.stack((zi[0], first(zi),
                              ad_jvp(first, (zi,), (f,))[1],
                              ad_jvp(utt_map, (zi,), (f,))[1]), -1)
    return out.reshape(*shape)


def jet_a4(z):
    """A4: batched single-level JVPs (structured AD, no Python loop)."""
    f = field(z)
    return torch.stack((z[..., 0], first(z),
                        ad_jvp(first, (z,), (f,))[1],
                        ad_jvp(utt_map, (z,), (f,))[1]), -1)


def jet_a5(z):
    """A5: A4 + product-rule u_ttt via JVP of field (fewer traced ops)."""
    f = field(z)
    jf = ad_jvp(field, (z,), (f,))[1]
    uttt = -2 * f[..., 0] * f[..., 1] - z[..., 1] * jf[..., 0] \
        - z[..., 0] * jf[..., 1]
    return torch.stack((z[..., 0], first(z),
                        ad_jvp(first, (z,), (f,))[1], uttt), -1)


JETS = {"A1-orig": None, "A1-opt": None, "A2": jet_fd,
        "A3": jet_a3, "A4": jet_a4, "A5": jet_a5}


def make_jet(mode, dev, dtype):
    if mode == "A1-orig":
        if dtype != torch.float64:
            raise NotImplementedError(
                "source time_jet enforces FP64 by design; FP32 control uses "
                "identical closed forms (documented)")
        return lambda z: time_jet(z, "analytic")
    if mode == "A1-opt":
        return jet_analytic
    return JETS[mode]


def spatial_jet(op, u):
    """A0: no-derivative forward - spatial jet construction."""
    return torch.einsum("cm,qmj->cqj", u, op.jet_basis)


def op_constants(op, dev, dtype):
    """Move AderBurgers constants to device (device-aware mirror)."""
    return dict(jet_basis=op.jet_basis.to(dev, dtype=dtype)
                if dev is not None else op.jet_basis,
                weights=op.weights.to(dev, dtype=dtype)
                if dev is not None else op.weights,
                dphi=op.dphi.to(dev, dtype=dtype)
                if dev is not None else op.dphi,
                left=op.left.to(dev, dtype=dtype)
                if dev is not None else op.left,
                right=op.right.to(dev, dtype=dtype)
                if dev is not None else op.right,
                times=op.times.to(dev, dtype=dtype)
                if dev is not None else op.times,
                tw=op.tw.to(dev, dtype=dtype)
                if dev is not None else op.tw,
                scale=op.scale.to(dev, dtype=dtype)
                if dev is not None else op.scale)


def step_jet(op, u, dt, jet_fn, consts=None):
    """Mirror of source AderBurgers.step with pluggable jet (same math)."""
    c = consts or op_constants(op, u.device if u.device.type != "cpu"
                               else None, u.dtype)
    jets = jet_fn(torch.einsum("cm,qmj->cqj", u, c["jet_basis"]))
    t = dt * c["times"]
    powers = torch.stack((torch.ones_like(t), t, t * t / 2, t ** 3 / 6), -1)
    pred = torch.einsum("cqj,tj->tcq", jets, powers)
    uq = pred[..., :-2]
    left, right = pred[..., -2], pred[..., -1]
    other = right.roll(1, dims=1)
    flux_l = .25 * (other.square() + left.square()) \
        - .5 * torch.maximum(other.abs(), left.abs()) * (left - other)
    flux_r = flux_l.roll(-1, dims=1)
    volume = torch.einsum("tcq,q,qm->tcm", .5 * uq.square(), c["weights"],
                          c["dphi"])
    rhs = c["scale"] * (volume - flux_r[..., None] * c["right"]
                        + flux_l[..., None] * c["left"])
    out = u + dt * torch.einsum("t,tcm->cm", c["tw"], rhs)
    if not bool(torch.isfinite(out).all()):
        raise FloatingPointError("nonfinite ADER state")
    return out


def solve_steps(cells, degree):
    h = 1.0 / cells
    return math.ceil(FINAL_T / (CFL * h / (2 * degree + 1)))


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
    ap.add_argument("--levels", default="op,solver")
    ap.add_argument("--op-sizes", default="")
    ap.add_argument("--solver-cells", default="")
    ap.add_argument("--samples", type=int, default=0,
                    help="timing samples per config (0 = N_SAMPLES; >=7 required)")
    ap.add_argument("--reps", type=int, default=0,
                    help="equivalence reps (0 = samples)")
    ap.add_argument("--skip", default="",
                    help="comma list level:mode:size to skip (resume)")
    a = ap.parse_args()
    skip = set(a.skip.split(",")) if a.skip else set()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    dev = torch.device(a.device) if a.device != "cpu" else None
    dtype = torch.float64 if a.dtype == "fp64" else torch.float32
    levels = a.levels.split(",")
    op_sizes = ([int(x) for x in a.op_sizes.split(",") if x]
                or ([32] if a.quick else OP_SIZES))
    solver_cells = ([int(x) for x in a.solver_cells.split(",") if x]
                    or ([12] if a.quick else SOLVER_CELLS))
    n_samples = 3 if a.quick else (a.samples if a.samples > 0 else N_SAMPLES)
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
                _sizes = op_sizes if _key == "op" else solver_cells
                _szkey = "n" if _key == "op" else "cells"
                _keep = []
                for _r in _old.get(_key, []):
                    _sz = _r.get(_szkey)
                    if (_key, _r["mode"], _sz) in _rerun:
                        _keep.append(_r)
                    elif _sz not in _sizes:
                        _keep.append(_r)
                data[_key] = _keep
            data["equivalence"] = _old.get("equivalence", [])
        except Exception:
            pass
    data = dict(schema=SCHEMA, source_sha=SRC_SHA,
                device=str(dev or "cpu"), dtype=a.dtype,
                python=platform.python_version(), torch=torch.__version__,
                numpy=np.__version__, n_samples=n_samples,
                op_sizes=op_sizes, solver_cells=solver_cells, degree=DEGREE,
                op=[], solver=[], equivalence=[], status="RUNNING")

    # ---------------- operator level ----------------
    for n in (op_sizes if "op" in levels else []):
        g = torch.Generator().manual_seed(42)
        z = torch.randn(n, 4, dtype=dtype, generator=g)
        if dev is not None:
            z = z.to(dev)
        ref = None
        for mode in ("A1-orig", "A1-opt", "A2", "A3", "A4", "A5", "A0"):
            if a.dtype == "fp32" and mode in ("A3", "A4", "A5"):
                data["op"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                       reason="source 'ad' backend FP64-gated "
                                              "by design; nested AD broken in "
                                              "torch 2.7.1; C10 jacrev FP32 "
                                              "TecoBLAS precedent"))
                continue
            if a.dtype == "fp32" and mode == "A1-orig":
                data["op"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                       reason="source time_jet enforces FP64 "
                                              "by design; FP32 control uses "
                                              "identical closed forms under "
                                              "A1-opt"))
                continue
            if f"op:{mode}:{n}" in skip:
                data["op"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                       reason="resume skip"))
                continue
            try:
                if mode == "A0":
                    op = AderBurgers(4, DEGREE)
                    u = op.initial()
                    if dev is not None:
                        u = u.to(dev, dtype=dtype)
                        jb = op.jet_basis.to(dev, dtype=dtype)
                        f = lambda: torch.einsum("cm,qmj->cqj", u, jb)
                    else:
                        f = lambda: spatial_jet(op, u)
                else:
                    jf = make_jet(mode, dev, dtype)
                    f = lambda jf=jf: jf(z)
            except NotImplementedError as e:
                data["op"].append(dict(n=n, mode=mode, status="NOT_RUN",
                                       reason=str(e)))
                print(f"op n={n} {mode} NOT_RUN", flush=True)
                continue
            out, samples = timed(f, dev, n_samples)
            if mode == "A0":
                err = None  # T0 forward (different output by design)
            elif ref is None:
                ref = out
                err = None
            else:
                err = relative(out, ref)
            tol = 1e-4 if mode == "A2" else 1e-10
            ok = err is None or err < tol
            data["op"].append(dict(n=n, mode=mode,
                                   status="PASS" if ok else "FAIL",
                                   rel_err_vs_A1orig=err,
                                   **stats_ns(samples)))
            print(f"op n={n} {mode} med={statistics.median(samples)/1e9:.5f}s "
                  f"err={err}", flush=True)
        # equivalence (fp64 only): A5 vs A3, A1-opt vs A1-orig
        if a.dtype == "fp64":
            data["equivalence"].append(dict(
                n=n,
                A1opt_vs_A1orig=relative(jet_analytic(z),
                                         time_jet(z, "analytic")),
                A5_vs_A3=relative(jet_a5(z), jet_a3(z)),
                A4_vs_A1orig=relative(jet_a4(z), time_jet(z, "analytic")),
                A5_vs_A1orig=relative(jet_a5(z), time_jet(z, "analytic"))))
        Path(a.out, "results.json").write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n")

    # ---------------- solver level ----------------
    if "solver" in levels:
        if a.dtype == "fp32":
            for cells in solver_cells:
                for mode in ("A0", "A1-orig", "A1-opt", "A2", "A3", "A4",
                             "A5"):
                    data["solver"].append(dict(
                        cells=cells, mode=mode, status="NOT_RUN",
                        reason="source AderBurgers enforces CPU+FP64 by "
                               "design (step() device/dtype gates); FP32 "
                               "control group is operator-level only"))
            print("solver FP32: NOT_RUN (source design)", flush=True)
        else:
            for cells in solver_cells:
                op = AderBurgers(cells, DEGREE)
                u0 = op.initial()
                if dev is not None:
                    u0 = u0.to(dev)
                steps = solve_steps(cells, DEGREE)
                dt = FINAL_T / steps
                consts = op_constants(op, dev, dtype) if dev is not None \
                    else None
                truth = None
                nreps = a.reps if a.reps > 0 else n_samples
                for mode in ("A0", "A1-orig", "A1-opt", "A2", "A3", "A4",
                             "A5"):
                    if f"solver:{mode}:{cells}" in skip:
                        data["solver"].append(dict(cells=cells, mode=mode,
                                                   status="NOT_RUN",
                                                   reason="resume skip"))
                        continue
                    if mode == "A1-orig":
                        data["solver"].append(dict(
                            cells=cells, mode=mode, status="NOT_RUN",
                            reason="source 'ad' backend uses torch.func.jvp: "
                                   "AttributeError in torch 2.7.1 (jit.script "
                                   "defect, decompositions_for_jvp.py:93); "
                                   "verified CPU + SDAA"))
                        continue
                    if mode == "A1-opt":
                        data["solver"].append(dict(
                            cells=cells, mode=mode, status="NOT_RUN",
                            reason="A1-opt == A0 at solver level: the "
                                   "analytic jet IS the no-AD path (documented)"))
                        continue
                    try:
                        if mode == "A0":
                            if dev is None:
                                u = op.solve(FINAL_T, CFL, "analytic")[0]
                            else:
                                u = u0.clone()
                                for _ in range(steps):
                                    u = step_jet(op, u, dt, jet_analytic,
                                                 consts)
                        else:
                            jf = make_jet(mode, dev, dtype)
                            u = u0.clone()
                            for _ in range(steps):
                                u = step_jet(op, u, dt, jf, consts)
                        u = u.detach().cpu()
                        if truth is None:
                            truth = u
                        diff = relative(u, truth)
                        err = burgers_error(op.centers, u, FINAL_T)
                        data["solver"].append(dict(
                            cells=cells, mode=mode, status="PASS",
                            steps=steps,
                            velocity_difference_vs_A0=diff,
                            relative_l2_vs_exact=err["relative_l2"],
                            mass_drift=abs(float(u[:, 0].mean())
                                           - float(u0[:, 0].mean()))))
                    except (RuntimeError, ValueError, FloatingPointError) as e:
                        data["solver"].append(dict(cells=cells, mode=mode,
                                                   status="FAIL",
                                                   reason=str(e)[:300]))
                    print(f"solver cells={cells} {mode} "
                          f"{data['solver'][-1]['status']}", flush=True)
                    Path(a.out, "results.json").write_text(
                        json.dumps(data, indent=2, allow_nan=False) + "\n")
                # timing: full solve, state reset per sample
                for mode in ("A0", "A2", "A3", "A4", "A5"):
                    if f"solver:{mode}:{cells}" in skip:
                        continue
                    if mode == "A0":
                        if dev is None:
                            def fn():
                                return op.solve(FINAL_T, CFL, "analytic")[0]
                        else:
                            def fn():
                                uu = u0.clone()
                                for _ in range(steps):
                                    uu = step_jet(op, uu, dt, jet_analytic,
                                                  consts)
                                return uu
                    else:
                        jf = make_jet(mode, dev, dtype)

                        def fn(jf=jf):
                            uu = u0.clone()
                            for _ in range(steps):
                                uu = step_jet(op, uu, dt, jf, consts)
                            return uu
                    _, samples = timed(fn, dev, n_samples)
                    data["solver"].append(dict(cells=cells, mode=mode,
                                               rep="timing", status="TIMED",
                                               **stats_ns(samples)))
                    print(f"solver cells={cells} {mode} TIMED "
                          f"med={statistics.median(samples)/1e9:.4f}s",
                          flush=True)
                Path(a.out, "results.json").write_text(
                    json.dumps(data, indent=2, allow_nan=False) + "\n")

    # ---------------- timings.csv ----------------
    with open(Path(a.out, "timings.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "level", "size", "dof", "mode", "dtype", "device",
                    "n_samples", "median_s", "mean_s", "std_s", "p10_s",
                    "p50_s", "p90_s", "rel_err_vs_A1orig", "status",
                    "raw_samples_s"])
        for row in data["op"]:
            if "median_s" not in row:
                continue
            w.writerow(["c11", "operator", row["n"], 4 * row["n"], row["mode"],
                        a.dtype, str(dev or "cpu"), row["n_samples"],
                        row["median_s"], row["mean_s"], row["std_s"],
                        row["p10_s"], row["p50_s"], row["p90_s"],
                        row.get("rel_err_vs_A1orig"), row["status"],
                        json.dumps(row["raw_samples_s"])])
        for row in data["solver"]:
            if "median_s" not in row:
                continue
            w.writerow(["c11", "solver", row["cells"],
                        (DEGREE + 1) * row["cells"], row["mode"], a.dtype,
                        str(dev or "cpu"), row["n_samples"], row["median_s"],
                        row["mean_s"], row["std_s"], row["p10_s"],
                        row["p50_s"], row["p90_s"], None, row["status"],
                        json.dumps(row["raw_samples_s"])])

    # ---------------- optimization_before_after.json ----------------
    opt = dict(schema=SCHEMA + "-opt", device=str(dev or "cpu"), dtype=a.dtype,
               pairs=[])
    for n in op_sizes:
        def med(level, m, size):
            key = "n" if level == "op" else "cells"
            r = next((x for x in data[level] if x[key] == size and x["mode"]
                      == m and "median_s" in x), None)
            return r
        b, af = med("op", "A3", n), med("op", "A5", n)
        b1, a1 = med("op", "A1-orig", n), med("op", "A1-opt", n)
        eq = next((e for e in data["equivalence"] if e["n"] == n), None)
        if b and af:
            opt["pairs"].append(dict(
                level="op", n=n, pair="A5_vs_A3",
                before=dict(mode="A3", median_s=b["median_s"]),
                after=dict(mode="A5", median_s=af["median_s"]),
                speedup=b["median_s"] / af["median_s"],
                math_equivalence_rel_err=eq["A5_vs_A3"] if eq else None))
        if b1 and a1:
            opt["pairs"].append(dict(
                level="op", n=n, pair="A1opt_vs_A1orig",
                before=dict(mode="A1-orig", median_s=b1["median_s"]),
                after=dict(mode="A1-opt", median_s=a1["median_s"]),
                speedup=b1["median_s"] / a1["median_s"],
                math_equivalence_rel_err=eq["A1opt_vs_A1orig"] if eq
                else None))
    for cells in solver_cells:
        b, af = med("solver", "A3", cells), med("solver", "A5", cells)
        if b and af:
            opt["pairs"].append(dict(
                level="solver", cells=cells, pair="A5_vs_A3",
                before=dict(mode="A3", median_s=b["median_s"]),
                after=dict(mode="A5", median_s=af["median_s"]),
                speedup=b["median_s"] / af["median_s"],
                math_equivalence_rel_err=None))
    Path(a.out, "optimization_before_after.json").write_text(
        json.dumps(opt, indent=2, allow_nan=False) + "\n")

    data["status"] = "DONE"
    Path(a.out, "results.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n")
    print("CAMPAIGN_DONE", flush=True)


if __name__ == "__main__":
    main()
