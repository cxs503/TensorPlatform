#!/usr/bin/env python3
"""C11 — 1D ADER-DG Burgers 局部 Cauchy-Kowalewski 高阶时间 Jet 与单步高阶求解器（TensorDG @ 09d1cd250498）。

两层实测：
  1. local_jet / local_jet_scalar: 三阶 CK 时间导数 jet (u, u_t, u_tt, u_ttt) 的 A0–A5 批量评测与代理标量正反向
  2. solver: 完整 ADER-DG 周期 Burgers 光滑解时间推进（p∈{2,3}, N∈{12,24,48,192}，与 benchmarks/adnum_c11.py 同物理设置）
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C11"
REPO = "TensorDG"
SHA12 = "09d1cd250498"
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


def ck_field(x):
    w, p, q, r = x.unbind(-1)
    return torch.stack((-w * p, -p * p - w * q, -3.0 * p * q - w * r, torch.zeros_like(w)), dim=-1)


def ck_first(x):
    return -x[..., 0] * x[..., 1]


def time_jet_analytic_opt(z):
    u, a, b, c = z.unbind(-1)
    u2 = u * u
    return torch.stack((u, -u * a, 2.0 * u * a * a + u2 * b, -6.0 * u * (a * a * a) - 9.0 * u2 * a * b - u2 * u * c), dim=-1)


def time_jet_ad_opt(z):
    def second(x):
        return torch.func.jvp(ck_first, (x,), (ck_field(x),))[1]

    f0 = ck_field(z)
    j1 = f0[..., 0]
    j2 = second(z)
    j3 = torch.func.jvp(second, (z,), (f0,))[1]
    return torch.stack((z[..., 0], j1, j2, j3), dim=-1)


def time_jet_fd(z):
    """两级嵌套中心差分沿 CK 向量场方向求二/三阶时间导数（first 为二次式，内层无截断误差故用较大步长避抵消）。"""
    h_in = 1e-2 if z.dtype == torch.float64 else 1e-1
    h_out = 1e-5 if z.dtype == torch.float64 else 1e-2
    f0 = ck_field(z)
    scale = torch.linalg.vector_norm(f0, dim=-1, keepdim=True).clamp_min(1.0)
    eps = h_out / scale

    def d1_fd(x):
        fx = ck_field(x)
        sc = torch.linalg.vector_norm(fx, dim=-1, keepdim=True).clamp_min(1.0)
        e = h_in / sc
        return (ck_first(x + e * fx) - ck_first(x - e * fx)) / (2.0 * e.squeeze(-1))

    j1 = f0[..., 0]
    j2 = d1_fd(z)
    j3 = (d1_fd(z + eps * f0) - d1_fd(z - eps * f0)) / (2.0 * eps.squeeze(-1))
    return torch.stack((z[..., 0], j1, j2, j3), dim=-1)


def parse_tier(spec):
    p_s, n_s = spec.split(":")
    return int(p_s), int(n_s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--ader-tiers", nargs="+", default=["2:12", "2:24", "2:48", "3:12", "3:24", "3:48", "3:192"])
    ap.add_argument("--final-time", type=float, default=0.05)
    ap.add_argument("--cfl", type=float, default=0.18)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    import matched_paths
    args = matched_paths.arguments(ap)

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensordg.ader_burgers import AderBurgers, time_jet
    from tensordg.burgers_1d import burgers_error

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    tiers = [parse_tier(t) for t in args.ader_tiers]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#983",
        "title": "1D ADER-DG Burgers Cauchy-Kowalewski Time-Jet & High-Order Solver",
        "threads": n_threads, "sizes": args.sizes, "ader_tiers": args.ader_tiers,
        "final_time": args.final_time, "cfl": args.cfl,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")

    def scalar_surrogate(z):
        return 0.5 * time_jet_analytic_opt(z).pow(2).sum(dim=-1)

    with _gpu_ctx(args.devices):
        # 1) 局部三阶 CK 时间导数 jet A0–A5 + 代理标量正反向
        for B in args.sizes:
            slabel = f"B={B}"
            g = torch.Generator(device="cpu").manual_seed(42)
            z64 = torch.randn(B, 4, dtype=torch.float64, generator=g)
            with torch.no_grad():
                ref_primal = ck_field(z64)
                ref_jet = time_jet_analytic_opt(z64)
                ref_sval = scalar_surrogate(z64).sum()
            z_req = z64.detach().clone().requires_grad_(True)
            ref_sgrad = torch.autograd.grad(scalar_surrogate(z_req).sum(), z_req)[0].detach().cpu()

            chk = {"a1_opt_vs_a1_orig": ab.safe_rel_err(time_jet(z64, backend="analytic"), ref_jet)}
            if B <= 256:
                chk["a1_opt_vs_fd"] = ab.rel_err(time_jet_fd(z64), ref_jet)
            rec.meta.setdefault("ref_check", {})[f"{CASE}:local_jet:{slabel}"] = chk
            ab.log(f"ref-check {CASE} local_jet {slabel}: " + ", ".join(f"{k}={v:.2e}" if isinstance(v, float) else f"{k}={v}" for k, v in chk.items()))

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    try:
                        z_d = z64.to(device=dev, dtype=dt)
                    except Exception as exc:
                        rec.add(case=CASE, kind="local_jet", device=dname, dtype=dt_name,
                                size_label=slabel, size=B, method="INPUT", cls="primal",
                                status="OOM" if ab.is_oom(exc) else "ERROR", t=None,
                                rel_err=None, note=str(exc)[:180])
                        ab.clear_mem(dev)
                        continue

                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A0", cls="primal",
                        fn=lambda: ck_field(z_d), ref=ref_primal,
                        reps=args.reps, budget=40.0, extra_note="CK spatial vector field (no nested AD)",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A1-orig", cls="analytic",
                        fn=lambda: time_jet(z_d, backend="analytic"), ref=ref_jet,
                        reps=args.reps, budget=40.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A1-opt", cls="analytic",
                        fn=lambda: time_jet_analytic_opt(z_d), ref=ref_jet,
                        reps=args.reps, budget=40.0,
                    )
                    if dev.type == "cuda":
                        c_a1, _, c_s, first = comp.get(
                            (dt_name, "jet_a1_opt"), [("torch.compile", time_jet_analytic_opt, "outer")], (z_d,), cdev
                        )
                        if c_a1 is not None:
                            ab.record_method(
                                rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A1-opt-c", cls="analytic",
                                fn=lambda c_a1=c_a1: c_a1(z_d), ref=ref_jet,
                                reps=args.reps, budget=40.0, compile_s=c_s if first else None,
                                extra_note="torch.compile(A1-opt, dynamic=True) fair analytic baseline",
                            )
                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A2", cls="fd",
                        fn=lambda: time_jet_fd(z_d), ref=ref_jet,
                        reps=args.reps, budget=40.0,
                    )

                    # A3: 逐样本嵌套 jvp 循环（大批量 k=32 外推）
                    if B <= 256:
                        ab.record_method(
                            rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=B, method="A3", cls="ad",
                            fn=lambda: torch.stack([time_jet_ad_opt(z_d[i]) for i in range(B)], dim=0),
                            ref=ref_jet, reps=args.reps, budget=40.0,
                        )
                    else:
                        k = 32
                        sub_z = z_d[:k]
                        sub_ref = ref_jet[:k]
                        ab.clear_mem(dev)
                        try:
                            st_k, out_k = ab.measure(
                                lambda: torch.stack([time_jet_ad_opt(sub_z[i]) for i in range(k)], dim=0),
                                dev, reps=5, budget=20.0, max_single=20.0, return_out=True,
                            )
                            err_k = ab.rel_err(out_k, sub_ref)
                            st_ext = ab.scale_stats(st_k, B / float(k))
                            rec.add(
                                case=CASE, kind="local_jet", device=dname, dtype=dt_name,
                                size_label=slabel, size=B, method="A3", cls="ad",
                                status="EXTRAPOLATED", t=st_ext, compile_s=None, peak_mem_bytes=None,
                                rel_err=None if math.isnan(err_k) else err_k,
                                note=f"extrapolated linearly from k={k} (k_med={st_k['median']*1e3:.2f}ms)",
                            )
                            ab.log(f"{CASE} local_jet {dname}/{dt_name} {slabel} A3: EXTRAPOLATED "
                                   f"med~={st_ext['median']*1e3:.1f}ms err_k={err_k:.2e}")
                        except Exception as exc:
                            rec.add(case=CASE, kind="local_jet", device=dname, dtype=dt_name,
                                    size_label=slabel, size=B, method="A3", cls="ad",
                                    status="OOM" if ab.is_oom(exc) else "ERROR", t=None,
                                    rel_err=None, note=f"subset k={k} failed: {type(exc).__name__}: {str(exc)[:140]}")

                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A4-orig", cls="ad",
                        fn=lambda: time_jet(z_d, backend="ad"), ref=ref_jet,
                        reps=args.reps, budget=40.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A4", cls="ad",
                        fn=lambda: time_jet_ad_opt(z_d), ref=ref_jet,
                        reps=args.reps, budget=40.0,
                        extra_note="batched nested jvp(jvp)",
                    )
                    if dev.type == "cuda":
                        c_a5, lab, c_s, first = comp.get(
                            (dt_name, "jet_a5"),
                            [("compile(batched_nested_jvp)", time_jet_ad_opt, "outer"),
                             ("vmap(compile(nested_jvp_single))",
                              torch.func.vmap(torch.compile(time_jet_ad_opt, dynamic=True, fullgraph=False)), "none")],
                            (z_d,), cdev,
                        )
                        if c_a5 is not None:
                            ab.record_method(
                                rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A5", cls="ad",
                                fn=lambda c_a5=c_a5: c_a5(z_d), ref=ref_jet,
                                reps=args.reps, budget=40.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="local_jet", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A5",
                                note="torch.compile failed for all local_jet A5 candidates (see compile_failures)",
                            )

                    # 代理标量一阶正反向（正反向开销比）
                    s_note = "surrogate J=0.5*||time_jet(z)||^2"
                    ab.record_method(
                        rec, case=CASE, kind="local_jet_scalar", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A0g", cls="primal",
                        fn=lambda: scalar_surrogate(z_d).sum(), ref=ref_sval,
                        reps=args.reps, budget=40.0, extra_note=s_note,
                    )

                    def rev_scalar():
                        xr = z_d.detach().requires_grad_(True)
                        return torch.autograd.grad(scalar_surrogate(xr).sum(), xr)[0]

                    ab.record_method(
                        rec, case=CASE, kind="local_jet_scalar", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=B, method="A4g-rev", cls="ad",
                        fn=rev_scalar, ref=ref_sgrad, reps=args.reps, budget=40.0, extra_note=s_note,
                    )
                    if dev.type == "cuda":
                        c_sc, _, c_s, first = comp.get(
                            (dt_name, "jet_a5g_rev"), [("torch.compile", scalar_surrogate, "outer")], (z_d,), cdev
                        )
                        if c_sc is not None:
                            def rev_scalar_c(c_sc=c_sc):
                                xr = z_d.detach().requires_grad_(True)
                                return torch.autograd.grad(c_sc(xr).sum(), xr)[0]

                            ab.record_method(
                                rec, case=CASE, kind="local_jet_scalar", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=B, method="A5g-rev", cls="ad",
                                fn=rev_scalar_c, ref=ref_sgrad, reps=args.reps, budget=40.0,
                                compile_s=c_s if first else None, extra_note=s_note,
                            )
                    del z_d
                    ab.clear_mem(dev)

        # 2) 完整 ADER-DG 求解器推进（p, N 与 benchmarks/adnum_c11.py 同物理设置）
        phys_checks = {}
        final_t = args.final_time
        cfl = args.cfl

        def ader_step_with(u, dt_t, powers, jet_basis, weights, dphi, left, right, scale, tw, jet_fn):
            jets = jet_fn(torch.einsum("cm,qmj->cqj", u, jet_basis))
            pred = torch.einsum("cqj,tj->tcq", jets, powers)
            uq = pred[..., :-2]
            l_tr, r_tr = pred[..., -2], pred[..., -1]
            other = r_tr.roll(1, dims=1)
            flux_l = 0.25 * (other.square() + l_tr.square()) - 0.5 * torch.maximum(other.abs(), l_tr.abs()) * (l_tr - other)
            flux_r = flux_l.roll(-1, dims=1)
            vol = torch.einsum("tcq,q,qm->tcm", 0.5 * uq.square(), weights, dphi)
            rhs = scale * (vol - flux_r[..., None] * right + flux_l[..., None] * left)
            return u + dt_t * torch.einsum("t,tcm->cm", tw, rhs)

        for p, n in tiers:
            op = AderBurgers(n, p)
            with torch.no_grad():
                ref_u, nsteps = op.solve(final=final_t, cfl=cfl, backend="analytic")
            u0_cpu = op.initial()
            dt_step = final_t / nsteps
            b_err = burgers_error(op.centers, ref_u, final_t)["relative_l2"]
            mass_drift = float(abs(ref_u[:, 0].mean().item() - u0_cpu[:, 0].mean().item()))
            ndof = n * (p + 1)
            slabel = f"P{p}_N={n}(dof={ndof},steps={nsteps})"
            phys_checks[f"P{p}_N{n}"] = {"relative_l2": b_err, "mass_drift": mass_drift, "steps": nsteps}
            ab.log(f"{CASE} physics-check {slabel}: rel_l2={b_err:.3e}, mass_drift={mass_drift:.2e}")

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    u0 = u0_cpu.to(device=dev, dtype=dt)
                    dt_t = torch.tensor(dt_step, dtype=dt, device=dev)
                    t_pts = dt_t * op.times.to(device=dev, dtype=dt)
                    powers = torch.stack((torch.ones_like(t_pts), t_pts, 0.5 * t_pts * t_pts, (t_pts ** 3) / 6.0), dim=-1)
                    jb = op.jet_basis.to(device=dev, dtype=dt)
                    w_d = op.weights.to(device=dev, dtype=dt)
                    dp_d = op.dphi.to(device=dev, dtype=dt)
                    l_d = op.left.to(device=dev, dtype=dt)
                    r_d = op.right.to(device=dev, dtype=dt)
                    sc_d = op.scale.to(device=dev, dtype=dt)
                    tw_d = op.tw.to(device=dev, dtype=dt)

                    if args.paired_out:
                        def analytic(u):
                            return ader_step_with(u, dt_t, powers, jb, w_d, dp_d, l_d, r_d,
                                                  sc_d, tw_d, time_jet_analytic_opt)

                        def ad(u):
                            return ader_step_with(u, dt_t, powers, jb, w_d, dp_d, l_d, r_d,
                                                  sc_d, tw_d, time_jet_ad_opt)

                        def integrate(kernel):
                            state = u0
                            for _ in range(nsteps):
                                state = kernel(state)
                            return state

                        matched_paths.compare(args, CASE, SRC_DIR, SHA12, slabel, analytic, ad,
                                              integrate, ref_u, phys_checks[f"P{p}_N{n}"])
                        continue

                    # 原仓 AderBurgers.step 的报错消息 'invalid modal state or time step' 不含 cpu/fp64 关键词，须显式记 UNSUPPORTED
                    if dev.type == "cpu" and dt == torch.float64:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                            fn=lambda op=op: op.solve(final=final_t, cfl=cfl, backend="analytic")[0],
                            ref=ref_u, reps=min(args.reps, 7), budget=40.0,
                        )
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                            fn=lambda op=op: op.solve(final=final_t, cfl=cfl, backend="ad")[0],
                            ref=ref_u, reps=min(args.reps, 7), budget=40.0,
                        )
                    else:
                        for m_o, cls_o in (("A1-orig", "analytic"), ("A4-orig", "ad")):
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method=m_o, cls=cls_o,
                                note="repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')",
                            )

                    def run_dev(jet_fn):
                        u = u0
                        for _ in range(nsteps):
                            u = ader_step_with(u, dt_t, powers, jb, w_d, dp_d, l_d, r_d, sc_d, tw_d, jet_fn)
                        return u

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: run_dev(time_jet_analytic_opt), ref=ref_u,
                        reps=min(args.reps, 7), budget=40.0,
                        extra_note="device ADER rollout + precomputed time powers",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=lambda: run_dev(time_jet_fd), ref=ref_u,
                        reps=min(args.reps, 7), budget=40.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: run_dev(time_jet_ad_opt), ref=ref_u,
                        reps=min(args.reps, 7), budget=40.0,
                        extra_note="device ADER rollout + batched nested jvp",
                    )
                    if dev.type == "cuda":
                        def step_ad_dyn(u_, dt_, pow_, jb_, w_, dp_, l_, r_, sc_, tw_):
                            return ader_step_with(u_, dt_, pow_, jb_, w_, dp_, l_, r_, sc_, tw_, time_jet_ad_opt)

                        c_st, lab, c_s, first = comp.get(
                            (dt_name, f"p{p}", "ader_step_ad"),
                            [("compile(ader_step_ad)", step_ad_dyn, "outer")],
                            (u0, dt_t, powers, jb, w_d, dp_d, l_d, r_d, sc_d, tw_d), cdev,
                        )
                        if c_st is not None:
                            def run_a5(c_st=c_st):
                                u = u0
                                for _ in range(nsteps):
                                    u = c_st(u, dt_t, powers, jb, w_d, dp_d, l_d, r_d, sc_d, tw_d)
                                return u

                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=run_a5, ref=ref_u, reps=min(args.reps, 7), budget=40.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for ADER solver A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    if args.paired_out:
        return matched_paths.finish(args)

    repro = f"python scripts/run_c11.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="1D ADER-DG Burgers Cauchy-Kowalewski Time-Jet & High-Order Solver",
        notes=(
            "- `local_jet`：`size=B` 为独立空间 jet 点数 `(u, u_x, u_xx, u_xxx)`（标准正态采样，与 `benchmarks/adnum_c11.py` 一致）；"
            "原仓 `time_jet` 按设计强制 FP64，FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；"
            "`A1-opt` 为无主机同步的闭式三阶 CK 公式；`A4` 为批量嵌套 `jvp(jvp)`；`A2` 为沿 CK 向量场的两级中心差分（`first` 为二次式，内层无截断误差）；"
            "`local_jet_scalar` 使用代理目标 `J=0.5*||time_jet(z)||^2` 评正反向开销比；\n"
            "- `solver`：`size=N*(p+1)` 为模态自由度数，档位覆盖 `benchmarks/adnum_c11.py` 全部 `p∈{2,3}×N∈{12,24,48}` 及 `P3_N=192`，"
            "统一固定 `final_time=0.05, cfl=0.18`（各方法步数完全一致）；\n"
            "- 薄设备端适配器说明（`A1-opt`/`A2`/`A4`/`A5`）：原仓 `AderBurgers.step` 写死 `u.device.type=='cpu'` 且报错不含设备关键词，"
            "因此 CUDA 与 FP32 下 `A1-orig`/`A4-orig` 显式记 `UNSUPPORTED`；设备端适配器将预计算的 `jet_basis/weights/dphi/left/right/scale/tw` 搬移至目标设备，"
            "预计算定步长 `powers`，去除每步 `isfinite` 主机同步，执行与原仓完全一致的 einsum/Rusanov 更新；\n"
            "- FP32 组单列，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
