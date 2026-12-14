"""C16: 耦合弹性闸门 WCSPH 线性化 (TensorSPH #1280, sha 4b926dbb985f).

两层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_jvp / local_jvp_scalar：耦合流体-弹性杆力算子方向导数 F'(q)·d（B=方向批量，
     单系统 n=8 含 64 流体/耦合粒子与 5 杆节点、61 广义节点），及自然标量总势能 E_pot(q)
     的一阶正反向开销比（∇E_pot = -F）；
  2) solver：8 步隐式中心点法 Newton-GMRES 耦合轨迹（T=0.04, dt=0.005，沿用 examples/adnum_c16.py
     规模档 n=6,8,12 并扩展至上限 n=16）。
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402
import torch  # noqa: E402

CASE = "C16"
REPO = "TensorSPH"
SHA12 = "4b926dbb985f"
SRC_DIR = f"{REPO}-{SHA12}"
ALPHA_2D_WENDLAND = 7.0 / (4.0 * math.pi)


def _ancestor_pids():
    pids = set()
    pid = os.getpid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                s = f.read()
            pid = int(s[s.rfind(")") + 2 :].split()[1])
        except Exception:
            break
    return pids


def _safe_gpu_lock(devices):
    if "cuda" not in devices:
        return contextlib.nullcontext()
    try:
        owner_pid = int(open("locks/gpu0/owner").read().split()[0])
        if owner_pid in _ancestor_pids():
            return contextlib.nullcontext()
    except Exception:
        pass
    return ab.gpu_lock(devices)


def build_gate_case(n, ElasticGateCase, interpolation_matrix, PeriodicPressure, PressureConfig, CoupledGate):
    """沿用 examples/adnum_c16.py case(n) 的几何、质量标定与初速度协议。"""
    t = torch.arange(n, dtype=torch.float64) / n
    fluid = torch.cartesian_prod(t[:-1], t)
    height = (n - 1) / n
    cfg = ElasticGateCase(
        gate_height=height,
        n_gate_nodes=n // 2 + 1,
        gate_E=50.0,
        gate_thickness=0.1,
        gate_rho=2.0,
    )
    rod = torch.stack((
        torch.full((cfg.n_gate_nodes,), height, dtype=torch.float64),
        torch.linspace(0.0, height, cfg.n_gate_nodes, dtype=torch.float64),
    ), dim=1)
    weights = interpolation_matrix(t, cfg.n_gate_nodes, height)
    q = torch.cat((fluid, rod), dim=0)
    cloud = torch.cat((fluid, weights @ rod), dim=0)
    pcfg = PressureConfig(1.3 / n)
    p = PeriodicPressure(torch.ones(len(cloud), dtype=torch.float64), pcfg)
    p = PeriodicPressure(p.mass * (1.08 / float(p.density(cloud).mean())), pcfg)
    op = CoupledGate(p, weights, cfg)
    v = torch.zeros_like(q)
    v[: op.nf, 0] = 0.05 * torch.sin(2.0 * math.pi * fluid[:, 0])
    return op, q, v


def make_system_pack(op, dev, dt):
    """提取原仓 CoupledGate 常量张量至指定 (dev, dt)，供无主机同步设备端内核复用。"""
    pcfg = op.pressure.cfg
    cfg = op.case
    l0 = cfg.gate_height / (cfg.n_gate_nodes - 1)
    n_cloud = len(op.pressure.mass)
    return {
        "nf": op.nf,
        "n_cloud": n_cloud,
        "p_mass": op.pressure.mass.to(device=dev, dtype=dt),
        "mass": op.mass.to(device=dev, dtype=dt),
        "free": op.free.to(device=dev),
        "W": op.W.to(device=dev, dtype=dt),
        "WT": op.W.T.contiguous().to(device=dev, dtype=dt),
        "off_diag": ~torch.eye(n_cloud, dtype=torch.bool, device=dev),
        "h": float(pcfg.h),
        "length": float(pcfg.length),
        "rho0": float(pcfg.rho0),
        "c0": float(pcfg.c0),
        "gamma": float(pcfg.gamma),
        "bulk": float(pcfg.bulk_modulus),
        "l0": float(l0),
        "ks": float(cfg.gate_stiffness_axial() / l0),
        "kb": float(cfg.gate_stiffness_bending() / l0),
        "clamped": bool(cfg.clamped_base),
    }


def _rod_coeff(theta, clamped):
    if clamped:
        return theta - torch.cat((theta[..., 1:], torch.zeros_like(theta[..., :1])), dim=-1)
    return torch.cat((-theta[..., :1], theta[..., :-1] - theta[..., 1:], theta[..., -1:]), dim=-1)


def _rod_scatter(g):
    return torch.cat((g[..., :1, :], g[..., 1:, :] - g[..., :-1, :], -g[..., -1:, :]), dim=-2)


def _rod_force(x_rod, pack):
    s = x_rod[..., 1:, :] - x_rod[..., :-1, :]
    r = torch.linalg.vector_norm(s, dim=-1)
    t = s / r.unsqueeze(-1)
    cross = t[..., 1:, 0] * t[..., :-1, 1] - t[..., 1:, 1] * t[..., :-1, 0]
    dot = (t[..., 1:, :] * t[..., :-1, :]).sum(dim=-1).clamp(-1.0, 1.0)
    theta = torch.atan2(cross, dot)
    if pack["clamped"]:
        theta = torch.cat((torch.atan2(t[..., :1, 0], t[..., :1, 1]), theta), dim=-1)
    inv_r2 = torch.reciprocal(r * r)
    a = torch.stack((s[..., 1], -s[..., 0]), dim=-1) * inv_r2.unsqueeze(-1)
    c = _rod_coeff(theta, pack["clamped"])
    g = (pack["ks"] * (1.0 - pack["l0"] / r)).unsqueeze(-1) * s + (pack["kb"] * c).unsqueeze(-1) * a
    return _rod_scatter(g)


def _rod_energy(x_rod, pack):
    s = x_rod[..., 1:, :] - x_rod[..., :-1, :]
    r = torch.linalg.vector_norm(s, dim=-1)
    t = s / r.unsqueeze(-1)
    cross = t[..., 1:, 0] * t[..., :-1, 1] - t[..., 1:, 1] * t[..., :-1, 0]
    dot = (t[..., 1:, :] * t[..., :-1, :]).sum(dim=-1).clamp(-1.0, 1.0)
    theta = torch.atan2(cross, dot)
    if pack["clamped"]:
        theta = torch.cat((torch.atan2(t[..., :1, 0], t[..., :1, 1]), theta), dim=-1)
    return 0.5 * pack["ks"] * (r - pack["l0"]).square().sum(dim=-1) + 0.5 * pack["kb"] * theta.square().sum(dim=-1)


def _rod_action_analytic(x_rod, d_rod, pack):
    s = x_rod[..., 1:, :] - x_rod[..., :-1, :]
    ds = d_rod[..., 1:, :] - d_rod[..., :-1, :]
    r = torch.linalg.vector_norm(s, dim=-1)
    t = s / r.unsqueeze(-1)
    cross = t[..., 1:, 0] * t[..., :-1, 1] - t[..., 1:, 1] * t[..., :-1, 0]
    dot = (t[..., 1:, :] * t[..., :-1, :]).sum(dim=-1).clamp(-1.0, 1.0)
    theta = torch.atan2(cross, dot)
    if pack["clamped"]:
        theta = torch.cat((torch.atan2(t[..., :1, 0], t[..., :1, 1]), theta), dim=-1)
    inv_r2 = torch.reciprocal(r * r)
    a = torch.stack((s[..., 1], -s[..., 0]), dim=-1) * inv_r2.unsqueeze(-1)
    c = _rod_coeff(theta, pack["clamped"])
    radial = (s * ds).sum(dim=-1)
    da = torch.stack((ds[..., 1], -ds[..., 0]), dim=-1) * inv_r2.unsqueeze(-1) - (2.0 * radial * inv_r2).unsqueeze(-1) * a
    dangle = (a * ds).sum(dim=-1)
    dt = dangle[..., 1:] - dangle[..., :-1]
    if pack["clamped"]:
        dt = torch.cat((dangle[..., :1], dt), dim=-1)
    dg = (
        pack["ks"] * ((1.0 - pack["l0"] / r).unsqueeze(-1) * ds + (pack["l0"] * radial * inv_r2 / r).unsqueeze(-1) * s)
        + pack["kb"] * (_rod_coeff(dt, pack["clamped"]).unsqueeze(-1) * a + c.unsqueeze(-1) * da)
    )
    return _rod_scatter(dg)


def _pressure_fields(cloud, pack):
    h, L = pack["h"], pack["length"]
    m, off = pack["p_mass"], pack["off_diag"]
    d = cloud.unsqueeze(-2) - cloud.unsqueeze(-3)
    d = d - L * torch.round(d / L)
    r2 = (d * d).sum(dim=-1)
    r_safe = torch.sqrt(torch.where(off, r2, torch.ones_like(r2)))
    r = torch.where(off, r_safe, torch.zeros_like(r_safe))
    q = r / h
    t = (1.0 - 0.5 * q).clamp_min(0.0)
    t2 = t * t
    t3 = t2 * t
    w = (ALPHA_2D_WENDLAND / (h * h)) * (t2 * t2) * (2.0 * q + 1.0)
    g = ((-5.0 * ALPHA_2D_WENDLAND / (h ** 4)) * t3).unsqueeze(-1) * d

    raw = (w * m).sum(dim=-1)
    rho = raw.clamp_min(0.1 * pack["rho0"])
    p = (pack["bulk"] * ((rho / pack["rho0"]).pow(pack["gamma"]) - 1.0)).clamp_min(0.0)
    a = p / (rho * rho)
    return d, r_safe, t2, t3, g, raw, rho, p, a


def coupled_force_opt(q, pack):
    """设备无关耦合力（无原子 scatter 的全对规约，支持单样本 (N,2) 与批量 (B,N,2)，零主机同步）。"""
    nf = pack["nf"]
    m = pack["p_mass"]
    cloud = torch.cat((q[..., :nf, :], torch.matmul(pack["W"], q[..., nf:, :])), dim=-2)
    _, _, _, _, g, _, _, _, a = _pressure_fields(cloud, pack)
    coeff = (a.unsqueeze(-1) + a.unsqueeze(-2)) * m
    pf = -(coeff.unsqueeze(-1) * g).sum(dim=-2)
    mf = m.unsqueeze(-1) * pf
    f_fluid = mf[..., :nf, :]
    f_gate = torch.matmul(pack["WT"], mf[..., nf:, :]) + _rod_force(q[..., nf:, :], pack)
    return torch.cat((f_fluid, f_gate), dim=-2)


def coupled_energy_opt(q, pack):
    """自然物理总势能 E_pot(q) = E_pressure(map(q)) + E_rod(q_rod)，满足 ∇_q E_pot = -F(q)。"""
    nf = pack["nf"]
    cloud = torch.cat((q[..., :nf, :], torch.matmul(pack["W"], q[..., nf:, :])), dim=-2)
    _, _, _, _, _, _, rho, _, _ = _pressure_fields(cloud, pack)
    rho0, gamma, bulk = pack["rho0"], pack["gamma"], pack["bulk"]
    rc = rho.clamp_min(rho0)
    e = bulk * (((rc / rho0).pow(gamma - 1.0) - 1.0) / ((gamma - 1.0) * rho0) + 1.0 / rc - 1.0 / rho0)
    e_p = (pack["p_mass"] * e).sum(dim=-1)
    return e_p + _rod_energy(q[..., nf:, :], pack)


def coupled_action_opt(q, d_in, pack):
    """充分优化的耦合解析方向导数（无原子 scatter 的全对规约，零主机同步，复用同一内核公式）。"""
    nf = pack["nf"]
    m, h, off = pack["p_mass"], pack["h"], pack["off_diag"]
    cloud = torch.cat((q[..., :nf, :], torch.matmul(pack["W"], q[..., nf:, :])), dim=-2)
    dcloud = torch.cat((d_in[..., :nf, :], torch.matmul(pack["W"], d_in[..., nf:, :])), dim=-2)
    d, r_safe, t2, t3, g, raw, rho, p, a = _pressure_fields(cloud, pack)

    dd = dcloud.unsqueeze(-2) - dcloud.unsqueeze(-3)
    dw = (g * dd).sum(dim=-1)
    drho = (dw * m).sum(dim=-1)
    drho = drho * (raw >= 0.1 * pack["rho0"]).to(rho.dtype)
    dp = (pack["c0"] ** 2) * (rho / pack["rho0"]).pow(pack["gamma"] - 1.0) * drho * (rho >= pack["rho0"]).to(rho.dtype)
    da = dp / (rho * rho) - 2.0 * p * drho / (rho * rho * rho)
    inv_r = torch.where(off, torch.reciprocal(r_safe), torch.zeros_like(r_safe))
    dg = ((-5.0 * ALPHA_2D_WENDLAND / (h ** 4)) * t3).unsqueeze(-1) * dd + (
        (7.5 * ALPHA_2D_WENDLAND / (h ** 5)) * t2 * (d * dd).sum(dim=-1) * inv_r
    ).unsqueeze(-1) * d

    pair = (
        ((da.unsqueeze(-1) + da.unsqueeze(-2)) * m).unsqueeze(-1) * g
        + ((a.unsqueeze(-1) + a.unsqueeze(-2)) * m).unsqueeze(-1) * dg
    )
    pa = -pair.sum(dim=-2)
    mf = m.unsqueeze(-1) * pa
    a_fluid = mf[..., :nf, :]
    a_gate = torch.matmul(pack["WT"], mf[..., nf:, :]) + _rod_action_analytic(q[..., nf:, :], d_in[..., nf:, :], pack)
    return torch.cat((a_fluid, a_gate), dim=-2)


def coupled_action_fd(q, d_in, pack, fd_step):
    """设备端中心差分方向导数（用于 solver 层 A2）。"""
    nrm = float(d_in.abs().max().item())
    if nrm == 0.0:
        return torch.zeros_like(q)
    eps = fd_step * pack["h"] / nrm
    return (coupled_force_opt(q + eps * d_in, pack) - coupled_force_opt(q - eps * d_in, pack)) / (2.0 * eps)


def coupled_step_dev(q, v, dt, pack, action_fn, *, tol=1e-11, max_iterations=20,
                     gmres_rtol=1e-9, gmres_atol=1e-14):
    """设备端隐式中心点 Newton-GMRES 步进：与原仓 CoupledGate.step 同残差、同 max-norm 判据、
    同 GMRES(restart=30, maxiter=10→maxit=300) 与显式真残差验收、同 12 步减半回溯。"""
    y = q + dt * v
    scale = 0.5 * dt * dt
    free = pack["free"]
    inv_m = torch.reciprocal(pack["mass"]).unsqueeze(-1)
    n_free = int(free.sum().item())

    def accel(z):
        return torch.where(free, coupled_force_opt(z, pack) * inv_m, torch.zeros_like(z))

    def residual(z):
        return (z - q - dt * v - scale * accel(0.5 * (q + z)))[free]

    for it in range(max_iterations + 1):
        r = residual(y)
        rn = float(r.abs().max().item())
        if not math.isfinite(rn):
            raise RuntimeError(f"coupled Newton did not converge (nonfinite residual={rn})")
        if rn <= tol:
            return y, v + dt * accel(0.5 * (q + y))
        if it == max_iterations:
            break
        mid = 0.5 * (q + y)

        def matvec(z_flat):
            d = torch.zeros_like(q)
            d[free] = z_flat
            a = action_fn(mid, d) * inv_m
            return (d - (0.5 * scale) * a)[free]

        rhs = -r
        bn = float(torch.linalg.vector_norm(rhs).item())
        rtol_eff = gmres_rtol * min(bn, 1.0)
        dx, info = ab.gmres_torch(
            matvec, rhs, rtol=rtol_eff, atol=gmres_atol, restart=min(30, n_free), maxit=300,
        )
        err = float(torch.linalg.vector_norm(matvec(dx) - rhs).item())
        if not info["converged"] or not math.isfinite(err) or err > max(gmres_rtol * bn, gmres_atol):
            raise RuntimeError(f"coupled GMRES did not converge (err={err:.3e}, bn={bn:.3e})")

        accepted = False
        for ls in range(12):
            trial = y.clone()
            trial[free] = trial[free] + (0.5 ** ls) * dx
            if float(residual(trial).abs().max().item()) < rn:
                y = trial
                accepted = True
                break
        if not accepted:
            raise RuntimeError("coupled Newton line search did not converge")
    raise RuntimeError(f"coupled Newton did not converge (residual={rn:.3e})")


def run_trajectory_dev(q0, v0, dt, steps, pack, action_fn, **kw):
    q, v = q0.clone(), v0.clone()
    for _ in range(steps):
        q, v = coupled_step_dev(q, v, dt, pack, action_fn, **kw)
    return q, v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=[8, 32, 128, 512, 2048])
    p.add_argument("--jvp-n", type=int, default=8)
    p.add_argument("--grid-sizes", type=int, nargs="+", default=[6, 8, 12, 16])
    p.add_argument("--traj-steps", type=int, default=8)
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorsph.fsi_elastic_gate import ElasticGateCase, interpolation_matrix  # noqa: E402
    from tensorsph.fsi_gate_linearization import CoupledGate  # noqa: E402
    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 1280,
        "title": "Coupled Elastic-Gate WCSPH Linearization & Implicit Midpoint GMRES",
        "threads": n_threads, "sizes": args.sizes, "jvp_n": args.jvp_n,
        "grid_sizes": args.grid_sizes, "traj_steps": args.traj_steps,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    # 构建 local_jvp 所用固定耦合系统（默认 n=8：64 流体/耦合粒子，61 广义节点）
    op_jvp, q_base_jvp, _ = build_gate_case(
        args.jvp_n, ElasticGateCase, interpolation_matrix, PeriodicPressure, PressureConfig, CoupledGate,
    )
    jvp_packs = {("cpu", torch.float64): make_system_pack(op_jvp, torch.device("cpu"), torch.float64)}
    for dname in args.devices:
        dev = ab.dev_of(dname)
        if dev.type == "cuda" and not torch.cuda.is_available():
            continue
        for dt in dtypes:
            jvp_packs[(dev.type, dt)] = make_system_pack(op_jvp, dev, dt)

    def get_pack(t):
        return jvp_packs[(t.device.type, t.dtype)]

    def sample_jvp(B, dtype, dev, seed):
        gen = torch.Generator(device="cpu").manual_seed(seed)
        d = torch.randn((B,) + tuple(q_base_jvp.shape), generator=gen, dtype=torch.float64)
        q_b = q_base_jvp.unsqueeze(0) + 1.0e-4 * d
        return q_b.to(device=dev, dtype=dtype), d.to(device=dev, dtype=dtype)

    def primal_batch(Q):
        return coupled_force_opt(Q, get_pack(Q))

    def primal_single(q1):
        return coupled_force_opt(q1, get_pack(q1))

    def jvp_single(q1, d1):
        return torch.func.jvp(primal_single, (q1,), (d1,))[1]

    def a1_opt(Q, D):
        return coupled_action_opt(Q, D, get_pack(Q))

    def a1_orig(Q, D):
        return torch.stack([op_jvp.action(Q[b], D[b], backend="analytic") for b in range(Q.shape[0])], dim=0)

    def scalar_pot(Q):
        return coupled_energy_opt(Q, get_pack(Q))

    def scalar_pot_grad(Q):
        return -coupled_force_opt(Q, get_pack(Q))

    comp = ab.CompileCache(rec)

    with _safe_gpu_lock(args.devices):
        # 1) 局部方向导数层 A0–A5 + 自然总势能标量一阶正反向
        ab.bench_jvp(
            rec, case=CASE, sample=sample_jvp,
            primal_batch=primal_batch, primal_single=primal_single,
            jvp_single=jvp_single, a1_opt=a1_opt, a1_orig=a1_orig,
            scalar_fn=scalar_pot, scalar_grad_analytic=scalar_pot_grad,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_jvp", size_prefix=f"n{args.jvp_n}_B=", seed=42, reps=args.reps,
            a3_max_full_B=64,
        )

        # 2) 完整层：8 步隐式中心点法 Newton-GMRES 耦合轨迹（n=6, 8, 12, 16）
        dt_traj = 0.04 / args.traj_steps
        for n in args.grid_sizes:
            op, q0_64, v0_64 = build_gate_case(
                n, ElasticGateCase, interpolation_matrix, PeriodicPressure, PressureConfig, CoupledGate,
            )
            n_q = len(q0_64)
            slabel = f"n={n}(N={n_q},cloud={len(op.pressure.mass)})"

            def _repo_traj(backend):
                q, v = q0_64.clone(), v0_64.clone()
                for _ in range(args.traj_steps):
                    q, v, _ = op.step(q, v, dt_traj, backend=backend)
                return q, v

            ref_traj = _repo_traj("analytic")
            pack_cpu64 = make_system_pack(op, torch.device("cpu"), torch.float64)
            opt_traj = run_trajectory_dev(
                q0_64, v0_64, dt_traj, args.traj_steps, pack_cpu64,
                lambda mid, d, pk=pack_cpu64: coupled_action_opt(mid, d, pk),
            )
            rec.meta.setdefault("ref_check", {})[f"{CASE}:solver:{slabel}"] = {
                "a1_opt_vs_a1_orig": ab.rel_err(opt_traj, ref_traj),
            }

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    pack = make_system_pack(op, dev, dt)
                    q0 = q0_64.to(device=dev, dtype=dt)
                    v0 = v0_64.to(device=dev, dtype=dt)
                    tol_n = 1e-11 if dt == torch.float64 else 1e-4
                    grtol = 1e-9 if dt == torch.float64 else 1e-4
                    gatol = 1e-14 if dt == torch.float64 else 1e-6
                    fd_h = 1e-6 if dt == torch.float64 else 2e-3
                    fp32_note = "FP32 Newton tol=1e-4, GMRES rtol=1e-4 (fp64=1e-11/1e-9)" if dt == torch.float32 else None
                    kw = dict(tol=tol_n, max_iterations=20, gmres_rtol=grtol, gmres_atol=gatol)

                    def repo_call(backend, q_in=q0, v_in=v0):
                        q, v = q_in.clone(), v_in.clone()
                        for _ in range(args.traj_steps):
                            q, v, _ = op.step(q, v, dt_traj, backend=backend)
                        return q, v

                    def act_analytic(mid, d, pk=pack):
                        return coupled_action_opt(mid, d, pk)

                    def act_fd(mid, d, pk=pack, h_s=fd_h):
                        return coupled_action_fd(mid, d, pk, h_s)

                    def act_jvp(mid, d, pk=pack):
                        return torch.func.jvp(lambda z: coupled_force_opt(z, pk), (mid,), (d,))[1]

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_q, method="A1-orig", cls="analytic",
                        fn=lambda: repo_call("analytic"), ref=ref_traj,
                        reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_q, method="A1-opt", cls="analytic",
                        fn=lambda: run_trajectory_dev(q0, v0, dt_traj, args.traj_steps, pack, act_analytic, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_q, method="A2", cls="fd",
                        fn=lambda: run_trajectory_dev(q0, v0, dt_traj, args.traj_steps, pack, act_fd, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_q, method="A3-orig", cls="ad",
                        fn=lambda: repo_call("ad"), ref=ref_traj,
                        reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_q, method="A4", cls="ad",
                        fn=lambda: run_trajectory_dev(q0, v0, dt_traj, args.traj_steps, pack, act_jvp, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    if dev.type == "cuda":
                        probe_d = torch.zeros_like(q0)
                        probe_d[0, 0] = 1.0
                        a1_c, _, c1, rec1 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a1c"),
                            [("torch.compile(coupled_action_opt)", act_analytic, "outer")],
                            (q0, probe_d), dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_q, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c: run_trajectory_dev(q0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                compile_s=c1 if rec1 else None,
                                extra_note=("torch.compile(A1-opt)" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        a5_c, a5_lab, c5, rec5 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a5"),
                            [("torch.compile(jvp(coupled_force_opt))", act_jvp, "outer")],
                            (q0, probe_d), dev,
                        )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_q, method="A5", cls="ad",
                                fn=lambda fn=a5_c: run_trajectory_dev(q0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                compile_s=c5 if rec5 else None,
                                extra_note=(f"A5={a5_lab}" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_q, method="A5",
                                note="torch.compile(jvp) failed for solver action (see compile_failures)",
                            )
                    del q0, v0
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c16.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Coupled Elastic-Gate WCSPH Linearization & Implicit Midpoint GMRES (TensorSPH)",
        notes=(
            f"- `local_jvp`（固定耦合系统 `n={args.jvp_n}`，size=`n{args.jvp_n}_B=` 方向向量批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，$B>2048$ 在 32GB 主机 CPU 内存下易触发 OOM）：沿用 `examples/adnum_c16.py` 几何与 `q_b = q + 1e-4*d` 协议；`A1-orig` 逐方向调用原仓 `CoupledGate.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（复用同一 Wendland C2 + Tait 压力与弹性杆公式，代数消去 `grad W` 中 `r/r` 零除项以兼容 FP32）；`A3/A4/A5` 为逐样本/vmap/compile 的 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为显式构造完整雅可比再乘向量的矩阵对照。\n"
            "- `local_jvp_scalar`：自然物理总势能 `E_pot(q)=E_pressure(map(q))+E_rod(q_rod)` 及其解析梯度 `A1g-opt=-F(q)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。\n"
            "- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=34/61/139/249` 广义节点、粒子云 `36/64/144/256` 触及原仓 256 上限）：8 步隐式中心点法轨迹（`T=0.04, dt=0.005`）；设备端薄适配器 `coupled_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 `scipy.sparse.linalg.gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=20`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收；按 `rtol_eff=rtol*min(||b||,1)` 抵消 `gmres_torch` 的 `max(||b||,1)` 下限）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。\n"
            "- 已知边界：单系统 `solver` 每次 GMRES 仅 68–496 自由度，CUDA 易受内核启动延迟主导出现性能反转；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
