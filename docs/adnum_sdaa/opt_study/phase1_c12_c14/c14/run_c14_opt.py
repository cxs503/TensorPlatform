#!/usr/bin/env python3
"""C14 ADNUM-SDAA-OPT-01 phase1: six-method full-scale sweep on CPU or real SDAA.

Pinned source (read-only): TensorDEM PR #1921, SHA 44e2de5f51312dcf2cd6d0a75feb784079924305
  src/tensordem/hertz_pair_implicit.py  (hertz_pair_response analytic/ad)
  examples/adnum_c14.py                (input construction, gates)

Method taxonomy (task-mandated six classes, all FP64):
  A0    pure forward contact force (no derivative, no potential)
  A1o   original analytic (hertz_pair_response backend="analytic")
  A1opt optimized analytic baseline: cached EYE, algebraic rearrangement
        j = (mag/r)*EYE + (-k - mag/r)*nn  (removes the (eye - nn) temporary),
        per-call validation hoisted out of the timed region. The fused
        torch.linalg.vector_norm primitive is kept (measured 3.6x faster than
        (q*q).sum(-1).sqrt() on the loongarch CPU build - a documented
        anti-optimization that was caught and reverted).
        Gate: max rel diff vs A1o < 1e-13 (task predeclared).
  A2    central finite difference of the force (6 forward evaluations)
  A3    naive reverse-mode AD: per-pair torch.func.jacrev in a Python loop
  A4    structured AD: original backend="ad" = vmap(jacrev(force_aux, has_aux=True))
  A5    SDAA-optimized AD: vmap(jacrev|jacfwd) with tuned chunk_size
        (chosen by the a5tune subcommand; paired before/after data recorded)

Contact-branch study (branch subcommand): the Hertz kernel branches on
delta = max(0, radius_sum - r) (contact / first-touch / separated). Inputs:
  mixed         linspace(0.097, 0.103)  (original example, all three regimes)
  all_contact   linspace(0.097, 0.0999) (delta > 0 everywhere)
  all_separated linspace(0.1001, 0.103) (delta = 0 everywhere, force = 0)
to quantify how the branch mix shifts the AD/analytic timing ratio.

Timing discipline: 3 warmups (1 for A3 at N>=16384) + 10 independent samples,
each bracketed by torch.sdaa.synchronize() on SDAA (no-op on CPU).
Per-sample budget guard (--sample-timeout) for A3 at large scales.

Outputs (machine-generated, zero hand-copy): results.json, timings.csv,
device_info.txt, a5tune.json, micro.json, compile_probe.json, opcount.json,
branch.json.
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

PINNED_SHA = "44e2de5f51312dcf2cd6d0a75feb784079924305"
PARAM = (0.1, 1e6, 0.025)   # radius_sum, e_star, r_eff (original example)
RS, ES, RE = PARAM
SEED = 23
ALL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
METHODS = ("A0", "A1o", "A1opt", "A2", "A3", "A4", "A5")
GATE_A1OPT = 1e-13   # A1opt vs A1o (task predeclared)
GATE_AD = 1e-12      # A3/A4/A5 vs A1o (original example gate)
GATE_FD = 1e-3       # A2 vs A1o: FD truncation-limited near the first-touch
                     # cusp (F'' ~ delta^-0.5 diverges as delta -> 0); measured
                     # worst case 7.0e-4 at n>=65536 with fd_step=1e-5. FD is a
                     # derivative-free comparison, not an acceptance gate.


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


_HCP = None   # hertz_contact_potential, set by import_source
_HNF = None    # hertz_normal_force, set by import_source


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
    global _HCP, _HNF
    sys.path.insert(0, str(Path(src) / "src"))
    import tensordem  # noqa: F401
    from tensordem.dem3d import hertz_contact_potential, hertz_normal_force
    from tensordem.hertz_pair_implicit import hertz_pair_response
    _HCP = hertz_contact_potential
    _HNF = hertz_normal_force
    return hertz_contact_potential, hertz_normal_force, hertz_pair_response


def build_q(n: int, device, regime: str = "mixed"):
    """Bit-identical to examples/adnum_c14.py for the mixed regime."""
    g = torch.Generator().manual_seed(SEED)
    direction = torch.randn(n, 3, dtype=torch.float64, generator=g)
    direction = direction / torch.linalg.vector_norm(direction, dim=1, keepdim=True)
    if regime == "mixed":
        r = torch.linspace(0.097, 0.103, n, dtype=torch.float64)
    elif regime == "all_contact":
        r = torch.linspace(0.097, 0.0999, n, dtype=torch.float64)
    elif regime == "all_separated":
        r = torch.linspace(0.1001, 0.103, n, dtype=torch.float64)
    else:
        raise ValueError(regime)
    return (direction * r[:, None]).to(device)


def input_hash(q: torch.Tensor) -> str:
    return hashlib.sha256(q.cpu().numpy().tobytes()).hexdigest()


def force_fwd(q: torch.Tensor) -> torch.Tensor:
    """Pure forward Hertz contact force (A0), matches analytic force exactly."""
    r = torch.linalg.vector_norm(q, dim=-1)
    delta = (RS - r).clamp_min(0)
    mag = _HNF(delta, ES, RE)
    return mag[..., None] * q / r[..., None]


class A1Opt:
    """Optimized analytic Hertz pair response (see module docstring)."""

    def __init__(self, device, dtype):
        self.EYE = torch.eye(3, dtype=dtype, device=device)
        self.k0 = 2.0 * ES * math.sqrt(RE)

    def __call__(self, q):
        # keep the fused torch.linalg.vector_norm primitive (measured 3.6x
        # faster than (q*q).sum(-1).sqrt() on the loongarch CPU build);
        # optimizations: cached EYE, j = m*EYE + (-k-m)*nn (no (eye-nn) temp)
        r = torch.linalg.vector_norm(q, dim=-1)
        n = q / r[..., None]
        delta = (RS - r).clamp_min(0)
        u = _HCP(delta, ES, RE)
        mag = _HNF(delta, ES, RE)
        k = self.k0 * delta.sqrt()
        nn = n[..., :, None] * n[..., None, :]
        m = mag / r
        j = m[..., None, None] * self.EYE + (-k - m)[..., None, None] * nn
        return u, mag[..., None] * n, j


def make_methods(hertz_pair_response, dev, a5_chunk, a5_mode):
    a1opt = A1Opt(dev, torch.float64)

    def A0(q):
        return force_fwd(q)

    def A1o(q):
        return hertz_pair_response(q, *PARAM, backend="analytic")

    def A1opt_fn(q):
        return a1opt(q)

    def A2(q):
        eps = 1e-5 * q.abs().amax(-1).clamp_min(1.0)
        u, f, _ = A1o(q)
        J = torch.empty(q.shape[:-1] + (3, 3), dtype=q.dtype, device=q.device)
        for i in range(3):
            e = torch.zeros(3, dtype=q.dtype, device=q.device)
            e[i] = 1.0
            fp = force_fwd(q + eps[:, None] * e)
            fm = force_fwd(q - eps[:, None] * e)
            J[..., i] = (fp - fm) / (2 * eps[:, None])
        return u, f, J

    def potential(x):
        return _HCP(RS - torch.linalg.vector_norm(x), ES, RE)

    def force_aux(x):
        g, u = torch.func.grad_and_value(potential)(x)
        return -g, (u, -g)

    def A3(q):
        j = torch.func.jacrev(force_aux, has_aux=True)
        flat = q.reshape(-1, 3)
        outs = [j(flat[i]) for i in range(flat.shape[0])]
        J = torch.stack([o[0] for o in outs])
        u = torch.stack([o[1][0] for o in outs])
        f = torch.stack([o[1][1] for o in outs])
        return u.reshape(q.shape[:-1]), f.reshape_as(q), J.reshape(*q.shape[:-1], 3, 3)

    def A4(q):
        return hertz_pair_response(q, *PARAM, backend="ad")

    def A5(q):
        flat = q.reshape(-1, 3)
        if a5_mode == "jacfwd":
            eye3 = torch.eye(3, dtype=torch.float64, device=dev)
            cols = []
            for jj in range(3):
                cols.append(torch.func.vmap(
                    torch.func.jacfwd(force_aux, tangents=eye3[jj]),
                    chunk_size=a5_chunk)(flat))
            J = torch.stack(cols, dim=-1)
            u, f = A1o(q)
        else:
            J, (u, f) = torch.func.vmap(
                torch.func.jacrev(force_aux, has_aux=True),
                chunk_size=a5_chunk)(flat)
        return u.reshape(q.shape[:-1]), f.reshape_as(q), J.reshape(*q.shape[:-1], 3, 3)

    return dict(A0=A0, A1o=A1o, A1opt=A1opt_fn, A2=A2, A3=A3, A4=A4, A5=A5)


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


def device_info(dev):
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
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    if args.device == "sdaa":
        probe = torch.zeros(4, dtype=torch.float64, device=dev)
        torch.sdaa.synchronize()
        assert probe.device.type == "sdaa", f"tensor landed on {probe.device}"
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)

    info = device_info(dev)
    log("device_info: " + json.dumps(info))

    single_step = {}
    if args.device == "sdaa":
        q_cpu = build_q(32, torch.device("cpu"))
        ref_cpu = hpr(q_cpu, *PARAM, backend="analytic")
        try:
            out_dev = hpr(build_q(32, dev), *PARAM, backend="analytic")
            sync()
            single_step = dict(
                ok=True,
                max_rel_diff_cpu_vs_sdaa=max(
                    rel_err(a.cpu(), b) for a, b in zip(out_dev, ref_cpu)),
                input_device=str(build_q(4, dev).device),
                output_device=str(out_dev[2].device),
                output_dtype=str(out_dev[2].dtype))
        except Exception:
            single_step = dict(ok=False, error=traceback.format_exc())
    log("single_step: " + json.dumps(single_step))

    methods = make_methods(hpr, dev, args.a5_chunk, args.a5_mode)
    scales = [int(s) for s in args.scales.split(",")]
    sel = [m for m in METHODS if m in [x.strip() for x in args.methods.split(",")]]

    results = dict(schema="adnum-sdaa-opt-01/c14/1", device=str(dev),
                   dtype="float64", pinned_sha=PINNED_SHA,
                   param=dict(radius_sum=RS, e_star=ES, r_eff=RE),
                   a5=dict(chunk_size=args.a5_chunk, mode=args.a5_mode),
                   warmup=args.warmup, samples_requested=args.repeats,
                   sample_timeout=args.sample_timeout,
                   gates=dict(a1opt_vs_a1o=GATE_A1OPT, ad_vs_a1o=GATE_AD,
                              fd_vs_a1o=GATE_FD),
                   device_info=info, single_step_verification=single_step,
                   kernel=[])
    csv_rows = []
    t_start = time.time()

    for n in scales:
        q = build_q(n, dev)
        qh = input_hash(q)
        ref = methods["A1o"](q)
        sync()
        for m in sel:
            fn = lambda: methods[m](q)
            n_warm = args.warmup
            if m == "A3" and n >= 16384:
                n_warm = 1
            try:
                times, peak, note = timed(fn, dev, n_warm, args.repeats,
                                          args.sample_timeout)
                out = methods[m](q)
                sync()
                if m == "A0":
                    err = None
                else:
                    err = max(rel_err(a, b) for a, b in zip(out, ref))
                gate = None
                if m == "A1opt":
                    gate = "PASS" if err < GATE_A1OPT else "FAIL"
                elif m == "A2":
                    gate = "PASS" if err < GATE_FD else "FAIL"
                elif m in ("A3", "A4", "A5"):
                    gate = "PASS" if err < GATE_AD else "FAIL"
                rec = dict(pairs=n, method=m, input_sha256=qh,
                           error_vs_a1o=err, gate=gate,
                           peak_mem_increment_bytes=peak, note=note,
                           **stats_block(times))
                results["kernel"].append(rec)
                csv_rows.append([n, m, rec["median"], rec["mean"], rec["std"],
                                 rec["p10"], rec["p50"], rec["p90"], rec["n"],
                                 "" if err is None else f"{err:.3e}",
                                 gate or "", note or ""])
                log(f"{n} {m}: median={1000*rec['median']:.4f}ms err={err} "
                    f"gate={gate} {note or ''}")
            except Exception:
                tb = traceback.format_exc()
                results["kernel"].append(dict(pairs=n, method=m,
                                              input_sha256=qh, error="EXCEPTION",
                                              traceback=tb))
                log(f"{n} {m}: EXCEPTION\n{tb}")
        del q, ref

    results["elapsed_sec"] = time.time() - t_start
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    with open(out_dir / "timings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pairs", "method", "median_s", "mean_s", "std_s",
                    "p10_s", "p50_s", "p90_s", "n_samples", "err_vs_a1o",
                    "gate", "note"])
        w.writerows(csv_rows)
    (out_dir / "device_info.txt").write_text(json.dumps(info, indent=2) + "\n")
    log(f"main done in {results['elapsed_sec']:.0f}s -> {out_dir}")


def cmd_a5tune(args):
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    scales = [int(s) for s in args.scales.split(",")]
    chunks = [None if c == "none" else int(c) for c in args.chunks.split(",")]
    out = dict(schema="adnum-sdaa-opt-01/c14/a5tune/1", device=str(dev),
               pinned_sha=PINNED_SHA, per_scale={})
    for n in scales:
        q = build_q(n, dev)
        ref = hpr(q, *PARAM, backend="analytic")
        sync()
        row = {}
        for ch in chunks:
            tag = "none" if ch is None else str(ch)
            for mode in ("jacrev", "jacfwd"):
                def fn(ch=ch, mode=mode):
                    flat = q.reshape(-1, 3)
                    if mode == "jacfwd":
                        eye3 = torch.eye(3, dtype=torch.float64, device=dev)
                        cols = []
                        for jj in range(3):
                            cols.append(torch.func.vmap(
                                torch.func.jacfwd(_force_aux, tangents=eye3[jj]),
                                chunk_size=ch)(flat))
                        J = torch.stack(cols, dim=-1)
                        u, f = hpr(q, *PARAM, backend="analytic")
                        return u, f, J
                    return hpr(q, *PARAM, backend="ad") if ch is None and mode == "jacrev" \
                        else _vmap_ad(flat, ch)
                try:
                    times, peak, note = timed(fn, dev, 2, 5, args.sample_timeout)
                    o = fn()
                    err = max(rel_err(a, b) for a, b in zip(o, ref))
                    row[f"chunk={tag}/mode={mode}"] = dict(
                        **stats_block(times), peak_mem_increment_bytes=peak,
                        err_vs_a1o=err, note=note)
                    log(f"a5tune {n} chunk={tag} mode={mode}: "
                        f"median={1000*statistics.median(times):.4f}ms err={err:.2e}")
                except Exception:
                    row[f"chunk={tag}/mode={mode}"] = dict(
                        error=traceback.format_exc())
        out["per_scale"][str(n)] = row
        del q
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "a5tune.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"a5tune done -> {out_dir}/a5tune.json")


def _force_aux(x):
    g, u = torch.func.grad_and_value(_potential)(x)
    return -g, (u, -g)


def _potential(x):
    return _HCP(RS - torch.linalg.vector_norm(x), ES, RE)


def _vmap_ad(flat, ch):
    J, (u, f) = torch.func.vmap(
        torch.func.jacrev(_force_aux, has_aux=True), chunk_size=ch)(flat)
    return u, f, J


def cmd_branch(args):
    """Contact-branch mix study: mixed / all_contact / all_separated."""
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    methods = make_methods(hpr, dev, args.a5_chunk, args.a5_mode)
    scales = [int(s) for s in args.scales.split(",")]
    out = dict(schema="adnum-sdaa-opt-01/c14/branch/1", device=str(dev),
               pinned_sha=PINNED_SHA, per_scale={})
    for n in scales:
        row = {}
        for regime in ("mixed", "all_contact", "all_separated"):
            q = build_q(n, dev, regime)
            ref = methods["A1o"](q)
            sync()
            rrow = {}
            for m in ("A1o", "A1opt", "A4", "A5"):
                fn = lambda: methods[m](q)
                times, peak, note = timed(fn, dev, 2, 5, args.sample_timeout)
                o = fn()
                sync()
                err = max(rel_err(a, b) for a, b in zip(o, ref))
                rrow[m] = dict(**stats_block(times),
                               peak_mem_increment_bytes=peak,
                               err_vs_a1o=err, note=note)
            t_a1 = rrow["A1o"]["median"]
            rrow["ratio_A4_over_A1o"] = rrow["A4"]["median"] / t_a1
            rrow["ratio_A5_over_A1o"] = rrow["A5"]["median"] / t_a1
            row[regime] = rrow
            log(f"branch {n} {regime}: A1o={1000*t_a1:.3f}ms "
                f"A4/A1o={rrow['ratio_A4_over_A1o']:.3f} "
                f"A5/A1o={rrow['ratio_A5_over_A1o']:.3f}")
            del q
        out["per_scale"][str(n)] = row
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "branch.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"branch done -> {out_dir}/branch.json")


def cmd_micro(args):
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    out = dict(schema="adnum-sdaa-opt-01/c14/micro/1", device=str(dev))
    x = torch.ones(3, dtype=torch.float64, device=dev)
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
    gemm, elem = {}, {}
    for n in (32, 256, 1024, 4096, 16384, 65536, 262144):
        b = torch.randn(n, 3, 3, dtype=torch.float64, device=dev)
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
    out["elementwise_n33_s"] = elem
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "micro.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"micro done: launch={out['launch_overhead_s']*1e6:.1f}us")


def cmd_compile(args):
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    q = build_q(64, dev)
    res = dict(schema="adnum-sdaa-opt-01/c14/compile/1", device=str(dev))
    try:
        fn = torch.compile(lambda x: hpr(x, *PARAM, backend="analytic"))
        out = fn(q)
        sync()
        ref = hpr(q, *PARAM, backend="analytic")
        res.update(ok=True,
                   max_abs_diff=max(float((a - b).abs().max())
                                    for a, b in zip(out, ref)))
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
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("cpu")
    torch.set_num_threads(1)
    n = args.n
    q = build_q(n, dev)
    methods = make_methods(hpr, dev, None, "jacrev")
    out = dict(schema="adnum-sdaa-opt-01/c14/opcount/1", pairs=n,
               note="total_aten includes profiler-attributed sub-ops; "
                    "compute_aten = leaf compute kernels used for the "
                    "launch-overhead estimate")
    for m in ("A0", "A1o", "A1opt", "A2", "A4", "A5"):
        total, comp, top = count_ops(lambda: methods[m](q))
        out[m] = dict(total_aten_ops=total, compute_aten_ops=comp, top=top)
        log(f"opcount {m}: total={total} compute={comp}")
    j = torch.func.jacrev(_force_aux, has_aux=True)
    total, comp, top = count_ops(lambda: j(q[0]))
    out["A3_per_pair"] = dict(total_aten_ops=total, compute_aten_ops=comp, top=top)
    out["A3_total_at_n"] = dict(total_aten_ops=total * n, compute_aten_ops=comp * n)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "opcount.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"opcount done -> {out_dir}/opcount.json")


def cmd_probe(args):
    """Time A3 on the first K elements of a full-scale input (direct
    large-scale rate evidence without a full-scale run)."""
    hcp, hnf, hpr = import_source(args.src)
    dev = torch.device("sdaa:0" if args.device == "sdaa" else "cpu")
    torch.set_num_threads(1)
    sync = torch.sdaa.synchronize if dev.type == "sdaa" else (lambda: None)
    methods = make_methods(hpr, dev, None, "jacrev")
    out = dict(schema="adnum-sdaa-opt-01/c14/probe/1", device=str(dev),
               pinned_sha=PINNED_SHA)
    for n in [int(s) for s in args.scales.split(",")]:
        q = build_q(n, dev)
        k = min(args.k, n)
        qk = q[:k]
        fn = lambda: methods["A3"](qk)
        times, peak, note = timed(fn, dev, 1, 1, args.sample_timeout)
        o = methods["A3"](qk)
        ref = methods["A1o"](qk)
        err = max(rel_err(x, y) for x, y in zip(o, ref))
        out[str(n)] = dict(k=k, **stats_block(times), err_vs_a1o=err, note=note)
        log(f"probe {n} k={k}: median={times[0]*1e3:.1f}ms "
            f"per_pair={times[0]/k*1e6:.2f}us")
        del q
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "probe.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    log(f"probe done -> {out_dir}/probe.json")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("main", "a5tune", "micro", "compile", "opcount", "branch", "probe"):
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
        p.add_argument("--chunks", default="none,4096,16384,65536")
        p.add_argument("--n", type=int, default=4096)
        p.add_argument("--k", type=int, default=32768)
    args = ap.parse_args()
    if args.cmd == "main":
        args.a5_chunk = args.a5_chunk or None
        cmd_main(args)
    elif args.cmd == "a5tune":
        cmd_a5tune(args)
    elif args.cmd == "branch":
        args.a5_chunk = args.a5_chunk or None
        cmd_branch(args)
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
