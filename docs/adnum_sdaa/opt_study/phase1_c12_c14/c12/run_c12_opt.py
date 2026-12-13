#!/usr/bin/env python3
"""C12 ADNUM-SDAA-OPT-01 phase1: six-method full-scale sweep on CPU or real SDAA.

Pinned source (read-only): TensorLBM PR #3396, SHA ec13847a5d5e4c50385d5e041fecd0deb18fb52c
  src/tensorlbm/stability/collision_linearization.py  (collision_map / collision_jacobian_batch)
  examples/adnum_c12.py                                (input construction, gates)

Method taxonomy (task-mandated six classes, all FP64):
  A0    pure forward collision map (T0 baseline, no derivative)
  A1o   original analytic Jacobian (collision_jacobian_batch backend="analytic")
  A1opt optimized analytic baseline: cached device constants (C/W/EYE),
        algebraic rearrangement that removes (N,9,9) temporaries
        (b@(C-u).T -> b@C.T - (b@u)[:,None] ; eye - op@(eye-jeq) -> eye - op + op@jeq),
        per-call input validation hoisted out of the timed region.
        Gate: max rel diff vs A1o < 1e-13 (task predeclared).
  A2    central finite difference (original backend="finite_difference")
  A3    naive reverse-mode AD: per-cell torch.func.jacrev in a Python loop
  A4    structured AD: original backend="ad" = vmap(jacrev)
  A5    SDAA-optimized AD: vmap(jacrev|jacfwd) with tuned chunk_size
        (chosen by the a5tune subcommand; paired before/after data recorded)

Timing discipline: 3 warmups (1 for A3 at N>=16384) + 10 independent samples,
each bracketed by torch.sdaa.synchronize() on SDAA (no-op on CPU).
Per-sample budget guard (--sample-timeout) for A3 at large scales: a sample
exceeding the budget is recorded and sampling stops (critical-scale evidence).

Subcommands:
  main      device info + single-step verification + numeric gates + timing sweep
  a5tune    chunk_size sweep + jacfwd-vs-jacrev at given scales (feeds A5 config)
  micro     kernel-launch overhead + batched-GEMM/elementwise microbenchmarks
  compile   torch.compile probe on SDAA (BLOCKED recorded with full traceback)
  opcount   aten op counts per method at a given scale (CPU, device-independent)

Outputs (machine-generated, zero hand-copy): results.json, timings.csv,
device_info.txt, a5tune.json, micro.json, compile_probe.json, opcount.json.
"""
from __future__ import annotations

import argparse
import csv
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
import torch

PINNED_SHA = "ec13847a5d5e4c50385d5e041fecd0deb18fb52c"
TAU = 0.8
SEED = 42
ORIG_SCALES = (32, 256, 4096)
ALL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
METHODS = ("A0", "A1o", "A1opt", "A2", "A3", "A4", "A5")
GATE_A1OPT = 1e-13   # A1opt vs A1o (task predeclared)
GATE_AD = 1e-8       # A2/A3/A4/A5 vs A1o (original example gate)


def log(msg: str) -> None:
    print(msg, flush=True)


def rel_err(a: torch.Tensor, b: torch.Tensor) -> float:
    return float(torch.linalg.vector_norm(a - b) / torch.linalg.vector_norm(b).clamp_min(1e-30))


def pct(xs, p):
    return float(np.percentile(np.asarray(xs, dtype=np.float64), p))


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs),
                median=statistics.median(xs), mean=statistics.fmean(xs),
                std=statistics.pstdev(xs) if len(xs) > 1 else 0.0,
                p10=pct(xs, 10), p50=pct(xs, 50), p90=pct(xs, 90),
                raw=xs)


