#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-02 [C14] — real-SDAA batch re-verification of the DEM Hertz pair
force/tangent kernel (GitHub Issue cxs503/TensorPlatform#1410, mission m31692).

Runs inside the approved SDAA container (image lbm_test:snap_1114, one
/dev/tcaicard<N> passed through). The solver source is a READ-ONLY checkout of
TensorDEM @ 44e2de5f51312dcf2cd6d0a75feb784079924305 mounted at /work/src_repo.

Predeclared contract (fixed before inspecting any result):
  * Reuses the ORIGINAL hertz_pair_response (backends 'analytic' and 'ad') and
    hertz_midpoint_step unchanged. No source modification, no threshold change.
  * FP64 only (original module contract). If any original operator lacks FP64
    support on SDAA, the full error is recorded and the arm is BLOCKED/NOT_RUN.
    No FP32 substitution for FP64 acceptance.
  * SDAA is never treated as CUDA; no CPU fallback for SDAA-timed arms.
  * Timing protocol: warmup + >=5 samples; torch.sdaa.synchronize() before and
    after every timed sample. Raw samples, median, IQR and std are recorded.
  * Inputs: deterministic mixed contact / just-touch / separated pairs (seed 23,
    same PARAM as the original example).
  * Verdicts (three independent):
      numerical  : max relative L2 error vs CPU reference <= 1e-9  -> PASS else FAIL
      performance: every SDAA arm that ran has >=5 synced samples -> PASS else FAIL
      resource   : peak memory measured, or null with documented reason -> PASS else FAIL
  * Scope: single-pair kernel evaluated on batches of INDEPENDENT pairs, plus a
    batched pair-midpoint experiment. NOT a multi-contact network, NOT an
    ice-breaking engineering claim.

Outputs (all machine-generated, zero hand transcription):
  /out/results.json, /out/timings.csv, /out/device_info.txt
  stdout -> captured by the driver as sdaa_run.log
"""
from __future__ import annotations

import hashlib
import json
import re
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

SRC = Path(os.environ.get("C14_SRC", "/work/src_repo"))
OUT = Path(os.environ.get("C14_OUT", "/out"))
sys.path.insert(0, str(SRC / "src"))

PINNED_SHA = "44e2de5f51312dcf2cd6d0a75feb784079924305"
D = torch.float64
PARAM = (0.1, 1e6, 0.025)      # radius_sum, e_star, r_eff — identical to examples/adnum_c14.py
SEED = 23                       # identical seed to the original example
BATCHES = [32, 256, 4096, 32768]
WARMUP = 2
REPS = 6                        # >= 5 required
NUM_TOL = 1e-9                  # cross-device FP64 relative L2 tolerance
WALL_BUDGET_S = 18 * 60         # stop starting new arms after 18 min (20 min hard cap)
MIDPOINT_BATCHES = [32, 256]
MIDPOINT_STEPS = 5
MIDPOINT_DT = 1e-4
MIDPOINT_MASS = 0.05

# Provenance: sha256 of the four source files at the pinned SHA (verified via
# `git show <PINNED_SHA>:<path> | sha256sum` before this run).
EXPECTED_SHA256 = {
    "examples/adnum_c14.py": "2f97af96b3dc8f4f05267b27397fc17b35b6a37f99f1a18a1d53847e9ef961e2",
    "tests/test_hertz_pair_implicit.py": "db7b398513ef0e953b570a43513352fe520ea965b5991247ea70a8c9b873d50a",
    "src/tensordem/hertz_pair_implicit.py": "5954e01ac59b98cd944c09dd739aed5545b626c98d42b21c1cd3120c3842fedb",
    "src/tensordem/dem3d.py": "5788dc3f5085368c3906712c33bba13a18267beb863f3f4060a7e01ed90a63af",
}

T0 = time.time()


def log(msg: str) -> None:
    print(f"[c14-sdaa] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rel_err(a: torch.Tensor, b: torch.Tensor) -> float:
    """Relative L2 error of a against reference b (denominator clamped)."""
    num = torch.linalg.vector_norm(a - b)
    den = torch.linalg.vector_norm(b).clamp_min(1e-30)
    return float(num / den)


def verify_source() -> dict:
    got = {}
    ok = True
    for rel, want in EXPECTED_SHA256.items():
        p = SRC / rel
        if not p.is_file():
            got[rel] = "MISSING"
            ok = False
            continue
        h = sha256_bytes(p.read_bytes())
        got[rel] = "OK" if h == want else f"MISMATCH {h}"
        ok = ok and h == want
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
    except Exception as e:  # noqa: BLE001
        info["torch_sdaa_error"] = repr(e)
    try:
        info["sdaa_available"] = bool(torch.sdaa.is_available())
        info["sdaa_device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:  # noqa: BLE001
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
                drv = re.search(r"SDAADriver:\s*([\d.]+)", l)
                rt = re.search(r"SDAARuntime:\s*([\d.]+)", l)
                info["teco_smi_driver_runtime"] = (
                    "SDAADriver %s / SDAARuntime %s" % (
                        drv.group(1) if drv else "?", rt.group(1) if rt else "?"))
                break
    except Exception as e:  # noqa: BLE001
        info["teco_smi_error"] = repr(e)
    return info


def fp64_smoke(dev: str) -> dict:
    """Smoke-test every operator family the original module uses, in FP64 on SDAA."""
    res: dict = {}

    def arm(name: str, fn) -> None:
        try:
            fn()
            torch.sdaa.synchronize()
            res[name] = "PASS"
        except Exception as e:  # noqa: BLE001
            res[name] = f"FAIL: {type(e).__name__}: {e}"

    x = torch.randn(64, 3, dtype=D, device=dev)
    eye = torch.eye(3, dtype=D, device=dev)
    arm("add_mul", lambda: (x + 1.0) * 2.0)
    arm("pow_1p5", lambda: x.abs().pow(1.5))
    arm("pow_2p5", lambda: x.abs().pow(2.5))
    arm("clamp_min", lambda: x.clamp_min(0.0))
    arm("sqrt", lambda: x.abs().sqrt())
    arm("vector_norm", lambda: torch.linalg.vector_norm(x, dim=-1))
    arm("isfinite", lambda: torch.isfinite(x).all())
    arm("eye", lambda: torch.eye(3, dtype=D, device=dev))
    arm("bmm", lambda: torch.bmm(eye.expand(64, 3, 3), x[:, :, None].expand(64, 3, 3)))
    A = (eye.expand(64, 3, 3) + 0.1 * torch.eye(3, dtype=D, device=dev)).clone()
    b = torch.randn(64, 3, 1, dtype=D, device=dev)
    arm("linalg_solve_batched", lambda: torch.linalg.solve(A, b))
    arm("matmul_vec", lambda: torch.bmm(x[:, :, None], torch.randn(64, 1, 3, dtype=D, device=dev)))
    return res


def build_inputs(n: int, seed: int = SEED):
    """Deterministic mixed pairs: i%3==0 contact (r in [0.097,0.1)),
    i%3==1 just-touch (r == 0.1), i%3==2 separated (r in (0.1,0.103])."""
    g = torch.Generator().manual_seed(seed)
    direction = torch.randn(n, 3, dtype=D, generator=g)
    direction = direction / torch.linalg.vector_norm(direction, dim=1, keepdim=True)
    r = torch.empty(n, dtype=D)
    idx = torch.arange(n)
    contact = idx % 3 == 0
    touch = idx % 3 == 1
    sep = idx % 3 == 2
    r[contact] = torch.linspace(0.097, 0.0999, int(contact.sum()), dtype=D)
    r[touch] = 0.1
    r[sep] = torch.linspace(0.1001, 0.103, int(sep.sum()), dtype=D)
    q = direction * r[:, None]
    return q, {"contact": int(contact.sum()), "touch": int(touch.sum()), "separated": int(sep.sum())}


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


def peak_mem_probe() -> tuple:
    """(peak_bytes_or_None, source_or_reason). Reset before the timed region by caller."""
    reset = getattr(torch.sdaa, "reset_peak_memory_stats", None)
    peak = getattr(torch.sdaa, "max_memory_allocated", None)
    if not callable(peak):
        return None, "torch.sdaa exposes no max_memory_allocated API in this runtime"
    try:
        if callable(reset):
            reset()
        v = int(peak())
        return v, "torch.sdaa.max_memory_allocated()"
    except Exception as e:  # noqa: BLE001
        return None, f"torch.sdaa.max_memory_allocated() raised {type(e).__name__}: {e}"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    dev = "sdaa"

    src_check = verify_source()
    log(f"source provenance check: {json.dumps(src_check)}")
    if not src_check["ok"]:
        log("FATAL: source checkout does not match pinned SHA file hashes; aborting.")
        (OUT / "results.json").write_text(json.dumps(
            {"fatal": "source provenance mismatch", "source": src_check}, indent=2))
        return 3

    info = device_info()
    (OUT / "device_info.txt").write_text(json.dumps(info, indent=2) + "\n")
    log(f"device info: {json.dumps(info)}")
    if not info.get("sdaa_available"):
        log("FATAL: torch.sdaa.is_available() is False — no real SDAA device; aborting (no fallback).")
        (OUT / "results.json").write_text(json.dumps(
            {"fatal": "sdaa unavailable", "device": info, "source": src_check}, indent=2))
        return 2

    smoke = fp64_smoke(dev)
    log(f"fp64 smoke: {json.dumps(smoke)}")

    results = {
        "schema": "adnum-sdaa-c14/1",
        "issue": "cxs503/TensorPlatform#1410",
        "mission": "m31692",
        "tested_sha": PINNED_SHA,
        "source_provenance": src_check,
        "device": info,
        "config": {
            "param_radius_sum": PARAM[0], "param_e_star": PARAM[1], "param_r_eff": PARAM[2],
            "dtype": "float64", "seed": SEED, "batches": BATCHES,
            "warmup": WARMUP, "reps": REPS, "num_tol": NUM_TOL,
            "wall_budget_s": WALL_BUDGET_S,
            "midpoint": {"batches": MIDPOINT_BATCHES, "steps": MIDPOINT_STEPS,
                          "dt": MIDPOINT_DT, "reduced_mass": MIDPOINT_MASS,
                          "backend": "analytic"},
        },
        "config_sha256": None,
        "fp64_smoke": smoke,
        "input_hashes": {},
        "kernel": [],
        "midpoint": [],
        "errors": {},
    }
    results["config_sha256"] = sha256_bytes(
        json.dumps(results["config"], sort_keys=True).encode())

    # ---------------- kernel arms: U / F / J, analytic vs ad ----------------
    for n in BATCHES:
        if time.time() - T0 > WALL_BUDGET_S - 180:
            results["kernel"].append({"pairs": n, "status": "NOT_RUN",
                                       "reason": "wall budget guard (20 min cap)"})
            continue
        q, mix = build_inputs(n)
        results["input_hashes"][str(n)] = {
            "q_sha256": sha256_bytes(q.numpy().tobytes()), "mix": mix}
        log(f"batch n={n} mix={mix}")

        # CPU reference (same code, same inputs, FP64) — reference only, not timed as SDAA.
        from tensordem.hertz_pair_implicit import hertz_pair_response
        ref = {}
        for backend in ("analytic", "ad"):
            u, f, j = hertz_pair_response(q, *PARAM, backend=backend)
            ref[backend] = (u, f, j)

        for backend in ("analytic", "ad"):
            row = {"pairs": n, "backend": backend, "status": "NOT_RUN"}
            try:
                qd = q.to(dev)

                def fn(qd=qd, backend=backend):
                    return hertz_pair_response(qd, *PARAM, backend=backend)

                # peak-memory window around warmup+reps
                peak_before = peak_mem_probe()
                (u, f, j), samples = timed_sdaa(fn)
                peak_bytes, peak_src = peak_mem_probe()
                u_c, f_c, j_c = u.cpu(), f.cpu(), j.cpu()
                ru, rf, rj = rel_err(u_c, ref[backend][0]), rel_err(f_c, ref[backend][1]), rel_err(j_c, ref[backend][2])
                row.update({
                    "status": "RUN",
                    "samples_s": samples,
                    "median_s": statistics.median(samples),
                    "iqr_s": statistics.quantiles(samples, n=4)[2] - statistics.quantiles(samples, n=4)[0],
                    "std_s": statistics.stdev(samples) if len(samples) > 1 else 0.0,
                    "min_s": min(samples), "max_s": max(samples),
                    "peak_mem_bytes": peak_bytes, "peak_mem_source": peak_src,
                    "rel_err_U_vs_cpu": ru, "rel_err_F_vs_cpu": rf, "rel_err_J_vs_cpu": rj,
                    "max_rel_err_vs_cpu": max(ru, rf, rj),
                })
                log(f"  n={n} {backend}: median={row['median_s']*1e3:.4f} ms "
                    f"max_rel_err={row['max_rel_err_vs_cpu']:.3e} peak_mem={peak_bytes}")
            except Exception as e:  # noqa: BLE001
                row["status"] = "BLOCKED"
                row["error"] = f"{type(e).__name__}: {e}"
                results["errors"][f"kernel_{n}_{backend}"] = traceback.format_exc()
                log(f"  n={n} {backend}: BLOCKED {type(e).__name__}: {e}")
            results["kernel"].append(row)

    # FD Jacobian (6 analytic force evaluations) for FD/AD speedup where ad ran.
    fd_rows = {}
    for n in BATCHES:
        krow = next((r for r in results["kernel"] if r.get("pairs") == n and r.get("backend") == "ad"
                     and r.get("status") == "RUN"), None)
        if krow is None or time.time() - T0 > WALL_BUDGET_S - 120:
            continue
        q, _ = build_inputs(n)
        qd = q.to(dev)
        h = 1e-8

        def fd_jac(qd=qd, h=h):
            from tensordem.hertz_pair_implicit import hertz_pair_response
            acc = torch.zeros(qd.shape[0], 3, 3, dtype=D, device=dev)
            for d in range(3):
                qp = qd.clone(); qp[:, d] += h
                qm = qd.clone(); qm[:, d] -= h
                fp = hertz_pair_response(qp, *PARAM, backend="analytic")[1]
                fm = hertz_pair_response(qm, *PARAM, backend="analytic")[1]
                acc[:, :, d] = (fp - fm) / (2 * h)
            return acc

        try:
            _, fd_samples = timed_sdaa(fd_jac)
            fd_rows[str(n)] = {"median_s": statistics.median(fd_samples),
                               "samples_s": fd_samples,
                               "fd_over_ad": statistics.median(fd_samples) / krow["median_s"]}
            log(f"  n={n} FD/AD speedup={fd_rows[str(n)]['fd_over_ad']:.3f}")
        except Exception as e:  # noqa: BLE001
            results["errors"][f"fd_{n}"] = traceback.format_exc()
            log(f"  n={n} FD arm BLOCKED: {type(e).__name__}: {e}")
    results["fd_jacobian"] = fd_rows

    # ---------------- batched pair midpoint (implicit) ----------------
    # Independent batched pairs, analytic backend. If the full implicit step does
    # not run on SDAA it is labeled cpu_only and NEVER mixed into SDAA timing.
    from tensordem.hertz_pair_implicit import hertz_midpoint_step
    for n in MIDPOINT_BATCHES:
        if time.time() - T0 > WALL_BUDGET_S - 60:
            results["midpoint"].append({"pairs": n, "status": "NOT_RUN",
                                         "reason": "wall budget guard (20 min cap)"})
            continue
        g = torch.Generator().manual_seed(SEED + 1)
        q, _ = build_inputs(n)
        v = torch.randn(n, 3, dtype=D, generator=g) * 0.5
        row = {"pairs": n, "steps": MIDPOINT_STEPS, "dt": MIDPOINT_DT,
               "reduced_mass": MIDPOINT_MASS, "backend": "analytic"}
        # CPU reference trajectory (same inputs)
        qc, vc = q.clone(), v.clone()
        for _ in range(MIDPOINT_STEPS):
            out = hertz_midpoint_step(qc, vc, MIDPOINT_DT, MIDPOINT_MASS, *PARAM, backend="analytic")
            qc, vc = out.separation, out.velocity

        def run_steps(q0, v0, device):
            qq, vv = q0.to(device), v0.to(device)
            for _ in range(MIDPOINT_STEPS):
                o = hertz_midpoint_step(qq, vv, MIDPOINT_DT, MIDPOINT_MASS, *PARAM, backend="analytic")
                qq, vv = o.separation, o.velocity
            return qq, vv

        try:
            (qs, vs), samples = timed_sdaa(lambda: run_steps(q, v, dev))
            row.update({
                "status": "RUN", "device": "sdaa",
                "samples_s": samples, "median_s": statistics.median(samples),
                "iqr_s": statistics.quantiles(samples, n=4)[2] - statistics.quantiles(samples, n=4)[0],
                "std_s": statistics.stdev(samples) if len(samples) > 1 else 0.0,
                "rel_err_q_vs_cpu": rel_err(qs.cpu(), qc),
                "rel_err_v_vs_cpu": rel_err(vs.cpu(), vc),
            })
            log(f"  midpoint n={n} on SDAA: median={row['median_s']*1e3:.3f} ms "
                f"rel_err_q={row['rel_err_q_vs_cpu']:.3e}")
        except Exception as e:  # noqa: BLE001
            row["status"] = "BLOCKED_ON_SDA"
            row["error"] = f"{type(e).__name__}: {e}"
            results["errors"][f"midpoint_{n}"] = traceback.format_exc()
            # CPU-only fallback run, clearly labeled, NOT part of SDAA timing.
            try:
                (qs, vs) = run_steps(q, v, "cpu")
                row["cpu_only"] = {
                    "rel_err_q_vs_cpu": rel_err(qs, qc), "rel_err_v_vs_cpu": rel_err(vs, vc),
                    "note": "implicit midpoint ran on CPU only; excluded from SDAA timing",
                }
                log(f"  midpoint n={n}: BLOCKED on SDAA, cpu_only fallback recorded")
            except Exception as e2:  # noqa: BLE001
                row["cpu_only"] = {"error": f"{type(e2).__name__}: {e2}"}
                results["errors"][f"midpoint_{n}_cpu"] = traceback.format_exc()
        results["midpoint"].append(row)

    # ---------------- verdicts (independent) ----------------
    ran = [r for r in results["kernel"] if r.get("status") == "RUN"]
    blocked = [r for r in results["kernel"] if r.get("status") == "BLOCKED"]
    not_run = [r for r in results["kernel"] if r.get("status") == "NOT_RUN"]
    num_ok = bool(ran) and all(r["max_rel_err_vs_cpu"] <= NUM_TOL for r in ran)
    numerical = "PASS" if num_ok else ("FAIL" if ran else "BLOCKED")
    perf_ok = bool(ran) and all(len(r["samples_s"]) >= 5 for r in ran)
    performance = "PASS" if perf_ok else ("FAIL" if ran else "BLOCKED")
    res_ok = all(r.get("peak_mem_bytes") is not None or r.get("peak_mem_source")
                 for r in ran)
    resource = "PASS" if res_ok else "FAIL"
    speedups = {}
    for n in BATCHES:
        a = next((r for r in results["kernel"] if r.get("pairs") == n and r.get("backend") == "analytic"
                  and r.get("status") == "RUN"), None)
        b = next((r for r in results["kernel"] if r.get("pairs") == n and r.get("backend") == "ad"
                  and r.get("status") == "RUN"), None)
        if a and b:
            speedups[str(n)] = b["median_s"] / a["median_s"]
    results["speedup_ad_over_analytic"] = speedups
    results["verdicts"] = {
        "numerical": numerical,
        "performance": performance,
        "resource": resource,
        "num_tol": NUM_TOL,
        "kernel_ran": len(ran), "kernel_blocked": len(blocked), "kernel_not_run": len(not_run),
        "note": ("single-pair kernel on independent pair batches; not a multi-contact "
                 "network and not an ice-breaking engineering claim"),
    }
    results["wall_s"] = round(time.time() - T0, 1)

    # ---------------- timings.csv (machine-generated) ----------------
    csv = ["pairs,backend,status,median_s,iqr_s,std_s,min_s,max_s,n_samples,"
           "speedup_ad_over_analytic,peak_mem_bytes,peak_mem_source,"
           "rel_err_U_vs_cpu,rel_err_F_vs_cpu,rel_err_J_vs_cpu"]
    for r in results["kernel"]:
        if r.get("status") != "RUN":
            csv.append(f"{r.get('pairs')},{r.get('backend','')},{r.get('status')},,,,,,,,"
                       f"{r.get('reason', r.get('error', ''))}")
            continue
        sp = speedups.get(str(r["pairs"]), "")
        csv.append(
            f"{r['pairs']},{r['backend']},{r['status']},{r['median_s']:.9e},"
            f"{r['iqr_s']:.9e},{r['std_s']:.9e},{r['min_s']:.9e},{r['max_s']:.9e},"
            f"{len(r['samples_s'])},{sp if sp != '' else ''},"
            f"{r['peak_mem_bytes'] if r['peak_mem_bytes'] is not None else 'null'},"
            f"{r['peak_mem_source']},{r['rel_err_U_vs_cpu']:.9e},{r['rel_err_F_vs_cpu']:.9e},"
            f"{r['rel_err_J_vs_cpu']:.9e}")
    for r in results["midpoint"]:
        if r.get("status") == "RUN":
            csv.append(f"{r['pairs']},midpoint_analytic,{r['status']},{r['median_s']:.9e},"
                       f"{r['iqr_s']:.9e},{r['std_s']:.9e},,,{len(r['samples_s'])},,,,"
                       f"{r['rel_err_q_vs_cpu']:.9e},{r['rel_err_v_vs_cpu']:.9e},")
        else:
            csv.append(f"{r.get('pairs')},midpoint_analytic,{r.get('status')},,,,,,,,"
                       f"{r.get('reason', r.get('error', ''))}")
    (OUT / "timings.csv").write_text("\n".join(csv) + "\n")
    (OUT / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    log(f"verdicts: {json.dumps(results['verdicts'])}")
    log(f"speedup ad/analytic: {json.dumps(speedups)}")
    log(f"wall={results['wall_s']}s — done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
