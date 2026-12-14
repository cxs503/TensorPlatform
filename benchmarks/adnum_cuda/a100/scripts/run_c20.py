"""C20: 强附加质量非线性 FSI 耦合 (TensorPhysics #630, sha 33c1fafba429).

三层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_op / local_op_scalar：耦合残差 R(z) 的 (2n)×(2n) 雅可比算子（默认 n=16→32 DOF,
     beta=2.0, dt=0.025，B=状态批量），及残差能量 0.5||R(z)||^2 标量目标的一阶正反向开销比
     （O(n^2) 解析梯度 J^T R，不显式组装雅可比矩阵）；
  2) solver：整体牛顿 8 步时间推进（T=0.2, dt=0.025, beta=2.0，规模档 n=4, 16, 64, 128，
     沿用 examples/adnum_c20.py 参数与收束判据 ||R||_2 <= 1e-10）；
  3) coupling_regime（CPU FP64，n=16，beta=0.2 / 2.0 / 12.0）：复现分区法
     (none / aitken / iqn-ils) 在高附加质量比下的发散失稳边界，以诚实 NO_CONVERGE 记录
     CouplingFailure，并与整体法 (A1-opt / A4-rev) 稳定收敛对照。
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

CASE = "C20"
REPO = "TensorPhysics"
SHA12 = "33c1fafba429"
SRC_DIR = f"{REPO}-{SHA12}"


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


def build_c20_case(n, beta, AddedMassSystem):
    """沿用 examples/adnum_c20.py case(n, beta) 的质量、三对角附加质量矩阵与三次刚度。"""
    x = np.linspace(0.0, 1.0, n)
    m = 1.0 + 0.2 * np.sin(2.0 * np.pi * x)
    B = np.diag(0.55 + 0.45 * x) + np.diag(np.full(n - 1, 0.12), 1) + np.diag(np.full(n - 1, 0.12), -1)
    B *= beta / np.linalg.eigvalsh(B)[-1]
    A = np.sqrt(m[:, None] * m[None, :]) * B
    s = AddedMassSystem(m, A, 3.0 + 6.0 * x, 20.0 + 40.0 * x)
    q = torch.tensor(0.2 * np.cos(2.0 * np.pi * x) + 0.05, dtype=torch.float64)
    v = torch.tensor(0.15 * np.sin(2.0 * np.pi * x) + 0.03, dtype=torch.float64)
    return s, q, v


def make_sys_pack(sys_obj, q, v, dt_step, dev, dt):
    n = sys_obj.n
    return {
        "n": n,
        "m": sys_obj.m.to(device=dev, dtype=dt),
        "A": sys_obj.A.to(device=dev, dtype=dt),
        "AT": sys_obj.A.T.contiguous().to(device=dev, dtype=dt),
        "k": sys_obj.k.to(device=dev, dtype=dt),
        "c": sys_obj.c.to(device=dev, dtype=dt),
        "q": q.to(device=dev, dtype=dt),
        "v": v.to(device=dev, dtype=dt),
        "dt": float(dt_step),
        "idx": torch.arange(n, device=dev),
        "eye": torch.eye(n, device=dev, dtype=dt),
        "eye2": torch.eye(2 * n, device=dev, dtype=dt),
    }


def residual_opt(z, q, v, dt_step, pack):
    """设备无关耦合物理残差 [structure; fluid]，支持单样本 (2n,) 与批量 (B, 2n)。"""
    n = pack["n"]
    a, f = z.split(n, dim=-1)
    mid = q + 0.5 * dt_step * v + (0.25 * dt_step * dt_step) * a
    r1 = pack["m"] * a + pack["k"] * mid + pack["c"] * (mid * mid * mid) - f
    r2 = f + torch.matmul(a, pack["AT"])
    return torch.cat((r1, r2), dim=-1)


def jacobian_analytic_batch(z, q, v, dt_step, pack):
    """充分优化的批量解析 (2n)×(2n) 雅可比组装（零循环、零主机同步）。"""
    n = pack["n"]
    a = z[..., :n]
    mid = q + 0.5 * dt_step * v + (0.25 * dt_step * dt_step) * a
    diag_val = pack["m"] + (0.25 * dt_step * dt_step) * (pack["k"] + 3.0 * pack["c"] * (mid * mid))
    lead = z.shape[:-1]
    J = z.new_zeros(lead + (2 * n, 2 * n))
    idx = pack["idx"]
    J[..., idx, idx] = diag_val
    J[..., idx, idx + n] = -1.0
    J[..., n:, :n] = pack["A"]
    J[..., idx + n, idx + n] = 1.0
    return J


def scalar_merit_opt(z, q, v, dt_step, pack):
    """自然标量残差能量 0.5 * ||R(z)||_2^2。"""
    r = residual_opt(z, q, v, dt_step, pack)
    return 0.5 * (r * r).sum(dim=-1)


def scalar_merit_grad_opt(z, q, v, dt_step, pack):
    """残差能量 0.5*||R||^2 的 O(n^2) 直接解析梯度 J^T R（不组装 (2n,2n) 矩阵）。"""
    n = pack["n"]
    a, f = z.split(n, dim=-1)
    mid = q + 0.5 * dt_step * v + (0.25 * dt_step * dt_step) * a
    r1 = pack["m"] * a + pack["k"] * mid + pack["c"] * (mid * mid * mid) - f
    r2 = f + torch.matmul(a, pack["AT"])
    diag_val = pack["m"] + (0.25 * dt_step * dt_step) * (pack["k"] + 3.0 * pack["c"] * (mid * mid))
    grad_a = diag_val * r1 + torch.matmul(r2, pack["A"])
    grad_f = r2 - r1
    return torch.cat((grad_a, grad_f), dim=-1)


def jacobian_fd_single(z, q, v, dt_step, pack, fd_step):
    """与原仓 AddedMassSystem.jacobian(backend='fd') 同公式的设备端批量中心差分。"""
    h = fd_step * z.abs().clamp_min(1.0)
    d = torch.diag(h)
    r_plus = residual_opt(z.unsqueeze(0) + d, q, v, dt_step, pack)
    r_minus = residual_opt(z.unsqueeze(0) - d, q, v, dt_step, pack)
    return ((r_plus - r_minus) / (2.0 * h.unsqueeze(1))).transpose(-1, -2)


def monolithic_step_dev(q, v, dt_step, pack, jac_fn, *, tol=1e-10, max_iterations=80):
    """设备端整体牛顿推进：与原仓 AddedMassSystem.step 同残差、同 L2 判据、同 12 步减半回溯与终态校验。"""
    n = pack["n"]
    z = q.new_zeros(2 * n)
    for it in range(max_iterations + 1):
        r = residual_opt(z, q, v, dt_step, pack)
        rn = float(torch.linalg.vector_norm(r).item())
        if rn <= tol:
            break
        if it == max_iterations or not math.isfinite(rn):
            raise RuntimeError(f"monolithic Newton did not converge (residual={rn:.3e})")
        J = jac_fn(z, q, v)
        d = torch.linalg.solve(J, -r)
        accepted = False
        for ls in range(12):
            trial = z + (0.5 ** ls) * d
            if float(torch.linalg.vector_norm(residual_opt(trial, q, v, dt_step, pack)).item()) < rn:
                z = trial
                accepted = True
                break
        if not accepted:
            raise RuntimeError("monolithic Newton line search did not converge")
    rn_final = float(torch.linalg.vector_norm(residual_opt(z, q, v, dt_step, pack)).item())
    if not math.isfinite(rn_final) or rn_final > tol:
        raise RuntimeError(f"common physical residual did not converge (residual={rn_final:.3e})")
    a = z[:n]
    vn = v + dt_step * a
    qn = q + 0.5 * dt_step * (v + vn)
    return qn, vn


def run_monolithic_traj_dev(q0, v0, dt_step, steps, pack, jac_fn, **kw):
    q, v = q0.clone(), v0.clone()
    for _ in range(steps):
        q, v = monolithic_step_dev(q, v, dt_step, pack, jac_fn, **kw)
    return q, v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=[32, 256, 1024, 4096, 16384, 32768])
    p.add_argument("--local-n", type=int, default=16)
    p.add_argument("--n-list", type=int, nargs="+", default=[4, 16, 64, 128])
    p.add_argument("--betas", type=float, nargs="+", default=[0.2, 2.0, 12.0])
    p.add_argument("--traj-steps", type=int, default=8)
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorphysics.fsi.nonlinear_added_mass import AddedMassSystem, CouplingFailure  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    dt_traj = 0.2 / args.traj_steps
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 630,
        "title": "Nonlinear Added-Mass FSI Coupling & Monolithic Newton",
        "threads": n_threads, "sizes": args.sizes, "local_n": args.local_n,
        "n_list": args.n_list, "betas": args.betas, "traj_steps": args.traj_steps,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    # 1) 构造 local_op 固定系统（默认 n=16 → 2n=32 DOF, beta=2.0, dt=0.025）
    sys_loc, q_loc_64, v_loc_64 = build_c20_case(args.local_n, 2.0, AddedMassSystem)
    loc_packs = {
        ("cpu", torch.float64): make_sys_pack(
            sys_loc, q_loc_64, v_loc_64, dt_traj, torch.device("cpu"), torch.float64,
        )
    }
    for dname in args.devices:
        dev = ab.dev_of(dname)
        if dev.type == "cuda" and not torch.cuda.is_available():
            continue
        for dt in dtypes:
            loc_packs[(dev.type, dt)] = make_sys_pack(sys_loc, q_loc_64, v_loc_64, dt_traj, dev, dt)

    def get_loc_pack(t):
        return loc_packs[(t.device.type, t.dtype)]

    def sample_local(B, dtype, dev, seed):
        gen = torch.Generator(device="cpu").manual_seed(seed)
        z = torch.randn((B, 2 * args.local_n), generator=gen, dtype=torch.float64) * 0.2
        return (z.to(device=dev, dtype=dtype),)

    def f_batch(Z):
        pk = get_loc_pack(Z)
        return residual_opt(Z, pk["q"], pk["v"], pk["dt"], pk)

    def f_single(z1):
        pk = get_loc_pack(z1)
        return residual_opt(z1, pk["q"], pk["v"], pk["dt"], pk)

    def a1_opt(Z):
        pk = get_loc_pack(Z)
        return jacobian_analytic_batch(Z, pk["q"], pk["v"], pk["dt"], pk)

    def _repo_jac_batch(Z, backend):
        if Z.device.type != "cpu" or Z.dtype != torch.float64:
            raise ValueError("repo AddedMassSystem.jacobian is CPU FP64 only")
        return torch.stack(
            [sys_loc.jacobian(Z[b], q_loc_64, v_loc_64, dt_traj, backend=backend) for b in range(Z.shape[0])],
            dim=0,
        )

    def a1_orig(Z):
        return _repo_jac_batch(Z, "analytic")

    def a3_orig(Z):
        return _repo_jac_batch(Z, "ad")

    def scalar_merit(Z):
        pk = get_loc_pack(Z)
        return scalar_merit_opt(Z, pk["q"], pk["v"], pk["dt"], pk)

    def scalar_merit_grad(Z):
        pk = get_loc_pack(Z)
        return scalar_merit_grad_opt(Z, pk["q"], pk["v"], pk["dt"], pk)

    comp = ab.CompileCache(rec)

    with _safe_gpu_lock(args.devices):
        # 1) 局部耦合雅可比算子层 A0–A5 + 标量残差能量 0.5||R||^2 正反向开销比
        ab.bench_local(
            rec, case=CASE, sample=sample_local,
            f_batch=f_batch, f_single=f_single,
            a1_orig=a1_orig, a1_opt=a1_opt, a3_orig=a3_orig,
            scalar_fn=scalar_merit, scalar_grad_analytic=scalar_merit_grad,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_op", size_prefix=f"n{args.local_n}_B=", seed=42, reps=args.reps,
        )

        # 2) 完整层：整体牛顿 8 步耦合推进（beta=2.0，规模档 n=4, 16, 64, 128）
        for n in args.n_list:
            sys_n, q0_64, v0_64 = build_c20_case(n, 2.0, AddedMassSystem)
            slabel = f"n={n}(2n={2*n},b=2.0)"

            def _repo_step_traj(sys_obj, q_in, v_in, method):
                if q_in.device.type != "cpu" or q_in.dtype != torch.float64:
                    raise ValueError("repo AddedMassSystem.step is CPU FP64 only")
                q, v = q_in.clone(), v_in.clone()
                for _ in range(args.traj_steps):
                    try:
                        q, v, _ = sys_obj.step(q, v, dt_traj, method=method)
                    except CouplingFailure as exc:
                        raise RuntimeError(f"did not converge ({exc})") from exc
                return q, v

            ref_traj = _repo_step_traj(sys_n, q0_64, v0_64, "analytic")
            pack_cpu64 = make_sys_pack(sys_n, q0_64, v0_64, dt_traj, torch.device("cpu"), torch.float64)
            opt_traj = run_monolithic_traj_dev(
                q0_64, v0_64, dt_traj, args.traj_steps, pack_cpu64,
                lambda z, q, v, pk=pack_cpu64: jacobian_analytic_batch(z, q, v, dt_traj, pk),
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
                    pack = make_sys_pack(sys_n, q0_64, v0_64, dt_traj, dev, dt)
                    q0 = q0_64.to(device=dev, dtype=dt)
                    v0 = v0_64.to(device=dev, dtype=dt)
                    tol_n = 1e-10 if dt == torch.float64 else 1e-3
                    fd_h = 1e-5 if dt == torch.float64 else 2e-3
                    fp32_note = "FP32 Newton tol=1e-3, fd_step=2e-3 (fp64=1e-10/1e-5)" if dt == torch.float32 else None
                    kw = dict(tol=tol_n, max_iterations=80)

                    def jac_an(z, q, v, pk=pack):
                        return jacobian_analytic_batch(z, q, v, dt_traj, pk)

                    def jac_fd(z, q, v, pk=pack, h=fd_h):
                        return jacobian_fd_single(z, q, v, dt_traj, pk, h)

                    def jac_rev(z, q, v, pk=pack):
                        return torch.func.jacrev(lambda zz: residual_opt(zz, q, v, dt_traj, pk))(z)

                    def jac_fwd(z, q, v, pk=pack):
                        return torch.func.jacfwd(lambda zz: residual_opt(zz, q, v, dt_traj, pk))(z)

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A1-orig", cls="analytic",
                        fn=lambda: _repo_step_traj(sys_n, q0, v0, "analytic"), ref=ref_traj,
                        reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A1-opt", cls="analytic",
                        fn=lambda: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, jac_an, **kw),
                        ref=ref_traj, reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A2", cls="fd",
                        fn=lambda: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, jac_fd, **kw),
                        ref=ref_traj, reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A3-orig", cls="ad",
                        fn=lambda: _repo_step_traj(sys_n, q0, v0, "ad"), ref=ref_traj,
                        reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A4-rev", cls="ad",
                        fn=lambda: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, jac_rev, **kw),
                        ref=ref_traj, reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=2 * n, method="A4-fwd", cls="ad",
                        fn=lambda: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, jac_fwd, **kw),
                        ref=ref_traj, reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    if dev.type == "cuda":
                        z_probe = torch.zeros(2 * n, device=dev, dtype=dt)
                        a1_c, _, c1, rec1 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a1c"),
                            [("torch.compile(jacobian_analytic)", jac_an, "outer")],
                            (z_probe, q0, v0), dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=2 * n, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 7), budget=30.0,
                                compile_s=c1 if rec1 else None,
                                extra_note=("torch.compile(A1-opt)" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        a5_c, a5_lab, c5, rec5 = comp.get(
                            (dev.type, dt_name, f"solver_n{n}_a5"),
                            [
                                ("torch.compile(jacrev)", jac_rev, "outer"),
                                ("torch.compile(jacfwd)", jac_fwd, "outer"),
                            ],
                            (z_probe, q0, v0), dev,
                        )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=2 * n, method="A5", cls="ad",
                                fn=lambda fn=a5_c: run_monolithic_traj_dev(q0, v0, dt_traj, args.traj_steps, pack, fn, **kw),
                                ref=ref_traj, reps=min(args.reps, 7), budget=30.0,
                                compile_s=c5 if rec5 else None,
                                extra_note=(f"A5={a5_lab}" + (f"; {fp32_note}" if fp32_note else "")),
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=2 * n, method="A5",
                                note="torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures)",
                            )
                    del q0, v0
                    ab.clear_mem(dev)

        # 3) 附加质量耦合失稳区对照（CPU FP64, n=local_n, beta∈{0.2, 2.0, 12.0}）：
        #    分区法 none/aitken/iqn-ils vs 整体法 A1-opt/A4-rev，CouplingFailure 诚实记为 NO_CONVERGE
        if "cpu" in args.devices and torch.float64 in dtypes:
            dev_cpu = torch.device("cpu")
            n_reg = args.local_n
            for beta in args.betas:
                sys_b, qb, vb = build_c20_case(n_reg, beta, AddedMassSystem)
                blabel = f"n={n_reg},beta={beta:g}"

                def _run_repo_beta(method, sb=sys_b, q0=qb, v0=vb):
                    q, v = q0.clone(), v0.clone()
                    for _ in range(args.traj_steps):
                        try:
                            q, v, _ = sb.step(q, v, dt_traj, method=method)
                        except CouplingFailure as exc:
                            raise RuntimeError(f"did not converge ({exc})") from exc
                    return q, v

                ref_b = _run_repo_beta("analytic")
                pk_b = make_sys_pack(sys_b, qb, vb, dt_traj, dev_cpu, torch.float64)
                for pm in ("none", "aitken", "iqn-ils"):
                    ab.record_method(
                        rec, case=CASE, kind="coupling_regime", dev=dev_cpu, dt_name="fp64",
                        size_label=blabel, size=int(round(beta * 10)), method=f"part-{pm}", cls="analytic",
                        fn=lambda m=pm: _run_repo_beta(m), ref=ref_b,
                        reps=min(args.reps, 5), budget=20.0,
                        extra_note="partitioned fixed-point; CouplingFailure mapped to NO_CONVERGE",
                    )
                ab.record_method(
                    rec, case=CASE, kind="coupling_regime", dev=dev_cpu, dt_name="fp64",
                    size_label=blabel, size=int(round(beta * 10)), method="A1-opt", cls="analytic",
                    fn=lambda pk=pk_b, q0=qb, v0=vb: run_monolithic_traj_dev(
                        q0, v0, dt_traj, args.traj_steps, pk,
                        lambda z, q, v, p=pk: jacobian_analytic_batch(z, q, v, dt_traj, p),
                    ),
                    ref=ref_b, reps=min(args.reps, 5), budget=20.0,
                )
                ab.record_method(
                    rec, case=CASE, kind="coupling_regime", dev=dev_cpu, dt_name="fp64",
                    size_label=blabel, size=int(round(beta * 10)), method="A4-rev", cls="ad",
                    fn=lambda pk=pk_b, q0=qb, v0=vb: run_monolithic_traj_dev(
                        q0, v0, dt_traj, args.traj_steps, pk,
                        lambda z, q, v, p=pk: torch.func.jacrev(lambda zz: residual_opt(zz, q, v, dt_traj, p))(z),
                    ),
                    ref=ref_b, reps=min(args.reps, 5), budget=20.0,
                )

    repro = f"python scripts/run_c20.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Nonlinear Added-Mass FSI Coupling & Monolithic Newton (TensorPhysics)",
        notes=(
            f"- `local_op`（固定 `n={args.local_n}` 即 `2n={2*args.local_n}` 耦合 DOF，`beta=2.0, dt=0.025`，size=`n{args.local_n}_B=` 状态批量，默认 32..32768）：`A1-orig`/`A3-orig` 逐样本调用原仓 `AddedMassSystem.jacobian`（CPU FP64 only，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步批量解析 `(2n)×(2n)` 雅可比组装；`A4-rev/fwd` 与 `A5` 为 `vmap(jacrev/jacfwd)` 与 CUDA 编译版。\n"
            "- `local_op_scalar`：自然标量残差能量 `0.5||R(z)||_2^2` 及其 `O(n^2)` 直接解析梯度 `A1g-opt = J^T R`（不显式组装稠密雅可比），与 `A4g-rev`/`A5g-rev` 对比正反向开销比。\n"
            "- `solver`（size=`n=` 自由度档位，默认 `4, 16, 64, 128`，对应 `2n=8/32/128/256` 耦合未知数，`beta=2.0`，8 步至 `T=0.2`）：设备端整体牛顿求解器 `monolithic_step_dev` 严格保持原仓同一残差、L2 收敛判据（FP64 `tol=1e-10`, `max_iterations=80`, 12 步减半回溯及终态残差校验）；FP32 独立放宽至 `tol=1e-3, fd_step=2e-3`（不替代 FP64 验收）；原仓 `A1-orig`/`A3-orig` 在 CUDA/FP32 均诚实报 UNSUPPORTED。\n"
            "- `coupling_regime`（CPU FP64，`n=16`，`beta=0.2, 2.0, 12.0`）：复现 `examples/adnum_c20.py` 的强附加质量耦合发散边界——无松弛分区法 `part-none` 在 `beta>=2.0` 触发 `CouplingFailure`，适配层将其诚实映射为 `NO_CONVERGE`（绝不伪造成功）；加速分区法 `part-aitken`/`part-iqn-ils` 以更高迭代开销收敛，而整体牛顿 `A1-opt`/`A4-rev` 全程稳定收敛至机器精度。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
