#!/usr/bin/env python3
"""Machine-generate the C12 FP64 vs FP32 same-card comparison (zero hand-copy).

Inputs:
  FP64 mainline: ../opt_study/phase1_c12_c14/c12/results_sdaa.json (dtype float64)
  FP32 group:    c12_c12fp32c/results_fp32.json (dtype float32)
Output:
  c12_fp64_vs_fp32.md  (comparison table + AD/A1opt ratio analysis)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FP64 = json.load(open(os.path.join(
    HERE, "..", "opt_study", "phase1_c12_c14", "c12", "results_sdaa.json")))
FP32 = json.load(open(os.path.join(HERE, "c12_c12fp32c", "results_fp32.json")))

SCALES = (32, 256, 1024, 4096, 16384, 65536, 262144)
METHODS = ("A0", "A1o", "A1opt", "A2", "A3", "A4", "A5")
KINDS = ("bgk", "mrt")


def idx(res, key="cells"):
    d = {}
    for e in res["kernel"]:
        d[(e.get("kind"), e.get(key), e["method"])] = e
    return d


f64 = idx(FP64)
f32 = idx(FP32)


def med(d, k):
    e = d.get(k)
    if not e or e.get("status") not in ("RUN",) and "median" not in e:
        return None
    return e.get("median")


def status(d, k):
    e = d.get(k)
    return e.get("status") if e else "MISSING"


lines = []
lines.append("# C12 FP64 vs FP32 同卡对比（真实 SDAA，机器生成，零手抄）\n")
lines.append(f"- FP64 源: `opt_study/phase1_c12_c14/c12/results_sdaa.json` "
             f"(dtype={FP64.get('dtype')}, pinned_sha={FP64.get('pinned_sha')})")
lines.append(f"- FP32 源: `fp32_control/c12_c12fp32c/results_fp32.json` "
             f"(dtype={FP32.get('dtype')}, pinned_sha={FP32.get('pinned_sha')})")
lines.append(f"- 同卡同 SHA 同规模同方法；计时纪律：预热后 ≥7 次 "
             f"`torch.sdaa.synchronize()` 包围（A3 大档因逐单元循环不可行记 NOT_RUN）。")
lines.append(f"- FP32 dtype 验证: {FP32.get('dtype_verification')}\n")

for kind in KINDS:
    lines.append(f"## {kind}\n")
    lines.append("| 规模 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | "
                 "FP64 AD/A1opt | FP32 AD/A1opt | FP32 误差(vs A1o) | FP32 状态 |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---|")
    for n in SCALES:
        a1o64 = med(f64, (kind, n, "A1opt"))
        a1o32 = med(f32, (kind, n, "A1opt"))
        for m in METHODS:
            t64 = med(f64, (kind, n, m))
            t32 = med(f32, (kind, n, m))
            s32 = status(f32, (kind, n, m))
            ratio = (t64 / t32) if (t64 and t32) else None
            # AD/A1opt ratio: for AD arms (A3/A4/A5) vs A1o baseline
            ad_ratio64 = ad_ratio32 = None
            if m in ("A3", "A4", "A5"):
                if t64 and a1o64:
                    ad_ratio64 = t64 / a1o64
                if t32 and a1o32:
                    ad_ratio32 = t32 / a1o32
            e32 = f32.get((kind, n, m), {}).get("error_vs_a1o")
            fmt = lambda x, p=3: (f"{x*1000:.{p}f}" if x is not None else "—")
            lines.append(
                f"| {n} | {m} | {fmt(t64)} | {fmt(t32)} | "
                f"{(f'{ratio:.2f}' if ratio else '—')} | "
                f"{(f'{ad_ratio64:.2f}' if ad_ratio64 else '—')} | "
                f"{(f'{ad_ratio32:.2f}' if ad_ratio32 else '—')} | "
                f"{(f'{e32:.1e}' if e32 is not None else '—')} | {s32} |")
    lines.append("")

# AD/A1opt ratio analysis: does the ratio change in FP32, does reversal scale move?
lines.append("## AD 相对公平解析基线 A1o 的比值分析（FP64 vs FP32）\n")
lines.append("AD 耗时比 = T_AD / T_A1opt（<1 表示 AD 反超优化解析基线；任务公平口径）。"
             "逐档对比 FP64 与 FP32 的 AD/A1o 比，判断比值是否变化、"
             "AD 反超解析基线的临界规模是否移动。\n")
for kind in KINDS:
    lines.append(f"### {kind}\n")
    lines.append("| 规模 | 臂 | FP64 AD/A1opt | FP32 AD/A1opt | 比值变化 |")
    lines.append("|---:|---|---:|---:|---|")
    for n in SCALES:
        a1o64 = med(f64, (kind, n, "A1opt"))
        a1o32 = med(f32, (kind, n, "A1opt"))
        for m in ("A3", "A4", "A5"):
            t64 = med(f64, (kind, n, m))
            t32 = med(f32, (kind, n, m))
            r64 = (t64 / a1o64) if (t64 and a1o64) else None
            r32 = (t32 / a1o32) if (t32 and a1o32) else None
            if r64 is None and r32 is None:
                continue
            delta = ""
            if r64 is not None and r32 is not None:
                delta = f"{r32 - r64:+.2f}"
            lines.append(f"| {n} | {m} | "
                         f"{(f'{r64:.2f}' if r64 is not None else '—')} | "
                         f"{(f'{r32:.2f}' if r32 is not None else '—')} | {delta} |")
    lines.append("")

open(os.path.join(HERE, "c12_fp64_vs_fp32.md"), "w").write("\n".join(lines))
print("wrote c12_fp64_vs_fp32.md")
print("\n".join(lines[:40]))