# --------------------------------------------------------------------------
# source import (pinned checkout)
# --------------------------------------------------------------------------
# aten ops that correspond to real kernel launches (leaf compute ops).
# View/metadata ops (as_strided, resolve_conj, select, view, unsqueeze, expand,
# reshape, permute, slice, to, _to_copy, empty_strided, ...) do not launch
# compute kernels; the CPU profiler also attributes bmm-internal sub-ops
# (select/resolve_conj) to the parent, so they are excluded from the
# launch-overhead estimate.
COMPUTE_OPS = {
    "aten::mm", "aten::bmm", "aten::add", "aten::sub", "aten::mul",
    "aten::div", "aten::sum", "aten::pow", "aten::sqrt", "aten::clamp_min",
    "aten::clamp", "aten::fill_", "aten::copy_", "aten::neg", "aten::reciprocal",
    "aten::rsqrt", "aten::exp", "aten::log", "aten::square", "aten::abs",
    "aten::max", "aten::min", "aten::norm", "aten::linalg_vector_norm",
    "aten::vector_norm", "aten::pow_", "aten::erf",
}


def count_ops(fn):
    """Return (total_aten, compute_aten, top_compute) for one call of fn()."""
    from torch.profiler import ProfilerActivity, profile
    fn()
    with profile(activities=[ProfilerActivity.CPU]) as prof:
        fn()
    total, comp = 0, {}
    for e in prof.events():
        if e.key.startswith("aten::"):
            total += 1
            if e.key in COMPUTE_OPS:
                comp[e.key] = comp.get(e.key, 0) + 1
    return total, sum(comp.values()), sorted(comp.items(), key=lambda kv: -kv[1])[:12]


def import_source(src: str):
    sys.path.insert(0, str(Path(src) / "src"))
    import tensorlbm  # noqa: F401
    from tensorlbm.d2q9 import C, W_EXACT  # noqa: F401
    from tensorlbm.stability import von_neumann as vn  # noqa: F401
    from tensorlbm.stability.collision_linearization import (  # noqa: F401
        collision_jacobian_batch, collision_map)
    return vn, collision_map, collision_jacobian_batch, C, W_EXACT


# --------------------------------------------------------------------------
# input construction (bit-identical to examples/adnum_c12.py for 32/256/4096)
# --------------------------------------------------------------------------
def build_inputs(vn, kind: str, n: int, device):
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
        return torch.tensor(f_np, dtype=torch.float64, device=device)
    # extension scales: fresh documented rng (same convention as c12_1409)
    rng = np.random.default_rng(SEED + n)
    f_np = vn.equilibrium(np.ones(n), rng.uniform(-.09, .09, n),
                          rng.uniform(-.09, .09, n)).T.copy()
    return torch.tensor(f_np, dtype=torch.float64, device=device)


def input_hash(f: torch.Tensor) -> str:
    return hashlib.sha256(f.cpu().numpy().tobytes()).hexdigest()


# --------------------------------------------------------------------------
# method implementations
# --------------------------------------------------------------------------
class A1Opt:
    """Optimized analytic Jacobian (see module docstring for the algebra)."""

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


def make_methods(vn, collision_map, cjb, C, W_EXACT, dev, a5_chunk, a5_mode):
    op_cache = {}

    def get_op(kind):
        if kind not in op_cache:
            op_cache[kind] = torch.tensor(
                vn.Collision(kind, TAU).operator_matrix(),
                dtype=torch.float64, device=dev)
        return op_cache[kind]

    def A0(f, op):
        return collision_map(f, op)

    def A1o(f, op):
        return cjb(f, op, backend="analytic")

    a1opt = A1Opt(C, W_EXACT, dev, torch.float64)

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

        if a5_mode == "jacfwd":
            eye9 = torch.eye(9, dtype=torch.float64, device=dev)
            cols = []
            for jj in range(9):
                cols.append(torch.func.vmap(
                    torch.func.jacfwd(one, tangents=eye9[jj]),
                    chunk_size=a5_chunk)(flat))
            out = torch.stack(cols, dim=-1)
        else:
            out = torch.func.vmap(torch.func.jacrev(one),
                                  chunk_size=a5_chunk)(flat)
        return out.reshape(*f.shape[:-1], 9, 9)

    return dict(A0=A0, A1o=A1o, A1opt=A1opt_fn, A2=A2, A3=A3, A4=A4, A5=A5), get_op


