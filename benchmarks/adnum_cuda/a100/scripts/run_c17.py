"""C17: 周期 WCSPH 隐式压力算子 (TensorSPH #1278, sha 55adf778e3ca).

两层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_jvp / local_jvp_scalar：周期 WCSPH 压力加速度方向导数 F'(x)·v（B=方向批量，
     单系统 n=8 含 64 粒子、2016 粒子对），及自然标量内部压力势能 E_int(x)
     的一阶正反向开销比（∇E_int = -m·F）；
  2) solver：4 步隐式中心点法 Newton-GMRES 声波轨迹（T=0.04, dt=0.01，沿用 examples/adnum_c17.py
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

CASE = "C17"
REPO = "TensorSPH"
SHA12 = "55adf778e3ca"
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


def build_pressure_case(n, PeriodicPressure, PressureConfig):
    """沿用 examples/adnum_c17.py case(n) 的晶格布局、质量标定与声波初速度协议。"""
    t = torch.arange(n, dtype=torch.float64) / n
    x = torch.cartesian_prod(t, t)
    cfg = PressureConfig(1.3 / n)
    op = PeriodicPressure(torch.ones(len(x), dtype=torch.float64), cfg)
    op = PeriodicPressure(op.mass * (1.08 / float(op.density(x).mean())), cfg)
    v = torch.zeros_like(x)
    v[:, 0] = 0.01 * torch.sin(2.0 * math.pi * x[:, 0])
    return op, x, v


def make_pressure_pack(op, dev, dt):
    cfg = op.cfg
    n_part = len(op.mass)
    return {
        "n_part": n_part,
        "mass": op.mass.to(device=dev, dtype=dt),
        "off_diag": ~torch.eye(n_part, dtype=torch.bool, device=dev),
        "h": float(cfg.h),
        "length": float(cfg.length),
        "rho0": float(cfg.rho0),
        "c0": float(cfg.c0),
        "gamma": float(cfg.gamma),
        "bulk": float(cfg.bulk_modulus),
    }


def _fields(x, pack):
    h, L, m, off = pack["h"], pack["length"], pack["mass"], pack["off_diag"]
    d = x.unsqueeze(-2) - x.unsqueeze(-3)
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


def pressure_force_opt(x, pack):
    _, _, _, _, g, _, _, _, a = _fields(x, pack)
    coeff = (a.unsqueeze(-1) + a.unsqueeze(-2)) * pack["mass"]
    return -(coeff.unsqueeze(-1) * g).sum(dim=-2)


def pressure_energy_opt(x, pack):
    """自然物理内能 E_int(x) = sum_a m_a e(rho_a)，满足 ∇_x E_int = -m * force(x)。"""
    _, _, _, _, _, _, rho, _, _ = _fields(x, pack)
    rho0, gamma, bulk = pack["rho0"], pack["gamma"], pack["bulk"]
    rc = rho.clamp_min(rho0)
    e = bulk * (((rc / rho0).pow(gamma - 1.0) - 1.0) / ((gamma - 1.0) * rho0) + 1.0 / rc - 1.0 / rho0)
    return (pack["mass"] * e).sum(dim=-1)


def pressure_action_opt(x, v_dir, pack):
    """充分优化的解析方向导数（无原子 scatter 的全对规约，零主机同步，复用 Wendland C2 + Tait 公式）。"""
    d, r_safe, t2, t3, g, raw, rho, p, a = _fields(x, pack)
    m, h, off = pack["mass"], pack["h"], pack["off_diag"]

    dd = v_dir.unsqueeze(-2) - v_dir.unsqueeze(-3)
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
    return -pair.sum(dim=-2)


def pressure_action_fd(x, v_dir, pack, fd_step):
    v = v_dir - v_dir.mean(dim=-2, keepdim=True)
    nrm = float(v.abs().max().item())
    if nrm == 0.0:
        return torch.zeros_like(x)
    eps = fd_step * pack["h"] / nrm
    return (pressure_force_opt(x + eps * v, pack) - pressure_force_opt(x - eps * v, pack)) / (2.0 * eps)


def pressure_step_dev(x, v, dt, pack, action_fn, *, tol=1e-11, max_iterations=15,
                      gmres_rtol=1e-9, gmres_atol=1e-14):
    """设备端隐式中心点 Newton-GMRES 步进：与原仓 PeriodicPressure.step 保持同一残差、
    max-norm 判据、迭代上限 15、12 步回溯与 GMRES(restart=30, maxiter=10→maxit=300) 真残差验收。"""
    y = x + dt * v
    scale = 0.5 * dt * dt
    n_dof = x.numel()

    def residual(z):
        return z - x - dt * v - scale * pressure_force_opt(0.5 * (x + z), pack)

    for it in range(max_iterations + 1):
        r = residual(y)
        rn = float(r.abs().max().item())
        if not math.isfinite(rn):
            raise RuntimeError(f"midpoint Newton did not converge (nonfinite residual={rn})")
        if rn <= tol:
            return y, v + dt * pressure_force_opt(0.5 * (x + y), pack)
        if it == max_iterations:
            break
        mid = 0.5 * (x + y)

        def matvec(z_flat):
            d = z_flat.reshape_as(x)
            return (d - (0.5 * scale) * action_fn(mid, d)).reshape(-1)

        rhs = -r.reshape(-1)
        bn = float(torch.linalg.vector_norm(rhs).item())
        rtol_eff = gmres_rtol * min(bn, 1.0)
        dy_flat, info = ab.gmres_torch(
            matvec, rhs, rtol=rtol_eff, atol=gmres_atol, restart=min(30, n_dof), maxit=300,
        )
        err = float(torch.linalg.vector_norm(matvec(dy_flat) - rhs).item())
        if not info["converged"] or not math.isfinite(err) or err > max(gmres_rtol * bn, gmres_atol):
            raise RuntimeError(f"pressure GMRES did not converge (err={err:.3e}, bn={bn:.3e})")
        dy = dy_flat.reshape_as(x)
        accepted = False
        for ls in range(12):
            trial = y + (0.5 ** ls) * dy
            if float(residual(trial).abs().max().item()) < rn:
                y = trial
                accepted = True
                break
        if not accepted:
            raise RuntimeError("midpoint Newton line search did not converge")
    raise RuntimeError(f"midpoint Newton did not converge (residual={rn:.3e})")


def run_trajectory_dev(x0, v0, dt, steps, pack, action_fn, **kw):
    x, v = x0.clone(), v0.clone()
    for _ in range(steps):
        x, v = pressure_step_dev(x, v, dt, pack, action_fn, **kw)
    return x, v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=[8, 32, 128, 512, 2048])
    p.add_argument("--jvp-n", type=int, default=8)
    p.add_argument("--grid-sizes", type=int, nargs="+", default=[6, 8, 12, 16])
    p.add_argument("--traj-steps", type=int, default=4)
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorsph.wcsph.implicit_pressure import PeriodicPressure, PressureConfig  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 1278,
        "title": "Periodic WCSPH Implicit Pressure Operator & Midpoint GMRES",
        "threads": n_threads, "sizes": args.sizes, "jvp_n": args.jvp_n,
        "grid_sizes": args.grid_sizes, "traj_steps": args.traj_steps,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    op_jvp, x_base_jvp, _ = build_pressure_case(args.jvp_n, PeriodicPressure, PressureConfig)
    jvp_packs = {("cpu", torch.float64): make_pressure_pack(op_jvp, torch.device("cpu"), torch.float64)}
    for dname in args.devices:
        dev = ab.dev_of(dname)
        if dev.type == "cuda" and not torch.cuda.is_available():
            continue
        for dt in dtypes:
            jvp_packs[(dev.type, dt)] = make_pressure_pack(op_jvp, dev, dt)

    def get_pack(t):
        return jvp_packs[(t.device.type, t.dtype)]

    def sample_jvp(B, dtype, dev, seed):
        gen = torch.Generator(device="cpu").manual_seed(seed)
        v_dir = torch.randn((B,) + tuple(x_base_jvp.shape), generator=gen, dtype=torch.float64)
        x_b = x_base_jvp.unsqueeze(0) + 1.0e-4 * v_dir
        return x_b.to(device=dev, dtype=dtype), v_dir.to(device=dev, dtype=dtype)

    def primal_batch(X):
        return pressure_force_opt(X, get_pack(X))

    def primal_single(x1):
        return pressure_force_opt(x1, get_pack(x1))

    def jvp_single(x1, v1):
        return torch.func.jvp(primal_single, (x1,), (v1,))[1]

    def a1_opt(X, V):
        return pressure_action_opt(X, V, get_pack(X))

    def a1_orig(X, V):
        return torch.stack([op_jvp.action(X[b], V[b], backend="analytic") for b in range(X.shape[0])], dim=0)

    def scalar_energy(X):
        return pressure_energy_opt(X, get_pack(X))

    def scalar_energy_grad(X):
        pk = get_pack(X)
        return -pk["mass"].unsqueeze(-1) * pressure_force_opt(X, pk)

    comp = ab.CompileCache(rec)

    with _safe_gpu_lock(args.devices):
        # 1) 局部方向导数层 A0–A5 + 自然内能标量一阶正反向
        ab.bench_jvp(
            rec, case=CASE, sample=sample_jvp,
            primal_batch=primal_batch, primal_single=primal_single,
            jvp_single=jvp_single, a1_opt=a1_opt, a1_orig=a1_orig,
            scalar_fn=scalar_energy, scalar_grad_analytic=scalar_energy_grad,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_jvp", size_prefix=f"n{args.jvp_n}_B=", seed=42, reps=args.reps,
            a3_max_full_B=64,
        )

        # 2) 完整层：4 步隐式中心点法 Newton-GMRES 声波轨迹（n=6, 8, 12, 16）
        dt_traj = 0.04 / args.traj_steps
        for n in args.grid_sizes:
            op, x0_64, v0_64 = build_pressure_case(n, PeriodicPressure, PressureConfig)
            n_p = len(x0_64)
            slabel = f"n={n}(N={n_p})"

            def _repo_traj(backend):
                q, w = x0_64.clone(), v0_64.clone()
                for _ in range(args.traj_steps):
                    q, w, _ = op.step(q, w, dt_traj, backend=backend)
                return q, w

            ref_traj = _repo_traj("analytic")
            pack_cpu64 = make_pressure_pack(op, torch.device("cpu"), torch.float64)
            opt_traj = run_trajectory_dev(
                x0_64, v0_64, dt_traj, args.traj_steps, pack_cpu64,
                lambda mid, d, pk=pack_cpu64: pressure_action_opt(mid, d, pk),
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
                    pack = make_pressure_pack(op, dev, dt)
                    x0 = x0_64.to(device=dev, dtype=dt)
                    v0 = v0_64.to(device=dev, dtype=dt)
                    tol_n = 1e-11 if dt == torch.float64 else 1e-4
                    grtol = 1e-9 if dt == torch.float64 else 1e-4
                    gatol = 1e-14 if dt == torch.float64 else 1e-6
                    fd_h = 1e-6 if dt == torch.float64 else 2e-3
                    fp32_note = "FP32 Newton tol=1e-4, GMRES rtol=1e-4 (fp64=1e-11/1e-9)" if dt == torch.float32 else None
                    kw = dict(tol=tol_n, max_iterations=15, gmres_rtol=grtol, gmres_atol=gatol)

                    def repo_call(backend, x_in=x0, v_in=v0):
                        q, w = x_in.clone(), v_in.clone()
                        for _ in range(args.traj_steps):
                            q, w, _ = op.step(q, w, dt_traj, backend=backend)
                        return q, w

                    def act_analytic(mid, d, pk=pack):
                        return pressure_action_opt(mid, d, pk)

                    def act_fd(mid, d, pk=pack, h_s=fd_h):
                        return pressure_action_fd(mid, d, pk, h_s)

                    def act_jvp(mid, d, pk=pack):
                        return torch.func.jvp(lambda z: pressure_force_opt(z, pk), (mid,), (d,))[1]

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_p, method="A1-orig", cls="analytic",
                        fn=lambda: repo_call("analytic"), ref=ref_traj,
                        reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_p, method="A1-opt", cls="analytic",
                        fn=lambda: run_trajectory_dev(x0, v0, dt_traj, args.traj_steps, pack, act_analytic, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_p, method="A2", cls="fd",
                        fn=lambda: run_trajectory_dev(x0, v0, dt_traj, args.traj_steps, pack, act_fd, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_p, method="A3-orig", cls="ad",
                        fn=lambda: repo_call("ad"), ref=ref_traj,
                        reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_p, method="A4", cls="ad",
                        fn=lambda: run_trajectory_dev(x0, v0, dt_traj, args.traj_steps, pack, act_jvp, **kw),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0, extra_note=fp32_note,
                    )
                    if dev.type == "cuda":
                        probe_d = torch.zeros_like(x0)
                        probe_d[0, 0] = 1.0
                        a1_c, _, c1, rec1 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a1c"),
                            [("torch.compile(pressure_action_opt)", act_analytic, "outer")],
                            (x0, probe_d), dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_p, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c: run_trajectory_dev(x0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                compile_s=c1 if rec1 else None,
                                extra_note=("torch.compile(A1-opt)" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        a5_c, a5_lab, c5, rec5 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a5"),
                            [("torch.compile(jvp(pressure_force_opt))", act_jvp, "outer")],
                            (x0, probe_d), dev,
                        )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_p, method="A5", cls="ad",
                                fn=lambda fn=a5_c: run_trajectory_dev(x0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                compile_s=c5 if rec5 else None,
                                extra_note=(f"A5={a5_lab}" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_p, method="A5",
                                note="torch.compile(jvp) failed for solver action (see compile_failures)",
                            )
                    del x0, v0
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c17.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Periodic WCSPH Implicit Pressure Operator & Midpoint GMRES (TensorSPH)",
        notes=(
            f"- `local_jvp`（固定晶格 `n={args.jvp_n}` 共 `{args.jvp_n**2}` 粒子，size=`n{args.jvp_n}_B=` 方向批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，避免在 32GB CPU 主机上超出可用内存）：沿用 `examples/adnum_c17.py` 参数 `h=1.3/n, rho0=1, c0=1, gamma=7` 与 `x_b=x+1e-4*v`；`A1-orig` 逐方向调用原仓 `PeriodicPressure.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（代数消去 `grad W` 中 `r/r` 零除项以安全支持 FP32）；`A3/A4/A5` 为 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为完整雅可比矩阵对照。\n"
            "- `local_jvp_scalar`：自然物理内能 `E_int(x)=Σ m_a e(rho_a)` 及其解析梯度 `A1g-opt=-m·F(x)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。\n"
            "- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=36/64/144/256` 粒子）：4 步隐式中心点法轨迹（`T=0.04, dt=0.01`）；设备端薄适配器 `pressure_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 scipy `gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=15`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收，按 `rtol_eff=rtol*min(||b||,1)` 精确匹配 scipy 容差）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。\n"
            "- 已知边界：单系统 `solver` 每次 GMRES 仅 72–512 自由度，CUDA 易受内核启动延迟主导；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
