"""C15: 键断裂事件灵敏度 (TensorDEM #1933, sha aaab03322b07).

两层对照（统一接口，CPU vs CUDA（同机），FP64 主线 + FP32 独立组）：
  1) local_op / local_op_scalar：闭式事件流响应 (x(T), v(T), E_rel, tau) 的 4×3 参数灵敏度雅可比，
     及终态位移 x(T) 标量目标的一阶正反向开销比；
  2) solver：隐式 Newton 事件时间求根 g(tau; p) = (v/w)sin(w*tau) - L0*eps = 0 + 事后滑行全流程
     （隐函数定理 IFT 解析灵敏度 vs 展开 Newton 迭代的可微 AD vs 中心差分，按 B 规模档位对照），
     并在 meta/notes 中如实记录原仓 frozen-event 与离散 sampled 负对照误差。
"""
import argparse
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402
import torch  # noqa: E402

CASE = "C15"
REPO = "TensorDEM"
SHA12 = "aaab03322b07"
SRC_DIR = f"{REPO}-{SHA12}"

# 沿用 BondEventModel 默认物理参数
REDUCED_MASS = 0.5
REST_LENGTH = 1.0
FINAL_TIME = 0.45
NEWTON_ITERS = 8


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


def make_bond_sample(B, dtype, dev, seed):
    """沿用 examples/adnum_c15.py case(n)：seed=42，奇偶交错分布于断裂 (ratio∈[0.25,0.70]) 与完整 (ratio∈[1.25,1.70]) 分支。"""
    gen = torch.Generator(device="cpu").manual_seed(seed)
    k = 6.0 + 4.0 * torch.rand(B, generator=gen, dtype=torch.float64)
    v = 0.6 + 0.4 * torch.rand(B, generator=gen, dtype=torch.float64)
    w = torch.sqrt(k / REDUCED_MASS)
    peak = (v / w) * torch.sin(torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi))
    ratio = 0.25 + 0.45 * torch.rand(B, generator=gen, dtype=torch.float64)
    ratio[1::2] = ratio[1::2] + 1.0
    p = torch.stack((k, ratio * peak / REST_LENGTH, v), dim=1).to(device=dev, dtype=dtype)
    return (p,)


def bond_response_opt(p):
    """无 _check 主机同步的闭式键事件响应 (x(T), v(T), E_rel, tau)，支持任意 leading batch 及 CPU/CUDA/FP64/FP32。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    wt_clamped = torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi)
    peak = (v / w) * torch.sin(wt_clamped)
    active = s < peak
    half = torch.full_like(k, 0.5)
    ratio = torch.where(active, (w * s) / v, half)
    tau = torch.where(active, torch.asin(ratio) / w, torch.full_like(k, FINAL_TIME))
    xb = (v / w) * torch.sin(w * tau)
    vb = v * torch.cos(w * tau)
    x = xb + vb * (FINAL_TIME - tau)
    release = torch.where(active, 0.5 * k * xb.square(), torch.zeros_like(k))
    return torch.stack((x, vb, release, tau), dim=-1)


def bond_scalar_x(p):
    """自然物理标量目标：终态位移 x(T)（含事件时间 tau 隐式依赖，不构造冗余输出列）。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    wt_clamped = torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi)
    peak = (v / w) * torch.sin(wt_clamped)
    active = s < peak
    half = torch.full_like(k, 0.5)
    ratio = torch.where(active, (w * s) / v, half)
    tau = torch.where(active, torch.asin(ratio) / w, torch.full_like(k, FINAL_TIME))
    xb = (v / w) * torch.sin(w * tau)
    vb = v * torch.cos(w * tau)
    return xb + vb * (FINAL_TIME - tau)


