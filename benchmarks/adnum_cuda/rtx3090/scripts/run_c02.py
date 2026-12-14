"""C02 — TensorFEM 协程大变形梁单元能量二阶 AD（PR #1540 + #1541）CUDA 基准适配器。

层级：
1. local_op (+ local_op_scalar)：批量独立 6-DOF 协程梁单元的二阶刚度矩阵 K = ∂²W/∂q² 与一阶内力 f = ∂W/∂q，
   完整覆盖 A0 / A1-orig / A1-opt / A1-opt-c / A2 / A3-orig / A3 / A4-rev / A4-fwd / A4-repo-* / A5。
2. assembly：n 单元悬臂梁在解析收敛构型下的全局内力与切线刚度组装。
3. solver：6 步均匀加载悬臂大变形 Newton 求解（与 examples/adnum_element_energy_benchmark.py 同参数、同收敛判据）。
"""
import argparse
import contextlib
import math
import os
import sys

import numpy as np
from scipy.integrate import simpson, solve_bvp
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402

CASE = "C02"
REPO = "TensorFEM"
SHA12 = "57ced3682405"
SRC_DIR = f"{REPO}-{SHA12}"

EA = 1.0e4
EI = 1.0
BEAM_LENGTH = 1.0
TIP_FORCE = 1.0
LOAD_STEPS = 6
MAX_ITERS = 40
TOL_FP64 = 1.0e-10
TOL_FP32 = 1.0e-4


def _gpu_lock(devices, lock_path="locks/gpu0"):
    if "cuda" not in devices:
        return contextlib.nullcontext()
    try:
        owner = int(open(os.path.join(lock_path, "owner")).read().split()[0])
        pid = os.getpid()
        while pid > 1:
            if pid == owner:
                return contextlib.nullcontext()
            raw = open(f"/proc/{pid}/stat").read()
            pid = int(raw[raw.rfind(")") + 2:].split()[1])
    except Exception:
        pass
    return ab.gpu_lock(devices)


def _beam_oracle(length=BEAM_LENGTH, ei=EI, tip_force=TIP_FORCE):
    s = np.linspace(0.0, length, 81)
    y0 = np.vstack((0.25 * s / length, 0.25 * (length - s)))

    def ode(sv, y):
        return np.vstack((y[1], -tip_force / ei * np.cos(y[0])))

    def bc(ya, yb):
        return np.array([ya[0], yb[1]])

    sol = solve_bvp(ode, bc, s, y0, tol=1e-10, max_nodes=4000)
    if not sol.success:
        raise RuntimeError(f"beam oracle failed: {sol.message}")
    fine = np.linspace(0.0, length, 2001)
    theta = sol.sol(fine)[0]
    return float(simpson(np.sin(theta), x=fine))


def _energy_batch(q, nodes, lengths):
    dx = (nodes[:, 2] - nodes[:, 0]) + q[:, 3] - q[:, 0]
    dy = (nodes[:, 3] - nodes[:, 1]) + q[:, 4] - q[:, 1]
    r = torch.sqrt(dx * dx + dy * dy)
    phi = torch.atan2(dy, dx)
    t1 = q[:, 2] - phi
    t2 = q[:, 5] - phi
    axial = (0.5 * EA) / lengths * (r - lengths).square()
    bending = (2.0 * EI) / lengths * (t1 * t1 + t2 * t2 + t1 * t2)
    return axial + bending


def _analytic_force_batch(q, nodes, lengths):
    dx = (nodes[:, 2] - nodes[:, 0]) + q[:, 3] - q[:, 0]
    dy = (nodes[:, 3] - nodes[:, 1]) + q[:, 4] - q[:, 1]
    r = torch.sqrt(dx * dx + dy * dy)
    inv_r = 1.0 / r
    nx = dx * inv_r
    ny = dy * inv_r
    phi = torch.atan2(dy, dx)
    t1 = q[:, 2] - phi
    t2 = q[:, 5] - phi

    ea_l = EA / lengths
    ei_l = EI / lengths
    fa = ea_l * (r - lengths)
    s0 = ei_l * (4.0 * t1 + 2.0 * t2)
    s1 = ei_l * (2.0 * t1 + 4.0 * t2)
    ssum_r = (s0 + s1) * inv_r

    fx = -fa * nx - ssum_r * ny
    fy = -fa * ny + ssum_r * nx
    return torch.stack((fx, fy, s0, -fx, -fy, s1), dim=-1)


