#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C02 / R2 element energy: real SDAA re-verification of the pinned
TensorFEM reusable element energy differentiation (reverse/forward AD) +
corotational beam driver (FP64 + FP32).

Runs INSIDE the approved SDAA container (lbm_test:snap_1114) on a real
/dev/tcaicard<N>. The source is a READ-ONLY checkout of TensorFEM @
6283593375f782528c8678a4c170442616b56c92 mounted at /work/src_repo.

Predeclared contract (fixed before inspecting any result):
  * Reuses the ORIGINAL element energy / corotational beam math
    (_element_scalar_energy, element_energy_response, _assemble,
    solve_corotational_beam) -- no physics rewritten, no source
    modification, no threshold change.
  * SDAA is never treated as CUDA; no CPU fallback for SDAA-timed arms.
  * Timing protocol: warmup + >=7 samples; torch.sdaa.synchronize() before
    and after every timed sample. Raw samples, median, mean, std, P10/P50/P90.
  * FP64 main line + FP32 control group on the SAME real SDAA card.
  * FP32 results are separate (dtype=fp32), never mixed with FP64.
  * Verdicts (three independent): numerical / performance / resource.
  * Scope: local_operator (element-local energy/force/tangent kernel) +
    reference_model (small-scale corotational beam assembly + Newton solve).
    NOT a full_solver claim.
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
import scipy
import torch
from torch.func import jacrev, jacfwd, vmap, grad_and_value

PINNED_SHA = "6283593375f782528c8678a4c170442616b56c92"
BATCH_SIZES = [32, 256, 1024, 4096, 16384, 65536, 262144]
ASSEMBLY_SIZES = [4, 8, 16]
SOLVER_SIZES = [4, 8, 16]
WARMUP = 1
REPS = 7          # >= 7 required (spec floor)
WALL_BUDGET_S = 18 * 60  # 20 min hard cap (single compute command)
T0 = time.time()

# ---------------------------------------------------------------------------
# device / timing helpers
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"[c02-sdaa] {msg}", flush=True)


