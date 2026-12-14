"""C19 — TensorFEM 一维热力耦合非线性单元与全耦合求解 AD（PR #1544）CUDA 基准适配器。

层级：
1. local_op (+ local_op_scalar)：批量 4-DOF 热力耦合单元 [u0,u1,θ0,θ1] 的 4×4 非对称雅可比 ∂r/∂q，
   完整覆盖 A0 / A1-orig / A1-opt / A1-opt-c / A2 / A3-orig / A3 / A4-rev / A4-fwd / A5；
   local_op_scalar 采用力学热弹性应变能 W_mech(u,θ) 测一阶正反向开销比。
2. assembly：一维热力耦合杆全局残差与雅可比矩阵组装（按单元数 n 扫档）。
3. solver：8 步制造解全耦合隐式时间步进（沿用 examples/adnum_c19.py 参数、制造载荷与线搜索收敛判据）。
"""
import argparse
import contextlib
import math
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402

CASE = "C19"
REPO = "TensorFEM"
SHA12 = "67245e91722d"
SRC_DIR = f"{REPO}-{SHA12}"

DT_LOCAL = 0.01
STEPS = 8
FINAL_T = 0.1
DT_SOLVE = FINAL_T / STEPS
MAX_ITERS = 30
LINE_SEARCH = 12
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


def _exact_solution(x, t, mat):
    a = 0.2 * (1.0 - t)
    w = 2.0 * math.pi
    return torch.cat((mat.expansion * a / w * (1.0 - torch.cos(w * x)), a * torch.sin(w * x)))


def _initial_state(model):
    z = _exact_solution(model.nodes, 0.0, model.mat)
    t = z[model.n:]
    avg = 0.5 * (t[1:] + t[:-1])
    du = model.mat.expansion * model.h * (avg - (model.h * avg).sum() / model.h.sum())
    z[:model.n] = torch.cat((z.new_zeros(1), du.cumsum(0)))
    z[[0, model.n - 1, model.n, 2 * model.n - 1]] = 0.0
    return z


def _manufactured_load(model, t):
    m = model.mat
    a = 0.2 * (1.0 - t)
    w = 2.0 * math.pi
    points, weights = np.polynomial.legendre.leggauss(8)
    nmat = model.nodes.new_tensor(np.stack(((1.0 - points) / 2.0, (1.0 + points) / 2.0), 1))
    x = model.nodes[model.conn] @ nmat.T
    theta = a * torch.sin(w * x)
    tx = a * w * torch.cos(w * x)
    theta_t = -0.2 * torch.sin(w * x)
    k = m.conductivity * (1.0 + m.nonlinearity * theta.square())
    q = (
        (m.heat_capacity + m.reference_temperature * m.young * m.expansion ** 2) * theta_t
        + k * (w * w) * theta
        - 2.0 * m.conductivity * m.nonlinearity * theta * tx.square()
    )
    local = (q * model.nodes.new_tensor(weights)) @ nmat * model.h[:, None] / 2.0
    heat = torch.zeros_like(model.nodes).index_add(0, model.conn.flatten(), local.flatten())
    return torch.cat((torch.zeros_like(heat), heat))


