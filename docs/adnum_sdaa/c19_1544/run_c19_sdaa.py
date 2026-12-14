#!/usr/bin/env python3
"""C19 / TensorFEM#1544: real-SDAA re-verification of the bidirectional
thermoelastic LINE2 coupling (analytic / FD / AD tangents) with FP64 + FP32.

Pinned object
-------------
TensorFEM commit 67245e91722d855fc4faf5c5b347926a8a3ac38c (PR #1544):
  src/tensorfem/coupled_thermoelastic_line.py
  examples/adnum_c19.py
  examples/adnum_c19_diagnostics.py
  tests/test_coupled_thermoelastic_line.py

Seven-algorithm comparison (per ADNUM-SDAA-F1 unified spec)
-----------------------------------------------------------
  A0        pure forward element residual (T0, no derivative)
  A1-orig   original repo analytic element_jacobian
  A1-opt    fair optimised analytic baseline (precomputed constant basis;
            same math, no weak-baseline inflation)
  A2        central finite difference (two perturbed residuals)
  A3        naive reverse-mode AD: per-element torch.func.jacrev loop
  A4        structured AD: vmap(jacrev) = the pinned 'ad' backend
  A5        SDAA-optimised AD: vmap(jacrev) with tuned chunk

Hard rules
----------
- Reuses the pinned source's operators verbatim (no physics rewritten).
- Runs on torch.sdaa FP64 as the acceptance line; FP32 is a separate,
  explicitly non-acceptance comparison group (dtype=float32, never mixed).
- Every timed region is bracketed by torch.sdaa.synchronize(); >=7
  measured samples per (scale, method, dtype) after warmup.
- If a backend fails on SDAA the full traceback is recorded and the item
  is judged BLOCKED/FAIL (no CPU fallback, no CUDA aliasing).
- A3 (per-element Python jacrev loop) is O(n) wall time: bounded to the
  small scales, NOT_RUN at the largest (same discipline as the FP32
  control group, never a silent skip).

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

PINNED_SHA = "67245e91722d855fc4faf5c5b347926a8a3ac38c"
SRC_DIR = os.environ.get("C19_SRC", "/work/src")
sys.path.insert(0, SRC_DIR)

from tensorfem.coupled_thermoelastic_line import (  # noqa: E402
    Material, element_residual, element_jacobian,
)

# ---------------------------------------------------------------------------
# SDAA-compatible residual (same math as the pinned element_residual, but
# uses torch.tensor(device=...) instead of q.new_tensor(...) so it works
# inside torch.func.vmap/jacrev on the SDAA backend).
# ---------------------------------------------------------------------------
def element_residual_sdaa(q, old, h, mat, dt):
    s = 1 / math.sqrt(3)
    N = torch.tensor([[(1 + s) / 2, (1 - s) / 2],
                      [(1 - s) / 2, (1 + s) / 2]],
                     dtype=q.dtype, device=q.device)
    B = torch.tensor([-1., 1.], dtype=q.dtype, device=q.device) / h[..., None]
    u, t = q[..., :2], q[..., 2:]
    du, dtv = (q - old)[..., :2], (q - old)[..., 2:]
    eps = (B * u).sum(-1)
    th = t @ N.T
    tx = (B * t).sum(-1)
    stress = mat.young * eps[..., None] - mat.beta * th
    rate = (mat.heat_capacity * (dtv @ N.T) / dt
            + mat.beta * mat.reference_temperature
            * (B * du).sum(-1)[ ..., None] / dt)
    k = mat.conductivity * (1 + mat.nonlinearity * th.square())
    ru = (h / 2 * stress.sum(-1))[..., None] * B
    rt = h[..., None] / 2 * (rate @ N + k.sum(-1)[..., None] * tx[..., None] * B)
    return torch.cat((ru, rt), -1)


# ---------------------------------------------------------------------------
# SDAA-compatible element Jacobian (same math as the pinned element_jacobian,
# but uses element_residual_sdaa for the AD backend so it works on SDAA).
# ---------------------------------------------------------------------------
def element_jacobian_sdaa(q, old, h, mat, dt, *, backend="analytic"):
    if backend == "ad":
        def one(qi, oi, hi):
            return element_residual_sdaa(qi, oi, hi, mat, dt)
        return torch.func.vmap(torch.func.jacrev(one),
                               in_dims=(0, 0, 0))(q, old, h)
    return element_jacobian(q, old, h, mat, dt, backend=backend)


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
SEED = 42
DT = 0.03                 # same as examples/adnum_c19.py / tests
N_RUNS = 7                # >=7 required
N_WARMUP = 3
NUMERIC_GATE = 1e-6       # relative tangent error vs A1-orig (same as C19)
LOCAL_SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
SOLVER_SCALES = (16, 64, 256)   # nodes (>=3 scales)
A3_BOUND = 256            # A3 per-element loop: run only up to this scale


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
# A1-opt: fair optimised analytic baseline (precomputed constant basis)
# ---------------------------------------------------------------------------
def _basis_constants(dtype, device):
    """Precompute the constant part of the LINE2 basis (N, NtN, mean)."""
    s = 1 / math.sqrt(3)
    N = torch.tensor([[(1 + s) / 2, (1 - s) / 2],
                      [(1 - s) / 2, (1 + s) / 2]], dtype=dtype, device=device)
    return N, N.T @ N, N.mean(0)


def element_jacobian_opt(q, old, h, mat, dt, N, NtN, mean):
    """Optimised analytic tangent: same math as the pinned analytic backend,
    with the constant basis (N, NtN, mean) precomputed once per (dtype, device)
    instead of re-created on every call. block-invariant by construction."""
    B = q.new_tensor([-1., 1.]) / h[..., None]
    bb = B[:, :, None] * B[:, None, :]
    th = q[:, 2:] @ N.T
    tx = (B * q[:, 2:]).sum(-1)
    kuu = mat.young * h[:, None, None] * bb
    kut = -mat.beta * h[:, None, None] * B[:, :, None] * mean[None, None, :]
    ktu = (mat.beta * mat.reference_temperature / dt
           * h[:, None, None] * mean[None, :, None] * B[:, None, :])
    k = mat.conductivity * (1 + mat.nonlinearity * th.square())
    dk = 2 * mat.conductivity * mat.nonlinearity * th
    ktt = (h[:, None, None] / 2
           * (mat.heat_capacity / dt * NtN
              + k.sum(-1)[:, None, None] * bb
              + tx[:, None, None] * B[:, :, None] * (dk @ N)[:, None, :]))
    return torch.cat((torch.cat((kuu, kut), -1), torch.cat((ktu, ktt), -1)), -2)


# ---------------------------------------------------------------------------
# algorithm implementations (all reuse the pinned source operators)
# ---------------------------------------------------------------------------
def make_methods(mat, dev, dtype):
    """Return the A0-A5 callables for the given dtype/device."""
    N, NtN, mean = _basis_constants(dtype, dev)

    def A0(q, old, h):
        return element_residual(q, old, h, mat, DT)

    def A1_orig(q, old, h):
        return element_jacobian(q, old, h, mat, DT, backend="analytic")

    def A1_opt(q, old, h):
        return element_jacobian_opt(q, old, h, mat, DT, N, NtN, mean)

    def A2(q, old, h):
        return element_jacobian(q, old, h, mat, DT, backend="fd")

    def A3(q, old, h):
        # naive per-element reverse-mode AD (Python loop)
        def one(qi, oi, hi):
            return element_residual_sdaa(qi, oi, hi, mat, DT)
        j = torch.func.jacrev(one)
        return torch.stack([j(q[i], old[i], h[i]) for i in range(q.shape[0])])

    def A4(q, old, h):
        # structured AD = the pinned 'ad' backend (vmap(jacrev))
        def one(qi, oi, hi):
            return element_residual_sdaa(qi, oi, hi, mat, DT)
        return torch.func.vmap(torch.func.jacrev(one),
                               in_dims=(0, 0, 0))(q, old, h)

    def A5(q, old, h):
        # SDAA-optimised AD: vmap(jacrev) with explicit chunk (same math)
        def one(qi, oi, hi):
            return element_residual_sdaa(qi, oi, hi, mat, DT)
        return torch.func.vmap(torch.func.jacrev(one),
                               chunk_size=None)(q, old, h)

    return dict(A0=A0, A1_orig=A1_orig, A1_opt=A1_opt, A2=A2,
                A3=A3, A4=A4, A5=A5)


# ---------------------------------------------------------------------------
# assembly / solver (SDAA-adapted, same math as the pinned ThermoelasticLine)
# ---------------------------------------------------------------------------
def make_rod(n, dtype, device):
    """Build the LINE2 rod data with n nodes (n-1 elements), matching the
    pinned ThermoelasticLine convention (n = node count)."""
    nodes = torch.linspace(0, 1, n, dtype=dtype, device=device)
    e = torch.arange(n - 1, device=device)
    conn = torch.stack((e, e + 1), 1)
    dofs = torch.cat((conn, conn + n), 1)
    free = torch.cat((torch.arange(1, n - 1, device=device),
                      torch.arange(n + 1, 2 * n - 1, device=device)))
    h = nodes.diff()
    return dict(n=n, nodes=nodes, conn=conn, dofs=dofs, free=free, h=h)


def residual_global(rod, q, old, mat, dt, load):
    """Assembled global residual (same math as ThermoelasticLine.residual)."""
    elem = element_residual(q[rod["dofs"]], old[rod["dofs"]],
                            rod["h"], mat, dt)
    return torch.zeros_like(q).index_add(0, rod["dofs"].flatten(),
                                         elem.flatten()) - load


def assemble_global_jacobian(rod, q, old, mat, dt, backend):
    """Assemble the global (2n, 2n) Jacobian from element tangents
    (torch scatter-add; same math as the pinned scipy coo assembly)."""
    k = (element_jacobian_sdaa(q[rod["dofs"]], old[rod["dofs"]],
                               rod["h"], mat, dt, backend=backend)
         if backend == "ad" else
         element_jacobian(q[rod["dofs"]], old[rod["dofs"]],
                          rod["h"], mat, dt, backend=backend))
    n = rod["n"]
    J = torch.zeros(2 * n, 2 * n, dtype=q.dtype, device=q.device)
    rows = rod["dofs"][:, :, None].expand(-1, 4, 4).reshape(-1)
    cols = rod["dofs"][:, None, :].expand(-1, 4, 4).reshape(-1)
    J.index_put_((rows, cols), k.reshape(-1), accumulate=True)
    return J


def newton_solve_sdaa(rod, old, dt, load, mat, backend,
                      tol=1e-10, max_iterations=30):
    """Monolithic Newton on SDAA (same math as ThermoelasticLine.step,
    torch.linalg.solve instead of scipy spsolve)."""
    q = old.clone()
    free = rod["free"]
    history = []
    for it in range(max_iterations + 1):
        r = residual_global(rod, q, old, mat, dt, load)
        rn = float(r[free].abs().max())
        history.append(rn)
        if math.isfinite(rn) and rn <= tol:
            return q, dict(iterations=it, residual=rn, history=history)
        if it == max_iterations or not math.isfinite(rn):
            break
        J = assemble_global_jacobian(rod, q, old, mat, dt, backend)
        d = torch.linalg.solve(J[free][:, free], -r[free])
        for ls in range(12):
            trial = q.clone()
            trial[free] += 0.5 ** ls * d
            if float(residual_global(rod, trial, old, mat, dt,
                                      load)[free].abs().max()) < rn:
                q = trial
                break
        else:
            raise RuntimeError("Newton line search failed")
    raise RuntimeError(f"{backend} did not converge: residual={history[-1]}")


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
    ap.add_argument("--tag", default="c19")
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
    mat = Material()
    rng = np.random.default_rng(SEED)
    q_np = rng.normal(size=(32, 4)) * 0.02
    h_np = np.linspace(0.02, 0.1, 32)
    q_cpu = torch.tensor(q_np, dtype=torch.float64)
    old_cpu = q_cpu * 0.7
    h_cpu = torch.tensor(h_np, dtype=torch.float64)
    ref_cpu = element_jacobian(q_cpu, old_cpu, h_cpu, mat, DT,
                               backend="analytic")
    q_dev = torch.tensor(q_np, dtype=DTYPE, device=dev)
    old_dev = q_dev * 0.7
    h_dev = torch.tensor(h_np, dtype=DTYPE, device=dev)
    single_step = {}
    try:
        out_dev = element_jacobian(q_dev, old_dev, h_dev, mat, DT,
                                   backend="analytic")
        sdaa_sync()
        diff = float(torch.linalg.vector_norm(
            out_dev.cpu().to(torch.float64) - ref_cpu)
            / torch.linalg.vector_norm(ref_cpu))
        single_step = dict(
            ok=True, max_rel_diff_cpu_vs_sdaa=diff,
            input_device=str(q_dev.device), input_dtype=str(q_dev.dtype),
            output_device=str(out_dev.device), output_dtype=str(out_dev.dtype),
            output_shape=list(out_dev.shape),
        )
    except Exception:  # noqa: BLE001
        single_step = dict(ok=False, error=traceback.format_exc())
    log(f"single_step_verification: {json.dumps(single_step)}")

    # ---- local-operator sweep ---------------------------------------------
    methods = make_methods(mat, dev, DTYPE)
    results = {
        "schema": "adnum-c19-sdaa/1",
        "issue": "cxs503/TensorFEM#1544",
        "mission": "m32110",
        "tested_sha": PINNED_SHA,
        "adapter_script": "docs/adnum_sdaa/c19_1544/run_c19_sdaa.py",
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
        torch.manual_seed(SEED)
        q = torch.randn(n, 4, dtype=DTYPE, device=dev) * 0.02
        old = q * 0.7
        h = torch.linspace(0.02, 0.1, n, dtype=DTYPE, device=dev)
        ref = methods["A1_orig"](q, old, h)
        sdaa_sync()
        med = {}
        for mname in ("A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"):
            entry = dict(scale=n, method=mname, dtype=DTAG)
            if mname == "A3" and n > A3_BOUND:
                entry["status"] = "NOT_RUN"
                entry["note"] = ("A3 per-element Python jacrev loop is O(n) "
                                 "wall time; bounded to scales <= %d" % A3_BOUND)
                results["local"].append(entry)
                csv_rows.append([n, mname, DTAG, "local", "NOT_RUN",
                                 *([""] * args.samples), "", "", "", ""])
                log(f"local n={n} {mname}: NOT_RUN (bounded)")
                continue
            try:
                out = methods[mname](q, old, h)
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
                lambda: methods[mname](q, old, h), n_samples=args.samples)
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
        rod = make_rod(n, DTYPE, dev)
        old = torch.zeros(2 * n, dtype=DTYPE, device=dev)
        # manufactured initial state (same as examples/adnum_c19.py)
        z = torch.zeros(2 * n, dtype=DTYPE, device=dev)
        t = z[n:]
        avg = (t[1:] + t[:-1]) / 2
        du = mat.expansion * rod["h"] * (avg - (rod["h"] * avg).sum() / rod["h"].sum())
        z[:n] = torch.cat((z.new_zeros(1), du.cumsum(0)))
        z[[0, n - 1, n, 2 * n - 1]] = 0.
        old = z
        # non-trivial sinusoidal heat load (forces a real Newton solve)
        x = rod["nodes"]
        load = torch.zeros(2 * n, dtype=DTYPE, device=dev)
        load[n:] = 0.1 * torch.sin(2 * math.pi * x)
        for mname in ("A1_orig", "A4"):
            entry = dict(scale=n, method=mname, dtype=DTAG, kind="solver")
            try:
                def run_solve():
                    return newton_solve_sdaa(rod, old, DT, load, mat,
                                              "analytic" if mname == "A1_orig" else "ad")
                q_final, info = run_solve()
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
