#!/usr/bin/env python3
"""C03 — 可压缩 Neo-Hookean 有限应变超弹性（TensorFEM @ 340929e596c4）。

三层实测：
  1. local_op: 本构切线 dP/dF (B,3,3,3,3) 与标量应变能一阶梯度 P=dψ/dF (B,3,3)
  2. assembly: TET4 总拉格朗日有限应变单元组装（内力 + 一致切线）
  3. solver:   完整自适应增量 Newton 平衡路径求解（solve_finite_elastic_path）
"""
import argparse
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C03"
REPO = "TensorFEM"
SHA12 = "340929e596c4"
SRC_DIR = f"{REPO}-{SHA12}"
YOUNG = 1000.0
POISSON = 0.3
MU = YOUNG / (2.0 * (1.0 + POISSON))
LAM = YOUNG * POISSON / ((1.0 + POISSON) * (1.0 - 2.0 * POISSON))


def det_inv_t_3x3(F):
    """纯逐元素 3x3 行列式与逆转置（代数等价于 det/inv.T，无 cuSOLVER 批量 LU 启动开销）。"""
    a00, a01, a02 = F[..., 0, 0], F[..., 0, 1], F[..., 0, 2]
    a10, a11, a12 = F[..., 1, 0], F[..., 1, 1], F[..., 1, 2]
    a20, a21, a22 = F[..., 2, 0], F[..., 2, 1], F[..., 2, 2]
    c00 = a11 * a22 - a12 * a21
    c01 = a12 * a20 - a10 * a22
    c02 = a10 * a21 - a11 * a20
    c10 = a21 * a02 - a22 * a01
    c11 = a22 * a00 - a20 * a02
    c12 = a20 * a01 - a21 * a00
    c20 = a01 * a12 - a02 * a11
    c21 = a02 * a10 - a00 * a12
    c22 = a00 * a11 - a01 * a10
    det = a00 * c00 + a01 * c01 + a02 * c02
    inv_det = torch.reciprocal(det)
    cof = torch.stack((
        torch.stack((c00, c01, c02), dim=-1),
        torch.stack((c10, c11, c12), dim=-1),
        torch.stack((c20, c21, c22), dim=-1),
    ), dim=-2)
    return det, cof * inv_det[..., None, None]


def energy_piola_cofactor(F):
    det, H = det_inv_t_3x3(F)
    log_j = torch.log(det)
    energy = 0.5 * MU * ((F * F).sum(dim=(-2, -1)) - 3.0) - MU * log_j + 0.5 * LAM * (log_j * log_j)
    P = MU * (F - H) + (LAM * log_j)[..., None, None] * H
    return energy, P


def analytic_tangent_opt(F):
    """充分优化的解析切线基线：3x3 闭式伴随逆 + 无主机同步 + 外积融合。"""
    det, H = det_inv_t_3x3(F)
    log_j = torch.log(det)
    eye = torch.eye(3, dtype=F.dtype, device=F.device)
    term_eye = MU * (eye[:, None, :, None] * eye[None, :, None, :])
    term_hh = LAM * (H[..., :, :, None, None] * H[..., None, None, :, :])
    c2 = (MU - LAM * log_j)[..., None, None, None, None]
    term_cross = c2 * (H[..., :, None, None, :] * H[..., None, :, :, None]).permute(
        *range(F.ndim - 2), F.ndim - 2, F.ndim, F.ndim - 1, F.ndim + 1
    )
    return term_eye + term_hh + term_cross


