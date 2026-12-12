#!/usr/bin/env python3
"""C12 / GitHub issue 1409: real SDAA re-verification of the pinned TensorLBM
BGK/MRT collision Jacobian backends (analytic / finite_difference / ad).

Hard design rules
-----------------
- Reuses the pinned source's collision operators verbatim
  (src/tensorlbm/stability/collision_linearization.py plus the production
  D2Q9 macroscopic/equilibrium primitives). No physics is rewritten here.
- Runs on torch.sdaa FP64 only. No CPU fallback, no CUDA aliasing, no
  interpreter/simulator. If a backend or operator fails on SDAA the full
  traceback is recorded and the item is judged BLOCKED/FAIL.
- Every timed region is bracketed by torch.sdaa.synchronize(); 3 warmups and
  7 measured samples per (kind, cells, backend) (>= 5 required).
- Input construction for cells 32/256/4096 is bit-identical to
  examples/adnum_c12.py (same seed 42, same draw order, same equilibrium
  call). Extension cells (32768+) use a fresh documented rng.

Outputs (all machine-generated, zero hand-copy)
-----------------------------------------------
- results.json    device/runtime versions, config + input hashes, per-cell
                  per-backend raw samples / median / IQR / std, speedup
                  ratios AD/analytic and FD/AD, peak-memory increment or
                  null+reason, numeric errors, three independent verdicts
                  (numeric / performance / resource) plus compatibility
                  probes (matmul, einsum, vmap/jacrev on sdaa FP64).
- timings.csv     one row per (kind, cells, backend) with raw samples.
- device_info.txt versions, device name, tensor device/dtype evidence,
                  single-step SDAA execution verification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
MODES = ("analytic", "finite_difference", "ad")
TAU = 0.8
SEED = 42
NUMERIC_GATE = 1e-8  # identical to examples/adnum_c12.py
ORIG_CELLS = (32, 256, 4096)


def log(msg: str) -> None:
    print(msg, flush=True)


def sdaa_sync() -> None:
    torch.sdaa.synchronize()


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
        except Exception as e:  # noqa: BLE001 - record and try next spec
            last = repr(e)
    raise SystemExit(f"BLOCKED: no usable sdaa device (last probe: {last})")


def probe_basic_fp64(dev):
    """FP64 matmul / einsum / elementwise on real sdaa, checked vs CPU."""
    out = {}
    x = torch.randn(256, 256, dtype=torch.float64).to(dev)
    y = torch.randn(256, 256, dtype=torch.float64).to(dev)
    ref = x.cpu() @ y.cpu()
    for name, fn in (
        ("matmul_fp64", lambda: x @ y),
        ("einsum_fp64", lambda: torch.einsum("ij,jk->ik", x, y)),
        ("elementwise_fp64", lambda: x * y + x.sum(-1, keepdim=True)),
    ):
        try:
            z = fn()
            sdaa_sync()
            out[name] = dict(ok=True,
                             max_abs_diff_vs_cpu=float((z.cpu() - ref).abs().max())
                             if name != "elementwise_fp64"
                             else float((z.cpu() - (x.cpu() * y.cpu() + x.cpu().sum(-1, keepdim=True))).abs().max()),
                             device=str(z.device), dtype=str(z.dtype))
        except Exception:  # noqa: BLE001
            out[name] = dict(ok=False, error=traceback.format_exc())
    return out


def probe_vmap_jacrev(dev, op, dtype):
    """torch.func.vmap/jacrev on sdaa with the real collision map (no rewrite)."""
    try:
        f = (torch.rand(8, 9, dtype=dtype) + 0.1).to(dev)
        fop = op.to(dtype=dtype)

        def one(q):
            return __collision_map(q, fop)

        jac = torch.func.vmap(torch.func.jacrev(one))(f)
        sdaa_sync()
        ref = __collision_jacobian_batch(f, fop, backend="analytic")
        err = float(torch.linalg.vector_norm(jac - ref) / torch.linalg.vector_norm(ref))
        return dict(ok=True, dtype=str(dtype),
                    max_rel_diff_vs_analytic=err,
                    device=str(jac.device), dtype_out=str(jac.dtype))
    except Exception:  # noqa: BLE001
        return dict(ok=False, dtype=str(dtype), error=traceback.format_exc())


def timed(fn, n_warm: int = 3, n_samples: int = 7):
    """Warmup + synchronized timing on sdaa; returns raw samples + peak info."""
    for _ in range(n_warm):
        fn()
    sdaa_sync()
    peak0 = None
    mem_api = None
    try:
        torch.sdaa.reset_peak_memory_stats()
        peak0 = float(torch.sdaa.memory_allocated())
        mem_api = "torch.sdaa.reset_peak_memory_stats/memory_allocated/max_memory_allocated"
    except Exception as e:  # noqa: BLE001
        log(f"note: sdaa memory stats API unavailable: {e!r}")
    times = []
    for _ in range(n_samples):
        sdaa_sync()
        t0 = time.perf_counter()
        out = fn()
        sdaa_sync()
        times.append(time.perf_counter() - t0)
        del out
    peak, peak_reason = None, None
    if peak0 is not None:
        try:
            peak = float(torch.sdaa.max_memory_allocated() - peak0)
        except Exception as e:  # noqa: BLE001
            peak_reason = f"max_memory_allocated failed: {e!r}"
    else:
        peak_reason = "torch.sdaa peak-memory API not available in this runtime"
    return times, peak, peak_reason, mem_api


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.environ.get("C12_SRC", "/work/src_repo"))
    ap.add_argument("--out", default="/out/sdaa")
    ap.add_argument("--extra-cells", default="32768",
                    help="extension cells beyond the original 32/256/4096 sweep")
    ap.add_argument("--samples", type=int, default=7)
    ap.add_argument("--budget-sec", type=int, default=1140,
                    help="skip extension cells if elapsed exceeds budget-300s")
    args = ap.parse_args()
    t_start = time.time()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(Path(args.src) / "src"))
    import tensorlbm  # noqa: E402
    from tensorlbm.stability import von_neumann as vn  # noqa: E402
    from tensorlbm.stability.collision_linearization import (  # noqa: E402
        collision_jacobian_batch as _cjb,
        collision_map as _cmap,
    )
    global __collision_map, __collision_jacobian_batch
    __collision_map, __collision_jacobian_batch = _cmap, _cjb

    torch.set_num_threads(1)
    dev = pick_device()
    log(f"device picked: {dev} (type={dev.type})")

    # ---- device / runtime evidence -------------------------------------
    try:
        import torch_sdaa  # noqa: F401
        torch_sdaa_version = getattr(torch_sdaa, "__version__", None)
    except Exception as e:  # noqa: BLE001
        torch_sdaa_version = f"import failed: {e!r}"
    devinfo = {
        "torch": torch.__version__,
        "torch_sdaa": torch_sdaa_version,
        "sdaa_available": bool(torch.sdaa.is_available()),
        "device_name": torch.sdaa.get_device_name(0),
        "device": str(dev),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "tensorlbm_file": tensorlbm.__file__,
        "tested_sha": PINNED_SHA,
        "threads": 1,
        "dtype": "float64",
    }
    log(f"device_info: {json.dumps(devinfo, indent=2)}")

    # ---- single-step SDAA execution verification ------------------------
    # Same input on CPU and sdaa; analytic Jacobian must agree.
    rng0 = np.random.default_rng(SEED)
    f_np = vn.equilibrium(np.ones(32), rng0.uniform(-.09, .09, 32),
                          rng0.uniform(-.09, .09, 32)).T.copy()
    op_np = vn.Collision("bgk", TAU).operator_matrix()
    op_cpu = torch.tensor(op_np, dtype=torch.float64)
    f_cpu = torch.tensor(f_np, dtype=torch.float64)
    ref_cpu = _cjb(f_cpu, op_cpu, backend="analytic")
    op_dev = torch.tensor(op_np, dtype=torch.float64, device=dev)
    f_dev = torch.tensor(f_np, dtype=torch.float64, device=dev)
    single_step = {}
    try:
        out_dev = _cjb(f_dev, op_dev, backend="analytic")
        sdaa_sync()
        diff = float(torch.linalg.vector_norm(out_dev.cpu() - ref_cpu)
                     / torch.linalg.vector_norm(ref_cpu))
        single_step = dict(
            ok=True, max_rel_diff_cpu_vs_sdaa=diff,
            input_device=str(f_dev.device), input_dtype=str(f_dev.dtype),
            output_device=str(out_dev.device), output_dtype=str(out_dev.dtype),
            output_shape=list(out_dev.shape),
        )
    except Exception:  # noqa: BLE001
        single_step = dict(ok=False, error=traceback.format_exc())
    log(f"single_step_verification: {json.dumps(single_step)}")

    # ---- compatibility probes (FP64 acceptance; FP32 clearly labeled) ---
    compat = {
        "basic_fp64": probe_basic_fp64(dev),
        "vmap_jacrev_fp64": probe_vmap_jacrev(dev, op_dev, torch.float64),
        "vmap_jacrev_fp32_labeled_non_acceptance": probe_vmap_jacrev(dev, op_dev, torch.float32),
    }
    log(f"compatibility probes: {json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'error'} for k, v in compat.items()}, indent=2)}")
    for k, v in compat.items():
        if isinstance(v, dict) and v.get("ok") is False:
            log(f"probe {k} FAILED:\n{v.get('error')}")
        elif isinstance(v, dict):
            for kk, vv in v.items():
                if isinstance(vv, dict) and vv.get("ok") is False:
                    log(f"probe {k}.{kk} FAILED:\n{vv.get('error')}")

    # ---- main sweep ------------------------------------------------------
    results = {
        "schema": "adnum-c12-sdaa/1",
        "issue": "cxs503/TensorPlatform#1409",
        "mission": "m31691",
        "tested_sha": PINNED_SHA,
        "adapter_script": "docs/adnum_sdaa/c12_1409/run_c12_sdaa.py",
        "device_info": devinfo,
        "single_step_verification": single_step,
        "compatibility": compat,
        "numeric_gate": NUMERIC_GATE,
        "timing_protocol": dict(warmups=3, samples=args.samples,
                                sync="torch.sdaa.synchronize() before/after each sample"),
        "kernels": [],
        "speedups": [],
        "verdicts": {},
    }
    csv_rows = []

    def run_config(kind: str, n: int, f_np: np.ndarray, op_dev: torch.Tensor,
                   input_hash: str, phase: str) -> None:
        f = torch.tensor(f_np, dtype=torch.float64, device=dev)
        ref = _cjb(f, op_dev)  # analytic reference on sdaa
        sdaa_sync()
        med = {}
        for mode in MODES:
            entry = dict(kind=kind, cells=n, mode=mode, phase=phase,
                         input_sha256=input_hash)
            try:
                out = _cjb(f, op_dev, backend=mode)
                sdaa_sync()
                err = float(torch.linalg.vector_norm(out - ref)
                            / torch.linalg.vector_norm(ref))
                entry["max_rel_err_vs_analytic"] = err
                entry["numeric_gate"] = "PASS" if err < NUMERIC_GATE else "FAIL"
                del out
            except Exception:  # noqa: BLE001
                entry["status"] = "FAIL"
                entry["error"] = traceback.format_exc()
                results["kernels"].append(entry)
                log(f"{kind} n={n} {mode}: FAIL\n{entry['error']}")
                continue
            times, peak, peak_reason, mem_api = timed(
                lambda: _cjb(f, op_dev, backend=mode), n_samples=args.samples)
            q1, _q2, q3 = statistics.quantiles(times, n=4)
            med[mode] = statistics.median(times)
            entry.update(dict(
                status="PASS" if err < NUMERIC_GATE else "FAIL",
                samples_sec=times,
                median_sec=statistics.median(times),
                iqr_sec=q3 - q1,
                std_sec=statistics.stdev(times),
                peak_mem_increment_bytes=peak,
                peak_mem_reason=peak_reason,
                peak_mem_api=mem_api,
            ))
            results["kernels"].append(entry)
            csv_rows.append([kind, n, mode, phase,
                             *["%.9f" % t for t in times],
                             f"{statistics.median(times):.9f}",
                             f"{q3 - q1:.9f}", f"{statistics.stdev(times):.9f}",
                             peak if peak is not None else "",
                             err, input_hash])
            log(f"{kind} n={n} {mode}: median={1000*statistics.median(times):.4f} ms "
                f"err={err:.3e} peak={peak}")
        # speedup ratios for this (kind, n)
        su = dict(kind=kind, cells=n, phase=phase)
        if "analytic" in med and "ad" in med:
            su["ad_over_analytic"] = med["ad"] / med["analytic"]
        else:
            su["ad_over_analytic"] = None
        if "finite_difference" in med and "ad" in med:
            su["fd_over_ad"] = med["finite_difference"] / med["ad"]
        else:
            su["fd_over_ad"] = None
        results["speedups"].append(su)

    # Phase 1: original sweep, rng sequence bit-identical to examples/adnum_c12.py
    rng = np.random.default_rng(SEED)
    for kind in ("bgk", "mrt"):
        op_np = vn.Collision(kind, TAU).operator_matrix()
        op_dev = torch.tensor(op_np, dtype=torch.float64, device=dev)
        results.setdefault("operator_sha256", {})[kind] = sha256_bytes(
            np.ascontiguousarray(op_np).tobytes())
        for n in ORIG_CELLS:
            f_np = vn.equilibrium(np.ones(n), rng.uniform(-.09, .09, n),
                                  rng.uniform(-.09, .09, n)).T.copy()
            run_config(kind, n, f_np, op_dev,
                       sha256_bytes(np.ascontiguousarray(f_np).tobytes()), "original")

    # Phase 2: extension cells (fresh documented rng), budget-guarded
    extra = [int(c) for c in args.extra_cells.split(",") if c.strip()]
    if extra:
        elapsed = time.time() - t_start
        if elapsed > args.budget_sec - 300:
            results["extension_cells"] = dict(
                requested=extra, run=False,
                reason=f"budget guard: elapsed {elapsed:.0f}s > {args.budget_sec - 300}s")
            log(f"extension cells {extra} SKIPPED (budget guard)")
        else:
            rng2 = np.random.default_rng(SEED + 1)
            for kind in ("bgk", "mrt"):
                op_np = vn.Collision(kind, TAU).operator_matrix()
                op_dev = torch.tensor(op_np, dtype=torch.float64, device=dev)
                for n in extra:
                    f_np = vn.equilibrium(np.ones(n), rng2.uniform(-.09, .09, n),
                                          rng2.uniform(-.09, .09, n)).T.copy()
                    run_config(kind, n, f_np, op_dev,
                               sha256_bytes(np.ascontiguousarray(f_np).tobytes()),
                               "extension")

    # ---- three independent verdicts --------------------------------------
    kern = results["kernels"]
    num_ok = [k for k in kern if k.get("numeric_gate") == "PASS"]
    num_fail = [k for k in kern if k.get("numeric_gate") == "FAIL"]
    num_blocked = [k for k in kern if k.get("status") == "FAIL"]
    results["verdicts"]["numeric"] = dict(
        rule="max_rel_err_vs_analytic < 1e-8 for every backend (original gate)",
        passed=len(num_ok), fail=len(num_fail), blocked=len(num_blocked),
        verdict="PASS" if (num_fail == [] and num_blocked == [])
        else ("FAIL" if num_fail else "BLOCKED"),
        detail=[(k["kind"], k["cells"], k["mode"]) for k in num_fail + num_blocked])
    perf_bad = [k for k in kern if k.get("status") == "FAIL"
                or k.get("median_sec") is None]
    su = results["speedups"]
    results["verdicts"]["performance"] = dict(
        rule="synchronized warmup+>=5 samples per config; ratios AD/analytic, FD/AD finite",
        timed_configs=len([k for k in kern if k.get("median_sec") is not None]),
        failed_configs=len(perf_bad),
        speedups=su,
        verdict="PASS" if not perf_bad else "FAIL",
        note="ratios are full-Jacobian ratios, not the scalar forward+reverse 3x target")
    mem_ok = [k for k in kern if k.get("peak_mem_increment_bytes") is not None]
    results["verdicts"]["resource"] = dict(
        rule="peak-memory increment measured via torch.sdaa API or null+reason",
        measured=len(mem_ok),
        null_with_reason=len([k for k in kern
                              if k.get("peak_mem_increment_bytes") is None
                              and k.get("peak_mem_reason")]),
        verdict="PASS" if mem_ok else "NOT_MEASURED",
        api=next((k.get("peak_mem_api") for k in kern if k.get("peak_mem_api")), None),
        reason=next((k.get("peak_mem_reason") for k in kern
                     if k.get("peak_mem_reason")), None))
    results["elapsed_sec"] = time.time() - t_start

    # ---- write artifacts ---------------------------------------------------
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    import csv
    with (out_dir / "timings.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "cells", "mode", "phase",
                    *["sample_%d" % (i + 1) for i in range(args.samples)],
                    "median_sec", "iqr_sec", "std_sec",
                    "peak_mem_increment_bytes", "max_rel_err_vs_analytic",
                    "input_sha256"])
        w.writerows(csv_rows)
    (out_dir / "device_info.txt").write_text(
        "C12/1409 SDAA device evidence (machine-generated)\n"
        + json.dumps(devinfo, indent=2) + "\n\n"
        + "single_step_verification:\n" + json.dumps(single_step, indent=2) + "\n\n"
        + "compatibility probes (FP64 = acceptance; FP32 = labeled non-acceptance):\n"
        + json.dumps(compat, indent=2) + "\n")
    log(f"DONE elapsed={results['elapsed_sec']:.1f}s")
    log(json.dumps(results["verdicts"], indent=2))


if __name__ == "__main__":
    main()
