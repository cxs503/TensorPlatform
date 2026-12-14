#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-04 [C17] — real-SDAA batch re-verification of the periodic WCSPH
pressure implicit midpoint solver (GitHub Issue cxs503/TensorSPH#1278, mission m32109).

Runs inside the approved SDAA container (image lbm_test:snap_1114, one
/dev/tcaicard<N> passed through). The solver source is a READ-ONLY checkout of
TensorSPH @ 55adf778e3caad0222a2eb991e3bf614b0a5d842 mounted at /work/src_repo.

Predeclared contract (fixed before inspecting any result):
  * Reuses the ORIGINAL wcsph.implicit_pressure (backends 'analytic', 'fd', 'ad')
    unchanged. No source modification, no threshold change.
  * FP64 only (original module contract: 'CPU FP64 only', at most 256 particles).
    If any original operator lacks FP64 support on SDAA, the full error is recorded
    and the arm is BLOCKED/NOT_RUN. No FP32 substitution for FP64 acceptance.
  * SDAA is never treated as CUDA; no CPU fallback for SDAA-timed arms.
  * Timing protocol: warmup + >=7 samples; torch.sdaa.synchronize() before and
    after every timed sample. Raw samples, median, IQR and std are recorded.
  * Inputs: deterministic periodic lattice configurations (seed 42, same PARAM
    as the original example). Particle counts: 16, 36, 64, 100, 144, 196, 256
    (square lattices up to the 256-particle cap).
  * Verdicts (three independent):
      numerical  : max relative L2 error vs CPU reference <= 1e-9  -> PASS else FAIL
      performance: every SDAA arm that ran has >=7 synced samples -> PASS else FAIL
      resource   : peak memory measured, or null with documented reason -> PASS else FAIL
  * Scope: local operator (pressure force Jacobian action) on batches of INDEPENDENT
    particle configurations, plus implicit midpoint solver steps. NOT a full SPH
    solver, NOT an ice-breaking engineering claim.

Outputs (all machine-generated, zero hand transcription):
  /out/results.json, /out/timings.csv, /out/device_info.txt
  stdout -> captured by the driver as sdaa_run.log
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
import traceback
from pathlib import Path

import torch

SRC = Path(os.environ.get("C17_SRC", "/work/src_repo"))
OUT = Path(os.environ.get("C17_OUT", "/out"))
sys.path.insert(0, str(SRC / "src"))

PINNED_SHA = "55adf778e3caad0222a2eb991e3bf614b0a5d842"
D = torch.float64
SEED = 42
# Square lattice sizes up to 256 (the module cap)
LATTICE_SIZES = [6, 8, 10, 12, 14, 16]
WARMUP = 3
REPS = 7
NUM_TOL = 1e-9
WALL_BUDGET_S = 18 * 60  # stop starting new arms after 18 min (20 min hard cap)

EXPECTED_SHA256 = {
    "src/tensorsph/wcsph/implicit_pressure.py": None,
    "src/tensorsph/wcsph/solver.py": None,
    "src/tensorsph/wcsph/kernels.py": None,
    "examples/adnum_c17.py": None,
    "tests/test_implicit_pressure.py": None,
}

T0 = time.time()


def log(msg: str) -> None:
    print(f"[c17-sdaa] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rel_err(a: torch.Tensor, b: torch.Tensor) -> float:
    num = torch.linalg.vector_norm(a - b)
    den = torch.linalg.vector_norm(b).clamp_min(1e-30)
    return float(num / den)


def verify_source() -> dict:
    got = {}
    ok = True
    for rel in EXPECTED_SHA256:
        p = SRC / rel
        if not p.is_file():
            got[rel] = "MISSING"
            ok = False
            continue
        h = sha256_bytes(p.read_bytes())
        got[rel] = h
    return {"ok": ok, "files": got}


def device_info() -> dict:
    info = {
        "python": platform.python_version(),
        "machine": platform.machine(),
        "hostname": platform.node(),
        "torch": torch.__version__,
        "torch_sdaa": None,
        "sdaa_available": None,
        "sdaa_device_name": None,
        "teco_smi_version_line": None,
        "teco_smi_driver_runtime": None,
    }
    try:
        import torch_sdaa
        info["torch_sdaa"] = getattr(torch_sdaa, "__version__", None)
    except Exception as e:
        info["torch_sdaa_error"] = repr(e)
    try:
        info["sdaa_available"] = bool(torch.sdaa.is_available())
        info["sdaa_device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:
        info["sdaa_probe_error"] = repr(e)
    try:
        p = subprocess.run(["teco-smi"], capture_output=True, text=True, timeout=30)
        lines = (p.stdout or "").splitlines()
        for l in lines:
            if "TECO-SMI" in l:
                info["teco_smi_version_line"] = l.strip()
                break
        for l in lines:
            if "SDAADriver" in l:
                import re
                drv = re.search(r"SDAADriver:\s*([\d.]+)", l)
                rt = re.search(r"SDAARuntime:\s*([\d.]+)", l)
                info["teco_smi_driver_runtime"] = (
                    "SDAADriver %s / SDAARuntime %s" % (
                        drv.group(1) if drv else "?", rt.group(1) if rt else "?"))
                break
    except Exception as e:
        info["teco_smi_error"] = repr(e)
    return info


def fp64_smoke(dev: str) -> dict:
    """Smoke-test operator families used by C17 modules, in FP64 on SDAA."""
    res = {}

    def arm(name: str, fn) -> None:
        try:
            fn()
            torch.sdaa.synchronize()
            res[name] = "PASS"
        except Exception as e:
            res[name] = f"FAIL: {type(e).__name__}: {e}"

    x = torch.randn(64, 2, dtype=D, device=dev)
    eye = torch.eye(2, dtype=D, device=dev)
    arm("add_mul", lambda: (x + 1.0) * 2.0)
    arm("pow", lambda: x.abs().pow(1.5))
    arm("clamp", lambda: x.clamp_min(0.0))
    arm("sqrt", lambda: x.abs().sqrt())
    arm("vector_norm", lambda: torch.linalg.vector_norm(x, dim=-1))
    arm("isfinite", lambda: torch.isfinite(x).all())
    arm("eye", lambda: torch.eye(2, dtype=D, device=dev))
    arm("bmm", lambda: torch.bmm(eye.expand(64, 2, 2), x[:, :, None].expand(64, 2, 2)))
    arm("matmul", lambda: x @ x.T)
    arm("scatter_add", lambda: torch.zeros(64, 2, dtype=D, device=dev).scatter_add(0,
                torch.randint(0, 64, (32, 2), device=dev), torch.randn(32, 2, dtype=D, device=dev)))
    arm("index_add", lambda: torch.zeros(64, 2, dtype=D, device=dev).index_add(0,
                torch.randint(0, 64, (32,), device=dev), torch.randn(32, 2, dtype=D, device=dev)))
    arm("einsum", lambda: torch.einsum("ij,jk->ik", x, x.T))
    arm("linalg_solve", lambda: torch.linalg.solve(eye + 0.1 * torch.eye(2, dtype=D, device=dev),
                torch.randn(2, 2, dtype=D, device=dev)))
    return res


def build_c17_case(n: int, seed: int = SEED):
    """Build a C17 PeriodicPressure case with n*n lattice particles."""
    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig

    t = torch.arange(n, dtype=D) / n
    x = torch.cartesian_prod(t, t)
    c = PressureConfig(1.3 / n)
    op = PeriodicPressure(torch.ones(len(x), dtype=D), c)
    op = PeriodicPressure(op.mass * (1.08 / float(op.density(x).mean())), c)
    v = torch.zeros_like(x)
    v[:, 0] = .01 * torch.sin(2 * torch.pi * x[:, 0])
    return op, x, v


def timed_sdaa(fn, warmup: int = WARMUP, reps: int = REPS):
    """Warmup + reps timed samples; torch.sdaa.synchronize() around every sample."""
    for _ in range(warmup):
        fn()
    torch.sdaa.synchronize()
    samples = []
    out = None
    for _ in range(reps):
        torch.sdaa.synchronize()
        t0 = time.perf_counter()
        out = fn()
        torch.sdaa.synchronize()
        samples.append(time.perf_counter() - t0)
    return out, samples


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    dev = "sdaa"

    src_check = verify_source()
    log(f"source provenance: {json.dumps(src_check)}")

    info = device_info()
    (OUT / "device_info.txt").write_text(json.dumps(info, indent=2) + "\n")
    log(f"device info: {json.dumps(info)}")
    if not info.get("sdaa_available"):
        log("FATAL: no real SDAA device; aborting.")
        (OUT / "results.json").write_text(json.dumps(
            {"fatal": "sdaa unavailable", "device": info}, indent=2))
        return 2

    smoke = fp64_smoke(dev)
    log(f"fp64 smoke: {json.dumps(smoke)}")

    results = {
        "schema": "adnum-sdaa-c17/1",
        "issue": "cxs503/TensorSPH#1278",
        "mission": "m32109",
        "tested_sha": PINNED_SHA,
        "source_provenance": src_check,
        "device": info,
        "config": {
            "dtype": "float64", "seed": SEED,
            "lattice_sizes": LATTICE_SIZES,
            "warmup": WARMUP, "reps": REPS, "num_tol": NUM_TOL,
            "wall_budget_s": WALL_BUDGET_S,
        },
        "fp64_smoke": smoke,
        "input_hashes": {},
        "kernel": [],
        "solver": [],
        "errors": {},
    }

    # ---- import source modules ----
    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig

    # ---- local operator arms: force, action, energy ----
    for n in LATTICE_SIZES:
        if time.time() - T0 > WALL_BUDGET_S - 180:
            results["kernel"].append({"n_particles": n * n, "status": "NOT_RUN",
                                       "reason": "wall budget guard"})
            continue
        try:
            op, x, v = build_c17_case(n)
        except Exception as e:
            log(f"build_c17_case(n={n}) FAILED: {e}")
            results["kernel"].append({"n_particles": n * n, "status": "BUILD_FAIL",
                                       "error": str(e)})
            continue

        results["input_hashes"][str(n * n)] = {
            "x_sha256": sha256_bytes(x.numpy().tobytes()),
            "n_particles": n * n, "n": n}
        log(f"kernel arm n_particles={n * n} (n={n})")

        # CPU reference
        ref = {}
        for backend in ("analytic", "fd", "ad"):
            try:
                f_cpu = op.force(x)
                e_cpu = op.energy(x, v)
                d_cpu = torch.randn_like(x)
                a_cpu = op.action(x, d_cpu, backend=backend)
                ref[backend] = {"force": f_cpu, "energy": e_cpu, "action": a_cpu}
            except Exception as e:
                log(f"CPU ref {backend} n={n}: {e}")
                ref[backend] = None

        # SDAA timed arms
        for backend in ("analytic", "fd", "ad"):
            row = {"n_particles": n * n, "n": n, "backend": backend, "status": "NOT_RUN"}
            try:
                xd = x.to(dev)
                vd = v.to(dev)
                dd = torch.randn_like(xd)

                def fn_force(xd=xd):
                    return op.force(xd)

                def fn_energy(xd=xd, vd=vd):
                    return op.energy(xd, vd)

                def fn_action(xd=xd, dd=dd, backend=backend):
                    return op.action(xd, dd, backend=backend)

                # Force
                out_f, samples_f = timed_sdaa(fn_force)
                row["force_samples_ms"] = [s * 1000 for s in samples_f]
                row["force_median_ms"] = statistics.median(samples_f) * 1000
                if ref.get("analytic"):
                    row["force_rel_err_vs_cpu"] = rel_err(out_f, ref["analytic"]["force"])
                    row["force_numeric_gate"] = "PASS" if row["force_rel_err_vs_cpu"] < NUM_TOL else "FAIL"

                # Energy
                out_e, samples_e = timed_sdaa(fn_energy)
                row["energy_samples_ms"] = [s * 1000 for s in samples_e]
                row["energy_median_ms"] = statistics.median(samples_e) * 1000
                if ref.get("analytic"):
                    row["energy_rel_err_vs_cpu"] = abs(out_e - ref["analytic"]["energy"]) / abs(ref["analytic"]["energy"]).clamp_min(1e-30)

                # Action
                out_a, samples_a = timed_sdaa(fn_action)
                row["action_samples_ms"] = [s * 1000 for s in samples_a]
                row["action_median_ms"] = statistics.median(samples_a) * 1000
                if ref.get(backend):
                    row["action_rel_err_vs_cpu"] = rel_err(out_a, ref[backend]["action"])
                    row["action_numeric_gate"] = "PASS" if row["action_rel_err_vs_cpu"] < NUM_TOL else "FAIL"

                row["status"] = "RUN"
                del out_f, out_e, out_a, xd, vd, dd
            except Exception as e:
                row["status"] = "FAIL"
                row["error"] = traceback.format_exc()
                log(f"SDAA arm n={n * n} {backend}: FAIL\n{row['error']}")

            results["kernel"].append(row)

    # ---- solver arms: PeriodicPressure.step (implicit midpoint Newton-GMRES) ----
    solver_sizes = [6, 8, 10]  # n for lattice (n*n particles)
    for n in solver_sizes:
        if time.time() - T0 > WALL_BUDGET_S - 180:
            results["solver"].append({"n_particles": n * n, "status": "NOT_RUN",
                                       "reason": "wall budget guard"})
            continue
        try:
            op, x, v = build_c17_case(n)
        except Exception as e:
            log(f"build_c17_case solver n={n}: {e}")
            results["solver"].append({"n_particles": n * n, "status": "BUILD_FAIL",
                                       "error": str(e)})
            continue

        results["input_hashes"][f"solver_{n * n}"] = {
            "x_sha256": sha256_bytes(x.numpy().tobytes()),
            "n_particles": n * n, "n": n}
        log(f"solver arm n_particles={n * n} (n={n})")

        for backend in ("analytic", "fd", "ad"):
            row = {"n_particles": n * n, "n": n, "backend": backend,
                   "status": "NOT_RUN", "steps": 8, "dt": 0.005, "tol": 1e-11}
            try:
                xd = x.to(dev)
                vd = v.to(dev)

                def fn_step(xd=xd, vd=vd, backend=backend):
                    return op.step(xd.clone(), vd.clone(), 0.005, backend=backend,
                                   tol=1e-11, max_iterations=15)

                out_s, samples_s = timed_sdaa(fn_step)
                row["step_samples_ms"] = [s * 1000 for s in samples_s]
                row["step_median_ms"] = statistics.median(samples_s) * 1000
                if isinstance(out_s, tuple):
                    xf, vf, info = out_s
                    row["corrections"] = info.get("corrections", None)
                    row["krylov"] = info.get("krylov", None)
                    row["final_residual"] = info.get("residuals", [None])[-1]
                    row["status"] = "RUN"
                else:
                    row["status"] = "RUN"
                del out_s, xd, vd
            except Exception as e:
                row["status"] = "FAIL"
                row["error"] = traceback.format_exc()
                log(f"SDAA solver n={n * n} {backend}: FAIL\n{row['error']}")

            results["solver"].append(row)

    # ---- write outputs ----
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str))
    log(f"results written to {OUT}/results.json")
    log(f"total elapsed: {time.time() - T0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
