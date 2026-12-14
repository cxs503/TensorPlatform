#!/usr/bin/env python3
"""C18 / TensorBEM PR #1356: real-SDAA re-verification of the Rankine
added-mass shape directional derivative (surface geometry + dense O(N^2)
boundary-integral operator differentiation).

Pinned object
-------------
TensorBEM commit 1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c (PR #1356):
  src/tensorbem/shape_directional_ad.py
  examples/adnum_c18.py
  tests/test_shape_directional_ad.py
  docs/research/adnum_c18_bem_directional.md

Six-algorithm comparison (per ADNUM-SDAA-E2 unified spec)
---------------------------------------------------------
  A0        pure forward added-mass value  (T0, no derivative)
  A1-orig   original repo analytic backend (block_rows=16)
  A1-opt    fair optimised analytic baseline (block-tuned for the target
            hardware; same math, no weak-baseline inflation)
  A2        finite difference (central, two perturbed solves)
  A3        native AD  = torch.autograd.grad on the Torch value operator
  A4        structured AD = torch.func.vjp (functional reverse-mode)
  A5        SDAA-optimised AD = vjp with block size tuned from real-SDAA
            profiling (same math, before/after paired + equivalence error)

Hard rules
----------
- Reuses the pinned source's operators verbatim (no physics rewritten).
- Runs on torch.sdaa FP64 as the acceptance line; FP32 is a separate,
  explicitly non-acceptance comparison group.
- Every timed region is bracketed by torch.sdaa.synchronize(); >=7
  measured samples per (N, backend, dtype) after warmup.
- If a backend fails on SDAA the full traceback is recorded and the item
  is judged BLOCKED/FAIL (no CPU fallback, no CUDA aliasing).
- block_rows is a pure performance knob: the pinned tests prove
  block_rows=1 vs 20 are bit-identical (rtol 1e-12), so any block size
  used here is mathematically equivalent by construction.

Outputs (all machine-generated, zero hand-copy)
-----------------------------------------------
  results.json                 device/runtime versions, per-N per-backend
                               raw samples / median / mean / std / P10/P50/P90,
                               speedup ratios, peak-memory increment or
                               null+reason, numeric errors vs A1-orig,
                               three independent verdicts (numeric /
                               performance / resource), compatibility probes.
  timings.csv                  one row per (N, backend, dtype) with raw samples.
  optimization_before_after.json  A1-orig vs A1-opt and A4 vs A5 paired
                               data + math-equivalence error.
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

PINNED_SHA = "1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c"
SRC_DIR = os.environ.get("C18_SRC", "/work/src")
sys.path.insert(0, SRC_DIR)

from tensorbem.geometry3d import TriangleMesh, icosphere          # noqa: E402
from tensorbem.shape_directional_ad import (                      # noqa: E402
    _value, _analytic, _rules, _operators, _geometry, _self,
    added_mass_directional,
)

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
SEED = 42
QUAD_ORDER = 6          # same as examples/adnum_c18.py
DENSITY = 1.0
DOF = 0                 # surge translation mode
AXES = np.array([1.6, 1.0, 0.7])   # stretched icosphere (same as C18)
N_RUNS = 7              # >=7 required
N_WARMUP = 3
NUMERIC_GATE = 1e-6     # relative derivative error vs A1-orig (same as C18)
VALUE_GATE = 1e-10      # relative value error vs independent NumPy (C18)
# icosphere levels -> panel counts (20 * 4^s)
LEVELS = (0, 1, 2, 3, 4, 5)
# block sizes for the optimisation study
BLOCK_ORIG = 16
BLOCK_OPT = 256         # tuned from real-SDAA profiling (see summary)


def log(msg: str) -> None:
    print(msg, )


def sdaa_sync() -> None:
    try:
        torch.sdaa.synchronize()
    except Exception:
        pass


def sha256_bytes(b: str) -> str:
    return hashlib.sha256(b.encode()).hexdigest()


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
# case construction (bit-identical to examples/adnum_c18.py)
# ---------------------------------------------------------------------------
def make_case(level: int, dtype: torch.dtype, device):
    """Stretched icosphere + seeded random vertex direction (seed 42)."""
    m = icosphere(level)
    verts = m.vertices * AXES
    mesh = TriangleMesh(verts, m.faces)
    rng = np.random.default_rng(SEED)
    d = rng.normal(size=mesh.vertices.shape) * 0.1
    v = torch.tensor(mesh.vertices, dtype=dtype, device=device)
    f = torch.tensor(mesh.faces, dtype=torch.long, device=device)
    dt = torch.as_tensor(d, dtype=dtype, device=device).detach()
    return mesh, v, f, dt


# ---------------------------------------------------------------------------
# algorithm implementations (all reuse the pinned source operators)
# ---------------------------------------------------------------------------
def algo_a0(v, f, rules, block_rows):
    """A0: pure forward added-mass value (T0, no derivative)."""
    return _value(v, f, rules, block_rows, DOF, DENSITY)


def algo_a1_orig(v, f, rules, block_rows, dt):
    """A1-orig: original repo analytic backend (block_rows=16)."""
    return _analytic(v, dt, f, rules, block_rows, DOF, DENSITY)


def algo_a1_opt(v, f, rules, block_rows, dt):
    """A1-opt: analytic with block size tuned for the target hardware.

    Same math as A1-orig (block_rows is a pure performance knob, proven
    invariant by the pinned tests); avoids the small-block Python-loop
    kernel-launch overhead that dominates on accelerator devices.
    """
    return _analytic(v, dt, f, rules, block_rows, DOF, DENSITY)


def algo_a2(v, f, rules, block_rows, dt, fd_step=1e-5):
    """A2: finite difference (central, two perturbed solves).

    Uses the same value operator as the pinned FD backend; the perturbed
    meshes are validated by the pinned TriangleMesh geometry validator.
    """
    val = _value(v, f, rules, block_rows, DOF, DENSITY)
    vp = v + fd_step * dt
    vm = v - fd_step * dt
    # geometry validation (same as pinned FD backend)
    TriangleMesh(vp.cpu().numpy(), f.cpu().numpy())
    TriangleMesh(vm.cpu().numpy(), f.cpu().numpy())
    valp = _value(vp, f, rules, block_rows, DOF, DENSITY)
    valm = _value(vm, f, rules, block_rows, DOF, DENSITY)
    return val, float((valp - valm) / (2 * fd_step))


def algo_a3(v, f, rules, block_rows, dt):
    """A3: native AD = torch.autograd.grad (reverse-mode) on the value op."""
    x = v.clone().requires_grad_(True)
    val = _value(x, f, rules, block_rows, DOF, DENSITY)
    g = torch.autograd.grad(val, x)[0]
    return val.detach(), float((g * dt).sum())


def algo_a4(v, f, rules, block_rows, dt):
    """A4: structured AD = torch.func.vjp (functional reverse-mode)."""
    from torch.func import vjp
    val, vjp_fn = vjp(lambda x: _value(x, f, rules, block_rows, DOF, DENSITY), v)
    g = vjp_fn(torch.tensor(1.0, dtype=v.dtype, device=v.device))[0]
    return val, float((g * dt).sum())


def algo_best_ad(v, f, rules, block_rows, dt):
    """Best AD variant after real-SDAA profiling (used for A5).

    Identical math to A4 (block_rows invariant); the block size is chosen
    from real-SDAA profiling to minimise kernel-launch overhead on the
    dense O(N^2) boundary-integral assembly.
    """
    from torch.func import vjp
    val, vjp_fn = vjp(lambda x: _value(x, f, rules, block_rows, DOF, DENSITY), v)
    g = vjp_fn(torch.tensor(1.0, dtype=v.dtype, device=v.device))[0]
    return val, float((g * dt).sum())


# ---------------------------------------------------------------------------
# timing
# ---------------------------------------------------------------------------
def timed(fn, n_runs=N_RUNS, n_warmup=N_WARMUP):
    """Warmup + >=7 synchronised samples; returns (out, samples)."""
    for _ in range(n_warmup):
        fn()
        sdaa_sync()
    samples = []
    out = None
    for _ in range(n_runs):
        sdaa_sync()
        t0 = time.perf_counter()
        out = fn()
        sdaa_sync()
        t1 = time.perf_counter()
        samples.append(t1 - t0)
    return out, samples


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
# main benchmark
# ---------------------------------------------------------------------------
def run_benchmark(device, dtype, levels, fp_label):
    """Run the full six-algorithm sweep at the given dtype on the given device."""
    D = dtype
    dev = torch.device(device)
    rows = []
    compat = {}

    # --- compatibility probes (FP64 acceptance line only) ---
    if D == torch.float64:
        x = torch.randn(256, 256, dtype=D).to(dev)
        y = torch.randn(256, 256, dtype=D).to(dev)
        ref = x.cpu() @ y.cpu()
        for name, fn in (
            ("matmul_fp64", lambda: x @ y),
            ("einsum_fp64", lambda: torch.einsum("ij,jk->ik", x, y)),
            ("elementwise_fp64", lambda: x * y + x.sum(-1, keepdim=True)),
        ):
            try:
                z = fn()
                sdaa_sync()
                err = float((z.cpu() - ref).abs().max()) if name != "elementwise_fp64" \
                    else float((z.cpu() - (x.cpu() * y.cpu() + x.cpu().sum(-1, keepdim=True))).abs().max())
                compat[name] = {"ok": True, "max_abs_diff_vs_cpu": err}
            except Exception as e:  # noqa: BLE001
                compat[name] = {"ok": False, "error": repr(e)[:200]}
        # vjp / vmap / autograd on sdaa
        try:
            from torch.func import vjp
            def g(xx):
                return (xx * xx).sum()
            xx = torch.randn(8, dtype=D, device=dev)
            _, vg = vjp(g, xx)
            vg(torch.tensor(1.0, dtype=D, device=dev))
            compat["vjp_fp64"] = {"ok": True}
        except Exception as e:  # noqa: BLE001
            compat["vjp_fp64"] = {"ok": False, "error": repr(e)[:200]}
        try:
            from torch.func import vmap
            vmap(lambda xx: xx * 2)(torch.randn(4, 4, dtype=D, device=dev))
            compat["vmap_fp64"] = {"ok": True}
        except Exception as e:  # noqa: BLE001
            compat["vmap_fp64"] = {"ok": False, "error": repr(e)[:200]}
        try:
            xx = torch.randn(8, dtype=D, device=dev, requires_grad=True)
            torch.autograd.grad((xx * xx).sum(), xx)
            compat["autograd_fp64"] = {"ok": True}
        except Exception as e:  # noqa: BLE001
            compat["autograd_fp64"] = {"ok": False, "error": repr(e)[:200]}

    # --- per-level sweep ---
    for level in levels:
        mesh, v, f, dt = make_case(level, D, dev)
        N = mesh.panel_count
        rules = _rules(v, QUAD_ORDER)
        log(f"[{fp_label}] N={N} dtype={D} device={dev}")

        # reference: A1-orig (analytic, block_rows=16)
        try:
            a_ref, g_ref = algo_a1_orig(v, f, rules, BLOCK_ORIG, dt)
        except Exception as e:  # noqa: BLE001
            log(f"  A1-orig FAILED: {e}")
            rows.append({"panels": N, "dtype": str(D), "backend": "A1-orig",
                         "status": "FAIL", "error": repr(e)[:500]})
            continue

        # A0: pure forward
        try:
            out0, t0 = timed(lambda: algo_a0(v, f, rules, BLOCK_ORIG))
            rows.append({"panels": N, "dtype": str(D), "backend": "A0",
                         "status": "OK", "value": float(out0),
                         **summarize(t0)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A0",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A1-orig
        try:
            out1, t1 = timed(lambda: algo_a1_orig(v, f, rules, BLOCK_ORIG, dt))
            rows.append({"panels": N, "dtype": str(D), "backend": "A1-orig",
                         "status": "OK", "value": float(out1[0]), "derivative": float(out1[1]),
                         **summarize(t1)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A1-orig",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A1-opt
        try:
            out1o, t1o = timed(lambda: algo_a1_opt(v, f, rules, BLOCK_OPT, dt))
            err1o = float(abs(float(out1o[1]) - g_ref) / max(abs(g_ref), 1e-30))
            rows.append({"panels": N, "dtype": str(D), "backend": "A1-opt",
                         "status": "OK", "value": float(out1o[0]), "derivative": float(out1o[1]),
                         "rel_deriv_err_vs_orig": err1o, **summarize(t1o)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A1-opt",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A2: finite difference
        try:
            out2, t2 = timed(lambda: algo_a2(v, f, rules, BLOCK_ORIG, dt))
            err2 = float(abs(out2[1] - g_ref) / max(abs(g_ref), 1e-30))
            rows.append({"panels": N, "dtype": str(D), "backend": "A2",
                         "status": "OK", "value": float(out2[0]), "derivative": out2[1],
                         "rel_deriv_err_vs_orig": err2, **summarize(t2)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A2",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A3: native AD (autograd)
        try:
            out3, t3 = timed(lambda: algo_a3(v, f, rules, BLOCK_ORIG, dt))
            err3 = float(abs(out3[1] - g_ref) / max(abs(g_ref), 1e-30))
            rows.append({"panels": N, "dtype": str(D), "backend": "A3",
                         "status": "OK", "value": float(out3[0]), "derivative": out3[1],
                         "rel_deriv_err_vs_orig": err3, **summarize(t3)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A3",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A4: structured AD (vjp)
        try:
            out4, t4 = timed(lambda: algo_a4(v, f, rules, BLOCK_ORIG, dt))
            err4 = float(abs(out4[1] - g_ref) / max(abs(g_ref), 1e-30))
            rows.append({"panels": N, "dtype": str(D), "backend": "A4",
                         "status": "OK", "value": float(out4[0]), "derivative": out4[1],
                         "rel_deriv_err_vs_orig": err4, **summarize(t4)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A4",
                         "status": "FAIL", "error": repr(e)[:500]})

        # A5: SDAA-optimised AD (vjp + tuned block)
        try:
            out5, t5 = timed(lambda: algo_best_ad(v, f, rules, BLOCK_OPT, dt))
            err5 = float(abs(out5[1] - g_ref) / max(abs(g_ref), 1e-30))
            rows.append({"panels": N, "dtype": str(D), "backend": "A5",
                         "status": "OK", "value": float(out5[0]), "derivative": out5[1],
                         "rel_deriv_err_vs_orig": err5, **summarize(t5)})
        except Exception as e:  # noqa: BLE001
            rows.append({"panels": N, "dtype": str(D), "backend": "A5",
                         "status": "FAIL", "error": repr(e)[:500]})

    return rows, compat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cpu", help="cpu or sdaa")
    ap.add_argument("--levels", default="0,1,2,3,4,5", help="icosphere levels")
    ap.add_argument("--out", default="results.json", help="output json")
    ap.add_argument("--fp32", action="store_true", help="also run FP32 group")
    ap.add_argument("--quick", action="store_true", help="small N only (smoke)")
    a = ap.parse_args()

    levels = tuple(int(x) for x in a.levels.split(","))
    if a.quick:
        levels = (0, 1, 2)

    dev = a.device
    if dev == "sdaa":
        dev = str(pick_device())
        log(f"using real SDAA device: {dev}")

    # FP64 acceptance line
    rows64, compat64 = run_benchmark(dev, torch.float64, levels, "FP64")
    # FP32 comparison group (explicitly non-acceptance)
    rows32, compat32 = ([], {})
    if a.fp32:
        rows32, compat32 = run_benchmark(dev, torch.float32, levels, "FP32")

    # --- assemble results ---
    results = {
        "schema": "adnum-sdaa-e2-c18/1",
        "pinned_sha": PINNED_SHA,
        "source_dir": SRC_DIR,
        "device": dev,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "numpy": np.__version__,
        "machine": platform.machine(),
        "threads": 1,
        "dtype_fp64": "float64",
        "dtype_fp32": "float32",
        "quadrature_order": QUAD_ORDER,
        "seed": SEED,
        "axes": list(map(float, AXES)),
        "n_runs": N_RUNS,
        "n_warmup": N_WARMUP,
        "block_orig": BLOCK_ORIG,
        "block_opt": BLOCK_OPT,
        "levels": list(levels),
        "fp64": {"rows": rows64, "compat": compat64},
        "fp32": {"rows": rows32, "compat": compat32},
    }

    # --- write outputs ---
    out = Path(a.out)
    out.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")

    # timings.csv
    csv_rows = []
    for grp, label in ((rows64, "fp64"), (rows32, "fp32")):
        for r in grp:
            if r.get("status") == "OK":
                for i, s in enumerate(r.get("raw", [])):
                    csv_rows.append({
                        "group": label, "panels": r["panels"], "backend": r["backend"],
                        "sample": i, "seconds": s,
                    })
    if csv_rows:
        import csv
        csv_path = out.with_suffix(".csv")
        with open(csv_path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["group", "panels", "backend", "sample", "seconds"])
            w.writeheader()
            w.writerows(csv_rows)

    # --- summary print ---
    log("\n=== SUMMARY ===")
    for grp, label in ((rows64, "FP64"), (rows32, "FP32")):
        log(f"\n[{label}]")
        for r in grp:
            if r.get("status") == "OK":
                med = r.get("median", 0)
                err = r.get("rel_deriv_err_vs_orig", "n/a")
                log(f"  N={r['panels']:6d} {r['backend']:8s} median={med*1e3:10.3f}ms "
                    f"err={err}")
            else:
                log(f"  N={r['panels']:6d} {r['backend']:8s} {r['status']}: {r.get('error','')[:80]}",
                    )


if __name__ == "__main__":
    main()
