#!/usr/bin/env python3
"""C14 ADNUM-SDAA FP32 full-scale control group — real SDAA, dtype=float32 (m32169).

Companion to the existing FP64 artifacts:
  * opt_study/phase1_c12_c14/c14/results_sdaa.json  (six-method full-scale sweep, FP64)
  * c14_1410/results.json                           (batch re-verification, FP64)
Same pinned source (TensorDEM @ 44e2de5f51312dcf2cd6d0a75feb784079924305,
read-only checkout at /work/src_repo), same PARAM (0.1, 1e6, 0.025), same
seed 23, same six-method taxonomy (A0/A1o/A1opt/A2/A3/A4/A5), same scales
(32..262144). FP32 is a separate control group; it NEVER substitutes FP64
acceptance.

Method taxonomy (identical to the FP64 opt-study mainline):
  A0    pure forward contact force (no derivative, no potential)
  A1o   original analytic (hertz_pair_response backend="analytic")
  A1opt optimized analytic baseline (cached EYE, algebraic rearrangement)
  A2    central finite difference of the force (6 forward evaluations,
        relative step eps = 1e-5 * |q| — identical to the FP64 mainline)
  A3    naive reverse-mode AD: per-pair torch.func.jacrev in a Python loop
  A4    structured AD: original backend="ad" = vmap(jacrev(force_aux, has_aux=True))
  A5    SDAA-optimized AD: vmap(jacrev(force_aux, has_aux=True), chunk=None)

Control-group adaptation (source module untouched; math identical):
  * _validate      : relaxed to accept float32/float64 (FP64-only contract
                     relaxed ONLY for this comparison group)
  * _hertz_argument: no silent upcast — a float32 overlap stays float32
                     (the stock dem3d helper promotes to float64; without
                     this patch the "analytic" backend would silently
                     produce float64 output, which the task forbids)

Timing discipline: warmup 3 + >=7 synchronized samples
(torch.sdaa.synchronize() bracket). A3 (per-pair jacrev loop) is O(n):
  * n <= 4096   : 7 samples (fits the 19-min host budget)
  * n == 16384  : 3 samples (reduced; consistent with FP64 mainline which
                  also reduced A3 samples at large scales)
  * n >= 65536  : NOT_RUN (per-pair loop infeasible; consistent with FP64
                  mainline which recorded A3@262144 NOT_RUN)

Outputs (machine-generated, zero hand-copy):
  /out/results_fp32.json, /out/timings_fp32.csv, /out/device_info_fp32.txt
"""
from __future__ import annotations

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

import torch

PINNED_SHA = "44e2de5f51312dcf2cd6d0a75feb784079924305"
D = torch.float32
DTAG = "fp32"
PARAM = (0.1, 1e6, 0.025)   # radius_sum, e_star, r_eff — identical to FP64
RS, ES, RE = PARAM
SEED = 23
ALL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
METHODS = ("A0", "A1o", "A1opt", "A2", "A3", "A4", "A5")
N_WARM = 3
N_SAMPLES = 7              # task: >=7 synchronized samples
WALL_BUDGET_S = 16 * 60     # stop starting new arms after 16 min (19-min cap)
GATE_A1OPT = 1e-13          # A1opt vs A1o (FP64 gate; FP32 records honest value)
GATE_AD = 1e-12             # A3/A4/A5 vs A1o (FP64 gate)
GATE_FD = 1e-3              # A2 vs A1o (FD truncation-limited)


def log(m):
    print(m, flush=True)


def rel_err(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def pct(xs, p):
    import numpy as np
    return float(np.percentile(np.asarray(xs, dtype=np.float64), p))


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs),
                median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                p10=pct(xs, 10), p50=pct(xs, 50), p90=pct(xs, 90),
                raw=xs)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


# ---- pinned source import (read-only checkout at /work/src_repo) ----
def import_source():
    sys.path.insert(0, "/work/src_repo/src")
    import tensordem  # noqa: F401
    from tensordem.dem3d import hertz_contact_potential, hertz_normal_force
    from tensordem.hertz_pair_implicit import hertz_pair_response
    return hertz_contact_potential, hertz_normal_force, hertz_pair_response


def build_q(n, device, regime="mixed"):
    """Bit-identical to the FP64 opt-study build_q (run_c14_opt.py): identical
    rng draw order and float64 values; ONLY the output dtype differs (float32
    here = float32 rounding of the float64 inputs)."""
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
    return (direction * r[:, None]).to(dtype=D, device=device)


