"""C05 — TensorFEM 浅壳后屈曲能量二阶 AD 与平衡路径追踪（PR #1546）CUDA 基准适配器。

层级：
1. local_op (+ local_op_scalar)：固定浅壳条带（ne=8, nf=16 自由度）的批量状态刚度矩阵 K = ∂²E/∂q² (B,16,16)，
   完整覆盖 A0 / A1-orig / A1-opt / A1-opt-c / A2 / A3-orig / A3 / A4-rev / A4-fwd / A4-hess-* / A5。
2. assembly：单态响应刚度 K(q) 随网格单元数 ne（自由度 nf=2*ne）的规模扫档（复现 examples/adnum_c05.py）。
3. solver：8 步压缩后屈曲路径追踪（含 factor=1.2 分支切换、16 步减半线搜索与最小特征值稳定性检验）。
"""
import argparse
import contextlib
import math
import os
import sys

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402

CASE = "C05"
REPO = "TensorFEM"
SHA12 = "6af55760b531"
SRC_DIR = f"{REPO}-{SHA12}"

LENGTH = 1.0
MEMBRANE = 100.0
BENDING = 1.0 / 1200.0
CURVATURE = 0.1
LOCAL_NE = 8
FACTORS = (0.0, 0.5, 0.9, 1.2, 1.4, 1.6, 1.8, 2.0)
MAX_ITERS = 30
LINE_SEARCH = 16
TOL_FP64 = 1.0e-10
TOL_FP32 = 1.0e-4
MAX_JAC_BYTES_CPU = 1_500_000_000
MAX_JAC_BYTES_GPU = 4_000_000_000


def _gpu_lock(devices, lock_path="locks/gpu0"):
    if "cuda" not in devices:
        return contextlib.nullcontext()
    try:
        owner = int(open(os.path.join(lock_path, "owner")).read().split()[0])
        pid = os.getpid()
        while pid > 1:
            if pid == owner:
                return contextlib.nullcontext()
            raw = open(f"/proc/{pid}/stat").read()
            pid = int(raw[raw.rfind(")") + 2:].split()[1])
    except Exception:
        pass
    return ab.gpu_lock(devices)


def _make_strip_ops(model):
    a_over_l = float(model.A / model.length)
    kg_cache = {}

    def get_kg(q):
        key = (q.device, q.dtype)
        pair = kg_cache.get(key)
        if pair is None:
            pair = (model.K.to(device=q.device, dtype=q.dtype), model.G.to(device=q.device, dtype=q.dtype))
            kg_cache[key] = pair
        return pair

    def energy_batch(q, shortening):
        K, G = get_kg(q)
        g = q @ G
        e = 0.5 * (q * g).sum(-1) - shortening
        return 0.5 * ((q @ K) * q).sum(-1) + 0.5 * a_over_l * e.square()

    def energy_single(q, shortening):
        K, G = get_kg(q)
        g = G @ q
        e = 0.5 * (q * g).sum() - shortening
        return 0.5 * (q * (K @ q)).sum() + 0.5 * a_over_l * e * e

    def force_batch(q, shortening):
        K, G = get_kg(q)
        g = q @ G
        e = 0.5 * (q * g).sum(-1) - shortening
        return q @ K + (a_over_l * e).unsqueeze(-1) * g

    def force_single(q, shortening):
        K, G = get_kg(q)
        g = G @ q
        e = 0.5 * (q * g).sum() - shortening
        return K @ q + (a_over_l * e) * g

    def tangent_batch_opt(q, shortening):
        K, G = get_kg(q)
        g = q @ G
        n_ax = a_over_l * (0.5 * (q * g).sum(-1) - shortening)
        return K.unsqueeze(0) + n_ax[:, None, None] * G.unsqueeze(0) + a_over_l * (g[:, :, None] * g[:, None, :])

    def tangent_single_opt(q, shortening):
        K, G = get_kg(q)
        g = G @ q
        n_ax = a_over_l * (0.5 * (q * g).sum() - shortening)
        return K + n_ax * G + a_over_l * torch.outer(g, g)

    return {
        "a_over_l": a_over_l,
        "get_kg": get_kg,
        "energy_batch": energy_batch,
        "energy_single": energy_single,
        "force_batch": force_batch,
        "force_single": force_single,
        "tangent_batch_opt": tangent_batch_opt,
        "tangent_single_opt": tangent_single_opt,
    }