def _analytic_force_tangent_opt(q, nodes, lengths):
    dx = (nodes[:, 2] - nodes[:, 0]) + q[:, 3] - q[:, 0]
    dy = (nodes[:, 3] - nodes[:, 1]) + q[:, 4] - q[:, 1]
    r = torch.sqrt(dx * dx + dy * dy)
    inv_r = 1.0 / r
    inv_r2 = inv_r * inv_r
    nx = dx * inv_r
    ny = dy * inv_r
    phi = torch.atan2(dy, dx)
    t1 = q[:, 2] - phi
    t2 = q[:, 5] - phi

    ea_l = EA / lengths
    ei_l = EI / lengths
    fa = ea_l * (r - lengths)
    s0 = ei_l * (4.0 * t1 + 2.0 * t2)
    s1 = ei_l * (2.0 * t1 + 4.0 * t2)
    ssum = s0 + s1
    ssum_r = ssum * inv_r

    fx = -fa * nx - ssum_r * ny
    fy = -fa * ny + ssum_r * nx
    force = torch.stack((fx, fy, s0, -fx, -fy, s1), dim=-1)

    z = torch.zeros_like(nx)
    g = torch.stack((-nx, -ny, z, nx, ny, z), dim=-1)
    a = torch.stack((ny * inv_r, -nx * inv_r, z, -ny * inv_r, nx * inv_r, z), dim=-1)

    c_aa = fa * r + 12.0 * ei_l
    c_ga = ssum * inv_r
    K = (
        ea_l[:, None, None] * (g[:, :, None] * g[:, None, :])
        + c_aa[:, None, None] * (a[:, :, None] * a[:, None, :])
        + c_ga[:, None, None] * (g[:, :, None] * a[:, None, :] + a[:, :, None] * g[:, None, :])
    )
    c6 = -6.0 * ei_l
    row_rot = c6[:, None] * a
    K[:, 2, :] = K[:, 2, :] + row_rot
    K[:, 5, :] = K[:, 5, :] + row_rot
    K[:, :, 2] = K[:, :, 2] + row_rot
    K[:, :, 5] = K[:, :, 5] + row_rot
    K[:, 2, 2] = K[:, 2, 2] + 4.0 * ei_l
    K[:, 5, 5] = K[:, 5, 5] + 4.0 * ei_l
    K[:, 2, 5] = K[:, 2, 5] + 2.0 * ei_l
    K[:, 5, 2] = K[:, 5, 2] + 2.0 * ei_l
    return force, K