def force_fwd(q):
    """Pure forward Hertz contact force (A0), matches analytic force exactly."""
    r = torch.linalg.vector_norm(q, dim=-1)
    delta = (RS - r).clamp_min(0)
    mag = _HNF(delta, ES, RE)
    return mag[..., None] * q / r[..., None]


class A1Opt:
    """Optimized analytic Hertz pair response (FP32; see FP64 mainline)."""

    def __init__(self, device, dtype):
        self.EYE = torch.eye(3, dtype=dtype, device=device)
        self.k0 = 2.0 * ES * math.sqrt(RE)

    def __call__(self, q):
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


def make_methods(hpr, dev):
    a1opt = A1Opt(dev, D)

    def A0(q):
        return force_fwd(q)

    def A1o(q):
        return hpr(q, *PARAM, backend="analytic")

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
        return _HCP(RS - torch.linalg.vector_norm(x), *PARAM[1:])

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
        return hpr(q, *PARAM, backend="ad")

    def A5(q):
        flat = q.reshape(-1, 3)
        J, (u, f) = torch.func.vmap(
            torch.func.jacrev(force_aux, has_aux=True),
            chunk_size=None)(flat)
        return u.reshape(q.shape[:-1]), f.reshape_as(q), J.reshape(*q.shape[:-1], 3, 3)

    return dict(A0=A0, A1o=A1o, A1opt=A1opt_fn, A2=A2, A3=A3, A4=A4, A5=A5)


def sample_plan(method, n):
    """A3 (per-pair jacrev loop) is O(n); reduce/stop at large scales
    (consistent with the FP64 mainline). Other arms keep >=7."""
    if method == "A3":
        if n <= 4096:
            return N_SAMPLES, N_WARM
        if n == 16384:
            return 3, 1
        return 0, 0  # NOT_RUN: per-pair loop infeasible (timeout evidence)
    return N_SAMPLES, N_WARM


def timed(fn, dev, n_warm, n_samples):
    sync = torch.sdaa.synchronize
    for _ in range(n_warm):
        fn()
    sync()
    peak0 = None
    try:
        torch.sdaa.reset_peak_memory_stats()
        peak0 = float(torch.sdaa.memory_allocated())
    except Exception:
        peak0 = None
    times = []
    for _ in range(n_samples):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        times.append(time.perf_counter() - t0)
        del out
    peak = None
    if peak0 is not None:
        try:
            peak = float(torch.sdaa.max_memory_allocated() - peak0)
        except Exception:
            peak = None
    return times, peak