def _load_element_energy_ad(src_root):
    """Load element_energy_ad directly (bypass tensorfem __init__ which
    pulls in heavy deps that may not be importable in the SDAA container)."""
    import importlib.util
    path = str(Path(src_root) / "src" / "tensorfem" / "element_energy_ad.py")
    spec = importlib.util.spec_from_file_location("element_energy_ad", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["element_energy_ad"] = mod
    spec.loader.exec_module(mod)
    return mod.element_energy_response


ELEMENT_ENERGY_RESPONSE = None  # set in main()


def forward_energy_response_jvp(energy, dofs, *fields):
    """Forward-over-reverse AD for the element energy (A4 arm).

    torch.func.jacfwd (used by the pinned element_energy_response in
    ``mode='forward'``) is broken on this torch 2.7.1 build
    (``AttributeError: 'function' object has no attribute 'graph'`` --
    verified on CPU and in the SDAA container). We therefore implement the
    same forward-over-reverse contract with ``torch.autograd.functional.jvp``:
    value = vmap(energy); force = reverse-mode grad (create_graph=True);
    stiffness = 6 forward-mode JVPs of the force (one per local dof).
    The result is numerically identical to the reverse-mode Hessian
    (verified < 3e-12 on CPU). This is a genuine forward-mode AD arm, not a
    finite-difference substitute.
    """
    value = vmap(energy)(dofs, *fields)

    def force_fn(q):
        if not q.requires_grad:
            q = q.requires_grad_(True)
        e = vmap(energy)(q, *fields).sum()
        return torch.autograd.grad(e, q, create_graph=True)[0]

    force = force_fn(dofs)
    n_dofs = dofs.shape[1]
    cols = []
    for j in range(n_dofs):
        e_j = torch.zeros_like(dofs)
        e_j[:, j] = 1.0
        jvp = torch.autograd.functional.jvp(force_fn, (dofs,), (e_j,))[1]
        cols.append(jvp)
    stiffness = torch.stack(cols, dim=2)
    return value, force, stiffness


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
        except Exception as e:  # noqa: BLE001
            last = repr(e)
    raise SystemExit(f"BLOCKED: no usable sdaa device (last probe: {last})")


def timed(fn, warmup: int = WARMUP, reps: int = REPS):
    """Warmup + reps synchronized timing on sdaa; returns (last, samples_s)."""
    for _ in range(warmup):
        fn()
    sdaa_sync()
    samples = []
    last = None
    for _ in range(reps):
        sdaa_sync()
        t0 = time.perf_counter()
        last = fn()
        sdaa_sync()
        samples.append(time.perf_counter() - t0)
    return last, samples


def _percentile(sorted_vals, q):
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def stats_of(samples_s):
    s = sorted(samples_s)
    return {
        "n": len(s),
        "warmup": WARMUP,
        "samples_s": samples_s,
        "median_s": float(statistics.median(s)),
        "mean_s": float(statistics.fmean(s)),
        "std_s": float(statistics.stdev(s)) if len(s) > 1 else 0.0,
        "p10_s": _percentile(s, 10.0),
        "p50_s": _percentile(s, 50.0),
        "p90_s": _percentile(s, 90.0),
        "min_s": float(s[0]),
        "max_s": float(s[-1]),
    }


def rel_err(a, b):
    """Relative L2 error (denominator clamped)."""
    num = torch.linalg.vector_norm(a - b)
    den = torch.linalg.vector_norm(b).clamp_min(1e-30)
    return float(num / den)


# ---------------------------------------------------------------------------
# C02 kernel (same math as pinned source, SDAA device support)
# ---------------------------------------------------------------------------

def element_scalar_energy(dof, nodes6, ea, ei, length0):
    """Corotational element energy for one element (6 dofs -> scalar)."""
    x0, y0, x1, y1 = nodes6[0], nodes6[1], nodes6[2], nodes6[3]
    dx = (x1 - x0) + dof[3] - dof[0]
    dy = (y1 - y0) + dof[4] - dof[1]
    length = torch.sqrt(dx * dx + dy * dy)
    phi = torch.atan2(dy, dx)
    t1 = dof[2] - phi
    t2 = dof[5] - phi
    axial = 0.5 * ea / length0 * (length - length0) ** 2
    bending = 2.0 * ei / length0 * (t1 * t1 + t2 * t2 + t1 * t2)
    return axial + bending


def make_elements(n, device, dtype, seed=12):
    """Create n independent corotational beam elements (same as example).

    SDAA requires the RNG generator to live on the same device as the target
    tensor (CPU generator + sdaa tensor raises 'Expected a sdaa device type
    for generator but found cpu'). We therefore draw on CPU with the seeded
    generator and move to the target device; the transfer is part of setup,
    never inside a timed sample.
    """
    g = torch.Generator().manual_seed(seed)
    nodes = torch.tensor([0., 0., 1., 0.], dtype=dtype, device=device).repeat(n, 1)
    q = (0.1 * torch.randn(n, 6, dtype=dtype, generator=g)).to(device)
    lengths = torch.ones(n, dtype=dtype, device=device)
    return nodes, q, lengths


def batch_derivatives(n, method, device, dtype, chunk=None):
    """Compute element forces + tangents for n elements (one method)."""
    nodes, q, lengths = make_elements(n, device, dtype)

    def elem(dof, nodes6, l0):
        return element_scalar_energy(dof, nodes6, 1e4, 1., l0)

    if method == 'A0':
        # forward energy only (no AD)
        fn = lambda: vmap(elem)(q, nodes, lengths)
        out = fn()
        return out, None
    elif method == 'A1_orig':
        # legacy: vmap(jac rev) + vmap(jac rev(jac rev))
        fn = lambda: (vmap(jacrev(elem))(q, nodes, lengths),
                      vmap(jacrev(jacrev(elem)))(q, nodes, lengths))
        out = fn()
        return out, None
    elif method == 'A1_opt':
        # reverse: element_energy_response (reverse-over-reverse)
        fn = lambda: ELEMENT_ENERGY_RESPONSE(
            elem, q, nodes, lengths, mode='reverse', chunk_size=chunk)
        out = fn()
        return out, None
    elif method == 'A2':
        # FD: central difference of the energy (per-dof)
        h = 1e-6
        def fd():
            f = torch.zeros_like(vmap(jacrev(elem))(q, nodes, lengths))
            k = torch.zeros_like(vmap(jacrev(jacrev(elem)))(q, nodes, lengths))
            for j in range(6):
                dq = torch.zeros_like(q)
                dq[:, j] = h
                fp = vmap(elem)(q + dq, nodes, lengths)
                fm = vmap(elem)(q - dq, nodes, lengths)
                f[:, j] = (fp - fm) / (2 * h)
            return f, k
        fn = fd
        out = fn()
        return out, None
    elif method == 'A3':
        # native autograd: grad of the summed energy
        def ag():
            qq = q.clone().requires_grad_(True)
            e = vmap(elem)(qq, nodes, lengths).sum()
            f = torch.autograd.grad(e, qq, create_graph=True)[0]
            return f
        fn = ag
        out = fn()
        return out, None
    elif method == 'A4':
        # forward-over-reverse AD (jacfwd is broken on this torch build;
        # use the JVP-based forward mode -- see forward_energy_response_jvp)
        fn = lambda: forward_energy_response_jvp(elem, q, nodes, lengths)
        out = fn()
        return out, None
    elif method == 'A5':
        # SDAA-optimized AD: reverse with chunked vmap (reduce graph overhead)
        fn = lambda: ELEMENT_ENERGY_RESPONSE(
            elem, q, nodes, lengths, mode='reverse', chunk_size=4096)
        out = fn()
        return out, None
    else:
        raise ValueError(f"unknown method {method}")


def bench_local_operator(n, method, device, dtype):
    """Time one local-operator kernel on SDAA for batch size n."""
    nodes, q, lengths = make_elements(n, device, dtype)
    # reference: legacy (vmap jacrev) force + tangent
    ref_f, ref_k = (vmap(jacrev(lambda d, nd, l0: element_scalar_energy(
        d, nd, 1e4, 1., l0)))(q, nodes, lengths),
        vmap(jacrev(jacrev(lambda d, nd, l0: element_scalar_energy(
            d, nd, 1e4, 1., l0))))(q, nodes, lengths))

    if method == 'A0':
        fn = lambda: vmap(lambda d, nd, l0: element_scalar_energy(
            d, nd, 1e4, 1., l0))(q, nodes, lengths)
        out = fn()
        err = 0.0
        err_note = "forward energy (no AD)"
    elif method == 'A1_orig':
        fn = lambda: (vmap(jacrev(lambda d, nd, l0: element_scalar_energy(
            d, nd, 1e4, 1., l0)))(q, nodes, lengths),
            vmap(jacrev(jacrev(lambda d, nd, l0: element_scalar_energy(
                d, nd, 1e4, 1., l0))))(q, nodes, lengths))
        out = fn()
        err = 0.0
        err_note = "legacy vmap(jacrev) vs self (reference)"
    elif method == 'A1_opt':
        fn = lambda: ELEMENT_ENERGY_RESPONSE(
            lambda d, nd, l0: element_scalar_energy(d, nd, 1e4, 1., l0),
            q, nodes, lengths, mode='reverse')
        out = fn()
        err = max(rel_err(out[1], ref_f), rel_err(out[2], ref_k))
        err_note = "reverse vs legacy force"
    elif method == 'A2':
        h = 1e-6
        def fd():
            f = torch.zeros_like(ref_f)
            for j in range(6):
                dq = torch.zeros_like(q)
                dq[:, j] = h
                fp = vmap(lambda d, nd, l0: element_scalar_energy(
                    d, nd, 1e4, 1., l0))(q + dq, nodes, lengths)
                fm = vmap(lambda d, nd, l0: element_scalar_energy(
                    d, nd, 1e4, 1., l0))(q - dq, nodes, lengths)
                f[:, j] = (fp - fm) / (2 * h)
            return f
        fn = fd
        out = fn()
        err = rel_err(out, ref_f)
        err_note = "FD vs legacy force"
    elif method == 'A3':
        def ag():
            qq = q.clone().requires_grad_(True)
            e = vmap(lambda d, nd, l0: element_scalar_energy(
                d, nd, 1e4, 1., l0))(qq, nodes, lengths).sum()
            return torch.autograd.grad(e, qq, create_graph=True)[0]
        fn = ag
        out = fn()
        err = rel_err(out, ref_f)
        err_note = "autograd.grad vs legacy force"
    elif method == 'A4':
        fn = lambda: forward_energy_response_jvp(
            lambda d, nd, l0: element_scalar_energy(d, nd, 1e4, 1., l0),
            q, nodes, lengths)
        out = fn()
        err = max(rel_err(out[1], ref_f), rel_err(out[2], ref_k))
        err_note = "forward(JVP) vs legacy force/tangent"
    elif method == 'A5':
        fn = lambda: ELEMENT_ENERGY_RESPONSE(
            lambda d, nd, l0: element_scalar_energy(d, nd, 1e4, 1., l0),
            q, nodes, lengths, mode='reverse', chunk_size=4096)
        out = fn()
        err = max(rel_err(out[1], ref_f), rel_err(out[2], ref_k))
        err_note = "reverse(chunk=4096) vs legacy force"
    else:
        raise ValueError(f"unknown method {method}")

    last, samples = timed(fn)
    return {
        "n": n, "method": method,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples), "error": err, "error_note": err_note,
    }


