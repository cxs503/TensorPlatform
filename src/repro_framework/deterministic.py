"""Deterministic experiment runner.

Design goals (KPI-REPRO-95 maturation, node P9102W3-N04):

1. **Explicit seed** — all randomness comes from
   ``numpy.random.default_rng(seed)`` (PCG64). No global random state is
   touched anywhere in this package (acceptance A3).
2. **Fixed floating point reduction order** — the primary reductions are
   pure-Python sequential accumulations over a C-order flattened field
   (``seq_sum``) and ``math.fsum`` (exact, correctly rounded). Both are
   bit-identical across CPU architectures and numpy versions because they
   depend only on IEEE-754 double precision and a documented element order.
3. **Deterministic parallel aggregation** — the field is split into
   contiguous chunks; each chunk's partial sum is computed in fixed element
   order; partial sums are aggregated in *chunk index order* (never
   completion order). Real process-level parallelism is used when available;
   a sequential fallback produces bit-identical numbers.

The workload is a synthetic scalar field (``synthetic_flux_grid``) —
zero domain semantics per the platform iron rule.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from typing import Any, Dict, List, Sequence

import numpy as np

#: Environment variables pinned for reproducible floating point behaviour.
THREAD_ENV = {
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "NUMEXPR_NUM_THREADS": "1",
    "VECLIB_MAXIMUM_THREADS": "1",
    "PYTHONHASHSEED": "0",
}

#: Synthetic workload name (deliberately domain-neutral).
WORKLOAD_NAME = "synthetic_flux_grid"


def pin_environment() -> Dict[str, str]:
    """Pin thread/hash environment for deterministic floating point.

    Returns the mapping actually applied (pre-existing values are kept if
    they already equal the pin, otherwise the pin wins).
    """
    applied: Dict[str, str] = {}
    for key, value in THREAD_ENV.items():
        os.environ[key] = value
        applied[key] = value
    return applied


def _chunk_partial_sum(values: Sequence[float], start: int, stop: int) -> float:
    """Fixed-order sequential partial sum over ``values[start:stop]``."""
    acc = 0.0
    for v in values[start:stop]:
        acc += v
    return acc


def parallel_aggregate(
    values: Sequence[float],
    n_chunks: int,
    use_processes: bool = True,
) -> Dict[str, Any]:
    """Deterministic parallel aggregation of ``values``.

    Chunks are contiguous and equal-sized (last chunk takes the remainder).
    Partial sums are aggregated in chunk index order, so the result is
    bit-identical to a single fixed-order pass over the chunk boundaries —
    independent of worker completion order and of the parallel backend.
    """
    n = len(values)
    if n == 0:
        return {"partial_sums": [], "aggregated": 0.0, "n_chunks": 0}
    n_chunks = max(1, min(n_chunks, n))
    base, extra = divmod(n, n_chunks)
    bounds: List[int] = []
    pos = 0
    for i in range(n_chunks):
        size = base + (1 if i < extra else 0)
        bounds.append((pos, pos + size))
        pos += size

    if use_processes:
        try:
            from multiprocessing import get_context

            ctx = get_context("fork")
            with ctx.Pool(processes=min(n_chunks, os.cpu_count() or 1)) as pool:
                partials = pool.map(
                    lambda b: _chunk_partial_sum(values, b[0], b[1]), bounds
                )
            backend = "process_pool"
        except Exception:
            partials = [_chunk_partial_sum(values, s, e) for s, e in bounds]
            backend = "sequential_fallback"
    else:
        partials = [_chunk_partial_sum(values, s, e) for s, e in bounds]
        backend = "sequential"

    # Aggregate in chunk index order (deterministic by construction).
    agg = 0.0
    for p in partials:
        agg += p
    return {
        "partial_sums": [float(p) for p in partials],
        "aggregated": float(agg),
        "n_chunks": n_chunks,
        "backend": backend,
    }


def run_synthetic_workload(
    seed: int = 20261222,
    ny: int = 64,
    nx: int = 96,
    n_chunks: int = 8,
    use_processes: bool = True,
) -> Dict[str, Any]:
    """Run the synthetic deterministic workload.

    Returns a dict with two sections:

    * ``result`` — numeric outputs (the reproducibility payload; its
      canonical JSON sha256 is the artifact identity).
    * ``meta`` — non-numeric run metadata (not part of the hash).
    """
    t0 = time.time()
    pin_environment()

    # 1) Explicit seed — PCG64 stream is bit-identical across platforms.
    rng = np.random.default_rng(seed)
    # Raw uniform draws: direct PCG64 output scaled to [0, 1). This is the
    # most version-stable numpy draw (no distribution transform).
    field = rng.random((ny, nx), dtype=np.float64)
    flat = field.reshape(-1)  # C order — documented fixed element order
    values = [float(x) for x in flat]

    # 2) Fixed-order reductions (architecture independent).
    seq_sum = 0.0
    for v in values:
        seq_sum += v
    exact_sum = math.fsum(values)
    seq_mean = seq_sum / len(values)

    # 3) Deterministic parallel aggregation (fixed chunk order).
    par = parallel_aggregate(values, n_chunks=n_chunks, use_processes=use_processes)

    # 4) Cross-checks with numpy native reductions (pairwise; may differ in
    #    the last ulp across numpy versions/architectures — reported, and
    #    covered by the allclose(rtol=1e-12) acceptance fallback).
    np_sum = float(np.sum(flat))
    np_mean = float(np.mean(flat))
    np_max = float(np.max(flat))
    np_min = float(np.min(flat))

    result: Dict[str, Any] = {
        "workload": WORKLOAD_NAME,
        "seed": int(seed),
        "shape": [int(ny), int(nx)],
        "n_elements": int(len(values)),
        "reductions": {
            "seq_sum": float(seq_sum),
            "fsum_exact": float(exact_sum),
            "seq_mean": float(seq_mean),
            "parallel_aggregated": par["aggregated"],
            "parallel_partial_sums": par["partial_sums"],
            "parallel_n_chunks": int(par["n_chunks"]),
        },
        "crosscheck_numpy": {
            "np_sum": np_sum,
            "np_mean": np_mean,
            "np_max": np_max,
            "np_min": np_min,
        },
        "field_moments_fixed_order": {
            # Fixed-order second moment: sum of squares in element order.
            "seq_sum_sq": _fixed_order_sum_sq(values),
        },
    }
    meta: Dict[str, Any] = {
        "parallel_backend": par["backend"],
        "wall_sec": round(time.time() - t0, 6),
        "numpy_version": np.__version__,
    }
    return {"result": result, "meta": meta}


def _fixed_order_sum_sq(values: Sequence[float]) -> float:
    acc = 0.0
    for v in values:
        acc += v * v
    return float(acc)


def canonical_json(payload: Dict[str, Any]) -> bytes:
    """Canonical JSON bytes: sorted keys, compact separators, float repr.

    Python's ``repr`` for float is deterministic (shortest round-trip
    representation), so the byte string is stable across processes and
    machines for identical numeric payloads.
    """
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")


def result_sha256(payload: Dict[str, Any]) -> str:
    """sha256 hex digest of the canonical JSON of ``payload``."""
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def run_once(
    seed: int = 20261222,
    ny: int = 64,
    nx: int = 96,
    n_chunks: int = 8,
    use_processes: bool = True,
    out_path: str | None = None,
) -> Dict[str, Any]:
    """Run the workload once and (optionally) persist the artifact JSON.

    The artifact JSON contains ``result``, ``meta`` and ``sha256`` (of the
    canonical ``result`` payload). Returns the artifact dict.
    """
    out = run_synthetic_workload(
        seed=seed, ny=ny, nx=nx, n_chunks=n_chunks, use_processes=use_processes
    )
    digest = result_sha256(out["result"])
    artifact = {
        "schema": "repro_framework.artifact/v1",
        "sha256": digest,
        "result": out["result"],
        "meta": out["meta"],
    }
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(artifact, fh, sort_keys=True, indent=2)
            fh.write("\n")
    return artifact