def main():
    hcp, hnf, hpr = import_source()
    global _HCP, _HNF
    _HCP, _HNF = hcp, hnf

    # ---- documented control-group adaptation: relax FP64-only contract ----
    # (source module untouched; math identical). FP32 group is a comparison,
    # never an acceptance path.
    import tensordem.dem3d as dem3d
    import tensordem.hertz_pair_implicit as hpi

    def _validate_relaxed(q, radius_sum, e_star, r_eff):
        if (q.ndim < 1 or q.shape[-1] != 3 or q.numel() == 0
                or q.dtype not in (torch.float32, torch.float64)):
            raise ValueError(
                "q must be a non-empty float32/float64 tensor ending in (3,)")
        if not all(math.isfinite(x) and x > 0 for x in (radius_sum, e_star, r_eff)):
            raise ValueError("positive finite Hertz parameters required")
        if not bool(torch.isfinite(q).all() and (torch.linalg.vector_norm(q, dim=-1) > 0).all()):
            raise ValueError("finite noncoincident particle centers required")
    hpi._validate = _validate_relaxed

    def _hertz_argument_no_upcast(value):
        """Keep the input dtype (no silent float64 promotion)."""
        if isinstance(value, torch.Tensor):
            if not value.is_floating_point():
                raise TypeError("overlap must be a floating-point tensor")
            return value
        return torch.tensor(float(value), dtype=D)
    dem3d._hertz_argument = _hertz_argument_no_upcast

    dev = torch.device("sdaa:0")
    probe = torch.zeros(4, dtype=D, device=dev)
    torch.sdaa.synchronize()
    assert probe.device.type == "sdaa", f"tensor landed on {probe.device}"
    torch.set_num_threads(1)

    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(__import__("torch_sdaa"), "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=str(dev), dtype="float32", dtag=DTAG,
                python=platform.python_version(),
                machine=platform.machine(), tested_sha=PINNED_SHA,
                threads=1,
                validate_patch="relaxed to float32/float64 (control group only)",
                hertz_argument_patch="no silent float64 upcast (control group only)")
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:
        info["device_name"] = f"unavailable: {e!r}"
    open("/out/device_info_fp32.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    # ---- strict dtype verification (no silent upcast) ----
    q32 = build_q(32, dev)
    u32, f32, j32 = hpr(q32, *PARAM, backend="analytic")
    torch.sdaa.synchronize()
    dtype_ok = (q32.dtype == torch.float32 and u32.dtype == torch.float32
                and f32.dtype == torch.float32 and j32.dtype == torch.float32)
    log(f"dtype verification: q={q32.dtype} u={u32.dtype} f={f32.dtype} "
        f"j={j32.dtype} ok={dtype_ok}")
    if not dtype_ok:
        log("FATAL: silent dtype upcast detected — aborting (no FP32 acceptance).")
        json.dump({"fatal": "silent dtype upcast", "dtype_verification": {
            "ok": False, "input_dtype": str(q32.dtype),
            "output_dtype": str(j32.dtype)}},
            open("/out/results_fp32.json", "w"), indent=2)
        return 2

    methods = make_methods(hpr, dev)
    results = dict(schema="adnum-sdaa-fp32/c14/1", device=str(dev),
                   dtype="float32", dtag=DTAG, pinned_sha=PINNED_SHA,
                   param=dict(radius_sum=RS, e_star=ES, r_eff=RE),
                   warmup=N_WARM, samples_requested=N_SAMPLES,
                   gates=dict(a1opt_vs_a1o=GATE_A1OPT, ad_vs_a1o=GATE_AD,
                              fd_vs_a1o=GATE_FD),
                   device_info=info,
                   dtype_verification=dict(ok=bool(dtype_ok),
                                            input_dtype=str(q32.dtype),
                                            output_dtype=str(j32.dtype)),
                   kernel=[], complete=False)
    TIMINGS = []
    T0 = time.time()

    def flush():
        results["elapsed_sec"] = time.time() - T0
        json.dump(results, open("/out/results_fp32.json", "w"),
                  indent=2, allow_nan=True)
        with open("/out/timings_fp32.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pairs", "method", "median_s", "mean_s", "std_s",
                        "p10_s", "p50_s", "p90_s", "n_samples",
                        "err_vs_a1o", "gate", "note"])
            w.writerows(TIMINGS)

    for n in ALL_SCALES:
        if time.time() - T0 > WALL_BUDGET_S:
            results["kernel"].append({"pairs": n, "method": "ALL",
                                      "status": "NOT_RUN",
                                      "note": "wall budget guard (19-min cap)"})
            log(f"  n={n}: WALL BUDGET EXCEEDED — stopping")
            break
        q = build_q(n, dev)
        qh = sha256_bytes(q.cpu().numpy().tobytes())
        ref = methods["A1o"](q)
        torch.sdaa.synchronize()
        log(f"batch n={n} input_sha256={qh}")
        for m in METHODS:
            ns, nw = sample_plan(m, n)
            if ns == 0:
                results["kernel"].append(dict(
                    pairs=n, method=m, input_sha256=qh, status="NOT_RUN",
                    note="A3 per-pair jacrev loop infeasible at this scale "
                         "(timeout evidence; consistent with FP64 mainline)"))
                TIMINGS.append([n, m, "", "", "", "", "", "", 0, "", "", "NOT_RUN"])
                log(f"  n={n} {m}: NOT_RUN (infeasible)")
                continue
            try:
                fn = lambda: methods[m](q)
                times, peak = timed(fn, dev, nw, ns)
                out = methods[m](q)
                torch.sdaa.synchronize()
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
                           peak_mem_increment_bytes=peak,
                           **stats_block(times))
                results["kernel"].append(rec)
                TIMINGS.append([n, m, rec["median"], rec["mean"], rec["std"],
                                rec["p10"], rec["p50"], rec["p90"], rec["n"],
                                "" if err is None else f"{err:.3e}",
                                gate or "", ""])
                log(f"  n={n} {m}: median={1000*rec['median']:.4f}ms "
                    f"err={err} gate={gate} peak={peak}")
            except Exception as e:
                tb = traceback.format_exc()
                results["kernel"].append(dict(
                    pairs=n, method=m, input_sha256=qh, status="ERROR",
                    error=f"{type(e).__name__}: {e}", traceback=tb[-400:]))
                TIMINGS.append([n, m, "", "", "", "", "", "", 0, "", "", "ERROR"])
                log(f"  n={n} {m}: ERROR {type(e).__name__}: {str(e)[:120]}")
            flush()
        del q, ref

    results["complete"] = True
    flush()
    log(f"SDAA_C14_FP32_DONE wall={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