# --------------------------------------------------------------------------
# timing
# --------------------------------------------------------------------------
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
                    f"{len(times)} ({dt:.1f}s); sampling stopped (critical-scale evidence)")
            break
        del out
    peak = None
    if peak0 is not None:
        try:
            peak = float(torch.sdaa.max_memory_allocated() - peak0)
        except Exception:
            peak = None
    return times, peak, note


# --------------------------------------------------------------------------
# subcommands
# --------------------------------------------------------------------------
def device_info(dev, src):
    try:
        import torch_sdaa
        tsdaa = getattr(torch_sdaa, "__version__", None)
    except Exception as e:
        tsdaa = f"import failed: {e!r}"
    info = dict(torch=torch.__version__, torch_sdaa=tsdaa,
                sdaa_available=bool(torch.sdaa.is_available()) if dev.type == "sdaa" else False,
                device=str(dev), python=platform.python_version(),
                numpy=np.__version__, machine=platform.machine(),
                tested_sha=PINNED_SHA, threads=1, dtype="float64")
    if dev.type == "sdaa":
        try:
            info["device_name"] = torch.sdaa.get_device_name(0)
        except Exception as e:
            info["device_name"] = f"unavailable: {e!r}"
    return info


def cmd_main(args):
    vn, cmap, cjb, C, W_EXACT = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    if args.device == "sdaa":
        probe = torch.zeros(4, dtype=torch.float64, device=dev)
        torch.sdaa.synchronize()
        assert probe.device.type == "sdaa", f"tensor landed on {probe.device}"
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)

    info = device_info(dev, args.src)
    log("device_info: " + json.dumps(info))

    # single-step SDAA execution verification (CPU ref vs device, analytic)
    single_step = {}
    if args.device == "sdaa":
        rng0 = np.random.default_rng(SEED)
        f_np = vn.equilibrium(np.ones(32), rng0.uniform(-.09, .09, 32),
                              rng0.uniform(-.09, .09, 32)).T.copy()
        op_np = vn.Collision("bgk", TAU).operator_matrix()
        ref_cpu = cjb(torch.tensor(f_np, dtype=torch.float64),
                      torch.tensor(op_np, dtype=torch.float64), backend="analytic")
        try:
            out_dev = cjb(torch.tensor(f_np, dtype=torch.float64, device=dev),
                         torch.tensor(op_np, dtype=torch.float64, device=dev),
                         backend="analytic")
            sync()
            single_step = dict(ok=True,
                               max_rel_diff_cpu_vs_sdaa=rel_err(out_dev.cpu(), ref_cpu),
                               input_device=str(torch.tensor(f_np, device=dev).device),
                               output_device=str(out_dev.device),
                               output_dtype=str(out_dev.dtype))
        except Exception:
            single_step = dict(ok=False, error=traceback.format_exc())
    log("single_step: " + json.dumps(single_step))

    methods, get_op = make_methods(vn, cmap, cjb, C, W_EXACT, dev,
                                   args.a5_chunk, args.a5_mode)
    scales = [int(s) for s in args.scales.split(",")]
    sel = [m for m in METHODS if m in [x.strip() for x in args.methods.split(",")]]

    results = dict(schema="adnum-sdaa-opt-01/c12/1", device=str(dev),
                   dtype="float64", pinned_sha=PINNED_SHA,
                   a5=dict(chunk_size=args.a5_chunk, mode=args.a5_mode),
                   warmup=args.warmup, samples_requested=args.repeats,
                   sample_timeout=args.sample_timeout,
                   gates=dict(a1opt_vs_a1o=GATE_A1OPT, ad_vs_a1o=GATE_AD),
                   device_info=info, single_step_verification=single_step,
                   kernel=[])
    csv_rows = []
    t_start = time.time()

    for kind in ("bgk", "mrt"):
        op = get_op(kind)
        for n in scales:
            f = build_inputs(vn, kind, n, dev)
            fh = input_hash(f)
            ref = methods["A1o"](f, op)
            sync()
            for m in sel:
                fn = lambda: methods[m](f, op)
                n_warm = args.warmup
                if m == "A3" and n >= 16384:
                    n_warm = 1
                try:
                    times, peak, note = timed(fn, dev, n_warm, args.repeats,
                                              args.sample_timeout)
                    out = methods[m](f, op)
                    sync()
                    err = None if m == "A0" else rel_err(out, ref)
                    gate = None
                    if m == "A1opt":
                        gate = "PASS" if err < GATE_A1OPT else "FAIL"
                    elif m in ("A2", "A3", "A4", "A5"):
                        gate = "PASS" if err < GATE_AD else "FAIL"
                    rec = dict(kind=kind, cells=n, method=m, input_sha256=fh,
                               error_vs_a1o=err, gate=gate,
                               peak_mem_increment_bytes=peak, note=note,
                               **stats_block(times))
                    results["kernel"].append(rec)
                    csv_rows.append([kind, n, m, rec["median"], rec["mean"],
                                     rec["std"], rec["p10"], rec["p50"],
                                     rec["p90"], rec["n"],
                                     "" if err is None else f"{err:.3e}",
                                     gate or "", note or ""])
                    log(f"{kind} {n} {m}: median={1000*rec['median']:.4f}ms "
                        f"err={err} gate={gate} {note or ''}")
                except Exception:
                    tb = traceback.format_exc()
                    results["kernel"].append(dict(kind=kind, cells=n, method=m,
                                                  input_sha256=fh,
                                                  error="EXCEPTION",
                                                  traceback=tb))
                    log(f"{kind} {n} {m}: EXCEPTION\n{tb}")
            del f, ref

    results["elapsed_sec"] = time.time() - t_start
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    with open(out_dir / "timings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "cells", "method", "median_s", "mean_s", "std_s",
                    "p10_s", "p50_s", "p90_s", "n_samples", "err_vs_a1o",
                    "gate", "note"])
        w.writerows(csv_rows)
    (out_dir / "device_info.txt").write_text(json.dumps(info, indent=2) + "\n")
    log(f"main done in {results['elapsed_sec']:.0f}s -> {out_dir}")


