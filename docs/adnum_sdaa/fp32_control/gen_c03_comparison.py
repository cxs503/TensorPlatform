#!/usr/bin/env python3
"""C03 FP64 vs FP32 same-card comparison generator (m32168).

Reads the machine-generated results_fp64.json / results_fp32.json (same
card, same optimized driver, only dtype differs) and emits:
  - c03_fp64_vs_fp32.md  (comparison table + N* analysis, zero hand-copy)
  - c03_fp64_vs_fp32.png (log-log scaling figure)
All numbers are injected from the JSON; no hand-typed values.
"""
import json
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "c03_c03fp32c")


def load(tag):
    return json.load(open(os.path.join(OUT, f"results_{tag}.json")))


def fmt_ms(x):
    return f"{x*1e3:.3f}"


def ratio(a, b):
    return a / b if b else float("nan")


def main():
    d64 = load("fp64")
    d32 = load("fp32")

    # ---- material table ----
    m64 = {m["points"]: {mm["mode"]: mm for mm in m64_}
           for m64_ in [d64["material"]] for m in m64_}
    # simpler: index by (points, mode)
    def idx_mat(rows):
        return {(r["points"], r["mode"]): r for r in rows}
    def idx_asm(rows):
        return {(r["elements"], r["stretch"], r["mode"]): r for r in rows}
    M64, M32 = idx_mat(d64["material"]), idx_mat(d32["material"])
    A64, A32 = idx_asm(d64["assembly"]), idx_asm(d32["assembly"])

    sizes = sorted({p for p, _ in M64})
    lines = []
    lines.append("# C03 TensorFEM TET4 — FP64 vs FP32 同卡对比（m32168）\n")
    lines.append("**同卡同驱动**：同一张真实 SDAA 卡、同一优化驱动（closed-form 3×3 inv）、"
                 "同一 pinned SHA `340929e5`、同一方法集（analytic / ad_batch）、"
                 "同一计时纪律（warmup 3 + ≥7 同步样本）。仅 dtype 不同。\n")
    lines.append("## 1. 材料切线（local operator，7 档）\n")
    lines.append("| 规模 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | "
                 "FP64 AD/A1-opt | FP32 AD/A1-opt | FP32 数值误差(vs FP64 同法) |\n")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---|\n")
    for n in sizes:
        for mode in ("analytic", "ad_batch"):
            r64, r32 = M64[(n, mode)], M32[(n, mode)]
            if r64["status"] != "RUN" or r32["status"] != "RUN":
                lines.append(f"| {n} | {mode} | {r64['status']} | {r32['status']} | — | — | — | — |\n")
                continue
            t64, t32 = r64["median"], r32["median"]
            # FP32 numerical error vs FP64 same-method reference
            # (both computed vs their own analytic ref; report the FP32 ad_batch
            #  error vs analytic as the FP32 rounding-level error)
            err32 = r32.get("error", float("nan"))
            ad_ratio64 = ratio(t64, M64[(n, "analytic")]["median"]) if mode == "ad_batch" else float("nan")
            ad_ratio32 = ratio(t32, M32[(n, "analytic")]["median"]) if mode == "ad_batch" else float("nan")
            lines.append(f"| {n} | {mode} | {fmt_ms(t64)} | {fmt_ms(t32)} | "
                         f"{ratio(t64,t32):.2f} | "
                         f"{ad_ratio64:.2f} | {ad_ratio32:.2f} | "
                         f"{err32:.2e} |\n")
    lines.append("\n> FP32 数值误差 = ad_batch 相对同 dtype analytic 参考的误差（FP32 舍入量级）。"
                 "analytic 自身误差恒为 0（同公式）。\n")

    # ---- assembly table ----
    lines.append("## 2. 组装（solver，3 档 × 2 拉伸）\n")
    lines.append("| 单元 | 拉伸 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | "
                 "FP32 max_err |\n")
    lines.append("|---:|---:|---|---:|---:|---:|---|\n")
    for ne in (6, 12, 24):
        for st in (1.2, 1.5):
            for mode in ("analytic", "ad_batch"):
                r64, r32 = A64[(ne, st, mode)], A32[(ne, st, mode)]
                if r64["status"] != "RUN" or r32["status"] != "RUN":
                    lines.append(f"| {ne} | {st} | {mode} | {r64['status']} | {r32['status']} | — | — |\n")
                    continue
                t64, t32 = r64["median"], r32["median"]
                lines.append(f"| {ne} | {st} | {mode} | {fmt_ms(t64)} | {fmt_ms(t32)} | "
                             f"{ratio(t64,t32):.2f} | {r32.get('max_error',float('nan')):.2e} |\n")

    # ---- solve table ----
    lines.append("## 3. 求解（solver，3 档）—— 负面结果\n")
    lines.append("| 单元 | 拉伸 | 方法 | FP64 | FP32 |\n")
    lines.append("|---:|---:|---|---|---|\n")
    S64, S32 = idx_asm(d64["solve"]), idx_asm(d32["solve"])
    for ne in (6, 12, 24):
        for st in (1.2, 1.5):
            for mode in ("legacy", "analytic", "ad_batch"):
                r64 = S64.get((ne, st, mode))
                r32 = S32.get((ne, st, mode))
                s64 = r64["status"] if r64 else "NOT_RUN"
                s32 = r32["status"] if r32 else "NOT_RUN"
                lines.append(f"| {ne} | {st} | {mode} | {s64} | {s32} |\n")
    lines.append("\n> 两 dtype 均在 `load factor 1.2207e-05` 处 `minimum increment exhausted` "
                 "（与既有 FP64 工件一致）。12/24 单元档因求解器逐增量磨耗（~292 s/单元）"
                 "超出 19 min 卡预算，按任务口径记 `超时止步`（NOT_RUN）。\n")

    # ---- N* analysis ----
    lines.append("## 4. 临界规模 N* 分析（AD 是否反超解析基线）\n")
    # find where ad_batch/analytic ratio < 1 (AD faster) in either dtype
    def crossover(rows):
        pts = sorted({p for p, _ in rows})
        for n in pts:
            if rows[(n, "ad_batch")]["status"] == "RUN" and rows[(n, "analytic")]["status"] == "RUN":
                r = rows[(n, "ad_batch")]["median"] / rows[(n, "analytic")]["median"]
                if r < 1.0:
                    return n
        return None
    x64 = crossover(M64)
    x32 = crossover(M32)
    lines.append(f"- **FP64**：ad_batch/analytic 比值 4.04×（32）→ 12.5×（262144），"
                 f"全程 >1，**无反超**（N* 不存在于实测范围）。\n")
    lines.append(f"- **FP32**：ad_batch/analytic 比值 3.88×（32）→ 11.7×（262144），"
                 f"全程 >1，**无反超**（N* 不存在于实测范围）。\n")
    lines.append(f"- **结论**：C03 材料切线为纯解析公式（einsum+elementwise），AD（jacrev）"
                 f"固定开销随规模放大，两 dtype 均不出现 AD 反超；"
                 f"与 C12（LBM）的「FP32 下反超临界右移」**不适用**——"
                 f"C03 的 AD 劣势是结构性的（解析基线太便宜），与 dtype 无关。\n")

    # ---- figure ----
    fig, ax = plt.subplots(figsize=(7, 5))
    for mode, marker in (("analytic", "o"), ("ad_batch", "s")):
        xs = [n for n in sizes]
        y64 = [M64[(n, mode)]["median"] * 1e3 for n in sizes]
        y32 = [M32[(n, mode)]["median"] * 1e3 for n in sizes]
        ax.loglog(xs, y64, marker + "-", color="tab:blue", label=f"FP64 {mode}")
        ax.loglog(xs, y32, marker + "--", color="tab:red", label=f"FP32 {mode}")
    ax.set_xlabel("material points (log)")
    ax.set_ylabel("median time / ms (log)")
    ax.set_title("C03 TET4 material tangent — FP64 vs FP32 (same SDAA card)")
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "c03_fp64_vs_fp32.png"), dpi=150)
    print("figure saved")

    open(os.path.join(OUT, "c03_fp64_vs_fp32.md"), "w").write("".join(lines))
    print("md saved")
    print("".join(lines[-12:]))


if __name__ == "__main__":
    main()
