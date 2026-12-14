"""C18: Rankine 附加质量形状方向导数 (TensorBEM #1356, sha 1f3e7cd75ddf).

两层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_jvp / local_jvp_scalar：椭球网格 s=0 (20 面元, 12 顶点, quadrature_order=6)
     附加质量 m_00(V) 的批量方向导数 dm_00/dV · d（B=方向批量），以及标量目标 m_00(V)
     自身与反向全顶点形状梯度 ∇_V m_00(V) 的正反向开销比；
  2) solver：沿用 examples/adnum_c18.py 网格细化阶梯 s=0, 1, 2（20 / 80 / 320 面元，
     quadrature_order=6）完整 BEM 稠密组装 + 线性求解 + 形状方向导数。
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

CASE = "C18"
REPO = "TensorBEM"
SHA12 = "1f3e7cd75ddf"
SRC_DIR = f"{REPO}-{SHA12}"
ELLIPSOID_SCALE = np.array([1.6, 1.0, 0.7], dtype=np.float64)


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


def build_ellipsoid(s, icosphere, TriangleMesh):
    """沿用 examples/adnum_c18.py case(s)：缩放 [1.6, 1.0, 0.7] 椭球与 seed=42 方向扰动。"""
    m = icosphere(s)
    mesh = TriangleMesh(m.vertices * ELLIPSOID_SCALE, m.faces)
    d_np = np.random.default_rng(42).normal(size=mesh.vertices.shape) * 0.1
    return mesh, d_np


def make_bem_pack(mesh, order, dev, dt, unit_triangle_rule, line_rule, block_rows):
    xi, eta, w = unit_triangle_rule(order)
    t, wt = line_rule(order)
    shape_np = np.stack((1.0 - xi - eta, xi, eta), axis=1)
    n_panels = len(mesh.faces)
    return {
        "faces": torch.tensor(mesh.faces, dtype=torch.long, device=dev),
        "n_panels": n_panels,
        "shape": torch.tensor(np.array(shape_np, copy=True), dtype=dt, device=dev),
        "w4pi": torch.tensor(np.array(w, copy=True) / (4.0 * math.pi), dtype=dt, device=dev),
        "t": torch.tensor(np.array(t, copy=True), dtype=dt, device=dev),
        "wt": torch.tensor(np.array(wt, copy=True), dtype=dt, device=dev),
        "ids": torch.arange(n_panels, device=dev),
        "eye": torch.eye(n_panels, dtype=dt, device=dev),
        "block_rows": min(block_rows, n_panels),
    }


def _bem_geometry(v, f, shape, direction=None):
    a = v[..., f, :]  # (..., P, 3, 3)
    e = a[..., 1, :] - a[..., 0, :]
    g = a[..., 2, :] - a[..., 0, :]
    cross = torch.linalg.cross(e, g, dim=-1)
    size = torch.linalg.vector_norm(cross, dim=-1)
    normal = cross / size.unsqueeze(-1)
    center = a.mean(dim=-2)
    points = torch.einsum("qk,...pkd->...pqd", shape, a)
    if direction is None:
        return a, size, normal, center, points
    da = direction[..., f, :]
    dcross = (
        torch.linalg.cross(da[..., 1, :] - da[..., 0, :], g, dim=-1)
        + torch.linalg.cross(e, da[..., 2, :] - da[..., 0, :], dim=-1)
    )
    ds = (normal * dcross).sum(dim=-1)
    dn = (dcross - normal * ds.unsqueeze(-1)) / size.unsqueeze(-1)
    dcenter = da.mean(dim=-2)
    dpoints = torch.einsum("qk,...pkd->...pqd", shape, da)
    return (a, size, normal, center, points), (da, ds, dn, dcenter, dpoints)


def _bem_self(a, t, wt, da=None):
    ctr = a.mean(dim=-2, keepdim=True)
    x = a[..., [1, 2, 0], :] - ctr
    y = a[..., [2, 0, 1], :] - ctr
    cross = torch.linalg.cross(x, y, dim=-1)
    size = torch.linalg.vector_norm(cross, dim=-1)
    t_b = t.view(1, 1, -1, 1)
    r = (1.0 - t_b) * x.unsqueeze(-2) + t_b * y.unsqueeze(-2)
    length = torch.linalg.vector_norm(r, dim=-1)
    integral = (wt / length).sum(dim=-1)
    val = (size * integral).sum(dim=-1) / (4.0 * math.pi)
    if da is None:
        return val
    dctr = da.mean(dim=-2, keepdim=True)
    dx = da[..., [1, 2, 0], :] - dctr
    dy = da[..., [2, 0, 1], :] - dctr
    dc = torch.linalg.cross(dx, y, dim=-1) + torch.linalg.cross(x, dy, dim=-1)
    ds = (cross * dc).sum(dim=-1) / size
    dr = (1.0 - t_b) * dx.unsqueeze(-2) + t_b * dy.unsqueeze(-2)
    di = (-wt * (r * dr).sum(dim=-1) / (length * length * length)).sum(dim=-1)
    return val, (ds * integral + size * di).sum(dim=-1) / (4.0 * math.pi)


def _bem_operators(v, pack, direction=None):
    f = pack["faces"]
    shape, w4pi, t, wt = pack["shape"], pack["w4pi"], pack["t"], pack["wt"]
    geo = _bem_geometry(v, f, shape, direction)
    if direction is None:
        a, size, n, c, p = geo
        ss = _bem_self(a, t, wt)
    else:
        (a, size, n, c, p), (da, ds, dn, dc, dp) = geo
        ss, dss = _bem_self(a, t, wt, da)

    panels = pack["n_panels"]
    ids = pack["ids"]
    br = pack["block_rows"]
    S_blocks, D_blocks, dS_blocks, dD_blocks = [], [], [], []
    for start in range(0, panels, br):
        end = min(start + br, panels)
        diag = ids[start:end, None] == ids[None, :]
        r = c[..., start:end, None, None, :] - p[..., None, :, :, :]
        r = torch.where(diag[..., None, None], torch.ones_like(r), r)
        inv = torch.reciprocal(torch.linalg.vector_norm(r, dim=-1))
        inv3 = inv * inv * inv
        dot = (r * n[..., None, :, None, :]).sum(dim=-1)
        s0 = (w4pi * inv).sum(dim=-1)
        d0 = (w4pi * dot * inv3).sum(dim=-1)
        S_blocks.append(torch.where(diag, ss[..., None, :], size[..., None, :] * s0))
        D_blocks.append(torch.where(diag, torch.zeros_like(d0), size[..., None, :] * d0))
        if direction is not None:
            dr = dc[..., start:end, None, None, :] - dp[..., None, :, :, :]
            dr = torch.where(diag[..., None, None], torch.zeros_like(dr), dr)
            radial = (r * dr).sum(dim=-1)
            ddot = (r * dn[..., None, :, None, :] + dr * n[..., None, :, None, :]).sum(dim=-1)
            inv5 = inv3 * inv * inv
            ds0 = (-w4pi * radial * inv3).sum(dim=-1)
            dd0 = (w4pi * (ddot * inv3 - 3.0 * dot * radial * inv5)).sum(dim=-1)
            dS_blocks.append(torch.where(diag, dss[..., None, :], ds[..., None, :] * s0 + size[..., None, :] * ds0))
            dD_blocks.append(torch.where(diag, torch.zeros_like(dd0), ds[..., None, :] * d0 + size[..., None, :] * dd0))

    S = torch.cat(S_blocks, dim=-2)
    D = torch.cat(D_blocks, dim=-2)
    out = (S, D, n, 0.5 * size)
    if direction is None:
        return out
    return out, (torch.cat(dS_blocks, dim=-2), torch.cat(dD_blocks, dim=-2), dn, 0.5 * ds)


def bem_value_opt(v, pack, mode=0, density=1.0):
    """设备无关附加质量标量 m_{mode,mode}(v)，支持 (V,3) 或 (B,V,3)，零主机同步。"""
    S, D, n, area = _bem_operators(v, pack)
    m = n[..., mode]
    M = 0.5 * pack["eye"] - D
    rhs = -torch.matmul(S, m.unsqueeze(-1))
    phi = torch.linalg.solve(M, rhs).squeeze(-1)
    return ((-density * m * area) * phi).sum(dim=-1)


def bem_analytic_opt(v, direction, pack, mode=0, density=1.0):
    """充分优化的解析形状方向导数：复用单次 LU 分解同时求解 phi 与 dphi，全批量零主机同步。"""
    (S, D, n, area), (dS, dD, dn, darea) = _bem_operators(v, pack, direction)
    m = n[..., mode]
    dm = dn[..., mode]
    M = 0.5 * pack["eye"] - D
    lu, piv = torch.linalg.lu_factor(M)
    rhs_phi = -torch.matmul(S, m.unsqueeze(-1))
    phi = torch.linalg.lu_solve(lu, piv, rhs_phi).squeeze(-1)
    rhs_dphi = (
        -torch.matmul(dS, m.unsqueeze(-1))
        - torch.matmul(S, dm.unsqueeze(-1))
        + torch.matmul(dD, phi.unsqueeze(-1))
    )
    dphi = torch.linalg.lu_solve(lu, piv, rhs_dphi).squeeze(-1)
    w = -density * m * area
    dw = -density * (dm * area + m * darea)
    return (dw * phi + w * dphi).sum(dim=-1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=[4, 16, 64, 256, 1024])
    p.add_argument("--jvp-subdiv", type=int, default=0)
    p.add_argument("--subdivisions", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--quadrature-order", type=int, default=6)
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensorbem.geometry3d import TriangleMesh, icosphere  # noqa: E402
    from tensorbem.shape_directional_ad import added_mass_directional  # noqa: E402
    from tensorbem.shape_gradient import line_rule, unit_triangle_rule  # noqa: E402

    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 1356,
        "title": "Rankine BEM Added-Mass Shape Directional Derivative",
        "threads": n_threads, "sizes": args.sizes, "jvp_subdiv": args.jvp_subdiv,
        "subdivisions": args.subdivisions, "quadrature_order": args.quadrature_order,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    # 1) 构造 local_jvp 所用基准椭球网格（默认 s=0: 20 面元, 12 顶点）
    mesh_jvp, _ = build_ellipsoid(args.jvp_subdiv, icosphere, TriangleMesh)
    v_base_jvp = torch.tensor(mesh_jvp.vertices, dtype=torch.float64)
    faces_jvp_np = mesh_jvp.faces
    jvp_packs = {
        ("cpu", torch.float64): make_bem_pack(
            mesh_jvp, args.quadrature_order, torch.device("cpu"), torch.float64,
            unit_triangle_rule, line_rule, block_rows=32,
        )
    }
    for dname in args.devices:
        dev = ab.dev_of(dname)
        if dev.type == "cuda" and not torch.cuda.is_available():
            continue
        for dt in dtypes:
            jvp_packs[(dev.type, dt)] = make_bem_pack(
                mesh_jvp, args.quadrature_order, dev, dt,
                unit_triangle_rule, line_rule, block_rows=32,
            )

    def get_jvp_pack(t):
        return jvp_packs[(t.device.type, t.dtype)]

    def sample_jvp(B, dtype, dev, seed):
        gen = torch.Generator(device="cpu").manual_seed(seed)
        d = torch.randn((B,) + tuple(v_base_jvp.shape), generator=gen, dtype=torch.float64) * 0.1
        v_b = v_base_jvp.unsqueeze(0) + 0.02 * d
        return v_b.to(device=dev, dtype=dtype), d.to(device=dev, dtype=dtype)

    # bench_jvp 要求 primal_batch 输出 ndim >= 2，因此标量附加质量统一以尾维 (..., 1) 返回
    def primal_batch(V):
        return bem_value_opt(V, get_jvp_pack(V)).unsqueeze(-1)

    def primal_single(v1):
        return bem_value_opt(v1, get_jvp_pack(v1)).unsqueeze(-1)

    def jvp_single(v1, d1):
        return torch.func.jvp(primal_single, (v1,), (d1,))[1]

    def a1_opt(V, D):
        return bem_analytic_opt(V, D, get_jvp_pack(V)).unsqueeze(-1)

    def a1_orig(V, D):
        if V.dtype != torch.float64:
            raise ValueError("repo added_mass_directional hardcodes FP64 only")
        vals = []
        v_cpu = V.detach().cpu().numpy()
        d_cpu = D.detach().cpu().numpy()
        for b in range(V.shape[0]):
            mb = TriangleMesh(v_cpu[b], faces_jvp_np)
            _, g = added_mass_directional(
                mb, d_cpu[b], dof=0, density=1.0,
                quadrature_order=args.quadrature_order, backend="analytic", device=V.device,
            )
            vals.append(g)
        return torch.tensor(vals, dtype=V.dtype, device=V.device).unsqueeze(-1)

    def scalar_added_mass(V):
        return bem_value_opt(V, get_jvp_pack(V))

    comp = ab.CompileCache(rec)

    with _safe_gpu_lock(args.devices):
        # 1) 局部方向导数层 A0–A5 + 标量附加质量全顶点形状梯度（A0g vs A4g-rev vs A5g-rev）
        ab.bench_jvp(
            rec, case=CASE, sample=sample_jvp,
            primal_batch=primal_batch, primal_single=primal_single,
            jvp_single=jvp_single, a1_opt=a1_opt, a1_orig=a1_orig,
            scalar_fn=scalar_added_mass, scalar_grad_analytic=None,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_jvp", size_prefix=f"s{args.jvp_subdiv}_B=", seed=42, reps=args.reps,
            a3_max_full_B=64,
        )

        # 2) 完整层：网格细化阶梯 s=0, 1, 2 (20 / 80 / 320 面元) 单网格完整 BEM 求解与形状方向导数
        for s in args.subdivisions:
            mesh, d_np = build_ellipsoid(s, icosphere, TriangleMesh)
            n_panels = mesh.panel_count
            slabel = f"s={s}(P={n_panels},V={len(mesh.vertices)})"

            ref_val, ref_der = added_mass_directional(
                mesh, d_np, dof=0, density=1.0,
                quadrature_order=args.quadrature_order, backend="analytic", device="cpu",
            )
            ref_val_t = torch.tensor([ref_val], dtype=torch.float64)
            ref_der_t = torch.tensor([ref_der], dtype=torch.float64)

            pack_cpu64 = make_bem_pack(
                mesh, args.quadrature_order, torch.device("cpu"), torch.float64,
                unit_triangle_rule, line_rule, block_rows=32,
            )
            v0_64 = torch.tensor(mesh.vertices, dtype=torch.float64)
            d0_64 = torch.tensor(d_np, dtype=torch.float64)
            opt_val = bem_value_opt(v0_64, pack_cpu64).unsqueeze(0)
            opt_der = bem_analytic_opt(v0_64, d0_64, pack_cpu64).unsqueeze(0)
            rec.meta.setdefault("ref_check", {})[f"{CASE}:solver:{slabel}"] = {
                "a0_vs_repo_val": ab.rel_err(opt_val, ref_val_t),
                "a1_opt_vs_a1_orig": ab.rel_err(opt_der, ref_der_t),
            }

            for dname in args.devices:
                dev = ab.dev_of(dname)
                if dev.type == "cuda" and not torch.cuda.is_available():
                    continue
                for dt in dtypes:
                    dt_name = ab.DT_NAME[dt]
                    br = 32 if dev.type == "cpu" else 64
                    pack = make_bem_pack(
                        mesh, args.quadrature_order, dev, dt,
                        unit_triangle_rule, line_rule, block_rows=br,
                    )
                    v0 = v0_64.to(device=dev, dtype=dt)
                    d0 = d0_64.to(device=dev, dtype=dt)
                    fd_h = 1e-5 if dt == torch.float64 else 2e-3
                    fp32_note = "FP32 fd_step=2e-3 (fp64=1e-5); repo A1-orig/A3-orig hardcodes FP64" if dt == torch.float32 else None

                    def repo_call(backend, dev_c=dev, dt_c=dt):
                        if dt_c != torch.float64:
                            raise ValueError("repo added_mass_directional hardcodes FP64 only")
                        _, g = added_mass_directional(
                            mesh, d_np, dof=0, density=1.0,
                            quadrature_order=args.quadrature_order, backend=backend, device=dev_c,
                        )
                        return torch.tensor([g], dtype=dt_c, device=dev_c)

                    def fn_a0(v_in=v0, pk=pack):
                        return bem_value_opt(v_in, pk).unsqueeze(0)

                    def fn_a1_opt(v_in=v0, d_in=d0, pk=pack):
                        return bem_analytic_opt(v_in, d_in, pk).unsqueeze(0)

                    def fn_a2(v_in=v0, d_in=d0, pk=pack, h=fd_h):
                        return ((bem_value_opt(v_in + h * d_in, pk) - bem_value_opt(v_in - h * d_in, pk)) / (2.0 * h)).unsqueeze(0)

                    def fn_a4_jvp(v_in=v0, d_in=d0, pk=pack):
                        return torch.func.jvp(lambda z: bem_value_opt(z, pk), (v_in,), (d_in,))[1].unsqueeze(0)

                    def fn_a4_rev(v_in=v0, d_in=d0, pk=pack):
                        g_full = torch.func.grad(lambda z: bem_value_opt(z, pk))(v_in)
                        return (g_full * d_in).sum().unsqueeze(0)

                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A0", cls="primal",
                        fn=fn_a0, ref=ref_val_t, reps=min(args.reps, 7), budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A1-orig", cls="analytic",
                        fn=lambda: repo_call("analytic"), ref=ref_der_t,
                        reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A1-opt", cls="analytic",
                        fn=fn_a1_opt, ref=ref_der_t, reps=min(args.reps, 7), budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A2", cls="fd",
                        fn=fn_a2, ref=ref_der_t, reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A3-orig", cls="ad",
                        fn=lambda: repo_call("ad"), ref=ref_der_t,
                        reps=min(args.reps, 7), budget=30.0, extra_note=fp32_note,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A4", cls="ad",
                        fn=fn_a4_jvp, ref=ref_der_t, reps=min(args.reps, 7), budget=30.0,
                    )
                    ab.record_method(
                        rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                        size_label=slabel, size=n_panels, method="A4-rev", cls="ad",
                        fn=fn_a4_rev, ref=ref_der_t, reps=min(args.reps, 7), budget=30.0,
                        extra_note="full vertex grad(m_00) · d",
                    )

                    if dev.type == "cuda":
                        a1_c, _, c1, rec1 = comp.get(
                            (dev.type, dt_name, f"solver_s{s}_a1c"),
                            [("torch.compile(bem_analytic_opt)", lambda x, y, pk=pack: bem_analytic_opt(x, y, pk).unsqueeze(0), "outer")],
                            (v0, d0), dev,
                        )
                        if a1_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_panels, method="A1-opt-c", cls="analytic",
                                fn=lambda fn=a1_c, x=v0, y=d0: fn(x, y), ref=ref_der_t,
                                reps=min(args.reps, 7), budget=30.0, compile_s=c1 if rec1 else None,
                                extra_note="torch.compile(A1-opt)",
                            )
                        a5_c, a5_lab, c5, rec5 = comp.get(
                            (dev.type, dt_name, f"solver_s{s}_a5"),
                            [
                                ("torch.compile(jvp(bem_value_opt))", lambda x, y, pk=pack: torch.func.jvp(lambda z: bem_value_opt(z, pk), (x,), (y,))[1].unsqueeze(0), "outer"),
                                ("torch.compile(grad(bem_value_opt)·d)", lambda x, y, pk=pack: (torch.func.grad(lambda z: bem_value_opt(z, pk))(x) * y).sum().unsqueeze(0), "outer"),
                            ],
                            (v0, d0), dev,
                        )
                        if a5_c is not None:
                            ab.record_method(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_panels, method="A5", cls="ad",
                                fn=lambda fn=a5_c, x=v0, y=d0: fn(x, y), ref=ref_der_t,
                                reps=min(args.reps, 7), budget=30.0, compile_s=c5 if rec5 else None,
                                extra_note=f"A5={a5_lab}",
                            )
                        else:
                            ab.record_unsupported(
                                rec, case=CASE, kind="solver", dev=dev, dt_name=dt_name,
                                size_label=slabel, size=n_panels, method="A5",
                                note="torch.compile(jvp/grad) failed for BEM solver (see compile_failures)",
                            )
                    del v0, d0
                    ab.clear_mem(dev)

    repro = f"python scripts/run_c18.py --out results/{CASE}"
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Rankine BEM Added-Mass Shape Directional Derivative (TensorBEM)",
        notes=(
            f"- `local_jvp`（固定椭球网格 `s={args.jvp_subdiv}`，`{mesh_jvp.panel_count}` 面元 / `{len(mesh_jvp.vertices)}` 顶点，`quadrature_order={args.quadrature_order}`，size=`s{args.jvp_subdiv}_B=` 方向批量，默认 4..1024）：`A1-orig` 逐方向调用原仓 `added_mass_directional(..., backend='analytic')`（含 `TriangleMesh` 校验、主机同步及两次独立 `linalg.solve`，且硬编码 FP64，故 FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零主机同步全批量解析实现，对同一系统矩阵 `M = 0.5I - D` 仅做一次 `lu_factor` 并复用求解 `phi` 与 `dphi`；`A3/A4/A5` 为前向 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为通过 `jacrev` 求完整顶点形状梯度再与方向点乘。\n"
            "- `local_jvp_scalar`：自然标量输出即附加质量 `m_00(V)` 自身，`A4g-rev`/`A5g-rev` 一次反向传播即得全部 `3V` 顶点形状梯度（原仓未提供手工全顶点解析梯度，故不设 `A1g-opt`）。\n"
            f"- `solver`（size=`s=` 网格细化档位，默认 `0, 1, 2`，对应 `20 / 80 / 320` 面元、`quadrature_order={args.quadrature_order}`）：对比 `A0`、`A1-orig`（原仓 `backend='analytic'`，FP64 可跑 CPU/CUDA，FP32 UNSUPPORTED）、`A1-opt`（LU 复用零同步）、`A1-opt-c`、`A2`（中心差分，FP64 `h=1e-5` / FP32 `h=2e-3`）、`A3-orig`（原仓 `backend='ad'`）、`A4`（无同步 `jvp`）、`A4-rev`（反向全顶点梯度点乘 `d`）与 `A5`。\n"
            "- 已知边界：高阶 Gauss 求积与小规模 `20×20`~`320×320` 稠密 LU 求解在单网格 `s=0/1` 下 GPU 并发不足，批量 `local_jvp` 与 `s=2` 才逐步释放 GPU 并行度。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
