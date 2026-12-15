#!/usr/bin/env python3
"""C13 — D2Q9 BFL 切割单元边界线性化与轨迹灵敏度（TensorLBM @ 1649ae2ec096）。

三层实测：
  1. local_jvp: 单条切割连杆（cut link）BFL 边界映射方向导数 A0–A5 + 矩阵形式对照 A4-Jrev/A5-Jrev + 代理标量正反向
  2. field_jvp: 整场圆柱切割网格 BFL 边界方向导数 op.action（N=16/32/64/128）
  3. rollout:   12 步碰撞-迁移-BFL 固定拓扑轨迹灵敏度（与 examples/adnum_c13.py 同物理设置）
"""
import argparse
import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab
import torch

CASE = "C13"
REPO = "TensorLBM"
SHA12 = "1649ae2ec096"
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


def make_circle_cpu(n, BFLLinearization, equilibrium):
    """与 examples/adnum_c13.py 完全一致的圆柱切割网格与初始场（CPU FP64）。"""
    y, x = torch.meshgrid(
        torch.arange(n, dtype=torch.float64),
        torch.arange(n, dtype=torch.float64),
        indexing="ij",
    )
    s = ((x - n * 0.5 - 0.173) ** 2 + (y - n * 0.5 + 0.231) ** 2).sqrt() - (n * 0.22 + 0.117)
    op = BFLLinearization(s < 0)
    u = torch.where(op.solid, 0.0, 0.025)
    f = equilibrium(torch.ones_like(s), u, torch.zeros_like(s))
    w = torch.zeros((*s.shape, 2), dtype=torch.float64)
    return op, f, s, w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    ap.add_argument("--grid-sizes", type=int, nargs="+", default=[16, 32, 64, 128])
    ap.add_argument("--rollout-steps", type=int, default=12)
    ap.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    ap.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", default=f"results/{CASE}")
    import matched_paths
    args = matched_paths.arguments(ap)

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorlbm.boundary.bfl_linearization import BFLLinearization, rollout, stream
    from tensorlbm.boundary.interpolated_bounce_back import alpha_bfl, interpolated_bounce_back_2d
    from tensorlbm.d2q9 import C as D2Q9_C, W as D2Q9_W, W_EXACT, equilibrium

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": "#3439",
        "title": "D2Q9 BFL Cut-Cell Boundary Linearization & Rollout",
        "threads": n_threads, "sizes": args.sizes,
        "grid_sizes": args.grid_sizes, "rollout_steps": args.rollout_steps,
    }
    rec = ab.Recorder(args.out, meta)
    comp = ab.CompileCache(rec)
    cdev = torch.device("cuda")
    shifts = [(int(c[1]), int(c[0])) for c in D2Q9_C]

    # 1) 单连杆 BFL 局部方向导数：状态 x=(fi, fd, fs, sf, ss, wall_proj) 打包为 (B, 6)
    # 采样避开 q=0.05/0.5/0.95 折点，同时覆盖 q<0.5 与 q>0.5 两支。
    def sample_links(B, dtype, device, seed):
        g = torch.Generator(device="cpu").manual_seed(seed)
        fi = 0.1 + 0.05 * torch.rand(B, dtype=torch.float64, generator=g)
        fd = 0.1 + 0.05 * torch.rand(B, dtype=torch.float64, generator=g)
        fs = 0.1 + 0.05 * torch.rand(B, dtype=torch.float64, generator=g)
        half = B // 2
        q_lo = 0.12 + 0.32 * torch.rand(half, dtype=torch.float64, generator=g)
        q_hi = 0.56 + 0.32 * torch.rand(B - half, dtype=torch.float64, generator=g)
        q_tgt = torch.cat((q_lo, q_hi))
        denom = 0.5 + 1.5 * torch.rand(B, dtype=torch.float64, generator=g)
        sf = q_tgt * denom
        ss = -(1.0 - q_tgt) * denom
        wall = 0.005 * torch.randn(B, dtype=torch.float64, generator=g)
        x = torch.stack((fi, fd, fs, sf, ss, wall), dim=-1)
        v = 0.01 * torch.randn(B, 6, dtype=torch.float64, generator=g)
        return (x.to(device=device, dtype=dtype), v.to(device=device, dtype=dtype))

    def bfl_link_primal(x):
        fi, fd, fs, sf, ss, wall = x.unbind(-1)
        q = (sf / (sf - ss)).clamp(0.05, 0.95)
        alpha = alpha_bfl(q)
        return ((-1.0 + alpha * (0.5 + q)) * fi
                + (1.0 - 0.5 * alpha) * fd
                + (1.0 - alpha * q) * fs
                - alpha * wall).unsqueeze(-1)

    def bfl_link_single(x1):
        fi, fd, fs, sf, ss, wall = x1.unbind(-1)
        q = (sf / (sf - ss)).clamp(0.05, 0.95)
        alpha = torch.where(q <= 0.5, torch.full_like(q, 2.0), torch.reciprocal(q))
        return ((-1.0 + alpha * (0.5 + q)) * fi
                + (1.0 - 0.5 * alpha) * fd
                + (1.0 - alpha * q) * fs
                - alpha * wall).unsqueeze(-1)

    def bfl_link_jvp_single(x1, v1):
        return torch.func.jvp(bfl_link_single, (x1,), (v1,))[1]

    def bfl_link_analytic(x, v):
        fi, fd, fs, sf, ss, wall = x.unbind(-1)
        dfi, dfd, dfs, dsf, dss, dwall = v.unbind(-1)
        raw = sf / (sf - ss)
        q = raw.clamp(0.05, 0.95)
        alpha = torch.where(q <= 0.5, torch.full_like(q, 2.0), torch.reciprocal(q))
        dq = (sf * dss - ss * dsf) / (sf - ss).square()
        dq = torch.where((raw < 0.05) | (raw > 0.95), torch.zeros_like(dq), dq)
        dalpha = torch.where(q <= 0.5, torch.zeros_like(dq), -dq / q.square())
        val = ((-1.0 + alpha * (0.5 + q)) * dfi
               + (1.0 - 0.5 * alpha) * dfd
               + (1.0 - alpha * q) * dfs
               - alpha * dwall
               + (dalpha * (0.5 + q) + alpha * dq) * fi
               - 0.5 * dalpha * fd
               - (dalpha * q + alpha * dq) * fs
               - dalpha * wall)
        return val.unsqueeze(-1)

    # 设备端薄适配器（无主机同步、复用与 BFLLinearization / collision_action 完全相同的数学公式）
    def make_dev_bfl(op_cpu, dev, dt):
        solid_d = op_cpu.solid.to(dev)
        x_d = op_cpu.x.to(dev)
        y_d = op_cpu.y.to(dev)
        i_d = op_cpu.i.to(dev)
        d_d = op_cpu.d.to(dev)
        behind_d = op_cpu.behind.to(dev)
        target_d = op_cpu.target.to(dev)
        size = op_cpu.size
        idx_fi = i_d * size + x_d
        idx_fd = d_d * size + x_d
        c_full = D2Q9_C.to(device=dev, dtype=dt)
        w_exact = torch.tensor(W_EXACT, dtype=dt, device=dev)
        # 原仓 BFLLinearization._terms 使用 W.to(b.dtype)[self.i]（float32 表转 dt）
        w_wall = (3.0 * D2Q9_W.to(dtype=dt, device=dev)[i_d])[:, None] * c_full[i_d]  # (n_cut, 2)
        return (solid_d, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, c_full, w_exact, w_wall)

    def dev_bfl_value(a, b, s, w, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall):
        sf = s.flatten()[x_d]
        ss = s.flatten()[y_d]
        raw = sf / (sf - ss)
        bad = (raw < 0.5) & (~behind_d)
        q = torch.where(bad, torch.full_like(raw, 0.5), raw).clamp(0.05, 0.95)
        alpha = torch.where(q <= 0.5, torch.full_like(q, 2.0), torch.reciprocal(q))
        bf = b.flatten()
        af = a.flatten()
        fi = bf[idx_fi]
        fd = bf[idx_fd]
        fs = af[idx_fi]
        wall = (w.reshape(-1, 2)[x_d] * w_wall).sum(-1)
        val = (-1.0 + alpha * (0.5 + q)) * fi + (1.0 - 0.5 * alpha) * fd + (1.0 - alpha * q) * fs - alpha * wall
        return af.scatter(0, target_d, val).reshape_as(a)

    def dev_bfl_action_analytic(a, b, s, w, da, db, ds, dw, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall):
        sf = s.flatten()[x_d]
        ss = s.flatten()[y_d]
        raw = sf / (sf - ss)
        bad = (raw < 0.5) & (~behind_d)
        q = torch.where(bad, torch.full_like(raw, 0.5), raw).clamp(0.05, 0.95)
        alpha = torch.where(q <= 0.5, torch.full_like(q, 2.0), torch.reciprocal(q))
        bf = b.flatten()
        af = a.flatten()
        fi = bf[idx_fi]
        fd = bf[idx_fd]
        fs = af[idx_fi]
        wall = (w.reshape(-1, 2)[x_d] * w_wall).sum(-1)
        dsf = ds.flatten()[x_d]
        dss = ds.flatten()[y_d]
        dq = (sf * dss - ss * dsf) / (sf - ss).square()
        dq = torch.where(bad | (raw < 0.05) | (raw > 0.95), torch.zeros_like(dq), dq)
        dalpha = torch.where(q <= 0.5, torch.zeros_like(dq), -dq / q.square())
        dbf = db.flatten()
        daf = da.flatten()
        dfi = dbf[idx_fi]
        dfd = dbf[idx_fd]
        dfs = daf[idx_fi]
        d_wall = (dw.reshape(-1, 2)[x_d] * w_wall).sum(-1)
        val = ((-1.0 + alpha * (0.5 + q)) * dfi
               + (1.0 - 0.5 * alpha) * dfd
               + (1.0 - alpha * q) * dfs
               - alpha * d_wall
               + (dalpha * (0.5 + q) + alpha * dq) * fi
               - 0.5 * dalpha * fd
               - (dalpha * q + alpha * dq) * fs
               - dalpha * wall)
        return daf.scatter(0, target_d, val).reshape_as(a)

    def dev_stream(f):
        return torch.stack([f[i].roll(shifts[i], (0, 1)) for i in range(9)], dim=0)

    def dev_collision(f, solid_d, c_full, w_exact, tau):
        rho = f.sum(dim=0)
        rho_safe = torch.clamp(rho, min=1e-12)
        cx = c_full[:, 0, None, None]
        cy = c_full[:, 1, None, None]
        ux = (f * cx).sum(dim=0) / rho_safe
        uy = (f * cy).sum(dim=0) / rho_safe
        cu = cx * ux + cy * uy
        u2 = ux * ux + uy * uy
        eq = w_exact[:, None, None] * rho[None] * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2[None])
        return torch.where(solid_d[None], f, f + (eq - f) / tau)

    def dev_collision_action(f, df, solid_d, c_full, w_exact, tau):
        rho = f.sum(dim=0)
        rho_safe = torch.clamp(rho, min=1e-12)
        cx = c_full[:, 0, None, None]
        cy = c_full[:, 1, None, None]
        ux = (f * cx).sum(dim=0) / rho_safe
        uy = (f * cy).sum(dim=0) / rho_safe
        dr = df.sum(dim=0)
        dux = ((cx * df).sum(dim=0) - ux * dr) / rho_safe
        duy = ((cy * df).sum(dim=0) - uy * dr) / rho_safe
        cu = cx * ux + cy * uy
        dcu = cx * dux + cy * duy
        u2 = ux * ux + uy * uy
        eqd = w_exact[:, None, None] * (
            dr * (1.0 + 3.0 * cu + 4.5 * cu.square() - 1.5 * u2)
            + rho * ((3.0 + 9.0 * cu) * dcu - 3.0 * (ux * dux + uy * duy))
        )
        return torch.where(solid_d[None], df, df + (eqd - df) / tau)

    with _gpu_ctx(args.devices):
        # 1) 单连杆 BFL 局部 JVP A0–A5 + 矩阵形式对照 + 代理标量正反向
        ab.bench_jvp(
            rec, case=CASE, kind="local_jvp",
            sample=sample_links, primal_batch=bfl_link_primal,
            jvp_single=bfl_link_jvp_single, a1_opt=bfl_link_analytic,
            a1_orig=None, primal_single=bfl_link_single,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            reps=args.reps, budget=40.0, max_single=40.0,
        )

        # 2) 整场圆柱 BFL 边界算子 action（匹配 examples/adnum_c13.py）
        phys_checks = {}
        for N in args.grid_sizes:
            op_cpu, f_base, s_cpu, w_base = make_circle_cpu(N, BFLLinearization, equilibrium)
            g = torch.Generator(device="cpu").manual_seed(42)
            b_cpu = f_base + 0.001 * torch.randn(f_base.shape, dtype=torch.float64, generator=g)
            a_cpu = stream(b_cpu)
            w_cpu = w_base + 0.001 * torch.randn(w_base.shape, dtype=torch.float64, generator=g)
            args_cpu = (a_cpu, b_cpu, s_cpu, w_cpu)
            dirs_cpu = tuple(0.01 * torch.randn(x.shape, dtype=torch.float64, generator=g) for x in args_cpu)

            with torch.no_grad():
                ref_val = op_cpu.value(*args_cpu)
                orig_ibb = interpolated_bounce_back_2d(a_cpu, b_cpu, s_cpu, op_cpu.solid, wall_velocity=w_cpu)
                val_vs_ibb = ab.rel_err(ref_val, orig_ibb)
                ref_act = op_cpu.action(*args_cpu, *dirs_cpu, backend="analytic")
            n_cuts = len(op_cpu.target)
            slabel = f"N={N}(cuts={n_cuts})"
            phys_checks[f"bfl_value_vs_ibb_N{N}"] = val_vs_ibb
            # 验证薄适配器与原仓解析一致
            p_cpu = make_dev_bfl(op_cpu, torch.device("cpu"), torch.float64)
            opt_check = dev_bfl_action_analytic(*args_cpu, *dirs_cpu, p_cpu[1], p_cpu[2], p_cpu[3], p_cpu[4], p_cpu[5], p_cpu[6], p_cpu[9])
            chk_act = ab.rel_err(opt_check, ref_act)
            rec.meta.setdefault("ref_check", {})[f"{CASE}:field_jvp:{slabel}"] = {
                "a1_opt_vs_a1_orig": chk_act,
                "value_vs_ibb": val_vs_ibb,
            }
            ab.log(f"ref-check {CASE} field_jvp {slabel}: a1_opt_vs_a1_orig={chk_act:.2e}, value_vs_ibb={val_vs_ibb:.2e}")

            for dname in ([] if args.paired_out else args.devices):
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    a_d, b_d, s_d, w_d = ab.to_dev(args_cpu, dev, dt)
                    da_d, db_d, ds_d, dw_d = ab.to_dev(dirs_cpu, dev, dt)
                    _, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, _, _, w_wall = make_dev_bfl(op_cpu, dev, dt)

                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A0", cls="primal",
                        fn=lambda: dev_bfl_value(a_d, b_d, s_d, w_d, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall),
                        ref=ref_val, reps=args.reps, budget=30.0,
                    )
                    # 原仓 op.action 强制 CPU FP64，CUDA/FP32 直接调用由 harness 如实识别为 UNSUPPORTED
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A1-orig", cls="analytic",
                        fn=lambda: op_cpu.action(a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d, backend="analytic"),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A1-opt", cls="analytic",
                        fn=lambda: dev_bfl_action_analytic(
                            a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d,
                            x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    fd_h = 1e-6 if dt == torch.float64 else 1e-4

                    def field_fd():
                        vp = dev_bfl_value(a_d + fd_h * da_d, b_d + fd_h * db_d, s_d + fd_h * ds_d, w_d + fd_h * dw_d,
                                           x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)
                        vm = dev_bfl_value(a_d - fd_h * da_d, b_d - fd_h * db_d, s_d - fd_h * ds_d, w_d - fd_h * dw_d,
                                           x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)
                        return (vp - vm) / (2.0 * fd_h)

                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A2", cls="fd",
                        fn=field_fd, ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A4-orig", cls="ad",
                        fn=lambda: op_cpu.action(a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d, backend="ad"),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )

                    def field_ad(a_, b_, s_, w_, da_, db_, ds_, dw_,
                                 x_=x_d, y_=y_d, bh_=behind_d, tg_=target_d, ifi_=idx_fi, ifd_=idx_fd, ww_=w_wall):
                        def val_fn(aa, bb, ss, ww):
                            return dev_bfl_value(aa, bb, ss, ww, x_, y_, bh_, tg_, ifi_, ifd_, ww_)
                        return torch.func.jvp(val_fn, (a_, b_, s_, w_), (da_, db_, ds_, dw_))[1]

                    ab.record_method(
                        rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=N * N, method="A4", cls="ad",
                        fn=lambda: field_ad(a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d),
                        ref=ref_act, reps=args.reps, budget=30.0,
                    )
                    if dev.type == "cuda":
                        c_act, lab, c_s, first = comp.get(
                            (dt_name, "field_bfl_jvp"),
                            [("compile(jvp(dev_bfl_value))", field_ad, "outer")],
                            (a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d,
                             x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall),
                            cdev,
                        )
                        if c_act is not None:
                            ab.record_method(
                                rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=N * N, method="A5", cls="ad",
                                fn=lambda c_act=c_act: c_act(
                                    a_d, b_d, s_d, w_d, da_d, db_d, ds_d, dw_d,
                                    x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall),
                                ref=ref_act, reps=args.reps, budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="field_jvp", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=N * N, method="A5",
                                note="torch.compile failed for field_jvp A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

            # 3) 12 步碰撞-迁移-BFL 轨迹灵敏度（与 examples/adnum_c13.py 同物理设置）
            steps = args.rollout_steps
            tau = 0.8
            dir_roll_cpu = (torch.zeros_like(f_base), -torch.ones_like(s_cpu), torch.zeros_like(w_base))
            with torch.no_grad():
                ref_rf, ref_rdf = rollout(op_cpu, f_base, s_cpu, w_base, steps, tau=tau,
                                          backend="analytic", direction=dir_roll_cpu)
            ndof = 9 * N * N
            rlabel = f"N={N}(dof={ndof})"

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    f0 = f_base.to(device=dev, dtype=dt)
                    s0 = s_cpu.to(device=dev, dtype=dt)
                    w0 = w_base.to(device=dev, dtype=dt)
                    df0, ds0, dw0 = ab.to_dev(dir_roll_cpu, dev, dt)
                    solid_d, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, c_full, w_exact, w_wall = make_dev_bfl(
                        op_cpu, dev, dt
                    )

                    def step_primal_dev(q, dist, wall):
                        post = dev_collision(q, solid_d, c_full, w_exact, tau)
                        return dev_bfl_value(dev_stream(post), post, dist, wall,
                                             x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)

                    def run_primal():
                        q = f0
                        for _ in range(steps):
                            q = step_primal_dev(q, s0, w0)
                        return q

                    def run_a1_opt():
                        q, dq = f0, df0
                        for _ in range(steps):
                            post = dev_collision(q, solid_d, c_full, w_exact, tau)
                            dpost = dev_collision_action(q, dq, solid_d, c_full, w_exact, tau)
                            a_s, da_s = dev_stream(post), dev_stream(dpost)
                            dq = dev_bfl_action_analytic(
                                a_s, post, s0, w0, da_s, dpost, ds0, dw0,
                                x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)
                            q = dev_bfl_value(a_s, post, s0, w0,
                                              x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)
                        return q, dq

                    def run_fd():
                        h = 1e-5 if dt == torch.float64 else 1e-4
                        qp, qm, qc = f0 + h * df0, f0 - h * df0, f0
                        sp, sm = s0 + h * ds0, s0 - h * ds0
                        wp, wm = w0 + h * dw0, w0 - h * dw0
                        for _ in range(steps):
                            qp = step_primal_dev(qp, sp, wp)
                            qm = step_primal_dev(qm, sm, wm)
                            qc = step_primal_dev(qc, s0, w0)
                        return qc, (qp - qm) / (2.0 * h)

                    def step_jvp_dev(q, dq, dist, ddist, wall, dwall,
                                     sol_=solid_d, x_=x_d, y_=y_d, bh_=behind_d, tg_=target_d,
                                     ifi_=idx_fi, ifd_=idx_fd, cf_=c_full, we_=w_exact, ww_=w_wall):
                        def _st(qq, ss, ww):
                            post = dev_collision(qq, sol_, cf_, we_, tau)
                            return dev_bfl_value(dev_stream(post), post, ss, ww, x_, y_, bh_, tg_, ifi_, ifd_, ww_)
                        return torch.func.jvp(_st, (q, dist, wall), (dq, ddist, dwall))

                    def run_a4():
                        q, dq = f0, df0
                        for _ in range(steps):
                            q, dq = step_jvp_dev(q, dq, s0, ds0, w0, dw0)
                        return q, dq

                    if args.paired_out:
                        def analytic(q, dq, dist, ddist, wall, dwall):
                            post = dev_collision(q, solid_d, c_full, w_exact, tau)
                            dpost = dev_collision_action(q, dq, solid_d, c_full, w_exact, tau)
                            a, da = dev_stream(post), dev_stream(dpost)
                            geo = (x_d, y_d, behind_d, target_d, idx_fi, idx_fd, w_wall)
                            return (dev_bfl_value(a, post, dist, wall, *geo),
                                    dev_bfl_action_analytic(a, post, dist, wall, da, dpost, ddist, dwall, *geo))

                        def integrate(kernel):
                            q, dq = f0, df0
                            for _ in range(steps):
                                q, dq = kernel(q, dq, s0, ds0, w0, dw0)
                            return q, dq

                        matched_paths.compare(
                            args, CASE, SRC_DIR, SHA12, rlabel, analytic, step_jvp_dev,
                            integrate, (ref_rf, ref_rdf),
                            dict(steps=steps, fixed_topology=True, cuts=n_cuts, field_error=chk_act,
                                 ibb_error=val_vs_ibb, mass_change=float((ref_rf - f_base).sum())),
                        )
                        continue

                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A0", cls="primal",
                        fn=run_primal, ref=ref_rf, reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps primal collide-stream-BFL",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A1-orig", cls="analytic",
                        fn=lambda: rollout(op_cpu, f0, s0, w0, steps, tau=tau, backend="analytic", direction=(df0, ds0, dw0)),
                        ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A1-opt", cls="analytic",
                        fn=run_a1_opt, ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps device analytic BFL rollout",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A2", cls="fd",
                        fn=run_fd, ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps central FD",
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A4-orig", cls="ad",
                        fn=lambda: rollout(op_cpu, f0, s0, w0, steps, tau=tau, backend="ad", direction=(df0, ds0, dw0)),
                        ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                        size_label=rlabel, size=ndof, method="A4", cls="ad",
                        fn=run_a4, ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                        extra_note=f"{steps} steps device jvp(step)",
                    )
                    if dev.type == "cuda":
                        c_step, lab, c_s, first = comp.get(
                            (dt_name, "rollout_bfl_step_jvp"),
                            [("compile(jvp(bfl_step))", step_jvp_dev, "outer")],
                            (f0, df0, s0, ds0, w0, dw0,
                             solid_d, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, c_full, w_exact, w_wall),
                            cdev,
                        )
                        if c_step is not None:
                            def run_a5(c_step=c_step):
                                q, dq = f0, df0
                                for _ in range(steps):
                                    q, dq = c_step(
                                        q, dq, s0, ds0, w0, dw0,
                                        solid_d, x_d, y_d, behind_d, target_d, idx_fi, idx_fd, c_full, w_exact, w_wall)
                                return q, dq

                            ab.record_method(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=rlabel, size=ndof, method="A5", cls="ad",
                                fn=run_a5, ref=(ref_rf, ref_rdf), reps=min(args.reps, 7), budget=30.0,
                                compile_s=c_s if first else None, extra_note=f"A5={lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="rollout", dev=dev, dt_name=dt_name,
                                size_label=rlabel, size=ndof, method="A5",
                                note="torch.compile failed for rollout A5 (see compile_failures)",
                            )
                ab.clear_mem(dev)

        rec.meta["physics_check"] = phys_checks

    if args.paired_out:
        return matched_paths.finish(args)

    repro = f"python scripts/run_c13.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="D2Q9 BFL Cut-Cell Boundary Linearization & Rollout",
        notes=(
            "- `local_jvp`：`size=B` 为独立切割连杆样本数，输入状态 `(fi, fd, fs, sf, ss, wall_proj)` 覆盖 `q<0.5` 与 `q>0.5` 两支（避开 `q=0.05/0.5/0.95` 折点），"
            "同时评测矩阵无关 `A4`（`vmap(jvp)`）、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；\n"
            "- `field_jvp`：`size=N^2` 为圆柱切割网格格点数（`N=16/32/64/128`，与 `examples/adnum_c13.py` 一致）；"
            "原仓 `BFLLinearization.action` / `rollout` 按设计要求 CPU FP64，CUDA 与 FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；\n"
            "- 薄设备端适配器说明（`A1-opt`/`A4`/`A5`）：把 `BFLLinearization` 预计算的 CPU 索引张量 `(solid, x, y, i, d, behind, target)` 与 `D2Q9 C/W` 搬移至目标设备，"
            "去除每步主机同步校检（`isfinite` 与 SDF 拓扑校验），并沿用与原仓 `BFLLinearization._value`/`action`/`collision_action` 完全一致的代数公式；"
            "已在 CPU FP64 上核验薄适配器与原仓 `op.action` 相对误差及 `op.value` 对 `interpolated_bounce_back_2d` 误差；\n"
            "- `rollout`：`size=9*N^2` 为 12 步碰撞-迁移-BFL 固定拓扑轨迹灵敏度（`direction=(0, -1, 0)`，`tau=0.8`）；FP32 组单列，不替代 FP64 验收。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