def _make_analytic_jac_opt(mat, dt_val):
    inv_sqrt3 = 1.0 / math.sqrt(3.0)
    cp = 0.5 * (1.0 + inv_sqrt3)
    cm = 0.5 * (1.0 - inv_sqrt3)
    young = float(mat.young)
    beta = float(mat.beta)
    c_ut = 0.5 * beta
    c_tu = 0.5 * beta * float(mat.reference_temperature) / float(dt_val)
    c_cap_diag = (1.0 / 3.0) * float(mat.heat_capacity) / float(dt_val)
    c_cap_off = (1.0 / 6.0) * float(mat.heat_capacity) / float(dt_val)
    cond = float(mat.conductivity)
    nonlin = float(mat.nonlinearity)
    c_dk = cond * nonlin

    def jac_opt(q, old, h):
        inv_h = 1.0 / h
        t0 = q[:, 2]
        t1 = q[:, 3]
        th0 = cp * t0 + cm * t1
        th1 = cm * t0 + cp * t1
        tx = (t1 - t0) * inv_h
        k_half = 0.5 * cond * (2.0 + nonlin * (th0 * th0 + th1 * th1)) * inv_h

        g0 = c_dk * tx * ((2.0 / 3.0) * t0 + (1.0 / 3.0) * t1)
        g1 = c_dk * tx * ((1.0 / 3.0) * t0 + (2.0 / 3.0) * t1)

        k_uu = young * inv_h
        k_ut = torch.full_like(h, c_ut)
        k_tu = torch.full_like(h, c_tu)

        c_d = c_cap_diag * h
        c_o = c_cap_off * h
        k22 = c_d + k_half - g0
        k23 = c_o - k_half - g1
        k32 = c_o - k_half + g0
        k33 = c_d + k_half + g1

        r0 = torch.stack((k_uu, -k_uu, k_ut, k_ut), dim=-1)
        r1 = torch.stack((-k_uu, k_uu, -k_ut, -k_ut), dim=-1)
        r2 = torch.stack((-k_tu, k_tu, k22, k23), dim=-1)
        r3 = torch.stack((-k_tu, k_tu, k32, k33), dim=-1)
        return torch.stack((r0, r1, r2, r3), dim=-2)

    return jac_opt


