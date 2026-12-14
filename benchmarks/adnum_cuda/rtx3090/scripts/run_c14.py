"""C14: Hertz 接触对隐式求解与切线刚度 (TensorDEM #1921, sha 44e2de5f5131).

三层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_op / local_op_scalar：Hertz 法向接触力 F(q) 与切线刚度 ∂F/∂q (B,3,3)，
     及自然标量接触势能 U(q) 的一阶正反向开销比（∇U = -F）；
  2) step：批量隐式中心点法单步 Newton（B 个接触对，含 3×3 批量线性求解与 12 步回溯）；
  3) solver：对心弹性碰撞完整轨迹（沿用 examples/adnum_c14.py，divisors=20/40/80）。
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402
import torch  # noqa: E402

CASE = "C14"
REPO = "TensorDEM"
SHA12 = "44e2de5f5131"
SRC_DIR = f"{REPO}-{SHA12}"

# 沿用 examples/adnum_c14.py 物理参数
RADIUS_SUM = 0.1
E_STAR = 1.0e6
R_EFF = 0.025
PARAM = (RADIUS_SUM, E_STAR, R_EFF)
MASS = 0.05
SPEED = 0.5
K_HERTZ = (4.0 / 3.0) * E_STAR * math.sqrt(R_EFF)
DMAX = (5.0 * MASS * SPEED ** 2 / (4.0 * K_HERTZ)) ** 0.4
TC = 0.8 * DMAX / SPEED * math.gamma(0.4) * math.gamma(0.5) / math.gamma(0.9)
C_POT = (8.0 / 15.0) * E_STAR * math.sqrt(R_EFF)
C_MAG = (4.0 / 3.0) * E_STAR * math.sqrt(R_EFF)
C_K = 2.0 * E_STAR * math.sqrt(R_EFF)


def _ancestor_pids():
    pids = set()
    pid = os.getpid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                s = f.read()
            ppid = int(s[s.rfind(")") + 2 :].split()[1])
            pid = ppid
        except Exception:
            break
    return pids


def _safe_gpu_lock(devices):
    if "cuda" not in devices:
        return contextlib.nullcontext()
    owner_file = "locks/gpu0/owner"
    try:
        owner_pid = int(open(owner_file).read().split()[0])
        if owner_pid in _ancestor_pids():
            return contextlib.nullcontext()
    except Exception:
        pass
    return ab.gpu_lock(devices)


def hertz_force_opt(q):
    """无主机校验/无同步的 Hertz 法向接触力（支持任意 leading batch 与 FP64/FP32/CPU/CUDA；
    keepdim=True 避免 PyTorch 2.11 jacfwd 下 0-D tensor * Python float 误升 fp64，
    非接触分支用 where 避开 sqrt(0) 导数 0*inf=NaN）。"""
    r = torch.linalg.vector_norm(q, dim=-1, keepdim=True)
    n = q / r
    active = r < RADIUS_SUM
    delta_safe = torch.where(active, RADIUS_SUM - r, torch.ones_like(r))
    mag = torch.where(active, C_MAG * delta_safe * torch.sqrt(delta_safe), torch.zeros_like(r))
    return mag * n


def hertz_potential_opt(q):
    """Hertz 接触势能 U(q) = (8/15) E* sqrt(R_eff) delta^(5/2)。"""
    r = torch.linalg.vector_norm(q, dim=-1)
    active = r < RADIUS_SUM
    delta_safe = torch.where(active, RADIUS_SUM - r, torch.ones_like(r))
    return torch.where(active, C_POT * (delta_safe * delta_safe) * torch.sqrt(delta_safe), torch.zeros_like(r))


def hertz_potential_grad_opt(q):
    """势能解析梯度 ∇_q U(q) = -F(q)。"""
    return -hertz_force_opt(q)


def hertz_tangent_opt(q):
    """充分优化的解析切线刚度 ∂F/∂q = -k (n⊗n) + (mag/r)(I - n⊗n)，去除了 _validate 主机同步。"""
    r = torch.linalg.vector_norm(q, dim=-1)
    inv_r = torch.reciprocal(r)
    n = q * inv_r.unsqueeze(-1)
    delta = (RADIUS_SUM - r).clamp_min(0.0)
    sdelta = torch.sqrt(delta)
    mag = C_MAG * delta * sdelta
    k = C_K * sdelta
    nn = n.unsqueeze(-1) * n.unsqueeze(-2)
    eye = torch.eye(3, dtype=q.dtype, device=q.device)
    return -k.unsqueeze(-1).unsqueeze(-1) * nn + (mag * inv_r).unsqueeze(-1).unsqueeze(-1) * (eye - nn)


def make_local_sample(B, dtype, dev, seed):
    """沿用 examples/adnum_c14.py seed=23 与 [0.097, 0.103] 半径跨度（50% 接触 / 50% 分离），
    避开 |r - R| < 1.5e-3 的 C1 接触边界层，以免中心差分 h=7.3e-6 在 delta^(3/2) 尖点处失阶。"""
    gen = torch.Generator(device="cpu").manual_seed(seed)
    direction = torch.randn((B, 3), generator=gen, dtype=torch.float64)
    direction = direction / torch.linalg.vector_norm(direction, dim=-1, keepdim=True)
    n_c = B // 2
    n_s = B - n_c
    r_c = torch.linspace(0.097, 0.0985, n_c, dtype=torch.float64)
    r_s = torch.linspace(0.1015, 0.103, n_s, dtype=torch.float64)
    radii = torch.cat((r_c, r_s), dim=0)
    q = (direction * radii.unsqueeze(-1)).to(device=dev, dtype=dtype)
    return (q,)


def make_step_batch(B, dtype, dev, seed=23):
    """批量隐式中心点步进初值：全部处于有效弹性压缩区间以触发真实非线性 Newton 迭代。"""
    gen = torch.Generator(device="cpu").manual_seed(seed)
    direction = torch.randn((B, 3), generator=gen, dtype=torch.float64)
    direction = direction / torch.linalg.vector_norm(direction, dim=-1, keepdim=True)
    radii = torch.linspace(0.0975, 0.0992, B, dtype=torch.float64)
    q0 = (direction * radii.unsqueeze(-1)).to(device=dev, dtype=dtype)
    v0 = (-SPEED * direction).to(device=dev, dtype=dtype)
    return q0, v0


def midpoint_step_dev(q, v, dt, jac_fn, *, tol=1e-12, max_iterations=20):
    """设备端隐式中心点 Newton 求解器：与原仓 hertz_midpoint_step 保持同一残差、max-norm 判据、
    迭代上限与 12 步减半回溯；仅替换切线刚度来源并去掉 _validate 校验。"""
    eye = torch.eye(3, dtype=q.dtype, device=q.device)
    c = (dt * dt) / (2.0 * MASS)
    x = q + dt * v
    for it in range(max_iterations + 1):
        mid = 0.5 * (q + x)
        f = hertz_force_opt(mid)
        r = x - q - dt * v - c * f
        rn = float(torch.linalg.vector_norm(r, dim=-1).max().item())
        if not math.isfinite(rn):
            raise RuntimeError(f"Hertz midpoint Newton did not converge (nonfinite residual={rn})")
        if rn <= tol:
            return x, (2.0 / dt) * (x - q) - v
        if it == max_iterations:
            break
        j = jac_fn(mid)
        dx = torch.linalg.solve(eye - (0.5 * c) * j, -r.unsqueeze(-1)).squeeze(-1)
        accepted = False
        for ls in range(12):
            cand = x + (0.5 ** ls) * dx
            rc = cand - q - dt * v - c * hertz_force_opt(0.5 * (q + cand))
            if float(torch.linalg.vector_norm(rc, dim=-1).max().item()) < rn:
                x = cand
                accepted = True
                break
        if not accepted:
            break
    raise RuntimeError(f"Hertz midpoint Newton did not converge (residual={rn:.3e})")


def run_impact_trajectory(divisor, dtype, dev, step_fn):
    """复现 examples/adnum_c14.py 对心弹性碰撞轨迹（steps = ceil(1.2 * divisor)）。"""
    dt = TC / divisor
    steps = math.ceil(1.2 * divisor)
    q = torch.tensor([[RADIUS_SUM, 0.0, 0.0]], dtype=dtype, device=dev)
    v = torch.tensor([[-SPEED, 0.0, 0.0]], dtype=dtype, device=dev)
    for _ in range(steps):
        q, v = step_fn(q, v, dt)
    return q, v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    p.add_argument("--step-sizes", type=int, nargs="+", default=[32, 256, 1024, 4096, 16384])
    p.add_argument("--divisors", type=int, nargs="+", default=[20, 40, 80])
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensordem.hertz_pair_implicit import hertz_midpoint_step, hertz_pair_response  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 1921,
        "title": "Hertz Contact Pair Implicit Midpoint & Tangent Stiffness",
        "threads": n_threads, "sizes": args.sizes,
        "step_sizes": args.step_sizes, "divisors": args.divisors,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    def a1_orig(q):
        return hertz_pair_response(q, *PARAM, backend="analytic")[2]

    def a3_orig(q):
        return hertz_pair_response(q, *PARAM, backend="ad")[2]

    def f_single(q1):
        return hertz_force_opt(q1)

    fd_jac = ab.make_fd_jac(hertz_force_opt)
    a4_rev_jac = ab.make_a4(f_single, mode="rev")
    a4_fwd_jac = ab.make_a4(f_single, mode="fwd")
    a4_nested_fwd = ab.make_a4(f_single, mode="fwd", compile_inner=True)
    a4_nested_rev = ab.make_a4(f_single, mode="rev", compile_inner=True)
    comp = ab.CompileCache(rec)

    def get_compiled_jac(dt_name, dt, dev):
        probe = make_step_batch(32, dt, dev)[0]
        a1_c, _, c1, rec1 = comp.get(
            (dev.type, dt_name, "step_a1c"),
            [("torch.compile(hertz_tangent_opt)", hertz_tangent_opt, "outer")],
            (probe,), dev,
        )
        cands = [
            ("compile(vmap(jacfwd))", a4_fwd_jac, "outer"),
            ("compile(vmap(jacrev))", a4_rev_jac, "outer"),
            ("vmap(compile(jacfwd(single)))", a4_nested_fwd, "none"),
            ("vmap(compile(jacrev(single)))", a4_nested_rev, "none"),
        ]
        a5_c, a5_lab, c5, rec5 = comp.get((dev.type, dt_name, "step_a5"), cands, (probe,), dev)
        return (a1_c, c1, rec1), (a5_c, a5_lab, c5, rec5)

    with _safe_gpu_lock(args.devices):
        # 1) 局部 Hertz 切线刚度算子 A0–A5 + 标量接触势能一阶正反向
        ab.bench_local(
            rec, case=CASE, sample=make_local_sample,
            f_batch=hertz_force_opt, f_single=f_single,
            a1_orig=a1_orig, a1_opt=hertz_tangent_opt, a3_orig=a3_orig,
            scalar_fn=hertz_potential_opt, scalar_grad_analytic=hertz_potential_grad_opt,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_op", size_prefix="B=", seed=23, reps=args.reps,
        )

        # 2) 批量隐式中心点法单步 Newton（B 个接触对，dt = TC/40）
        dt_step = TC / 40.0
        for B in args.step_sizes:
            slabel = f"B={B}"
            q0_64, v0_64 = make_step_batch(B, torch.float64, torch.device("cpu"))
            ref_res = hertz_midpoint_step(
                q0_64, v0_64, dt_step, MASS, *PARAM,
                backend="analytic", tolerance=1e-12, max_iterations=20,
            )
            ref_pair = (ref_res.separation.detach().cpu(), ref_res.velocity.detach().cpu())
            opt_check = midpoint_step_dev(q0_64, v0_64, dt_step, hertz_tangent_opt, tol=1e-12, max_iterations=20)
            rec.meta.setdefault("ref_check", {})[f"{CASE}:step:{slabel}"] = {
                "a1_opt_vs_a1_orig": ab.rel_err(opt_check, ref_pair),
            }

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    tol_s = 1e-12 if dt == torch.float64 else 1e-6
                    fp32_note = "FP32 Newton tol=1e-6 (fp64=1e-12)" if dt == torch.float32 else None
                    q0, v0 = make_step_batch(B, dt, dev)

                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A1-orig", cls="analytic",
                        fn=lambda: (lambda r: (r.separation, r.velocity))(
                            hertz_midpoint_step(q0, v0, dt_step, MASS, *PARAM,
                                                backend="analytic", tolerance=tol_s, max_iterations=20)
                        ),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A1-opt", cls="analytic",
                        fn=lambda: midpoint_step_dev(q0, v0, dt_step, hertz_tangent_opt, tol=tol_s),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A2", cls="fd",
                        fn=lambda: midpoint_step_dev(q0, v0, dt_step, fd_jac, tol=tol_s),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A3-orig", cls="ad",
                        fn=lambda: (lambda r: (r.separation, r.velocity))(
                            hertz_midpoint_step(q0, v0, dt_step, MASS, *PARAM,
                                                backend="ad", tolerance=tol_s, max_iterations=20)
                        ),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A4-rev", cls="ad",
                        fn=lambda: midpoint_step_dev(q0, v0, dt_step, a4_rev_jac, tol=tol_s),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A4-fwd", cls="ad",
                        fn=lambda: midpoint_step_dev(q0, v0, dt_step, a4_fwd_jac, tol=tol_s),
                        ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    if dev.type == "cuda":
                        (a1_c, c1, rec1), (a5_c, a5_lab, c5, rec5) = get_compiled_jac(dt_name, dt, dev)
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c: midpoint_step_dev(q0, v0, dt_step, fn, tol=tol_s),
                                ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                                compile_s=c1 if rec1 else None,
                                extra_note=("torch.compile(A1-opt)" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A5", cls="ad",
                                fn=lambda fn=a5_c: midpoint_step_dev(q0, v0, dt_step, fn, tol=tol_s),
                                ref=ref_pair, reps=min(args.reps, 7), budget=45.0, max_single=45.0,
                                compile_s=c5 if rec5 else None,
                                extra_note=(f"A5={a5_lab}" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="step", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A5",
                                note="torch.compile failed for all A5 step candidates",
                            )
                    del q0, v0
                    ab.clear_mem(dev)

        # 3) 对心弹性碰撞完整轨迹（沿用 examples/adnum_c14.py：divisors=20/40/80）
        for div in args.divisors:
            steps = math.ceil(1.2 * div)
            slabel = f"div={div}(steps={steps})"

            def _repo_step(backend, tol_v):
                def _s(q, v, dt):
                    r = hertz_midpoint_step(q, v, dt, MASS, *PARAM, backend=backend, tolerance=tol_v, max_iterations=20)
                    return r.separation, r.velocity
                return _s

            ref_traj = run_impact_trajectory(div, torch.float64, torch.device("cpu"), _repo_step("analytic", 1e-12))
            opt_traj = run_impact_trajectory(
                div, torch.float64, torch.device("cpu"),
                lambda q, v, dt: midpoint_step_dev(q, v, dt, hertz_tangent_opt, tol=1e-12),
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
                    tol_s = 1e-12 if dt == torch.float64 else 1e-6
                    fp32_note = "FP32 Newton tol=1e-6 (fp64=1e-12)" if dt == torch.float32 else None

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=steps, method="A1-orig", cls="analytic",
                        fn=lambda: run_impact_trajectory(div, dt, dev, _repo_step("analytic", tol_s)),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=steps, method="A1-opt", cls="analytic",
                        fn=lambda: run_impact_trajectory(
                            div, dt, dev, lambda q, v, dt_: midpoint_step_dev(q, v, dt_, hertz_tangent_opt, tol=tol_s)
                        ),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=steps, method="A3-orig", cls="ad",
                        fn=lambda: run_impact_trajectory(div, dt, dev, _repo_step("ad", tol_s)),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=steps, method="A4-rev", cls="ad",
                        fn=lambda: run_impact_trajectory(
                            div, dt, dev, lambda q, v, dt_: midpoint_step_dev(q, v, dt_, a4_rev_jac, tol=tol_s)
                        ),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=steps, method="A4-fwd", cls="ad",
                        fn=lambda: run_impact_trajectory(
                            div, dt, dev, lambda q, v, dt_: midpoint_step_dev(q, v, dt_, a4_fwd_jac, tol=tol_s)
                        ),
                        ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                        extra_note=fp32_note,
                    )
                    if dev.type == "cuda":
                        (a1_c, _, _), (a5_c, a5_lab, _, _) = get_compiled_jac(dt_name, dt, dev)
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=steps, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c: run_impact_trajectory(
                                    div, dt, dev, lambda q, v, dt_: midpoint_step_dev(q, v, dt_, fn, tol=tol_s)
                                ),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                extra_note=("torch.compile(A1-opt)" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=steps, method="A5", cls="ad",
                                fn=lambda fn=a5_c: run_impact_trajectory(
                                    div, dt, dev, lambda q, v, dt_: midpoint_step_dev(q, v, dt_, fn, tol=tol_s)
                                ),
                                ref=ref_traj, reps=min(args.reps, 5), budget=45.0, max_single=45.0,
                                extra_note=(f"A5={a5_lab}" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c14.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Hertz Contact Pair Implicit Midpoint & Tangent Stiffness (TensorDEM)",
        notes=(
            "- `local_op`（size=`B=` 接触对批量，默认 32..524288）：沿用 `examples/adnum_c14.py` 参数 `(R=0.1, E*=1e6, R_eff=0.025)` 与 seed=23，50% 有效接触 (`r∈[0.097,0.0985]`) / 50% 分离 (`r∈[0.1015,0.103]`)；避开 `|r-R|<1.5e-3` 的 $C^1$ 接触起裂尖点（$\\delta^{3/2}$ 三阶导发散，中心差分 `h=7.3e-6` 会失阶）。\n"
            "- `A0`：无校验/无主机同步的批量 Hertz 法向力 `F(q)`；`A1-orig`：原仓 `hertz_pair_response(..., backend='analytic')`（含 `_validate` 主机同步与 FP64-only 校验，FP32 诚实报 UNSUPPORTED）；`A1-opt`：去校验/去同步的闭式切线刚度 `-k(n⊗n)+(mag/r)(I-n⊗n)`；`A3-orig`：原仓 `backend='ad'`（`vmap(jacrev)` 含 `_validate`）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。\n"
            "- `local_op_scalar`：自然标量接触势能 `U(q)=(8/15)E*√R_eff δ^(5/2)` 及其解析梯度 `∇U=-F`（`A1g-opt`），与 `autograd.grad`（`A4g-rev`/`A5g-rev`）对标正反向开销比。\n"
            "- `step`（size=`B=` 批量接触对，默认 32..16384，`dt=TC/40`）与 `solver`（对心弹性碰撞完整轨迹，`div=20/40/80`，`steps=ceil(1.2*div)`，单接触对 `(1,3)`）：设备端薄适配器 `midpoint_step_dev` 绕过 `_validate` 并支持 FP32/CUDA，保持与原仓 `hertz_midpoint_step` 完全一致的残差定义、max-norm 收敛判据（FP64 `tol=1e-12`，FP32 单独放宽至 `tol=1e-6` 以匹配 `dt·v≈3.6e-5` 步长量级并高于 FP32 舍入底噪）、`max_iterations=20` 与 12 步回溯；参考解均为原仓 `backend='analytic'` 在 CPU FP64 的解。\n"
            "- 已知边界：单接触对轨迹 `solver` 在 CUDA 上受核启动开销主导，易出现 GPU 慢于 CPU 的性能反转；原仓 `A1-orig`/`A3-orig` 在 FP32 上因 FP64-only 校验返回 UNSUPPORTED。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
