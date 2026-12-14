#!/usr/bin/env python3
"""C01 — 非线性弹性杆件一致切线与 Newton 求解（TensorBench PR #33, wave1 FEM, SHA ed1c2e52cfa7）。

三层实测（与原仓 benchmarks/reference/adnum_wave1/benchmark.py 同物理设置与收敛判据）：
  1. local_op: 单元应变能 W(e)=e^2/2+alpha*e^4/4 的应力 sigma(e)=dW/de 与一致切线 dsigma/de（含标量能一阶正反向）
  2. assembly: 1D P1 非线性弹性杆完整残差与三对角一致切线组装（多档自由度 n，含原仓 scipy CSC 与纯 PyTorch 向量化对照）
  3. solver:   完整 Newton + Armijo 回溯线搜索求解（RMS 残差 < 1e-8，上限 150 步，含逐相位耗时拆解与切线对称性/步数一致核验）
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
from scipy.sparse.linalg import spsolve
import torch

CASE = "C01"
REPO = "TensorBench"
SHA12 = "ed1c2e52cfa7"
SRC_DIR = f"{REPO}-{SHA12}"
ALPHA_DEFAULT = 1.0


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


def build_fem_load_and_truth(n, alpha, dtype, device):
    """复刻原仓 benchmark.py::problem(n, a, 'fem') 的 5 点 Gauss 积分载荷与解析真解。"""
    h = 1.0 / (n + 1)
    x = np.linspace(0.0, 1.0, n + 2)
    ustar = np.sin(np.pi * x[1:-1])
    z, w = np.polynomial.legendre.leggauss(5)
    q = x[:-1, None] + h * (z + 1.0) / 2.0
    f = (np.pi ** 2) * np.sin(np.pi * q) * (1.0 + 3.0 * alpha * (np.pi ** 2) * (np.cos(np.pi * q) ** 2))
    left = (f * w * (1.0 - z) / 2.0).sum(1) * h / 2.0
    right = (f * w * (1.0 + z) / 2.0).sum(1) * h / 2.0
    b_np = (right[:-1] + left[1:]) / h
    b = torch.tensor(b_np, dtype=dtype, device=device)
    truth = torch.tensor(ustar, dtype=dtype, device=device)
    return h, b, truth


def build_fem_eval_state(n, dtype, device):
    """组装层非平衡测试态：保持与制造解同量级非线性应变，同时避免 R(u*)≈O(h^2) 导致的 0/0 相对误差放大。"""
    x = np.linspace(0.0, 1.0, n + 2)[1:-1]
    u_np = 0.6 * np.sin(np.pi * x) + 0.25 * np.sin(2.0 * np.pi * x)
    return torch.tensor(u_np, dtype=dtype, device=device)


def fem_residual_torch(u, b, h, alpha):
    """纯 PyTorch 1D P1 杆件残差，与原仓 residual(u) 逐位一致，支持 CPU/CUDA 与任意浮点精度。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    d = v[1:] - v[:-1]
    inv_h = 1.0 / h
    s = d * inv_h
    flux = d * (1.0 + alpha * (s * s))
    return (flux[:-1] - flux[1:]) * (inv_h * inv_h) - b