def cmd_a5tune(args):
    vn, cmap, cjb, C, W_EXACT = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    methods, get_op = make_methods(vn, cmap, cjb, C, W_EXACT, dev, None, "jacrev")
    scales = [int(s) for s in args.scales.split(",")]
    chunks = [None if c == "none" else int(c) for c in args.chunks.split(",")]
    out = dict(schema="adnum-sdaa-opt-01/c12/a5tune/1", device=str(dev),
               pinned_sha=PINNED_SHA, per_scale={})
    for kind in ("bgk", "mrt"):
        op = get_op(kind)
        for n in scales:
            f = build_inputs(vn, kind, n, dev)
            ref = methods["A1o"](f, op)
            sync()
            row = {}
            for ch in chunks:
                tag = "none" if ch is None else str(ch)
                for mode in ("jacrev", "jacfwd"):
                    def fn(ch=ch, mode=mode):
                        flat = f.reshape(-1, 9)

                        def one(q):
                            return cmap(q, op)

                        if mode == "jacfwd":
                            eye9 = torch.eye(9, dtype=torch.float64, device=dev)
                            cols = []
                            for jj in range(9):
                                cols.append(torch.func.vmap(
                                    torch.func.jacfwd(one, tangents=eye9[jj]),
                                    chunk_size=ch)(flat))
                            return torch.stack(cols, dim=-1)
                        return torch.func.vmap(torch.func.jacrev(one),
                                              chunk_size=ch)(flat)
                    try:
                        times, peak, note = timed(fn, dev, 2, 5, args.sample_timeout)
                        o = fn()
                        err = rel_err(o, ref)
                        row[f"chunk={tag}/mode={mode}"] = dict(
                            **stats_block(times), peak_mem_increment_bytes=peak,
                            err_vs_a1o=err, note=note)
                        log(f"a5tune {kind} {n} chunk={tag} mode={mode}: "
                            f"median={1000*statistics.median(times):.4f}ms err={err:.2e}")
                    except Exception:
                        row[f"chunk={tag}/mode={mode}"] = dict(
                            error=traceback.format_exc())
            out["per_scale"][f"{kind}/{n}"] = row
            del f
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "a5tune.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"a5tune done -> {out_dir}/a5tune.json")