def bond_scalar_x_grad_opt(p):
    """终态位移 x(T) 的直接解析梯度 ∂x(T)/∂(k, eps, v)（不组装完整 4×3 雅可比）。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    peak = (v / w) * torch.sin(torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi))
    active = s < peak
    z = torch.zeros_like(k)
    half = torch.full_like(k, 0.5)
    t = FINAL_TIME
    sine = torch.sin(w * t)
    cosine = torch.cos(w * t)
    dx_intact = torch.stack(((v / (2.0 * k)) * (t * cosine - sine / w), z, sine / w), dim=-1)

    ratio = torch.where(active, (w * s) / v, half)
    tau = torch.where(active, torch.asin(ratio) / w, torch.full_like(k, t))
    speed = v * torch.sqrt(1.0 - ratio.square())
    dtau_k = s / (2.0 * k * speed) - tau / (2.0 * k)
    dtau_e = REST_LENGTH / speed
    dtau_v = -s / (v * speed)
    dvb_k = -s.square() / (2.0 * REDUCED_MASS * speed)
    dvb_e = -(w.square() * s * REST_LENGTH) / speed
    dvb_v = v / speed
    rem = t - tau
    dxb_k = rem * dvb_k - speed * dtau_k
    dxb_e = REST_LENGTH + rem * dvb_e - speed * dtau_e
    dxb_v = rem * dvb_v - speed * dtau_v
    dx_broken = torch.stack((dxb_k, dxb_e, dxb_v), dim=-1)
    return torch.where(active.unsqueeze(-1), dx_broken, dx_intact)


def bond_jacobian_opt(p):
    """充分优化的解析 4×3 事件灵敏度雅可比（去除 _check 与 grazing 分支主机同步）。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    peak = (v / w) * torch.sin(torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi))
    active = s < peak
    t = FINAL_TIME
    z = torch.zeros_like(k)
    sine = torch.sin(w * t)
    cosine = torch.cos(w * t)
    dx = torch.stack(((v / (2.0 * k)) * (t * cosine - sine / w), z, sine / w), dim=-1)
    dv = torch.stack((-(v * sine * w * t) / (2.0 * k), z, cosine), dim=-1)
    zero_row = torch.stack((z, z, z), dim=-1)
    intact = torch.stack((dx, dv, zero_row, zero_row), dim=-2)

    half = torch.full_like(k, 0.5)
    ratio = torch.where(active, (w * s) / v, half)
    tau = torch.where(active, torch.asin(ratio) / w, torch.full_like(k, t))
    speed = v * torch.sqrt(1.0 - ratio.square())
    ds = torch.stack((z, z + REST_LENGTH, z), dim=-1)
    dtau = torch.stack((s / (2.0 * k * speed) - tau / (2.0 * k), REST_LENGTH / speed, -s / (v * speed)), dim=-1)
    dvb = torch.stack((
        -s.square() / (2.0 * REDUCED_MASS * speed),
        -(w.square() * s * REST_LENGTH) / speed,
        v / speed,
    ), dim=-1)
    dxb = ds + (t - tau).unsqueeze(-1) * dvb - speed.unsqueeze(-1) * dtau
    de = torch.stack((0.5 * s.square(), k * s * REST_LENGTH, z), dim=-1)
    broken = torch.stack((dxb, dvb, de, dtau), dim=-2)
    return torch.where(active.unsqueeze(-1).unsqueeze(-1), broken, intact)