def make_bar(n_slabs, stretch, dtype, device, FiniteStrainTet4Model):
    nodes = torch.tensor(
        [(i / n_slabs, y, z) for i in range(n_slabs + 1) for z in (0.0, 1.0) for y in (0.0, 1.0)],
        dtype=dtype, device=device,
    )
    pattern = ((0, 6, 4, 7), (0, 2, 6, 7), (0, 3, 2, 7), (0, 1, 3, 7), (0, 5, 1, 7), (0, 4, 5, 7))
    conn = torch.tensor([[4 * i + j for j in tet] for i in range(n_slabs) for tet in pattern],
                        dtype=torch.long, device=device)
    fixed = [3 * i + d for i in range(len(nodes)) for d in range(3) if d != 0 or i < 4]
    model = FiniteStrainTet4Model(nodes, conn, YOUNG, POISSON, torch.tensor(fixed, dtype=torch.long, device=device))
    p = MU * (stretch - 1.0 / stretch) + LAM * math.log(stretch) / stretch
    force = torch.zeros(model.n_dofs, dtype=dtype, device=device)
    force[-12::3] = p * torch.tensor([1 / 3, 1 / 6, 1 / 6, 1 / 3], dtype=dtype, device=device)
    exact = torch.zeros_like(force)
    exact[::3] = (stretch - 1.0) * nodes[:, 0]
    return model, force, exact, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=[32, 256, 1024, 4096, 16384, 65536, 262144, 524288])
    ap.add_argument("--slabs", type=int, nargs="+", default=[4, 16, 64, 128])
    ap.add_argument("--solve-slabs", type=int, nargs="+", default=[4, 16, 48, 96])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)
    from tensorfem.finite_strain_elasticity import (
        FiniteStrainTet4Model,
        _reference_kinematics,
        assemble_finite_tet4,
        solve_finite_elastic_path,
    )
    from tensorfem.neo_hookean_tangent import energy_piola_unchecked, neo_hookean_material_tangent
    from tensorfem.nonlinear_step import StepState, solve_adaptive

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#1542",
        "title": "Compressible Neo-Hookean Finite-Strain TET4",
        "threads": n_threads, "sizes": args.sizes, "slabs": args.slabs, "solve_slabs": args.solve_slabs,
    }
    rec = ab.Recorder(args.out, meta)

    def sample_F(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        F = torch.eye(3, dtype=torch.float64).expand(B, 3, 3) + 0.08 * torch.randn(B, 3, 3, generator=g, dtype=torch.float64)
        return (F.to(device=device, dtype=dtype),)

    def f_batch(F):
        return energy_piola_unchecked(F, YOUNG, POISSON)[1]

    def f_single(F1):
        return energy_piola_unchecked(F1, YOUNG, POISSON)[1]

    def scalar_energy(F):
        return energy_piola_unchecked(F, YOUNG, POISSON)[0]

    def a1_orig(F):
        return neo_hookean_material_tangent(F, YOUNG, POISSON, backend="analytic")

    def a3_orig(F):
        return neo_hookean_material_tangent(F, YOUNG, POISSON, backend="ad_batch")

    # 定制 A5：代数重写（3x3 闭式伴随）+ 加速卡优化结构化 AD（静态形状 compile / CUDA Graph 择优）。
    def cf_stress_single(F1):
        return energy_piola_cofactor(F1)[1]

    cf_outer = {
        "fwd": torch.func.vmap(torch.func.jacfwd(cf_stress_single)),
        "rev": torch.func.vmap(torch.func.jacrev(cf_stress_single)),
    }
    cdev = torch.device("cuda")

    def pick_a5_tang(dt_name, dt, n_elem, tag_prefix):
        """为固定单元数 n_elem 择优构建闭式伴随切线 A5（静态编译 / CUDA Graph），返回 (fn, label, setup_s)。"""
        g = torch.Generator(device="cpu").manual_seed(7)
        probe64 = torch.eye(3, dtype=torch.float64).expand(n_elem, 3, 3) + 0.08 * torch.randn(n_elem, 3, 3, generator=g, dtype=torch.float64)
        ref = analytic_tangent_opt(probe64).detach().cpu()
        probe = probe64.to(device=cdev, dtype=dt)
        cands = {
            "rev_compile_static": ("A5-rev[compile(static)]", lambda: torch.compile(cf_outer["rev"], dynamic=False, fullgraph=False)),
            "rev_graph": ("A5-rev[cuda_graph]", lambda: ab.graph_capture(cf_outer["rev"], (probe,))),
            "fwd_compile_static": ("A5-fwd[compile(static)]", lambda: torch.compile(cf_outer["fwd"], dynamic=False, fullgraph=False)),
            "fwd_graph": ("A5-fwd[cuda_graph]", lambda: ab.graph_capture(cf_outer["fwd"], (probe,))),
        }
        best = ab._accel_select(cands, ["rev_compile_static", "rev_graph", "fwd_compile_static", "fwd_graph"],
                                (probe,), ref=ref, tol=ab.TOL[("ad", dt_name)], rec=rec, tag=tag_prefix)
        del probe
        if best is None:
            return None, None, None
        return best["fn"], best["label"], best["setup_s"]

    with ab.gpu_lock(args.devices):
        # 1) 本构局部算子 A0–A5 + 标量应变能一阶正反向
        ab.bench_local(
            rec, case=CASE, sample=sample_F, f_batch=f_batch, f_single=f_single,
            a1_orig=a1_orig, a1_opt=analytic_tangent_opt, a3_orig=a3_orig,
            scalar_fn=scalar_energy, scalar_grad_analytic=f_batch,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 额外在 CUDA 上评测代数优化后的 A5-fwd / A5-rev（闭式伴随本构核 + 静态编译 / CUDA Graph 择优）
        if "cuda" in args.devices and torch.cuda.is_available():
            for dt in dtypes:
                dt_name = ab.DT_NAME[dt]
                for B in args.sizes:
                    in64 = sample_F(B, torch.float64, torch.device("cpu"), 42)
                    ref_j = analytic_tangent_opt(*in64).detach().cpu()
                    F_d = ab.to_dev(in64, cdev, dt)[0]
                    for tag in ("rev", "fwd"):
                        best = ab.accel_build(
                            cf_outer[tag], (F_d,), ref=ref_j, tol=ab.TOL[("ad", dt_name)],
                            rec=rec, tag=f"local_op/{dt_name}/B={B}/A5-{tag}",
                        )
                        if best is not None:
                            ab.record_method(
                                rec, case=CASE, kind="local_op", dev=cdev, dt_name=dt_name,
                                size_label=f"B={B}", size=B, method=f"A5-{tag}", cls="ad",
                                fn=lambda f=best["fn"], F_d=F_d: f(F_d), ref=ref_j, reps=args.reps, budget=40.0,
                                compile_s=best["setup_s"], extra_note=f"cofactor kernel; {best['label']}",
                            )
                            del best
                            ab.clear_mem(cdev)
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="local_op", dev=cdev, dt_name=dt_name,
                                size_label=f"B={B}", size=B, method=f"A5-{tag}",
                                note="all A5 cofactor candidates failed (see accel_candidates)")
                    del F_d
                    ab.clear_mem(cdev)

        # 2) TET4 有限应变组装（不同单元数/DOF 规模）
        stretch = 1.2
        for n_slabs in args.slabs:
            m64, f64, u64, _ = make_bar(n_slabs, stretch, torch.float64, torch.device("cpu"), FiniteStrainTet4Model)
            ne = len(m64.elements)
            ndof = m64.n_dofs
            slabel = f"E={ne}(dof={ndof})"
            with torch.no_grad():
                ref_f, ref_k, _, _, _ = assemble_finite_tet4(m64, u64, derivative_backend="analytic")
                ref_asm = (ref_f.detach().cpu(), ref_k.detach().cpu())

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    m, _, u, _ = make_bar(n_slabs, stretch, dt, dev, FiniteStrainTet4Model)
                    grads, vols, edofs = _reference_kinematics(m)
                    eye3 = torch.eye(3, dtype=dt, device=dev)

                    def asm_fast(tang_fn):
                        ue = u[edofs].reshape(-1, 4, 3)
                        F = eye3 + ue.transpose(1, 2) @ grads
                        _, P = energy_piola_cofactor(F)
                        fe = (P @ grads.transpose(1, 2)).transpose(1, 2) * vols[:, None, None]
                        A = tang_fn(F)
                        ke = torch.einsum("eaJ,eiJkL,ebL->eaibk", grads, A, grads).reshape(-1, 12, 12) * vols[:, None, None]
                        return ab.dense_assemble(m.n_dofs, edofs, fe.reshape(-1, 12), ke)

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                        fn=lambda: assemble_finite_tet4(m, u, derivative_backend="analytic")[:2],
                        ref=ref_asm, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: asm_fast(analytic_tangent_opt),
                        ref=ref_asm, reps=args.reps, budget=30.0,
                    )
                    if ne <= 96:
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A3-orig", cls="ad",
                            fn=lambda: assemble_finite_tet4(m, u, derivative_backend="legacy")[:2],
                            ref=ref_asm, reps=min(args.reps, 5), budget=30.0,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4-rev", cls="ad",
                        fn=lambda: assemble_finite_tet4(m, u, derivative_backend="ad_batch")[:2],
                        ref=ref_asm, reps=args.reps, budget=30.0,
                    )
                    if dev.type == "cuda":
                        g_p = torch.Generator(device="cpu").manual_seed(7)
                        p64 = torch.eye(3, dtype=torch.float64).expand(ne, 3, 3) + 0.08 * torch.randn(ne, 3, 3, generator=g_p, dtype=torch.float64)
                        p_ref = analytic_tangent_opt(p64).detach().cpu()
                        p_dev = p64.to(device=dev, dtype=dt)
                        a1_b = ab.accel_build(analytic_tangent_opt, (p_dev,), ref=p_ref, tol=ab.TOL[("analytic", dt_name)],
                                              rec=rec, tag=f"assembly/{dt_name}/{slabel}/A1-opt-c")
                        del p_dev
                        if a1_b is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A1-opt-c", cls="analytic",
                                fn=lambda f=a1_b["fn"]: asm_fast(f),
                                ref=ref_asm, reps=args.reps, budget=30.0,
                                compile_s=a1_b["setup_s"],
                                extra_note=f"precomputed kinematics + A1-opt-c={a1_b['label']}",
                            )
                            del a1_b
                            ab.clear_mem(dev)
                        c_tang, a5_lab, c_su = pick_a5_tang(dt_name, dt, ne, f"assembly/{dt_name}/{slabel}/A5")
                        if c_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda f=c_tang: asm_fast(f),
                                ref=ref_asm, reps=args.reps, budget=30.0,
                                compile_s=c_su,
                                extra_note=f"precomputed kinematics + {a5_lab}",
                            )
                            del c_tang
                    ab.clear_mem(dev)

        # 3) 完整求解器：自适应增量 Newton 平衡路径（含逐相位拆解）
        for n_slabs in args.solve_slabs:
            m64, f64, exact64, _ = make_bar(n_slabs, stretch, torch.float64, torch.device("cpu"), FiniteStrainTet4Model)
            ne = len(m64.elements)
            ndof = m64.n_dofs
            slabel = f"E={ne}(dof={ndof})"
            ref_u = exact64.detach().cpu()

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    m, force, _, _ = make_bar(n_slabs, stretch, dt, dev, FiniteStrainTet4Model)
                    # FP32 组：求解器以 max(首残差,1.0) 为尺度做相对判敛，绝对下限约 1e-5 不可达，故放宽到 1e-3 并单列
                    tol_solve = 1e-9 if dt == torch.float64 else 1e-3
                    grads, vols, edofs = _reference_kinematics(m)
                    eye3 = torch.eye(3, dtype=dt, device=dev)
                    mask = torch.ones(m.n_dofs, dtype=torch.bool, device=dev)
                    mask[m.fixed_dofs] = False
                    free = torch.arange(m.n_dofs, device=dev)[mask]

                    def solve_fast(tang_fn):
                        u_full = torch.zeros_like(force)
                        t_asm = [0.0]

                        def evaluate(q, progress, state):
                            ab.sync(dev)
                            t0 = time.perf_counter()
                            trial = u_full.clone().index_copy(0, free, q)
                            ue = trial[edofs].reshape(-1, 4, 3)
                            F = eye3 + ue.transpose(1, 2) @ grads
                            _, P = energy_piola_cofactor(F)
                            fe = (P @ grads.transpose(1, 2)).transpose(1, 2) * vols[:, None, None]
                            A = tang_fn(F)
                            ke = torch.einsum("eaJ,eiJkL,ebL->eaibk", grads, A, grads).reshape(-1, 12, 12) * vols[:, None, None]
                            f_int, K = ab.dense_assemble(m.n_dofs, edofs, fe.reshape(-1, 12), ke)
                            ab.sync(dev)
                            t_asm[0] += time.perf_counter() - t0
                            return progress * force[free] - f_int[free], K[free][:, free], state

                        st = solve_adaptive(
                            evaluate, StepState(0.0, torch.zeros_like(free, dtype=dt), None),
                            target_factor=1.0, tolerance=tol_solve, max_iterations=25,
                        )
                        return u_full.clone().index_copy(0, free, st.displacement)

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                        fn=lambda: solve_finite_elastic_path(m, force, [1.0], tolerance=tol_solve,
                                                             derivative_backend="analytic")[-1].displacement,
                        ref=ref_u, reps=min(args.reps, 7), budget=45.0,
                        extra_note=f"tol={tol_solve:.0e}",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: solve_fast(analytic_tangent_opt),
                        ref=ref_u, reps=min(args.reps, 7), budget=45.0,
                        extra_note=f"precomputed kinematics + cofactor analytic; tol={tol_solve:.0e}",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4-rev", cls="ad",
                        fn=lambda: solve_finite_elastic_path(m, force, [1.0], tolerance=tol_solve,
                                                             derivative_backend="ad_batch")[-1].displacement,
                        ref=ref_u, reps=min(args.reps, 7), budget=45.0,
                        extra_note=f"tol={tol_solve:.0e}",
                    )
                    if dev.type == "cuda":
                        g_p = torch.Generator(device="cpu").manual_seed(7)
                        p64 = torch.eye(3, dtype=torch.float64).expand(ne, 3, 3) + 0.08 * torch.randn(ne, 3, 3, generator=g_p, dtype=torch.float64)
                        p_ref = analytic_tangent_opt(p64).detach().cpu()
                        p_dev = p64.to(device=dev, dtype=dt)
                        a1_b = ab.accel_build(analytic_tangent_opt, (p_dev,), ref=p_ref, tol=ab.TOL[("analytic", dt_name)],
                                              rec=rec, tag=f"solver/{dt_name}/{slabel}/A1-opt-c")
                        del p_dev
                        if a1_b is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A1-opt-c", cls="analytic",
                                fn=lambda f=a1_b["fn"]: solve_fast(f),
                                ref=ref_u, reps=min(args.reps, 7), budget=45.0,
                                compile_s=a1_b["setup_s"],
                                extra_note=f"precomputed kinematics + A1-opt-c={a1_b['label']}; tol={tol_solve:.0e}",
                            )
                            del a1_b
                            ab.clear_mem(dev)
                        c_tang, a5_lab, c_su = pick_a5_tang(dt_name, dt, ne, f"solver/{dt_name}/{slabel}/A5")
                        if c_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda f=c_tang: solve_fast(f),
                                ref=ref_u, reps=min(args.reps, 7), budget=45.0,
                                compile_s=c_su,
                                extra_note=f"{a5_lab} tangent; tol={tol_solve:.0e}",
                            )
                            del c_tang
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c03.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Compressible Neo-Hookean Finite-Strain TET4",
        notes=(
            "- `A1-orig` 为原仓 `neo_hookean_material_tangent(..., backend='analytic')`（含主机同步校检与 batched `linalg.inv`）；\n"
            "- `A1-opt` 为闭式 3×3 伴随矩阵逆解析基线（同数学表达、无主机同步）；`A1-opt-c` 为同等静态形状 `torch.compile` / CUDA Graph 择优的公平解析基线；\n"
            "- `A5-rev`/`A5-fwd` 为同一闭式伴随本构核 + 加速卡优化结构化 AD（逐档在静态形状 `compile(vmap(jac))` 与 `CUDA Graph` 捕获间按实测择优，全失败才退回动态编译；实际采用的配方记在各行 note 与 `accel_candidates`）；\n"
            "- 完整求解器 FP32 组收敛阈值放宽至 `1e-3`（求解器以 max(首残差,1.0) 为尺度做相对判敛，FP32 下 `1e-5` 不可达）并单列，"
            "不替代 FP64（`1e-9`）主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