def cmd_micro(args):
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    out = dict(schema="adnum-sdaa-opt-01/c12/micro/1", device=str(dev))
    # per-launch overhead: single small elementwise op, sync-bracketed
    x = torch.ones(9, dtype=torch.float64, device=dev)
    for _ in range(10):
        x + 1.0
    sync()
    ts = []
    for _ in range(100):
        sync()
        t0 = time.perf_counter()
        y = x + 1.0
        sync()
        ts.append(time.perf_counter() - t0)
    out["launch_overhead_s"] = statistics.median(ts)
    # batched GEMM (N,9,9)@(9,9) and elementwise (N,9,9) at sweep scales
    gemm, elem = {}, {}
    for n in (32, 256, 1024, 4096, 16384, 65536, 262144):
        b = torch.randn(n, 9, 9, dtype=torch.float64, device=dev)
        c9 = torch.randn(9, 9, dtype=torch.float64, device=dev)
        for _ in range(3):
            b @ c9
        sync()
        ts = []
        for _ in range(10):
            sync()
            t0 = time.perf_counter()
            b @ c9
            sync()
            ts.append(time.perf_counter() - t0)
        gemm[str(n)] = statistics.median(ts)
        for _ in range(3):
            b * 1.0000001
        sync()
        ts = []
        for _ in range(10):
            sync()
            t0 = time.perf_counter()
            b * 1.0000001
            sync()
            ts.append(time.perf_counter() - t0)
        elem[str(n)] = statistics.median(ts)
        del b
    out["batched_gemm_9x9_s"] = gemm
    out["elementwise_n99_s"] = elem
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "micro.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"micro done: launch={out['launch_overhead_s']*1e6:.1f}us")


def cmd_compile(args):
    vn, cmap, cjb, C, W_EXACT = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    op = torch.tensor(vn.Collision("bgk", TAU).operator_matrix(),
                      dtype=torch.float64, device=dev)
    f = torch.rand(64, 9, dtype=torch.float64, device=dev) + 0.1
    res = dict(schema="adnum-sdaa-opt-01/c12/compile/1", device=str(dev))
    try:
        fn = torch.compile(lambda q: cmap(q, op))
        out = fn(f)
        sync()
        ref = cmap(f, op)
        res.update(ok=True, max_abs_diff=float((out - ref).abs().max()))
    except Exception:
        res.update(ok=False, error=traceback.format_exc())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "compile_probe.json").write_text(
        json.dumps(res, indent=2, allow_nan=False) + "\n")
    log("compile probe: " + json.dumps({k: v for k, v in res.items() if k != "error"}))
    if not res["ok"]:
        log("compile error tail: " + res["error"].splitlines()[-1])


