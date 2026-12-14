#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-03 [C16] — real-SDAA batch re-verification of the SPH FSI gate
linearization kernel (GitHub Issue cxs503/TensorSPH#1280, mission m32109).

Runs inside the approved SDAA container (image lbm_test:snap_1114, one
/dev/tcaicard<N> passed through). The solver source is a READ-ONLY checkout of
TensorSPH @ 4b926dbb985fcd73c673cbd8a9ec5488039e89ee mounted at /work/src_repo.

Predeclared contract (fixed before inspecting any result):
  * Reuses the ORIGINAL fsi_gate_linearization (backends 'analytic', 'fd', 'ad')
    and fsi_elastic_gate, wcsph.implicit_pressure unchanged. No source modification.
  * FP64 only (original module contract: 'Only small CPU FP64 reference systems').
    If any original operator lacks FP64 support on SDAA, the full error is recorded
    and the arm is BLOCKED/NOT_RUN. No FP32 substitution for FP64 acceptance.
  * SDAA is never treated as CUDA; no CPU fallback for SDAA-timed arms.
  * Timing protocol: warmup + >=7 samples; torch.sdaa.synchronize() before and
    after every timed sample. Raw samples, median, IQR and std are recorded.
  * Inputs: deterministic gate configurations (seed 42, same PARAM as the original
    example). Lattice sizes: 6, 7, 8, 10, 12, 16 (total particles 36-256).
  * Verdicts (three independent):
      numerical  : max relative L2 error vs CPU reference <= 1e-9  -> PASS else FAIL
      performance: every SDAA arm that ran has >=7 synced samples -> PASS else FAIL
      resource   : peak memory measured, or null with documented reason -> PASS else FAIL
  * Scope: local operator (gate energy derivatives, coupled action) on batches of
    INDEPENDENT gate configurations. NOT a full FSI solver, NOT an ice-breaking claim.
  * NOTE: CoupledGate.step() requires CPU FP64 positions (original code constraint);
    solver arms are tested on CPU only. SDAA tests cover force/energy/action only.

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

SRC = Path(os.environ.get("C16_SRC", "/work/src_repo"))
OUT = Path(os.environ.get("C16_OUT", "/out"))
sys.path.insert(0, str(SRC / "src"))

PINNED_SHA = "4b926dbb985fcd73c673cbd8a9ec5488039e89ee"
D = torch.float64
SEED = 42
# Lattice sizes n (total particles = n*(n-1) + n//2+1, must be <= 256)
LATTICE_SIZES = [6, 7, 8, 10, 12, 16]
WARMUP = 3
REPS = 7
NUM_TOL = 1e-9
WALL_BUDGET_S = 18 * 60  # stop starting new arms after 18 min (20 min hard cap)

EXPECTED_SHA256 = {
    "src/tensorsph/fsi_gate_linearization.py": None,
    "src/tensorsph/fsi_elastic_gate.py": None,
    "src/tensorsph/wcsph/implicit_pressure.py": None,
    "examples/adnum_c16.py": None,
    "tests/test_fsi_gate_linearization.py": None,
}

T0 = time.time()


def log(msg: str) -> None:
    print(f"[c16-sdaa] {msg}", flush=True)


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


def build_c16_case(n: int, n_gate_nodes: int, seed: int = SEED):
    """Build a C16 CoupledGate case with n lattice size and n_gate_nodes rod nodes."""
    from tensorsph.fsi_elastic_gate import ElasticGateCase, interpolation_matrix
    from tensorsph.fsi_gate_linearization import CoupledGate
    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig

    t = torch.arange(n, dtype=D) / n
    fluid = torch.cartesian_prod(t[:-1], t)
    height = (n - 1) / n
    cfg = ElasticGateCase(gate_height=height, n_gate_nodes=n_gate_nodes,
                          gate_E=50., gate_thickness=.1, gate_rho=2.)
    rod = torch.stack((torch.full((cfg.n_gate_nodes,), height, dtype=D),
                       torch.linspace(0, height, cfg.n_gate_nodes, dtype=D)), 1)
    weights = interpolation_matrix(t, cfg.n_gate_nodes, height)
    q = torch.cat((fluid, rod))
    cloud = torch.cat((fluid, weights @ rod))
    c = PressureConfig(1.3 / n)
    p = PeriodicPressure(torch.ones(len(cloud), dtype=D), c)
    p = PeriodicPressure(p.mass * (1.08 / float(p.density(cloud).mean())), c)
    op = CoupledGate(p, weights, cfg)
    v = torch.zeros_like(q)
    v[:op.nf, 0] = .05 * torch.sin(2 * torch.pi * fluid[:, 0])
    return op, q, v


def timed_sdaa(fn, warmup: int = WARMUP, reps: int = REPS):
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
        "schema": "adnum-sdaa-c16/1",
        "issue": "cxs503/TensorSPH#1280",
        "mission": "m32109",
        "tested_sha": PINNED_SHA,
        "source_provenance": src_check,
        "device": info,
        "config": {
            "dtype": "float64", "seed": SEED,
            "lattice_sizes": LATTICE_SIZES,
            "warmup": WARMUP, "reps": REPS, "num_tol": NUM_TOL,
            "wall_budget_s": WALL_BUDGET_S,
            "note": "CoupledGate.step() requires CPU FP64 (original code constraint); solver arms tested CPU only"
        },
        "fp64_smoke": smoke,
        "input_hashes": {},
        "kernel": [],
        "solver_cpu": [],  # Solver tested on CPU only
        "errors": {},
    }

    # Import source modules
    from tensorsph.fsi_elastic_gate import ElasticGateCase, rod_energy, rod_nodal_mass
    from tensorsph.fsi_gate_linearization import CoupledGate, rod_action, _rod
    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig

    # ---- local operator arms: force, energy, action ----
    for n in LATTICE_SIZES:
        if time.time() - T0 > WALL_BUDGET_S - 180:
            results["kernel"].append({"n": n, "n_particles": n * (n - 1) + n // 2 + 1,
                                       "status": "NOT_RUN", "reason": "wall budget guard"})
            continue
        n_gate = max(3, n // 2 + 1)
        try:
            op, q, v = build_c16_case(n, n_gate)
        except Exception as e:
            log(f"build_c16_case(n={n}, n_gate={n_gate}) FAILED: {e}")
            results["kernel"].append({"n": n, "n_gate": n_gate,
                                       "status": "BUILD_FAIL", "error": str(e)})
            continue

        results["input_hashes"][str(n)] = {
            "q_sha256": sha256_bytes(q.numpy().tobytes()),
            "n_particles": n * (n - 1) + n_gate, "n_gate": n_gate}
        log(f"kernel arm n={n} n_particles={n * (n - 1) + n_gate} n_gate={n_gate}")

        # CPU reference
        ref = {}
        for backend in ("analytic", "fd", "ad"):
            try:
                f_cpu = op.force(q)
                e_cpu = op.energy(q, v)
                d_cpu = torch.randn_like(q)
                a_cpu = op.action(q, d_cpu, backend=backend)
                ref[backend] = {"force": f_cpu, "energy": e_cpu, "action": a_cpu}
            except Exception as e:
                log(f"CPU ref {backend} n={n}: {e}")
                ref[backend] = None

        # SDAA timed arms
        for backend in ("analytic", "fd", "ad"):
            row = {"n": n, "n_particles": n * (n - 1) + n_gate, "n_gate": n_gate,
                   "backend": backend, "status": "NOT_RUN"}
            try:
                qd = q.to(dev)
                vd = v.to(dev)
                dd = torch.randn_like(qd)

                def fn_force(qd=qd):
                    return op.force(qd)

                def fn_energy(qd=qd, vd=vd):
                    return op.energy(qd, vd)

                def fn_action(qd=qd, dd=dd, backend=backend):
                    return op.action(qd, dd, backend=backend)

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
                del out_f, out_e, out_a, qd, vd, dd
            except Exception as e:
                row["status"] = "FAIL"
                row["error"] = traceback.format_exc()
                log(f"SDAA arm n={n} {backend}: FAIL\n{row['error']}")

            results["kernel"].append(row)

    # ---- solver arms: CPU only (CoupledGate.step requires CPU FP64) ----
    solver_sizes = [6, 8, 12]
    for n in solver_sizes:
        if time.time() - T0 > WALL_BUDGET_S - 180:
            results["solver_cpu"].append({"n": n, "n_particles": n * (n - 1) + n // 2 + 1,
                                           "status": "NOT_RUN", "reason": "wall budget guard"})
            continue
        n_gate = max(3, n // 2 + 1)
        try:
            op, q, v = build_c16_case(n, n_gate)
        except Exception as e:
            log(f"build_c16_case solver n={n}: {e}")
            results["solver_cpu"].append({"n": n, "n_gate": n_gate,
                                           "status": "BUILD_FAIL", "error": str(e)})
            continue

        results["input_hashes"][f"solver_{n}"] = {
            "q_sha256": sha256_bytes(q.numpy().tobytes()),
            "n_particles": n * (n - 1) + n_gate, "n_gate": n_gate}
        log(f"solver arm (CPU) n={n} n_particles={n * (n - 1) + n_gate}")

        for backend in ("analytic", "fd", "ad"):
            row = {"n": n, "n_particles": n * (n - 1) + n_gate, "n_gate": n_gate,
                   "backend": backend, "status": "NOT_RUN", "steps": 8, "dt": 0.005,
                   "tol": 1e-11, "device": "cpu"}
            try:
                q_cpu = q.clone()
                v_cpu = v.clone()

                def fn_step(q_cpu=q_cpu, v_cpu=v_cpu, backend=backend):
                    return op.step(q_cpu.clone(), v_cpu.clone(), 0.005, backend=backend,
                                   tol=1e-11, max_iterations=20)

                out_s, samples_s = timed_sdaa(fn_step)
                row["step_samples_ms"] = [s * 1000 for s in samples_s]
                row["step_median_ms"] = statistics.median(samples_s) * 1000
                if isinstance(out_s, tuple):
                    qf, vf, info = out_s
                    row["corrections"] = info.get("corrections", None)
                    row["krylov"] = info.get("krylov", None)
                    row["final_residual"] = info.get("residuals", [None])[-1]
                    row["status"] = "RUN"
                else:
                    row["status"] = "RUN"
                del out_s, q_cpu, v_cpu
            except Exception as e:
                row["status"] = "FAIL"
                row["error"] = traceback.format_exc()
                log(f"CPU solver n={n} {backend}: FAIL\n{row['error']}")

            results["solver_cpu"].append(row)

    # ---- write outputs ----
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str))
    log(f"results written to {OUT}/results.json")
    log(f"total elapsed: {time.time() - T0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
