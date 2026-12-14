#!/usr/bin/env python3
"""C15 ADNUM-SDAA FP32 control group — real SDAA, dtype=float32 (m32154).

Replaces the SKIPPED fp32_comparison in c15_dem_bond/results.json with real
SDAA measurements. Same pinned source (TensorDEM @ ce12b053f68d5b0e4e1157b019ecb3f790b38e0a,
the latest commit carrying bond_event_sensitivity.py before the FP64 run of
2026-12-14 01:25; the FP64 run's own SHA was not recorded — provenance gap
noted in summary), same case() construction (seed 42, identical rng draw
order; ONLY the dtype differs), same arm set as the FP64 SDAA run
(A0 response / A1-orig analytic / A2 FD / A3 AD / A4 structured / A5 = A3
path).

The source model's _check() hard-requires float64 (the original SKIPPED
reason). For this control group ONLY, the check is relaxed to accept
float32 via a documented monkey-patch of BondEventModelSDAA._check — the
math is byte-identical, the source repo is untouched, and the FP32 group
NEVER substitutes FP64 acceptance.

KNOWN (registry baseline, sdaa_ops_matrix): on SDAA, reverse-mode AD
(jacrev) FAILS in FP32 (TecoBLAS internal assert). A3/A4/A5 are therefore
EXPECTED to ERROR in FP32; that is recorded as an honest negative result.

Scales: local operators 32, 256, 1024, 4096, 16384, 65536, 262144 pairs;
trajectory sensitivity 32, 256, 1024 pairs. Timing: warmup 3 + 7
synchronized samples (torch.sdaa.synchronize() bracket).

Outputs: /out/results_fp32.json, /out/timings_fp32.csv, /out/device_info_fp32.txt
"""
from __future__ import annotations

import csv
import json
import math
import platform
import statistics
import sys
import time
import traceback

import torch

PINNED_SHA = "ce12b053f68d5b0e4e1157b019ecb3f790b38e0a"
D = torch.float32
DTAG = "fp32"
DEVICE = "sdaa:0"
LOCAL_SIZES = [32, 256, 1024, 4096, 16384, 65536, 262144]
TRAJ_SIZES = [32, 256, 1024]
WARMUP = 3
REPS = 7                     # task: >=7 synchronized samples
FD_STEP = 1e-5               # identical to the FP64 run
WALL_BUDGET_S = 16 * 60


def log(m):
    print(m, flush=True)


def rel(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def sync():
    torch.sdaa.synchronize()


def timed(fn, warmup=WARMUP, reps=REPS):
    for _ in range(warmup):
        fn()
    sync()
    samples = []
    out = None
    for _ in range(reps):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        samples.append(time.perf_counter() - t0)
    return out, samples


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs), median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                raw=xs)


