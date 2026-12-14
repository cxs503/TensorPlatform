#!/usr/bin/env python3
"""C14 ADNUM-SDAA FP32 control group — real SDAA, dtype=float32 (m32154).

Companion to the existing FP64 artifacts (c14_1410/results.json,
dtype=float64). Same pinned source (TensorDEM @ 44e2de5f51312dcf2cd6d0a75feb784079924305,
file hashes verified by the FP64 run), same PARAM (0.1, 1e6, 0.025), same
seed 23 input construction (identical rng draw order; ONLY the output
dtype differs), same kernel arms. FP32 is a separate group; it NEVER
substitutes FP64 acceptance (the source module's FP64 contract is relaxed
ONLY for this control group via a documented _validate patch).

Method arms (mapped to the A0-A5 taxonomy):
  A0  forward response only (U, F) — no derivative
  A1  analytic Jacobian (backend="analytic")
  A2  central finite-difference Jacobian, 6 analytic force evals, h=1e-8
      (identical h to the FP64 run; at FP32 precision this is expected to
      be numerically meaningless — recorded as an honest finding)
  A3  reverse-mode AD (backend="ad" = vmap(jacrev))
  A4/A5: this module has no separate structured/optimized AD implementation;
      recorded NOT_RUN with that note (consistent with the FP64 run, which
      also measured only analytic/ad/FD).

Scales (task-mandated local-operator tiers): 32, 256, 1024, 4096, 16384,
65536, 262144 pairs. Timing: warmup 3 + 7 synchronized samples
(torch.sdaa.synchronize() bracket).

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

PINNED_SHA = "44e2de5f51312dcf2cd6d0a75feb784079924305"
D = torch.float32
DTAG = "fp32"
PARAM = (0.1, 1e6, 0.025)   # radius_sum, e_star, r_eff — identical to FP64 run
SEED = 23
BATCHES = [32, 256, 1024, 4096, 16384, 65536, 262144]
WARMUP = 3
REPS = 7                     # task: >=7 synchronized samples
FD_H = 1e-8                  # identical to the FP64 run
WALL_BUDGET_S = 16 * 60      # stop starting new arms after 16 min (19-min cap)


def log(m):
    print(m, flush=True)


def rel_err(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def build_inputs(n, seed=SEED):
    """EXACT replica of the FP64 mainline input construction (run_c14_sdaa.py):
    identical rng draw order; ONLY the dtype differs (float32 here)."""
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
    return q, {"contact": int(contact.sum()), "touch": int(touch.sum()),
               "separated": int(sep.sum())}


def timed_sdaa(fn, warmup=WARMUP, reps=REPS):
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


def stats_block(times):
    xs = list(times)
    return dict(n=len(xs), median=statistics.median(xs),
                mean=statistics.fmean(xs),
                std=statistics.stdev(xs) if len(xs) > 1 else 0.0,
                raw=xs)


def main():
    sys.path.insert(0, "/work/src_repo/src")
    import torch_sdaa
    torch_sdaa._autoload()
    import tensordem.hertz_pair_implicit as hpi
    from tensordem.hertz_pair_implicit import hertz_pair_response

    # ---- documented control-group adaptation: relax the FP64-only contract
    # (source module untouched; math identical). FP32 group is a comparison,
    # never an acceptance path.
    def _validate_relaxed(q, radius_sum, e_star, r_eff):
        if (q.ndim < 1 or q.shape[-1] != 3 or q.numel() == 0
                or q.dtype not in (torch.float32, torch.float64)):
            raise ValueError(
                "q must be a non-empty float32/float64 tensor ending in (3,)")
    hpi._validate = _validate_relaxed

    dev = "sdaa:0"
    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(torch_sdaa, "__version__", None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=dev, python=platform.python_version(),
                machine=platform.machine(), tested_sha=PINNED_SHA,
                dtype="float32", dtag=DTAG,
                validate_patch="relaxed to float32/float64 (control group only)")
    try:
        info["device_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:  # noqa: BLE001
        info["device_name"] = f"unavailable: {e!r}"
    open("/out/device_info_fp32.txt", "w").write(json.dumps(info, indent=2))
    log("device_info: " + json.dumps(info))

    # ---- strict dtype verification (no silent upcast) ----
    q32, _ = build_inputs(32)
    u32, f32, j32 = hertz_pair_response(q32.to(dev), *PARAM, backend="analytic")
    dtype_ok = (q32.dtype == torch.float32 and u32.dtype == torch.float32
                and f32.dtype == torch.float32 and j32.dtype == torch.float32)
    log(f"dtype verification: q={q32.dtype} u={u32.dtype} f={f32.dtype} "
        f"j={j32.dtype} ok={dtype_ok}")

    results = dict(schema="adnum-sdaa-fp32/c14/1", device=dev,
                   dtype="float32", dtag=DTAG, pinned_sha=PINNED_SHA,
                   param=list(PARAM), seed=SEED, batches=BATCHES,
                   warmup=WARMUP, reps=REPS, fd_h=FD_H,
                   device_info=info,
                   dtype_verification=dict(ok=bool(dtype_ok),
                                            input_dtype=str(q32.dtype),
                                            output_dtype=str(j32.dtype)),
                   kernel=[], complete=False)
    TIMINGS = []
    T0 = time.time()

    def flush():
        results["wall_s"] = time.time() - T0
        json.dump(results, open("/out/results_fp32.json", "w"),
                  indent=2, allow_nan=True)
        with open("/out/timings_fp32.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pairs", "arm", "dtype", "metric", "value"])
            for r in TIMINGS:
                w.writerow(r)

    for n in BATCHES:
        if time.time() - T0 > WALL_BUDGET_S:
            results["kernel"].append({"pairs": n, "status": "NOT_RUN",
                                      "reason": "wall budget guard (19-min cap)"})
            continue
        q, mix = build_inputs(n)
        log(f"batch n={n} mix={mix}")
        qd = q.to(dev)

        # CPU reference (same code, same inputs, FP32) — reference only.
        ref = {}
        for backend in ("analytic", "ad"):
            try:
                ref[backend] = hertz_pair_response(q, *PARAM, backend=backend)
            except Exception as e:  # noqa: BLE001
                ref[backend] = None
                log(f"  CPU ref {backend} failed: {e!r}")

        # A0: forward response only
        row = {"pairs": n, "arm": "A0", "status": "NOT_RUN"}
        try:
            def a0():
                u, f, _ = hertz_pair_response(qd, *PARAM, backend="analytic")
                return u, f
            (u, f), samples = timed_sdaa(a0)
            row.update(dict(status="RUN", **stats_block(samples)))
            TIMINGS.append([n, "A0", DTAG, "median_s", statistics.median(samples)])
            log(f"  n={n} A0: median={statistics.median(samples)*1e3:.4f} ms")
        except Exception as e:  # noqa: BLE001
            row.update(dict(status="BLOCKED", error=f"{type(e).__name__}: {e}"))
            log(f"  n={n} A0: BLOCKED {e!r}")
        results["kernel"].append(row)

        # A1: analytic
        row = {"pairs": n, "arm": "A1", "status": "NOT_RUN"}
        try:
            (u, f, j), samples = timed_sdaa(
                lambda: hertz_pair_response(qd, *PARAM, backend="analytic"))
            ru = rel_err(u.cpu(), ref["analytic"][0]) if ref["analytic"] else None
            rf = rel_err(f.cpu(), ref["analytic"][1]) if ref["analytic"] else None
            rj = rel_err(j.cpu(), ref["analytic"][2]) if ref["analytic"] else None
            row.update(dict(status="RUN", rel_err_U=ru, rel_err_F=rf,
                            rel_err_J=rj,
                            max_rel_err=max(x for x in (ru, rf, rj)
                                            if x is not None),
                            **stats_block(samples)))
            TIMINGS.append([n, "A1", DTAG, "median_s", statistics.median(samples)])
            log(f"  n={n} A1: median={statistics.median(samples)*1e3:.4f} ms "
                f"max_err={row['max_rel_err']:.3e}")
        except Exception as e:  # noqa: BLE001
            row.update(dict(status="BLOCKED", error=f"{type(e).__name__}: {e}",
                            tb=traceback.format_exc()[-300:]))
            log(f"  n={n} A1: BLOCKED {e!r}")
        results["kernel"].append(row)

        # A2: FD Jacobian (6 analytic force evaluations), h identical to FP64
        row = {"pairs": n, "arm": "A2", "status": "NOT_RUN"}
        try:
            def fd_jac(h=FD_H):
                acc = torch.zeros(qd.shape[0], 3, 3, dtype=D, device=dev)
                for d in range(3):
                    qp = qd.clone(); qp[:, d] += h
                    qm = qd.clone(); qm[:, d] -= h
                    fp = hertz_pair_response(qp, *PARAM, backend="analytic")[1]
                    fm = hertz_pair_response(qm, *PARAM, backend="analytic")[1]
                    acc[:, :, d] = (fp - fm) / (2 * h)
                return acc
            jfd, samples = timed_sdaa(fd_jac)
            rj = (rel_err(jfd.cpu(), ref["analytic"][2])
                  if ref["analytic"] else None)
            row.update(dict(status="RUN", rel_err_J_vs_analytic=rj,
                            **stats_block(samples)))
            TIMINGS.append([n, "A2", DTAG, "median_s", statistics.median(samples)])
            log(f"  n={n} A2: median={statistics.median(samples)*1e3:.4f} ms "
                f"err={rj if rj is None else format(rj, '.3e')}")
        except Exception as e:  # noqa: BLE001
            row.update(dict(status="BLOCKED", error=f"{type(e).__name__}: {e}",
                            tb=traceback.format_exc()[-300:]))
            log(f"  n={n} A2: BLOCKED {e!r}")
        results["kernel"].append(row)

        # A3: reverse-mode AD
        row = {"pairs": n, "arm": "A3", "status": "NOT_RUN"}
        try:
            (u, f, j), samples = timed_sdaa(
                lambda: hertz_pair_response(qd, *PARAM, backend="ad"))
            ru = rel_err(u.cpu(), ref["ad"][0]) if ref["ad"] else None
            rf = rel_err(f.cpu(), ref["ad"][1]) if ref["ad"] else None
            rj = rel_err(j.cpu(), ref["ad"][2]) if ref["ad"] else None
            row.update(dict(status="RUN", rel_err_U=ru, rel_err_F=rf,
                            rel_err_J=rj,
                            max_rel_err=max(x for x in (ru, rf, rj)
                                            if x is not None),
                            **stats_block(samples)))
            TIMINGS.append([n, "A3", DTAG, "median_s", statistics.median(samples)])
            log(f"  n={n} A3: median={statistics.median(samples)*1e3:.4f} ms "
                f"max_err={row['max_rel_err']:.3e}")
        except Exception as e:  # noqa: BLE001
            row.update(dict(status="ERROR", error=f"{type(e).__name__}: {e}",
                            tb=traceback.format_exc()[-300:]))
            log(f"  n={n} A3: ERROR {str(e)[:120]}")
        results["kernel"].append(row)

        # A4/A5: no separate implementation in this module
        for arm in ("A4", "A5"):
            results["kernel"].append(dict(
                pairs=n, arm=arm, status="NOT_RUN",
                note="no separate structured/optimized AD implementation in "
                     "hertz_pair_implicit (consistent with FP64 run)"))
        flush()

    results["complete"] = True
    flush()
    log(f"SDAA_C14_FP32_DONE wall={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
