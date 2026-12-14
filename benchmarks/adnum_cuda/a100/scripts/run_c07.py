#!/usr/bin/env python3
"""C07 — 守恒非线性扩散与矩阵无关 Newton-Krylov（TensorBench PR #33, wave1 diffusion, SHA ed1c2e52cfa7）。

三层实测（与原仓 benchmarks/reference/adnum_wave1/benchmark.py & memory_probe.py 同物理设置与判据）：
  1. local_jvp: 单元面通量 F(uL, uR) = (uR - uL) * (1 + alpha * ((uL + uR)/2)^2) 的方向导数 JVP（含代理标量目标一阶正反向）
  2. assembly:  1D 守恒非线性扩散全局残差与矩阵无关 JVP 算子 vs 三色显式三对角雅可比组装（多档网格 n，含峰值显存对照）
  3. solver:    完整 Newton-Krylov (GMRES + 冻结系数三对角预条件 + Armijo 回溯线搜索) 与直接稀疏/三对角求解对照（含逐相位拆解）
"""
import argparse
import contextlib
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import LinearOperator, gmres as scipy_gmres, splu, spsolve
import torch

CASE = "C07"
REPO = "TensorBench"
SHA12 = "ed1c2e52cfa7"
SRC_DIR = f"{REPO}-{SHA12}"
ALPHA_DEFAULT = 10.0


def _ancestor_pids():
    pids = set()
    pid = os.getpid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        try:
            stat = open(f"/proc/{pid}/stat").read()
            pid = int(stat[stat.rfind(")") + 2:].split()[1])
        except Exception:
            break
    return pids


def acquire_gpu_lock(devices, lock_path="locks/gpu0"):
    if "cuda" not in devices:
        return contextlib.nullcontext()
    try:
        owner_pid = int(open(os.path.join(lock_path, "owner")).read().split()[0])
        if owner_pid in _ancestor_pids():
            return contextlib.nullcontext()
    except Exception:
        pass
    return ab.gpu_lock(devices)


@contextlib.contextmanager
def default_fp64():
    prev = torch.get_default_dtype()
    torch.set_default_dtype(torch.float64)
    try:
        yield
    finally:
        torch.set_default_dtype(prev)


def build_diff_source_and_truth(n, alpha, dtype, device):
    """复刻原仓 benchmark.py::problem(n, a, 'diffusion') 的制造解 u*=sin(pi*x) 与独立推导源项。"""
    h = 1.0 / (n + 1)
    x = np.linspace(0.0, 1.0, n + 2)
    t = x[1:-1]
    s = np.sin(np.pi * t)
    c = np.cos(np.pi * t)
    b_np = (np.pi ** 2) * s * (1.0 + alpha * s * s) - 2.0 * alpha * (np.pi ** 2) * s * c * c
    b = torch.tensor(b_np, dtype=dtype, device=device)
    truth = torch.tensor(s, dtype=dtype, device=device)
    return h, b, truth


def build_diff_eval_state(n, dtype, device):
    """组装层非平衡测试态：保持强非线性扩散梯度，同时避免 R(u*)≈O(h^2) 引起的残差相对误差放大。"""
    x = np.linspace(0.0, 1.0, n + 2)[1:-1]
    u_np = 0.6 * np.sin(np.pi * x) + 0.25 * np.sin(2.0 * np.pi * x)
    return torch.tensor(u_np, dtype=dtype, device=device)


def diff_residual_torch(u, b, h, alpha):
    """纯 PyTorch 1D 守恒居中面通量残差，与原仓 residual(u) 逐位一致。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    d = v[1:] - v[:-1]
    m = 0.5 * (v[1:] + v[:-1])
    flux = d * (1.0 + alpha * (m * m))
    return (flux[:-1] - flux[1:]) * (1.0 / (h * h)) - b


def diff_tridiag_analytic_torch(u, h, alpha, frozen=False):
    """纯 PyTorch 解析三对角雅可比 (sub, diag, sup)，与原仓 analytic(u, frozen) 逐位一致。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    d = v[1:] - v[:-1]
    m = 0.5 * (v[1:] + v[:-1])
    inv_h2 = 1.0 / (h * h)
    k = 1.0 + alpha * (m * m)
    if frozen:
        L = (-k) * inv_h2
        R = k * inv_h2
    else:
        z = alpha * m * d
        L = (-k + z) * inv_h2
        R = (k + z) * inv_h2
    return (L[1:-1], R[:-1] - L[1:], -R[1:-1])


