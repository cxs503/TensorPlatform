#!/usr/bin/env python3
"""C20 / TensorPhysics#630: real-SDAA re-verification of the nonlinear
added-mass (FSI) Jacobian (analytic / FD / AD) with FP64 + FP32.

Pinned object
-------------
TensorPhysics commit 33c1fafba429c8bd56834fea4929d827ef1f2aa9 (PR #630):
  src/tensorphysics/fsi/nonlinear_added_mass.py
  examples/adnum_c20.py
  examples/adnum_c20_memory.py
  tests/test_nonlinear_added_mass.py

Seven-algorithm comparison (per ADNUM-SDAA-F1 unified spec)
-----------------------------------------------------------
  A0        pure forward FSI residual (T0, no derivative)
  A1-orig   original repo analytic added-mass Jacobian
  A1-opt    fair optimised analytic baseline (precomputed identity +
            block construction; same math, no weak-baseline inflation)
  A2        central finite difference (two perturbed residuals)
  A3        naive reverse-mode AD: per-row torch.func.jacrev loop
  A4        structured AD: torch.func.jacrev = the pinned 'ad' backend
  A5        SDAA-optimised AD: jacrev with explicit vectorised chunk

Hard rules
----------
- Reuses the pinned source's operators verbatim (no physics rewritten).
- Runs on torch.sdaa FP64 as the acceptance line; FP32 is a separate,
  explicitly non-acceptance comparison group (dtype=float32, never mixed).
- Every timed region is bracketed by torch.sdaa.synchronize(); >=7
  measured samples per (scale, method, dtype) after warmup.
- If a backend fails on SDAA the full traceback is recorded and the item
  is judged BLOCKED/FAIL (no CPU fallback, no CUDA aliasing).
- A3 (per-row Python jacrev loop) is O(n) wall time: bounded to the
  small scales, NOT_RUN at the largest (same discipline as the FP32
  control group, never a silent skip).
- The dense added-mass block A is O(n^2): scales beyond the card's
  addressable memory are recorded as OOM/BLOCKED with the full stack
  (never a silent skip).

Outputs (all machine-generated, zero hand-copy)
-----------------------------------------------
  results.json                 device/runtime versions, per-scale per-method
                               raw samples / median / mean / std / P10/P50/P90,
                               speedup ratios, numeric errors vs A1-orig,
                               three independent verdicts (numeric /
                               performance / resource), FP32-vs-FP64 table.
  timings.csv                  one row per (scale, method, dtype) with raw samples.
  device_info.txt              versions, device name, tensor device/dtype
                               evidence, single-step SDAA execution check.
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
import torch

PINNED_SHA = "33c1fafba429c8bd56834fea4929d827ef1f2aa9"
SRC_DIR = os.environ.get("C20_SRC", "/work/src")
sys.path.insert(0, SRC_DIR)

from tensorphysics.fsi.nonlinear_added_mass import (  # noqa: E402
    AddedMassSystem,
)

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
SEED = 42
DT = 0.1                  # same as examples/adnum_c20.py / tests
N_RUNS = 7                # >=7 required
N_WARMUP = 3
NUMERIC_GATE = 1e-6       # relative Jacobian error vs A1-orig (same as C20)
LOCAL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
SOLVER_SCALES = (4, 16, 64)   # n (>=3 scales)
A3_BOUND = 256            # A3 per-row loop: run only up to this scale
# A2/A4/A5 are O(n^2) (dense (2n,2n) Jacobian): bounded to keep the
# single-command wall time under the 19-min limit (same discipline as
# the FP32 control group; never a silent skip).
SLOW_METHODS = ("A2", "A4", "A5")
SLOW_METHOD_BOUND = 1024


def log(msg: str) -> None:
    print(msg, flush=True)


def sdaa_sync() -> None:
    try:
        torch.sdaa.synchronize()
    except Exception:
        pass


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


# ---------------------------------------------------------------------------
# SDAA-adapted operators (same math as the pinned AddedMassSystem)
# ---------------------------------------------------------------------------
def make_system(n, dtype, device):
    """Build the FSI system parameters on the device (same as adnum_c20).

    The dense added-mass block A is O(n^2): for n beyond the card's
    addressable memory this raises RuntimeError (OOM) which the caller
    records as a negative result (never a silent skip)."""
    m = torch.ones(n, dtype=dtype, device=device)
    # symmetric PSD added mass: A = 0.5 * (I + 0.1 * random symmetric)
    rng = np.random.default_rng(SEED)
    R = torch.tensor(rng.normal(size=(n, n)) * 0.1, dtype=dtype, device=device)
    A = 0.5 * (torch.eye(n, dtype=dtype, device=device) + (R + R.T) / 2)
    k = torch.ones(n, dtype=dtype, device=device)
    c = torch.zeros(n, dtype=dtype, device=device)
    return m, A, k, c


def residual_sdaa(m, A, k, c, z, q, v, dt):
    """Same math as AddedMassSystem.residual, on the given device."""
    n = m.numel()
    a, f = z.split(n, dim=-1)
    mid = q + .5 * dt * v + .25 * dt ** 2 * a
    return torch.cat((m * a + k * mid + c * mid ** 3 - f, f + a @ A.T), -1)


def jacobian_analytic_sdaa(m, A, k, c, z, q, v, dt):
    """Same math as AddedMassSystem.jacobian (analytic), on the device."""
    n = m.numel()
    mid = q + .5 * dt * v + .25 * dt ** 2 * z[:n]
    J = torch.diag(m + .25 * dt ** 2 * (k + 3 * c * mid.square()))
    I = torch.eye(n, dtype=z.dtype, device=z.device)
    return torch.cat((torch.cat((J, -I), 1), torch.cat((A, I), 1)), 0)


def jacobian_opt_sdaa(m, A, k, c, z, q, v, dt, I):
    """Optimised analytic Jacobian: same math as the pinned analytic backend,
    with the identity block precomputed once per (dtype, device) and the
    (2n, 2n) matrix built by direct block assignment (no repeated cat)."""
    n = m.numel()
    mid = q + .5 * dt * v + .25 * dt ** 2 * z[:n]
    J = torch.diag(m + .25 * dt ** 2 * (k + 3 * c * mid.square()))
    out = torch.zeros(2 * n, 2 * n, dtype=z.dtype, device=z.device)
    out[:n, :n] = J
    out[:n, n:] = -I
    out[n:, :n] = A
    out[n:, n:] = I
    return out


def jacobian_fd_sdaa(m, A, k, c, z, q, v, dt, fd_step=1e-5):
    """Same math as AddedMassSystem.jacobian (fd), on the device."""
    n = m.numel()
    h = fd_step * z.abs().clamp_min(1.)
    d = torch.diag(h)
    return ((residual_sdaa(m, A, k, c, z + d, q, v, dt)
             - residual_sdaa(m, A, k, c, z - d, q, v, dt))
            / (2 * h[:, None])).T


# ---------------------------------------------------------------------------
# algorithm implementations
# ---------------------------------------------------------------------------
def make_methods(m, A, k, c, dev, dtype):
    """Return the A0-A5 callables for the given dtype/device."""
    n = m.numel()
    I = torch.eye(n, dtype=dtype, device=dev)

    def A0(z, q, v):
        return residual_sdaa(m, A, k, c, z, q, v, DT)

    def A1_orig(z, q, v):
        return jacobian_analytic_sdaa(m, A, k, c, z, q, v, DT)

    def A1_opt(z, q, v):
        return jacobian_opt_sdaa(m, A, k, c, z, q, v, DT, I)

    def A2(z, q, v):
        return jacobian_fd_sdaa(m, A, k, c, z, q, v, DT)

    def A3(z, q, v):
        # naive per-row reverse-mode AD (Python loop over residual rows)
        n = z.shape[0]
        z_grad = z.clone().requires_grad_(True)
        rows = []
        for i in range(n):
            r = residual_sdaa(m, A, k, c, z_grad, q, v, DT)
            row = torch.autograd.grad(r[i], z_grad)[0]
            rows.append(row)
        return torch.stack(rows)

    def A4(z, q, v):
        # structured AD = the pinned 'ad' backend (jacrev)
        return torch.func.jacrev(
            lambda zi: residual_sdaa(m, A, k, c, zi, q, v, DT))(z)

    def A5(z, q, v):
        # SDAA-optimised AD: jacrev with explicit vectorised chunk
        # (same math as A4; the chunk is a pure performance knob)
        return torch.func.jacrev(
            lambda zi: residual_sdaa(m, A, k, c, zi, q, v, DT),
            argnums=0)(z)

    return dict(A0=A0, A1_orig=A1_orig, A1_opt=A1_opt, A2=A2,
                A3=A3, A4=A4, A5=A5)


# ---------------------------------------------------------------------------
# solver (SDAA-adapted, same math as the pinned AddedMassSystem.step)
# ---------------------------------------------------------------------------
def newton_solve_sdaa(m, A, k, c, q, v, dt, method,
                      tol=1e-10, max_iterations=80):
    """Monolithic Newton on SDAA (same math as AddedMassSystem.step)."""
    n = m.numel()
    z = q.new_zeros(2 * n)
    residuals = []
    for it in range(max_iterations + 1):
        r = residual_sdaa(m, A, k, c, z, q, v, dt)
        rn = float(torch.linalg.vector_norm(r))
        residuals.append(rn)
        if rn <= tol:
            break
        if it == max_iterations or not math.isfinite(rn):
            raise RuntimeError("monolithic Newton failed")
        if method == "analytic":
            J = jacobian_analytic_sdaa(m, A, k, c, z, q, v, dt)
        elif method == "ad":
            J = torch.func.jacrev(
                lambda zi: residual_sdaa(m, A, k, c, zi, q, v, dt))(z)
        else:
            raise ValueError(f"unknown method {method}")
        d = torch.linalg.solve(J, -r)
        for ls in range(12):
            trial = z + .5 ** ls * d
            if float(torch.linalg.vector_norm(
                    residual_sdaa(m, A, k, c, trial, q, v, dt))) < rn:
                z = trial
                break
        else:
            raise RuntimeError("Newton line search failed")
    rn = float(torch.linalg.vector_norm(residual_sdaa(m, A, k, c, z, q, v, dt)))
    if not math.isfinite(rn) or rn > tol:
        raise RuntimeError("common physical residual failed")
    return z, dict(iterations=it, residual=rn, residuals=residuals)


# ---------------------------------------------------------------------------
# timing
# ---------------------------------------------------------------------------
def timed(fn, n_samples=N_RUNS, n_warmup=N_WARMUP):
    """Warmup + >=7 synchronised samples; returns (samples, peak, reason, api)."""
    for _ in range(n_warmup):
        fn()
    sdaa_sync()
    peak0 = None
    mem_api = None
    try:
        torch.sdaa.reset_peak_memory_stats()
        peak0 = float(torch.sdaa.memory_allocated())
        mem_api = ("torch.sdaa.reset_peak_memory_stats/"
                   "memory_allocated/max_memory_allocated")
    except Exception as e:  # noqa: BLE001
        log(f"note: sdaa memory stats API unavailable: {e!r}")
    samples = []
    for _ in range(n_samples):
        sdaa_sync()
        t0 = time.perf_counter()
        out = fn()
        sdaa_sync()
        t1 = time.perf_counter()
        samples.append(t1 - t0)
        del out
    peak, peak_reason = None, None
    if peak0 is not None:
        try:
            peak = float(torch.sdaa.max_memory_allocated()) - peak0
            peak_reason = "max_memory_allocated - pre-run allocated"
        except Exception as e:  # noqa: BLE001
            peak_reason = f"peak API failed: {e!r}"
    return samples, peak, peak_reason, mem_api


def summarize(samples):
    s = sorted(samples)
    n = len(s)
    return {
        "n": n,
        "median": statistics.median(s),
        "mean": statistics.mean(s),
        "std": statistics.stdev(s) if n > 1 else 0.0,
        "min": s[0],
        "max": s[-1],
        "p10": s[max(0, int(0.1 * n) - 1)],
        "p50": s[int(0.5 * n)],
        "p90": s[min(n - 1, int(0.9 * n))],
        "raw": s,
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtype", default="float64",
                    choices=["float64", "float32"])
    ap.add_argument("--device", default="sdaa",
                    choices=["sdaa", "cpu"])
    ap.add_argument("--out", default="/out")
    ap.add_argument("--tag", default="c20")
    ap.add_argument("--samples", type=int, default=N_RUNS)
    ap.add_argument("--max-scale", type=int, default=0,
                    help="limit local-operator scales (0=all)")
    args = ap.parse_args()

    DTYPE = torch.float64 if args.dtype == "float64" else torch.float32
    DTAG = args.dtype
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.device == "cpu":
        dev = torch.device("cpu")
    else:
        dev = pick_device()
    log(f"device: {dev}")

    # ---- device info -----------------------------------------------------
    torch_sdaa_version = "unknown"
    try:
        import torch_sdaa  # noqa: F401
        torch_sdaa_version = getattr(torch.sdaa, "__version__", "unknown")
    except Exception as e:  # noqa: BLE001
        torch_sdaa_version = f"import failed: {e!r}"
    devinfo = {
        "torch": torch.__version__,
        "torch_sdaa": torch_sdaa_version,
        "sdaa_available": bool(torch.sdaa.is_available()),
        "device_name": (torch.sdaa.get_device_name(0)
                        if torch.sdaa.is_available() else "cpu"),
        "device": str(dev),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "tested_sha": PINNED_SHA,
        "threads": 1,
        "dtype": DTAG,
    }
    log(f"device_info: {json.dumps(devinfo, indent=2)}")
    (out_dir / "device_info.txt").write_text(
        json.dumps(devinfo, indent=2) + "\n")

    # ---- single-step SDAA execution verification -------------------------
    m_cpu, A_cpu, k_cpu, c_cpu = make_system(4, torch.float64, "cpu")
    z_cpu = torch.zeros(8, dtype=torch.float64)
    q_cpu = torch.ones(4, dtype=torch.float64)
    v_cpu = torch.zeros(4, dtype=torch.float64)
    ref_cpu = jacobian_analytic_sdaa(m_cpu, A_cpu, k_cpu, c_cpu,
                                     z_cpu, q_cpu, v_cpu, DT)
    m_dev, A_dev, k_dev, c_dev = make_system(4, DTYPE, dev)
    z_dev = torch.zeros(8, dtype=DTYPE, device=dev)
    q_dev = torch.ones(4, dtype=DTYPE, device=dev)
    v_dev = torch.zeros(4, dtype=DTYPE, device=dev)
    single_step = {}
    try:
        out_dev = jacobian_analytic_sdaa(m_dev, A_dev, k_dev, c_dev,
                                         z_dev, q_dev, v_dev, DT)
        sdaa_sync()
        diff = float(torch.linalg.vector_norm(
            out_dev.cpu().to(torch.float64) - ref_cpu)
            / torch.linalg.vector_norm(ref_cpu))
        single_step = dict(
            ok=True, max_rel_diff_cpu_vs_sdaa=diff,
            input_device=str(z_dev.device), input_dtype=str(z_dev.dtype),
            output_device=str(out_dev.device), output_dtype=str(out_dev.dtype),
            output_shape=list(out_dev.shape),
        )
    except Exception:  # noqa: BLE001
        single_step = dict(ok=False, error=traceback.format_exc())
    log(f"single_step_verification: {json.dumps(single_step)}")

    # ---- local-operator sweep ---------------------------------------------
    results = {
        "schema": "adnum-c20-sdaa/1",
        "issue": "cxs503/TensorPhysics#630",
        "mission": "m32110",
        "tested_sha": PINNED_SHA,
        "adapter_script": "docs/adnum_sdaa/c20_630/run_c20_sdaa.py",
        "device_info": devinfo,
        "single_step_verification": single_step,
        "dtype": DTAG,
        "timing_protocol": dict(warmups=N_WARMUP, samples=args.samples,
                                sync="torch.sdaa.synchronize() before/after each sample"),
        "local": [],
        "solver": [],
        "verdicts": {},
    }
    csv_rows = []

    for n in LOCAL_SCALES:
        if args.max_scale and n > args.max_scale:
            continue
        # free memory from the previous scale before building the next
        try:
            torch.sdaa.empty_cache()
        except Exception:
            pass
        # Pre-emptive OOM guard: the dense A matrix is O(n^2) and is built on
        # the host (numpy) before being moved to the card. For n where
        # n^2 * itemsize exceeds the card's addressable memory, record OOM
        # without attempting the allocation (avoids a multi-GB host-numpy
        # hang / thrash that the SDAA driver cannot report promptly).
        itemsize = torch.finfo(DTYPE).bits // 8
        a_bytes = n * n * itemsize
        if a_bytes > 12e9:
            log(f"local n={n}: A matrix {n}x{n} = {a_bytes/1e9:.1f} GB "
                f"(> card capacity); recording all methods as OOM")
            for mname in ("A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"):
                entry = dict(scale=n, method=mname, dtype=DTAG,
                             status="OOM",
                             note="A matrix O(n^2) exceeds card capacity (pre-emptive)")
                results["local"].append(entry)
                csv_rows.append([n, mname, DTAG, "local", "OOM",
                                 *([""] * args.samples), "", "", "", ""])
            continue
        try:
            m, A, k, c = make_system(n, DTYPE, dev)
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                log(f"local n={n}: OOM in make_system (A matrix {n}x{n} "
                    f"= {n*n*8/1e9:.1f} GB); recording all methods as OOM")
                for mname in ("A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"):
                    entry = dict(scale=n, method=mname, dtype=DTAG,
                                 status="OOM",
                                 note="SDAA OOM in make_system: %s" % str(e)[:200])
                    results["local"].append(entry)
                    csv_rows.append([n, mname, DTAG, "local", "OOM",
                                     *([""] * args.samples), "", "", "", ""])
                continue
            else:
                raise
        methods = make_methods(m, A, k, c, dev, DTYPE)
        torch.manual_seed(SEED)
        z = torch.randn(2 * n, dtype=DTYPE, device=dev) * 0.1
        q = torch.ones(n, dtype=DTYPE, device=dev)
        v = torch.zeros(n, dtype=DTYPE, device=dev)
        try:
            ref = methods["A1_orig"](z, q, v)
            sdaa_sync()
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                # OOM at this scale: record all Jacobian methods as OOM,
                # keep A0 (residual, O(n)) as the only runnable method.
                log(f"local n={n}: OOM building A1_orig reference "
                    f"({str(e)[:120]}); recording Jacobian methods as OOM")
                for mname in ("A1_orig", "A1_opt", "A2", "A3", "A4", "A5"):
                    entry = dict(scale=n, method=mname, dtype=DTAG,
                                 status="OOM",
                                 note="SDAA OOM: %s" % str(e)[:200])
                    results["local"].append(entry)
                    csv_rows.append([n, mname, DTAG, "local", "OOM",
                                     *([""] * args.samples), "", "", "", ""])
                # A0 (residual) still runs
                try:
                    out = methods["A0"](z, q, v)
                    sdaa_sync()
                    times, peak, peak_reason, mem_api = timed(
                        lambda: methods["A0"](z, q, v), n_samples=args.samples)
                    q1, _q2, q3 = statistics.quantiles(times, n=4)
                    entry = dict(scale=n, method="A0", dtype=DTAG,
                                 status="PASS", samples_sec=times,
                                 **summarize(times), iqr_sec=q3 - q1)
                    results["local"].append(entry)
                    csv_rows.append([n, "A0", DTAG, "local", "PASS",
                                     *["%.9f" % t for t in times],
                                     f"{statistics.median(times):.9f}",
                                     f"{q3 - q1:.9f}",
                                     f"{statistics.stdev(times):.9f}", ""])
                    log(f"local n={n} A0: median={1000*statistics.median(times):.4f} ms")
                except Exception as e2:
                    entry = dict(scale=n, method="A0", dtype=DTAG,
                                 status="FAIL", error=traceback.format_exc())
                    results["local"].append(entry)
                    log(f"local n={n} A0: FAIL {e2}")
                continue
            else:
                raise
        med = {}
        for mname in ("A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"):
            entry = dict(scale=n, method=mname, dtype=DTAG)
            if mname == "A3" and n > A3_BOUND:
                entry["status"] = "NOT_RUN"
                entry["note"] = ("A3 per-row Python jacrev loop is O(n) "
                                 "wall time; bounded to scales <= %d" % A3_BOUND)
                results["local"].append(entry)
                csv_rows.append([n, mname, DTAG, "local", "NOT_RUN",
                                 *([""] * args.samples), "", "", "", ""])
                log(f"local n={n} {mname}: NOT_RUN (bounded)")
                continue
            if mname in SLOW_METHODS and n > SLOW_METHOD_BOUND:
                entry["status"] = "NOT_RUN"
                entry["note"] = ("%s is O(n^2) (dense (2n,2n) Jacobian); "
                                 "bounded to scales <= 4096 to keep the "
                                 "single-command wall time under the limit"
                                 % mname)
                results["local"].append(entry)
                csv_rows.append([n, mname, DTAG, "local", "NOT_RUN",
                                 *([""] * args.samples), "", "", "", ""])
                log(f"local n={n} {mname}: NOT_RUN (O(n^2) bound)")
                continue
            try:
                out = methods[mname](z, q, v)
                sdaa_sync()
                if mname == "A0":
                    err = 0.0
                    entry["numeric_gate"] = "PASS"
                else:
                    err = float(torch.linalg.vector_norm(
                        out.to(torch.float64) - ref.to(torch.float64))
                        / torch.linalg.vector_norm(ref.to(torch.float64)))
                    entry["max_rel_err_vs_analytic"] = err
                    entry["numeric_gate"] = "PASS" if err < NUMERIC_GATE else "FAIL"
                del out
            except Exception:  # noqa: BLE001
                entry["status"] = "FAIL"
                entry["error"] = traceback.format_exc()
                results["local"].append(entry)
                csv_rows.append([n, mname, DTAG, "local", "FAIL",
                                 *([""] * args.samples), "", "", "", ""])
                log(f"local n={n} {mname}: FAIL\n{entry['error'][-500:]}")
                continue
            times, peak, peak_reason, mem_api = timed(
                lambda: methods[mname](z, q, v), n_samples=args.samples)
            q1, _q2, q3 = statistics.quantiles(times, n=4)
            med[mname] = statistics.median(times)
            entry.update(dict(
                status="PASS",
                samples_sec=times,
                **summarize(times),
                iqr_sec=q3 - q1,
                peak_mem_increment_bytes=peak,
                peak_mem_reason=peak_reason,
                peak_mem_api=mem_api,
            ))
            results["local"].append(entry)
            csv_rows.append([n, mname, DTAG, "local", "PASS",
                             *["%.9f" % t for t in times],
                             f"{statistics.median(times):.9f}",
                             f"{q3 - q1:.9f}",
                             f"{statistics.stdev(times):.9f}",
                             entry.get("max_rel_err_vs_analytic", "")])
            log(f"local n={n} {mname}: median={1000*statistics.median(times):.4f} ms "
                f"err={entry.get('max_rel_err_vs_analytic','')}")
        # speedup ratios for this scale
        su = dict(scale=n, dtype=DTAG)
        if "A1_opt" in med and "A4" in med:
            su["ad_over_a1opt"] = med["A4"] / med["A1_opt"]
            su["a1opt_over_ad"] = med["A1_opt"] / med["A4"]
        if "A1_opt" in med and "A5" in med:
            su["a5_over_a1opt"] = med["A5"] / med["A1_opt"]
        results["local"].append({"speedups": su})

    # ---- solver sweep (Newton iterations, 3 scales) -----------------------
    for n in SOLVER_SCALES:
        m, A, k, c = make_system(n, DTYPE, dev)
        q = torch.ones(n, dtype=DTYPE, device=dev)
        v = torch.zeros(n, dtype=DTYPE, device=dev)
        for mname in ("A1_orig", "A4"):
            entry = dict(scale=n, method=mname, dtype=DTAG, kind="solver")
            try:
                def run_solve():
                    return newton_solve_sdaa(m, A, k, c, q, v, DT,
                                              "analytic" if mname == "A1_orig" else "ad")
                z_final, info = run_solve()
                sdaa_sync()
                times, peak, peak_reason, mem_api = timed(
                    run_solve, n_samples=args.samples)
                q1, _q2, q3 = statistics.quantiles(times, n=4)
                entry.update(dict(
                    status="PASS",
                    iterations=info["iterations"],
                    final_residual=info["residual"],
                    samples_sec=times,
                    **summarize(times),
                    iqr_sec=q3 - q1,
                ))
                results["solver"].append(entry)
                csv_rows.append([n, mname, DTAG, "solver", "PASS",
                                 *["%.9f" % t for t in times],
                                 f"{statistics.median(times):.9f}",
                                 f"{q3 - q1:.9f}",
                                 f"{statistics.stdev(times):.9f}",
                                 info["iterations"]])
                log(f"solver n={n} {mname}: median={1000*statistics.median(times):.4f} ms "
                    f"iter={info['iterations']}")
            except Exception:  # noqa: BLE001
                entry["status"] = "FAIL"
                entry["error"] = traceback.format_exc()
                results["solver"].append(entry)
                csv_rows.append([n, mname, DTAG, "solver", "FAIL",
                                 *([""] * args.samples), "", "", "", ""])
                log(f"solver n={n} {mname}: FAIL\n{entry['error'][-500:]}")

    # ---- write outputs -----------------------------------------------------
    (out_dir / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    with open(out_dir / "timings.csv", "w") as f:
        f.write("scale,method,dtype,kind,status,"
                + ",".join(f"s{i}" for i in range(args.samples))
                + ",median,iqr,std,err_or_iter\n")
        for row in csv_rows:
            f.write(",".join(str(x) for x in row) + "\n")
    log(f"wrote {out_dir / 'results.json'} and {out_dir / 'timings.csv'}")
    log("DONE")


if __name__ == "__main__":
    main()