def main():
    sys.path.insert(0, "/work/src_repo/src")
    sys.path.insert(0, "/work/scripts")
    import torch_sdaa
    torch_sdaa._autoload()
    import bond_event_sensitivity_sdaa as bmod

    # ---- documented control-group adaptation: relax the FP64-only contract
    # (source module untouched; math identical). FP32 group is a comparison,
    # never an acceptance path.
    def _check_relaxed(self, p):
        if (p.ndim != 2 or p.shape[1] != 3 or len(p) == 0
                or p.dtype not in (torch.float32, torch.float64)
                or not bool(torch.isfinite(p).all() and (p > 0).all())):
            raise ValueError(
                'positive FP32/FP64 batch [stiffness, failure strain, speed] required')
        if bool((torch.sqrt(p[:, 0] / self.reduced_mass) * self.final_time
                 >= math.pi).any()):
            raise ValueError(
                'horizon must precede first unbroken return to zero extension')
    bmod.BondEventModelSDAA._check = _check_relaxed
    BondEventModel = bmod.BondEventModelSDAA

    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(torch_sdaa, "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=DEVICE, python=platform.python_version(),
                machine=platform.machine(), tested_sha=PINNED_SHA,
                dtype="float32", dtag=DTAG,
                check_patch="relaxed to float32/float64 (control group only)")
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:  # noqa: BLE001
        info["device_name"] = f"unavailable: {e!r}"
    open("/out/device_info_fp32.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    def case(n, seed=42):
        """EXACT replica of the FP64 mainline case() (c15_sdaa_benchmark.py):
        identical rng draw order; ONLY the dtype differs (float32 here)."""
        g = torch.Generator().manual_seed(seed)
        model = BondEventModel()
        k = 6 + 4 * torch.rand(n, dtype=D, generator=g)
        v = 0.6 + 0.4 * torch.rand(n, dtype=D, generator=g)
        w = torch.sqrt(k / model.reduced_mass)
        peak = v / w * torch.sin(torch.minimum(
            w * model.final_time, w.new_tensor(math.pi / 2)))
        ratio = 0.25 + 0.45 * torch.rand(n, dtype=D, generator=g)
        ratio[1::2] += 1.
        return model, torch.stack((k, ratio * peak / model.rest_length, v), 1)

    # ---- strict dtype verification (no silent upcast) ----
    m0, p0 = case(32)
    p0d = p0.to(DEVICE)
    y0, broken0 = m0.response(p0d)
    j0 = m0.jacobian(p0d, backend="analytic")
    dtype_ok = (p0d.dtype == torch.float32 and y0.dtype == torch.float32
                and j0.dtype == torch.float32)
    log(f"dtype verification: p={p0d.dtype} y={y0.dtype} j={j0.dtype} "
        f"ok={dtype_ok}")

    results = dict(schema="adnum-sdaa-fp32/c15/1", device=DEVICE,
                   dtype="float32", dtag=DTAG, pinned_sha=PINNED_SHA,
                   local_sizes=LOCAL_SIZES, traj_sizes=TRAJ_SIZES,
                   warmup=WARMUP, reps=REPS, fd_step=FD_STEP,
                   device_info=info,
                   dtype_verification=dict(ok=bool(dtype_ok),
                                            input_dtype=str(p0d.dtype),
                                            output_dtype=str(j0.dtype)),
                   local_operators=[], trajectory=[], complete=False)
    TIMINGS = []
    T0 = time.time()

    def flush():
        results["wall_s"] = time.time() - T0
        json.dump(results, open("/out/results_fp32.json", "w"),
                  indent=2, allow_nan=True)
        with open("/out/timings_fp32.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["section", "pairs", "arm", "dtype", "metric", "value"])
            for r in TIMINGS:
                w.writerow(r)

    # ---------------- local operators, 7 tiers ----------------
    for n in LOCAL_SIZES:
        if time.time() - T0 > WALL_BUDGET_S:
            results["local_operators"].append(
                dict(pairs=n, status="NOT_RUN",
                     reason="wall budget guard (19-min cap)"))
            continue
        model, p = case(n)
        p = p.to(DEVICE)
        log(f"local n={n}")
        row = dict(pairs=n, dtype=DTAG, arms={})
        try:
            j_truth = model.jacobian(p, backend="analytic")
            y_truth, broken_truth = model.response(p)

            def a0():
                return model.response(p)

            def a1():
                return model.jacobian(p, backend="analytic")

            def a2():
                return model.jacobian(p, backend="fd", fd_step=FD_STEP)

            def a3():
                return model.jacobian(p, backend="ad")

            def a4():
                from torch.func import vmap, jacrev
                return vmap(jacrev(model._value))(p)

            arms = {"A0": a0, "A1-orig": a1, "A2": a2, "A3": a3, "A4": a4,
                    "A5": a3}
            for name, fn in arms.items():
                entry = dict(status="NOT_RUN")
                try:
                    out, samples = timed(fn)
                    if name == "A0":
                        err = None
                    else:
                        err = rel(out, j_truth)
                    entry.update(dict(status="RUN", err_vs_analytic=err,
                                      **stats_block(samples)))
                    TIMINGS.append(["local", n, name, DTAG, "median_s",
                                    statistics.median(samples)])
                    log(f"  {name}: median={statistics.median(samples)*1e3:.4f} ms "
                        f"err={err if err is None else format(err, '.2e')}")
                except Exception as e:  # noqa: BLE001
                    entry.update(dict(status="ERROR",
                                      error=f"{type(e).__name__}: {e}",
                                      tb=traceback.format_exc()[-300:]))
                    log(f"  {name}: ERROR {str(e)[:120]}")
                row["arms"][name] = entry
            row["broken_count"] = int(broken_truth.sum())
            row["fwd_bwd_ratio"] = (
                row["arms"]["A3"]["median"] / row["arms"]["A0"]["median"]
                if row["arms"]["A3"].get("status") == "RUN"
                and row["arms"]["A0"].get("status") == "RUN" else None)
        except Exception as e:  # noqa: BLE001
            row["status"] = "BLOCKED"
            row["error"] = repr(e)
            row["tb"] = traceback.format_exc()[-800:]
            log(f"local n={n}: BLOCKED {e!r}")
        results["local_operators"].append(row)
        flush()

    # ---------------- trajectory sensitivity, 3 tiers ----------------
    for n in TRAJ_SIZES:
        if time.time() - T0 > WALL_BUDGET_S:
            results["trajectory"].append(
                dict(pairs=n, status="NOT_RUN",
                     reason="wall budget guard (19-min cap)"))
            continue
        model, p = case(n)
        p = p.to(DEVICE)
        log(f"traj n={n}")
        row = dict(pairs=n, dtype=DTAG, arms={})
        try:
            j_truth = model.jacobian(p, backend="analytic")
            for name, backend in (("A3", "ad"), ("frozen", "frozen")):
                entry = dict(status="NOT_RUN")
                try:
                    out, samples = timed(
                        lambda b=backend: model.jacobian(p, backend=b))
                    err = rel(out, j_truth)
                    entry.update(dict(status="RUN", err_vs_analytic=err,
                                      **stats_block(samples)))
                    TIMINGS.append(["traj", n, name, DTAG, "median_s",
                                    statistics.median(samples)])
                    log(f"  {name}: median={statistics.median(samples)*1e3:.4f} ms "
                        f"err={err:.2e}")
                except Exception as e:  # noqa: BLE001
                    entry.update(dict(status="ERROR",
                                      error=f"{type(e).__name__}: {e}",
                                      tb=traceback.format_exc()[-300:]))
                    log(f"  {name}: ERROR {str(e)[:120]}")
                row["arms"][name] = entry
        except Exception as e:  # noqa: BLE001
            row["status"] = "BLOCKED"
            row["error"] = repr(e)
            row["tb"] = traceback.format_exc()[-800:]
            log(f"traj n={n}: BLOCKED {e!r}")
        results["trajectory"].append(row)
        flush()

    results["complete"] = True
    flush()
    log(f"SDAA_C15_FP32_DONE wall={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
