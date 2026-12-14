"""C04 — TensorFEM J2 平面应力弹塑性回映映射一致切线 AD（PR #1543）CUDA 基准适配器。

层级：
1. local_op（塑性主导 scale=0.008）与 local_op_elastic（纯弹性 scale=0.0001）：
   批量 3D Voigt 径向回映映射 σ(ε) 的 6×6 一致切线 ∂σ/∂ε（与原仓 j2_ad_tangent 同微分算子），
   覆盖 A0 / A1-orig / A1-opt / A1-opt-c / A2 / A3-orig / A3 / A4-rev / A4-fwd / A5。
   （弹塑性回映映射为隐式非势算子，无自然标量势能，故不造假标量势。）
2. assembly：n×n Q4 膜单元在单轴塑性峰值构型下的平面应力回映 + Schur 凝聚 + 全局刚度组装。
3. solver：10 步单轴拉伸-卸载路径全耦合 Newton + 6 步减半线搜索（复现 examples/adnum_c04.py 及解析解校核）。
"""
import argparse
import contextlib
import os
import sys

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402

CASE = "C04"
REPO = "TensorFEM"
SHA12 = "7d401fb3b42e"
SRC_DIR = f"{REPO}-{SHA12}"

YOUNG = 210000.0
POISSON = 0.3
YIELD_STRESS = 250.0
HARDENING = 2000.0
PEAK_STRAIN = 0.012
LOAD_STEPS = 8
MAX_ITER_PS = 40
MAX_ITER_SOLVE = 40
LINE_SEARCH = 6
TOL_FP64 = 1.0e-11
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


def _voigt_to_tensor3(v):
    z = v[:, 0]
    r0 = torch.stack((v[:, 0], 0.5 * v[:, 3], 0.5 * v[:, 5]), dim=-1)
    r1 = torch.stack((0.5 * v[:, 3], v[:, 1], 0.5 * v[:, 4]), dim=-1)
    r2 = torch.stack((0.5 * v[:, 5], 0.5 * v[:, 4], v[:, 2]), dim=-1)
    return torch.stack((r0, r1, r2), dim=-2)


def _tensor3_to_voigt_strain(t):
    return torch.stack(
        (t[:, 0, 0], t[:, 1, 1], t[:, 2, 2], 2.0 * t[:, 0, 1], 2.0 * t[:, 1, 2], 2.0 * t[:, 2, 0]),
        dim=-1,
    )


