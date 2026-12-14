#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C07/C08 real-SDAA AD benchmark driver (m32152, adnum-sdaa-b1-c07-c08-r3).

Runs INSIDE the isolated lbm_test:snap_1114 container on a real /dev/tcaicardN.
Parameterized by env: ADNUM_CASE in {c07,c08}, ADNUM_DTYPE in {fp64,fp32}.

Method taxonomy (registry A0-A5):
  A0       forward residual/rhs (no AD)
  A1_orig  source scipy Jacobian  -> UNSUPPORTED on SDAA (CPU reference only)
  A1_opt   pure-torch analytic Jacobian (bit-equivalent to source formula)
  A2       central FD, colored seeds (numeric check)
  A3       native autograd jacrev -> full dense Jacobian
  A4       structured AD: colored reverse-mode VJPs
  A5       SDAA-optimized structured AD (batched VJP, fused graph)

Discipline: warmup 3 + >=7 synchronized samples (torch.sdaa.synchronize
bracket), device-residency asserted, incremental JSON flush (partial data
survives any later timeout), FP32 is a separate group and NEVER substitutes
FP64 acceptance.
"""
from __future__ import annotations

import csv
import json
import os
import platform
import statistics
import sys
import time
import traceback

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c07_math as M7          # noqa: E402
import c08_math as M8          # noqa: E402

CASE = os.environ.get("ADNUM_CASE", "c07")
DTYPE = os.environ.get("ADNUM_DTYPE", "fp64")
DT = torch.float64 if DTYPE == "fp64" else torch.float32
DEV = torch.device("sdaa:0")
N_WARM = 3
N_SAMPLES = 7
SAMPLE_TIMEOUT = 90.0
OUT = "/out"

JAC_SIZES = tuple(int(x) for x in os.environ.get(
    "ADNUM_JAC_SIZES", "32,256,1024,4096,16384,65536,262144").split(","))
SOLVER_SIZES = {"c07": (127, 1024, 4096), "c08": (16, 64, 128)}
if os.environ.get("ADNUM_SOLVER_SIZES"):
    SOLVER_SIZES = {CASE: tuple(int(x) for x in
                                os.environ["ADNUM_SOLVER_SIZES"].split(","))}
# A3 (full dense jacrev) memory gate: dense Jacobian is dofs^2 * 8 bytes.
# The container sees ~15 GB usable per card (not the 64 GB nominal); keep the
# dense Jacobian + backward intermediates under ~8 GB: dofs <= 30,000.
A3_MAX_DOFS = 30000


def log(m):
    print(m, flush=True)


def rel_err(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs), median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                p10=float(np.percentile(xs, 10)),
                p50=float(np.percentile(xs, 50)),
                p90=float(np.percentile(xs, 90)), raw=xs)


def timed(fn, n_warm=N_WARM, n_samples=N_SAMPLES, timeout=SAMPLE_TIMEOUT):
    sync = torch.sdaa.synchronize
    for _ in range(n_warm):
        fn()
    sync()
    times, note = [], None
    for _ in range(n_samples):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        dt = time.perf_counter() - t0
        times.append(dt)
        if timeout and dt > timeout:
            note = (f"sample_timeout {timeout:.0f}s exceeded by sample "
                    f"{len(times)} ({dt:.1f}s); sampling stopped")
            break
        del out
    return times, note


def residency(t, label):
    assert str(t.device).startswith("sdaa"), \
        f"silent CPU fallback: {label} on {t.device}"


# ---------------------------------------------------------------------------
# CPU reference (source, scipy) -- imported from the staged read-only checkout
# ---------------------------------------------------------------------------

def import_source():
    if CASE == "c07":
        sys.path.insert(0, "/work/src_repo/tb/adnum_wave1")
        import benchmark as src
        return src
    else:
        sys.path.insert(0, "/work/src_repo/td")
        from tensordg.burgers_implicit import BurgersImplicitOperator
        return BurgersImplicitOperator


def c07_cpu_ref_tridiag(src, n, a, u_cpu):
    """Source analytic tridiagonal (scipy) -> (sub, diag, sup) CPU FP64."""
    R, J, C, E, truth = src.problem(n, a, "diffusion")
    A = J(u_cpu, False)
    d = A.diagonal()
    sup = A.diagonal(1)
    sub = A.diagonal(-1)
    return (torch.from_numpy(np.asarray(sub, dtype=np.float64)),
            torch.from_numpy(np.asarray(d, dtype=np.float64)),
            torch.from_numpy(np.asarray(sup, dtype=np.float64)))


# ---------------------------------------------------------------------------
# per-case workload builders
# ---------------------------------------------------------------------------

def build_c07(n):
    P = M7.c07_setup(n, 1.0, DT, DEV)
    # generate on CPU (CPU generator) then move -- device-agnostic, both dtypes
    u = torch.randn(n, dtype=DT,
                    generator=torch.Generator().manual_seed(23)).to(DEV)
    return P, u


def build_c08(n):
    op = M8.C08Op(n, degree=2, dtype=DT, device=DEV)
    u = M8.c08_initial(op, DT, DEV)
    return op, u


def c07_methods(P):
    return dict(
        A0=lambda: P["residual"](P["u"]),
        A1_opt=lambda: P["analytic_tridiag"](P["u"]),
        A2=lambda: P["fd_tridiag"](P["u"]),
        A3=lambda: P["jacrev_full"](P["u"]),
        A4=lambda: P["vjp_tridiag"](P["u"]),
        A5=lambda: P["vjp_tridiag_opt"](P["u"]),
    )


def c08_methods(op, u):
    return dict(
        A0=lambda: op.rhs(u),
        A1_opt=lambda: op.analytic_blocks(u),
        A2=lambda: op.fd_blocks(u),
        A3=lambda: op.jacrev_full(u),
        A4=lambda: op.vjp_blocks(u),
        A5=lambda: op.vjp_blocks_opt(u),
    )


def flat_norm(out):
    return float(torch.linalg.vector_norm(out.reshape(-1)))


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    torch.set_default_dtype(DT)
    assert torch.sdaa.is_available(), "no SDAA device -- refusing to run"
    log(f"DEBUG JAC_SIZES={JAC_SIZES} SOLVER_SIZES={SOLVER_SIZES.get(CASE)} "
        f"env_JAC={os.environ.get('ADNUM_JAC_SIZES')} "
        f"env_SOL={os.environ.get('ADNUM_SOLVER_SIZES')}")
    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(__import__("torch_sdaa"), "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=str(DEV), python=platform.python_version(),
                numpy=np.__version__, machine=platform.machine(),
                case=CASE, dtype="float64" if DTYPE == "fp64" else "float32",
                group=None if DTYPE == "fp64" else "fp32-non-acceptance")
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:
        info["device_name"] = repr(e)
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/device_info.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    src = import_source()
    kernel = []
    t_start = time.time()

    def flush(complete=False):
        res = dict(schema="adnum-sdaa/c07c08-r3/1", case=CASE,
                   dtype=info["dtype"], group=info["group"],
                   device=str(DEV), device_info=info,
                   warmup=N_WARM, samples_requested=N_SAMPLES,
                   sample_timeout=SAMPLE_TIMEOUT, kernel=kernel,
                   solver=[], elapsed_sec=time.time() - t_start,
                   complete=complete)
        json.dump(res, open(f"{OUT}/results.json", "w"), indent=2,
                  allow_nan=True)

    # ---- Jacobian (local operator) sweep ----
    for n in JAC_SIZES:
        if CASE == "c07":
            P, u = build_c07(n)
            P["u"] = u
            methods = c07_methods(P)
            dofs = n
        else:
            op, u = build_c08(n)
            methods = c08_methods(op, u)
            dofs = n * 3
        # CPU FP64 reference for A1_opt verification (source formula)
        ref_err = {}
        try:
            if CASE == "c07":
                u_cpu = u.detach().to("cpu", torch.float64)
                rsub, rdiag, rsup = c07_cpu_ref_tridiag(src, n, 1.0, u_cpu)
                a1 = P["analytic_tridiag"](u)
                ref_err["A1_opt"] = max(rel_err(a1[0].double().cpu(), rsub),
                                        rel_err(a1[1].double().cpu(), rdiag),
                                        rel_err(a1[2].double().cpu(), rsup))
            else:
                # A1_opt blocks vs source _analytic (both pure torch, CPU FP64)
                u_cpu = u.detach().to("cpu", torch.float64)
                src_op = src(n, degree=2)
                mine = op.analytic_blocks(u).double().cpu()
                theirs = src_op._analytic(u_cpu)
                ref_err["A1_opt"] = rel_err(mine, theirs)
        except Exception as e:
            ref_err["A1_opt"] = f"REF_ERR {type(e).__name__}: {str(e)[:150]}"
        log(f"  [{CASE} {n}] A1_opt ref_err={ref_err.get('A1_opt')}")

        a1opt_cpu_ref_err = ref_err.get("A1_opt")
        for m in ("A0", "A1_opt", "A2", "A3", "A4", "A5"):
            entry = dict(case=CASE, cells=n, dofs=dofs, method=m,
                         dtype=info["dtype"])
            if m == "A1_opt" and isinstance(a1opt_cpu_ref_err, float):
                entry["error_vs_cpu_ref"] = a1opt_cpu_ref_err
            # A3 memory gate
            if m == "A3" and dofs > A3_MAX_DOFS:
                _bp = 8 if DTYPE == "fp64" else 4
                _dn = "FP64" if DTYPE == "fp64" else "FP32"
                entry.update(dict(status="NOT_RUN",
                                  note=(f"full dense Jacobian {dofs}x{dofs} "
                                        f"{_dn} ~{dofs*dofs*_bp/1e9:.0f} GB exceeds "
                                        f"card memory; infeasible (evidence)")))
                log(f"  [{CASE} {n} {m}] NOT_RUN (dense infeasible)")
                kernel.append(entry)
                continue
            try:
                fn = methods[m]
                torch.sdaa.empty_cache()
                out0 = fn()
                residency(out0 if torch.is_tensor(out0) else
                          (out0[0] if isinstance(out0, tuple) else out0),
                          f"{CASE} {n} {m}")
                times, note = timed(fn)
                out = fn()
                err = None
                if m in ("A2", "A4", "A5") and CASE == "c07":
                    a1 = P["analytic_tridiag"](u)
                    err = max(rel_err(out[0], a1[0]), rel_err(out[1], a1[1]),
                              rel_err(out[2], a1[2]))
                elif m in ("A2", "A4", "A5") and CASE == "c08":
                    a1 = op.analytic_blocks(u)
                    err = rel_err(out, a1)
                entry.update(dict(status="RUN", error_vs_a1opt=err,
                                  note=note, **stats_block(times)))
                log(f"  [{CASE} {n} {m}] RUN med={statistics.median(times)*1e3:.3f}ms "
                    f"err={err if err is None else format(err, '.2e')}")
            except Exception as e:
                entry.update(dict(status="ERROR", error=str(e)[:300],
                                  note=traceback.format_exc()[-400:]))
                log(f"  [{CASE} {n} {m}] ERROR {str(e)[:120]}")
            kernel.append(entry)
        flush()

    # ---- solver (>=3 scales) ----
    solver_rows = []
    for n in SOLVER_SIZES[CASE]:
        row = dict(case=CASE, cells=n)
        try:
            if CASE == "c07":
                P, u0 = build_c07(n)
                P["u"] = u0
                u0z = torch.zeros(n, dtype=DT, device=DEV)
                t0 = time.perf_counter()
                sol = M7.newton_krylov(P, u0z)
                torch.sdaa.synchronize()
                wall = time.perf_counter() - t0
                rel_l2 = float(torch.linalg.vector_norm(
                    sol["u"] - P["truth"]) /
                    torch.linalg.vector_norm(P["truth"]))
                row.update(dict(status="RUN", converged=bool(sol["converged"]),
                                iterations=sol["iterations"],
                                krylov=sol["krylov"],
                                residual=sol["residual"],
                                relative_l2=rel_l2, seconds=wall,
                                backtracks=sol["backtracks"]))
            else:
                op, u0 = build_c08(n)
                steps = max(4, round(0.1 * n ** 1.5 / 0.25))
                row["steps"] = steps
                t0 = time.perf_counter()
                sol = c08_solve(op, u0, steps)
                torch.sdaa.synchronize()
                wall = time.perf_counter() - t0
                row.update(dict(status="RUN", converged=bool(sol["converged"]),
                                max_final_residual=sol["max_final_residual"],
                                corrections=sol["corrections"],
                                seconds=wall, mass_drift=sol["mass_drift"]))
            log(f"  [solver {CASE} {n}] {row}")
        except Exception as e:
            row.update(dict(status="ERROR", error=str(e)[:300],
                            note=traceback.format_exc()[-400:]))
            log(f"  [solver {CASE} {n}] ERROR {str(e)[:120]}")
        solver_rows.append(row)
        flush()

    # ---- final flush + timings.csv ----
    res = dict(schema="adnum-sdaa/c07c08-r3/1", case=CASE,
               dtype=info["dtype"], group=info["group"], device=str(DEV),
               device_info=info, warmup=N_WARM, samples_requested=N_SAMPLES,
               sample_timeout=SAMPLE_TIMEOUT, kernel=kernel, solver=solver_rows,
               elapsed_sec=time.time() - t_start, complete=True)
    json.dump(res, open(f"{OUT}/results.json", "w"), indent=2, allow_nan=True)
    with open(f"{OUT}/timings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "cells", "dofs", "method", "dtype", "status", "n",
                    "median_s", "mean_s", "std_s", "p10_s", "p50_s", "p90_s",
                    "error_vs_a1opt", "note"])
        for e in kernel:
            if e.get("status") != "RUN":
                w.writerow([e["case"], e["cells"], e.get("dofs"), e["method"],
                            e["dtype"], e["status"], "", "", "", "", "", "", "",
                            "", e.get("note", "")])
                continue
            w.writerow([e["case"], e["cells"], e.get("dofs"), e["method"],
                        e["dtype"], e["status"], e["n"],
                        f"{e['median']:.9e}", f"{e['mean']:.9e}",
                        f"{e['std']:.9e}", f"{e['p10']:.9e}",
                        f"{e['p50']:.9e}", f"{e['p90']:.9e}",
                        e.get("error_vs_a1opt", ""), e.get("note", "")])
    log(f"DONE {CASE} {DTYPE} elapsed={time.time()-t_start:.1f}s")


def c08_solve(op, u0, nsteps, tolerance=1e-11, max_iterations=15):
    """Crank-Nicolson Newton, dense torch.linalg.solve (source algorithm,
    scipy spsolve replaced by device-agnostic dense solve). Device/dtype are
    inferred from u0 so the same code runs on CPU (verification) and SDAA."""
    n, m = op.n, op.m
    dev = u0.device
    dt = 0.1 / nsteps
    u = u0.clone()
    mass0 = float(u[:, 0].mean())
    max_res = 0.0
    corrections = 0
    I = torch.eye(n * m, dtype=u0.dtype, device=dev)
    for step in range(nsteps):
        previous = u.clone()
        old_rhs = op.rhs(previous)

        def residual(y):
            return y - previous - 0.5 * dt * (op.rhs(y) + old_rhs)

        candidate = previous.clone()
        for it in range(max_iterations + 1):
            r = residual(candidate)
            rn = float(r.abs().max())
            if rn <= tolerance:
                break
            if it == max_iterations or not np.isfinite(rn):
                raise RuntimeError(f"Newton failed step {step} res {rn}")
            blocks = op.analytic_blocks(candidate)
            J = I - 0.5 * dt * op.blocks_to_dense(blocks)
            du = torch.linalg.solve(J, -r.reshape(-1)).reshape_as(candidate)
            for ls in range(12):
                trial = candidate + (0.5 ** ls) * du
                if float(residual(trial).abs().max()) < rn:
                    candidate = trial
                    corrections += 1
                    break
            else:
                raise RuntimeError(f"line search failed step {step}")
        u = candidate
        max_res = max(max_res, float(residual(u).abs().max()))
    mass_drift = abs(float(u[:, 0].mean()) - mass0)
    return dict(converged=max_res <= tolerance, max_final_residual=max_res,
                corrections=corrections, mass_drift=mass_drift)


if __name__ == "__main__":
    main()
