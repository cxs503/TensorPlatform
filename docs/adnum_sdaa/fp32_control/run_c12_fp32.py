#!/usr/bin/env python3
"""C12 ADNUM-SDAA FP32 control group — real SDAA, dtype=float32.

Companion to the existing FP64 mainline (results_sdaa.json, dtype=float64).
Same pinned source (TensorLBM @ ec13847a5d5e4c50385d5e041fecd0deb18fb52c),
same scales, same method taxonomy, same timing discipline (warmup + >=7
synchronized samples, torch.sdaa.synchronize() bracket). FP32 is a separate
group; it NEVER substitutes FP64 acceptance.

Method taxonomy (task-mandated):
  A0    pure forward collision map (no derivative)
  A1o   original analytic Jacobian (backend="analytic")
  A1opt optimized analytic baseline (cached C/W/EYE, rearranged algebra)
  A2    central finite difference (backend="finite_difference")  [numeric check]
  A3    naive reverse-mode AD: per-cell torch.func.jacrev loop
  A4    structured AD: backend="ad" = vmap(jacrev)
  A5    SDAA-optimized AD: vmap(jacrev|jacfwd) tuned chunk

KNOWN (registry baseline, sdaa_ops_matrix): on SDAA, reverse-mode AD
(jacrev) FAILS in FP32 (TecoBLAS internal assert) and forward-mode AD
(jacfwd/hessian) is unavailable in BOTH dtypes. Therefore A3/A4/A5 are
EXPECTED to ERROR in FP32; that is recorded as an honest negative result,
not a tuning target. A0/A1o/A1opt/A2 are the FP32-runnable arms.

Outputs (machine-generated, zero hand-copy):
  /out/results_fp32.json, /out/timings_fp32.csv, /out/device_info_fp32.txt
"""
from __future__ import annotations

import csv
import json
import platform
import statistics
import sys
import time
import traceback

import numpy as np
import torch

PINNED_SHA = "ec13847a5d5e4c50385d5e041fecd0deb18fb52c"
TAU = 0.8
SEED = 42
DTYPE = torch.float32
DTAG = "fp32"
ALL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
KINDS = ("bgk", "mrt")
METHODS = ("A0", "A1o", "A1opt", "A2", "A3", "A4", "A5")
N_WARM = 3
N_SAMPLES = 7          # task: >=7 synchronized samples
SAMPLE_TIMEOUT = 90.0  # per-sample budget guard (s)

# A3 is a per-cell Python jacrev loop -> O(n) wall time. Bound it so the whole
# sweep fits the 19-min host command limit (consistent with the FP64 mainline,
# which also recorded A3 NOT_RUN at the largest scales). Other arms keep >=7.
def sample_plan(method, n):
    if method == "A3":
        if n <= 1024:
            return N_SAMPLES, N_WARM
        if n == 4096:
            return 3, 1
        return 0, 0  # NOT_RUN: infeasible per-cell loop (timeout evidence)
    return N_SAMPLES, N_WARM


def log(m):
    print(m, flush=True)


def pct(xs, p):
    return float(np.percentile(np.asarray(xs, dtype=np.float64), p))


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs),
                median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                p10=pct(xs, 10), p50=pct(xs, 50), p90=pct(xs, 90),
                raw=xs)


