#!/usr/bin/env python3
"""C08 — 1D 隐式 Burgers DG：彩色种子稀疏雅科夫组装 vs 矩阵无关 GMRES（TensorDG @ 222292e5ff34，#975+#976）。

四层实测：
  1. local_jvp:      3-单元 P2 Burgers 模板残差方向导数 A0–A5 + 矩阵形式对照 A4-Jrev/A5-Jrev + 代理标量正反向
  2. assembly:       整域彩色种子块三对角雅科夫组装（N=48/384/3072/12288，与 benchmarks/adnum_c08.py 一致）
  3. matfree_action: 整域矩阵无关方向导数作用（与 assembly 同规模档直接对照）
  4. solver_direct / solver_matfree: 完整 Crank-Nicolson 隐式 Newton 求解器双路径（直接求解 vs 块 Jacobi 预处理 GMRES）
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C08"
REPO = "TensorDG"
SHA12 = "222292e5ff34"
SRC_DIR = f"{REPO}-{SHA12}"


def _gpu_ctx(devices):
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


def gmres_givens(matvec, b, *, rtol=1e-10, atol=1e-13, restart=40, max_restarts=20, precond=None):
    """纯 PyTorch 右预处理 GMRES(m)（Givens 旋转早停，CPU/CUDA 无拷贝，判据 max(rtol*||b||, atol) 与 scipy 一致）。"""
    dev, dt = b.device, b.dtype
    n = b.numel()
    x = torch.zeros_like(b)
    bn = float(torch.linalg.vector_norm(b).item())
    tol = max(atol, rtol * bn)
    if bn <= tol:
        return x, {"converged": True, "iterations": 0, "residual": bn}
    M = precond if precond is not None else (lambda v: v)
    total_it = 0
    for _ in range(max_restarts):
        r = b - matvec(x)
        beta = float(torch.linalg.vector_norm(r).item())
        if not math.isfinite(beta):
            return x, {"converged": False, "iterations": total_it, "residual": beta}
        if beta <= tol:
            return x, {"converged": True, "iterations": total_it, "residual": beta}
        m = min(restart, n)
        V = torch.zeros((m + 1, n), dtype=dt, device=dev)
        R_rows = [[0.0] * m for _ in range(m + 1)]
        cs = [0.0] * m
        sn = [0.0] * m
        g = [0.0] * (m + 1)
        g[0] = beta
        V[0] = r / beta
        k_done = 0
        for j in range(m):
            w = matvec(M(V[j]))
            h_col = []
            for i in range(j + 1):
                hij = torch.dot(V[i], w)
                w = w - hij * V[i]
                h_col.append(hij)
            h_next = float(torch.linalg.vector_norm(w).item())
            col = [float(v.item()) for v in h_col] + [h_next]
            k_done = j + 1
            total_it += 1
            if h_next > 1e-15:
                V[j + 1] = w / h_next
            for i in range(j):
                t = cs[i] * col[i] + sn[i] * col[i + 1]
                col[i + 1] = -sn[i] * col[i] + cs[i] * col[i + 1]
                col[i] = t
            a_val, b_val = col[j], col[j + 1]
            denom = math.hypot(a_val, b_val)
            if denom == 0.0:
                cs[j], sn[j] = 1.0, 0.0
            else:
                cs[j], sn[j] = a_val / denom, b_val / denom
            col[j] = cs[j] * a_val + sn[j] * b_val
            col[j + 1] = 0.0
            for i in range(j + 2):
                R_rows[i][j] = col[i]
            g[j + 1] = -sn[j] * g[j]
            g[j] = cs[j] * g[j]
            if abs(g[j + 1]) <= tol or h_next <= 1e-15:
                break
        R_t = torch.tensor([row[:k_done] for row in R_rows[:k_done]], dtype=dt, device=dev)
        g_t = torch.tensor(g[:k_done], dtype=dt, device=dev)
        if float(R_t.diagonal().abs().min().item()) > 1e-14:
            y = torch.linalg.solve_triangular(R_t, g_t.unsqueeze(1), upper=True).squeeze(1)
        else:
            y = torch.linalg.lstsq(R_t, g_t).solution
        x = x + M(torch.mv(V[:k_done].T, y))
        res = float(torch.linalg.vector_norm(b - matvec(x)).item())
        if not math.isfinite(res):
            return x, {"converged": False, "iterations": total_it, "residual": res}
        if res <= tol:
            return x, {"converged": True, "iterations": total_it, "residual": res}
    res = float(torch.linalg.vector_norm(b - matvec(x)).item())
    return x, {"converged": math.isfinite(res) and res <= tol, "iterations": total_it, "residual": res}


def csr_to_blocks(csr, n, m):
    """从 scipy CSR 矩阵提取周期块三对角张量 (n, 3, m, m)，便于与设备端块张量精确对拍。"""
    blocks = torch.zeros((n, 3, m, m), dtype=torch.float64)
    dense = csr.toarray()
    for c in range(n):
        r0 = c * m
        for s_idx, nb in enumerate(((c - 1) % n, c, (c + 1) % n)):
            c0 = nb * m
            blocks[c, s_idx] = torch.from_numpy(dense[r0:r0 + m, c0:c0 + m])
    return blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--asm-cells", type=int, nargs="+", default=[48, 384, 3072, 12288])
    ap.add_argument("--solve-cells", type=int, nargs="+", default=[16, 32, 64])
    ap.add_argument("--solve-steps", type=int, default=None)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    import matched_paths
    args = matched_paths.arguments(ap)

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensordg.burgers_1d import _operators, burgers_error, initial_profile
    from tensordg.burgers_implicit import BurgersImplicitOperator, solve_burgers_implicit

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#975+#976",
        "title": "1D Implicit Burgers DG (Colored-Seed Assembly vs Matrix-Free GMRES)",
        "threads": n_threads, "sizes": args.sizes, "asm_cells": args.asm_cells,
        "solve_cells": args.solve_cells, "solve_steps": args.solve_steps,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")

    # 缓存 P2 模态算子（h=1/64 仅用于局部 3-单元模板缩放）
    op_cache = {}

    def get_p2_ops(dev, dt, h):
        key = (str(dev), dt, h)
        if key not in op_cache:
            nodes, w, phi, dphi, left, right = _operators(2, dev, dt)
            sc = (2.0 * torch.arange(3, device=dev, dtype=dt) + 1.0) / h
            op_cache[key] = (nodes, w, phi, dphi, left, right, sc)
        return op_cache[key]

    # 设备无关的整域 Burgers DG RHS（无空张量/原地循环写入，兼容 jvp 与 torch.compile）
    def burgers_rhs_dev(u, w, phi, dphi, left, right, scale):
        at_q = u @ phi.T
        vol = torch.einsum("cq,q,qk->ck", 0.5 * at_q.square(), w, dphi)
        r_tr = u @ right
        l_tr = u @ left
        nb_l = l_tr.roll(-1, dims=0)
        alpha = torch.maximum(r_tr.abs(), nb_l.abs())
        flux_r = 0.25 * (r_tr.square() + nb_l.square()) - 0.5 * alpha * (nb_l - r_tr)
        flux_l = flux_r.roll(1, dims=0)
        return scale[None, :] * (vol - flux_r[:, None] * right[None, :] + flux_l[:, None] * left[None, :])

    def burgers_blocks_analytic_dev(u, w, phi, dphi, left, right, scale, *, diagonal_only=False):
        a = u @ right
        b = (u @ left).roll(-1, dims=0)
        alpha = torch.maximum(a.abs(), b.abs())
        abs_a, abs_b = a.abs(), b.abs()
        da = torch.where(abs_a > abs_b, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * a.sign()
        db = torch.where(abs_b > abs_a, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * b.sign()
        fa = 0.5 * (a + alpha - (b - a) * da)
        fb = 0.5 * (b - alpha - (b - a) * db)
        vol = torch.einsum("cq,q,qk,ql->ckl", u @ phi.T, w, dphi, phi)
        ll = torch.outer(left, left)
        rr = torch.outer(right, right)
        center = vol - fa[:, None, None] * rr + fb.roll(1, dims=0)[:, None, None] * ll
        if diagonal_only:
            return center * scale[None, :, None]
        lr = torch.outer(left, right)
        rl = torch.outer(right, left)
        blk_l = fa.roll(1, dims=0)[:, None, None] * lr
        blk_r = -fb[:, None, None] * rl
        return torch.stack((blk_l, center, blk_r), dim=1) * scale[None, None, :, None]

    def burgers_jvp_analytic_dev(u, v, w, phi, dphi, left, right, scale):
        """直接矩阵无关解析方向导数（无需组装 (n,3,m,m) 块矩阵）。"""
        at_q = u @ phi.T
        vq = v @ phi.T
        vol = torch.einsum("cq,q,qk->ck", at_q * vq, w, dphi)
        a = u @ right
        b = (u @ left).roll(-1, dims=0)
        va = v @ right
        vb = (v @ left).roll(-1, dims=0)
        abs_a, abs_b = a.abs(), b.abs()
        alpha = torch.maximum(abs_a, abs_b)
        da = torch.where(abs_a > abs_b, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * a.sign()
        db = torch.where(abs_b > abs_a, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * b.sign()
        fa = 0.5 * (a + alpha - (b - a) * da)
        fb = 0.5 * (b - alpha - (b - a) * db)
        df_r = fa * va + fb * vb
        df_l = df_r.roll(1, dims=0)
        return scale[None, :] * (vol - df_r[:, None] * right[None, :] + df_l[:, None] * left[None, :])

    # 1) 局部 3-单元 P2 模板残差 JVP（打包输入 (B, 9) = [u_{c-1}(3), u_c(3), u_{c+1}(3)] -> 中心单元残差 (B, 3)）
    H_LOCAL = 1.0 / 64.0

    def sample_stencil(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        u9 = torch.randn(B, 9, dtype=torch.float64, generator=g)
        v9 = torch.randn(B, 9, dtype=torch.float64, generator=g)
        return (u9.to(device=device, dtype=dtype), v9.to(device=device, dtype=dtype))

    def stencil_primal_batch(u9):
        _, w, phi, dphi, left, right, sc = get_p2_ops(u9.device, u9.dtype, H_LOCAL)
        u_l, u_c, u_r = u9[:, 0:3], u9[:, 3:6], u9[:, 6:9]
        at_q = u_c @ phi.T
        vol = torch.einsum("bq,q,qk->bk", 0.5 * at_q.square(), w, dphi)
        a_r, b_r = u_c @ right, u_r @ left
        al_r = torch.maximum(a_r.abs(), b_r.abs())
        fl_r = 0.25 * (a_r.square() + b_r.square()) - 0.5 * al_r * (b_r - a_r)
        a_l, b_l = u_l @ right, u_c @ left
        al_l = torch.maximum(a_l.abs(), b_l.abs())
        fl_l = 0.25 * (a_l.square() + b_l.square()) - 0.5 * al_l * (b_l - a_l)
        return sc[None, :] * (vol - fl_r[:, None] * right[None, :] + fl_l[:, None] * left[None, :])

    def stencil_primal_single(u1):
        _, w, phi, dphi, left, right, sc = get_p2_ops(u1.device, u1.dtype, H_LOCAL)
        u_l, u_c, u_r = u1[0:3], u1[3:6], u1[6:9]
        at_q = (phi * u_c[None, :]).sum(dim=-1)
        vol = ((0.5 * at_q * at_q * w)[:, None] * dphi).sum(dim=0)
        a_r, b_r = (u_c * right).sum(), (u_r * left).sum()
        fl_r = 0.25 * (a_r * a_r + b_r * b_r) - 0.5 * torch.maximum(a_r.abs(), b_r.abs()) * (b_r - a_r)
        a_l, b_l = (u_l * right).sum(), (u_c * left).sum()
        fl_l = 0.25 * (a_l * a_l + b_l * b_l) - 0.5 * torch.maximum(a_l.abs(), b_l.abs()) * (b_l - a_l)
        return sc * (vol - fl_r * right + fl_l * left)

    def stencil_jvp_single(u1, v1):
        return torch.func.jvp(stencil_primal_single, (u1,), (v1,))[1]

    def stencil_analytic_jvp(u9, v9):
        _, w, phi, dphi, left, right, sc = get_p2_ops(u9.device, u9.dtype, H_LOCAL)
        u_l, u_c, u_r = u9[:, 0:3], u9[:, 3:6], u9[:, 6:9]
        v_l, v_c, v_r = v9[:, 0:3], v9[:, 3:6], v9[:, 6:9]
        vol = torch.einsum("bq,q,qk->bk", (u_c @ phi.T) * (v_c @ phi.T), w, dphi)

        def rusanov_df(a, b, va, vb):
            abs_a, abs_b = a.abs(), b.abs()
            al = torch.maximum(abs_a, abs_b)
            da = torch.where(abs_a > abs_b, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * a.sign()
            db = torch.where(abs_b > abs_a, 1.0, torch.where(abs_a == abs_b, 0.5, 0.0)) * b.sign()
            fa = 0.5 * (a + al - (b - a) * da)
            fb = 0.5 * (b - al - (b - a) * db)
            return fa * va + fb * vb

        dfl_r = rusanov_df(u_c @ right, u_r @ left, v_c @ right, v_r @ left)
        dfl_l = rusanov_df(u_l @ right, u_c @ left, v_l @ right, v_c @ left)
        return sc[None, :] * (vol - dfl_r[:, None] * right[None, :] + dfl_l[:, None] * left[None, :])

    def blocks_to_dense(blocks):
        """将周期块三对角 (n, 3, m, m) 组装为稠密 (n*m, n*m) 供设备端直接求解。"""
        n_c, _, m_c, _ = blocks.shape
        dev, dt = blocks.device, blocks.dtype
        ndof = n_c * m_c
        K = torch.zeros((ndof, ndof), dtype=dt, device=dev)
        c_idx = torch.arange(n_c, device=dev)
        nbs = torch.stack(((c_idx - 1) % n_c, c_idx, (c_idx + 1) % n_c), dim=1)  # (n, 3)
        m_idx = torch.arange(m_c, device=dev)
        rows = (c_idx[:, None, None, None] * m_c + m_idx[None, None, :, None]).expand(n_c, 3, m_c, m_c)
        cols = (nbs[:, :, None, None] * m_c + m_idx[None, None, None, :]).expand(n_c, 3, m_c, m_c)
        K.view(-1).index_add_(0, (rows * ndof + cols).reshape(-1), blocks.reshape(-1))
        return K

    with _gpu_ctx(args.devices):
        # 1) 局部 3-单元模板 JVP A0–A5 + 矩阵形式对照 + 代理标量正反向
        ab.bench_jvp(
            rec, case=CASE, kind="local_jvp",
            sample=sample_stencil, primal_batch=stencil_primal_batch,
            jvp_single=stencil_jvp_single, a1_opt=stencil_analytic_jvp,
            a1_orig=None, primal_single=stencil_primal_single,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 2) 整域彩色种子块三对角组装 vs 矩阵无关作用（与 benchmarks/adnum_c08.py 同规模档）
        for n in args.asm_cells:
            op = BurgersImplicitOperator(n, degree=2)
            m = op.m
            ndof = n * m
            slabel = f"N={n}(dof={ndof})"
            u_cpu = torch.randn(n, m, dtype=torch.float64, generator=torch.Generator().manual_seed(23))
            v_cpu = torch.randn(n, m, dtype=torch.float64, generator=torch.Generator().manual_seed(31))
            with torch.no_grad():
                ref_blocks = op._analytic(u_cpu)
                ref_rhs = op.rhs(u_cpu)
                _, w64, phi64, dphi64, l64, r64, sc64 = get_p2_ops(torch.device("cpu"), torch.float64, op.h)
                ref_jvp = burgers_jvp_analytic_dev(u_cpu, v_cpu, w64, phi64, dphi64, l64, r64, sc64)
                chk_blk = ab.rel_err(burgers_blocks_analytic_dev(u_cpu, w64, phi64, dphi64, l64, r64, sc64), ref_blocks)
                chk_jvp = ab.rel_err(
                    torch.einsum("csij,csj->ci", ref_blocks, torch.stack((v_cpu.roll(1, 0), v_cpu, v_cpu.roll(-1, 0)), dim=1)),
                    ref_jvp,
                )
            rec.meta.setdefault("ref_check", {})[f"{CASE}:assembly:{slabel}"] = {
                "a1_opt_vs_a1_orig": chk_blk, "jvp_vs_blocks": chk_jvp,
            }
            ab.log(f"ref-check {CASE} assembly {slabel}: blk={chk_blk:.2e}, jvp={chk_jvp:.2e}")
            seeds_cpu = op._colored_seeds()

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    u_d = u_cpu.to(device=dev, dtype=dt)
                    v_d = v_cpu.to(device=dev, dtype=dt)
                    seeds_d = seeds_cpu.to(device=dev, dtype=dt)
                    seed_idx_d = op.seed_indices.to(dev)
                    cell_idx_d = op.cell_indices.to(dev)
                    _, w_d, phi_d, dphi_d, l_d, r_d, sc_d = get_p2_ops(dev, dt, op.h)

                    # 原仓 op.jacobian 强制 CPU FP64 + scipy CSR
                    if dev.type == "cpu" and dt == torch.float64:
                        ref_csr_data = torch.from_numpy(op.jacobian(u_cpu, backend="analytic").toarray()) if n <= 384 else None

                        def _repo_asm(bk):
                            csr = op.jacobian(u_cpu, backend=bk)
                            return torch.from_numpy(csr.toarray()) if ref_csr_data is not None else torch.from_numpy(csr.data)

                        ref_for_repo = ref_csr_data if ref_csr_data is not None else torch.from_numpy(
                            op.jacobian(u_cpu, backend="analytic").data
                        )
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                            fn=lambda: _repo_asm("analytic"), ref=ref_for_repo,
                            reps=min(args.reps, 7), budget=30.0,
                            extra_note="repo BurgersImplicitOperator.jacobian (CPU scipy CSR)",
                        )
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                            fn=lambda: _repo_asm("ad"), ref=ref_for_repo,
                            reps=min(args.reps, 7), budget=30.0,
                            extra_note="repo colored-seed vmap(jvp) -> scipy CSR",
                        )
                    else:
                        for m_o, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method=m_o, cls=cls_o,
                                note="repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR",
                            )

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: burgers_blocks_analytic_dev(u_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                        ref=ref_blocks, reps=args.reps, budget=30.0,
                        extra_note="device analytic block-tridiagonal (n,3,3,3)",
                    )

                    def asm_fd():
                        h = 1e-6 if dt == torch.float64 else 1e-3
                        eps = h * u_d.abs().max().clamp_min(1.0)
                        acts = torch.func.vmap(
                            lambda s: (burgers_rhs_dev(u_d + eps * s, w_d, phi_d, dphi_d, l_d, r_d, sc_d)
                                       - burgers_rhs_dev(u_d - eps * s, w_d, phi_d, dphi_d, l_d, r_d, sc_d)) / (2.0 * eps)
                        )(seeds_d)
                        return acts[seed_idx_d, cell_idx_d, :].transpose(-1, -2)

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=asm_fd, ref=ref_blocks, reps=args.reps, budget=30.0,
                        extra_note=f"colored-seed FD ({op.ncolors} colors x {m} modes)",
                    )

                    def asm_ad_dyn(uu, sds, s_idx, c_idx, w_, phi_, dphi_, l_, r_, sc_):
                        acts = torch.func.vmap(
                            lambda s: torch.func.jvp(
                                lambda y: burgers_rhs_dev(y, w_, phi_, dphi_, l_, r_, sc_), (uu,), (s,)
                            )[1]
                        )(sds)
                        return acts[s_idx, c_idx, :].transpose(-1, -2)

                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: asm_ad_dyn(u_d, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                        ref=ref_blocks, reps=args.reps, budget=30.0,
                        extra_note=f"device colored-seed vmap(jvp) ({op.ncolors*m} seeds)",
                    )
                    if dev.type == "cuda":
                        c_asm, lab, c_s, first = comp.get(
                            (dt_name, "colored_asm_ad"),
                            [("compile(colored_vmap_jvp)", asm_ad_dyn, "outer")],
                            (u_d, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d), cdev,
                        )
                        if c_asm is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_asm=c_asm: c_asm(
                                    u_d, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                                ref=ref_blocks, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for assembly A5 (see compile_failures)",
                            )

                    # 同规模档整域矩阵无关 JVP 作用对照
                    ab.record_method(
                        rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=lambda: burgers_rhs_dev(u_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                        ref=ref_rhs, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: burgers_jvp_analytic_dev(u_d, v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                        extra_note="direct matrix-free analytic JVP",
                    )

                    def mf_fd():
                        h = 1e-5 if dt == torch.float64 else 1e-3
                        eps = h * u_d.abs().max().clamp_min(1.0) / v_d.abs().max().clamp_min(1e-12)
                        return (burgers_rhs_dev(u_d + eps * v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d)
                                - burgers_rhs_dev(u_d - eps * v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d)) / (2.0 * eps)

                    ab.record_method(
                        rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=mf_fd, ref=ref_jvp, reps=args.reps, budget=30.0,
                    )

                    def mf_ad_dyn(uu, vv, w_, phi_, dphi_, l_, r_, sc_):
                        return torch.func.jvp(
                            lambda y: burgers_rhs_dev(y, w_, phi_, dphi_, l_, r_, sc_), (uu,), (vv,)
                        )[1]

                    ab.record_method(
                        rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: mf_ad_dyn(u_d, v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                    )
                    if dev.type == "cuda":
                        c_mf, lab, c_s, first = comp.get(
                            (dt_name, "matfree_jvp_ad"),
                            [("compile(jvp(burgers_rhs))", mf_ad_dyn, "outer")],
                            (u_d, v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d), cdev,
                        )
                        if c_mf is not None:
                            ab.record_method(
                                rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_mf=c_mf: c_mf(u_d, v_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                                ref=ref_jvp, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="matfree_action", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for matfree_action A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        # 3) 完整 Crank-Nicolson 隐式 Burgers Newton 求解器（矩阵形式直接求解 vs 矩阵无关 GMRES）
        phys_checks = {}
        final_time = 0.1
        for n in args.solve_cells:
            nsteps = args.solve_steps if args.solve_steps is not None else round(0.1 * (n ** 1.5) / 0.25)
            op = BurgersImplicitOperator(n, degree=2)
            m = op.m
            ndof = n * m
            slabel = f"N={n}(dof={ndof},steps={nsteps})"
            x_ref, ref_u, info_ref = solve_burgers_implicit(
                n, degree=2, final_time=final_time, nsteps=nsteps,
                derivative_backend="analytic", tolerance=1e-11, max_iterations=15, linear_backend="direct",
            )
            b_err = burgers_error(x_ref, ref_u, final_time)["relative_l2"]
            phys_checks[f"N{n}_steps{nsteps}"] = {
                "relative_l2": b_err, "mass_drift": info_ref["mass_drift"],
                "max_final_residual": info_ref["max_final_residual"],
            }
            ab.log(f"{CASE} physics-check solver {slabel}: rel_l2={b_err:.3e}, mass_drift={info_ref['mass_drift']:.2e}")

            dt_step = final_time / nsteps
            seeds_cpu = op._colored_seeds()
            nodes64, w64, phi64, _, _, _ = _operators(2, torch.device("cpu"), torch.float64)
            centers = (torch.arange(n, dtype=torch.float64) + 0.5) * op.h
            u0_cpu = ((initial_profile(centers[:, None] + 0.5 * op.h * nodes64[None, :]) * w64) @ phi64) * (op.scale * op.h * 0.5)

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    tol_newton = 1e-11 if dt == torch.float64 else 1e-4
                    gmres_rtol = 1e-10 if dt == torch.float64 else 1e-5
                    gmres_atol = 1e-13 if dt == torch.float64 else 1e-6
                    u0 = u0_cpu.to(device=dev, dtype=dt)
                    seeds_d = seeds_cpu.to(device=dev, dtype=dt)
                    seed_idx_d = op.seed_indices.to(dev)
                    cell_idx_d = op.cell_indices.to(dev)
                    _, w_d, phi_d, dphi_d, l_d, r_d, sc_d = get_p2_ops(dev, dt, op.h)
                    eye_full = torch.eye(ndof, dtype=dt, device=dev)
                    eye_m = torch.eye(m, dtype=dt, device=dev)

                    def run_cn_direct(blocks_fn):
                        u = u0.clone()
                        for _ in range(nsteps):
                            prev = u.clone()
                            old_rhs = burgers_rhs_dev(prev, w_d, phi_d, dphi_d, l_d, r_d, sc_d)
                            cand = prev.clone()
                            for it in range(16):
                                r = cand - prev - 0.5 * dt_step * (
                                    burgers_rhs_dev(cand, w_d, phi_d, dphi_d, l_d, r_d, sc_d) + old_rhs
                                )
                                rn = float(r.abs().max().item())
                                if not math.isfinite(rn):
                                    raise RuntimeError("Newton did not converge: non-finite residual")
                                if rn <= tol_newton:
                                    break
                                if it == 15:
                                    raise RuntimeError(f"Newton did not converge: residual={rn:.3e}")
                                J = eye_full - 0.5 * dt_step * blocks_to_dense(blocks_fn(cand))
                                du = torch.linalg.solve(J, -r.reshape(-1)).reshape_as(cand)
                                accepted = False
                                for ls in range(12):
                                    trial = cand + (0.5 ** ls) * du
                                    tr = trial - prev - 0.5 * dt_step * (
                                        burgers_rhs_dev(trial, w_d, phi_d, dphi_d, l_d, r_d, sc_d) + old_rhs
                                    )
                                    if float(tr.abs().max().item()) < rn:
                                        cand = trial
                                        accepted = True
                                        break
                                if not accepted:
                                    raise RuntimeError("Newton line search did not converge")
                            u = cand
                        return u

                    def run_cn_matfree(jvp_fn):
                        u = u0.clone()
                        for _ in range(nsteps):
                            prev = u.clone()
                            old_rhs = burgers_rhs_dev(prev, w_d, phi_d, dphi_d, l_d, r_d, sc_d)
                            cand = prev.clone()
                            for it in range(16):
                                r = cand - prev - 0.5 * dt_step * (
                                    burgers_rhs_dev(cand, w_d, phi_d, dphi_d, l_d, r_d, sc_d) + old_rhs
                                )
                                rn = float(r.abs().max().item())
                                if not math.isfinite(rn):
                                    raise RuntimeError("Newton did not converge: non-finite residual")
                                if rn <= tol_newton:
                                    break
                                if it == 15:
                                    raise RuntimeError(f"Newton did not converge: residual={rn:.3e}")
                                diag = eye_m - 0.5 * dt_step * burgers_blocks_analytic_dev(
                                    cand, w_d, phi_d, dphi_d, l_d, r_d, sc_d, diagonal_only=True
                                )
                                lu, piv = torch.linalg.lu_factor(diag)

                                def precond(vec):
                                    q = vec.reshape(n, m, 1)
                                    return torch.linalg.lu_solve(lu, piv, q).reshape(-1)

                                def matvec(vec):
                                    q = vec.reshape(n, m)
                                    return (q - 0.5 * dt_step * jvp_fn(cand, q)).reshape(-1)

                                du_flat, gm_info = gmres_givens(
                                    matvec, -r.reshape(-1),
                                    rtol=gmres_rtol, atol=gmres_atol,
                                    restart=min(40, ndof), max_restarts=20, precond=precond,
                                )
                                if not gm_info["converged"]:
                                    raise RuntimeError(f"GMRES did not converge: res={gm_info['residual']:.3e}")
                                du = du_flat.reshape_as(cand)
                                accepted = False
                                for ls in range(12):
                                    trial = cand + (0.5 ** ls) * du
                                    tr = trial - prev - 0.5 * dt_step * (
                                        burgers_rhs_dev(trial, w_d, phi_d, dphi_d, l_d, r_d, sc_d) + old_rhs
                                    )
                                    if float(tr.abs().max().item()) < rn:
                                        cand = trial
                                        accepted = True
                                        break
                                if not accepted:
                                    raise RuntimeError("Newton line search did not converge")
                            u = cand
                        return u

                    if args.paired_out:
                        def analytic(c, q):
                            return burgers_jvp_analytic_dev(c, q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)

                        def ad(c, q):
                            return torch.func.jvp(
                                lambda y: burgers_rhs_dev(y, w_d, phi_d, dphi_d, l_d, r_d, sc_d),
                                (c,), (q,),
                            )[1]

                        matched_paths.compare(args, CASE, SRC_DIR, SHA12, slabel, analytic, ad,
                                              run_cn_matfree, ref_u, phys_checks[f"N{n}_steps{nsteps}"])
                        continue

                    # --- 路径 A：solver_direct（矩阵形式直接求解） ---
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                            fn=lambda n=n, nsteps=nsteps: solve_burgers_implicit(
                                n, degree=2, final_time=final_time, nsteps=nsteps,
                                derivative_backend="analytic", linear_backend="direct",
                            )[1],
                            ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo spsolve direct (CPU FP64); tol=1e-11",
                        )
                        ab.record_method(
                            rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                            fn=lambda n=n, nsteps=nsteps: solve_burgers_implicit(
                                n, degree=2, final_time=final_time, nsteps=nsteps,
                                derivative_backend="ad", linear_backend="direct",
                            )[1],
                            ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo colored-AD + spsolve direct; tol=1e-11",
                        )
                    else:
                        for m_o, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method=m_o, cls=cls_o,
                                note="repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve",
                            )

                    ab.record_method(
                        rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: run_cn_direct(
                            lambda c: burgers_blocks_analytic_dev(c, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device dense solve + analytic blocks; tol={tol_newton:.0e}",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: run_cn_direct(
                            lambda c: asm_ad_dyn(c, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device dense solve + colored-seed vmap(jvp); tol={tol_newton:.0e}",
                    )
                    if dev.type == "cuda":
                        c_asm, lab, c_s, first = comp.get(
                            (dt_name, "colored_asm_ad"),
                            [("compile(colored_vmap_jvp)", asm_ad_dyn, "outer")],
                            (u0, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d), cdev,
                        )
                        if c_asm is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_asm=c_asm: run_cn_direct(
                                    lambda c: c_asm(c, seeds_d, seed_idx_d, cell_idx_d, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                                ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                                compile_s=c_s if first else None,
                                extra_note=f"device dense solve + {lab}; tol={tol_newton:.0e}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver_direct", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for solver_direct A5 (see compile_failures)",
                            )

                    # --- 路径 B：solver_matfree（矩阵无关块 Jacobi 预处理 GMRES） ---
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                            fn=lambda n=n, nsteps=nsteps: solve_burgers_implicit(
                                n, degree=2, final_time=final_time, nsteps=nsteps,
                                derivative_backend="analytic", linear_backend="matrixfree",
                            )[1],
                            ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo scipy gmres matrixfree (CPU FP64); tol=1e-11",
                        )
                        ab.record_method(
                            rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                            fn=lambda n=n, nsteps=nsteps: solve_burgers_implicit(
                                n, degree=2, final_time=final_time, nsteps=nsteps,
                                derivative_backend="ad", linear_backend="matrixfree",
                            )[1],
                            ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo scipy gmres + jvp matrixfree; tol=1e-11",
                        )
                    else:
                        for m_o, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method=m_o, cls=cls_o,
                                note="repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres",
                            )

                    ab.record_method(
                        rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: run_cn_matfree(
                            lambda c, q: burgers_jvp_analytic_dev(c, q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + analytic JVP; tol={tol_newton:.0e}",
                    )

                    def _fd_step_jvp(c, q):
                        h = 1e-5 if dt == torch.float64 else 1e-3
                        eps = h * c.abs().max().clamp_min(1.0) / q.abs().max().clamp_min(1e-12)
                        return (burgers_rhs_dev(c + eps * q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)
                                - burgers_rhs_dev(c - eps * q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)) / (2.0 * eps)

                    ab.record_method(
                        rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=lambda: run_cn_matfree(_fd_step_jvp),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + FD action; tol={tol_newton:.0e}",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: run_cn_matfree(lambda c, q: mf_ad_dyn(c, q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + jvp action; tol={tol_newton:.0e}",
                    )
                    if dev.type == "cuda":
                        c_mf, lab, c_s, first = comp.get(
                            (dt_name, "matfree_jvp_ad"),
                            [("compile(jvp(burgers_rhs))", mf_ad_dyn, "outer")],
                            (u0, u0, w_d, phi_d, dphi_d, l_d, r_d, sc_d), cdev,
                        )
                        if c_mf is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_mf=c_mf: run_cn_matfree(
                                    lambda c, q: c_mf(c, q, w_d, phi_d, dphi_d, l_d, r_d, sc_d)),
                                ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                                compile_s=c_s if first else None,
                                extra_note=f"device Givens-GMRES + {lab}; tol={tol_newton:.0e}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver_matfree", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for solver_matfree A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    if args.paired_out:
        return matched_paths.finish(args)

    repro = f"python scripts/run_c08.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="1D Implicit Burgers DG (Colored-Seed Assembly vs Matrix-Free GMRES)",
        notes=(
            "- `local_jvp`：`size=B` 为 3-单元 P2 Burgers 模板样本数（打包输入 `(B,9)` -> 中心单元残差 `(B,3)`），"
            "评测 A0–A5 方向导数、全雅科夫矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||R||^2` 正反向开销比；\n"
            "- `assembly` vs `matfree_action`：`size=3*N` 为 P2 模态自由度（`N=48/384/3072/12288`，与 `benchmarks/adnum_c08.py` 一致）；"
            "`assembly` 对比 5 色×3 模态彩色种子稀疏块三对角组装，`matfree_action` 对比单次矩阵无关 JVP 作用；"
            "原仓 `BurgersImplicitOperator.jacobian` 依赖 CPU FP64 与 scipy CSR，在 CUDA 与 FP32 下如实记 `UNSUPPORTED`；\n"
            "- `solver_direct` vs `solver_matfree`：`size=3*N`，完整 Crank-Nicolson 隐式 Burgers（`final_time=0.1, nsteps=round(0.1*N^1.5/0.25)`），"
            "保留矩阵形式直接求解与矩阵无关块 Jacobi 预处理 GMRES 双路径；原仓 scipy 路径在 CUDA/FP32 下如实 `UNSUPPORTED`；\n"
            "- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-11`、上限 15 步、12 次折半线搜索；"
            "右预处理 Givens GMRES(min(40,3N)) 判据 `||b-Ax||_2 <= max(1e-10*||b||_2, 1e-13)`，最多 20 次重启，块对角解析 LU 预处理）；"
            "FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-5, atol=1e-6` 并单列，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
