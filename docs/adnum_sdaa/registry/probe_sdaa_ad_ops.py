#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-00 real-SDAA operator/precision compatibility probe (m31970).

Runs INSIDE the isolated SDAA container (lbm_test:snap_1114) on a real
/dev/tcaicard<N>. Hard-gates on torch.sdaa availability (a CPU/simulator can
never masquerade as SDAA), then measures:

  * FP64 vs FP32 native support + basic matmul compute / copy bandwidth
  * autograd.grad, autograd.functional.jvp/vjp, torch.func.vmap/jacrev/
    jacfwd/hessian, einsum, bmm/matmul, linalg.solve/lu/cholesky/svd,
    scatter_add/index_add, torch.compile (if available)
  per dtype: availability, silent CPU fallback (device-residency check every
  timed round), latency (warmup + 10 synchronized rounds), error stacks.

Outputs (machine-generated, zero hand-copy):
  $PROBE_OUT/sdaa_env_baseline.json   env + full ops matrix
  $PROBE_OUT/probe.log                raw stdout/stderr (via runner tee)

Budget: single run < 18 min (spec: single compute command <= 20 min).
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch  # noqa: E402
import bench_harness as bh  # noqa: E402

DEVICE = os.environ.get("PROBE_DEVICE", "sdaa:0")
ROUNDS = 10
WARMUP = 3
T0 = time.time()
BUDGET_S = 18 * 60  # hard self-budget, below the 20-min single-command cap


def budget_left() -> bool:
    return (time.time() - T0) < BUDGET_S


def compute_baseline(dtype: torch.dtype) -> dict:
    """Basic matmul compute (GFLOPS) + copy bandwidth (GB/s), synchronized."""
    rec = {}
    n = 1024
    try:
        a = torch.randn(n, n, dtype=dtype, device=DEVICE)
        b = torch.randn(n, n, dtype=dtype, device=DEVICE)
        st, _ = bh.timed(lambda: a @ b, DEVICE, warmup=WARMUP, rounds=ROUNDS,
                         check_outputs=lambda: [a @ b])
        gflops = 2.0 * n ** 3 / (st.median_ms / 1000.0) / 1e9
        rec["matmul_1024"] = {"median_ms": st.median_ms, "gflops": gflops,
                              "timing": st.to_dict()}
    except Exception as e:  # noqa: BLE001
        rec["matmul_1024"] = {"error": repr(e)[:500]}
    try:
        mbytes = 64
        x = torch.randn(mbytes * 1024 * 1024 // dtype.itemsize,
                        dtype=dtype, device=DEVICE)
        y = torch.empty_like(x)

        def copy():
            y.copy_(x)
            return y

        st, _ = bh.timed(copy, DEVICE, warmup=WARMUP, rounds=ROUNDS,
                         check_outputs=lambda: [y])
        gbs = 2.0 * mbytes / (st.median_ms / 1000.0) / 1000.0
        rec["copy_64mb"] = {"median_ms": st.median_ms, "gbs": gbs,
                            "timing": st.to_dict()}
    except Exception as e:  # noqa: BLE001
        rec["copy_64mb"] = {"error": repr(e)[:500]}
    return rec