def cmd_opcount(args):
    vn, cmap, cjb, C, W_EXACT = import_source(args.src)
    dev = torch.device("cpu")
    torch.set_num_threads(1)
    n = args.n
    kind = "bgk"
    op = torch.tensor(vn.Collision(kind, TAU).operator_matrix(), dtype=torch.float64)
    f = build_inputs(vn, kind, n, dev)
    methods, _ = make_methods(vn, cmap, cjb, C, W_EXACT, dev, None, "jacrev")
    out = dict(schema="adnum-sdaa-opt-01/c12/opcount/1", cells=n, kind=kind,
               note="total_aten includes profiler-attributed sub-ops; "
                    "compute_aten = leaf compute kernels used for the "
                    "launch-overhead estimate")
    for m in ("A0", "A1o", "A1opt", "A2", "A4", "A5"):
        total, comp, top = count_ops(lambda: methods[m](f, op))
        out[m] = dict(total_aten_ops=total, compute_aten_ops=comp, top=top)
        log(f"opcount {m}: total={total} compute={comp}")
    # A3: per-cell op count extrapolated (full loop too slow to profile)
    def one(q):
        return cmap(q, op)
    j = torch.func.jacrev(one)
    total, comp, top = count_ops(lambda: j(f[0]))
    out["A3_per_cell"] = dict(total_aten_ops=total, compute_aten_ops=comp, top=top)
    out["A3_total_at_n"] = dict(total_aten_ops=total * n, compute_aten_ops=comp * n)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "opcount.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"opcount done -> {out_dir}/opcount.json")


def cmd_probe(args):
    """Time A3 on the first K elements of a full-scale input (direct
    large-scale rate evidence without a full-scale run)."""
    vn, cmap, cjb, C, W_EXACT = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    methods, get_op = make_methods(vn, cmap, cjb, C, W_EXACT, dev, None, "jacrev")
    out = dict(schema="adnum-sdaa-opt-01/c12/probe/1", device=str(dev),
               pinned_sha=PINNED_SHA)
    for kind in ("bgk", "mrt"):
        op = get_op(kind)
        for n in [int(s) for s in args.scales.split(",")]:
            f = build_inputs(vn, kind, n, dev)
            k = min(args.k, n)
            fk = f[:k]
            fn = lambda: methods["A3"](fk, op)
            times, peak, note = timed(fn, dev, 1, 1, args.sample_timeout)
            err = rel_err(methods["A3"](fk, op), methods["A1o"](fk, op))
            out[f"{kind}/{n}"] = dict(k=k, **stats_block(times),
                                      err_vs_a1o=err, note=note)
            log(f"probe {kind} {n} k={k}: median={times[0]*1e3:.1f}ms "
                f"per_cell={times[0]/k*1e6:.2f}us")
            del f
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "probe.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"probe done -> {out_dir}/probe.json")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("main", "a5tune", "micro", "compile", "opcount", "probe"):
        p = sub.add_parser(name)
        p.add_argument("--src", default="/work/src_repo")
        p.add_argument("--out", default="/out")
        p.add_argument("--device", choices=("cpu", "sdaa"), default="cpu")
        p.add_argument("--scales", default=",".join(map(str, ALL_SCALES)))
        p.add_argument("--methods", default=",".join(METHODS))
        p.add_argument("--repeats", type=int, default=10)
        p.add_argument("--warmup", type=int, default=3)
        p.add_argument("--sample-timeout", type=float, default=90.0)
        p.add_argument("--a5-chunk", type=int, default=0,
                       help="0 = no chunking")
        p.add_argument("--a5-mode", choices=("jacrev", "jacfwd"), default="jacrev")
        p.add_argument("--chunks", default="none,2048,8192,32768")
        p.add_argument("--n", type=int, default=4096)
        p.add_argument("--k", type=int, default=32768)
    args = ap.parse_args()
    if args.cmd == "main":
        args.a5_chunk = args.a5_chunk or None
        cmd_main(args)
    elif args.cmd == "a5tune":
        cmd_a5tune(args)
    elif args.cmd == "micro":
        cmd_micro(args)
    elif args.cmd == "compile":
        cmd_compile(args)
    elif args.cmd == "opcount":
        cmd_opcount(args)
    elif args.cmd == "probe":
        cmd_probe(args)


if __name__ == "__main__":
    main()