def _analytic_tangent_opt(q, nodes, lengths):
    return _analytic_force_tangent_opt(q, nodes, lengths)[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--elements", type=int, nargs="+", default=[4, 8, 16, 32, 64])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfem.beam_large_deflection import (  # noqa: E402
        _assemble as repo_assemble,
        _element_scalar_energy,
        analytic_element_response,
        solve_corotational_beam,
    )
    from tensorfem.elastica_cantilever import FTOL, RFLOOR, XTOL, newton_converged  # noqa: E402
    from tensorfem.element_energy_ad import element_energy_response  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]

    def elem_energy_single(dof, nodes6, length0):
        return _element_scalar_energy(dof, nodes6, EA, EI, length0)

    grad_energy_single = torch.func.grad(elem_energy_single, argnums=0)
    legacy_hess_fn = torch.func.vmap(
        torch.func.jacrev(torch.func.jacrev(elem_energy_single, argnums=0), argnums=0),
        in_dims=(0, 0, 0),
    )

    def a1_orig_local(q, nodes, lengths):
        if q.device.type != "cpu" or q.dtype != torch.float64:
            raise ValueError("repo analytic_element_response requires CPU float64")
        _, k_np = analytic_element_response(
            nodes.detach().numpy(), q.detach().numpy(), EA, EI, lengths.detach().numpy()
        )
        return torch.from_numpy(k_np)

    def a3_orig_local(q, nodes, lengths):
        return legacy_hess_fn(q, nodes, lengths)

    def a4_repo_rev(q, nodes, lengths):
        return element_energy_response(elem_energy_single, q, nodes, lengths, mode="reverse")[2]

    def a4_repo_fwd(q, nodes, lengths):
        return element_energy_response(elem_energy_single, q, nodes, lengths, mode="forward")[2]

    def sample_local(B, dtype, device, seed):
        gen = torch.Generator().manual_seed(seed)
        q = 0.1 * torch.randn(B, 6, dtype=torch.float64, generator=gen)
        nodes = torch.tensor([0.0, 0.0, 1.0, 0.0], dtype=torch.float64).repeat(B, 1)
        lengths = torch.ones(B, dtype=torch.float64)
        return (q.to(device, dtype), nodes.to(device, dtype), lengths.to(device, dtype))

    oracle_tip_y = _beam_oracle()
    meta = {
        "case": CASE,
        "repo": REPO,
        "sha": SHA12,
        "pr": "#1540+#1541",
        "title": "协程大变形梁单元能量二阶 AD（TensorFEM）",
        "threads": n_threads,
        "sizes": args.sizes,
        "elements": args.elements,
        "devices": args.devices,
        "dtypes": args.dtypes,
        "physical_oracle": {"tip_y": oracle_tip_y},
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    def _make_ad_fk(mode):
        def fk(q, nodes, lengths):
            _, f, K = element_energy_response(elem_energy_single, q, nodes, lengths, mode=mode)
            return f, K
        return fk

    def _ad_fk_candidates():
        def rev_fk(q, nodes, lengths):
            _, f, K = element_energy_response(elem_energy_single, q, nodes, lengths, mode="reverse")
            return f, K

        def fwd_fk(q, nodes, lengths):
            _, f, K = element_energy_response(elem_energy_single, q, nodes, lengths, mode="forward")
            return f, K

        def nested_fk(mode):
            diff = torch.func.jacfwd if mode == "forward" else torch.func.jacrev
            grad_e = torch.func.grad(elem_energy_single, argnums=0)

            def f_and_k_single(dof, n6, l0):
                def f_aux(d):
                    f = grad_e(d, n6, l0)
                    return f, f
                K, f = diff(f_aux, has_aux=True)(dof)
                return f, K

            inner = torch.compile(f_and_k_single, dynamic=True, fullgraph=False)
            return torch.func.vmap(inner, in_dims=(0, 0, 0))

        return [
            ("compile(element_energy_response[forward])", fwd_fk, "outer"),
            ("compile(element_energy_response[reverse])", rev_fk, "outer"),
            ("vmap(compile(jacfwd(grad(W))))", nested_fk("forward"), "none"),
            ("vmap(compile(jacrev(grad(W))))", nested_fk("reverse"), "none"),
        ]

    def _beam_geom(n, dt, dev):
        n_nodes = n + 1
        x = torch.linspace(0.0, BEAM_LENGTH, n_nodes, dtype=torch.float64)
        coords = torch.stack((x, torch.zeros_like(x)), dim=1)
        conn = torch.stack((torch.arange(n, dtype=torch.long), torch.arange(1, n_nodes, dtype=torch.long)), dim=1)
        elem_nodes = torch.cat((coords[conn[:, 0]], coords[conn[:, 1]]), dim=1).to(dev, dt)
        lengths = torch.full((n,), BEAM_LENGTH / n, dtype=dt, device=dev)
        dof_index = torch.arange(3 * n_nodes, dtype=torch.long).reshape(n_nodes, 3)
        elem_dofs = dof_index[conn].reshape(n, 6).to(dev)
        free = torch.arange(3, 3 * n_nodes, dtype=torch.long, device=dev)
        tip_v = int(dof_index[-1, 1].item())
        return {
            "n_nodes": n_nodes,
            "n_dof": 3 * n_nodes,
            "coords_np": coords.numpy(),
            "conn_np": conn.numpy(),
            "elem_nodes_np": torch.cat((coords[conn[:, 0]], coords[conn[:, 1]]), dim=1).numpy(),
            "lengths_np": np.full(n, BEAM_LENGTH / n, dtype=np.float64),
            "elem_nodes": elem_nodes,
            "lengths": lengths,
            "elem_dofs": elem_dofs,
            "free": free,
            "tip_v": tip_v,
        }

    def solve_beam_device(geom, fk_fn, dt, dev):
        u = torch.zeros(geom["n_dof"], dtype=dt, device=dev)
        free = geom["free"]
        elem_dofs = geom["elem_dofs"]
        elem_nodes = geom["elem_nodes"]
        lengths = geom["lengths"]
        tol = TOL_FP64 if dt == torch.float64 else TOL_FP32
        xtol = XTOL if dt == torch.float64 else 1.0e-5
        rfloor = RFLOOR if dt == torch.float64 else 1.0e-3
        for step in range(1, LOAD_STEPS + 1):
            load = torch.zeros(geom["n_dof"], dtype=dt, device=dev)
            load[geom["tip_v"]] = TIP_FORCE * step / LOAD_STEPS
            force_norm = float(torch.linalg.vector_norm(load).item())
            scale = max(force_norm, 1.0)
            converged = False
            for _ in range(MAX_ITERS):
                q_e = u[elem_dofs]
                fe, ke = fk_fn(q_e, elem_nodes, lengths)
                f_int, k_tan = ab.dense_assemble(geom["n_dof"], elem_dofs, fe, ke)
                g_free = (f_int - load)[free]
                g_norm = float(torch.linalg.vector_norm(g_free).item())
                dof_norm = float(torch.linalg.vector_norm(u[free]).item())
                if not math.isfinite(g_norm):
                    raise RuntimeError(f"beam did not converge (nonfinite residual) at step {step}")
                if newton_converged(g_norm, 0.0, dof_norm, force_norm, ftol=tol * scale, xtol=xtol, rfloor=rfloor):
                    converged = True
                    break
                delta = torch.linalg.solve(k_tan[free][:, free], -g_free)
                upd_norm = float(torch.linalg.vector_norm(delta).item())
                if newton_converged(g_norm, upd_norm, dof_norm, force_norm, ftol=tol * scale, xtol=xtol, rfloor=rfloor):
                    converged = True
                    break
                u[free] = u[free] + delta
            if not converged:
                raise RuntimeError(f"beam did not converge in {MAX_ITERS} iterations at step {step}")
        return u

    with _gpu_lock(args.devices):
        # ---------- 1. 局部算子层 ----------
        ab.bench_local(
            rec,
            case=CASE,
            sample=sample_local,
            f_batch=_analytic_force_batch,
            a1_opt=_analytic_tangent_opt,
            a1_orig=a1_orig_local,
            a3_orig=a3_orig_local,
            f_single=grad_energy_single,
            scalar_fn=_energy_batch,
            scalar_grad_analytic=_analytic_force_batch,
            a5_custom={"A4-repo-rev": a4_repo_rev, "A4-repo-fwd": a4_repo_fwd},
            sizes=args.sizes,
            devices=args.devices,
            dtypes=dtypes,
            kind="local_op",
            seed=12,
            reps=args.reps,
            budget=45.0,
            max_single=45.0,
        )

        # ---------- 2. 组装层与完整求解器层 ----------
        fd_force_jac = ab.make_fd_jac(_analytic_force_batch)

        for n in args.elements:
            size_label = f"ne={n}(dof={3 * n})"
            sol_ref = solve_corotational_beam(
                n_elements=n, length=BEAM_LENGTH, ea=EA, ei=EI,
                tip_force=TIP_FORCE, load_steps=LOAD_STEPS,
                tolerance=TOL_FP64, max_iterations=MAX_ITERS,
                derivative_backend="analytic",
            )
            if not sol_ref.converged:
                raise RuntimeError(f"C02 reference solver did not converge for n={n}")
            oracle_rel = abs(sol_ref.tip_y - oracle_tip_y) / abs(oracle_tip_y)
            rec.meta.setdefault("physical_check", {})[f"ne={n}"] = {
                "tip_y": sol_ref.tip_y,
                "oracle_tip_y": oracle_tip_y,
                "rel_err_vs_oracle": oracle_rel,
                "iterations": sol_ref.iterations,
            }
            ab.log(f"C02 physical check ne={n}: tip_y={sol_ref.tip_y:.6f} oracle={oracle_tip_y:.6f} rel={oracle_rel:.3e}")

            g_cpu64 = _beam_geom(n, torch.float64, torch.device("cpu"))
            _, f_ref_np, k_ref_np = repo_assemble(
                g_cpu64["elem_nodes_np"], sol_ref.displacement, EA, EI,
                g_cpu64["conn_np"], g_cpu64["lengths_np"], derivative_backend="analytic",
            )
            ref_asm = (torch.from_numpy(f_ref_np), torch.from_numpy(k_ref_np))
            ref_u = torch.from_numpy(sol_ref.displacement.copy())

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    geom = _beam_geom(n, dt, dev)
                    u_ref_dev = ref_u.to(dev, dt)
                    q_probe = u_ref_dev[geom["elem_dofs"]]

                    # --- assembly ---
                    def asm_a1_orig():
                        if dev.type != "cpu" or dt != torch.float64:
                            raise ValueError("repo _assemble requires CPU float64")
                        _, fn, kn = repo_assemble(
                            geom["elem_nodes_np"], sol_ref.displacement, EA, EI,
                            geom["conn_np"], geom["lengths_np"], derivative_backend="analytic",
                        )
                        return torch.from_numpy(fn), torch.from_numpy(kn)

                    def asm_a3_orig():
                        if dev.type != "cpu" or dt != torch.float64:
                            raise ValueError("repo _assemble(legacy) requires CPU float64")
                        _, fn, kn = repo_assemble(
                            geom["elem_nodes_np"], sol_ref.displacement, EA, EI,
                            geom["conn_np"], geom["lengths_np"], derivative_backend="legacy",
                        )
                        return torch.from_numpy(fn), torch.from_numpy(kn)

                    def asm_with_fk(fk_fn):
                        def run():
                            fe, ke = fk_fn(u_ref_dev[geom["elem_dofs"]], geom["elem_nodes"], geom["lengths"])
                            return ab.dense_assemble(geom["n_dof"], geom["elem_dofs"], fe, ke)
                        return run

                    def fk_fd(q_e, en, ln):
                        return _analytic_force_batch(q_e, en, ln), fd_force_jac(q_e, en, ln)

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-orig", cls="analytic",
                        fn=asm_a1_orig, ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-opt", cls="analytic",
                        fn=asm_with_fk(_analytic_force_tangent_opt), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a1_fk_c = None
                    if dev.type == "cuda":
                        a1_fk_c, _lab, c_s, first = comp.get(
                            (dname, dt_name, "asm_a1_fk"),
                            [("torch.compile(analytic_fk)", _analytic_force_tangent_opt, "outer")],
                            (q_probe, geom["elem_nodes"], geom["lengths"]), dev,
                        )
                        if a1_fk_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A1-opt-c", cls="analytic",
                                fn=asm_with_fk(a1_fk_c), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s if first else None,
                            )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A2", cls="fd",
                        fn=asm_with_fk(fk_fd), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A3-orig", cls="ad",
                        fn=asm_a3_orig, ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    fk_rev = _make_ad_fk("reverse")
                    fk_fwd = _make_ad_fk("forward")
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-rev", cls="ad",
                        fn=asm_with_fk(fk_rev), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-fwd", cls="ad",
                        fn=asm_with_fk(fk_fwd), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a5_fk = None
                    if dev.type == "cuda":
                        a5_fk, a5_lab, c_s, first = comp.get(
                            (dname, dt_name, "asm_a5_fk"), _ad_fk_candidates(),
                            (q_probe, geom["elem_nodes"], geom["lengths"]), dev,
                        )
                        if a5_fk is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5", cls="ad",
                                fn=asm_with_fk(a5_fk), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s if first else None, extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

                    # --- solver ---
                    s_reps = min(args.reps, 7)

                    def solve_repo(backend):
                        def run():
                            if dev.type != "cpu" or dt != torch.float64:
                                raise ValueError(f"repo solve_corotational_beam({backend}) requires CPU float64")
                            sol = solve_corotational_beam(
                                n_elements=n, length=BEAM_LENGTH, ea=EA, ei=EI,
                                tip_force=TIP_FORCE, load_steps=LOAD_STEPS,
                                tolerance=TOL_FP64, max_iterations=MAX_ITERS,
                                derivative_backend=backend,
                            )
                            if not sol.converged:
                                raise RuntimeError(f"repo beam solver({backend}) did not converge")
                            return torch.from_numpy(sol.displacement)
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-orig", cls="analytic",
                        fn=solve_repo("analytic"), ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-opt", cls="analytic",
                        fn=lambda: solve_beam_device(geom, _analytic_force_tangent_opt, dt, dev),
                        ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda" and a1_fk_c is not None:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=n, method="A1-opt-c", cls="analytic",
                            fn=lambda: solve_beam_device(geom, a1_fk_c, dt, dev),
                            ref=ref_u, reps=s_reps, budget=60.0,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A2", cls="fd",
                        fn=lambda: solve_beam_device(geom, fk_fd, dt, dev),
                        ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A3-orig", cls="ad",
                        fn=solve_repo("legacy"), ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-rev", cls="ad",
                        fn=lambda: solve_beam_device(geom, fk_rev, dt, dev),
                        ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-fwd", cls="ad",
                        fn=lambda: solve_beam_device(geom, fk_fwd, dt, dev),
                        ref=ref_u, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda":
                        if a5_fk is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5", cls="ad",
                                fn=lambda: solve_beam_device(geom, a5_fk, dt, dev),
                                ref=ref_u, reps=s_reps, budget=60.0, extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

    repro = f"python scripts/run_c02.py --out results/{CASE}"
    notes = (
        "- 物理设置沿用 `examples/adnum_element_energy_benchmark.py`：协程大变形悬臂梁 "
        "`L=1, EA=1e4, EI=1, F_tip=1, load_steps=6`，并与 scipy `solve_bvp` 弹性线解析解对照。\n"
        "- `local_op`：单批次 `B` 个独立 6-DOF 梁单元的二阶切线刚度 `K=∂²W/∂q² (B,6,6)`（`seed=12`）。"
        "`A0` 为无 AD 解析内力，`A1-orig` 为原仓 numpy `analytic_element_response`（仅 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），"
        "`A1-opt` 为展开 `T^T H T` 后的纯张量闭式解析基线，`A2` 为对内力的向量化中心差分，"
        "`A3-orig` 为原仓 legacy `vmap(jacrev(jacrev(W)))`，`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd(grad(W)))`，"
        "`A4-repo-rev`/`A4-repo-fwd` 为原仓 `element_energy_response(mode=reverse/forward)`（单次 `has_aux` 同时取能量/力/刚度），"
        "`A5` 为 CUDA 上按候选回退的 `torch.compile` 编译二阶 AD 核。\n"
        "- `local_op_scalar`：标量应变能 `W(q)` 一阶正反向（`A0g`/`A1g-opt`/`A4g-rev`/`A5g-rev`）。\n"
        "- `assembly` 与 `solver`：`size` 为单元数 `ne`（自由自由度 `3*ne`，总自由度 `3*(ne+1)`），默认 5 档 `4/8/16/32/64`。"
        "原仓 `_assemble`/`solve_corotational_beam` 内部使用 numpy 组装与求解（仅 CPU FP64）；"
        "设备端求解器复现原仓 6 步加载与 `newton_converged(ftol=tol*scale, xtol, rfloor)` 双分支判据及 `max_iterations=40`，"
        "参考解取原仓 `analytic` 后端 CPU FP64 位移。\n"
        "- FP32 组：局部算子按框架 `TOL[fp32]` 验收；求解器因条件数与单精度舍入将容差放宽为 `tol=1e-4, rfloor=1e-3, xtol=1e-5`（仅作单精度对照，不替代 FP64 主线）。"
    )
    headline = ab.summarize(rec, args.out, repro_cmd=repro, title=meta["title"], notes=notes)
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