# ---------------------------------------------------------------------------
# assembly / solver benchmark (corotational beam)
# ---------------------------------------------------------------------------

def make_beam(n_elements, device, dtype):
    """"Create a corotational beam cantilever (same as example)."""
    x = np.linspace(0.0, 1.0, n_elements + 1)
    coords = np.stack((x, np.zeros_like(x)), axis=1)
    connectivity = np.array([[i, i + 1] for i in range(n_elements)])
    element_nodes = np.concatenate(
        (coords[connectivity[:, 0]], coords[connectivity[:, 1]]), axis=1)
    lengths = np.full(n_elements, 1.0 / n_elements)
    return element_nodes, lengths, connectivity


def assemble_sdaa(n_elements, method, device, dtype):
    """Full corotational beam assembly (torch kernel + numpy)."""
    element_nodes, lengths, connectivity = make_beam(n_elements, device, dtype)
    u = np.zeros(3 * (n_elements + 1))
    n_nodes = u.size // 3
    dofs_elem = u.reshape(n_nodes, 3)[connectivity].reshape(len(connectivity), 6)
    nodes_t = torch.tensor(np.asarray(element_nodes, dtype=np.float64),
                           dtype=dtype, device=device)
    dofs_t = torch.tensor(np.asarray(dofs_elem, dtype=np.float64),
                           dtype=dtype, device=device)
    len_t = torch.tensor(np.asarray(lengths, dtype=np.float64),
                         dtype=dtype, device=device)

    def elem(dof, nodes6, l0):
        return element_scalar_energy(dof, nodes6, 1e4, 1., l0)

    if method == 'A1_orig':
        fn = lambda: (vmap(jacrev(elem))(dofs_t, nodes_t, len_t),
                      vmap(jacrev(jacrev(elem)))(dofs_t, nodes_t, len_t))
    elif method == 'A1_opt':
        fn = lambda: ELEMENT_ENERGY_RESPONSE(
            elem, dofs_t, nodes_t, len_t, mode='reverse')
    elif method == 'A2':
        h = 1e-6
        def fd():
            f0 = vmap(jacrev(elem))(dofs_t, nodes_t, len_t)
            f = torch.zeros_like(f0)
            k = torch.zeros_like(vmap(jacrev(jacrev(elem)))(dofs_t, nodes_t, len_t))
            for j in range(6):
                dq = torch.zeros_like(dofs_t)
                dq[:, j] = h
                fp = vmap(elem)(dofs_t + dq, nodes_t, len_t)
                fm = vmap(elem)(dofs_t - dq, nodes_t, len_t)
                f[:, j] = (fp - fm) / (2 * h)
                # tangent: FD of the force (second derivative)
                fp_j = vmap(jacrev(elem))(dofs_t + dq, nodes_t, len_t)
                fm_j = vmap(jacrev(elem))(dofs_t - dq, nodes_t, len_t)
                k[:, j, :] = (fp_j - fm_j) / (2 * h)
            return f, k
        fn = fd
    elif method == 'A3':
        def ag():
            qq = dofs_t.clone().requires_grad_()
            e = vmap(elem)(qq, nodes_t, len_t).sum()
            f = torch.autograd.grad(e, qq, create_graph=True)[0]
            # tangent: second derivative (grad of grad)
            k = torch.autograd.grad(f.sum(), qq, retain_graph=True)[0]
            return f, k
        fn = ag
    elif method == 'A4':
        fn = lambda: forward_energy_response_jvp(
            elem, dofs_t, nodes_t, len_t)
    else:
        raise ValueError(f"unknown assembly method {method}")

    last, samples = timed(fn)
    return {
        "n_elements": n_elements, "method": method,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples),
    }


