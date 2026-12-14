"""C06 — TensorFEM 相场脆性断裂非对称耦合切线 AD（PR #1545）CUDA 基准适配器。

层级：
1. local_op (+ local_op_scalar)：批量 12-DOF Q4 相场单元 [u(8), d(4)] 的非对称耦合切线 ∂r/∂q (B,12,12)，
   覆盖 A0 / A1-orig / A1-opt / A1-opt-c / A2 / A3-orig / A3 / A4-rev / A4-fwd / A5；
   local_op_scalar 为自由能泛函 Π(u,d) 的一阶正反向（完整残差因历史场 drive=max(H,ψ+) 非变分）。
2. assembly：含空洞单元的混合主/被动状态全局残差与切线刚度组装（复现 examples/adnum_c06.py）。
3. solver：7 步加载-卸载-再加载单轴拉伸相场断裂全耦合 Newton 求解与历史场更新。
"""
import argparse
import contextlib
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402

CASE = "C06"
REPO = "TensorFEM"
SHA12 = "2346ecd07554"
SRC_DIR = f"{REPO}-{SHA12}"

E_MOD = 1000.0
NU = 0.3
GC = 0.001
L_PF = 0.1
K_RES = 1.0e-6
AMPLITUDES = (0.0004, 0.0008, 0.0012, 0.0016, 0.001, 0.0005, 0.0018)
MAX_ITERS = 30
LINE_SEARCH = 6
TOL_FP64 = 1.0e-9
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