def _make_j2_voigt_ops(mat):
    shear = float(mat.shear)
    bulk = float(mat.bulk)
    sy = float(mat.yield_stress)
    hard = float(mat.hardening)
    two_g = 2.0 * shear
    three_g = 3.0 * shear
    denom_dg = three_g + hard
    inv_denom_dg = 1.0 / denom_dg
    one_third = 1.0 / 3.0
    two_third_g = (2.0 / 3.0) * shear

    def return_voigt_batch(eps6, ep6, alpha):
        el = eps6 - ep6
        tr = el[:, 0] + el[:, 1] + el[:, 2]
        tr3 = tr * one_third
        st0 = two_g * (el[:, 0] - tr3)
        st1 = two_g * (el[:, 1] - tr3)
        st2 = two_g * (el[:, 2] - tr3)
        st3 = shear * el[:, 3]
        st4 = shear * el[:, 4]
        st5 = shear * el[:, 5]
        q2 = 1.5 * (st0 * st0 + st1 * st1 + st2 * st2 + 2.0 * (st3 * st3 + st4 * st4 + st5 * st5))
        pos = q2 > 0.0
        seq = torch.where(pos, torch.sqrt(torch.where(pos, q2, torch.ones_like(q2))), torch.zeros_like(q2))
        f = seq - (sy + hard * alpha)
        dgamma = torch.where(f > 0.0, f * inv_denom_dg, torch.zeros_like(seq))
        safe = torch.where(seq > 0.0, seq, torch.ones_like(seq))
        sc = 1.0 - three_g * dgamma / safe
        p_hyd = bulk * tr
        return torch.stack(
            (p_hyd + sc * st0, p_hyd + sc * st1, p_hyd + sc * st2, sc * st3, sc * st4, sc * st5),
            dim=-1,
        )

    def return_voigt_single(eps6, ep6, alpha):
        el = eps6 - ep6
        tr = el[0] + el[1] + el[2]
        tr3 = tr * one_third
        st0 = two_g * (el[0] - tr3)
        st1 = two_g * (el[1] - tr3)
        st2 = two_g * (el[2] - tr3)
        st3 = shear * el[3]
        st4 = shear * el[4]
        st5 = shear * el[5]
        q2 = 1.5 * (st0 * st0 + st1 * st1 + st2 * st2 + 2.0 * (st3 * st3 + st4 * st4 + st5 * st5))
        pos = q2 > 0.0
        seq = torch.where(pos, torch.sqrt(torch.where(pos, q2, torch.ones_like(q2))), torch.zeros_like(q2))
        f = seq - (sy + hard * alpha)
        dgamma = torch.where(f > 0.0, f * inv_denom_dg, torch.zeros_like(seq))
        safe = torch.where(seq > 0.0, seq, torch.ones_like(seq))
        sc = 1.0 - three_g * dgamma / safe
        p_hyd = bulk * tr
        return torch.stack(
            (p_hyd + sc * st0, p_hyd + sc * st1, p_hyd + sc * st2, sc * st3, sc * st4, sc * st5),
            dim=-1,
        )

    def return_voigt_full(eps6, ep6, alpha):
        el = eps6 - ep6
        tr = el[:, 0] + el[:, 1] + el[:, 2]
        tr3 = tr * one_third
        st0 = two_g * (el[:, 0] - tr3)
        st1 = two_g * (el[:, 1] - tr3)
        st2 = two_g * (el[:, 2] - tr3)
        st3 = shear * el[:, 3]
        st4 = shear * el[:, 4]
        st5 = shear * el[:, 5]
        q2 = 1.5 * (st0 * st0 + st1 * st1 + st2 * st2 + 2.0 * (st3 * st3 + st4 * st4 + st5 * st5))
        pos = q2 > 0.0
        seq = torch.where(pos, torch.sqrt(torch.where(pos, q2, torch.ones_like(q2))), torch.zeros_like(q2))
        f = seq - (sy + hard * alpha)
        dgamma = torch.where(f > 0.0, f * inv_denom_dg, torch.zeros_like(seq))
        safe = torch.where(seq > 0.0, seq, torch.ones_like(seq))
        fac = 1.5 * dgamma / safe
        sc = 1.0 - 2.0 * shear * fac
        p_hyd = bulk * tr
        sig6 = torch.stack(
            (p_hyd + sc * st0, p_hyd + sc * st1, p_hyd + sc * st2, sc * st3, sc * st4, sc * st5),
            dim=-1,
        )
        # 塑性工程剪应变增量 = 2 * 1.5 * dgamma * st_ij / safe = 2 * fac * st_ij
        dep6 = torch.stack(
            (fac * st0, fac * st1, fac * st2, 2.0 * fac * st3, 2.0 * fac * st4, 2.0 * fac * st5),
            dim=-1,
        )
        return sig6, ep6 + dep6, alpha + dgamma, dgamma

    def tangent_voigt_opt(eps6, ep6, alpha):
        el = eps6 - ep6
        tr = el[:, 0] + el[:, 1] + el[:, 2]
        tr3 = tr * one_third
        st0 = two_g * (el[:, 0] - tr3)
        st1 = two_g * (el[:, 1] - tr3)
        st2 = two_g * (el[:, 2] - tr3)
        st3 = shear * el[:, 3]
        st4 = shear * el[:, 4]
        st5 = shear * el[:, 5]
        st = torch.stack((st0, st1, st2, st3, st4, st5), dim=-1)
        q2 = 1.5 * (st0 * st0 + st1 * st1 + st2 * st2 + 2.0 * (st3 * st3 + st4 * st4 + st5 * st5))
        pos = q2 > 0.0
        seq = torch.where(pos, torch.sqrt(torch.where(pos, q2, torch.ones_like(q2))), torch.zeros_like(q2))
        f = seq - (sy + hard * alpha)
        active = f > 0.0
        dgamma = torch.where(active, f * inv_denom_dg, torch.zeros_like(seq))
        safe = torch.where(seq > 0.0, seq, torch.ones_like(seq))

        a = torch.where(active, 1.0 - three_g * dgamma / safe, torch.ones_like(seq))
        da = -three_g * (inv_denom_dg / safe - dgamma / (safe * safe))
        c = torch.where(active, (three_g / safe) * da, torch.zeros_like(seq))

        C = c[:, None, None] * (st[:, :, None] * st[:, None, :])
        lam_eff = (bulk - two_third_g * a)[:, None, None]
        two_ga = two_g * a
        ga = shear * a
        C[:, :3, :3] = C[:, :3, :3] + lam_eff
        C[:, 0, 0] = C[:, 0, 0] + two_ga
        C[:, 1, 1] = C[:, 1, 1] + two_ga
        C[:, 2, 2] = C[:, 2, 2] + two_ga
        C[:, 3, 3] = C[:, 3, 3] + ga
        C[:, 4, 4] = C[:, 4, 4] + ga
        C[:, 5, 5] = C[:, 5, 5] + ga
        return C

    return return_voigt_batch, return_voigt_single, return_voigt_full, tangent_voigt_opt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--patch-sizes", type=int, nargs="+", default=[1, 2, 4, 8, 16])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfem.j2_ad_tangent import j2_ad_tangent  # noqa: E402
    from tensorfem.j2_plane_stress import (  # noqa: E402
        J2PlaneStressMaterial,
        MembraneProblem,
        MembraneState,
        _condense,
        _return_3d,
        _tangent_3d,
        gauss_response,
        plane_stress_return,
        solve_step,
    )

    mat = J2PlaneStressMaterial(YOUNG, POISSON, YIELD_STRESS, HARDENING)
    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    ret_batch, ret_single, ret_full, tang_opt = _make_j2_voigt_ops(mat)

    def make_sampler(scale):
        def sample(B, dtype, device, seed):
            gen = torch.Generator().manual_seed(seed)
            e2d = scale * torch.randn(B, 3, dtype=torch.float64, generator=gen)
            st0 = MembraneState.virgin(B, dtype=torch.float64, device=torch.device("cpu"))
            _, new_st, _, _, _ = plane_stress_return(mat, e2d, st0)
            z0 = torch.zeros(B, dtype=torch.float64)
            eps6 = torch.stack((e2d[:, 0], e2d[:, 1], new_st.eps_zz, e2d[:, 2], z0, z0), dim=-1)
            # 塑性分支局部算子把落在屈服面 |seq - sy| < 30 MPa 折点邻域的极少数点推离折点，
            # 保证所有样本位于光滑弹性/塑性分支内，避免 A2 中心差分跨折点导致 ref-check 误报。
            if scale >= 1e-3:
                el = eps6
                tr = el[:, 0] + el[:, 1] + el[:, 2]
                tr3 = tr / 3.0
                st0v = 2.0 * mat.shear * (el[:, 0] - tr3)
                st1v = 2.0 * mat.shear * (el[:, 1] - tr3)
                st2v = 2.0 * mat.shear * (el[:, 2] - tr3)
                st3v = mat.shear * el[:, 3]
                seq = torch.sqrt(1.5 * (st0v * st0v + st1v * st1v + st2v * st2v + 2.0 * st3v * st3v))
                near = (seq - mat.yield_stress).abs() < 30.0
                if bool(near.any().item()):
                    fac = torch.where(seq >= mat.yield_stress, torch.full_like(seq, 1.25), torch.full_like(seq, 0.75))
                    e2d = torch.where(near[:, None], e2d * fac[:, None], e2d)
                    _, new_st, _, _, _ = plane_stress_return(mat, e2d, st0)
                    eps6 = torch.stack((e2d[:, 0], e2d[:, 1], new_st.eps_zz, e2d[:, 2], z0, z0), dim=-1)
            ep6 = torch.zeros((B, 6), dtype=torch.float64)
            alpha = torch.zeros(B, dtype=torch.float64)
            return (eps6.to(device, dtype), ep6.to(device, dtype), alpha.to(device, dtype))
        return sample

    def a1_orig_local(eps6, ep6, alpha):
        s3 = _voigt_to_tensor3(eps6)
        ep3 = _voigt_to_tensor3(ep6)
        _, _, _, dgamma, _, _, _ = _return_3d(mat, s3, ep3, alpha)
        return _tangent_3d(mat, s3, ep3, dgamma)

    def a3_orig_local(eps6, ep6, alpha):
        s3 = _voigt_to_tensor3(eps6)
        ep3 = _voigt_to_tensor3(ep6)
        return j2_ad_tangent(_return_3d, mat, s3, ep3, alpha)

    meta = {
        "case": CASE,
        "repo": REPO,
        "sha": SHA12,
        "pr": "#1543",
        "title": "J2 平面应力弹塑性回映映射一致切线 AD（TensorFEM）",
        "threads": n_threads,
        "sizes": args.sizes,
        "patch_sizes": args.patch_sizes,
        "devices": args.devices,
        "dtypes": args.dtypes,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    fd_voigt_jac = ab.make_fd_jac(ret_batch)
    a4_rev_voigt = ab.make_a4(ret_single, mode="rev")
    a4_fwd_voigt = ab.make_a4(ret_single, mode="fwd")
    a4_nested_voigt = {
        "fwd": ab.make_a4(ret_single, mode="fwd", compile_inner=True),
        "rev": ab.make_a4(ret_single, mode="rev", compile_inner=True),
    }

    def ps_return_with_tang(strain2d, ep6, alpha, tang_3d_fn, dt):
        tol_sigma = (1.0e-11 if dt == torch.float64 else 1.0e-4) * mat.yield_stress
        floor = 1.0e-6 * (mat.bulk + mat.shear)
        exx, eyy, gxy = strain2d[:, 0], strain2d[:, 1], strain2d[:, 2]
        ezz = -mat.poisson / (1.0 - mat.poisson) * (exx + eyy)
        z0 = torch.zeros_like(exx)
        for _ in range(MAX_ITER_PS):
            eps6 = torch.stack((exx, eyy, ezz, gxy, z0, z0), dim=-1)
            sig6 = ret_batch(eps6, ep6, alpha)
            s_zz = sig6[:, 2]
            if float(s_zz.abs().max().item()) <= tol_sigma:
                break
            c3 = tang_3d_fn(eps6, ep6, alpha)
            if c3.dtype != dt:
                c3 = c3.to(dt)
            slope = c3[:, 2, 2]
            slope = torch.where(slope > floor, slope, torch.full_like(slope, floor))
            ezz = ezz - s_zz / slope
        eps6 = torch.stack((exx, eyy, ezz, gxy, z0, z0), dim=-1)
        sig6, new_ep6, new_alpha, _ = ret_full(eps6, ep6, alpha)
        c3 = tang_3d_fn(eps6, ep6, alpha)
        if c3.dtype != dt:
            c3 = c3.to(dt)
        c2 = _condense(c3)
        sig2 = torch.stack((sig6[:, 0], sig6[:, 1], sig6[:, 3]), dim=-1)
        return sig2, new_ep6, new_alpha, c2

    def ps_stress_only(strain2d, ep6, alpha, tang_3d_fn, dt):
        sig2, _, _, _ = ps_return_with_tang(strain2d, ep6, alpha, tang_3d_fn, dt)
        return sig2

    def assemble_with_tang(prob, u, ep6, alpha, tang_3d_fn, dt, need_tang=True):
        kin = prob.kinematics
        edofs = prob.element_dofs
        ue = u[edofs]
        strain = torch.einsum("egij,ej->egi", kin.b, ue)
        e_cnt = prob.n_elements
        sig2, new_ep6, new_alpha, c2 = ps_return_with_tang(strain.reshape(e_cnt * 4, 3), ep6, alpha, tang_3d_fn, dt)
        stress = sig2.reshape(e_cnt, 4, 3)
        fint_e = torch.einsum("egki,egk,eg->ei", kin.b, stress, kin.weight)
        if not need_tang:
            return ab.dense_assemble(prob.n_dofs, edofs, fint_e), None, new_ep6, new_alpha
        dmat = c2.reshape(e_cnt, 4, 3, 3)
        ke = torch.einsum("egki,egkl,eglj,eg->eij", kin.b, dmat, kin.b, kin.weight)
        fint, K = ab.dense_assemble(prob.n_dofs, edofs, fint_e, ke)
        return fint, K, new_ep6, new_alpha

    def solve_path_with_tang(prob, prescribed, fixed_len, right_len, free_mask, path_vals, tang_3d_fn, dt, dev):
        tol = TOL_FP64 if dt == torch.float64 else TOL_FP32
        ep6 = torch.zeros((prob.n_gauss, 6), dtype=dt, device=dev)
        alpha = torch.zeros(prob.n_gauss, dtype=dt, device=dev)
        u = torch.zeros(prob.n_dofs, dtype=dt, device=dev)
        fext = torch.zeros(prob.n_dofs, dtype=dt, device=dev)
        z_fix = torch.zeros(fixed_len, dtype=dt, device=dev)
        for x_val in path_vals:
            vals = torch.cat((z_fix, torch.full((right_len,), x_val, dtype=dt, device=dev)))
            u = u.clone()
            u[prescribed] = vals
            fint, K, new_ep6, new_alpha = assemble_with_tang(prob, u, ep6, alpha, tang_3d_fn, dt, need_tang=True)
            scale = max(float(fint.abs().max().item()) if fint.numel() else 0.0, 1.0e-30)
            converged = False
            for _ in range(MAX_ITER_SOLVE):
                r = fext - fint
                rn = float(r[free_mask].abs().max().item()) / scale if bool(free_mask.any().item()) else 0.0
                if rn <= tol:
                    converged = True
                    break
                du = torch.linalg.solve(K[free_mask][:, free_mask], r[free_mask])
                step = du.clone()
                accepted = False
                for _ls in range(LINE_SEARCH):
                    trial = u.clone()
                    trial[free_mask] = trial[free_mask] + step
                    tfint, _, _, _ = assemble_with_tang(prob, trial, ep6, alpha, tang_3d_fn, dt, need_tang=False)
                    trn = float((fext - tfint)[free_mask].abs().max().item()) / scale if bool(free_mask.any().item()) else 0.0
                    if trn < rn or trn <= tol:
                        u = trial
                        accepted = True
                        break
                    step = 0.5 * step
                if not accepted:
                    raise RuntimeError(f"J2 patch line search failed at strain={x_val} — did not converge")
                fint, K, new_ep6, new_alpha = assemble_with_tang(prob, u, ep6, alpha, tang_3d_fn, dt, need_tang=True)
            if not converged:
                raise RuntimeError(f"J2 patch did not converge at strain={x_val}")
            ep6, alpha = new_ep6, new_alpha
        return u, alpha

    def build_patch(n, dt, dev):
        nodes = torch.tensor([(i / n, j / n) for j in range(n + 1) for i in range(n + 1)], dtype=dt, device=dev)
        elements = torch.tensor(
            [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)
             for j in range(n) for i in range(n)],
            dtype=torch.long, device=dev,
        )
        left = torch.nonzero(nodes[:, 0] == 0).flatten()
        right = torch.nonzero(nodes[:, 0] == 1).flatten()
        fixed = torch.cat((2 * left, torch.tensor([1], dtype=torch.long, device=dev)))
        prescribed = torch.cat((fixed, 2 * right))
        prob = MembraneProblem(nodes, elements, 1.0, mat, fixed)
        free_mask = torch.ones(prob.n_dofs, dtype=torch.bool, device=dev)
        free_mask[prescribed] = False
        return prob, fixed, right, prescribed, free_mask

    alpha_peak = (mat.young * PEAK_STRAIN - mat.yield_stress) / (mat.young + mat.hardening)
    peak_stress = mat.yield_stress + mat.hardening * alpha_peak
    path_vals = (
        torch.linspace(PEAK_STRAIN / LOAD_STEPS, PEAK_STRAIN, LOAD_STEPS, dtype=torch.float64).tolist()
        + [PEAK_STRAIN - peak_stress / (4.0 * mat.young), PEAK_STRAIN - peak_stress / (2.0 * mat.young)]
    )

    with _gpu_lock(args.devices):
        # ---------- 1. 局部算子层（塑性主导 + 纯弹性对照） ----------
        ab.bench_local(
            rec,
            case=CASE,
            sample=make_sampler(0.008),
            f_batch=ret_batch,
            a1_opt=tang_opt,
            a1_orig=a1_orig_local,
            a3_orig=a3_orig_local,
            f_single=ret_single,
            sizes=args.sizes,
            devices=args.devices,
            dtypes=dtypes,
            kind="local_op",
            seed=42,
            reps=args.reps,
            budget=45.0,
            max_single=45.0,
        )
        ab.bench_local(
            rec,
            case=CASE,
            sample=make_sampler(0.0001),
            f_batch=ret_batch,
            a1_opt=tang_opt,
            a1_orig=a1_orig_local,
            a3_orig=a3_orig_local,
            f_single=ret_single,
            sizes=args.sizes,
            devices=args.devices,
            dtypes=dtypes,
            kind="local_op_elastic",
            seed=42,
            reps=args.reps,
            budget=45.0,
            max_single=45.0,
        )

        # ---------- 2. 组装层与完整求解器层 ----------
        for n in args.patch_sizes:
            prob64, fixed64, right64, presc64, _ = build_patch(n, torch.float64, torch.device("cpu"))
            size_label = f"n={n}(E={prob64.n_elements},dof={prob64.n_dofs})"

            # CPU FP64 解析路径参考与物理闭式校核
            state_c = MembraneState.virgin(prob64.n_gauss, dtype=torch.float64, device=torch.device("cpu"))
            u_c = torch.zeros(prob64.n_dofs, dtype=torch.float64)
            u_peak = None
            state_before_peak = None
            max_s_err = 0.0
            max_a_err = 0.0
            total_it = 0
            ref_ok = True
            for idx_s, x_val in enumerate(path_vals):
                vals = torch.cat((torch.zeros(len(fixed64), dtype=torch.float64),
                                  torch.full((len(right64),), x_val, dtype=torch.float64)))
                if idx_s == LOAD_STEPS - 1:
                    state_before_peak = state_c.clone()
                u_c, resp_c, ok = solve_step(prob64, state_c, u_c, prescribed=presc64, values=vals,
                                             tol=TOL_FP64, max_iter=MAX_ITER_SOLVE, line_search=LINE_SEARCH,
                                             derivative_backend="analytic")
                if not ok:
                    ab.log(f"C04 reference solver did not converge at n={n}, strain={x_val}; skipping n={n}")
                    rec.meta.setdefault("physical_check", {})[f"n={n}"] = {
                        "status": "NO_CONVERGE",
                        "strain": x_val,
                    }
                    ref_ok = False
                    break
                total_it += resp_c.iterations
                if idx_s == LOAD_STEPS - 1:
                    u_peak = u_c.clone()
                if idx_s < LOAD_STEPS:
                    a_ref = max(0.0, (mat.young * x_val - mat.yield_stress) / (mat.young + mat.hardening))
                    s_ref = mat.young * x_val if a_ref == 0.0 else mat.yield_stress + mat.hardening * a_ref
                else:
                    a_ref = alpha_peak
                    s_ref = peak_stress + mat.young * (x_val - PEAK_STRAIN)
                max_s_err = max(max_s_err, float((resp_c.stress[:, :, 0] - s_ref).abs().max().item()) / max(abs(s_ref), 1.0))
                max_a_err = max(max_a_err, float((resp_c.state.alpha - a_ref).abs().max().item()))
                state_c = resp_c.state
            if not ref_ok:
                continue
            ref_sol = (u_c.clone(), state_c.alpha.clone())
            rec.meta.setdefault("physical_check", {})[f"n={n}"] = {
                "max_stress_rel_err": max_s_err,
                "max_alpha_abs_err": max_a_err,
                "total_iters": total_it,
            }
            ab.log(f"C04 physical check n={n}: stress_err={max_s_err:.3e} alpha_err={max_a_err:.3e} iters={total_it}")

            resp_asm_ref = gauss_response(prob64, u_peak, state_before_peak, tangent=True, derivative_backend="analytic")
            ref_asm = (resp_asm_ref.fint.clone(), resp_asm_ref.stiffness.clone())
            ep6_before_peak64 = _tensor3_to_voigt_strain(state_before_peak.plastic_strain)
            alpha_before_peak64 = state_before_peak.alpha.clone()

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    prob_d, fixed_d, right_d, presc_d, free_d = build_patch(n, dt, dev)
                    u_peak_d = u_peak.to(dev, dt)
                    st_bp_d = MembraneState(
                        state_before_peak.plastic_strain.to(dev, dt),
                        state_before_peak.alpha.to(dev, dt),
                        state_before_peak.eps_zz.to(dev, dt),
                    )
                    ep6_bp_d = ep6_before_peak64.to(dev, dt)
                    alpha_bp_d = alpha_before_peak64.to(dev, dt)

                    # 编译缓存探测张量（使用该 patch 的高斯点批量大小）
                    probe_m = prob_d.n_gauss
                    probe_args = (
                        torch.zeros((probe_m, 6), dtype=dt, device=dev),
                        ep6_bp_d,
                        alpha_bp_d,
                    )

                    # --- assembly ---
                    def asm_repo(backend):
                        def run():
                            r = gauss_response(prob_d, u_peak_d, st_bp_d, tangent=True, derivative_backend=backend)
                            return r.fint, r.stiffness
                        return run

                    def asm_dev(tfn):
                        def run():
                            fint, K, _, _ = assemble_with_tang(prob_d, u_peak_d, ep6_bp_d, alpha_bp_d, tfn, dt, need_tang=True)
                            return fint, K
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A1-orig", cls="analytic",
                        fn=asm_repo("analytic"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A1-opt", cls="analytic",
                        fn=asm_dev(tang_opt), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a1_c = None
                    if dev.type == "cuda":
                        a1_c, _lab, c_s, first = comp.get(
                            (dname, dt_name, "patch_a1_opt"),
                            [("torch.compile(tang_opt)", tang_opt, "outer")],
                            probe_args, dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=prob_d.n_elements, method="A1-opt-c", cls="analytic",
                                fn=asm_dev(a1_c), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s if first else None,
                            )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A2", cls="fd",
                        fn=asm_dev(fd_voigt_jac), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A3-orig", cls="ad",
                        fn=asm_repo("ad"), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A4-rev", cls="ad",
                        fn=asm_dev(a4_rev_voigt), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A4-fwd", cls="ad",
                        fn=asm_dev(a4_fwd_voigt), ref=ref_asm, reps=args.reps, budget=45.0,
                    )
                    a5_tang = None
                    a5_lab = None
                    if dev.type == "cuda":
                        cands = [
                            ("compile(vmap(jacfwd))", a4_fwd_voigt, "outer"),
                            ("compile(vmap(jacrev))", a4_rev_voigt, "outer"),
                            ("vmap(compile(jacfwd(single)))", a4_nested_voigt["fwd"], "none"),
                            ("vmap(compile(jacrev(single)))", a4_nested_voigt["rev"], "none"),
                        ]
                        a5_tang, a5_lab, c_s, first = comp.get((dname, dt_name, "patch_a5"), cands, probe_args, dev)
                        if a5_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=prob_d.n_elements, method="A5", cls="ad",
                                fn=asm_dev(a5_tang), ref=ref_asm, reps=args.reps, budget=45.0,
                                compile_s=c_s if first else None, extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=prob_d.n_elements, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

                    # --- solver ---
                    s_reps = min(args.reps, 3)
                    s_budget = 25.0
                    s_max_single = 15.0
                    tol_s = TOL_FP64 if dt == torch.float64 else TOL_FP32

                    def solve_repo(backend):
                        def run():
                            st = MembraneState.virgin(prob_d.n_gauss, dtype=dt, device=dev)
                            u = torch.zeros(prob_d.n_dofs, dtype=dt, device=dev)
                            fext = torch.zeros(prob_d.n_dofs, dtype=dt, device=dev)
                            z_f = torch.zeros(len(fixed_d), dtype=dt, device=dev)
                            for x_val in path_vals:
                                vals = torch.cat((z_f, torch.full((len(right_d),), x_val, dtype=dt, device=dev)))
                                u, r, ok = solve_step(
                                    prob_d, st, u, prescribed=presc_d, values=vals, fext=fext,
                                    tol=tol_s, max_iter=MAX_ITER_SOLVE, line_search=LINE_SEARCH,
                                    derivative_backend=backend,
                                )
                                if not ok:
                                    raise RuntimeError(f"repo solve_step({backend}) did not converge at strain={x_val}")
                                st = r.state
                            return u, st.alpha
                        return run

                    def solve_dev(tfn):
                        return lambda: solve_path_with_tang(
                            prob_d, presc_d, len(fixed_d), len(right_d), free_d, path_vals, tfn, dt, dev
                        )

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A1-orig", cls="analytic",
                        fn=solve_repo("analytic"), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                        extra_note="thin-adapter: explicit device fext=zeros passed to repo solve_step" if dev.type == "cuda" else None,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A1-opt", cls="analytic",
                        fn=solve_dev(tang_opt), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                    )
                    if dev.type == "cuda" and a1_c is not None:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=prob_d.n_elements, method="A1-opt-c", cls="analytic",
                            fn=solve_dev(a1_c), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A2", cls="fd",
                        fn=solve_dev(fd_voigt_jac), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A3-orig", cls="ad",
                        fn=solve_repo("ad"), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                        extra_note="thin-adapter: explicit device fext=zeros passed to repo solve_step" if dev.type == "cuda" else None,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A4-rev", cls="ad",
                        fn=solve_dev(a4_rev_voigt), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=prob_d.n_elements, method="A4-fwd", cls="ad",
                        fn=solve_dev(a4_fwd_voigt), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                    )
                    if dev.type == "cuda":
                        if a5_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=prob_d.n_elements, method="A5", cls="ad",
                                fn=solve_dev(a5_tang), ref=ref_sol, reps=s_reps, budget=s_budget, max_single=s_max_single,
                                extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=prob_d.n_elements, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

    repro = f"python scripts/run_c04.py --out results/{CASE}"
    notes = (
        "- 物理设置沿用 `examples/adnum_c04.py`：`J2PlaneStressMaterial(E=210000, ν=0.3, σ_y=250, H=2000)`，"
        "局部算子考察塑性主导（`scale=0.008`）与纯弹性（`scale=0.0001`）两档；求解器为 10 步单轴加载-卸载（`peak=0.012`）并对照闭式解析解。\n"
        "- `local_op` 与 `local_op_elastic`：单批次 `B` 个高斯点的 3D 径向回映映射 Voigt 6×6 一致切线（与原仓 `j2_ad_tangent` 微分同一算子；"
        "`eps_zz` 预收敛至平面应力状态，塑性档将极少数落在屈服面 `|σ_eq-σ_y|<30 MPa` 折点邻域的样本推离折点，避免中心差分跨折点误报）。"
        "`A0` 为 Voigt 3D 径向回映应力，`A1-orig` 为原仓 `_return_3d + _tangent_3d`（含 `torch.nonzero` 索引），"
        "`A1-opt` 为无分支 `torch.where` 融合 Voigt 6×6 闭式切线（无主机同步、无 3×3 拆装），"
        "`A3-orig` 为原仓 `j2_ad_tangent`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。\n"
        "- `assembly` 与 `solver`：`size` 为 Q4 单元数 `E=n²`（自由度 `2(n+1)²`，高斯点 `4n²`），默认 5 档 `n ∈ {1, 2, 4, 8, 16}`（前 3 档与示例一致）。"
        "原仓 `gauss_response`/`solve_step` 本身纯 PyTorch 设备无关，仅 `solve_step` 默认 `fext=None` 漏传 `device=u.device`，"
        "薄适配器在 CUDA 显式传入设备端零 `fext`；设备端 `A1-opt/A2/A4/A5` 复现原仓完全相同的平面应力内层 Newton（`max_iter=40`）、"
        "Schur 凝聚、全局 Newton 判据（`max|r[free]|/scale ≤ tol`、`max_iter=40`、6 步减半线搜索），参考解取原仓 `analytic` CPU FP64 终态 `(u, α)`。\n"
        "- FP32 组：平面应力内层容差与全局 Newton 容差放宽为 `1e-4`（不替代 FP64 主线）；"
        "原仓 `gauss_response` 内部 `plane_stress_return` 硬编码默认 `tol=1e-11*σ_y`，在 FP32 下不可达故会跑满 40 步内迭代；"
        "另 PyTorch 2.11 `jacfwd` 在 FP32 输入下会将 `torch.where` 切线提升为 FP64，设备端适配器将其显式转回目标 `dtype`。"
    )
    headline = ab.summarize(rec, args.out, repro_cmd=repro, title=meta["title"], notes=notes)
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
