#!/usr/bin/env python3
"""C09 — 3D 周期 MAC 不可压 Navier-Stokes 隐式中点 Newton-GMRES（TensorFVM @ f8952c348c82，#1607）。

三层实测：
  1. local_jvp: 局部 3D MAC 双控制体对流通量张量方向导数 A0–A5 + 矩阵形式对照 A4-Jrev/A5-Jrev + 代理标量正反向
  2. field_jvp: 整场 3D 周期 MAC 投影残差算子 residual_action（N=4/8/12/16/24，含 3D FFT 亥姆霍兹投影）
  3. solver:    完整 3 步隐式中点 Newton-GMRES 推进（dt=0.05, nu=0.05，含 Picard 固定点基线与 Helmholtz 预处理）
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C09"
REPO = "TensorFVM"
SHA12 = "f8952c348c82"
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


def gmres_givens(matvec, b, *, rtol=1e-9, atol=1e-14, restart=30, max_restarts=10, precond=None):
    """纯 PyTorch 右预处理 GMRES(m)（Givens 早停，CPU/CUDA 同路径，判据 max(rtol*||b||, atol) 与 scipy 一致）。"""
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


# 纯函数式 3D 周期 MAC 算子（无原地切片写入、无主机同步，CPU/CUDA 与 FP64/FP32 通用）
def mac_next(field, axis):
    return torch.roll(field, -1, dims=-(axis + 1))


def mac_prev(field, axis):
    return torch.roll(field, 1, dims=-(axis + 1))


def mac_divergence(u, inv_h):
    return ((u[0] - mac_prev(u[0], 0)) * inv_h[0]
            + (u[1] - mac_prev(u[1], 1)) * inv_h[1]
            + (u[2] - mac_prev(u[2], 2)) * inv_h[2])


def mac_gradient(p, inv_h):
    return torch.stack((
        (mac_next(p, 0) - p) * inv_h[0],
        (mac_next(p, 1) - p) * inv_h[1],
        (mac_next(p, 2) - p) * inv_h[2],
    ), dim=0)


def mac_projection(u, inv_h, div_proj):
    rhs = -mac_divergence(u, inv_h)
    rhs = rhs - rhs.mean()
    phat = torch.fft.fftn(rhs) * div_proj
    p = torch.fft.ifftn(phat).real
    return (u - mac_gradient(p, inv_h)).contiguous()


def mac_accel_functional(u, inv_h, rho, mu_scalar):
    """与 PeriodicMACSolver.acceleration 等价的纯函数式 3D 算子（常粘度、无原地写入，兼容 jvp/compile）。"""
    # 对流通量散度
    conv_div = []
    for a in range(3):
        acc_a = None
        for b in range(3):
            normal = 0.5 * (u[b] + mac_next(u[b], a))
            transp = 0.5 * (u[a] + mac_next(u[a], b))
            fl = rho * normal * transp
            term = (fl - mac_prev(fl, b)) * inv_h[b]
            acc_a = term if acc_a is None else (acc_a + term)
        conv_div.append(acc_a)
    dc = torch.stack(conv_div, dim=0)
    # 粘性应力散度（常粘度 mu_scalar，边粘度恒为 mu_scalar，严格等价于 full_stress + stress_divergence）
    n0 = 2.0 * mu_scalar * (u[0] - mac_prev(u[0], 0)) * inv_h[0]
    n1 = 2.0 * mu_scalar * (u[1] - mac_prev(u[1], 1)) * inv_h[1]
    n2 = 2.0 * mu_scalar * (u[2] - mac_prev(u[2], 2)) * inv_h[2]
    s01 = mu_scalar * ((mac_next(u[0], 1) - u[0]) * inv_h[1] + (mac_next(u[1], 0) - u[1]) * inv_h[0])
    s02 = mu_scalar * ((mac_next(u[0], 2) - u[0]) * inv_h[2] + (mac_next(u[2], 0) - u[2]) * inv_h[0])
    s12 = mu_scalar * ((mac_next(u[1], 2) - u[1]) * inv_h[2] + (mac_next(u[2], 1) - u[2]) * inv_h[1])
    ds0 = (mac_next(n0, 0) - n0) * inv_h[0] + (s01 - mac_prev(s01, 1)) * inv_h[1] + (s02 - mac_prev(s02, 2)) * inv_h[2]
    ds1 = (mac_next(n1, 1) - n1) * inv_h[1] + (s01 - mac_prev(s01, 0)) * inv_h[0] + (s12 - mac_prev(s12, 2)) * inv_h[2]
    ds2 = (mac_next(n2, 2) - n2) * inv_h[2] + (s02 - mac_prev(s02, 0)) * inv_h[0] + (s12 - mac_prev(s12, 1)) * inv_h[1]
    ds = torch.stack((ds0, ds1, ds2), dim=0)
    return (-dc + ds) / rho


def mac_accel_jvp_analytic(u, v, inv_h, rho, mu_scalar):
    conv_div = []
    for a in range(3):
        acc_a = None
        for b in range(3):
            n_u = 0.5 * (u[b] + mac_next(u[b], a))
            w_u = 0.5 * (u[a] + mac_next(u[a], b))
            dn = 0.5 * (v[b] + mac_next(v[b], a))
            dw = 0.5 * (v[a] + mac_next(v[a], b))
            dfl = rho * (dn * w_u + n_u * dw)
            term = (dfl - mac_prev(dfl, b)) * inv_h[b]
            acc_a = term if acc_a is None else (acc_a + term)
        conv_div.append(acc_a)
    dc = torch.stack(conv_div, dim=0)
    # 粘性算子对速度线性
    n0 = 2.0 * mu_scalar * (v[0] - mac_prev(v[0], 0)) * inv_h[0]
    n1 = 2.0 * mu_scalar * (v[1] - mac_prev(v[1], 1)) * inv_h[1]
    n2 = 2.0 * mu_scalar * (v[2] - mac_prev(v[2], 2)) * inv_h[2]
    s01 = mu_scalar * ((mac_next(v[0], 1) - v[0]) * inv_h[1] + (mac_next(v[1], 0) - v[1]) * inv_h[0])
    s02 = mu_scalar * ((mac_next(v[0], 2) - v[0]) * inv_h[2] + (mac_next(v[2], 0) - v[2]) * inv_h[0])
    s12 = mu_scalar * ((mac_next(v[1], 2) - v[1]) * inv_h[2] + (mac_next(v[2], 1) - v[2]) * inv_h[1])
    ds0 = (mac_next(n0, 0) - n0) * inv_h[0] + (s01 - mac_prev(s01, 1)) * inv_h[1] + (s02 - mac_prev(s02, 2)) * inv_h[2]
    ds1 = (mac_next(n1, 1) - n1) * inv_h[1] + (s01 - mac_prev(s01, 0)) * inv_h[0] + (s12 - mac_prev(s12, 2)) * inv_h[2]
    ds2 = (mac_next(n2, 2) - n2) * inv_h[2] + (s02 - mac_prev(s02, 0)) * inv_h[0] + (s12 - mac_prev(s12, 1)) * inv_h[1]
    ds = torch.stack((ds0, ds1, ds2), dim=0)
    return (-dc + ds) / rho


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--action-grids", type=int, nargs="+", default=[4, 8, 12, 16, 24])
    ap.add_argument("--solve-grids", type=int, nargs="+", default=[4, 8, 12, 16])
    ap.add_argument("--solve-steps", type=int, default=3)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    import matched_paths
    args = matched_paths.arguments(ap)

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfvm.periodic_mac import PeriodicMACConfig
    from tensorfvm.periodic_mac_newton import NewtonMACSolver

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#1607",
        "title": "3D Periodic MAC Navier-Stokes Implicit Midpoint Newton-GMRES",
        "threads": n_threads, "sizes": args.sizes, "action_grids": args.action_grids,
        "solve_grids": args.solve_grids, "solve_steps": args.solve_steps,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")

    # 1) 局部 3D MAC 双控制体对流通量方向导数：输入 (B, 12) = [u_here(3), u_nx(3), u_ny(3), u_nz(3)] -> (B, 3, 3)
    def sample_mac_local(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        x = 0.25 * torch.randn(B, 12, dtype=torch.float64, generator=g)
        v = 0.25 * torch.randn(B, 12, dtype=torch.float64, generator=g)
        return (x.to(device=device, dtype=dtype), v.to(device=device, dtype=dtype))

    def conv_local_batch(x):
        u0 = x[:, 0:3]           # (B, 3)
        un = x[:, 3:12].reshape(-1, 3, 3)  # un[:, axis, comp]
        # normal[a, b] = 0.5*(u0[b] + un[a, b]); transp[a, b] = 0.5*(u0[a] + un[b, a])
        normal = 0.5 * (u0[:, None, :] + un)
        transp = 0.5 * (u0[:, :, None] + un.transpose(-1, -2))
        return normal * transp

    def conv_local_single(x1):
        u0 = x1[0:3]
        un = x1[3:12].reshape(3, 3)
        normal = 0.5 * (u0[None, :] + un)
        transp = 0.5 * (u0[:, None] + un.T)
        return normal * transp

    def conv_local_jvp_single(x1, v1):
        return torch.func.jvp(conv_local_single, (x1,), (v1,))[1]

    def conv_local_analytic(x, v):
        u0, un = x[:, 0:3], x[:, 3:12].reshape(-1, 3, 3)
        v0, vn = v[:, 0:3], v[:, 3:12].reshape(-1, 3, 3)
        normal = 0.5 * (u0[:, None, :] + un)
        transp = 0.5 * (u0[:, :, None] + un.transpose(-1, -2))
        dnormal = 0.5 * (v0[:, None, :] + vn)
        dtransp = 0.5 * (v0[:, :, None] + vn.transpose(-1, -2))
        return dnormal * transp + normal * dtransp

    def setup_repo_solver(n, dt_s=0.05, viscosity=0.05):
        s = NewtonMACSolver(PeriodicMACConfig(nx=n, ny=n, nz=n, time_step_s=dt_s, viscosity_pa_s=viscosity))
        g = torch.Generator(device="cpu").manual_seed(42)
        u = 0.2 * torch.randn(s.velocity.shape, dtype=torch.float64, generator=g)
        s.velocity = s.project(u)[0] + torch.tensor([0.15, -0.08, 0.03], dtype=torch.float64)[:, None, None, None]
        return s

    def make_dev_consts(s_cpu, dev, dt):
        inv_h = torch.tensor([1.0 / h for h in s_cpu.spacing], dtype=dt, device=dev)
        sym = s_cpu.symbol.to(device=dev, dtype=dt)
        div_proj = torch.zeros_like(sym)
        mask = sym > 0
        div_proj[mask] = 1.0 / sym[mask]
        c = s_cpu.config
        dt_t = torch.tensor(c.time_step_s, dtype=dt, device=dev)
        rho_t = torch.tensor(c.density_kg_m3, dtype=dt, device=dev)
        mu_t = torch.tensor(c.viscosity_pa_s, dtype=dt, device=dev)
        helm_inv = 1.0 / (1.0 + 0.5 * dt_t * (mu_t / rho_t) * sym)
        return inv_h, div_proj, helm_inv, dt_t, rho_t, mu_t

    def res_action_ad_full(mid, d, inv_h, div_proj, dt_t, rho_t, mu_t):
        da = torch.func.jvp(lambda u_: mac_accel_functional(u_, inv_h, rho_t, mu_t), (mid,), (d,))[1]
        return d - 0.5 * dt_t * mac_projection(da, inv_h, div_proj)

    def accel_jvp_ad_only(mid, d, inv_h, rho_t, mu_t):
        return torch.func.jvp(lambda u_: mac_accel_functional(u_, inv_h, rho_t, mu_t), (mid,), (d,))[1]

    with _gpu_ctx(args.devices):
        # 1) 局部 3D MAC 对流通量 JVP A0–A5 + 矩阵形式对照 + 代理标量正反向
        ab.bench_jvp(
            rec, case=CASE, kind="local_jvp",
            sample=sample_mac_local, primal_batch=conv_local_batch,
            jvp_single=conv_local_jvp_single, a1_opt=conv_local_analytic,
            a1_orig=None, primal_single=conv_local_single,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 物理自检：Taylor-Green 离散衰减率核验（N=8, dt=0.025, nu=0.1, 10 步）
        phys_checks = {}
        s_tg = NewtonMACSolver(PeriodicMACConfig(nx=8, ny=8, nz=8, time_step_s=0.025, viscosity_pa_s=0.1))
        x0, y0, _ = s_tg.face_coordinates(0)
        x1, y1, _ = s_tg.face_coordinates(1)
        nu_tg = 0.1 / s_tg.config.density_kg_m3
        lam_tg = 8.0 * (math.sin(s_tg.spacing[0] / 2.0) ** 2) / (s_tg.spacing[0] ** 2)
        s_tg.velocity = torch.stack((torch.sin(x0) * torch.cos(y0), -torch.cos(x1) * torch.sin(y1), torch.zeros_like(x0)))
        for _ in range(10):
            s_tg.step_newton(backend="analytic", precondition=True)
        exact_tg = math.exp(-nu_tg * lam_tg * s_tg.time) * torch.stack(
            (torch.sin(x0) * torch.cos(y0), -torch.cos(x1) * torch.sin(y1), torch.zeros_like(x0))
        )
        phys_checks["taylor_green_N8_10steps"] = ab.rel_err(s_tg.velocity, exact_tg)
        ab.log(f"{CASE} physics-check Taylor-Green N=8 10 steps: rel_err={phys_checks['taylor_green_N8_10steps']:.3e}")

        # 2) 整场 3D 周期 MAC 投影残差算子 action（与 scripts/adnum_c09.py 同物理设置）
        for N in args.action_grids:
            s_cpu = setup_repo_solver(N, dt_s=0.05, viscosity=0.05)
            u_cpu = s_cpu.velocity.clone()
            d_cpu = torch.randn(u_cpu.shape, dtype=torch.float64, generator=torch.Generator().manual_seed(9))
            ndof = 3 * N * N * N
            slabel = f"N={N}(dof={ndof})"
            inv_h64, div_p64, _, dt64, rho64, mu64 = make_dev_consts(s_cpu, torch.device("cpu"), torch.float64)
            with torch.no_grad():
                ref_res = s_cpu.residual(u_cpu, u_cpu)
                ref_act = s_cpu.residual_action(u_cpu, u_cpu, d_cpu, backend="analytic")
                chk_act = ab.rel_err(
                    d_cpu - 0.5 * dt64 * mac_projection(
                        mac_accel_jvp_analytic(u_cpu, d_cpu, inv_h64, rho64, mu64), inv_h64, div_p64),
                    ref_act,
                )
            rec.meta.setdefault("ref_check", {})[f"{CASE}:field_jvp:{slabel}"] = {"a1_opt_vs_a1_orig": chk_act}
            ab.log(f"ref-check {CASE} field_jvp {slabel}: a1_opt_vs_a1_orig={chk_act:.2e}")

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    u_d = u_cpu.to(device=dev, dtype=dt)
                    d_d = d_cpu.to(device=dev, dtype=dt)
                    inv_h, div_proj, _, dt_t, rho_t, mu_t = make_dev_consts(s_cpu, dev, dt)

                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=lambda: u_d - mac_projection(
                            u_d + dt_t * mac_accel_functional(u_d, inv_h, rho_t, mu_t), inv_h, div_proj),
                        ref=ref_res, reps=args.reps, budget=30.0,
                    )
                    # 原仓 residual_action 强制 CPU FP64，CUDA/FP32 直接调用由 harness 识别为 UNSUPPORTED
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                        fn=lambda s_cpu=s_cpu: s_cpu.residual_action(u_d, u_d, d_d, backend="analytic"),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: d_d - 0.5 * dt_t * mac_projection(
                            mac_accel_jvp_analytic(u_d, d_d, inv_h, rho_t, mu_t), inv_h, div_proj),
                        ref=ref_act, reps=args.reps, budget=30.0,
                        extra_note="device functional analytic + 3D FFT projection",
                    )

                    def field_fd():
                        h = 1e-5 if dt == torch.float64 else 1e-3
                        eps = h * u_d.abs().max().clamp_min(1.0) / d_d.abs().max().clamp_min(1e-12)
                        da = (mac_accel_functional(u_d + eps * d_d, inv_h, rho_t, mu_t)
                              - mac_accel_functional(u_d - eps * d_d, inv_h, rho_t, mu_t)) / (2.0 * eps)
                        return d_d - 0.5 * dt_t * mac_projection(da, inv_h, div_proj)

                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=field_fd, ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                        fn=lambda s_cpu=s_cpu: s_cpu.residual_action(u_d, u_d, d_d, backend="ad"),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: res_action_ad_full(u_d, d_d, inv_h, div_proj, dt_t, rho_t, mu_t),
                        ref=ref_act, reps=args.reps, budget=30.0,
                        extra_note="device jvp(accel_functional) + 3D FFT projection",
                    )
                    if dev.type == "cuda":
                        # 候选 1：整段编译（含 FFT）；候选 2：仅编译 3D 模板 accel JVP + eager FFT 投影
                        def _make_hybrid():
                            c_acc = torch.compile(accel_jvp_ad_only, dynamic=True, fullgraph=False)
                            def _run(mid, d, ih, dp, dtt, rht, mut):
                                return d - 0.5 * dtt * mac_projection(
                                    c_acc(mid.contiguous(), d.contiguous(), ih, rht, mut), ih, dp
                                )
                            return _run

                        c_act, lab, c_s, first = comp.get(
                            (dt_name, "mac_res_action_ad"),
                            [("compile(res_action_ad_full)", res_action_ad_full, "outer"),
                             ("compile(accel_jvp)+eager_fft", _make_hybrid(), "none")],
                            (u_d, d_d, inv_h, div_proj, dt_t, rho_t, mu_t), cdev,
                        )
                        if c_act is not None:
                            ab.record_method(
                                rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_act=c_act: c_act(u_d, d_d, inv_h, div_proj, dt_t, rho_t, mu_t),
                                ref=ref_act, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for field_jvp A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        # 3) 完整 3 步隐式中点 Newton-GMRES 轨迹求解（与 scripts/adnum_c09.py 同物理设置与判据）
        nsteps = args.solve_steps
        for N in args.solve_grids:
            s_ref = setup_repo_solver(N, dt_s=0.05, viscosity=0.05)
            u0_cpu = s_ref.velocity.clone()
            for _ in range(nsteps):
                s_ref.step_newton(backend="analytic", precondition=True)
            ref_u = s_ref.velocity.detach().cpu()
            ndof = 3 * N * N * N
            slabel = f"N={N}(dof={ndof},steps={nsteps})"

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    tol_newton = 1e-12 if dt == torch.float64 else 1e-4
                    gmres_rtol = 1e-9 if dt == torch.float64 else 1e-4
                    gmres_atol = 1e-14 if dt == torch.float64 else 1e-5
                    u0 = u0_cpu.to(device=dev, dtype=dt)
                    inv_h, div_proj, helm_inv, dt_t, rho_t, mu_t = make_dev_consts(s_ref, dev, dt)

                    def helmholtz_precond(vec):
                        v = vec.reshape(3, N, N, N)
                        return torch.fft.ifftn(
                            torch.fft.fftn(v, dim=(1, 2, 3)) * helm_inv, dim=(1, 2, 3)
                        ).real.contiguous().reshape(-1)

                    def mac_residual(new, old):
                        return new - mac_projection(
                            old + dt_t * mac_accel_functional(0.5 * (old + new), inv_h, rho_t, mu_t), inv_h, div_proj
                        )

                    def run_picard():
                        u = u0.clone()
                        for _ in range(nsteps):
                            old = u.clone()
                            guess = old.clone()
                            conv = False
                            for _ in range(100):
                                upd = mac_projection(
                                    old + dt_t * mac_accel_functional(0.5 * (old + guess), inv_h, rho_t, mu_t),
                                    inv_h, div_proj,
                                )
                                rn = float((upd - guess).abs().max().item())
                                guess = upd
                                if rn <= tol_newton:
                                    conv = True
                                    break
                            if not conv:
                                raise RuntimeError("Picard fixed-point did not converge")
                            u = guess
                        return u

                    def run_newton_dev(action_fn):
                        u = u0.clone()
                        for _ in range(nsteps):
                            old = u.clone()
                            y = old.clone()
                            for it in range(101):
                                r = mac_residual(y, old)
                                rn = float(r.abs().max().item())
                                if not math.isfinite(rn):
                                    raise RuntimeError("MAC Newton did not converge: non-finite residual")
                                if rn <= tol_newton:
                                    break
                                if it == 100:
                                    raise RuntimeError(f"MAC Newton did not converge: residual={rn:.3e}")
                                mid = 0.5 * (old + y)

                                def matvec(vec, mid=mid):
                                    return action_fn(mid, vec.reshape(3, N, N, N)).reshape(-1)

                                du_flat, gm = gmres_givens(
                                    matvec, -r.reshape(-1),
                                    rtol=gmres_rtol, atol=gmres_atol,
                                    restart=30, max_restarts=10, precond=helmholtz_precond,
                                )
                                if not gm["converged"]:
                                    raise RuntimeError(f"MAC GMRES did not converge: res={gm['residual']:.3e}")
                                du = du_flat.reshape(3, N, N, N)
                                accepted = False
                                for ls in range(12):
                                    trial = y + (0.5 ** ls) * du
                                    if float(mac_residual(trial, old).abs().max().item()) < rn:
                                        y = trial
                                        accepted = True
                                        break
                                if not accepted:
                                    raise RuntimeError("MAC Newton line search did not converge")
                            u = y
                        return u

                    if args.paired_out:
                        # Same acceleration derivative boundary for both, FFT stays eager.
                        def integrate(kernel):
                            def action(mid, v):
                                da = kernel(mid, v, inv_h, rho_t, mu_t)
                                return v - 0.5 * dt_t * mac_projection(da, inv_h, div_proj)
                            return run_newton_dev(action)

                        matched_paths.compare(args, CASE, SRC_DIR, SHA12, slabel,
                                              mac_accel_jvp_analytic, accel_jvp_ad_only,
                                              integrate, ref_u, phys_checks, picard=run_picard)
                        continue

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=run_picard, ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"Picard fixed-point baseline; tol={tol_newton:.0e}",
                    )
                    if dev.type == "cpu" and dt == torch.float64:
                        def _run_repo(bk):
                            s = setup_repo_solver(N, dt_s=0.05, viscosity=0.05)
                            for _ in range(nsteps):
                                s.step_newton(backend=bk, precondition=True)
                            return s.velocity

                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                            fn=lambda: _run_repo("analytic"), ref=ref_u,
                            reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo NewtonMACSolver.step_newton (CPU FP64 + scipy gmres)",
                        )
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                            fn=lambda: _run_repo("ad"), ref=ref_u,
                            reps=min(args.reps, 5), budget=45.0,
                            extra_note="repo NewtonMACSolver.step_newton AD (CPU FP64 + scipy gmres)",
                        )
                    else:
                        for m_o, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method=m_o, cls=cls_o,
                                note="repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres",
                            )

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: run_newton_dev(
                            lambda mid, v: v - 0.5 * dt_t * mac_projection(
                                mac_accel_jvp_analytic(mid, v, inv_h, rho_t, mu_t), inv_h, div_proj)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + Helmholtz precond + analytic; tol={tol_newton:.0e}",
                    )

                    def _fd_action(mid, v):
                        h = 1e-5 if dt == torch.float64 else 1e-3
                        eps = h * mid.abs().max().clamp_min(1.0) / v.abs().max().clamp_min(1e-12)
                        da = (mac_accel_functional(mid + eps * v, inv_h, rho_t, mu_t)
                              - mac_accel_functional(mid - eps * v, inv_h, rho_t, mu_t)) / (2.0 * eps)
                        return v - 0.5 * dt_t * mac_projection(da, inv_h, div_proj)

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=lambda: run_newton_dev(_fd_action), ref=ref_u,
                        reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + FD action; tol={tol_newton:.0e}",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: run_newton_dev(
                            lambda mid, v: res_action_ad_full(mid, v, inv_h, div_proj, dt_t, rho_t, mu_t)),
                        ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                        extra_note=f"device Givens-GMRES + jvp action; tol={tol_newton:.0e}",
                    )
                    if dev.type == "cuda":
                        def _make_hybrid_s():
                            c_acc = torch.compile(accel_jvp_ad_only, dynamic=True, fullgraph=False)
                            def _run(mid, d, ih, dp, dtt, rht, mut):
                                return d - 0.5 * dtt * mac_projection(
                                    c_acc(mid.contiguous(), d.contiguous(), ih, rht, mut), ih, dp
                                )
                            return _run

                        c_act, lab, c_s, first = comp.get(
                            (dt_name, "mac_res_action_ad"),
                            [("compile(res_action_ad_full)", res_action_ad_full, "outer"),
                             ("compile(accel_jvp)+eager_fft", _make_hybrid_s(), "none")],
                            (u0, u0, inv_h, div_proj, dt_t, rho_t, mu_t), cdev,
                        )
                        if c_act is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_act=c_act: run_newton_dev(
                                    lambda mid, v: c_act(mid, v, inv_h, div_proj, dt_t, rho_t, mu_t)),
                                ref=ref_u, reps=min(args.reps, 5), budget=45.0,
                                compile_s=c_s if first else None,
                                extra_note=f"device Givens-GMRES + {lab}; tol={tol_newton:.0e}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for solver A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    if args.paired_out:
        return matched_paths.finish(args)

    repro = f"python scripts/run_c09.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="3D Periodic MAC Navier-Stokes Implicit Midpoint Newton-GMRES",
        notes=(
            "- `local_jvp`：`size=B` 为独立 3D MAC 双控制体对流通量模板样本数（输入 `(B,12)` -> 3×3 面对流通量），"
            "评测 A0–A5 方向导数、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；\n"
            "- `field_jvp`：`size=3*N^3` 为 `N×N×N` 周期交错网格面速度自由度（`N=4/8/12/16/24`，含 `scripts/adnum_c09.py` 全部档位）；"
            "原仓 `NewtonMACSolver.residual_action` 强制 CPU FP64，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；"
            "`A1-opt`/`A4`/`A5` 采用纯函数式 3D 模板 + `torch.fft.fftn/ifftn` 投影（无原地切片写入与主机同步），"
            "`A5` 依次尝试整段编译与「编译 3D 模板 JVP + eager FFT」两候选；\n"
            "- `solver`：`size=3*N^3`，完整 3 步隐式中点推进（`dt=0.05, nu=0.05`，含 Picard 固定点基线 `A0`）；"
            "原仓 `step_newton` 依赖 CPU FP64 与 scipy GMRES，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；\n"
            "- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-12`、上限 100 步、12 次折半线搜索；"
            "右预处理 Givens GMRES(30) + 亥姆霍兹 FFT 预处理，判据 `||b-Ax||_2 <= max(1e-9*||b||_2, 1e-14)`，最多 10 次重启）；"
            "FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-4, atol=1e-5` 并单列，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
