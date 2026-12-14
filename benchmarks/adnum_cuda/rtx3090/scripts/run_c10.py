#!/usr/bin/env python3
"""C10 — 1D 可压缩 Euler 方程 DG 线性化：物理通量、HLLC 通量、模态 DG 残差 JVP 与 SSP-RK3 切线性推进（TensorDG @ 54ca5a394bda）。

四层实测：
  1. local_op_phys: 1D Euler 物理通量雅科夫 dF/dU (B,3,3) + 代理标量正反向
  2. local_op_hllc: 1D HLLC 界面通量雅科夫 dF_HLLC/d(U_L,U_R) (B,3,6) + 代理标量正反向
  3. dg_jvp:        整域周期 P2 Euler DG 残差矩阵无关方向导数（N=24/192/1536/8192，与 benchmarks/adnum_c10.py 一致）
  4. rollout:       20 步周期声波 P2 Euler DG SSP-RK3 切线性演化（A0/A1-opt/A2/A4/A5）
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C10"
REPO = "TensorDG"
SHA12 = "54ca5a394bda"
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


def physical_jac_opt(u, gamma):
    """闭式 1D Euler 物理通量雅科夫 dF/dU（无主机同步、支持任意前置维度与 FP64/FP32）。"""
    rho = u[..., 0]
    vel = u[..., 1] / rho
    v2 = vel * vel
    p = (gamma - 1.0) * (u[..., 2] - 0.5 * rho * v2)
    H = (u[..., 2] + p) / rho
    zero = torch.zeros_like(rho)
    one = torch.ones_like(rho)
    r0 = torch.stack((zero, one, zero), dim=-1)
    r1 = torch.stack((0.5 * (gamma - 3.0) * v2, (3.0 - gamma) * vel, torch.full_like(rho, gamma - 1.0)), dim=-1)
    r2 = torch.stack((vel * (0.5 * (gamma - 1.0) * v2 - H), H - (gamma - 1.0) * v2, gamma * vel), dim=-1)
    return torch.stack((r0, r1, r2), dim=-2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--dg-cells", type=int, nargs="+", default=[24, 192, 1536, 8192])
    ap.add_argument("--rollout-cells", type=int, nargs="+", default=[16, 32, 64, 128])
    ap.add_argument("--rollout-steps", type=int, default=20)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    args = ap.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensordg.euler_1d import GAMMA, hllc_flux, physical_flux, primitive_to_conservative
    from tensordg.euler_dg_1d import _operators, _rhs
    from tensordg.euler_linearization import (
        _hllc_analytic,
        dg_rhs_jvp,
        hllc_flux_jacobian,
        physical_flux_jacobian,
    )

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#977",
        "title": "1D Compressible Euler DG Linearization (Physical/HLLC/DG-JVP/RK3)",
        "threads": n_threads, "sizes": args.sizes, "dg_cells": args.dg_cells,
        "rollout_cells": args.rollout_cells, "rollout_steps": args.rollout_steps,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")

    def sample_states_cpu(n, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        r = lambda: torch.rand(n, dtype=torch.float64, generator=g)
        return primitive_to_conservative(0.5 + r(), 5.0 * r() - 2.5, 0.5 + r())

    def sample_phys(B, dtype, device, seed):
        return (sample_states_cpu(B, seed).to(device=device, dtype=dtype),)

    def sample_hllc(B, dtype, device, seed):
        u = sample_states_cpu(B, seed)
        q = torch.cat((u, u.roll(1, 0)), dim=-1)
        return (q.to(device=device, dtype=dtype),)

    def phys_single(u1):
        return physical_flux(u1.unsqueeze(0)).squeeze(0)

    def phys_a1_opt(u):
        return physical_jac_opt(u, GAMMA)

    def phys_scalar(u):
        return 0.5 * physical_flux(u).pow(2).sum(dim=-1)

    def hllc_batch(q):
        return hllc_flux(q[:, :3], q[:, 3:])

    def hllc_single(q1):
        return hllc_flux(q1[:3].unsqueeze(0), q1[3:].unsqueeze(0)).squeeze(0)

    def hllc_a1_orig(q):
        return hllc_flux_jacobian(q[:, :3], q[:, 3:], backend="analytic")

    def hllc_a1_opt(q):
        return _hllc_analytic(q[:, :3], q[:, 3:])

    def hllc_scalar(q):
        return 0.5 * hllc_batch(q).pow(2).sum(dim=-1)

    def dg_rhs_fast(coeff, weights, phi, dphi, phi_left, phi_right, scale):
        at_q = torch.einsum("cmv,qm->cqv", coeff, phi)
        f_vol = physical_flux(at_q)
        vol = torch.einsum("cqv,q,qk->ckv", f_vol, weights, dphi)
        r_trace = torch.einsum("cmv,m->cv", coeff, phi_right)
        l_trace = torch.einsum("cmv,m->cv", coeff, phi_left)
        f_r = hllc_flux(r_trace, l_trace.roll(-1, 0))
        f_l = f_r.roll(1, 0)
        return scale[None, :, None] * (vol - f_r[:, None, :] * phi_right[None, :, None] + f_l[:, None, :] * phi_left[None, :, None])

    def dg_jvp_analytic_opt(coeff, direction, weights, phi, dphi, phi_left, phi_right, scale):
        at_q = torch.einsum("cmv,qm->cqv", coeff, phi)
        q_dot = torch.einsum("cmv,qm->cqv", direction, phi)
        f_vol = torch.einsum("cqij,cqj->cqi", physical_jac_opt(at_q, GAMMA), q_dot)
        vol = torch.einsum("cqv,q,qk->ckv", f_vol, weights, dphi)
        r_tr = torch.einsum("cmv,m->cv", coeff, phi_right)
        l_tr = torch.einsum("cmv,m->cv", coeff, phi_left)
        dr = torch.einsum("cmv,m->cv", direction, phi_right)
        dl = torch.einsum("cmv,m->cv", direction, phi_left)
        j_face = _hllc_analytic(r_tr, l_tr.roll(-1, 0))
        f_r = torch.einsum("cij,cj->ci", j_face, torch.cat((dr, dl.roll(-1, 0)), dim=-1))
        f_l = f_r.roll(1, 0)
        return scale[None, :, None] * (vol - f_r[:, None, :] * phi_right[None, :, None] + f_l[:, None, :] * phi_left[None, :, None])

    with _gpu_ctx(args.devices):
        # 1a) 物理通量雅科夫 A0–A5
        ab.bench_local(
            rec, case=CASE, kind="local_op_phys",
            sample=sample_phys, f_batch=physical_flux, f_single=phys_single,
            a1_orig=lambda u: physical_flux_jacobian(u, backend="analytic"),
            a1_opt=phys_a1_opt, a3_orig=None,
            scalar_fn=phys_scalar,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 1b) HLLC 界面通量雅科夫 A0–A5
        ab.bench_local(
            rec, case=CASE, kind="local_op_hllc",
            sample=sample_hllc, f_batch=hllc_batch, f_single=hllc_single,
            a1_orig=hllc_a1_orig, a1_opt=hllc_a1_opt, a3_orig=None,
            scalar_fn=hllc_scalar,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 物理自检：benchmarks/adnum_c10.py 的周期声波特征模收敛检验（P0, N=32,64）
        phys_checks = {}
        vel0 = 0.3
        c0 = math.sqrt(GAMMA)
        H0 = GAMMA / (GAMMA - 1.0) + 0.5 * vel0 * vel0
        base_ac = torch.tensor([1.0, vel0, 1.0 / (GAMMA - 1.0) + 0.5 * vel0 * vel0], dtype=torch.float64)
        eig_ac = torch.tensor([1.0, vel0 + c0, H0 + vel0 * c0], dtype=torch.float64)
        for n_ac in (32, 64):
            x_ac = (torch.arange(n_ac, dtype=torch.float64) + 0.5) / n_ac
            amp = math.sin(math.pi / n_ac) / (math.pi / n_ac)
            q_ac = base_ac.expand(n_ac, 1, 3).clone()
            d_ac = (amp * torch.sin(2.0 * math.pi * x_ac))[:, None, None] * eig_ac
            exact_ac = (-(vel0 + c0) * 2.0 * math.pi * amp * torch.cos(2.0 * math.pi * x_ac))[:, None, None] * eig_ac
            out_ac = dg_rhs_jvp(q_ac, d_ac, 1.0 / n_ac, periodic=True, backend="analytic")
            phys_checks[f"acoustic_mode_N{n_ac}"] = ab.rel_err(out_ac, exact_ac)
        ab.log(f"{CASE} physics-check acoustic: "
               + ", ".join(f"{k}={v:.3e}" for k, v in phys_checks.items()))

        # 2) 整域周期 P2 Euler DG 残差 JVP（与 benchmarks/adnum_c10.py 一致）
        for n in args.dg_cells:
            dx = 1.0 / n
            ndof = 3 * 3 * n  # n cells x 3 modes x 3 conservative vars
            slabel = f"N={n}(dof={ndof})"
            u_cpu = sample_states_cpu(n, 42)
            q_cpu = u_cpu[:, None, :].repeat(1, 3, 1)
            q_cpu[:, 1:] *= 0.001
            v_cpu = torch.randn(q_cpu.shape, dtype=torch.float64, generator=torch.Generator().manual_seed(13))
            _, w64, phi64, dphi64, pl64, pr64 = _operators(2, torch.device("cpu"), torch.float64)
            sc64 = (2.0 * torch.arange(3, dtype=torch.float64) + 1.0) / dx
            with torch.no_grad():
                ref_rhs = _rhs(q_cpu, dx, w64, phi64, dphi64, pl64, pr64, periodic=True)
                ref_jvp = dg_rhs_jvp(q_cpu, v_cpu, dx, periodic=True, backend="analytic")
                chk_opt = ab.rel_err(dg_jvp_analytic_opt(q_cpu, v_cpu, w64, phi64, dphi64, pl64, pr64, sc64), ref_jvp)
            rec.meta.setdefault("ref_check", {})[f"{CASE}:dg_jvp:{slabel}"] = {"a1_opt_vs_a1_orig": chk_opt}
            ab.log(f"ref-check {CASE} dg_jvp {slabel}: a1_opt_vs_a1_orig={chk_opt:.2e}")

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    q_d = q_cpu.to(device=dev, dtype=dt)
                    v_d = v_cpu.to(device=dev, dtype=dt)
                    _, w_d, phi_d, dphi_d, pl_d, pr_d = _operators(2, dev, dt)
                    sc_d = (2.0 * torch.arange(3, device=dev, dtype=dt) + 1.0) / dx

                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=lambda: dg_rhs_fast(q_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d),
                        ref=ref_rhs, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-orig", cls="analytic",
                        fn=lambda: dg_rhs_jvp(q_d, v_d, dx, periodic=True, backend="analytic"),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=lambda: dg_jvp_analytic_opt(q_d, v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                    )

                    def dg_fd():
                        h = 1e-6 if dt == torch.float64 else 1e-3
                        scale_v = torch.linalg.vector_norm(v_d).clamp_min(1e-12)
                        eps = h * torch.linalg.vector_norm(q_d).clamp_min(1.0) / scale_v
                        rp = dg_rhs_fast(q_d + eps * v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d)
                        rm = dg_rhs_fast(q_d - eps * v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d)
                        return (rp - rm) / (2.0 * eps)

                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=dg_fd, ref=ref_jvp, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4-orig", cls="ad",
                        fn=lambda: dg_rhs_jvp(q_d, v_d, dx, periodic=True, backend="ad"),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                    )

                    def dg_ad_dyn(qq, vv, w_, phi_, dphi_, pl_, pr_, sc_):
                        return torch.func.jvp(
                            lambda u_: dg_rhs_fast(u_, w_, phi_, dphi_, pl_, pr_, sc_),
                            (qq,), (vv,),
                        )[1]

                    ab.record_method(
                        rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=lambda: dg_ad_dyn(q_d, v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d),
                        ref=ref_jvp, reps=args.reps, budget=30.0,
                    )
                    if dev.type == "cuda":
                        c_jvp, lab, c_s, first = comp.get(
                            (dt_name, "dg_rhs_jvp"),
                            [("compile(jvp(dg_rhs_fast))", dg_ad_dyn, "outer")],
                            (q_d, v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d), cdev,
                        )
                        if c_jvp is not None:
                            ab.record_method(
                                rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=lambda c_jvp=c_jvp: c_jvp(q_d, v_d, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d),
                                ref=ref_jvp, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="dg_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for dg_jvp A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        # 3) 完整时间推进：20 步周期 P2 Euler DG SSP-RK3 切线性演化
        steps = args.rollout_steps
        for n in args.rollout_cells:
            dx = 1.0 / n
            ndof = 3 * 3 * n
            slabel = f"N={n}(dof={ndof})"
            nodes64, w64, phi64, dphi64, pl64, pr64 = _operators(2, torch.device("cpu"), torch.float64)
            sc64 = (2.0 * torch.arange(3, dtype=torch.float64) + 1.0) / dx
            centers = (torch.arange(n, dtype=torch.float64) + 0.5) * dx
            xq = centers[:, None] + 0.5 * dx * nodes64[None, :]
            # 光滑声波扰动投影到 P2 模态基
            u0_q = base_ac[None, None, :] + 0.01 * torch.sin(2.0 * math.pi * xq)[..., None] * eig_ac[None, None, :]
            v0_q = torch.sin(2.0 * math.pi * xq)[..., None] * eig_ac[None, None, :]
            proj_w = 0.5 * (2.0 * torch.arange(3, dtype=torch.float64) + 1.0)
            q0_cpu = torch.einsum("cqv,q,qm->cmv", u0_q, w64, phi64) * proj_w[None, :, None]
            v0_cpu = torch.einsum("cqv,q,qm->cmv", v0_q, w64, phi64) * proj_w[None, :, None]
            dt_step = 0.12 * dx / (5.0 * (vel0 + c0 + 0.1))

            def rk3_analytic_step(q, v, dt_t, w_, phi_, dphi_, pl_, pr_, sc_):
                k1 = dg_rhs_fast(q, w_, phi_, dphi_, pl_, pr_, sc_)
                dk1 = dg_jvp_analytic_opt(q, v, w_, phi_, dphi_, pl_, pr_, sc_)
                u1, du1 = q + dt_t * k1, v + dt_t * dk1
                k2 = dg_rhs_fast(u1, w_, phi_, dphi_, pl_, pr_, sc_)
                dk2 = dg_jvp_analytic_opt(u1, du1, w_, phi_, dphi_, pl_, pr_, sc_)
                u2 = 0.75 * q + 0.25 * (u1 + dt_t * k2)
                du2 = 0.75 * v + 0.25 * (du1 + dt_t * dk2)
                k3 = dg_rhs_fast(u2, w_, phi_, dphi_, pl_, pr_, sc_)
                dk3 = dg_jvp_analytic_opt(u2, du2, w_, phi_, dphi_, pl_, pr_, sc_)
                q_n = (1.0 / 3.0) * q + (2.0 / 3.0) * (u2 + dt_t * k3)
                v_n = (1.0 / 3.0) * v + (2.0 / 3.0) * (du2 + dt_t * dk3)
                return q_n, v_n

            dt64 = torch.tensor(dt_step, dtype=torch.float64)
            with torch.no_grad():
                ref_q, ref_v = q0_cpu.clone(), v0_cpu.clone()
                for _ in range(steps):
                    ref_q, ref_v = rk3_analytic_step(ref_q, ref_v, dt64, w64, phi64, dphi64, pl64, pr64, sc64)

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    q0 = q0_cpu.to(device=dev, dtype=dt)
                    v0 = v0_cpu.to(device=dev, dtype=dt)
                    dt_t = torch.tensor(dt_step, dtype=dt, device=dev)
                    _, w_d, phi_d, dphi_d, pl_d, pr_d = _operators(2, dev, dt)
                    sc_d = (2.0 * torch.arange(3, device=dev, dtype=dt) + 1.0) / dx

                    def rk3_primal_step(q, w_=w_d, phi_=phi_d, dphi_=dphi_d, pl_=pl_d, pr_=pr_d, sc_=sc_d):
                        k1 = dg_rhs_fast(q, w_, phi_, dphi_, pl_, pr_, sc_)
                        u1 = q + dt_t * k1
                        k2 = dg_rhs_fast(u1, w_, phi_, dphi_, pl_, pr_, sc_)
                        u2 = 0.75 * q + 0.25 * (u1 + dt_t * k2)
                        k3 = dg_rhs_fast(u2, w_, phi_, dphi_, pl_, pr_, sc_)
                        return (1.0 / 3.0) * q + (2.0 / 3.0) * (u2 + dt_t * k3)

                    def run_primal():
                        q = q0
                        for _ in range(steps):
                            q = rk3_primal_step(q)
                        return q

                    def run_a1_opt():
                        q, v = q0, v0
                        for _ in range(steps):
                            q, v = rk3_analytic_step(q, v, dt_t, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d)
                        return q, v

                    def run_fd():
                        h = 1e-6 if dt == torch.float64 else 1e-3
                        qp, qm, qc = q0 + h * v0, q0 - h * v0, q0
                        for _ in range(steps):
                            qp = rk3_primal_step(qp)
                            qm = rk3_primal_step(qm)
                            qc = rk3_primal_step(qc)
                        return qc, (qp - qm) / (2.0 * h)

                    def rk3_jvp_dyn(q, v, dt_s, w_, phi_, dphi_, pl_, pr_, sc_):
                        def _step(u_):
                            k1 = dg_rhs_fast(u_, w_, phi_, dphi_, pl_, pr_, sc_)
                            u1 = u_ + dt_s * k1
                            k2 = dg_rhs_fast(u1, w_, phi_, dphi_, pl_, pr_, sc_)
                            u2 = 0.75 * u_ + 0.25 * (u1 + dt_s * k2)
                            k3 = dg_rhs_fast(u2, w_, phi_, dphi_, pl_, pr_, sc_)
                            return (1.0 / 3.0) * u_ + (2.0 / 3.0) * (u2 + dt_s * k3)
                        return torch.func.jvp(_step, (q,), (v,))

                    def run_a4():
                        q, v = q0, v0
                        for _ in range(steps):
                            q, v = rk3_jvp_dyn(q, v, dt_t, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d)
                        return q, v

                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A0", cls="primal",
                        fn=run_primal, ref=ref_q, reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps SSP-RK3 P2 primal",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=run_a1_opt, ref=(ref_q, ref_v), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps SSP-RK3 P2 analytic tangent",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A2", cls="fd",
                        fn=run_fd, ref=(ref_q, ref_v), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps central FD",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=ndof, method="A4", cls="ad",
                        fn=run_a4, ref=(ref_q, ref_v), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps jvp(SSP-RK3 step)",
                    )
                    if dev.type == "cuda":
                        c_rk3, lab, c_s, first = comp.get(
                            (dt_name, "rk3_jvp_step"),
                            [("compile(jvp(rk3_step))", rk3_jvp_dyn, "outer")],
                            (q0, v0, dt_t, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d), cdev,
                        )
                        if c_rk3 is not None:
                            def run_a5(c_rk3=c_rk3):
                                q, v = q0, v0
                                for _ in range(steps):
                                    q, v = c_rk3(q, v, dt_t, w_d, phi_d, dphi_d, pl_d, pr_d, sc_d)
                                return q, v

                            ab.record_method(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5", cls="ad",
                                fn=run_a5, ref=(ref_q, ref_v), reps=min(args.reps, 7), budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=ndof, method="A5",
                                note="torch.compile failed for rollout A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    repro = f"python scripts/run_c10.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="1D Compressible Euler DG Linearization (Physical/HLLC/DG-JVP/RK3)",
        notes=(
            "- `local_op_phys` / `local_op_hllc`：`size=B` 为独立状态/界面样本数（与 `benchmarks/adnum_c10.py` 同一采样分布）；"
            "原仓 `physical_flux_jacobian`/`hllc_flux_jacobian` 按设计强制 FP64，在 FP32 下调用 `A1-orig` 如实得到 `UNSUPPORTED`；"
            "`A1-opt` 为闭式 1D Euler 雅科夫与 `_hllc_analytic`（去除主机同步校验，FP64/FP32 与 CPU/CUDA 通用）；"
            "`*_scalar` 使用代理目标 `J=0.5*||F||^2` 评正反向开销比；\n"
            "- `dg_jvp`：`size=9*N` 为周期 P2（3 模态 × 3 守恒量 × N 单元）总自由度，与 `benchmarks/adnum_c10.py` 规模档一致；"
            "`A1-orig`/`A4-orig` 为原仓 `dg_rhs_jvp`（FP32 下如实 `UNSUPPORTED`），`A1-opt`/`A4`/`A5` 预计算 Gauss-Legendre 模态算子并去除主机同步；\n"
            "- `rollout`：`size=9*N` 为 20 步周期声波 P2 SSP-RK3 切线性推进（固定步长 `dt`，所有方法执行完全相同的三阶 RK 步序列）；\n"
            "- FP32 组单列，不替代 FP64 主线验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