def op_matrix(dtype: torch.dtype) -> dict:
    """Probe the AD/linear-algebra operator set on DEVICE for one dtype."""
    d = DEVICE
    x = torch.randn(64, dtype=dtype, device=d)
    x.requires_grad_(True)
    A = torch.randn(64, 64, dtype=dtype, device=d)
    B = torch.randn(64, 64, dtype=dtype, device=d)
    sym = (A + A.T) / 2 + 64.0 * torch.eye(64, dtype=dtype, device=d)
    bvec = torch.randn(64, dtype=dtype, device=d)
    idx = torch.randint(0, 64, (32,), device=d)
    src = torch.randn(32, dtype=dtype, device=d)
    X = torch.randn(16, 64, 64, dtype=dtype, device=d)

    def f_scalar(t):
        return (t ** 3).sum()

    def f_mat(t):
        return (t @ A).sum()

    ops = {}

    def add(name, fn):
        if not budget_left():
            ops[name] = {"op": name, "status": "NOT_RUN",
                          "error": "probe budget exhausted", "timing": None,
                          "out_device": None, "device_mismatch": False,
                          "silent_cpu_fallback": False}
            return
        ops[name] = bh.probe_op(name, fn, DEVICE, rounds=ROUNDS, warmup=WARMUP)

    add("autograd.grad", lambda: torch.autograd.grad(f_scalar(x), x,
                                                     retain_graph=True)[0])
    add("autograd.functional.jvp",
        lambda: torch.autograd.functional.jvp(f_scalar, (x,), (torch.ones_like(x),)))
    # f_scalar: R^64 -> R, so the cotangent v must be a scalar
    v_scalar = torch.ones((), dtype=dtype, device=d)
    add("autograd.functional.vjp",
        lambda: torch.autograd.functional.vjp(f_scalar, (x,), (v_scalar,)))
    add("torch.func.vmap", lambda: torch.func.vmap(lambda r: r @ A)(X))
    add("torch.func.jacrev", lambda: torch.func.jacrev(f_mat)(x))
    add("torch.func.jacfwd", lambda: torch.func.jacfwd(f_mat)(x))
    add("torch.func.hessian", lambda: torch.func.hessian(f_scalar)(x))
    add("einsum", lambda: torch.einsum("ij,jk->ik", A, B))
    add("bmm", lambda: torch.bmm(X, X))
    add("matmul", lambda: A @ B)
    add("linalg.solve", lambda: torch.linalg.solve(sym, bvec))
    add("linalg.lu", lambda: torch.linalg.lu(A))
    add("linalg.cholesky", lambda: torch.linalg.cholesky(sym))
    add("linalg.svd", lambda: torch.linalg.svd(A))
    add("scatter_add",
        lambda: torch.zeros(64, dtype=dtype, device=d).scatter_add(0, idx, src))
    add("index_add",
        lambda: torch.zeros(64, dtype=dtype, device=d).index_add(0, idx, src))

    # torch.compile: availability + one compiled run (record, do not retry)
    has_compile = hasattr(torch, "compile")
    if not has_compile:
        ops["torch.compile"] = {"op": "torch.compile", "status": "NOT_AVAILABLE",
                                 "error": "torch.compile attribute missing",
                                 "timing": None, "out_device": None,
                                 "device_mismatch": False,
                                 "silent_cpu_fallback": False}
    else:
        def compiled():
            cf = torch.compile(lambda t: (t ** 2).sum(), fullgraph=False)
            return cf(x)
        add("torch.compile", compiled)
    return ops


def main():
    out_dir = os.environ.get("PROBE_OUT", "/out")
    os.makedirs(out_dir, exist_ok=True)

    # 0) hard gate: real SDAA or abort (no CPU masquerade)
    dev_info = bh.assert_sdaa_real(DEVICE)
    env = bh.env_baseline(DEVICE)
    env.update(dev_info)
    env["probe_device"] = DEVICE
    env["probe_started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        r = subprocess.run(["/opt/tecoai/bin/teco-smi"], capture_output=True,
                           text=True, timeout=60)
        smi = (r.stdout or "") + (r.stderr or "")
        smi = "\n".join(l for l in smi.splitlines()
                         if "Host IP" not in l)[:6000]
        env["teco_smi"] = smi
    except Exception as e:  # noqa: BLE001
        env["teco_smi_error"] = repr(e)[:300]
    env["dev_node_present"] = bool(
        [p for p in ("/dev/tcaicard0",) if os.path.exists(p)])

    out_path = os.path.join(out_dir, "sdaa_env_baseline.json")

    def _dump():
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)

    result = {"env": env, "ops": {}}
    _dump()  # env baseline persisted before any op work
    for dt, dname in ((torch.float64, "fp64"), (torch.float32, "fp32")):
        if not budget_left():
            result["ops"][dname] = {"status": "NOT_RUN",
                                     "error": "probe budget exhausted"}
            _dump()
            continue
        result["ops"][dname] = {
            "compute": compute_baseline(dt),
            "ops": op_matrix(dt),
        }
        _dump()

    result["probe_finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    result["probe_wall_s"] = round(time.time() - T0, 1)
    _dump()
    print(f"PROBE_DONE wall={result['probe_wall_s']}s -> {out_path}")


if __name__ == "__main__":
    main()