def newton_event_flow(p, n_iters=NEWTON_ITERS):
    """完整事件驱动求解器（数值 Newton 求事件时间根 g(tau;p)=(v/w)sin(w*tau)-s=0，不依赖 asin 闭式解）：
    在 ratio∈[0.25,0.70] 上 g 严格递增且凹，初值 tau0=s/v 从下方单调二次收敛，8 步即达 FP64 机器精度。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    peak = (v / w) * torch.sin(torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi))
    active = s < peak
    s_safe = torch.where(active, s, 0.5 * peak)
    tau = s_safe / v
    for _ in range(n_iters):
        g = (v / w) * torch.sin(w * tau) - s_safe
        dg = v * torch.cos(w * tau)
        tau = tau - g / dg
    tau = torch.where(active, tau, torch.full_like(k, FINAL_TIME))
    xb = (v / w) * torch.sin(w * tau)
    vb = v * torch.cos(w * tau)
    x = xb + vb * (FINAL_TIME - tau)
    release = torch.where(active, 0.5 * k * xb.square(), torch.zeros_like(k))
    return torch.stack((x, vb, release, tau), dim=-1)


def newton_event_ift_jac(p, n_iters=NEWTON_ITERS):
    """Newton 事件求根 + 隐函数定理 (IFT) 解析灵敏度（不依赖 asin 闭式解，同一 Newton 残差与收敛判据）。"""
    k, eps, v = p.unbind(-1)
    w = torch.sqrt(k / REDUCED_MASS)
    s = REST_LENGTH * eps
    peak = (v / w) * torch.sin(torch.clamp_max(w * FINAL_TIME, 0.5 * math.pi))
    active = s < peak
    s_safe = torch.where(active, s, 0.5 * peak)
    tau = s_safe / v
    for _ in range(n_iters):
        g = (v / w) * torch.sin(w * tau) - s_safe
        dg = v * torch.cos(w * tau)
        tau = tau - g / dg
    t = FINAL_TIME
    z = torch.zeros_like(k)
    sine = torch.sin(w * t)
    cosine = torch.cos(w * t)
    dx = torch.stack(((v / (2.0 * k)) * (t * cosine - sine / w), z, sine / w), dim=-1)
    dv = torch.stack((-(v * sine * w * t) / (2.0 * k), z, cosine), dim=-1)
    zero_row = torch.stack((z, z, z), dim=-1)
    intact = torch.stack((dx, dv, zero_row, zero_row), dim=-2)

    # IFT: g(tau; k, eps, v) = (v/w)sin(w*tau) - L0*eps = 0 -> dtau/dp = -(dg/dp) / (dg/dtau)
    sw = torch.sin(w * tau)
    cw = torch.cos(w * tau)
    dg_dtau = v * cw
    dg_dk = (v / (2.0 * k)) * (tau * cw - sw / w)
    dg_deps = -torch.full_like(k, REST_LENGTH)
    dg_dv = sw / w
    dtau = torch.stack((-dg_dk / dg_dtau, -dg_deps / dg_dtau, -dg_dv / dg_dtau), dim=-1)

    xb = (v / w) * sw
    dvb_dk = -v * sw * (tau / (2.0 * k) * w + w * dtau[..., 0])
    dvb_deps = -v * sw * (w * dtau[..., 1])
    dvb_dv = cw - v * sw * (w * dtau[..., 2])
    dvb = torch.stack((dvb_dk, dvb_deps, dvb_dv), dim=-1)
    ds = torch.stack((z, z + REST_LENGTH, z), dim=-1)
    dxb = ds + (t - tau).unsqueeze(-1) * dvb - dg_dtau.unsqueeze(-1) * dtau
    de = torch.stack((0.5 * xb.square(), k * xb * REST_LENGTH, z), dim=-1)
    broken = torch.stack((dxb, dvb, de, dtau), dim=-2)
    return torch.where(active.unsqueeze(-1).unsqueeze(-1), broken, intact)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=list(ab.SIZES_DEFAULT))
    p.add_argument("--solver-sizes", type=int, nargs="+", default=[64, 256, 1024, 4096, 16384])
    p.add_argument("--devices", nargs="+", default=["cpu", "cuda"])
    p.add_argument("--dtypes", nargs="+", default=["fp64", "fp32"])
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--reps", type=int, default=10)
    p.add_argument("--out", default=f"results/{CASE}")
    args = p.parse_args()

    n_threads = ab.setup(args.threads)
    ab.use_source(CASE, SRC_DIR, SHA12)

    from tensordem.bond_event_sensitivity import BondEventModel  # noqa: E402

    model = BondEventModel()
    dtypes = [ab.NAME_DT[d] for d in args.dtypes]
    meta = {
        "case": CASE, "repo": REPO, "sha": SHA12, "pr": 1933,
        "title": "Bond-Break Event Sensitivity & Implicit Event-Time Differentiation",
        "threads": n_threads, "sizes": args.sizes, "solver_sizes": args.solver_sizes,
        "devices": args.devices, "dtypes": args.dtypes, "reps": args.reps,
    }
    rec = ab.Recorder(args.out, meta)

    # 记录原仓负对照（frozen-event 与离散时间采样 sampled 阶梯误差），不混入主线 PASS/FAIL
    p_ctrl = make_bond_sample(256, torch.float64, torch.device("cpu"), 42)[0]
    truth_ctrl = model.jacobian(p_ctrl, backend="analytic")
    frozen_ctrl = model.jacobian(p_ctrl, backend="frozen")
    val_ctrl, _ = model.response(p_ctrl)
    sampled_errs = {}
    for steps in (16, 64, 256, 1024):
        sv, _ = model.sampled(p_ctrl, steps)
        sampled_errs[str(steps)] = ab.rel_err(sv, val_ctrl)
    rec.meta["negative_controls"] = {
        "frozen_event_jac_rel_err_B256": ab.rel_err(frozen_ctrl, truth_ctrl),
        "sampled_euler_flow_rel_err_B256": sampled_errs,
    }

    def a1_orig(p_in):
        return model.jacobian(p_in, backend="analytic")

    def a3_orig(p_in):
        return model.jacobian(p_in, backend="ad")

    def f_single(p1):
        return bond_response_opt(p1)

    def solver_single(p1):
        return newton_event_flow(p1)

    with _safe_gpu_lock(args.devices):
        # 1) 局部闭式事件灵敏度算子 A0–A5 + 标量终态位移 x(T) 一阶正反向
        ab.bench_local(
            rec, case=CASE, sample=make_bond_sample,
            f_batch=bond_response_opt, f_single=f_single,
            a1_orig=a1_orig, a1_opt=bond_jacobian_opt, a3_orig=a3_orig,
            scalar_fn=bond_scalar_x, scalar_grad_analytic=bond_scalar_x_grad_opt,
            sizes=args.sizes, devices=args.devices, dtypes=dtypes,
            kind="local_op", size_prefix="B=", seed=42, reps=args.reps,
        )

        # 2) 完整层：隐式 Newton 事件时间求根求解器 + IFT vs 展开可微 Newton AD（A0–A5）
        ab.bench_local(
            rec, case=CASE, sample=make_bond_sample,
            f_batch=newton_event_flow, f_single=solver_single,
            a1_orig=a1_orig, a1_opt=newton_event_ift_jac, a3_orig=a3_orig,
            sizes=args.solver_sizes, devices=args.devices, dtypes=dtypes,
            kind="solver", size_prefix="B=", seed=42, reps=args.reps,
        )

    repro = f"python scripts/run_c15.py --out results/{CASE}"
    neg = rec.meta["negative_controls"]
    headline = ab.summarize(
        rec, args.out, repro_cmd=repro,
        title="Bond-Break Event Sensitivity & Implicit Event-Time Differentiation (TensorDEM)",
        notes=(
            "- `local_op`（size=`B=` 键参数批量，默认 32..524288）：沿用 `examples/adnum_c15.py` `BondEventModel(m=0.5, L0=1.0, T=0.45)` 与 seed=42，奇偶样本分别位于断裂分支 (`ratio∈[0.25,0.70]`) 与未断分支 (`ratio∈[1.25,1.70]`)，远离 grazing 奇点。\n"
            "- `A0`：无主机同步的闭式事件流 `(x(T), v(T), E_rel, tau)`；`A1-orig`：原仓 `BondEventModel.jacobian(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt`：去 `_check`/去 grazing 同步的设备无关解析 4×3 雅可比；`A3-orig`：原仓 `backend='ad'`（CPU FP64 only）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。\n"
            "- `local_op_scalar`：自然标量终态位移 `x(T)`（显式依赖断裂事件时间 `tau`）及其直接解析梯度 `A1g-opt`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。\n"
            "- `solver`（size=`B=` 批量，默认 64..16384）：完整事件驱动求解器，通过 8 步 Newton 数值求根解事件方程 `(v/w)sin(w*tau)-L0*eps=0`（不依赖 `asin` 闭式公式，在 `[0.25,0.70]` 上二次收敛至 FP64 机器精度），对比 `A1-opt`（Newton 求根 + 隐函数定理 IFT 解析灵敏度）、`A2`（中心差分穿求根器）、`A4-rev/fwd` 与 `A5`（AD 穿透展开 Newton 迭代），以原仓 `A1-orig` CPU FP64 为参考。\n"
            f"- 负对照实测（B=256 CPU FP64，与 `examples/adnum_c15.py` 一致）：冻结事件时间 `backend='frozen'` 雅可比相对误差 `{neg['frozen_event_jac_rel_err_B256']:.3e}`（漏掉事件时间灵敏度即 O(1) 错解）；半隐式 Euler 离散采样 `sampled` 随步数 16/64/256/1024 相对误差 `{', '.join(f'{k}:{v:.2e}' for k, v in neg['sampled_euler_flow_rel_err_B256'].items())}`。"
        ),
    )
    ab.log(f"{CASE} complete: headline={headline}, rows={len(rec.rows)}, out={args.out}")


if __name__ == "__main__":
    main()
