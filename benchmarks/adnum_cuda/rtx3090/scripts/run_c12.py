#!/usr/bin/env python3
"""C12 — D2Q9 LBM 局部碰撞线性化与 von Neumann 稳定性分析（TensorLBM @ ec13847a5d5e）。

三层实测：
  1. local_op_bgk / local_op_mrt: 批量 D2Q9 碰撞雅科夫 d(f^post)/df (B,9,9) 与代理标量一阶梯度
  2. spectral_scan: 全 (tau, Ma) × (n_theta × n_theta) 波矢网格 von Neumann 谱半径扫描
  3. rollout: 20 步周期盒模态回放的切线性演化（矩阵无关 JVP vs 逐格点雅科夫矩阵形式对照）
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import numpy as np
import torch

CASE = "C12"
REPO = "TensorLBM"
SHA12 = "ec13847a5d5e"
SRC_DIR = f"{REPO}-{SHA12}"


def _gpu_ctx(devices):
    """独立运行时持 GPU 锁；已被 withgpu.sh 等父进程持锁或纯 CPU 运行时跳过。"""
    if "cuda" not in devices or not torch.cuda.is_available():
        return contextlib.nullcontext()
    owner_file = "locks/gpu0/owner"
    try:
        owner_pid = int(open(owner_file).read().split()[0])
        pid = os.getpid()
        for _ in range(16):
            if pid == owner_pid:
                return contextlib.nullcontext()
            if pid <= 1:
                break
            with open(f"/proc/{pid}/stat") as f:
                s = f.read()
            pid = int(s[s.rfind(")") + 2:].split()[1])
    except Exception:
        pass
    return ab.GpuLock()


def make_collision_kernels(op_np, D2Q9_C, W_EXACT):
    """为指定碰撞矩阵缓存设备常量，构造无主机同步的解析雅科夫与碰撞映射。"""
    cache = {}

    def consts(device, dtype):
        key = (str(device), dtype)
        if key not in cache:
            op = torch.tensor(op_np, dtype=dtype, device=device)
            c = D2Q9_C.to(device=device, dtype=dtype)
            w = torch.tensor(W_EXACT, dtype=dtype, device=device)
            eye9 = torch.eye(9, dtype=dtype, device=device)
            cache[key] = (op, c, w, eye9)
        return cache[key]

    def collide_fast(f):
        op, c, w, _ = consts(f.device, f.dtype)
        flat = f.reshape(-1, 9)
        rho = flat.sum(dim=-1, keepdim=True)
        u = (flat @ c) / rho
        cu = u @ c.T
        u2 = (u * u).sum(dim=-1, keepdim=True)
        feq = w * rho * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
        out = flat - (flat - feq) @ op.T
        return out.reshape_as(f)

    def collide_single(f1):
        op, c, w, _ = consts(f1.device, f1.dtype)
        rho = f1.sum()
        u = (f1 @ c) / rho
        cu = c @ u
        u2 = (u * u).sum()
        feq = w * rho * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
        return f1 - (f1 - feq) @ op.T

    def analytic_opt(f):
        op, c, w, eye9 = consts(f.device, f.dtype)
        flat = f.reshape(-1, 9)
        rho = flat.sum(dim=-1, keepdim=True)
        u = (flat @ c) / rho
        cu = u @ c.T
        u2 = (u * u).sum(dim=-1, keepdim=True)
        a = w * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
        b = w[None, :, None] * ((3.0 + 9.0 * cu)[..., None] * c - 3.0 * u[:, None, :])
        jeq = a[..., None] + b @ (c - u[:, None, :]).transpose(-1, -2)
        jac = eye9 - (op @ (eye9 - jeq))
        return jac.reshape(*f.shape[:-1], 9, 9)

    def scalar_surrogate(f):
        y = collide_fast(f)
        return 0.5 * y.pow(2).sum(dim=-1)

    def scalar_grad_analytic(f):
        y = collide_fast(f)
        J = analytic_opt(f)
        return torch.einsum("bij,bi->bj", J, y)

    return consts, collide_fast, collide_single, analytic_opt, scalar_surrogate, scalar_grad_analytic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--coll-kinds", nargs="+", default=["bgk", "mrt"], choices=["bgk", "mrt"])
    ap.add_argument("--scan-grids", type=int, nargs="+", default=[17, 33, 65])
    ap.add_argument("--rollout-sizes", type=int, nargs="+", default=[16, 32, 64])
    ap.add_argument("--rollout-steps", type=int, default=20)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorlbm.d2q9 import C as D2Q9_C, W_EXACT
    from tensorlbm.stability import von_neumann as vn
    from tensorlbm.stability.collision_linearization import collision_jacobian_batch, collision_map

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#3396",
        "title": "D2Q9 LBM Collision Linearization & von Neumann Stability",
        "threads": n_threads, "sizes": args.sizes, "coll_kinds": args.coll_kinds,
        "scan_grids": args.scan_grids, "rollout_sizes": args.rollout_sizes,
        "rollout_steps": args.rollout_steps,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")
    shifts = [(int(cx), int(cy)) for cx, cy in vn.CVEL]

    def sample_eq(B, dtype, device, seed):
        rng = np.random.default_rng(seed)
        f_np = vn.equilibrium(
            np.ones(B, dtype=np.float64),
            rng.uniform(-0.09, 0.09, B),
            rng.uniform(-0.09, 0.09, B),
        ).T.copy()
        return (torch.tensor(f_np, dtype=dtype, device=device),)

    with _gpu_ctx(args.devices):
        # 1) 局部碰撞算子 A0–A5（BGK 与 MRT，tau=0.8，与 examples/adnum_c12.py 一致）
        for coll_kind in args.coll_kinds:
            op_np = vn.Collision(coll_kind, 0.8).operator_matrix()
            consts, collide_fast, collide_single, analytic_opt, scalar_surr, scalar_grad = (
                make_collision_kernels(op_np, D2Q9_C, W_EXACT)
            )

            def a1_orig(f, _consts=consts):
                op, _, _, _ = _consts(f.device, f.dtype)
                return collision_jacobian_batch(f, op, backend="analytic")

            def f_batch_repo(f, _consts=consts):
                op, _, _, _ = _consts(f.device, f.dtype)
                return collision_map(f, op)

            ab.bench_local(
                rec, case=CASE, kind=f"local_op_{coll_kind}",
                sample=sample_eq, f_batch=f_batch_repo, f_single=collide_single,
                a1_orig=a1_orig, a1_opt=analytic_opt, a3_orig=None,
                scalar_fn=scalar_surr, scalar_grad_analytic=scalar_grad,
                sizes=args.sizes, devices=args.devices, dtypes=dtypes,
                reps=args.reps, budget=40.0, max_single=40.0,
            )

        # 2) 全参数网格 von Neumann 谱扫描（tau in (.45,.55,.8,1.2) x Ma in (0,.15,.35) x n_theta^2）
        taus = (0.45, 0.55, 0.8, 1.2)
        machs = (0.0, 0.15, 0.35)
        pairs = [(tau, ma) for tau in taus for ma in machs]
        scan_coll_kind = "mrt" if "mrt" in args.coll_kinds else args.coll_kinds[0]
        base_f_np = np.stack([
            vn.equilibrium(np.array(1.0), np.array(ma / math.sqrt(3.0)), np.array(0.0))
            for _, ma in pairs
        ], axis=0)  # (12, 9)
        ops_np = np.stack([vn.Collision(scan_coll_kind, tau).operator_matrix() for tau, _ in pairs], axis=0)  # (12, 9, 9)
        colls_cpu = [(vn.Collision(scan_coll_kind, tau), (ma / math.sqrt(3.0), 0.0)) for tau, ma in pairs]

        for n_theta in args.scan_grids:
            k_np = np.linspace(0.0, math.pi, n_theta)
            n_pts = len(pairs) * n_theta * n_theta
            slabel = f"K={n_theta}x{n_theta}(pts={n_pts})"
            ref_lam = torch.tensor(
                np.stack([vn.lambda_max_grid(c, k_np, k_np, u, derivative_backend="analytic") for c, u in colls_cpu], axis=0),
                dtype=torch.float64,
            )

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    cdt = torch.complex128 if dt == torch.float64 else torch.complex64

                    # 原仓 NumPy 路径仅支持 CPU FP64
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n_pts, method="A1-orig", cls="analytic",
                            fn=lambda k_np=k_np: torch.tensor(
                                np.stack([vn.lambda_max_grid(c, k_np, k_np, u, derivative_backend="analytic")
                                          for c, u in colls_cpu], axis=0), dtype=torch.float64),
                            ref=ref_lam, reps=min(args.reps, 7), budget=30.0,
                            extra_note=f"repo NumPy von_neumann.lambda_max_grid ({scan_coll_kind})",
                        )
                        ab.record_method(
                            rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n_pts, method="A4-orig", cls="ad",
                            fn=lambda k_np=k_np: torch.tensor(
                                np.stack([vn.lambda_max_grid(c, k_np, k_np, u, derivative_backend="ad")
                                          for c, u in colls_cpu], axis=0), dtype=torch.float64),
                            ref=ref_lam, reps=min(args.reps, 7), budget=30.0,
                            extra_note=f"repo NumPy+Torch AD lambda_max_grid ({scan_coll_kind})",
                        )
                    else:
                        for m_orig, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_pts, method=m_orig, cls=cls_o,
                                note="repo von_neumann.lambda_max_grid is NumPy CPU FP64-only",
                            )

                    # 设备端纯 PyTorch 批量谱扫描（同物理设置与波矢网格）
                    f_base = torch.tensor(base_f_np, dtype=dt, device=dev)
                    ops_d = torch.tensor(ops_np, dtype=dt, device=dev)
                    c_d = D2Q9_C.to(device=dev, dtype=dt)
                    w_d = torch.tensor(W_EXACT, dtype=dt, device=dev)
                    eye9 = torch.eye(9, dtype=dt, device=dev)
                    k_t = torch.linspace(0.0, math.pi, n_theta, dtype=dt, device=dev)
                    phase_angle = k_t[:, None, None] * c_d[None, None, :, 0] + k_t[None, :, None] * c_d[None, None, :, 1]
                    phase = torch.exp((-1j * phase_angle).to(cdt))  # (nt, nt, 9)

                    def eq_jac_analytic(f):
                        rho = f.sum(dim=-1, keepdim=True)
                        u = (f @ c_d) / rho
                        cu = u @ c_d.T
                        u2 = (u * u).sum(dim=-1, keepdim=True)
                        a = w_d * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
                        b = w_d[None, :, None] * ((3.0 + 9.0 * cu)[..., None] * c_d - 3.0 * u[:, None, :])
                        return a[..., None] + b @ (c_d - u[:, None, :]).transpose(-1, -2)

                    def feq_single(f1):
                        rho = f1.sum()
                        u = (f1 @ c_d) / rho
                        cu = c_d @ u
                        u2 = (u * u).sum()
                        return w_d * rho * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)

                    eq_jac_ad_rev = torch.func.vmap(torch.func.jacrev(feq_single))

                    def scan_with(jeq_fn):
                        jeq = jeq_fn(f_base)
                        p_mat = eye9 - torch.bmm(ops_d, eye9 - jeq)  # (12, 9, 9)
                        a_mat = phase[None, :, :, :, None] * p_mat[:, None, None, :, :].to(cdt)
                        mu = torch.linalg.eigvals(a_mat)
                        return mu.abs().max(dim=-1).values

                    ab.record_method(
                        rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_pts, method="A1-opt", cls="analytic",
                        fn=lambda: scan_with(eq_jac_analytic), ref=ref_lam,
                        reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"device batched eigvals ({scan_coll_kind})",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_pts, method="A4-rev", cls="ad",
                        fn=lambda: scan_with(eq_jac_ad_rev), ref=ref_lam,
                        reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"device batched eigvals + vmap(jacrev) ({scan_coll_kind})",
                    )
                    if dev.type == "cuda":
                        c_jeq, lab, c_s, first = comp.get(
                            (dt_name, "scan_jeq_ad"),
                            [("compile(vmap(jacrev(feq)))", eq_jac_ad_rev, "outer"),
                             ("vmap(compile(jacrev(feq)))",
                              torch.func.vmap(torch.compile(torch.func.jacrev(feq_single), dynamic=True, fullgraph=False)),
                              "none")],
                            (f_base,), cdev,
                        )
                        if c_jeq is not None:
                            ab.record_method(
                                rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_pts, method="A5", cls="ad",
                                fn=lambda c_jeq=c_jeq: scan_with(c_jeq), ref=ref_lam,
                                reps=min(args.reps, 7), budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="spectral_scan", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_pts, method="A5",
                                note="torch.compile failed for spectral_scan A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        # 3) 20 步周期盒模态回放切线性演化（与 examples/adnum_c12.py 同物理设置）
        roll_coll_kind = "mrt" if "mrt" in args.coll_kinds else args.coll_kinds[0]
        roll_coll = vn.Collision(roll_coll_kind, 0.8)
        roll_op_np = roll_coll.operator_matrix()
        consts_r, collide_fast_r, collide_single_r, analytic_opt_r, _, _ = make_collision_kernels(
            roll_op_np, D2Q9_C, W_EXACT
        )
        steps = args.rollout_steps
        phys_checks = {}

        def stream_grid(post):
            return torch.stack([torch.roll(post[..., i], shifts[i], (0, 1)) for i in range(9)], dim=-1)

        def step_primal(f):
            return stream_grid(collide_fast_r(f))

        def rollout_analytic_ref(f0, df0):
            f, df = f0, df0
            for _ in range(steps):
                J = analytic_opt_r(f)
                post = collide_fast_r(f)
                dpost = torch.einsum("xyij,xyj->xyi", J, df)
                f = stream_grid(post)
                df = stream_grid(dpost)
            return f, df

        for N in args.rollout_sizes:
            ndof = N * N * 9
            slabel = f"N={N}(dof={ndof})"
            u0 = (0.05, 0.0)
            kx, ky = 2.0 * math.pi / N, 4.0 * math.pi / N
            a_mat = vn.amplification_matrix(kx, ky, roll_coll, u0, derivative_backend="analytic")
            vals, vecs = np.linalg.eig(a_mat)
            idx = int(np.argmax(np.abs(vals)))
            mu_dom, vec = vals[idx], vecs[:, idx]
            x_g, y_g = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
            phase_np = np.exp(1j * (kx * x_g + ky * y_g))
            base_np = vn.equilibrium(np.array(1.0), np.array(u0[0]), np.array(u0[1]))
            pert_np = np.real(phase_np[..., None] * vec)
            f0_cpu = torch.tensor(base_np + 1e-6 * pert_np, dtype=torch.float64)
            df0_cpu = torch.tensor(pert_np, dtype=torch.float64)

            with torch.no_grad():
                ref_f, ref_df = rollout_analytic_ref(f0_cpu, df0_cpu)
            # 物理自检：非线性模态回放 20 步后傅里叶幅值与特征值 mu^steps 吻合
            init_mode = np.mean((f0_cpu.numpy() - base_np) * phase_np.conj()[..., None], axis=(0, 1))
            final_mode = np.mean((ref_f.numpy() - base_np) * phase_np.conj()[..., None], axis=(0, 1))
            target_mode = init_mode * (mu_dom ** steps)
            modal_err = float(np.linalg.norm(final_mode - target_mode) / np.linalg.norm(target_mode))
            phys_checks[f"modal_replay_{roll_coll_kind}_N{N}"] = modal_err
            ab.log(f"{CASE} physics-check modal_replay N={N}: modal_rel_err={modal_err:.3e}")

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    f0 = f0_cpu.to(device=dev, dtype=dt)
                    df0 = df0_cpu.to(device=dev, dtype=dt)
                    op_d, c_d, w_d, _ = consts_r(dev, dt)

                    def run_primal():
                        f = f0
                        for _ in range(steps):
                            f = step_primal(f)
                        return f

                    def run_a1_opt():
                        f, df = f0, df0
                        for _ in range(steps):
                            J = analytic_opt_r(f)
                            post = collide_fast_r(f)
                            dpost = torch.einsum("xyij,xyj->xyi", J, df)
                            f = stream_grid(post)
                            df = stream_grid(dpost)
                        return f, df

                    def run_fd():
                        eps = 1e-6 if dt == torch.float64 else 1e-3
                        f_p = f0 + eps * df0
                        f_m = f0 - eps * df0
                        f_c = f0
                        for _ in range(steps):
                            f_p = step_primal(f_p)
                            f_m = step_primal(f_m)
                            f_c = step_primal(f_c)
                        return f_c, (f_p - f_m) / (2.0 * eps)

                    def step_jvp(f, df):
                        return torch.func.jvp(step_primal, (f,), (df,))

                    def run_a4_jvp():
                        f, df = f0, df0
                        for _ in range(steps):
                            f, df = step_jvp(f, df)
                        return f, df

                    jac_site = torch.func.vmap(torch.func.jacrev(collide_single_r))

                    def run_a4_jrev():
                        f, df = f0, df0
                        for _ in range(steps):
                            J = jac_site(f.reshape(-1, 9)).reshape(N, N, 9, 9)
                            post = collide_fast_r(f)
                            dpost = torch.einsum("xyij,xyj->xyi", J, df)
                            f = stream_grid(post)
                            df = stream_grid(dpost)
                        return f, df

                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=run_primal, ref=ref_f, reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps primal collide-stream ({roll_coll_kind})",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=run_a1_opt, ref=(ref_f, ref_df), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps analytic tangent ({roll_coll_kind})",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=run_fd, ref=(ref_f, ref_df), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps central FD",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=run_a4_jvp, ref=(ref_f, ref_df), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps matrix-free jvp",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4-Jrev", cls="ad",
                        fn=run_a4_jrev, ref=(ref_f, ref_df), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps site-wise vmap(jacrev) matvec (matrix-form contrast)",
                    )
                    if dev.type == "cuda":
                        # 独立闭包避免 Dynamo 捕获外层可变状态
                        def _step_jvp_dyn(f, df, _op=op_d, _c=c_d, _w=w_d):
                            def _primal(x):
                                flat = x.reshape(-1, 9)
                                rho = flat.sum(dim=-1, keepdim=True)
                                u = (flat @ _c) / rho
                                cu = u @ _c.T
                                u2 = (u * u).sum(dim=-1, keepdim=True)
                                feq = _w * rho * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
                                post = (flat - (flat - feq) @ _op.T).reshape_as(x)
                                return torch.stack([torch.roll(post[..., i], shifts[i], (0, 1)) for i in range(9)], dim=-1)
                            return torch.func.jvp(_primal, (f,), (df,))

                        c_step, lab, c_s, first = comp.get(
                            (dt_name, "rollout_step_jvp"),
                            [("compile(jvp(collide_stream))", _step_jvp_dyn, "outer")],
                            (f0, df0), cdev,
                        )
                        if c_step is not None:
                            def run_a5(c_step=c_step):
                                f, df = f0, df0
                                for _ in range(steps):
                                    f, df = c_step(f, df)
                                return f, df

                            ab.record_method(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=run_a5, ref=(ref_f, ref_df), reps=min(args.reps, 7), budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for rollout A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    repro = f"python scripts/run_c12.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="D2Q9 LBM Collision Linearization & von Neumann Stability",
        notes=(
            "- `local_op_bgk` / `local_op_mrt`：`size=B` 为独立 D2Q9 格点数（与 `examples/adnum_c12.py` 同一平衡态采样 `u~U(-0.09,0.09)`、`tau=0.8`）；"
            "`A1-orig` 为原仓 `collision_jacobian_batch(..., backend='analytic')`（含主机同步校验与每步 `C.to`/`W_EXACT` 分配）；"
            "`A1-opt` 缓存设备常量并去除主机同步，保持完全相同的解析雅科夫代数；`local_op_*_scalar` 采用代理目标 `J=0.5*||f^post||^2` 及其解析梯度 `A1g-opt`；\n"
            "- `spectral_scan`：`size=12*n_theta^2` 为 `(tau∈{0.45,0.55,0.8,1.2}×Ma∈{0,0.15,0.35})×(n_theta×n_theta)` 波矢网格总点数；"
            "原仓 `von_neumann.lambda_max_grid` 为 NumPy CPU FP64 实现，在 CUDA 与 FP32 下如实记为 `UNSUPPORTED`；"
            "`A1-opt`/`A4-rev`/`A5` 为等价纯 PyTorch 设备端批量 `eigvals` 扫描（同一碰撞矩阵与波矢离散）；\n"
            "- `rollout`：`size=9*N^2` 为 `N×N` 周期盒总分布自由度，沿用 `examples/adnum_c12.py` 20 步模态回放设置（`u0=(0.05,0)`、`kx=2π/N, ky=4π/N`、`amp=1e-6`），"
            "对比矩阵无关 `A4`（`jvp`）、逐格点雅科夫矩阵形式 `A4-Jrev`（`vmap(jacrev)`）与编译版 `A5`；\n"
            "- FP32 组单独列示，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