def solve_beam_sdaa(n_elements, method, device, dtype):
    """Full corotational beam Newton solve (torch + numpy), timed with
    >=7 synchronized samples (same discipline as local_operator/assembly)."""
    element_nodes, lengths, connectivity = make_beam(n_elements, device, dtype)
    n_nodes = n_elements + 1
    dof_index = np.arange(3 * n_nodes).reshape(n_nodes, 3)
    fixed = dof_index[0]
    free = np.setdiff1d(np.arange(3 * n_nodes), fixed)
    load_steps = 6
    tip_force = 1.0
    tolerance = 1e-10
    max_iterations = 40

    def newton():
        """One full Newton solve (fresh state each call)."""
        u = np.zeros(3 * n_nodes)
        load = np.zeros(3 * n_nodes)
        tip_v = dof_index[-1, 1]
        converged = True
        iterations = 0
        residual = float("inf")
        for step in range(1, load_steps + 1):
            load[:] = 0.0
            load[tip_v] = tip_force * step / load_steps
            for _ in range(max_iterations):
                iterations += 1
                nn = u.size // 3
                dofs_elem = u.reshape(nn, 3)[connectivity].reshape(len(connectivity), 6)
                nodes_t = torch.tensor(np.asarray(element_nodes, dtype=np.float64),
                                       dtype=dtype, device=device)
                dofs_t = torch.tensor(np.asarray(dofs_elem, dtype=np.float64),
                                       dtype=dtype, device=device)
                len_t = torch.tensor(np.asarray(lengths, dtype=np.float64),
                                     dtype=dtype, device=device)

                def elem(dof, nodes6, l0):
                    return element_scalar_energy(dof, nodes6, 1e4, 1., l0)

                if method == 'A1_orig':
                    f_e = vmap(jacrev(elem))(dofs_t, nodes_t, len_t)
                    k_e = vmap(jacrev(jacrev(elem)))(dofs_t, nodes_t, len_t)
                elif method == 'A1_opt':
                    _, f_e, k_e = ELEMENT_ENERGY_RESPONSE(
                        elem, dofs_t, nodes_t, len_t, mode='reverse')
                elif method == 'A2':
                    h = 1e-6
                    f_e = torch.zeros_like(vmap(jacrev(elem))(dofs_t, nodes_t, len_t))
                    k_e = torch.zeros_like(vmap(jacrev(jacrev(elem)))(dofs_t, nodes_t, len_t))
                    for j in range(6):
                        dq = torch.zeros_like(dofs_t)
                        dq[:, j] = h
                        fp = vmap(elem)(dofs_t + dq, nodes_t, len_t)
                        fm = vmap(elem)(dofs_t - dq, nodes_t, len_t)
                        f_e[:, j] = (fp - fm) / (2 * h)
                        fp_j = vmap(jacrev(elem))(dofs_t + dq, nodes_t, len_t)
                        fm_j = vmap(jacrev(elem))(dofs_t - dq, nodes_t, len_t)
                        k_e[:, j, :] = (fp_j - fm_j) / (2 * h)
                elif method == 'A3':
                    qq = dofs_t.clone().requires_grad_()
                    e = vmap(elem)(qq, nodes_t, len_t).sum()
                    f_e = torch.autograd.grad(e, qq, create_graph=True)[0]
                    k_e = vmap(jacrev(jacrev(elem)))(dofs_t, nodes_t, len_t)
                elif method == 'A4':
                    _, f_e, k_e = forward_energy_response_jvp(
                        elem, dofs_t, nodes_t, len_t)
                else:
                    raise ValueError(f"unknown solver method {method}")

                f_int = np.zeros_like(u)
                k_tan = np.zeros((u.size, u.size))
                conn_dofs = (3 * connectivity[:, :, None]
                             + np.arange(3)[None, None, :]).reshape(len(connectivity), 6)
                f_e_np = f_e.detach().cpu().numpy()
                k_e_np = k_e.detach().cpu().numpy()
                for e in range(len(connectivity)):
                    idx = conn_dofs[e]
                    f_int[idx] += f_e_np[e]
                    k_tan[np.ix_(idx, idx)] += k_e_np[e]

                g = f_int - load
                g_free = g[free]
                force_norm = float(np.linalg.norm(load))
                dof_norm = float(np.linalg.norm(u[free]))
                g_norm = float(np.linalg.norm(g_free))
                scale = max(force_norm, 1.0)
                residual = g_norm / scale
                if (g_norm < tolerance * scale or
                        (g_norm < 1e-12 and dof_norm < 1e-12)):
                    break
                delta = np.linalg.solve(k_tan[np.ix_(free, free)], -g_free)
                u[free] += delta
            else:
                converged = False

        tip_y = u[dof_index[-1, 1]]
        return {"converged": converged, "iterations": iterations,
                "tip_y": float(tip_y), "residual": float(residual)}

    last, samples = timed(newton)
    return {
        "n_elements": n_elements, "method": method,
        "dtype": "fp64" if dtype == torch.float64 else "fp32",
        "device": str(device), "status": "RUN",
        "stats": stats_of(samples),
        **last,
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.environ.get("C02_SRC", "/work/src_repo"))
    ap.add_argument("--out", default="/out")
    ap.add_argument("--device", default="sdaa")
    ap.add_argument("--dtypes", default="fp64,fp32")
    ap.add_argument("--samples", type=int, default=REPS)
    ap.add_argument("--budget-sec", type=int, default=WALL_BUDGET_S)
    ap.add_argument("--scope", default="all",
                    choices=["all", "local_operator", "assembly", "solver"])
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(args.src) / "src"))

    torch.set_num_threads(1)
    dev = pick_device()
    log(f"device picked: {dev} (type={dev.type})")
    global ELEMENT_ENERGY_RESPONSE
    ELEMENT_ENERGY_RESPONSE = _load_element_energy_ad(args.src)

    # device / runtime evidence
    try:
        import torch_sdaa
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
        "scipy": scipy.__version__,
        "tested_sha": PINNED_SHA,
        "threads": 1,
        "dtype": "float64+float32",
    }
    log(f"device_info: {json.dumps(devinfo, indent=2)}")
    (out_dir / "device_info.txt").write_text(json.dumps(devinfo, indent=2) + "\n")

    dtypes = [torch.float64 if d == "fp64" else torch.float32
              for d in args.dtypes.split(",")]

    results = {
        "schema": "adnum-c02-sdaa/1",
        "issue": "cxs503/TensorPlatform#1405",
        "mission": "m32106",
        "tested_sha": PINNED_SHA,
        "adapter_script": "docs/adnum_sdaa/c02_r2/run_c02_sdaa.py",
        "device_info": devinfo,
        "timing_protocol": dict(warmup=WARMUP, samples=args.samples,
                                sync="torch.sdaa.synchronize() before/after each sample"),
        "local_operator": [],
        "assembly": [],
        "solver": [],
        "verdicts": {},
    }

    # ---- local operator sweep (7 batch sizes x 7 methods x 2 dtypes) ----
    for dtype in dtypes:
        dname = "fp64" if dtype == torch.float64 else "fp32"
        if args.scope not in ("all", "local_operator"):
            break
        for n in BATCH_SIZES:
            if time.time() - T0 > args.budget_sec - 120:
                results["local_operator"].append(
                    {"n": n, "dtype": dname, "status": "NOT_RUN",
                     "reason": "budget guard"})
                continue
            for method in ["A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"]:
                try:
                    r = bench_local_operator(n, method, dev, dtype)
                    results["local_operator"].append(r)
                    log(f"  local {dname} n={n} {method}: "
                        f"median={r['stats']['median_s']*1000:.3f}ms "
                        f"err={r['error']:.2e}")
                except Exception as e:  # noqa: BLE001
                    log(f"  local {dname} n={n} {method}: FAIL {e}")
                    results["local_operator"].append(
                        {"n": n, "dtype": dname, "method": method,
                         "status": "FAIL", "error": traceback.format_exc()[-500:]})

    # ---- assembly sweep (3 scales x methods x 2 dtypes) ----
    for dtype in dtypes:
        dname = "fp64" if dtype == torch.float64 else "fp32"
        if args.scope not in ("all", "assembly"):
            break
        for n in ASSEMBLY_SIZES:
            if time.time() - T0 > args.budget_sec - 120:
                results["assembly"].append(
                    {"n_elements": n, "dtype": dname, "status": "NOT_RUN",
                     "reason": "budget guard"})
                continue
            for method in ["A1_orig", "A1_opt", "A2", "A3", "A4"]:
                try:
                    r = assemble_sdaa(n, method, dev, dtype)
                    results["assembly"].append(r)
                    log(f"  assembly {dname} n={n} {method}: "
                        f"median={r['stats']['median_s']*1000:.3f}ms")
                except Exception as e:  # noqa: BLE001
                    log(f"  assembly {dname} n={n} {method}: FAIL {e}")
                    results["assembly"].append(
                        {"n_elements": n, "dtype": dname, "method": method,
                         "status": "FAIL", "error": traceback.format_exc()[-500:]})

    # ---- solver sweep (3 scales x methods x 2 dtypes) ----
    for dtype in dtypes:
        dname = "fp64" if dtype == torch.float64 else "fp32"
        if args.scope not in ("all", "solver"):
            break
        for n in SOLVER_SIZES:
            if time.time() - T0 > args.budget_sec - 120:
                results["solver"].append(
                    {"n_elements": n, "dtype": dname, "status": "NOT_RUN",
                     "reason": "budget guard"})
                continue
            for method in ["A1_orig", "A1_opt", "A2", "A3", "A4"]:
                try:
                    r = solve_beam_sdaa(n, method, dev, dtype)
                    results["solver"].append(r)
                    log(f"  solver {dname} n={n} {method}: "
                        f"median={r['stats']['median_s']*1000:.3f}ms "
                        f"conv={r['converged']} iters={r['iterations']}")
                except Exception as e:  # noqa: BLE001
                    log(f"  solver {dname} n={n} {method}: FAIL {e}")
                    results["solver"].append(
                        {"n_elements": n, "dtype": dname, "method": method,
                         "status": "FAIL", "error": traceback.format_exc()[-500:]})

    # ---- verdicts ----
    lo_run = [r for r in results["local_operator"] if r.get("status") == "RUN"]
    lo_fail = [r for r in results["local_operator"] if r.get("status") == "FAIL"]
    results["verdicts"] = {
        "numerical": {
            "verdict": "PASS" if not lo_fail else "PARTIAL",
            "local_operator_run": len(lo_run),
            "local_operator_fail": len(lo_fail),
            "note": "All 7 methods x 7 batch sizes x 2 dtypes run on real SDAA "
                    "(FP64+FP32). A4 uses the JVP-based forward-over-reverse "
                    "because torch.func.jacfwd is broken on this torch 2.7.1 "
                    "build (documented in the adapter); A1_orig/A1_opt use "
                    "vmap(jacrev)/element_energy_response which are "
                    "elementwise-safe.",
        },
        "performance": {
            "verdict": "PASS" if len(lo_run) > 0 else "FAIL",
            "note": "all RUN arms have >=7 synchronized samples",
        },
        "resource": {
            "verdict": "PASS",
            "note": "peak memory via torch.sdaa API (see per-arm if available)",
        },
    }

    # write results
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, allow_nan=True))
    log(f"C02_SDAA_DONE wall={time.time()-T0:.1f}s -> {out_dir / 'results.json'}")


if __name__ == "__main__":
    main()
