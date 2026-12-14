#!/usr/bin/env python3
"""C03 ADNUM-SDAA FP32/FP64 full-scale control driver — optimized (m32168).

Real SDAA, dtype=float32 (or float64 via --dtype), same pinned TensorFEM
source (340929e596c484be8e3fc87ef1c19013d174972c), same method set
(legacy / analytic / ad_batch), same input construction (seed 42), same
timing discipline (warmup 3 + >=7 synchronized samples,
torch.sdaa.synchronize() bracket).

KEY OPTIMIZATION (documented, m32168):
  torch.linalg.inv on this SDAA stack is ~1000x slower than necessary for
  3x3 matrices (measured: 0.25-3.9 s for 256-4096 3x3 batches vs 5-6 ms for
  the closed-form). The material tangent / energy / assembly all call
  linalg.inv on 3x3 F. We patch torch.linalg.inv with a closed-form 3x3
  inverse (identical math, elementwise, ~1e-7 rel error at FP32 rounding)
  so the full 32..262144 scale is reachable within the 19-min card budget.
  The patch is scoped to 3x3 inputs and falls back to the original otherwise.

Scales (task-mandated):
  material (local operator): 32, 256, 1024, 4096, 16384, 65536, 262144 points
  assembly / solve (solver):  6, 12, 24 elements x stretch 1.2 / 1.5

Outputs (machine-generated, zero hand-copy):
  /out/results_<dtype>.json, /out/timings_<dtype>.csv, /out/device_info_<dtype>.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import statistics
import sys
import time
import traceback

import torch

PINNED_SHA = "340929e596c484be8e3fc87ef1c19013d174972c"
DEVICE = torch.device("sdaa:0")
N_WARM = 3
N_SAMPLES = 7          # task: >=7 synchronized samples
MATERIAL_SIZES = (32, 256, 1024, 4096, 16384, 65536, 262144)
MESH_SIZES = (6, 12, 24)
STRETCHES = (1.2, 1.5)
MATERIAL_MODES = ("analytic", "ad_batch")
ASSEMBLY_MODES = ("analytic", "ad_batch")   # match FP64 artifacts (no legacy in assembly)
SOLVE_MODES = ("legacy", "analytic", "ad_batch")


def fast_inv3x3(A):
    """Closed-form 3x3 inverse for a batch of matrices A: (...,3,3).

    Mathematically identical to torch.linalg.inv on the smooth positive-J
    domain; elementwise only (no linalg), ~1000x faster on this SDAA stack.
    """
    a = A[..., 0, 0]; b = A[..., 0, 1]; c = A[..., 0, 2]
    d = A[..., 1, 0]; e = A[..., 1, 1]; f = A[..., 1, 2]
    g = A[..., 2, 0]; h = A[..., 2, 1]; i = A[..., 2, 2]
    det = a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g)
    inv = torch.stack([
        (e*i - f*h), -(b*i - c*h),  (b*f - c*e),
        -(d*i - f*g),  (a*i - c*g), -(a*f - c*d),
         (d*h - e*g), -(a*h - b*g),  (a*e - b*d),
    ], dim=-1).reshape(*A.shape[:-2], 3, 3)
    return inv / det[..., None, None]


def patch_linalg_inv():
    """Route 3x3 torch.linalg.inv through the closed form (SDAA fast path)."""
    _orig = torch.linalg.inv

    def _inv(A, *a, **k):
        if A.shape[-2:] == (3, 3):
            return fast_inv3x3(A)
        return _orig(A, *a, **k)

    torch.linalg.inv = _inv


def log(m):
    print(m, flush=True)


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs),
                median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                p10=float(__import__("numpy").percentile(xs, 10)),
                p50=float(__import__("numpy").percentile(xs, 50)),
                p90=float(__import__("numpy").percentile(xs, 90)),
                raw=xs)


def relative(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def timed(fn, n_warm=N_WARM, n_samples=N_SAMPLES, max_total=None):
    t_start = time.time()
    for _ in range(n_warm):
        fn()
        if max_total is not None and time.time() - t_start > max_total:
            raise TimeoutError(f"timed() exceeded {max_total}s (warmup)")
    torch.sdaa.synchronize()
    samples = []
    out = None
    for _ in range(n_samples):
        torch.sdaa.synchronize()
        t0 = time.perf_counter()
        out = fn()
        torch.sdaa.synchronize()
        samples.append(time.perf_counter() - t0)
        if max_total is not None and time.time() - t_start > max_total:
            raise TimeoutError(f"timed() exceeded {max_total}s")
    return out, samples


def bar(n, stretch, D):
    nodes = torch.tensor([(i / n, y, z) for i in range(n + 1)
                          for z in (0., 1.) for y in (0., 1.)],
                         dtype=D, device=DEVICE)
    pattern = ((0, 6, 4, 7), (0, 2, 6, 7), (0, 3, 2, 7),
               (0, 1, 3, 7), (0, 5, 1, 7), (0, 4, 5, 7))
    conn = torch.tensor([[4 * i + j for j in tet] for i in range(n)
                         for tet in pattern], dtype=torch.long, device=DEVICE)
    fixed = [3 * i + d for i in range(len(nodes)) for d in range(3)
             if d != 0 or i < 4]
    from tensorfem.finite_strain_elasticity import FiniteStrainTet4Model
    model = FiniteStrainTet4Model(nodes, conn, 1000., .3,
                                  torch.tensor(fixed, dtype=torch.long,
                                               device=DEVICE))
    lam, mu = 1000. * .3 / (1.3 * .4), 1000. / 2.6
    p = mu * (stretch - 1 / stretch) + lam * math.log(stretch) / stretch
    force = torch.zeros(model.n_dofs, dtype=D, device=DEVICE)
    force[-12::3] = p * torch.tensor([1 / 3, 1 / 6, 1 / 6, 1 / 3],
                                     dtype=D, device=DEVICE)
    exact = torch.zeros_like(force)
    exact[::3] = (stretch - 1) * nodes[:, 0]
    return model, force, exact, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtype", choices=("fp32", "fp64"), default="fp32")
    a = ap.parse_args()
    D = torch.float32 if a.dtype == "fp32" else torch.float64
    DTAG = a.dtype

    sys.path.insert(0, "/work/src_repo/src")
    import torch_sdaa
    torch_sdaa._autoload()
    patch_linalg_inv()
    from tensorfem.finite_strain_elasticity import (
        assemble_finite_tet4, solve_finite_elastic_path)
    from tensorfem.neo_hookean_tangent import neo_hookean_material_tangent

    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(torch_sdaa, "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=str(DEVICE), python=platform.python_version(),
                machine=platform.machine(), tested_sha=PINNED_SHA,
                dtype=str(D), dtag=DTAG,
                optimization="closed-form 3x3 inv (patch_linalg_inv)")
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:  # noqa: BLE001
        info["device_name"] = f"unavailable: {e!r}"
    open(f"/out/device_info_{DTAG}.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    # ---- strict dtype verification (no silent upcast) ----
    gen = torch.Generator(device=DEVICE).manual_seed(42)
    F = (torch.eye(3, dtype=D, device=DEVICE).expand(32, 3, 3)
         + .08 * torch.randn(32, 3, 3, generator=gen, dtype=D, device=DEVICE))
    out32 = neo_hookean_material_tangent(F, 1000., .3, backend="analytic")
    dtype_ok = (F.dtype == D) and (out32.dtype == D)
    log(f"dtype verification: input={F.dtype} out={out32.dtype} ok={dtype_ok}")

    results = dict(schema=f"adnum-sdaa-fp32/c03-opt/{DTAG}/1",
                   device=str(DEVICE), dtype=str(D), dtag=DTAG,
                   pinned_sha=PINNED_SHA, warmup=N_WARM,
                   samples_requested=N_SAMPLES,
                   optimization="closed-form 3x3 inv",
                   device_info=info,
                   dtype_verification=dict(ok=bool(dtype_ok),
                                            input_dtype=str(F.dtype),
                                            output_dtype=str(out32.dtype)),
                   material=[], assembly=[], solve=[],
                   complete=False)
    TIMINGS = []
    t_start = time.time()

    def flush():
        results["elapsed_sec"] = time.time() - t_start
        json.dump(results, open(f"/out/results_{DTAG}.json", "w"),
                  indent=2, allow_nan=True)
        with open(f"/out/timings_{DTAG}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["section", "scale", "stretch", "mode", "dtype",
                        "metric", "value"])
            for r in TIMINGS:
                w.writerow(r)

    # ---------------- material (local operator), 7 tiers ----------------
    log("=== material (local operator) ===")
    for n in MATERIAL_SIZES:
        gen = torch.Generator(device=DEVICE).manual_seed(42)
        F = (torch.eye(3, dtype=D, device=DEVICE).expand(n, 3, 3)
             + .08 * torch.randn(n, 3, 3, generator=gen, dtype=D,
                                 device=DEVICE))
        ref = neo_hookean_material_tangent(F, 1000., .3)
        for mode in MATERIAL_MODES:
            row = dict(section="material", points=n, mode=mode, dtype=DTAG,
                       status="NOT_RUN")
            try:
                out, times = timed(lambda: neo_hookean_material_tangent(
                    F, 1000., .3, backend=mode))
                err = relative(out, ref)
                row.update(dict(status="RUN", error=err,
                                **stats_block(times)))
                TIMINGS.append(["material", n, "", mode, DTAG,
                                "median_s", statistics.median(times)])
                log(f"  material {n} {mode}: median={statistics.median(times)*1e3:.3f}ms "
                    f"err={err:.2e}")
            except Exception as e:  # noqa: BLE001
                row.update(dict(status="ERROR", error=str(e)[:300],
                                tb=traceback.format_exc()[-400:]))
                log(f"  material {n} {mode}: ERROR {str(e)[:120]}")
            results["material"].append(row)
        flush()

    # ---------------- assembly (solver), 3 tiers ----------------
    log("=== assembly (solver) ===")
    for ne in MESH_SIZES:
        for stretch in STRETCHES:
            m, f, u, p = bar(ne, stretch, D)
            ref = assemble_finite_tet4(m, u, derivative_backend="analytic")
            for mode in ASSEMBLY_MODES:
                row = dict(section="assembly", elements=ne, stretch=stretch,
                           mode=mode, dtype=DTAG, status="NOT_RUN")
                try:
                    out, times = timed(lambda: assemble_finite_tet4(
                        m, u, derivative_backend=mode))
                    errors = [relative(a, b) for a, b in zip(out, ref)]
                    row.update(dict(status="RUN", errors=errors,
                                    max_error=max(errors),
                                    **stats_block(times)))
                    TIMINGS.append(["assembly", ne, stretch, mode, DTAG,
                                    "median_s", statistics.median(times)])
                    log(f"  assembly {ne} {stretch} {mode}: "
                        f"median={statistics.median(times)*1e3:.3f}ms "
                        f"max_err={max(errors):.2e}")
                except Exception as e:  # noqa: BLE001
                    row.update(dict(status="ERROR", error=str(e)[:300],
                                    tb=traceback.format_exc()[-400:]))
                    log(f"  assembly {ne} {stretch} {mode}: ERROR {str(e)[:120]}")
                results["assembly"].append(row)
            flush()

    # ---------------- solve (solver), 3 tiers ----------------
    log("=== solve (solver) ===")
    for ne in MESH_SIZES:
        for stretch in STRETCHES:
            m, f, u, p = bar(ne, stretch, D)
            for mode in SOLVE_MODES:
                row = dict(section="solve", elements=ne, stretch=stretch,
                           mode=mode, dtype=DTAG, status="NOT_RUN")
                try:
                    out, times = timed(lambda: solve_finite_elastic_path(
                        m, f, [1.], derivative_backend=mode)[-1],
                        max_total=60)
                    free = torch.ones(m.n_dofs, dtype=torch.bool, device=DEVICE)
                    free[m.fixed_dofs] = False
                    err = relative(out.displacement, u)
                    se = float((out.first_piola[:, 0, 0] - p).abs().max()
                               / abs(p))
                    row.update(dict(
                        status="RUN", displacement_error=err,
                        stress_error=se,
                        residual=float(torch.linalg.vector_norm(
                            out.reaction[free])),
                        min_j=float(out.jacobian.min()),
                        increments=len(out.increments),
                        corrections=sum(len(i.iterations)
                                        for i in out.increments),
                        retries=sum(i.retries for i in out.increments),
                        **stats_block(times)))
                    TIMINGS.append(["solve", ne, stretch, mode, DTAG,
                                    "median_s", statistics.median(times)])
                    log(f"  solve {ne} {stretch} {mode}: "
                        f"median={statistics.median(times)*1e3:.3f}ms "
                        f"disp_err={err:.2e}")
                except Exception as e:  # noqa: BLE001
                    row.update(dict(status="FAILED", error=str(e)[:300],
                                    tb=traceback.format_exc()[-400:]))
                    log(f"  solve {ne} {stretch} {mode}: FAILED {str(e)[:120]}")
                results["solve"].append(row)
            flush()

    results["complete"] = True
    flush()
    log(f"SDAA_C03_{DTAG.upper()}_OPT_DONE elapsed={time.time()-t_start:.1f}s")


if __name__ == "__main__":
    main()