def fem_tridiag_analytic_torch(u, b, h, alpha, frozen=False):
    """纯 PyTorch 解析残差 + 三对角一致切线 (sub, diag, sup)，无主机拷贝。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    d = v[1:] - v[:-1]
    inv_h = 1.0 / h
    inv_h2 = inv_h * inv_h
    s = d * inv_h
    s2 = s * s
    flux = d * (1.0 + alpha * s2)
    r = (flux[:-1] - flux[1:]) * inv_h2 - b
    coef = (1.0 if frozen else 3.0) * alpha
    k = (1.0 + coef * s2) * inv_h2
    sub = -k[1:-1]
    diag = k[:-1] + k[1:]
    sup = -k[1:-1]
    return r, (sub, diag, sup)


def fem_tridiag_energy_ad_torch(u, b, h, alpha, elem_fn):
    """纯 PyTorch 单元能量 AD：由单元应力/切线核 elem_fn(s) -> (sig, k_e) 组装三对角切线。"""
    z0 = u.new_zeros(1)
    v = torch.cat((z0, u, z0))
    inv_h = 1.0 / h
    s = (v[1:] - v[:-1]) * inv_h
    sig, ke = elem_fn(s)
    r = (sig[:-1] - sig[1:]) * inv_h - b
    k = ke * (inv_h * inv_h)
    return r, (-k[1:-1], k[:-1] + k[1:], -k[1:-1])


def fem_tridiag_colored_fd_torch(u, b, h, alpha, seeds, mask, rows):
    """纯 PyTorch 三色中心差分三对角雅可比（与原仓 colored(u, 'fd') 同三色结构）。"""
    eps = 1e-5 if u.dtype == torch.float64 else 1e-3
    inv2e = 0.5 / eps
    vals = torch.stack([(fem_residual_torch(u + eps * s, b, h, alpha)
                         - fem_residual_torch(u - eps * s, b, h, alpha)) * inv2e for s in seeds], dim=0)
    sub = vals[mask[:-1], rows[1:]]
    diag = vals[mask, rows]
    sup = vals[mask[1:], rows[:-1]]
    return (sub, diag, sup)


def fem_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows):
    """纯 PyTorch 三色 JVP 三对角雅可比（与原仓 colored(u, 'ad') 同三色结构）。"""
    def res_only(x):
        return fem_residual_torch(x, b, h, alpha)
    vals = torch.stack([torch.func.jvp(res_only, (u,), (s,))[1] for s in seeds], dim=0)
    sub = vals[mask[:-1], rows[1:]]
    diag = vals[mask, rows]
    sup = vals[mask[1:], rows[:-1]]
    return (sub, diag, sup)


def tridiag_from_csc(A, dtype, device):
    """把原仓 scipy CSC 三对角矩阵解包为 (sub, diag, sup) 张量用于统一精度比较。"""
    return (
        torch.tensor(A.diagonal(-1), dtype=dtype, device=device),
        torch.tensor(A.diagonal(0), dtype=dtype, device=device),
        torch.tensor(A.diagonal(1), dtype=dtype, device=device),
    )


def tridiag_to_dense(tri):
    sub, diag, sup = tri
    return torch.diag(diag) + torch.diag(sub, -1) + torch.diag(sup, 1)


def solve_tridiag_spsolve(tri, rhs):
    """CPU scipy.sparse.linalg.spsolve 三对角精确求解（与原仓完全同路径）。"""
    sub, diag, sup = tri
    A = sp.diags(
        [sub.detach().cpu().numpy(), diag.detach().cpu().numpy(), sup.detach().cpu().numpy()],
        [-1, 0, 1], format="csc",
    )
    step = spsolve(A, rhs.detach().cpu().numpy())
    return torch.tensor(step, dtype=rhs.dtype, device=rhs.device)


def solve_tridiag_dense_torch(tri, rhs):
    """纯 PyTorch 同设备稠密线性求解（用于 CUDA 无主机同步链路，中小规模 n<=2048）。"""
    return torch.linalg.solve(tridiag_to_dense(tri), rhs)


def solve_tridiag_pcr_torch(tri, rhs):
    """纯 PyTorch 并行循环归约（PCR）三对角求解，O(log n) 步全部在 CUDA 上无主机同步。"""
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
        # 左侧耦合 (i >= stride)
        k_l = a[stride:] / b[:-stride]
        b_next[stride:] = b_next[stride:] - k_l * c[:-stride]
        d_next[stride:] = d_next[stride:] - k_l * d[:-stride]
        a_next[stride:] = -k_l * a[:-stride]
        # 右侧耦合 (i < n - stride)
        k_r = c[:-stride] / b[stride:]
        b_next[:-stride] = b_next[:-stride] - k_r * a[stride:]
        d_next[:-stride] = d_next[:-stride] - k_r * d[stride:]
        c_next[:-stride] = -k_r * c[stride:]
        a, b, c, d = a_next, b_next, c_next, d_next
        stride <<= 1
    return d / b


def newton_fem_torch(n, alpha, dtype, dev, mode, elem_fn=None, linear_backend="auto",
                     tol=1e-8, maxit=150):
    """统一 Newton + Armijo 回溯线搜索求解器（与原仓 benchmark.py::solve 同判据与步长规则）。"""
    h, b, truth = build_fem_load_and_truth(n, alpha, dtype, dev)
    rows = torch.arange(n, dtype=torch.long, device=dev)
    mask = rows % 3
    seeds = [(mask == i).to(dtype=dtype) for i in range(3)]
    u = torch.zeros(n, dtype=dtype, device=dev)

    if linear_backend == "auto":
        lin_mode = "spsolve" if dev.type == "cpu" else ("dense" if n <= 512 else "pcr")
    else:
        lin_mode = linear_backend

    t_deriv = 0.0
    t_asm = 0.0
    t_lin = 0.0
    t_ls = 0.0
    sym_max = 0.0
    backtracks = 0
    hist = []
    inv_sqrt_n = 1.0 / math.sqrt(n)
    converged = False

    for it in range(maxit + 1):
        r = fem_residual_torch(u, b, h, alpha)
        rn = float(torch.linalg.vector_norm(r).item()) * inv_sqrt_n
        hist.append(rn)
        if not math.isfinite(rn):
            break
        if rn < tol:
            converged = True
            break
        if it == maxit:
            break

        ab.sync(dev)
        t0 = time.perf_counter()
        if mode == "analytic":
            r, tri = fem_tridiag_analytic_torch(u, b, h, alpha, frozen=False)
            ab.sync(dev)
            t_deriv += time.perf_counter() - t0
        elif mode == "frozen":
            r, tri = fem_tridiag_analytic_torch(u, b, h, alpha, frozen=True)
            ab.sync(dev)
            t_deriv += time.perf_counter() - t0
        elif mode == "fd_color":
            tri = fem_tridiag_colored_fd_torch(u, b, h, alpha, seeds, mask, rows)
            ab.sync(dev)
            t_deriv += time.perf_counter() - t0
        elif mode == "ad_color":
            tri = fem_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows)
            ab.sync(dev)
            t_deriv += time.perf_counter() - t0
        elif mode == "energy_ad":
            # 拆出单元切线求导与全局三对角组装时间
            z0 = u.new_zeros(1)
            v = torch.cat((z0, u, z0))
            inv_h = 1.0 / h
            s = (v[1:] - v[:-1]) * inv_h
            sig, ke = elem_fn(s)
            ab.sync(dev)
            t1 = time.perf_counter()
            r = (sig[:-1] - sig[1:]) * inv_h - b
            k = ke * (inv_h * inv_h)
            tri = (-k[1:-1], k[:-1] + k[1:], -k[1:-1])
            ab.sync(dev)
            t2 = time.perf_counter()
            t_deriv += t1 - t0
            t_asm += t2 - t1
        else:
            raise ValueError(f"unknown mode: {mode}")

        # 切线对称性检验：max|sub - sup| / max|diag|
        if n > 1:
            d_scale = float(tri[1].abs().max().item())
            asym = float((tri[0] - tri[2]).abs().max().item()) / max(d_scale, 1.0)
            if asym > sym_max:
                sym_max = asym

        ab.sync(dev)
        t0 = time.perf_counter()
        if lin_mode == "spsolve":
            du = solve_tridiag_spsolve(tri, -r)
        elif lin_mode == "dense":
            du = solve_tridiag_dense_torch(tri, -r)
        elif lin_mode == "pcr":
            du = solve_tridiag_pcr_torch(tri, -r)
        else:
            raise ValueError(f"unknown linear_backend: {lin_mode}")
        ab.sync(dev)
        t_lin += time.perf_counter() - t0

        t0 = time.perf_counter()
        accepted = False
        for ls in range(25):
            step_s = 2.0 ** (-ls)
            cand = u + step_s * du
            trial = float(torch.linalg.vector_norm(fem_residual_torch(cand, b, h, alpha)).item()) * inv_sqrt_n
            if trial < rn * (1.0 - 1e-4 * step_s):
                u = cand
                backtracks += ls
                accepted = True
                break
        ab.sync(dev)
        t_ls += time.perf_counter() - t0
        if not accepted:
            break

    rel_truth = float((torch.linalg.vector_norm(u - truth) / torch.linalg.vector_norm(truth)).item())
    return u, {
        "converged": converged,
        "iterations": len(hist) - 1,
        "final_rms": hist[-1] if hist else float("nan"),
        "rel_l2_vs_sin": rel_truth,
        "backtracks": backtracks,
        "sym_asym_max": sym_max,
        "linear_backend": lin_mode,
        "t_deriv_s": t_deriv,
        "t_assemble_s": t_asm,
        "t_linear_solve_s": t_lin,
        "t_linesearch_s": t_ls,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--n-levels", type=int, nargs="+", default=[31, 63, 127, 511, 2047])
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
    # 原仓模块导入时会调用 set_default_dtype(float64) 与 set_num_threads(1)，立即恢复基准线程设置
    torch.set_num_threads(n_threads)
    torch.set_default_dtype(torch.float32)

    alpha = float(args.alpha)
    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#33",
        "title": "Nonlinear 1D FEM Elastic Bar (Consistent Tangent & Newton Convergence)",
        "threads": n_threads, "alpha": alpha, "sizes": args.sizes, "n_levels": args.n_levels,
    }
    rec = ab.Recorder(args.out, meta)

    # ===== 1. 单元局部算子：W(e)=e^2/2 + alpha*e^4/4, sigma=dW/de, k=dsigma/de =====
    def sample_strain(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        # 典型应变范围 ~ [-pi, pi]，与制造解 u*=sin(pi*x) 的 du*/dx = pi*cos(pi*x) 同量级
        e = (math.pi * (2.0 * torch.rand(B, 1, generator=g, dtype=torch.float64) - 1.0))
        return (e.to(device=device, dtype=dtype),)

    def f_stress_batch(e):
        return e + alpha * (e * e * e)

    def f_stress_single(e1):
        return e1 + alpha * (e1 * e1 * e1)

    def scalar_energy(e):
        e2 = e * e
        return 0.5 * e2 + (0.25 * alpha) * (e2 * e2)

    def a1_opt_tangent(e):
        # 形状 (B, 1, 1) 与 jac(f_stress_single) 输出对齐
        return (1.0 + (3.0 * alpha) * (e * e)).unsqueeze(-1)

    def a1_orig_tangent(e):
        # 原仓 analytic 写法的逐单元版本（直接标量指数幂）
        return (1.0 + 3.0 * alpha * (e ** 2)).unsqueeze(-1)

    def a3_orig_energy_ad(e):
        # 原仓 energy_ad 路线：vmap(grad(grad(energy)))，即二阶标量 AD
        s = e.squeeze(-1)
        aa = torch.full_like(s, alpha)
        k = torch.func.vmap(w1_bench.tangent)(s, aa)
        return k.reshape(-1, 1, 1)

    # 单元能量一阶+二阶 AD 融合核（供 assembly / solver 的 A4 / A5 使用）
    def elem_energy_scalar(e_scalar):
        e2 = e_scalar * e_scalar
        return 0.5 * e2 + (0.25 * alpha) * (e2 * e2)

    def elem_sig_and_tan_single(e_scalar):
        def stress_one(x):
            return torch.func.grad(elem_energy_scalar)(x)
        tan, sig = torch.func.grad_and_value(stress_one)(e_scalar)
        return sig, tan

    elem_ad_vmap = torch.func.vmap(elem_sig_and_tan_single)
    # 标量能量用前向-反向混合 (jacfwd(grad(W))) 作为另一个 A4/A5 候选
    def elem_sig_and_tan_fwdrev(e_vec):
        sig = torch.func.vmap(torch.func.grad(elem_energy_scalar))(e_vec)
        tan = torch.func.vmap(torch.func.jacfwd(torch.func.grad(elem_energy_scalar)))(e_vec)
        return sig, tan

    elem_ad_nested_compile = torch.func.vmap(
        torch.compile(elem_sig_and_tan_single, dynamic=True, fullgraph=False)
    )
    comp = ab.CompileCache(rec)

    def get_elem_a5(dev, dt_name, probe_s):
        cands = [
            ("compile(vmap(grad_and_value(grad(W))))", elem_ad_vmap, "outer"),
            ("compile(vmap(jacfwd(grad(W))))", elem_sig_and_tan_fwdrev, "outer"),
            ("vmap(compile(grad_and_value(grad(W))))", elem_ad_nested_compile, "none"),
        ]
        return comp.get((dev.type, dt_name, "elem_sig_tan"), cands, (probe_s,), dev)

    with acquire_gpu_lock(args.devices):
        # ----- Layer 1: local_op + local_op_scalar -----
        ab.bench_local(
            rec, case=CASE, sample=sample_strain, f_batch=f_stress_batch, f_single=f_stress_single,
            a1_orig=a1_orig_tangent, a1_opt=a1_opt_tangent, a3_orig=a3_orig_energy_ad,
            scalar_fn=scalar_energy, scalar_grad_analytic=f_stress_batch,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_op", size_prefix="B=", reps=args.reps, budget=40.0, max_single=40.0,
        )

        # ----- Layer 2: assembly (多档自由度 n，完整残差 + 三对角切线) -----
        for n in args.n_levels:
            slabel = f"n={n}"
            h64, b64, truth64 = build_fem_load_and_truth(n, alpha, torch.float64, torch.device("cpu"))
            u64 = build_fem_eval_state(n, torch.float64, torch.device("cpu"))
            with torch.no_grad():
                ref_r, ref_tri = fem_tridiag_analytic_torch(u64, b64, h64, alpha, frozen=False)
                ref_asm = (ref_r.detach().cpu(), tuple(t.detach().cpu() for t in ref_tri))
                ref_tri_only = tuple(t.detach().cpu() for t in ref_tri)

            # 与原仓 problem(n, a, 'fem') 交叉核验（仅 CPU FP64）
            def _safe_eval(fn):
                try:
                    return ab.rel_err(*fn())
                except Exception as exc:  # noqa: BLE001
                    return f"TORCH_REGRESS:{type(exc).__name__}"

            with default_fp64():
                R_w1, J_w1, C_w1, E_w1, truth_w1 = w1_bench.problem(n, alpha, "fem")
                chk = {
                    "torch_analytic_vs_repo_analytic": _safe_eval(lambda: (ref_tri_only, tridiag_from_csc(J_w1(u64), torch.float64, torch.device("cpu")))),
                    "torch_res_vs_repo_res": _safe_eval(lambda: (ref_r, R_w1(u64))),
                    "repo_energy_ad_vs_analytic": _safe_eval(lambda: (tridiag_from_csc(E_w1(u64)[1], torch.float64, torch.device("cpu")), ref_tri_only)),
                    "repo_ad_color_vs_analytic": _safe_eval(lambda: (tridiag_from_csc(C_w1(u64, "ad"), torch.float64, torch.device("cpu")), ref_tri_only)),
                }
            rec.meta.setdefault("ref_check", {})[f"{CASE}:assembly:{slabel}"] = chk
            ab.log(f"ref-check {CASE} assembly {slabel}: " + ", ".join(f"{k}={v:.2e}" if isinstance(v, float) else f"{k}={v}" for k, v in chk.items()))

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    h, b, truth = build_fem_load_and_truth(n, alpha, dt, dev)
                    u = build_fem_eval_state(n, dt, dev)
                    rows = torch.arange(n, dtype=torch.long, device=dev)
                    mask = rows % 3
                    seeds = [(mask == i).to(dtype=dt) for i in range(3)]

                    # A0: 无 AD 残差
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A0", cls="primal",
                        fn=lambda: fem_residual_torch(u, b, h, alpha), ref=ref_r.detach().cpu(),
                        reps=args.reps, budget=30.0,
                    )
                    # A1-orig: 原仓 analytic(u)（CPU FP64 only，其余如实 UNSUPPORTED）
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            fn=lambda: tridiag_from_csc(J_w1(u), dt, dev), ref=ref_tri_only,
                            reps=args.reps, budget=30.0, extra_note="repo benchmark.py::analytic (scipy CSC)",
                        )
                    else:
                        ab.record_unsupported(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            note="repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)",
                        )
                    # A1-opt: 纯 PyTorch 向量化解析三对角组装
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A1-opt", cls="analytic",
                        fn=lambda: fem_tridiag_analytic_torch(u, b, h, alpha, frozen=False), ref=ref_asm,
                        reps=args.reps, budget=30.0,
                    )
                    if dev.type == "cuda":
                        def a1_asm_fn(x, b_in, inv_h_in):
                            z0 = x.new_zeros(1)
                            v = torch.cat((z0, x, z0))
                            d = v[1:] - v[:-1]
                            inv_h2 = inv_h_in * inv_h_in
                            s = d * inv_h_in
                            s2 = s * s
                            flux = d * (1.0 + alpha * s2)
                            r = (flux[:-1] - flux[1:]) * inv_h2 - b_in
                            k = (1.0 + (3.0 * alpha) * s2) * inv_h2
                            return r, (-k[1:-1], k[:-1] + k[1:], -k[1:-1])
                        inv_h_t = torch.tensor(1.0 / h, dtype=dt, device=dev)
                        a1c, _lab, c_s, first = comp.get(
                            (dname, dt_name, "a1_asm"),
                            [("torch.compile", a1_asm_fn, "outer")],
                            (u, b, inv_h_t), dev,
                        )
                        if a1c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A1-opt-c", cls="analytic",
                                fn=lambda c=a1c, b_in=b, ih=inv_h_t: c(u, b_in, ih), ref=ref_asm,
                                reps=args.reps, budget=30.0, compile_s=c_s if first else None,
                                extra_note="torch.compile(A1-opt assembly, dynamic=True)",
                            )
                    # A2: 三色有限差分三对角
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A2", cls="fd",
                        fn=lambda: fem_tridiag_colored_fd_torch(u, b, h, alpha, seeds, mask, rows),
                        ref=ref_tri_only, reps=args.reps, budget=30.0,
                        extra_note="3-color central FD (matches repo fd_color)",
                    )
                    # A3-orig: 原仓 ad_color(u)（三色 JVP + scipy CSC，CPU FP64 only）
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A3-orig", cls="ad",
                            fn=lambda: tridiag_from_csc(C_w1(u, "ad"), dt, dev), ref=ref_tri_only,
                            reps=args.reps, budget=30.0, extra_note="repo benchmark.py::colored('ad') (scipy CSC)",
                        )
                    else:
                        ab.record_unsupported(
                            rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A3-orig", cls="ad",
                            note="repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)",
                        )
                    # A3: 纯 PyTorch 三色全局 JVP（与原仓 ad_color 同算法，跨设备对照）
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A3", cls="ad",
                        fn=lambda: fem_tridiag_colored_ad_torch(u, b, h, alpha, seeds, mask, rows),
                        ref=ref_tri_only, reps=args.reps, budget=30.0,
                        extra_note="torch 3-color global JVP (algorithmic equivalent of repo ad_color)",
                    )
                    # A4-rev: 单元级能量 AD (vmap(grad_and_value(grad(W)))) -> 同时产出残差与一致切线
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A4-rev", cls="ad",
                        fn=lambda: fem_tridiag_energy_ad_torch(u, b, h, alpha, elem_ad_vmap),
                        ref=ref_asm, reps=args.reps, budget=30.0,
                        extra_note="element-local vmap(grad_and_value(grad(W))) + vectorized tridiag",
                    )
                    # A4-fwd: 单元级前向-反向混合 jacfwd(grad(W))
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n, method="A4-fwd", cls="ad",
                        fn=lambda: fem_tridiag_energy_ad_torch(u, b, h, alpha, elem_sig_and_tan_fwdrev),
                        ref=ref_asm, reps=args.reps, budget=30.0,
                        extra_note="element-local vmap(jacfwd(grad(W))) + vectorized tridiag",
                    )
                    # A5: 编译后的单元级能量 AD + 向量化组装
                    if dev.type == "cuda":
                        probe_s = torch.linspace(-1.0, 1.0, n + 1, dtype=dt, device=dev)
                        c_elem, lab_e, c_s, first = get_elem_a5(dev, dt_name, probe_s)
                        if c_elem is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5", cls="ad",
                                fn=lambda c=c_elem: fem_tridiag_energy_ad_torch(u, b, h, alpha, c),
                                ref=ref_asm, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None,
                                extra_note=f"A5={lab_e} + vectorized tridiag",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5",
                                note="torch.compile failed for all element-AD candidates (see compile_failures)",
                            )
                    ab.clear_mem(dev)

        # ----- Layer 3: solver (完整 Newton 求解，同问题/同判据，逐相位拆解) -----
        for n in args.n_levels:
            slabel = f"n={n}"
            # CPU FP64 解析 Newton 解作为求解器参考解（同时与原仓 solve(n, a, 'fem', 'analytic') 核验）
            u_ref, info_ref = newton_fem_torch(
                n, alpha, torch.float64, torch.device("cpu"), "analytic", linear_backend="spsolve", tol=1e-8
            )
            with default_fp64():
                w1_res = w1_bench.solve(n, alpha, "fem", "analytic")
            u_ref_cpu = u_ref.detach().cpu()
            chk_s = {
                "analytic_steps_match_repo": 0.0 if info_ref["iterations"] == w1_res["iterations"] else float(abs(info_ref["iterations"] - w1_res["iterations"])),
                "analytic_rel_l2_diff_repo": abs(info_ref["rel_l2_vs_sin"] - w1_res["relative_l2"]),
                "tangent_sym_asym_max": info_ref["sym_asym_max"],
            }
            rec.meta.setdefault("ref_check", {})[f"{CASE}:solver:{slabel}"] = chk_s
            ab.log(
                f"ref-check {CASE} solver {slabel}: steps={info_ref['iterations']} (repo={w1_res['iterations']}) "
                f"rel_l2={info_ref['rel_l2_vs_sin']:.3e} asym={info_ref['sym_asym_max']:.2e}"
            )

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    # FP64 严格使用原仓 RMS<1e-8；FP32 机器精度下 h^-2 放大残差，放宽到 1e-3 并单列说明
                    tol_solve = 1e-8 if dt == torch.float64 else 1e-3
                    lin_be = "spsolve" if dev.type == "cpu" else ("dense" if n <= 512 else "pcr")
                    solve_reps = min(args.reps, 7)

                    def run_and_record(method, cls, mode, elem_fn=None, extra_note=None, compile_s=None,
                                       check_tol=True, forced_lin=None):
                        # 先跑一次诊断采集相位耗时、收敛状态、步数与切线对称性
                        try:
                            _, diag = newton_fem_torch(
                                n, alpha, dt, dev, mode, elem_fn=elem_fn,
                                linear_backend=forced_lin or lin_be, tol=tol_solve,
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
                            "deriv_s": diag["t_deriv_s"],
                            "assemble_s": diag["t_assemble_s"],
                            "linear_solve_s": diag["t_linear_solve_s"],
                            "linesearch_s": diag["t_linesearch_s"],
                            "iterations": diag["iterations"],
                            "backtracks": diag["backtracks"],
                            "final_rms": diag["final_rms"],
                            "sym_asym_max": diag["sym_asym_max"],
                            "linear_backend": diag["linear_backend"],
                        }
                        step_note = (
                            f"iters={diag['iterations']}(ref={info_ref['iterations']}) "
                            f"rms={diag['final_rms']:.2e} asym={diag['sym_asym_max']:.1e} "
                            f"lin={diag['linear_backend']} tol={tol_solve:.0e}"
                        )
                        full_note = f"{extra_note}; {step_note}" if extra_note else step_note
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method=method, cls=cls,
                            fn=lambda: newton_fem_torch(
                                n, alpha, dt, dev, mode, elem_fn=elem_fn,
                                linear_backend=forced_lin or lin_be, tol=tol_solve,
                            )[0],
                            ref=u_ref_cpu, reps=solve_reps, budget=45.0, max_single=45.0,
                            check_tol=(check_tol and diag["converged"]),
                            extra_note=full_note, compile_s=compile_s,
                            phases=phases, converged=diag["converged"],
                        )

                    # A1-orig: 原仓 solve(..., 'analytic')（CPU FP64 only）
                    if dev.type == "cpu" and dt == torch.float64:
                        def _w1_solve():
                            with default_fp64():
                                return w1_bench.solve(n, alpha, "fem", "analytic")
                        w1_diag = _w1_solve()
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            fn=lambda: torch.tensor(_w1_solve()["relative_l2"], dtype=torch.float64),
                            ref=torch.tensor(info_ref["rel_l2_vs_sin"], dtype=torch.float64),
                            reps=solve_reps, budget=45.0,
                            extra_note=f"repo benchmark.py::solve('analytic') iters={w1_diag['iterations']} rms={w1_diag['residual']:.2e}",
                            phases={
                                "deriv_s": w1_diag["derivative_seconds"],
                                "linear_solve_s": w1_diag["linear_seconds"],
                                "iterations": w1_diag["iterations"],
                                "linear_backend": "scipy.spsolve",
                            },
                            converged=w1_diag["converged"],
                        )
                    else:
                        ab.record_unsupported(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=n, method="A1-orig", cls="analytic",
                            note="repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only)",
                        )

                    # A1-opt: 纯 PyTorch 解析一致切线 Newton
                    run_and_record("A1-opt", "analytic", "analytic")
                    # A1-frozen: 冻结系数切线对照（演示不一致切线的线性收敛退化）
                    run_and_record("A1-frozen", "analytic", "frozen",
                                   extra_note="frozen-tangent Picard contrast (non-quadratic convergence)")
                    # A2: 三色有限差分切线 Newton
                    run_and_record("A2", "fd", "fd_color", extra_note="3-color central FD tangent")
                    # A3: 三色全局 JVP 切线 Newton（对应原仓 ad_color）
                    run_and_record("A3", "ad", "ad_color", extra_note="3-color global JVP tangent (repo ad_color)")
                    # A4-rev: 单元能量 AD 一致切线 Newton（对应原仓 energy_ad）
                    run_and_record("A4-rev", "ad", "energy_ad", elem_fn=elem_ad_vmap,
                                   extra_note="element-local vmap(grad_and_value(grad(W)))")
                    # A5: 编译单元能量 AD 一致切线 Newton（CUDA）
                    if dev.type == "cuda":
                        probe_s = torch.linspace(-1.0, 1.0, n + 1, dtype=dt, device=dev)
                        c_elem, lab_e, c_s, first = get_elem_a5(dev, dt_name, probe_s)
                        if c_elem is not None:
                            run_and_record(
                                "A5", "ad", "energy_ad", elem_fn=c_elem,
                                extra_note=f"A5={lab_e}", compile_s=c_s if first else None,
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n, method="A5",
                                note="torch.compile failed for all element-AD candidates (see compile_failures)",
                            )
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c01.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Nonlinear 1D FEM Elastic Bar (Consistent Tangent & Newton Convergence)",
        notes=(
            f"- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='fem', alpha={alpha}`）"
            "完全一致：1D P1 非线性弹性杆 `W(e)=e^2/2+alpha*e^4/4`，制造解 `u*(x)=sin(pi*x)`，5 点 Gauss 积分外载，`u(0)=u(1)=0`。\n"
            "- 三层规模含义：`local_op` / `local_op_scalar` 中 `B` 为单元批大小（默认 `32..524288`）；"
            "`assembly` 与 `solver` 中 `n` 为内部节点自由度数（单元数 `n+1`，默认 `n=31,63,127,511,2047`）。\n"
            "- 方法定义：`A0` 为无 AD 前向应力/残差；`A1-orig` 为原仓解析实现（组装与求解器仅支持 CPU FP64，CUDA/FP32 如实记 `UNSUPPORTED`）；"
            "`A1-opt` 为纯 PyTorch 无主机同步的解析闭式切线与向量化三对角组装（`A1-opt-c` 为同等 `torch.compile`）；"
            "`A1-frozen` 为冻结系数非一致切线对照；`A2` 为中心差分/三色中心差分；"
            "`A3-orig` 为原仓二阶标量 AD（`vmap(grad(grad(W)))`）或三色全局 JVP（`colored('ad')`）；"
            "`A3` 为逐样本原生 AD 或纯 PyTorch 三色全局 JVP；"
            "`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd)` 或单元级 `vmap(grad_and_value(grad(W)))`；"
            "`A5` 为经 `CompileCache` 自动探测编译的 AD 内核（整体 `compile(vmap(...))` 优先，失败则退到嵌套 `vmap(compile(单样本))`）。\n"
            "- 求解器线性步：CPU 沿用 `scipy.sparse.linalg.spsolve`（与原仓同路径）；"
            "CUDA 上 `n<=512` 用设备内 `torch.linalg.solve`、`n>512` 用纯 PyTorch 并行循环归约（PCR）三对角求解，全程无 CPU 往返。\n"
            "- FP32 单独成组：单元层沿用 harness 容差（解析/AD `1e-2`，FD `1e-1`）；"
            "完整求解器因二阶算子 `1/h^2` 在 FP32 下放大舍入误差使 `1e-8` 不可达，阈值放宽至 `1e-3` 并单列，不替代 FP64 主线验收。\n"
            "- 一致切线核验：每次求解记录切线对称误差 `max|sub-sup|/max|diag|` 与 Newton 步数（核验与解析参考一致）。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