def _solve_path_device(model, ops, tangent_fn, dt, dev):
    crit, mode = model.continuous_critical()
    tol = TOL_FP64 if dt == torch.float64 else TOL_FP32
    q = torch.zeros(len(model.free), dtype=dt, device=dev)
    for factor in FACTORS:
        shortening = float(factor * crit * model.length / model.A)
        amplitude = 2.0 * math.sqrt(max(0.0, shortening / model.length - crit / model.A)) * model.length / (mode * math.pi)
        if factor == 1.2:
            q = model.sine(mode, 1.25 * amplitude).to(device=dev, dtype=dt)
        converged = False
        for it in range(MAX_ITERS + 1):
            f = ops["force_single"](q, shortening)
            rn = float(torch.linalg.vector_norm(f).item())
            if rn <= tol:
                K = tangent_fn(q, shortening)
                lam = float(torch.linalg.eigvalsh(0.5 * (K + K.T))[0].item())
                if lam <= 0.0:
                    raise RuntimeError(f"nonpositive tangent at converged equilibrium (lam={lam:.3e}) — did not converge")
                converged = True
                break
            if it == MAX_ITERS or not math.isfinite(rn):
                break
            K = tangent_fn(q, shortening)
            d = torch.linalg.solve(K, -f)
            accepted = False
            for ls in range(LINE_SEARCH):
                trial = q + (0.5 ** ls) * d
                if float(torch.linalg.vector_norm(ops["force_single"](trial, shortening)).item()) < rn:
                    q = trial
                    accepted = True
                    break
            if not accepted:
                raise RuntimeError(f"line search failed at factor={factor} — did not converge")
        if not converged:
            raise RuntimeError(f"Newton iteration cap at factor={factor} — did not converge")
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--elements", type=int, nargs="+", default=[8, 16, 32, 64, 128])
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorfem.shallow_shell_postbuckling import ShallowShellStrip  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]

    meta = {
        "case": CASE,
        "repo": REPO,
        "sha": SHA12,
        "pr": "#1546",
        "title": "浅壳后屈曲能量二阶 AD 与平衡路径追踪（TensorFEM）",
        "threads": n_threads,
        "sizes": args.sizes,
        "local_ne": LOCAL_NE,
        "elements": args.elements,
        "devices": args.devices,
        "dtypes": args.dtypes,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)

    # ---------- 1. 局部算子层（固定 ne=8, nf=16 批量扫 B） ----------
    model_loc = ShallowShellStrip(LOCAL_NE, length=LENGTH, membrane=MEMBRANE, bending=BENDING, curvature=CURVATURE)
    ops_loc = _make_strip_ops(model_loc)
    crit_loc, mode_loc = model_loc.continuous_critical()
    short_loc = float(1.5 * crit_loc * model_loc.length / model_loc.A)
    q_base_loc = model_loc.sine(mode_loc, 0.01)
    nf_loc = len(model_loc.free)

    def sample_local(B, dtype, device, seed):
        gen = torch.Generator().manual_seed(seed)
        q = q_base_loc.unsqueeze(0) + 0.001 * torch.randn(B, nf_loc, dtype=torch.float64, generator=gen)
        return (q.to(device, dtype),)

    def f_batch_loc(q):
        return ops_loc["force_batch"](q, short_loc)

    def f_single_loc(q1):
        return ops_loc["force_single"](q1, short_loc)

    def scalar_fn_loc(q):
        return ops_loc["energy_batch"](q, short_loc)

    def a1_opt_loc(q):
        return ops_loc["tangent_batch_opt"](q, short_loc)

    def a1_orig_loc(q):
        return torch.stack([model_loc.response(q[i], short_loc, backend="analytic")[2] for i in range(q.shape[0])], dim=0)

    def a3_orig_loc(q):
        return torch.stack([model_loc.response(q[i], short_loc, backend="ad")[2] for i in range(q.shape[0])], dim=0)

    def e_single_loc(q1):
        return ops_loc["energy_single"](q1, short_loc)

    a4_hess_rev_loc = torch.func.vmap(torch.func.jacrev(torch.func.grad(e_single_loc)))
    a4_hess_fwd_loc = torch.func.vmap(torch.func.jacfwd(torch.func.grad(e_single_loc)))

    # 内存预算预检：防止超大 B×nf²×8 触发宿主机 OOM-kill
    safe_sizes = []
    oom_sizes = []
    for B in args.sizes:
        jac_bytes_fp64 = B * nf_loc * nf_loc * 8
        if jac_bytes_fp64 > MAX_JAC_BYTES_CPU:
            oom_sizes.append((B, jac_bytes_fp64))
        else:
            safe_sizes.append(B)

    with _gpu_lock(args.devices):
        if safe_sizes:
            ab.bench_local(
                rec,
                case=CASE,
                sample=sample_local,
                f_batch=f_batch_loc,
                a1_opt=a1_opt_loc,
                a1_orig=a1_orig_loc,
                a3_orig=a3_orig_loc,
                f_single=f_single_loc,
                scalar_fn=scalar_fn_loc,
                scalar_grad_analytic=f_batch_loc,
                a5_custom={"A4-hess-rev": a4_hess_rev_loc, "A4-hess-fwd": a4_hess_fwd_loc},
                sizes=safe_sizes,
                devices=args.devices,
                dtypes=dtypes,
                kind="local_op",
                seed=42,
                reps=args.reps,
                budget=45.0,
                max_single=45.0,
            )
        for B, nbytes in oom_sizes:
            for dname in args.devices:
                for dt in dtypes:
                    rec.add(
                        case=CASE, kind="local_op", device=dname, dtype=ab.DT_NAME[dt],
                        size_label=f"B={B}", size=B, method="REF", cls="analytic",
                        status="OOM", t=None, rel_err=None,
                        note=f"pre-check: ref_jac {nbytes / 1e9:.2f}GB > host guard {MAX_JAC_BYTES_CPU / 1e9:.2f}GB",
                    )

        # ---------- 2. 网格规模扫档：单态响应 (assembly) + 8 步后屈曲路径 (solver) ----------
        for ne in args.elements:
            model = ShallowShellStrip(ne, length=LENGTH, membrane=MEMBRANE, bending=BENDING, curvature=CURVATURE)
            ops = _make_strip_ops(model)
            nf = len(model.free)
            size_label = f"ne={ne}(nf={nf})"
            crit, mode = model.continuous_critical()
            short_asm = float(1.5 * crit * model.length / model.A)
            gen = torch.Generator().manual_seed(42)
            q_asm64 = model.sine(mode, 0.01) + 0.001 * torch.randn(nf, dtype=torch.float64, generator=gen)
            _, f_ref64, k_ref64 = model.response(q_asm64, short_asm, backend="analytic")

            # CPU FP64 解析路径参考与物理自检
            q_ref = torch.zeros(nf, dtype=torch.float64)
            max_field_err = 0.0
            max_react_err = 0.0
            total_iters = 0
            for factor in FACTORS:
                sh = float(factor * crit * model.length / model.A)
                amp = 2.0 * math.sqrt(max(0.0, sh / model.length - crit / model.A)) * model.length / (mode * math.pi)
                exact_q = model.sine(mode, amp)
                if factor == 1.2:
                    q_ref = model.sine(mode, 1.25 * amp)
                q_ref, info = model.solve(sh, q_ref, backend="analytic", tol=TOL_FP64, max_iterations=MAX_ITERS)
                total_iters += info["iterations"]
                exact_react = min(factor, 1.0) * crit
                react_err = abs(info["reaction"] - exact_react) / crit
                max_react_err = max(max_react_err, react_err)
                if factor >= 1.2:
                    w_got = model.displacement(q_ref)
                    w_ex = model.displacement(exact_q)
                    f_err = float(min((w_got - w_ex).abs().max(), (w_got + w_ex).abs().max()) / w_ex.abs().max())
                    max_field_err = max(max_field_err, f_err)
            rec.meta.setdefault("physical_check", {})[f"ne={ne}"] = {
                "max_field_err": max_field_err,
                "max_reaction_err": max_react_err,
                "total_newton_iters": total_iters,
            }
            ab.log(f"C05 physical check ne={ne}: field_err={max_field_err:.3e} react_err={max_react_err:.3e} iters={total_iters}")

            def fd_single(q, sh, ops=ops):
                h_rel = 1.0e-6 if q.dtype == torch.float64 else 1.0e-3
                h = h_rel * q.abs().clamp_min(1.0)
                d = torch.diag(h)
                fp = ops["force_batch"](q.unsqueeze(0) + d, sh)
                fm = ops["force_batch"](q.unsqueeze(0) - d, sh)
                return ((fp - fm) / (2.0 * h[:, None])).T

            def jacrev_force(q, sh, ops=ops):
                return torch.func.jacrev(lambda x: ops["force_single"](x, sh))(q)

            def jacfwd_force(q, sh, ops=ops):
                return torch.func.jacfwd(lambda x: ops["force_single"](x, sh))(q)

            def hess_energy_rev(q, sh, ops=ops):
                return torch.func.jacrev(torch.func.grad(lambda x: ops["energy_single"](x, sh)))(q)

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    q_asm = q_asm64.to(device=dev, dtype=dt)

                    # --- assembly (single-state tangent K) ---
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A0", cls="primal",
                        fn=lambda: ops["force_single"](q_asm, short_asm), ref=f_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A1-orig", cls="analytic",
                        fn=lambda: model.response(q_asm, short_asm, backend="analytic")[2], ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A1-opt", cls="analytic",
                        fn=lambda: ops["tangent_single_opt"](q_asm, short_asm), ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    a1_c = None
                    if dev.type == "cuda":
                        sh_t = torch.tensor(short_asm, dtype=dt, device=dev)
                        a1_c, _lab, c_s, first = comp.get(
                            (dname, dt_name, f"a1_ne{ne}"),
                            [("torch.compile(tangent_single_opt)", ops["tangent_single_opt"], "outer")],
                            (q_asm, sh_t), dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=nf, method="A1-opt-c", cls="analytic",
                                fn=lambda: a1_c(q_asm, sh_t), ref=k_ref64,
                                reps=args.reps, budget=45.0, compile_s=c_s if first else None,
                            )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A2", cls="fd",
                        fn=lambda: fd_single(q_asm, short_asm), ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A3-orig", cls="ad",
                        fn=lambda: model.response(q_asm, short_asm, backend="ad")[2], ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A4-rev", cls="ad",
                        fn=lambda: jacrev_force(q_asm, short_asm), ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A4-fwd", cls="ad",
                        fn=lambda: jacfwd_force(q_asm, short_asm), ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A4-hess-rev", cls="ad",
                        fn=lambda: hess_energy_rev(q_asm, short_asm), ref=k_ref64,
                        reps=args.reps, budget=45.0,
                    )
                    a5_tang = None
                    a5_lab = None
                    if dev.type == "cuda":
                        sh_t = torch.tensor(short_asm, dtype=dt, device=dev)

                        def f_tang_fwd(x, s, ops=ops):
                            return torch.func.jacfwd(lambda z: ops["force_single"](z, s))(x)

                        def f_tang_rev(x, s, ops=ops):
                            return torch.func.jacrev(lambda z: ops["force_single"](z, s))(x)

                        def f_hess_rev(x, s, ops=ops):
                            return torch.func.jacrev(torch.func.grad(lambda z: ops["energy_single"](z, s)))(x)

                        cands = [
                            ("compile(jacfwd(force))", f_tang_fwd, "outer"),
                            ("compile(jacrev(force))", f_tang_rev, "outer"),
                            ("compile(jacrev(grad(energy)))", f_hess_rev, "outer"),
                        ]
                        a5_tang, a5_lab, c_s, first = comp.get((dname, dt_name, f"a5_ne{ne}"), cands, (q_asm, sh_t), dev)
                        if a5_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=nf, method="A5", cls="ad",
                                fn=lambda: a5_tang(q_asm, sh_t), ref=k_ref64,
                                reps=args.reps, budget=45.0, compile_s=c_s if first else None,
                                extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="assembly", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=nf, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

                    # --- solver (8-step postbuckling continuation path) ---
                    s_reps = min(args.reps, 7)

                    def solve_repo(backend):
                        def run():
                            q = torch.zeros(nf, dtype=dt, device=dev)
                            for factor in FACTORS:
                                sh = float(factor * crit * model.length / model.A)
                                amp = 2.0 * math.sqrt(max(0.0, sh / model.length - crit / model.A)) * model.length / (mode * math.pi)
                                if factor == 1.2:
                                    q = model.sine(mode, 1.25 * amp).to(device=dev, dtype=dt)
                                q, _ = model.solve(sh, q, backend=backend, tol=TOL_FP64, max_iterations=MAX_ITERS)
                            return q
                        return run

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A1-orig", cls="analytic",
                        fn=solve_repo("analytic"), ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A1-opt", cls="analytic",
                        fn=lambda: _solve_path_device(model, ops, ops["tangent_single_opt"], dt, dev),
                        ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda" and a1_c is not None:
                        ab.record_method(
                            rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=nf, method="A1-opt-c", cls="analytic",
                            fn=lambda: _solve_path_device(
                                model, ops, lambda q, s: a1_c(q, torch.tensor(s, dtype=dt, device=dev)), dt, dev
                            ),
                            ref=q_ref, reps=s_reps, budget=60.0,
                        )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A2", cls="fd",
                        fn=lambda: _solve_path_device(model, ops, fd_single, dt, dev),
                        ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A3-orig", cls="ad",
                        fn=solve_repo("ad"), ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A4-rev", cls="ad",
                        fn=lambda: _solve_path_device(model, ops, jacrev_force, dt, dev),
                        ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=nf, method="A4-fwd", cls="ad",
                        fn=lambda: _solve_path_device(model, ops, jacfwd_force, dt, dev),
                        ref=q_ref, reps=s_reps, budget=60.0,
                    )
                    if dev.type == "cuda":
                        if a5_tang is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=nf, method="A5", cls="ad",
                                fn=lambda: _solve_path_device(
                                    model, ops, lambda q, s: a5_tang(q, torch.tensor(s, dtype=dt, device=dev)), dt, dev
                                ),
                                ref=q_ref, reps=s_reps, budget=60.0, extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=nf, method="A5",
                                note="torch.compile failed for all A5 candidates (see compile_failures)",
                            )

    repro = f"python scripts/run_c05.py --out results/{CASE}"
    notes = (
        "- 物理设置沿用 `examples/adnum_c05.py`：浅壳条带 `L=1, A=100, D=1/1200, curvature=0.1`，"
        "8 步压缩后屈曲路径 `factor ∈ {0, 0.5, 0.9, 1.2, 1.4, 1.6, 1.8, 2.0}`（`factor=1.2` 施加 1.25 倍模态分支扰动），"
        "并记录与解析模态振幅/支反力的误差自检。\n"
        "- `local_op`：固定 `ne=8 (nf=16)` 条带的批量状态刚度 `K(q) (B,16,16)`（`shortening=1.5*N_crit*L/A, seed=42`）。"
        "`A0` 为内力，`A1-orig`/`A3-orig` 逐样本调用原仓 `model.response(..., backend='analytic'|'ad')`（原仓 `_check` 强校验 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），"
        "`A1-opt` 为无循环批量外积解析基线，`A4-rev`/`A4-fwd` 为对内力的一阶 `vmap(jac)`，`A4-hess-rev`/`A4-hess-fwd` 为对能量的二阶 `vmap(jac(grad))`；"
        "超宿主机内存保护阈值（`B*nf²*8 > 1.5GB`）的批量显式记 `OOM`。\n"
        "- `local_op_scalar`：浅壳总势能 `E(q)` 一阶正反向（解析梯度即为 `force(q)`）。\n"
        "- `assembly` 与 `solver`：`size` 为自由度 `nf=2*ne`，默认 5 档 `ne ∈ {8, 16, 32, 64, 128}`（前 3 档与示例一致）。"
        "设备端求解器复现原仓判据（`‖f‖₂ ≤ tol`、`max_iterations=30`、16 步减半线搜索、`eigvalsh((K+K^T)/2)[0] > 0` 稳定性校验），"
        "参考解取原仓 `analytic` 后端 CPU FP64 终态。\n"
        "- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 主线）。"
    )
    headline = ab.summarize(rec, args.out, repro_cmd=repro, title=meta["title"], notes=notes)
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