def diff_jvp_analytic_torch(u, vec, h, alpha):
    """纯 PyTorch 解析无矩阵方向导数 J(u) @ vec，直接由面通量方向导数算出，不构造显式矩阵。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    dv = torch.cat((z0, vec, z0))
    d = v[1:] - v[:-1]
    m = 0.5 * (v[1:] + v[:-1])
    dd = dv[1:] - dv[:-1]
    dm = 0.5 * (dv[1:] + dv[:-1])
    dflux = dd * (1.0 + alpha * (m * m)) + d * (2.0 * alpha * m * dm)
    return (dflux[:-1] - dflux[1:]) * (1.0 / (h * h))


def diff_jvp_fd_norm_torch(u, vec, b, h, alpha):
    """方向归一化中心差分 JVP（对应原仓 sensitivity.py 归一化配方，避免未归一化 FD 在 GMRES 下发散）。"""
    vn = float(vec.abs().max().item())
    if vn == 0.0:
        return torch.zeros_like(u)
    un = float(u.abs().max().item())
    h_step = 1e-5 if u.dtype == torch.float64 else 1e-3
    eps = h_step * (1.0 + un) / vn
    return (diff_residual_torch(u + eps * vec, b, h, alpha)
            - diff_residual_torch(u - eps * vec, b, h, alpha)) * (0.5 / eps)


def diff_tridiag_colored_fd_torch(u, b, h, alpha, seeds, mask, rows):
    eps = 1e-5 if u.dtype == torch.float64 else 1e-3
    inv2e = 0.5 / eps
    vals = torch.stack([(diff_residual_torch(u + eps * s, b, h, alpha)
                         - diff_residual_torch(u - eps * s, b, h, alpha)) * inv2e for s in seeds], dim=0)
    return (vals[mask[:-1], rows[1:]], vals[mask, rows], vals[mask[1:], rows[:-1]])


def diff_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows):
    def res_only(x):
        return diff_residual_torch(x, b, h, alpha)
    vals = torch.stack([torch.func.jvp(res_only, (u,), (s,))[1] for s in seeds], dim=0)
    return (vals[mask[:-1], rows[1:]], vals[mask, rows], vals[mask[1:], rows[:-1]])


def tridiag_from_csc(A, dtype, device):
    return (
        torch.tensor(A.diagonal(-1), dtype=dtype, device=device),
        torch.tensor(A.diagonal(0), dtype=dtype, device=device),
        torch.tensor(A.diagonal(1), dtype=dtype, device=device),
    )


def tridiag_to_csc(tri):
    sub, diag, sup = tri
    return sp.diags(
        [sub.detach().cpu().numpy(), diag.detach().cpu().numpy(), sup.detach().cpu().numpy()],
        [-1, 0, 1], format="csc",
    )


def solve_tridiag_pcr_torch(tri, rhs):
    """纯 PyTorch 并行循环归约（PCR）三对角求解，全在 CUDA 上无主机同步（冻结系数 SPD 三对角主元严格对角占优）。"""
    sub, diag, sup = tri
    n = diag.numel()
    a = torch.zeros(n, dtype=diag.dtype, device=diag.device)
    c = torch.zeros(n, dtype=diag.dtype, device=diag.device)
    if n > 1:
        a[1:] = sub
        c[:-1] = sup
    b = diag.clone()
    d = rhs.clone()
    stride = 1
    while stride < n:
        a_next = torch.zeros_like(a)
        c_next = torch.zeros_like(c)
        b_next = b.clone()
        d_next = d.clone()
        k_l = a[stride:] / b[:-stride]
        b_next[stride:] = b_next[stride:] - k_l * c[:-stride]
        d_next[stride:] = d_next[stride:] - k_l * d[:-stride]
        a_next[stride:] = -k_l * a[:-stride]
        k_r = c[:-stride] / b[stride:]
        b_next[:-stride] = b_next[:-stride] - k_r * a[stride:]
        d_next[:-stride] = d_next[:-stride] - k_r * d[stride:]
        c_next[:-stride] = -k_r * c[stride:]
        a, b, c, d = a_next, b_next, c_next, d_next
        stride <<= 1
    return d / b


def gmres_torch_fast(matvec, b, *, precond=None, rtol=1e-7, atol=1e-10, restart=30, max_restarts=10,
                     check_every=1):
    """纯 PyTorch 右预条件 GMRES(restart)，含 Givens 旋转实时判敛（支持减少同步频率 check_every）。"""
    dev, dt = b.device, b.dtype
    n = b.numel()
    x = torch.zeros_like(b)
    bn = float(torch.linalg.vector_norm(b).item())
    if bn == 0.0:
        return x, {"converged": True, "iterations": 0, "residual": 0.0}
    tol = max(atol, rtol * bn)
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
        V[0] = r / beta
        # 用 CPU Python float 维护小规模 (m+1)x m Hessenberg 与 Givens 旋转，仅同步内积小标量
        H_host = np.zeros((m + 1, m), dtype=np.float64)
        cs = np.zeros(m, dtype=np.float64)
        sn = np.zeros(m, dtype=np.float64)
        g = np.zeros(m + 1, dtype=np.float64)
        g[0] = beta
        k_done = 0

        for j in range(m):
            z = M(V[j])
            w = matvec(z)
            # 一次批量内积 + 二次正交化保证数值稳定（减少逐行 .item() 同步次数）
            h_col = torch.mv(V[:j + 1], w)
            w = w - torch.mv(V[:j + 1].T, h_col)
            # 再正交化一次提升强非对称扩散 (alpha=10) 精度
            dh = torch.mv(V[:j + 1], w)
            w = w - torch.mv(V[:j + 1].T, dh)
            h_col = h_col + dh
            h_next_t = torch.linalg.vector_norm(w)

            h_np = h_col.detach().cpu().numpy()
            h_next = float(h_next_t.item())
            H_host[:j + 1, j] = h_np
            H_host[j + 1, j] = h_next
            k_done = j + 1
            total_it += 1

            # 应用已有 Givens 旋转
            for i in range(j):
                tmp = cs[i] * H_host[i, j] + sn[i] * H_host[i + 1, j]
                H_host[i + 1, j] = -sn[i] * H_host[i, j] + cs[i] * H_host[i + 1, j]
                H_host[i, j] = tmp
            # 新 Givens 旋转消去 H[j+1, j]
            a_val, b_val = H_host[j, j], H_host[j + 1, j]
            rad = math.hypot(a_val, b_val)
            if rad == 0.0:
                cs[j], sn[j] = 1.0, 0.0
            else:
                cs[j], sn[j] = a_val / rad, b_val / rad
            H_host[j, j] = cs[j] * a_val + sn[j] * b_val
            H_host[j + 1, j] = 0.0
            g[j + 1] = -sn[j] * g[j]
            g[j] = cs[j] * g[j]

            if h_next < 1e-15:
                break
            V[j + 1] = w / h_next_t
            if (k_done % check_every == 0) and abs(g[j + 1]) <= tol:
                break

        # 回代求解上三角 H[:k_done, :k_done] y = g[:k_done]
        y_np = np.linalg.solve(H_host[:k_done, :k_done], g[:k_done])
        y_t = torch.tensor(y_np, dtype=dt, device=dev)
        dx = torch.mv(V[:k_done].T, y_t)
        x = x + M(dx)
        if abs(g[k_done]) <= tol:
            r_chk = b - matvec(x)
            res = float(torch.linalg.vector_norm(r_chk).item())
            if res <= tol:
                return x, {"converged": True, "iterations": total_it, "residual": res}

    r = b - matvec(x)
    res = float(torch.linalg.vector_norm(r).item())
    return x, {"converged": res <= tol, "iterations": total_it, "residual": res}


def newton_diff_solver(n, alpha, dtype, dev, mode, *, jvp_compiled=None, krylov_backend="auto",
                       tol=1e-8, maxit=150):
    """统一非线性扩散 Newton / Newton-Krylov 求解器（与原仓 benchmark.py::solve 同判据与步长规则）。"""
    h, b, truth = build_diff_source_and_truth(n, alpha, dtype, dev)
    rows = torch.arange(n, dtype=torch.long, device=dev)
    mask = rows % 3
    seeds = [(mask == i).to(dtype=dtype) for i in range(3)]
    u = torch.zeros(n, dtype=dtype, device=dev)

    if krylov_backend == "auto":
        # CPU 上沿用 scipy splu+gmres/spsolve（同原仓）；CUDA 上默认纯 PyTorch 设备内 PCR+GMRES
        kb = "scipy" if dev.type == "cpu" else "torch_gpu"
    else:
        kb = krylov_backend

    gmres_rtol = 1e-7 if dtype == torch.float64 else 1e-4
    gmres_atol = 1e-10 if dtype == torch.float64 else 1e-6

    t_res = 0.0
    t_deriv = 0.0
    t_krylov = 0.0
    t_ls = 0.0
    krylov_iters = 0
    backtracks = 0
    hist = []
    inv_sqrt_n = 1.0 / math.sqrt(n)
    converged = False
    fail_reason = None

    def res_only(x):
        return diff_residual_torch(x, b, h, alpha)

    for it in range(maxit + 1):
        ab.sync(dev)
        t0 = time.perf_counter()
        r = diff_residual_torch(u, b, h, alpha)
        rn = float(torch.linalg.vector_norm(r).item()) * inv_sqrt_n
        ab.sync(dev)
        t_res += time.perf_counter() - t0
        hist.append(rn)
        if not math.isfinite(rn):
            fail_reason = "non-finite residual"
            break
        if rn < tol:
            converged = True
            break
        if it == maxit:
            fail_reason = "max outer iterations"
            break

        # ---- 1) 雅可比或预条件构造 ----
        ab.sync(dev)
        t0 = time.perf_counter()
        tri_A = None
        pre_fn = None
        if mode == "analytic_direct":
            tri_A = diff_tridiag_analytic_torch(u, h, alpha, frozen=False)
        elif mode == "frozen_direct":
            tri_A = diff_tridiag_analytic_torch(u, h, alpha, frozen=True)
        elif mode == "fd_color_direct":
            tri_A = diff_tridiag_colored_fd_torch(u, b, h, alpha, seeds, mask, rows)
        elif mode == "ad_color_direct":
            tri_A = diff_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows)
        elif mode in ("analytic_jvp", "fd_jvp", "ad_jvp", "ad_jvp_compiled"):
            tri_pre = diff_tridiag_analytic_torch(u, h, alpha, frozen=True)
            if kb == "scipy":
                pre_lu = splu(tridiag_to_csc(tri_pre))
                pre_fn = pre_lu.solve
            elif kb == "mixed_cpu_precond":
                # 显式混布路径对照：JVP 在 CUDA，预条件 LU 放 CPU
                pre_lu = splu(tridiag_to_csc(tri_pre))
                def _mixed_pre(v, lu=pre_lu):
                    return torch.tensor(lu.solve(v.detach().cpu().numpy()), dtype=dtype, device=dev)
                pre_fn = _mixed_pre
            else:
                # 纯 PyTorch 设备内预条件（全在 GPU 上，无主机往返）
                if n <= 512:
                    sub, diag, sup = tri_pre
                    P_dense = torch.diag(diag) + torch.diag(sub, -1) + torch.diag(sup, 1)
                    lu_fac, piv = torch.linalg.lu_factor(P_dense)
                    pre_fn = lambda v, lu=lu_fac, p=piv: torch.linalg.lu_solve(lu, p, v.unsqueeze(-1)).squeeze(-1)
                else:
                    pre_fn = lambda v, tp=tri_pre: solve_tridiag_pcr_torch(tp, v)
        else:
            raise ValueError(f"unknown mode: {mode}")
        ab.sync(dev)
        t_deriv += time.perf_counter() - t0

        # ---- 2) 线性步（直接求解或无矩阵 GMRES） ----
        ab.sync(dev)
        t0 = time.perf_counter()
        if tri_A is not None:
            if kb == "scipy":
                step_np = spsolve(tridiag_to_csc(tri_A), (-r).detach().cpu().numpy())
                du = torch.tensor(step_np, dtype=dtype, device=dev)
            else:
                if n <= 512:
                    sub, diag, sup = tri_A
                    A_dense = torch.diag(diag) + torch.diag(sub, -1) + torch.diag(sup, 1)
                    du = torch.linalg.solve(A_dense, -r)
                else:
                    du = solve_tridiag_pcr_torch(tri_A, -r)
        else:
            if kb == "scipy":
                np_dt = np.float64 if dtype == torch.float64 else np.float32
                A_csc = tridiag_to_csc(diff_tridiag_analytic_torch(u, h, alpha, frozen=False)) if mode == "analytic_jvp" else None
                def mv_np(v_np):
                    if mode == "analytic_jvp":
                        return (A_csc @ v_np).astype(np_dt, copy=False)
                    vv = torch.tensor(v_np, dtype=dtype, device=dev)
                    if mode == "ad_jvp":
                        return torch.func.jvp(res_only, (u,), (vv,))[1].detach().cpu().numpy().astype(np_dt, copy=False)
                    if mode == "ad_jvp_compiled":
                        return jvp_compiled(u, vv).detach().cpu().numpy().astype(np_dt, copy=False)
                    return diff_jvp_fd_norm_torch(u, vv, b, h, alpha).detach().cpu().numpy().astype(np_dt, copy=False)

                kt_local = [0]
                def cb(_):
                    kt_local[0] += 1

                step_np, info = scipy_gmres(
                    LinearOperator((n, n), matvec=mv_np, dtype=np_dt),
                    (-r).detach().cpu().numpy().astype(np_dt, copy=False),
                    M=LinearOperator((n, n), matvec=lambda v: pre_fn(v.astype(np_dt, copy=False)).astype(np_dt, copy=False), dtype=np_dt),
                    rtol=gmres_rtol, atol=gmres_atol, restart=30, maxiter=10,
                    callback=cb, callback_type="pr_norm",
                )
                krylov_iters += kt_local[0]
                if info != 0:
                    ab.sync(dev)
                    t_krylov += time.perf_counter() - t0
                    fail_reason = f"scipy gmres info={info}"
                    break
                du = torch.tensor(step_np, dtype=dtype, device=dev)
            else:
                def mv_t(vv):
                    if mode == "analytic_jvp":
                        return diff_jvp_analytic_torch(u, vv, h, alpha)
                    if mode == "ad_jvp":
                        return torch.func.jvp(res_only, (u,), (vv,))[1]
                    if mode == "ad_jvp_compiled":
                        return jvp_compiled(u, vv)
                    return diff_jvp_fd_norm_torch(u, vv, b, h, alpha)

                du, ginfo = gmres_torch_fast(
                    mv_t, -r, precond=pre_fn, rtol=gmres_rtol, atol=gmres_atol,
                    restart=30, max_restarts=10, check_every=1,
                )
                krylov_iters += ginfo["iterations"]
                if not ginfo["converged"]:
                    ab.sync(dev)
                    t_krylov += time.perf_counter() - t0
                    fail_reason = f"torch gmres did not converge (res={ginfo['residual']:.2e})"
                    break
        ab.sync(dev)
        t_krylov += time.perf_counter() - t0

        # ---- 3) Armijo 回溯线搜索 ----
        t0 = time.perf_counter()
        accepted = False
        for ls in range(25):
            step_s = 2.0 ** (-ls)
            cand = u + step_s * du
            trial = float(torch.linalg.vector_norm(diff_residual_torch(cand, b, h, alpha)).item()) * inv_sqrt_n
            if trial < rn * (1.0 - 1e-4 * step_s):
                u = cand
                backtracks += ls
                accepted = True
                break
        ab.sync(dev)
        t_ls += time.perf_counter() - t0
        if not accepted:
            fail_reason = "line search rejected"
            break

    rel_truth = float((torch.linalg.vector_norm(u - truth) / torch.linalg.vector_norm(truth)).item())
    return u, {
        "converged": converged,
        "fail_reason": fail_reason,
        "iterations": len(hist) - 1,
        "krylov_iters": krylov_iters,
        "backtracks": backtracks,
        "final_rms": hist[-1] if hist else float("nan"),
        "rel_l2_vs_sin": rel_truth,
        "krylov_backend": kb,
        "t_res_s": t_res,
        "t_deriv_precond_s": t_deriv,
        "t_krylov_linear_s": t_krylov,
        "t_linesearch_s": t_ls,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--n-levels", type=int, nargs="+", default=[31, 127, 1023, 4095, 32767])
    ap.add_argument("--solve-n-levels", type=int, nargs="+", default=[31, 63, 127, 511, 2047])
    ap.add_argument("--alpha", type=float, default=ALPHA_DEFAULT)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    repo_root = ab.use_source(CASE, SRC_DIR, SHA12)
    wave1_dir = os.path.join(repo_root, "benchmarks", "reference", "adnum_wave1")
    if wave1_dir not in sys.path:
        sys.path.insert(0, wave1_dir)
    import benchmark as w1_bench  # noqa: E402
    torch.set_num_threads(n_threads)
    torch.set_default_dtype(torch.float32)

    alpha = float(args.alpha)
    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#33",
        "title": "Conservative Nonlinear Diffusion & Matrix-Free Newton-Krylov",
        "threads": n_threads, "alpha": alpha, "sizes": args.sizes,
        "n_levels": args.n_levels, "solve_n_levels": args.solve_n_levels,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    # ===== 1. 局部面通量 JVP 算子：F(u_L, u_R) = (u_R - u_L) * (1 + alpha * ((u_L + u_R)/2)^2) =====
    def sample_faces(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        # 状态 x: (B, 2) 表示相邻单元 (u_L, u_R)；方向 v: (B, 2) 表示切向量 (du_L, du_R)
        x = torch.randn(B, 2, generator=g, dtype=torch.float64)
        v = torch.randn(B, 2, generator=g, dtype=torch.float64)
        return (x.to(device=device, dtype=dtype), v.to(device=device, dtype=dtype))

    def flux_batch(x):
        uL, uR = x[..., 0], x[..., 1]
        d = uR - uL
        m = 0.5 * (uL + uR)
        return (d * (1.0 + alpha * (m * m))).unsqueeze(-1)

    def flux_single(x1):
        uL, uR = x1[0], x1[1]
        d = uR - uL
        m = 0.5 * (uL + uR)
        return (d * (1.0 + alpha * (m * m))).unsqueeze(-1)

    def flux_jvp_single(x1, v1):
        return torch.func.jvp(flux_single, (x1,), (v1,))[1]

    def flux_jvp_analytic_opt(x, v):
        uL, uR = x[..., 0], x[..., 1]
        vL, vR = v[..., 0], v[..., 1]
        d = uR - uL
        m = 0.5 * (uL + uR)
        dd = vR - vL
        dm = 0.5 * (vL + vR)
        return (dd * (1.0 + alpha * (m * m)) + d * (2.0 * alpha * m * dm)).unsqueeze(-1)

    # 与 h 解耦的单位网格无矩阵 JVP（跨全部 n 仅编译一次，乘 1/h^2 即得真实算子）
    def diff_res_unit(u):
        z0 = u.new_zeros(1)
        v = torch.cat((z0, u, z0))
        d = v[1:] - v[:-1]
        m = 0.5 * (v[1:] + v[:-1])
        flux = d * (1.0 + alpha * (m * m))
        return flux[:-1] - flux[1:]

    def diff_jvp_unit_ad(u, vec):
        return torch.func.jvp(diff_res_unit, (u,), (vec,))[1]

    def diff_jvp_unit_analytic(u, vec):
        z0 = u.new_zeros(1)
        v = torch.cat((z0, u, z0))
        dv = torch.cat((z0, vec, z0))
        d = v[1:] - v[:-1]
        m = 0.5 * (v[1:] + v[:-1])
        dd = dv[1:] - dv[:-1]
        dm = 0.5 * (dv[1:] + dv[:-1])
        dflux = dd * (1.0 + alpha * (m * m)) + d * (2.0 * alpha * m * dm)
        return dflux[:-1] - dflux[1:]

    def make_jvp_operator(h_val, unit_fn=diff_jvp_unit_ad):
        inv_h2 = 1.0 / (h_val * h_val)
        return lambda u, vec: unit_fn(u, vec) * inv_h2

    with acquire_gpu_lock(args.devices):
        # ----- Layer 1: local_jvp + local_jvp_scalar -----
        ab.bench_jvp(
            rec, case=CASE, sample=sample_faces, primal_batch=flux_batch, primal_single=flux_single,
            jvp_single=flux_jvp_single, a1_opt=flux_jvp_analytic_opt,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_jvp", size_prefix="B=", reps=args.reps, budget=40.0, max_single=40.0,
            include_jac_contrast=True,
        )

        # ----- Layer 2: assembly (显式三对角组装 vs 矩阵无关 JVP，覆盖 memory_probe 规模 4095/32767) -----
        for n in args.n_levels:
            slabel = f"n={n}"
            h64, b64, truth64 = build_diff_source_and_truth(n, alpha, torch.float64, torch.device("cpu"))
            u64 = build_diff_eval_state(n, torch.float64, torch.device("cpu"))
            v64 = torch.linspace(-1.0, 1.0, n, dtype=torch.float64)
            with torch.no_grad():
                ref_r = diff_residual_torch(u64, b64, h64, alpha).detach().cpu()
                ref_tri = tuple(t.detach().cpu() for t in diff_tridiag_analytic_torch(u64, h64, alpha, frozen=False))
                ref_jv = diff_jvp_analytic_torch(u64, v64, h64, alpha).detach().cpu()

            # 与原仓 problem(n, a, 'diffusion') 交叉核验（CPU FP64）
            with default_fp64():
                R_w1, J_w1, C_w1, _, _ = w1_bench.problem(n, alpha, "diffusion")
                A_w1 = J_w1(u64)
                jvp_op64 = make_jvp_operator(h64)
                chk = {
                    "torch_jvp_vs_repo_Av": ab.safe_rel_err(ref_jv, torch.tensor(A_w1 @ v64.numpy(), dtype=torch.float64)),
                    "ad_jvp_vs_analytic": ab.safe_rel_err(jvp_op64(u64, v64), ref_jv),
                    "torch_tri_vs_repo_csc": ab.safe_rel_err(ref_tri, tridiag_from_csc(A_w1, torch.float64, torch.device("cpu"))),
                }
                if n <= 4095:
                    chk["repo_ad_color_vs_analytic"] = ab.rel_err(
                        tridiag_from_csc(C_w1(u64, "ad"), torch.float64, torch.device("cpu")), ref_tri
                    )
            rec.meta.setdefault("ref_check", {})[f"{CASE}:assembly:{slabel}"] = chk
            ab.log(f"ref-check {CASE} assembly {slabel}: " + ", ".join(f"{k}={v:.2e}" if isinstance(v, float) else f"{k}={v}" for k, v in chk.items()))

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    h, b, truth = build_diff_source_and_truth(n, alpha, dt, dev)
                    u = build_diff_eval_state(n, dt, dev)
                    vec = torch.linspace(-1.0, 1.0, n, dtype=dt, device=dev)
                    rows = torch.arange(n, dtype=torch.long, device=dev)
                    mask = rows % 3
                    seeds = [(mask == i).to(dtype=dt) for i in range(3)]
                    jvp_op = make_jvp_operator(h)

                    # A0: 残差前向
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A0", cls="primal",
                        fn=lambda: diff_residual_torch(u, b, h, alpha), ref=ref_r,
                        reps=args.reps, budget=30.0,
                    )
                    # A1-orig: 原仓 analytic_jvp（scipy CSC 构造 + A@v，CPU FP64 only）
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            fn=lambda: torch.tensor(J_w1(u) @ vec.numpy(), dtype=torch.float64), ref=ref_jv,
                            reps=args.reps, budget=30.0, extra_note="repo explicit CSC build + matvec",
                        )
                    else:
                        ab.record_unsupported(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            note="repo analytic() + CSC matvec is CPU FP64 only",
                        )
                    # A1-opt: 纯 PyTorch 矩阵无关解析 JVP
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A1-opt", cls="analytic",
                        fn=lambda: diff_jvp_analytic_torch(u, vec, h, alpha), ref=ref_jv,
                        reps=args.reps, budget=30.0, extra_note="matrix-free analytic JVP",
                    )
                    if dev.type == "cuda":
                        a1c_unit, _lab, c_s, first = comp.get(
                            (dname, dt_name, "a1_jvp_unit"),
                            [("torch.compile", diff_jvp_unit_analytic, "outer")],
                            (u, vec), dev,
                        )
                        if a1c_unit is not None:
                            a1c_op = make_jvp_operator(h, a1c_unit)
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A1-opt-c", cls="analytic",
                                fn=lambda op=a1c_op: op(u, vec), ref=ref_jv,
                                reps=args.reps, budget=30.0, compile_s=c_s if first else None,
                                extra_note="torch.compile(matrix-free analytic JVP, dynamic=True)",
                            )
                    # A2: 方向归一化中心差分 JVP（对应 sensitivity.py）
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A2", cls="fd",
                        fn=lambda: diff_jvp_fd_norm_torch(u, vec, b, h, alpha), ref=ref_jv,
                        reps=args.reps, budget=30.0, extra_note="direction-normalized central FD-JVP",
                    )
                    # A3-orig: 显式三色 JVP 构造三对角雅可比（对照矩阵形态的时间/显存代价）
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A3-orig", cls="ad",
                        fn=lambda: diff_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows),
                        ref=ref_tri, reps=args.reps, budget=30.0,
                        extra_note="explicit 3-color AD Jacobian assembly (3 JVP passes + tridiag storage)",
                    )
                    # A4: 矩阵无关单次 torch.func.jvp（不建图不存矩阵）
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A4", cls="ad",
                        fn=lambda: jvp_op(u, vec), ref=ref_jv,
                        reps=args.reps, budget=30.0, extra_note="matrix-free torch.func.jvp (zero graph retention)",
                    )
                    # A5: 编译后的矩阵无关 JVP
                    if dev.type == "cuda":
                        c_jvp_unit, lab_j, c_s, first = comp.get(
                            (dname, dt_name, "a5_jvp_unit"),
                            [("compile(jvp(res_unit))", diff_jvp_unit_ad, "outer")],
                            (u, vec), dev,
                        )
                        if c_jvp_unit is not None:
                            c_jvp_op = make_jvp_operator(h, c_jvp_unit)
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5", cls="ad",
                                fn=lambda op=c_jvp_op: op(u, vec), ref=ref_jv,
                                reps=args.reps, budget=30.0, compile_s=c_s if first else None,
                                extra_note=f"A5={lab_j} (matrix-free compiled JVP, dynamic=True)",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5",
                                note="torch.compile(jvp) failed (see compile_failures)",
                            )
                    ab.clear_mem(dev)

        # ----- Layer 3: solver (完整非线性扩散 Newton / Newton-Krylov 求解与相位拆解) -----
        for n in args.solve_n_levels:
            slabel = f"n={n}"
            u_ref, info_ref = newton_diff_solver(
                n, alpha, torch.float64, torch.device("cpu"), "analytic_direct", krylov_backend="scipy", tol=1e-8
            )
            with default_fp64():
                w1_res = w1_bench.solve(n, alpha, "diffusion", "analytic")
            u_ref_cpu = u_ref.detach().cpu()
            chk_s = {
                "analytic_steps_match_repo": 0.0 if info_ref["iterations"] == w1_res["iterations"] else float(abs(info_ref["iterations"] - w1_res["iterations"])),
                "analytic_rel_l2_diff_repo": abs(info_ref["rel_l2_vs_sin"] - w1_res["relative_l2"]),
            }
            rec.meta.setdefault("ref_check", {})[f"{CASE}:solver:{slabel}"] = chk_s
            ab.log(
                f"ref-check {CASE} solver {slabel}: steps={info_ref['iterations']} (repo={w1_res['iterations']}) "
                f"rel_l2={info_ref['rel_l2_vs_sin']:.3e}"
            )

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    tol_solve = 1e-8 if dt == torch.float64 else 1e-3
                    solve_reps = min(args.reps, 5)
                    h_val = 1.0 / (n + 1)

                    def run_and_record(method, cls, mode, *, jvp_compiled=None, krylov_backend="auto",
                                       extra_note=None, compile_s=None):
                        try:
                            _, diag = newton_diff_solver(
                                n, alpha, dt, dev, mode, jvp_compiled=jvp_compiled,
                                krylov_backend=krylov_backend, tol=tol_solve,
                            )
                        except Exception as exc:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method=method, cls=cls,
                                fn=lambda: (_ for _ in ()).throw(exc), ref=u_ref_cpu,
                                reps=1, budget=10.0,
                            )
                            return
                        phases = {
                            "residual_s": diag["t_res_s"],
                            "deriv_or_precond_s": diag["t_deriv_precond_s"],
                            "krylov_or_linear_s": diag["t_krylov_linear_s"],
                            "linesearch_s": diag["t_linesearch_s"],
                            "iterations": diag["iterations"],
                            "krylov_iters": diag["krylov_iters"],
                            "backtracks": diag["backtracks"],
                            "final_rms": diag["final_rms"],
                            "krylov_backend": diag["krylov_backend"],
                        }
                        snote = (
                            f"iters={diag['iterations']} krylov={diag['krylov_iters']} "
                            f"rms={diag['final_rms']:.2e} kb={diag['krylov_backend']} tol={tol_solve:.0e}"
                        )
                        if diag.get("fail_reason"):
                            snote += f" fail={diag['fail_reason']}"
                        full_note = f"{extra_note}; {snote}" if extra_note else snote
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method=method, cls=cls,
                            fn=lambda: newton_diff_solver(
                                n, alpha, dt, dev, mode, jvp_compiled=jvp_compiled,
                                krylov_backend=krylov_backend, tol=tol_solve,
                            )[0],
                            ref=u_ref_cpu, reps=solve_reps, budget=45.0, max_single=45.0,
                            check_tol=diag["converged"],
                            extra_note=full_note, compile_s=compile_s,
                            phases=phases, converged=diag["converged"],
                        )

                    # A1-orig: 原仓 solve(..., 'analytic_jvp')（CPU FP64 only）
                    if dev.type == "cpu" and dt == torch.float64:
                        def _w1_solve_nk():
                            with default_fp64():
                                return w1_bench.solve(n, alpha, "diffusion", "analytic_jvp")
                        w1_nk = _w1_solve_nk()
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            fn=lambda: torch.tensor(_w1_solve_nk()["relative_l2"], dtype=torch.float64),
                            ref=torch.tensor(info_ref["rel_l2_vs_sin"], dtype=torch.float64),
                            reps=solve_reps, budget=45.0,
                            extra_note=f"repo solve('analytic_jvp') iters={w1_nk['iterations']} krylov={w1_nk['krylov']} rms={w1_nk['residual']:.2e}",
                            phases={
                                "deriv_or_precond_s": w1_nk["derivative_seconds"],
                                "krylov_or_linear_s": w1_nk["linear_seconds"],
                                "iterations": w1_nk["iterations"],
                                "krylov_iters": w1_nk["krylov"],
                                "krylov_backend": "scipy.gmres+splu",
                            },
                            converged=w1_nk["converged"],
                        )
                    else:
                        ab.record_unsupported(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            note="repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)",
                        )

                    # A1-opt: 无矩阵解析 JVP + Newton-Krylov（与 A4/A5 同 Krylov 框架的公平解析基线）
                    run_and_record("A1-opt", "analytic", "analytic_jvp",
                                   extra_note="matrix-free analytic JVP Newton-Krylov")
                    # A1-direct: 显式解析三对角直接求解对照（不走 Krylov）
                    run_and_record("A1-direct", "analytic", "analytic_direct",
                                   extra_note="explicit analytic tridiag direct Newton contrast")
                    # A2: 归一化中心差分 FD-JVP Newton-Krylov
                    run_and_record("A2", "fd", "fd_jvp",
                                   extra_note="direction-normalized FD-JVP Newton-Krylov")
                    # A3: 显式三色 AD 雅可比直接求解（对应原仓 ad_color）
                    run_and_record("A3", "ad", "ad_color_direct",
                                   extra_note="explicit 3-color AD Jacobian direct Newton (repo ad_color)")
                    # A4: 矩阵无关 torch.func.jvp Newton-Krylov（纯同设备 GMRES+预条件）
                    run_and_record("A4", "ad", "ad_jvp",
                                   extra_note="matrix-free torch.func.jvp Newton-Krylov")
                    # CUDA 上增加混合路径归属对照（AD-JVP 在 GPU、splu 预条件在 CPU），量化主机往返代价
                    if dev.type == "cuda" and dt == torch.float64 and n <= 511:
                        run_and_record("A4-mixed", "ad", "ad_jvp", krylov_backend="mixed_cpu_precond",
                                       extra_note="mixed ownership: CUDA AD-JVP + CPU scipy.splu precond")
                    # A5: 编译后的矩阵无关 JVP + 纯 GPU GMRES Newton-Krylov
                    if dev.type == "cuda":
                        probe_u = torch.zeros(n, dtype=dt, device=dev)
                        probe_v = torch.ones(n, dtype=dt, device=dev)
                        c_jvp_unit, lab_j, c_s, first = comp.get(
                            (dname, dt_name, "a5_jvp_unit"),
                            [("compile(jvp(res_unit))", diff_jvp_unit_ad, "outer")],
                            (probe_u, probe_v), dev,
                        )
                        if c_jvp_unit is not None:
                            c_jvp_op = make_jvp_operator(h_val, c_jvp_unit)
                            run_and_record(
                                "A5", "ad", "ad_jvp_compiled", jvp_compiled=c_jvp_op,
                                extra_note=f"A5={lab_j} + pure-GPU GMRES+PCR/LU precond",
                                compile_s=c_s if first else None,
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5",
                                note="torch.compile(jvp) failed (see compile_failures)",
                            )
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c07.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Conservative Nonlinear Diffusion & Matrix-Free Newton-Krylov",
        notes=(
            f"- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='diffusion', alpha={alpha}`）"
            "完全一致：`-d[(1+alpha*u^2)du/dx]/dx=f`，制造解 `u*(x)=sin(pi*x)`，`u(0)=u(1)=0`，GMRES `rtol=1e-7, atol=1e-10, restart=30, maxiter=10`，"
            "冻结系数三对角预条件，Armijo 回溯线搜索，外迭代收敛判据 `RMS < 1e-8`（上限 150 步）。\n"
            "- 三层规模含义：`local_jvp` / `local_jvp_scalar` 中 `B` 为面通量单元批大小（默认 `32..524288`）；"
            "`assembly` 中 `n` 为网格内部节点数（默认 `31,127,1023,4095,32767`，覆盖原仓 `memory_probe.py` 4095/32767 档）；"
            "`solver` 中 `n` 为完整非线性求解自由度数（默认 `31,63,127,511,2047`）。\n"
            "- 方法定义：`A0` 为无 AD 面通量/全局残差；`A1-orig` 为原仓 `scipy` CSC 构造+`splu`/`gmres` 路径（CPU FP64 only，CUDA/FP32 记 `UNSUPPORTED`）；"
            "`A1-opt` 为纯 PyTorch 无矩阵解析 JVP（求解器走同框架 Newton-Krylov，保证与 A4/A5 公平对比；另附 `A1-direct` 显式三对角直接求解对照）；"
            "`A2` 为方向归一化中心差分 FD-JVP（沿用原仓 `sensitivity.py` 归一化公式，规避未归一化 FD-JVP 在 GMRES 下不收敛的已知缺陷）；"
            "`A3`/`A3-orig` 为显式三色 AD 雅可比组装/直接求解（3 次 JVP + 显式三对角存储）；"
            "`A4` 为矩阵无关单次 `torch.func.jvp`（零计算图滞留）；`A4-mixed` 为 CUDA JVP + CPU `splu` 混布路径对照；"
            "`A5` 为 `torch.compile(jvp)` + 纯 GPU GMRES（含批量内积+二次正交化+小矩阵 CPU Givens 旋转，预条件 `n<=512` 用设备内 LU、`n>512` 用 PCR 三对角求解）。\n"
            "- FP32 单独成组：面通量层沿用 harness 容差；完整求解器因 `1/h^2` 放大与 GMRES 舍入，外层阈值放宽至 `1e-3`（GMRES `rtol=1e-4, atol=1e-6`）并单列，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