def _make_mech_energy_and_grad(mat):
    young = float(mat.young)
    beta = float(mat.beta)

    def energy(q, old, h):
        eps = (q[:, 1] - q[:, 0]) / h
        t_mean = 0.5 * (q[:, 2] + q[:, 3])
        return h * (0.5 * young * eps * eps - beta * t_mean * eps)

    def grad_analytic(q, old, h):
        eps = (q[:, 1] - q[:, 0]) / h
        t_mean = 0.5 * (q[:, 2] + q[:, 3])
        s = young * eps - beta * t_mean
        gt = -0.5 * h * beta * eps
        return torch.stack((-s, s, gt, gt), dim=-1)

    return energy, grad_analytic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--cells", type=int, nargs="+", default=[16, 32, 64, 128, 256])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfem.coupled_thermoelastic_line import (  # noqa: E402
        Material,
        ThermoelasticLine,
        element_jacobian,
        element_residual,
    )

    mat = Material()
    dtypes = [ab.NAME_DT[d] for d in args.dtypes]

    def sample_local(B, dtype, device, seed):
        gen = torch.Generator().manual_seed(seed)
        q = 0.02 * torch.randn(B, 4, dtype=torch.float64, generator=gen)
        old = 0.9 * q
        h = torch.full((B,), 1.0 / 64.0, dtype=torch.float64)
        return (q.to(device, dtype), old.to(device, dtype), h.to(device, dtype))

    def f_batch_local(q, old, h):
        return element_residual(q, old, h, mat, DT_LOCAL)

    def f_single_local(q, old, h):
        return element_residual(q, old, h, mat, DT_LOCAL)

    def a1_orig_local(q, old, h):
        return element_jacobian(q, old, h, mat, DT_LOCAL, backend="analytic")

    def a3_orig_local(q, old, h):
        return element_jacobian(q, old, h, mat, DT_LOCAL, backend="ad")

    a1_opt_local = _make_analytic_jac_opt(mat, DT_LOCAL)
    scalar_fn, scalar_grad = _make_mech_energy_and_grad(mat)

    meta = {
        "case": CASE,
        "repo": REPO,
        "sha": SHA12,
        "pr": "#1544",
        "title": "一维热力耦合非线性单元与全耦合求解 AD（TensorFEM）",
        "threads": n_threads,
        "sizes": args.sizes,
        "cells": args.cells,
        "devices": args.devices,
        "dtypes": args.dtypes,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    def f_res_solve(q, old, h):
        return element_residual(q, old, h, mat, DT_SOLVE)

    a1_opt_solve = _make_analytic_jac_opt(mat, DT_SOLVE)
    fd_solve_jac = ab.make_fd_jac(f_res_solve)
    a4_rev_solve = ab.make_a4(f_res_solve, mode="rev")
    a4_fwd_solve = ab.make_a4(f_res_solve, mode="fwd")
    a4_nested_solve = {
        "fwd": ab.make_a4(f_res_solve, mode="fwd", compile_inner=True),
        "rev": ab.make_a4(f_res_solve, mode="rev", compile_inner=True),
    }

    def _solve_trajectory_device(n_dof, n_nodes, dofs, free, h_dev, z0_dev, loads_dev, jac_fn, dt, dev):
        tol = TOL_FP64 if dt == torch.float64 else TOL_FP32
        z = z0_dev.clone()
        t_ref = float(mat.reference_temperature)
        for load in loads_dev:
            old = z
            q = old.clone()
            old_e = old[dofs]
            converged = False
            for it in range(MAX_ITERS + 1):
                re = f_res_solve(q[dofs], old_e, h_dev)
                r = ab.dense_assemble(n_dof, dofs, re) - load
                rn = float(r[free].abs().max().item())
                if math.isfinite(rn) and rn <= tol:
                    converged = True
                    break
                if it == MAX_ITERS or not math.isfinite(rn):
                    break
                ke = jac_fn(q[dofs], old_e, h_dev)
                _, J = ab.dense_assemble(n_dof, dofs, re, ke)
                d = torch.linalg.solve(J[free][:, free], -r[free])
                if not bool(torch.isfinite(d).all().item()):
                    raise RuntimeError("monolithic linear correction failed — did not converge")
                accepted = False
                for ls in range(LINE_SEARCH):
                    trial = q.clone()
                    trial[free] = trial[free] + (0.5 ** ls) * d
                    if bool((t_ref + trial[n_nodes:] > 0.0).all().item()):
                        rt = ab.dense_assemble(n_dof, dofs, f_res_solve(trial[dofs], old_e, h_dev)) - load
                        if float(rt[free].abs().max().item()) < rn:
                            q = trial
                            accepted = True
                            break
                if not accepted:
                    raise RuntimeError("monolithic Newton line search failed — did not converge")
            if not converged:
                raise RuntimeError(f"monolithic did not converge in {MAX_ITERS} iterations")
            z = q
        return z

    with _gpu_lock(args.devices):
        # ---------- 1. 局部算子层 ----------
        ab.bench_local(
            rec,
            case=CASE,
            sample=sample_local,
            f_batch=f_batch_local,
            a1_opt=a1_opt_local,
            a1_orig=a1_orig_local,
            a3_orig=a3_orig_local,
            f_single=f_single_local,
            scalar_fn=scalar_fn,
            scalar_grad_analytic=scalar_grad,
            sizes=args.sizes,
            devices=args.devices,
            dtypes=dtypes,
            kind="local_op",
            seed=42,
            reps=args.reps,
            budget=45.0,
            max_single=45.0,
        )

        # ---------- 2. 组装层与完整求解器层 ----------
        for n in args.cells:
            size_label = f"nc={n}(dof={2 * (n + 1)})"
            nodes64 = torch.linspace(0.0, 1.0, n + 1, dtype=torch.float64)
            model = ThermoelasticLine(nodes64, mat)
            z0 = _initial_state(model)
            loads64 = [_manufactured_load(model, i * DT_SOLVE) for i in range(1, STEPS + 1)]

            # CPU FP64 解析参考轨迹与物理自检
            z_cur = z0.clone()
            max_bal = 0.0
            total_iters = 0
            for ld in loads64:
                z_next, info = model.step(z_cur, DT_SOLVE, ld, backend="analytic", coupling="monolithic",
                                          tol=TOL_FP64, max_iterations=MAX_ITERS)
                bal = model.energy_balance(z_next, z_cur, DT_SOLVE, ld)
                scale = max(abs(bal["change"]), bal["numerical_dissipation"], bal["conduction"], abs(bal["work"]), 1e-16)
                max_bal = max(max_bal, abs(bal["defect"]) / scale)
                total_iters += info["iterations"]
                z_cur = z_next
            ref_final = z_cur.clone()
            exact_end = _exact_solution(model.nodes, FINAL_T, mat)
            u_err = float(torch.linalg.vector_norm(ref_final[:model.n] - exact_end[:model.n])
                          / torch.linalg.vector_norm(exact_end[:model.n]))
            th_err = float(torch.linalg.vector_norm(ref_final[model.n:] - exact_end[model.n:])
                           / torch.linalg.vector_norm(exact_end[model.n:]))
            rec.meta.setdefault("physical_check", {})[f"nc={n}"] = {
                "u_err_vs_exact": u_err,
                "theta_err_vs_exact": th_err,
                "max_energy_balance_defect": max_bal,
                "total_newton_iters": total_iters,
            }
            ab.log(f"C19 physical check nc={n}: u_err={u_err:.3e} th_err={th_err:.3e} bal={max_bal:.2e} iters={total_iters}")

            # 组装参考（终态状态）
            q_asm64 = ref_final
            old_asm64 = z0
            load_asm64 = loads64[-1]
            r_ref64 = model.residual(q_asm64, old_asm64, DT_SOLVE, load_asm64)
            j_ref64 = torch.from_numpy(model.jacobian(q_asm64, old_asm64, DT_SOLVE, backend="analytic").toarray())
            ref_asm = (r_ref64, j_ref64)

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    n_dof = 2 * model.n
                    dofs = model.dofs.to(dev)
                    free = model.free.to(dev)
                    h_dev = model.h.to(dev, dt)
                    z0_dev = z0.to(dev, dt)
                    loads_dev = [ld.to(dev, dt) for ld in loads64]
                    q_asm = q_asm64.to(dev, dt)
                    old_asm = old_asm64.to(dev, dt)
                    load_asm = load_asm64.to(dev, dt)

                    def asm_repo(backend):
                        def run():
                            if dev.type != "cpu" or dt != torch.float64:
                                raise ValueError(f"repo ThermoelasticLine.jacobian({backend}) requires CPU float64")
                            r = model.residual(q_asm64, old_asm64, DT_SOLVE, load_asm64)
                            j = torch.from_numpy(model.jacobian(q_asm64, old_asm64, DT_SOLVE, backend=backend).toarray())
                            return r, j
                        return run

                    def asm_dev(jac_fn):
                        def run():
                            re = f_res_solve(q_asm[dofs], old_asm[dofs], h_dev)
                            ke = jac_fn(q_asm[dofs], old_asm[dofs], h_dev)
                            r, j = ab.dense_assemble(n_dof, dofs, re, ke)
                            return r - load_asm, j
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-orig", cls="analytic",
                        fn=asm_repo("analytic"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-opt", cls="analytic",
                        fn=asm_dev(a1_opt_solve), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a1_c = None
                    if dev.type == "cuda":
                        probe = (q_asm[dofs], old_asm[dofs], h_dev)
                        a1_c, _lab, c_s, first = comp.get(
                            (dname, dt_name, "solve_a1_opt"),
                            [("torch.compile(a1_opt_solve)", a1_opt_solve, "outer")],
                            probe, dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A1-opt-c", cls="analytic",
                                fn=asm_dev(a1_c), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s if first else None,
                            )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A2", cls="fd",
                        fn=asm_dev(fd_solve_jac), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A3-orig", cls="ad",
                        fn=asm_repo("ad"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-rev", cls="ad",
                        fn=asm_dev(a4_rev_solve), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-fwd", cls="ad",
                        fn=asm_dev(a4_fwd_solve), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a5_jac = None
                    a5_lab = None
                    if dev.type == "cuda":
                        probe = (q_asm[dofs], old_asm[dofs], h_dev)
                        cands = [
                            ("compile(vmap(jacfwd))", a4_fwd_solve, "outer"),
                            ("compile(vmap(jacrev))", a4_rev_solve, "outer"),
                            ("vmap(compile(jacfwd(single)))", a4_nested_solve["fwd"], "none"),
                            ("vmap(compile(jacrev(single)))", a4_nested_solve["rev"], "none"),
                        ]
                        a5_jac, a5_lab, c_s, first = comp.get((dname, dt_name, "solve_a5"), cands, probe, dev)
                        if a5_jac is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5", cls="ad",
                                fn=asm_dev(a5_jac), ref=ref_asm, reps=args.reps, budget=45.0,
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
                                raise ValueError(f"repo ThermoelasticLine.step({backend}) requires CPU float64")
                            zc = z0.clone()
                            for ld in loads64:
                                zc, _ = model.step(zc, DT_SOLVE, ld, backend=backend, coupling="monolithic",
                                                   tol=TOL_FP64, max_iterations=MAX_ITERS)
                            return zc
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-orig", cls="analytic",
                        fn=solve_repo("analytic"), ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A1-opt", cls="analytic",
                        fn=lambda: _solve_trajectory_device(
                            n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, a1_opt_solve, dt, dev
                        ),
                        ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda" and a1_c is not None:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=n, method="A1-opt-c", cls="analytic",
                            fn=lambda: _solve_trajectory_device(
                                n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, a1_c, dt, dev
                            ),
                            ref=ref_final, reps=s_reps, budget=60.0,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A2", cls="fd",
                        fn=lambda: _solve_trajectory_device(
                            n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, fd_solve_jac, dt, dev
                        ),
                        ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A3-orig", cls="ad",
                        fn=solve_repo("ad"), ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-rev", cls="ad",
                        fn=lambda: _solve_trajectory_device(
                            n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, a4_rev_solve, dt, dev
                        ),
                        ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=n, method="A4-fwd", cls="ad",
                        fn=lambda: _solve_trajectory_device(
                            n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, a4_fwd_solve, dt, dev
                        ),
                        ref=ref_final, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda":
                        if a5_jac is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5", cls="ad",
                                fn=lambda: _solve_trajectory_device(
                                    n_dof, model.n, dofs, free, h_dev, z0_dev, loads_dev, a5_jac, dt, dev
                                ),
                                ref=ref_final, reps=s_reps, budget=60.0, extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=n, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

    repro = f"python scripts/run_c19.py --out results/{CASE}"
    notes = (
        "- 物理设置沿用 `examples/adnum_c19.py`：`Material(E=1000, α=0.02, c=2, T_ref=10, k=0.1, nonlin=4)`，"
        "局部算子 `dt=0.01, h=1/64, q~0.02N(0,1) (seed=42), old=0.9q`；"
        "求解器为 8 步制造解全耦合隐式步进（`final=0.1, dt=0.0125`），附制造解误差与离散能量平衡核验。\n"
        "- `local_op`：单批次 `B` 个 4-DOF 单元 `[u0,u1,θ0,θ1]` 的 4×4 非对称雅可比。"
        "`A0` 为原仓 `element_residual`，`A1-orig` 为原仓 `element_jacobian(backend='analytic')`，"
        "`A1-opt` 为消除 `_basis` 重复分配与矩阵拼接开销的闭式解析基线，`A2` 为中心差分，"
        "`A3-orig` 为原仓 `element_jacobian(backend='ad')`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。\n"
        "- `local_op_scalar`：因热力耦合完整残差非变分（`K_ut ≠ K_tu^T` 且导热非线性），标量目标取热弹性力学势能 "
        "`W_mech(u,θ) = h(½Eε² − βθ̄ε)`（一阶梯度与力学残差及耦合项解析一致）。\n"
        "- `assembly` 与 `solver`：`size` 为单元数 `nc`（总自由度 `2(nc+1)`，自由自由度 `2(nc-1)`），默认 5 档 `16/32/64/128/256`。"
        "原仓 `ThermoelasticLine` 强校验 CPU FP64 与 scipy `spsolve`（CUDA/FP32 如实记 UNSUPPORTED）；"
        "设备端求解器复现原仓全耦合 Newton（`max|r[free]| ≤ tol`、`max_iterations=30`、12 步减半线搜索且保持 `T_ref+θ>0`），"
        "参考解取原仓 `analytic` 全耦合 CPU FP64 终态。\n"
        "- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 验收主线）。"
    )
    headline = ab.summarize(rec, args.out, repro_cmd=repro, title=meta["title"], notes=notes)
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