def rel_err(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


# ---- pinned source import (read-only checkout at /work/src_repo) ----
def import_source():
    sys.path.insert(0, "/work/src_repo/src")
    from tensorlbm.d2q9 import C, W_EXACT
    from tensorlbm.stability import von_neumann as vn
    from tensorlbm.stability.collision_linearization import (
        collision_map, collision_jacobian_batch as cjb)
    return C, W_EXACT, vn, collision_map, cjb


ORIG_SCALES = (32, 256, 4096)


def build_inputs(vn, kind, n, dev):
    """EXACT replica of the FP64 mainline input construction (run_c12_opt.py):
    identical rng draw order and vn.equilibrium values; ONLY the output dtype
    differs (float32 here vs float64 there). This guarantees the FP32 group is
    bit-comparable to the FP64 mainline (same states, different precision)."""
    if n in ORIG_SCALES:
        # replicate the original sequential draw order exactly:
        # bgk(32,256,4096) then mrt(32,256,4096), one rng(42)
        rng = np.random.default_rng(SEED)
        f_np = None
        for k2 in ("bgk", "mrt"):
            for n2 in ORIG_SCALES:
                arr = vn.equilibrium(np.ones(n2), rng.uniform(-.09, .09, n2),
                                     rng.uniform(-.09, .09, n2)).T.copy()
                if k2 == kind and n2 == n:
                    f_np = arr
        assert f_np is not None
    else:
        # extension scales: fresh documented rng (same convention as c12_1409)
        rng = np.random.default_rng(SEED + n)
        f_np = vn.equilibrium(np.ones(n), rng.uniform(-.09, .09, n),
                              rng.uniform(-.09, .09, n)).T.copy()
    f = torch.tensor(f_np, dtype=DTYPE, device=dev)
    op = torch.tensor(vn.Collision(kind, TAU).operator_matrix(),
                      dtype=DTYPE, device=dev)
    return f, op


class A1Opt:
    def __init__(self, C, W_EXACT, device, dtype):
        self.C = C.to(device=device, dtype=dtype)
        self.Ct = self.C.T
        self.W = torch.tensor(W_EXACT, dtype=dtype, device=device)
        self.EYE = torch.eye(9, dtype=dtype, device=device)

    def __call__(self, f, op):
        C, Ct, W, EYE = self.C, self.Ct, self.W, self.EYE
        flat = f.reshape(-1, 9)
        rho = flat.sum(-1)
        u = (flat @ C) / rho[:, None]
        cu = u @ Ct
        a = W * (1 + 3 * cu + 4.5 * cu.square()
                 - 1.5 * u.square().sum(-1, keepdim=True))
        b = W[None, :, None] * ((3 + 9 * cu)[..., None] * C - 3 * u[:, None, :])
        jeq = a[..., None] + (b @ Ct) - (b @ u.unsqueeze(-1)).squeeze(-1)[..., None]
        jac = EYE - op + op @ jeq
        return jac.reshape(*f.shape[:-1], 9, 9)


def make_methods(vn, collision_map, cjb, C, W_EXACT, dev):
    op_cache = {}

    def get_op(kind):
        if kind not in op_cache:
            op_cache[kind] = torch.tensor(
                vn.Collision(kind, TAU).operator_matrix(),
                dtype=DTYPE, device=dev)
        return op_cache[kind]

    a1opt = A1Opt(C, W_EXACT, dev, DTYPE)

    def A0(f, op):
        return collision_map(f, op)

    def A1o(f, op):
        return cjb(f, op, backend="analytic")

    def A1opt_fn(f, op):
        return a1opt(f, op)

    def A2(f, op):
        return cjb(f, op, backend="finite_difference")

    def A3(f, op):
        flat = f.reshape(-1, 9)

        def one(q):
            return collision_map(q, op)

        j = torch.func.jacrev(one)
        out = torch.stack([j(flat[i]) for i in range(flat.shape[0])])
        return out.reshape(*f.shape[:-1], 9, 9)

    def A4(f, op):
        return cjb(f, op, backend="ad")

    def A5(f, op):
        flat = f.reshape(-1, 9)

        def one(q):
            return collision_map(q, op)

        out = torch.func.vmap(torch.func.jacrev(one), chunk_size=None)(flat)
        return out.reshape(*f.shape[:-1], 9, 9)

    return dict(A0=A0, A1o=A1o, A1opt=A1opt_fn, A2=A2, A3=A3, A4=A4, A5=A5), get_op


def timed(fn, dev, n_warm, n_samples, sample_timeout=0.0):
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    for _ in range(n_warm):
        fn()
    sync()
    peak0 = None
    if dev.type == "sdaa":
        try:
            torch.sdaa.reset_peak_memory_stats()
            peak0 = float(torch.sdaa.memory_allocated())
        except Exception:
            peak0 = None
    times, note = [], None
    for _ in range(n_samples):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        dt = time.perf_counter() - t0
        times.append(dt)
        if sample_timeout and dt > sample_timeout:
            note = (f"sample_timeout {sample_timeout:.0f}s exceeded by sample "
                    f"{len(times)} ({dt:.1f}s); sampling stopped")
            break
        del out
    peak = None
    if peak0 is not None:
        try:
            peak = float(torch.sdaa.max_memory_allocated() - peak0)
        except Exception:
            peak = None
    return times, peak, note


def main():
    dev = torch.device("sdaa:0")
    C, W_EXACT, vn, collision_map, cjb = import_source()
    methods, get_op = make_methods(vn, collision_map, cjb, C, W_EXACT, dev)

    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(__import__("torch_sdaa"), "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=str(dev), python=platform.python_version(),
                numpy=np.__version__, machine=platform.machine(),
                tested_sha=PINNED_SHA, dtype="float32", dtag=DTAG)
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:
        info["device_name"] = f"unavailable: {e!r}"
    open("/out/device_info_fp32.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    # single-step dtype verification: FP32 output must actually be float32
    f32, op32 = build_inputs(vn, "bgk", 32, dev)
    out32 = cjb(f32, op32, backend="analytic")
    dtype_ok = (out32.dtype == torch.float32)
    log(f"dtype verification: input={f32.dtype} op={op32.dtype} "
        f"out={out32.dtype} ok={dtype_ok}")

    kernel = []
    t_start = time.time()

    def flush():
        res = dict(schema="adnum-sdaa-fp32/c12/1", device=str(dev),
                   dtype="float32", dtag=DTAG, pinned_sha=PINNED_SHA,
                   warmup=N_WARM, samples_requested=N_SAMPLES,
                   sample_timeout=SAMPLE_TIMEOUT, device_info=info,
                   dtype_verification=dict(ok=bool(dtype_ok),
                                            input_dtype=str(f32.dtype),
                                            output_dtype=str(out32.dtype)),
                   kernel=kernel, elapsed_sec=time.time() - t_start,
                   complete=False)
        json.dump(res, open("/out/results_fp32.json", "w"), indent=2,
                  allow_nan=True)

    for kind in KINDS:
        for n in ALL_SCALES:
            f, op = build_inputs(vn, kind, n, dev)
            try:
                ref = cjb(f, op, backend="analytic")
            except Exception as e:
                log(f"  {kind} {n}: REF FAILED {e!r}")
                ref = None
            for m in METHODS:
                entry = dict(kind=kind, cells=n, method=m, dtype=DTAG,
                             input_sha256=None)
                ns, nw = sample_plan(m, n)
                if ns == 0:
                    entry.update(dict(status="NOT_RUN",
                                       note="A3 per-cell jacrev loop infeasible "
                                            "at this scale (timeout evidence; "
                                            "consistent with FP64 mainline)"))
                    log(f"  {kind} {n} {m}: NOT_RUN (infeasible)")
                    kernel.append(entry)
                    continue
                try:
                    fn = lambda: methods[m](f, op)
                    fn()
                    times, peak, note = timed(fn, dev, nw, ns, SAMPLE_TIMEOUT)
                    out = fn()
                    err = rel_err(out, ref) if ref is not None else None
                    entry.update(dict(status="RUN", error_vs_a1o=err,
                                       peak_mem_increment_bytes=peak,
                                       note=note, **stats_block(times)))
                    log(f"  {kind} {n} {m}: RUN median={statistics.median(times)*1000:.3f}ms "
                        f"err={err if err is None else format(err, '.2e')}")
                except Exception as e:
                    entry.update(dict(status="ERROR", error=str(e)[:300],
                                       note=traceback.format_exc()[-400:]))
                    log(f"  {kind} {n} {m}: ERROR {str(e)[:120]}")
                kernel.append(entry)
            flush()  # incremental: partial data survives any later timeout
    elapsed = time.time() - t_start

    res = dict(schema="adnum-sdaa-fp32/c12/1", device=str(dev),
               dtype="float32", dtag=DTAG, pinned_sha=PINNED_SHA,
               warmup=N_WARM, samples_requested=N_SAMPLES,
               sample_timeout=SAMPLE_TIMEOUT,
               device_info=info,
               dtype_verification=dict(ok=bool(dtype_ok),
                                        input_dtype=str(f32.dtype),
                                        output_dtype=str(out32.dtype)),
               kernel=kernel, elapsed_sec=elapsed, complete=True)
    json.dump(res, open("/out/results_fp32.json", "w"), indent=2, allow_nan=True)

    with open("/out/timings_fp32.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "cells", "method", "dtype", "status", "n",
                    "median_s", "mean_s", "std_s", "p10_s", "p50_s", "p90_s",
                    "error_vs_a1o", "peak_mem_increment_bytes", "note"])
        for e in kernel:
            if e.get("status") == "RUN":
                w.writerow([e["kind"], e["cells"], e["method"], e["dtype"],
                             "RUN", e["n"], e["median"], e["mean"], e["std"],
                             e["p10"], e["p50"], e["p90"],
                             e.get("error_vs_a1o"),
                             e.get("peak_mem_increment_bytes"), e.get("note")])
            else:
                w.writerow([e["kind"], e["cells"], e["method"], e["dtype"],
                             "ERROR", "", "", "", "", "", "", "",
                             "", "", e.get("error", "")])
    log(f"SDAA_C12_FP32_DONE elapsed={elapsed:.1f}s")


if __name__ == "__main__":
    main()