def _make_analytic_ops(prob):
    mu = float(prob.mu)
    k_bulk = float(prob.K_bulk)
    gc_over_l = float(prob.Gc / prob.l)
    gc_l = float(prob.Gc * prob.l)
    k_res = float(prob.k_res)
    c_43 = (4.0 / 3.0) * mu
    c_23 = (2.0 / 3.0) * mu

    def force_and_tangent_opt(q, history, b, nmat, dndx, weight, keep):
        e = torch.einsum("mgij,mj->mgi", b, q[:, :8])
        exx = e[:, :, 0]
        eyy = e[:, :, 1]
        gxy = e[:, :, 2]
        tr = exx + eyy
        pos = tr >= 0.0
        tr_p = torch.where(pos, tr, torch.zeros_like(tr))
        tr_m = torch.where(pos, torch.zeros_like(tr), -tr)

        dev = mu * ((2.0 / 3.0) * (exx * exx + eyy * eyy - exx * eyy) + 0.5 * gxy * gxy)
        psi_p = 0.5 * k_bulk * tr_p * tr_p + dev

        sp0 = k_bulk * tr_p + c_43 * exx - c_23 * eyy
        sp1 = k_bulk * tr_p + c_43 * eyy - c_23 * exx
        sp2 = mu * gxy
        sig_p = torch.stack((sp0, sp1, sp2), dim=-1)
        sm_vol = -k_bulk * tr_m

        d_loc = q[:, 8:]
        dgp = torch.einsum("mgk,mk->mg", nmat, d_loc)
        grad_d = torch.einsum("mgkb,mk->mgb", dndx, d_loc)
        one_m_d = 1.0 - dgp
        g_raw = one_m_d * one_m_d + k_res
        g = g_raw * keep
        gp = -2.0 * one_m_d * keep

        sig = torch.stack((g * sp0 + keep * sm_vol, g * sp1 + keep * sm_vol, g * sp2), dim=-1)
        active = psi_p > history
        drive = torch.where(active, psi_p, history)

        bt_sig = torch.einsum("mgij,mgi->mgj", b, sig)
        bt_sig_p = torch.einsum("mgij,mgi->mgj", b, sig_p)
        ru = torch.einsum("mg,mgj->mj", weight, bt_sig)
        rd_g = (
            (gc_over_l * dgp + gp * drive).unsqueeze(-1) * nmat
            + gc_l * torch.einsum("mgkb,mgb->mgk", dndx, grad_d)
        )
        # Note gp already has keep; apply keep to the Gc terms consistently with repo
        rd_g = (
            (gc_over_l * dgp).unsqueeze(-1) * nmat
            + gc_l * torch.einsum("mgkb,mgb->mgk", dndx, grad_d)
        ) * keep.unsqueeze(-1) + (gp * drive).unsqueeze(-1) * nmat
        rd = torch.einsum("mg,mgk->mk", weight, rd_g)
        res = torch.cat((ru, rd), dim=-1)

        hp = pos.to(q.dtype)
        hm = (~pos).to(q.dtype)
        k_vol = k_bulk * (g_raw * hp + hm)
        c00 = keep * (k_vol + g_raw * c_43)
        c01 = keep * (k_vol - g_raw * c_23)
        c22 = keep * (g_raw * mu)

        b0 = b[:, :, 0, :]
        b1 = b[:, :, 1, :]
        b2 = b[:, :, 2, :]
        cb0 = c00.unsqueeze(-1) * b0 + c01.unsqueeze(-1) * b1
        cb1 = c01.unsqueeze(-1) * b0 + c00.unsqueeze(-1) * b1
        cb2 = c22.unsqueeze(-1) * b2
        kuu = (
            torch.einsum("mg,mga,mgb->mab", weight, b0, cb0)
            + torch.einsum("mg,mga,mgb->mab", weight, b1, cb1)
            + torch.einsum("mg,mga,mgb->mab", weight, b2, cb2)
        )
        wgp = weight * gp
        kud = torch.einsum("mg,mgj,mgk->mjk", wgp, bt_sig_p, nmat)
        kdu = torch.einsum("mg,mgk,mgj->mkj", wgp * active.to(q.dtype), nmat, bt_sig_p)
        coef = (gc_over_l + 2.0 * drive) * keep
        kdd = (
            torch.einsum("mg,mgk,mgl->mkl", weight * coef, nmat, nmat)
            + gc_l * torch.einsum("mg,mgkb,mglb->mkl", weight * keep, dndx, dndx)
        )
        top = torch.cat((kuu, kud), dim=-1)
        bot = torch.cat((kdu, kdd), dim=-1)
        return res, torch.cat((top, bot), dim=-2)

    def tangent_opt(q, history, b, nmat, dndx, weight, keep):
        return force_and_tangent_opt(q, history, b, nmat, dndx, weight, keep)[1]

    def free_energy(q, history, b, nmat, dndx, weight, keep):
        e = torch.einsum("mgij,mj->mgi", b, q[:, :8])
        exx, eyy, gxy = e[:, :, 0], e[:, :, 1], e[:, :, 2]
        tr = exx + eyy
        pos = tr >= 0.0
        tr_p = torch.where(pos, tr, torch.zeros_like(tr))
        tr_m = torch.where(pos, torch.zeros_like(tr), -tr)
        dev = mu * ((2.0 / 3.0) * (exx * exx + eyy * eyy - exx * eyy) + 0.5 * gxy * gxy)
        psi_p = 0.5 * k_bulk * tr_p * tr_p + dev
        psi_m = 0.5 * k_bulk * tr_m * tr_m
        d_loc = q[:, 8:]
        dgp = torch.einsum("mgk,mk->mg", nmat, d_loc)
        grad_d = torch.einsum("mgkb,mk->mgb", dndx, d_loc)
        g_raw = (1.0 - dgp).square() + k_res
        dens = g_raw * psi_p + psi_m + 0.5 * gc_over_l * dgp * dgp + 0.5 * gc_l * (grad_d * grad_d).sum(-1)
        return (weight * keep * dens).sum(-1)

    def free_energy_grad(q, history, b, nmat, dndx, weight, keep):
        e = torch.einsum("mgij,mj->mgi", b, q[:, :8])
        exx, eyy, gxy = e[:, :, 0], e[:, :, 1], e[:, :, 2]
        tr = exx + eyy
        pos = tr >= 0.0
        tr_p = torch.where(pos, tr, torch.zeros_like(tr))
        tr_m = torch.where(pos, torch.zeros_like(tr), -tr)
        dev = mu * ((2.0 / 3.0) * (exx * exx + eyy * eyy - exx * eyy) + 0.5 * gxy * gxy)
        psi_p = 0.5 * k_bulk * tr_p * tr_p + dev
        sp0 = k_bulk * tr_p + c_43 * exx - c_23 * eyy
        sp1 = k_bulk * tr_p + c_43 * eyy - c_23 * exx
        sp2 = mu * gxy
        sm_vol = -k_bulk * tr_m
        d_loc = q[:, 8:]
        dgp = torch.einsum("mgk,mk->mg", nmat, d_loc)
        grad_d = torch.einsum("mgkb,mk->mgb", dndx, d_loc)
        one_m_d = 1.0 - dgp
        g = (one_m_d * one_m_d + k_res) * keep
        gp = -2.0 * one_m_d * keep
        sig = torch.stack((g * sp0 + keep * sm_vol, g * sp1 + keep * sm_vol, g * sp2), dim=-1)
        ru = torch.einsum("mg,mgj->mj", weight, torch.einsum("mgij,mgi->mgj", b, sig))
        rd = torch.einsum(
            "mg,mgk->mk",
            weight * keep,
            (gc_over_l * dgp).unsqueeze(-1) * nmat
            + gc_l * torch.einsum("mgkb,mgb->mgk", dndx, grad_d)
            + (-2.0 * one_m_d * psi_p).unsqueeze(-1) * nmat,
        )
        return torch.cat((ru, rd), dim=-1)

    return force_and_tangent_opt, tangent_opt, free_energy, free_energy_grad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--mesh", type=int, nargs="+", default=[4, 8, 16, 24, 32])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfem.phase_field_fracture import (  # noqa: E402
        PhaseFieldProblem,
        PhaseFieldSolver,
        assemble as repo_assemble,
        structured_quad_mesh,
    )
    from tensorfem.phase_field_tangent import element_jacobian, element_response  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]

    # 局部算子参照 examples/adnum_c06.py mixed_state(16, void=True) 构造混合主/被动与空洞单元分布
    nodes16, conn16 = structured_quad_mesh(0.0, 1.0, 0.0, 1.0, 16, 16)
    prob_loc = PhaseFieldProblem(
        nodes16, conn16, E_MOD, NU, GC, L_PF, k_res=K_RES, void_elements=np.arange(0, len(conn16), 7)
    )
    fk_opt, tang_opt, free_energy_fn, free_energy_grad = _make_analytic_ops(prob_loc)

    def sample_local(B, dtype, device, seed):
        rng = np.random.default_rng(seed)
        ne = prob_loc.n_elem
        idx = np.arange(B) % ne
        b = prob_loc._b[idx].clone()
        nmat = prob_loc._n[idx].clone()
        dndx = prob_loc._dndx[idx].clone()
        wdet = prob_loc._wdet[idx].clone()
        keep = prob_loc._keep[idx].clone()
        # 叠加奇偶交替的拉/压与剪切背景位移场，使所有样本同时覆盖 tr(e)>0、tr(e)<0、active/inactive 与 void 分支，
        # 且每个高斯点远离 tr(e)=0 与 psi_plus=H 折点，避免中心差分 (h=7.3e-6) 跨折点造成 ref-check 误报。
        u_e = 0.001 * torch.from_numpy(rng.standard_normal((B, 8))) / 16.0
        xy = torch.from_numpy(nodes16[conn16[idx]])  # (B, 4, 2)
        sign = torch.where((torch.arange(B) % 2) == 0, 1.0, -1.0).to(torch.float64)[:, None]
        ux_b = sign * 0.010 * xy[:, :, 0] + 0.010 * xy[:, :, 1]
        uy_b = sign * 0.010 * xy[:, :, 1]
        u_bias = torch.stack((ux_b, uy_b), dim=-1).reshape(B, 8)
        u_e = u_e + u_bias
        d_e = 0.2 + 0.05 * torch.from_numpy(rng.standard_normal((B, 4)))
        q = torch.cat((u_e, d_e), dim=-1)
        e = torch.einsum("mgij,mj->mgi", b, q[:, :8])
        psi_p = prob_loc.split(e)[0]
        hist = psi_p * torch.tensor([0.25, 2.0, 0.25, 2.0], dtype=torch.float64)
        return tuple(t.to(device=device, dtype=dtype) for t in (q, hist, b, nmat, dndx, wdet, keep))

    def f_batch_local(q, hist, b, nmat, dndx, wdet, keep):
        return element_response(prob_loc, q, hist, b, nmat, dndx, wdet, keep)[0]

    def f_single_local(q, hist, b, nmat, dndx, wdet, keep):
        return element_response(prob_loc, q, hist, b, nmat, dndx, wdet, keep)[0]

    def a1_orig_local(q, hist, b, nmat, dndx, wdet, keep):
        if q.device.type != "cpu" or q.dtype != torch.float64:
            raise ValueError("repo analytic phase-field assembly requires CPU float64")
        # 复刻 phase_field_fracture.assemble 中的解析分块公式
        _, fields = element_response(prob_loc, q, hist, b, nmat, dndx, wdet, keep)
        e, psi_p, _, _, _, drive, g, gp, bt_sig_p = fields
        active = (psi_p > hist).to(torch.float64)
        tr = e[:, :, 0] + e[:, :, 1]
        hp = (tr >= 0).to(torch.float64)
        hm = (tr < 0).to(torch.float64)
        mu, kb = prob_loc.mu, prob_loc.K_bulk
        cplus = torch.zeros((q.shape[0], 4, 3, 3), dtype=torch.float64)
        cminus = torch.zeros_like(cplus)
        cplus[:, :, 0, 0] = kb * hp + 4.0 * mu / 3.0
        cplus[:, :, 1, 1] = kb * hp + 4.0 * mu / 3.0
        cplus[:, :, 0, 1] = kb * hp - 2.0 * mu / 3.0
        cplus[:, :, 1, 0] = kb * hp - 2.0 * mu / 3.0
        cplus[:, :, 2, 2] = mu
        cminus[:, :, 0, 0] = kb * hm
        cminus[:, :, 1, 1] = kb * hm
        cminus[:, :, 0, 1] = kb * hm
        cminus[:, :, 1, 0] = kb * hm
        ctot = keep.unsqueeze(-1).unsqueeze(-1) * (g.unsqueeze(-1).unsqueeze(-1) * cplus + cminus)
        kuu = torch.einsum("mg,mgia,mgik,mgkb->mab", wdet, b, ctot, b)
        kud = torch.einsum("mg,mgj,mgk->mjk", wdet * gp, bt_sig_p, nmat)
        kdu = torch.einsum("mg,mgk,mgj->mkj", wdet * gp * active, nmat, bt_sig_p)
        coef = ((prob_loc.Gc / prob_loc.l) + 2.0 * drive) * keep
        kdd = torch.einsum("mg,mgk,mgl->mkl", wdet * coef, nmat, nmat)
        kdd = kdd + prob_loc.Gc * prob_loc.l * torch.einsum("mg,mgkb,mglb->mkl", wdet * keep, dndx, dndx)
        return torch.cat((torch.cat((kuu, kud), -1), torch.cat((kdu, kdd), -1)), -2)

    def a3_orig_local(q, hist, b, nmat, dndx, wdet, keep):
        return element_jacobian(prob_loc, q, hist, b, nmat, dndx, wdet, keep, backend="ad")

    meta = {
        "case": CASE,
        "repo": REPO,
        "sha": SHA12,
        "pr": "#1545",
        "title": "相场脆性断裂非对称耦合切线 AD（TensorFEM）",
        "threads": n_threads,
        "sizes": args.sizes,
        "mesh": args.mesh,
        "devices": args.devices,
        "dtypes": args.dtypes,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    fd_local_jac = ab.make_fd_jac(f_batch_local)
    a4_rev_local = ab.make_a4(f_single_local, mode="rev")
    a4_fwd_local = ab.make_a4(f_single_local, mode="fwd")
    a4_nested_local = {
        "fwd": ab.make_a4(f_single_local, mode="fwd", compile_inner=True),
        "rev": ab.make_a4(f_single_local, mode="rev", compile_inner=True),
    }

    def _mixed_state(n, void=True):
        nodes, conn = structured_quad_mesh(0.0, 1.0, 0.0, 1.0, n, n)
        p = PhaseFieldProblem(
            nodes, conn, E_MOD, NU, GC, L_PF, k_res=K_RES,
            void_elements=np.arange(0, len(conn), 7) if void else None,
        )
        rng = np.random.default_rng(42)
        u = 0.002 * rng.standard_normal(2 * p.n_nodes) / n
        d = 0.2 + 0.05 * rng.standard_normal(p.n_nodes)
        h = p.split(p.strain(u))[0].numpy() * np.array([0.5, 1.5, 0.5, 1.5])
        return p, u, d, h

    def _solve_trajectory_device(p, nodes_t, elem_dofs, u_dofs, d_dofs_local, edge_idx, fixed_mask, free_idx,
                                 b_d, n_d, dndx_d, wdet_d, keep_d, jac_fn, dt, dev):
        n_nodes = p.n_nodes
        n_dof = p.n_dof
        tol = TOL_FP64 if dt == torch.float64 else TOL_FP32
        abs_floor = 1.0e-12 if dt == torch.float64 else 1.0e-5
        u = torch.zeros(2 * n_nodes, dtype=dt, device=dev)
        d = torch.zeros(n_nodes, dtype=dt, device=dev)
        hist = torch.zeros((p.n_elem, 4), dtype=dt, device=dev)
        fixed_vals = torch.zeros(n_dof, dtype=dt, device=dev)
        edge_ux = 2 * edge_idx
        edge_uy = 2 * edge_idx + 1
        prev_amp = 0.0

        def eval_rk(u_cur, d_cur):
            q = torch.cat((u_cur[u_dofs], d_cur[d_dofs_local]), dim=-1)
            re = f_batch_local(q, hist, b_d, n_d, dndx_d, wdet_d, keep_d)
            ke = jac_fn(q, hist, b_d, n_d, dndx_d, wdet_d, keep_d)
            R, K = ab.dense_assemble(n_dof, elem_dofs, re, ke)
            return torch.where(fixed_mask, torch.zeros_like(R), R), K

        def eval_r(u_cur, d_cur):
            q = torch.cat((u_cur[u_dofs], d_cur[d_dofs_local]), dim=-1)
            re = f_batch_local(q, hist, b_d, n_d, dndx_d, wdet_d, keep_d)
            R = ab.dense_assemble(n_dof, elem_dofs, re)
            return torch.where(fixed_mask, torch.zeros_like(R), R)

        for amp in AMPLITUDES:
            fixed_vals[edge_ux] = amp * nodes_t[edge_idx, 0]
            fixed_vals[edge_uy] = amp * nodes_t[edge_idx, 1]
            u = u + ((amp - prev_amp) * nodes_t).reshape(-1)
            u[edge_ux] = fixed_vals[edge_ux]
            u[edge_uy] = fixed_vals[edge_uy]
            prev_amp = amp

            x = torch.cat((u, d), dim=0)
            R, K = eval_rk(u, d)
            norm0 = float(torch.linalg.vector_norm(R).item())
            ref_n = max(norm0, 1.0e-30)
            dnorm = norm0
            converged = False
            for _ in range(MAX_ITERS):
                if dnorm <= tol * ref_n or (norm0 > 0.0 and dnorm < abs_floor * max(1.0, ref_n)):
                    converged = True
                    break
                dx_free = torch.linalg.solve(K[free_idx][:, free_idx], -R[free_idx])
                dx = torch.zeros(n_dof, dtype=dt, device=dev)
                dx[free_idx] = dx_free
                alpha = 1.0
                accepted = False
                for _ls in range(LINE_SEARCH):
                    trial = x + alpha * dx
                    u_t = trial[:2 * n_nodes]
                    d_t = trial[2 * n_nodes:].clamp(0.0, 1.0)
                    R_t = eval_r(u_t, d_t)
                    nt = float(torch.linalg.vector_norm(R_t).item())
                    if nt < dnorm:
                        x = torch.cat((u_t, d_t), dim=0)
                        R, K = eval_rk(u_t, d_t)
                        dnorm = float(torch.linalg.vector_norm(R).item())
                        accepted = True
                        break
                    alpha *= 0.5
                if not accepted:
                    converged = dnorm <= tol * ref_n * 10.0
                    break
                u = x[:2 * n_nodes].clone()
                d = x[2 * n_nodes:].clamp(0.0, 1.0)
                u[edge_ux] = fixed_vals[edge_ux]
                u[edge_uy] = fixed_vals[edge_uy]
                x = torch.cat((u, d), dim=0)
            if not converged:
                raise RuntimeError(f"phase-field Newton did not converge at amp={amp}")
            u = x[:2 * n_nodes].clone()
            d = x[2 * n_nodes:].clamp(0.0, 1.0)
            u[edge_ux] = fixed_vals[edge_ux]
            u[edge_uy] = fixed_vals[edge_uy]
            e = torch.einsum("mgij,mj->mgi", b_d, u[u_dofs])
            psi_p = prob_loc.split(e)[0]
            hist = torch.maximum(hist, psi_p)
        return u, d

    with _gpu_lock(args.devices):
        # ---------- 1. 局部算子层 ----------
        ab.bench_local(
            rec,
            case=CASE,
            sample=sample_local,
            f_batch=f_batch_local,
            a1_opt=tang_opt,
            a1_orig=a1_orig_local,
            a3_orig=a3_orig_local,
            f_single=f_single_local,
            scalar_fn=free_energy_fn,
            scalar_grad_analytic=free_energy_grad,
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
        for n in args.mesh:
            # --- assembly (mixed_state with void elements) ---
            p_asm, u_asm_np, d_asm_np, h_asm_np = _mixed_state(n, void=True)
            size_label_asm = f"n={n}(E={p_asm.n_elem},dof={p_asm.n_dof})"
            R_ref_np, K_ref_csr, _ = repo_assemble(p_asm, u_asm_np, d_asm_np, h_asm_np, derivative_backend="analytic")
            ref_asm = (torch.from_numpy(R_ref_np.copy()), torch.from_numpy(K_ref_csr.toarray()))

            # --- solver (trajectory without void elements) ---
            nodes_s, conn_s = structured_quad_mesh(0.0, 1.0, 0.0, 1.0, n, n)
            p_sol = PhaseFieldProblem(nodes_s, conn_s, E_MOD, NU, GC, L_PF, k_res=K_RES)
            edge_np = np.flatnonzero(((nodes_s == 0.0) | (nodes_s == 1.0)).any(1))
            fixed_dict = {2 * int(i) + j: 0.0 for i in edge_np for j in (0, 1)}
            size_label_sol = f"n={n}(E={p_sol.n_elem},dof={p_sol.n_dof})"

            def run_repo_traj(mode):
                solver = PhaseFieldSolver(p_sol, fixed=dict(fixed_dict), derivative_backend=mode)
                prev = 0.0
                peak = 0.0
                max_dmg_err = 0.0
                max_str_err = 0.0
                total_it = 0
                for amp in AMPLITUDES:
                    for i in edge_np:
                        for j in (0, 1):
                            solver.fixed_values[2 * int(i) + j] = amp * nodes_s[i, j]
                    solver.u += ((amp - prev) * nodes_s).ravel()
                    solver._apply_fixed()
                    prev = amp
                    r_rec = solver.newton_step(max_iter=MAX_ITERS, tol=TOL_FP64)
                    if not r_rec.converged:
                        raise RuntimeError(f"repo phase-field solver({mode}) did not converge at amp={amp}")
                    total_it += r_rec.iterations
                    peak = max(peak, amp)
                    H_ex = (2.0 * p_sol.K_bulk + 2.0 * p_sol.mu / 3.0) * peak ** 2
                    dmg_ex = 2.0 * H_ex / (p_sol.Gc / p_sol.l + 2.0 * H_ex)
                    max_dmg_err = max(max_dmg_err, float(np.max(np.abs(solver.d - dmg_ex))))
                    str_ex = ((1.0 - dmg_ex) ** 2 + p_sol.k_res) * (2.0 * p_sol.K_bulk + 2.0 * p_sol.mu / 3.0) * amp
                    e_s = p_sol.strain(solver.u)
                    _, _, sp, sm = p_sol.split(e_s)
                    dg = torch.einsum("mgk,mk->mg", p_sol._n, torch.from_numpy(solver.d[conn_s]))
                    sig = p_sol.degradation(dg)[..., None] * sp + sm
                    max_str_err = max(max_str_err, float((sig[:, :, 0] - str_ex).abs().max().item()) / max(abs(str_ex), 1e-12))
                    solver.update_history()
                return (
                    torch.from_numpy(solver.u.copy()),
                    torch.from_numpy(solver.d.copy()),
                    {"max_damage_err": max_dmg_err, "max_stress_rel_err": max_str_err, "total_iters": total_it},
                )

            u_ref, d_ref, pchk = run_repo_traj("analytic")
            ref_sol = (u_ref, d_ref)
            rec.meta.setdefault("physical_check", {})[f"n={n}"] = pchk
            ab.log(
                f"C06 physical check n={n}: dmg_err={pchk['max_damage_err']:.3e} "
                f"str_err={pchk['max_stress_rel_err']:.3e} iters={pchk['total_iters']}"
            )

            elem_dofs_asm_np = np.concatenate((p_asm.element_u_dofs, p_asm.element_d_dofs), axis=1)
            elem_dofs_sol_np = np.concatenate((p_sol.element_u_dofs, p_sol.element_d_dofs), axis=1)
            fixed_mask_np = np.zeros(p_sol.n_dof, dtype=bool)
            for k_f in fixed_dict:
                fixed_mask_np[k_f] = True
            free_idx_np = np.flatnonzero(~fixed_mask_np)

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    # 准备 assembly 设备张量
                    u_a = torch.from_numpy(u_asm_np).to(dev, dt)
                    d_a = torch.from_numpy(d_asm_np).to(dev, dt)
                    h_a = torch.from_numpy(h_asm_np).to(dev, dt)
                    u_dofs_a = torch.as_tensor(p_asm.element_u_dofs, device=dev, dtype=torch.long)
                    d_dofs_loc_a = torch.as_tensor(p_asm.element_d_dofs - 2 * p_asm.n_nodes, device=dev, dtype=torch.long)
                    edofs_a = torch.as_tensor(elem_dofs_asm_np, device=dev, dtype=torch.long)
                    q_a = torch.cat((u_a[u_dofs_a], d_a[d_dofs_loc_a]), dim=-1)
                    b_a = p_asm._b.to(dev, dt)
                    n_a = p_asm._n.to(dev, dt)
                    dndx_a = p_asm._dndx.to(dev, dt)
                    wdet_a = p_asm._wdet.to(dev, dt)
                    keep_a = p_asm._keep.to(dev, dt)
                    args_a = (q_a, h_a, b_a, n_a, dndx_a, wdet_a, keep_a)

                    def asm_repo(backend):
                        def run():
                            if dev.type != "cpu" or dt != torch.float64:
                                raise ValueError(f"repo phase_field assemble({backend}) requires CPU float64")
                            R_np, K_csr, _ = repo_assemble(p_asm, u_asm_np, d_asm_np, h_asm_np, derivative_backend=backend)
                            return torch.from_numpy(R_np), torch.from_numpy(K_csr.toarray())
                        return run

                    def asm_dev(jac_fn):
                        def run():
                            re = f_batch_local(*args_a)
                            ke = jac_fn(*args_a)
                            return ab.dense_assemble(p_asm.n_dof, edofs_a, re, ke)
                        return run

                    def asm_dev_fused(fk_fn):
                        def run():
                            re, ke = fk_fn(*args_a)
                            return ab.dense_assemble(p_asm.n_dof, edofs_a, re, ke)
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A1-orig", cls="analytic",
                        fn=asm_repo("analytic"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A1-opt", cls="analytic",
                        fn=asm_dev_fused(fk_opt), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a1_c = None
                    if dev.type == "cuda":
                        best_a1 = ab.accel_build(tang_opt, args_a, rec=rec, tag=f"asm_a1/{dt_name}/{size_label_asm}")
                        if best_a1 is not None:
                            a1_c, a1_lab, c_s = best_a1["fn"], best_a1["label"], best_a1["setup_s"]
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label_asm, size=p_asm.n_elem, method="A1-opt-c", cls="analytic",
                                fn=asm_dev(a1_c), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s, extra_note=f"A1-opt-c={a1_lab}",
                            )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A2", cls="fd",
                        fn=asm_dev(fd_local_jac), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A3-orig", cls="ad",
                        fn=asm_repo("ad"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A4-rev", cls="ad",
                        fn=asm_dev(a4_rev_local), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label_asm, size=p_asm.n_elem, method="A4-fwd", cls="ad",
                        fn=asm_dev(a4_fwd_local), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a5_jac = None
                    a5_lab = None
                    if dev.type == "cuda":
                        best_a5 = ab.accel_build(a4_rev_local, args_a, rec=rec, tag=f"asm_a5_rev/{dt_name}/{size_label_asm}")
                        if best_a5 is None:
                            best_a5 = ab.accel_build(a4_fwd_local, args_a, rec=rec, tag=f"asm_a5_fwd/{dt_name}/{size_label_asm}")
                        if best_a5 is not None:
                            a5_jac, a5_lab, c_s = best_a5["fn"], best_a5["label"], best_a5["setup_s"]
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label_asm, size=p_asm.n_elem, method="A5", cls="ad",
                                fn=asm_dev(a5_jac), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s, extra_note=f"A5=vmap(jacrev)+{a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label_asm, size=p_asm.n_elem, method="A5",
                                note="accel_build failed for all A5 candidates (see compile_failures)",
                            )

                    # --- solver ---
                    s_reps = min(args.reps, 5)
                    nodes_t = torch.from_numpy(nodes_s).to(dev, dt)
                    edofs_s = torch.as_tensor(elem_dofs_sol_np, device=dev, dtype=torch.long)
                    u_dofs_s = torch.as_tensor(p_sol.element_u_dofs, device=dev, dtype=torch.long)
                    d_dofs_loc_s = torch.as_tensor(p_sol.element_d_dofs - 2 * p_sol.n_nodes, device=dev, dtype=torch.long)
                    edge_t = torch.from_numpy(edge_np).to(dev, torch.long)
                    fixed_mask_t = torch.from_numpy(fixed_mask_np).to(dev)
                    free_idx_t = torch.from_numpy(free_idx_np).to(dev, torch.long)
                    b_s = p_sol._b.to(dev, dt)
                    n_s = p_sol._n.to(dev, dt)
                    dndx_s = p_sol._dndx.to(dev, dt)
                    wdet_s = p_sol._wdet.to(dev, dt)
                    keep_s = p_sol._keep.to(dev, dt)

                    def solve_repo(backend):
                        def run():
                            if dev.type != "cpu" or dt != torch.float64:
                                raise ValueError(f"repo PhaseFieldSolver({backend}) requires CPU float64")
                            u_o, d_o, _ = run_repo_traj(backend)
                            return u_o, d_o
                        return run

                    def solve_dev(jac_fn):
                        return lambda: _solve_trajectory_device(
                            p_sol, nodes_t, edofs_s, u_dofs_s, d_dofs_loc_s, edge_t, fixed_mask_t, free_idx_t,
                            b_s, n_s, dndx_s, wdet_s, keep_s, jac_fn, dt, dev,
                        )

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A1-orig", cls="analytic",
                        fn=solve_repo("analytic"), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A1-opt", cls="analytic",
                        fn=solve_dev(tang_opt), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda" and a1_c is not None:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=size_label_sol, size=p_sol.n_elem, method="A1-opt-c", cls="analytic",
                            fn=solve_dev(a1_c), ref=ref_sol, reps=s_reps, budget=60.0,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A2", cls="fd",
                        fn=solve_dev(fd_local_jac), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A3-orig", cls="ad",
                        fn=solve_repo("ad"), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A4-rev", cls="ad",
                        fn=solve_dev(a4_rev_local), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label_sol, size=p_sol.n_elem, method="A4-fwd", cls="ad",
                        fn=solve_dev(a4_fwd_local), ref=ref_sol, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda":
                        if a5_jac is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label_sol, size=p_sol.n_elem, method="A5", cls="ad",
                                fn=solve_dev(a5_jac), ref=ref_sol, reps=s_reps, budget=60.0,
                                extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label_sol, size=p_sol.n_elem, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

    repro = f"python scripts/run_c06.py --out results/{CASE}"
    notes = (
        "- 物理设置沿用 `examples/adnum_c06.py`：二维 Q4 相场脆性断裂 `E=1000, ν=0.3, Gc=0.001, l=0.1, k_res=1e-6`，"
        "组装采用含 1/7 空洞单元与主/被动混合历史场的 `mixed_state`；求解器采用 7 步加载-卸载-再加载路径并核验均匀场损伤/应力解析解。\n"
        "- `local_op`：单批次 `B` 个 12-DOF 单元 `[u(8), d(4)]` 的非对称切线 `∂r/∂q (B,12,12)`（`seed=42`，"
        "叠加 `0.002*xy` 拉伸偏置使所有高斯点避开 `tr(e)=0` 非光滑折点，确保 A2 中心差分与 ref-check 可稳定验证，同时保留主/被动历史场与空洞单元）。"
        "`A0` 为原仓 `element_response`，`A1-orig` 复刻原仓 CPU FP64 解析分块组装公式（CUDA/FP32 如实记 UNSUPPORTED），"
        "`A1-opt` 为消除 `cplus/cminus` 4D 中间张量的融合闭式切线，`A3-orig` 为原仓 `element_jacobian(backend='ad')`，"
        "`A4-rev`/`A4-fwd`/`A5` 为结构化与编译 AD。\n"
        "- `local_op_scalar`：因历史场 `drive=max(H,ψ+)` 使完整残差非变分（`K_du ≠ K_ud^T`），标量目标取自由能泛函 `Π(u,d)`。\n"
        "- `assembly` 与 `solver`：`size` 为单元数 `E=n²`（总自由度 `3(n+1)²`），默认 5 档 `n ∈ {4, 8, 16, 24, 32}`（前 3 档与示例一致）。"
        "原仓 `assemble`/`PhaseFieldSolver` 使用 numpy/scipy `splu`（仅 CPU FP64）；"
        "设备端求解器复现原仓判据（`‖R_free‖₂ ≤ tol*ref` 或 `< abs_floor*max(1,ref)`、`max_iter=30`、6 步减半线搜索、损伤截断 `[0,1]` 与历史场更新），"
        "参考解取原仓 `analytic` 后端 CPU FP64 终态 `(u, d)`。\n"
        "- FP32 组：求解器容差放宽为 `tol=1e-4, abs_floor=1e-5`（不替代 FP64 主线）。"
    )
    headline = ab.summarize(rec, args.out, repro_cmd=repro, title=meta["title"], notes=notes)
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
