#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate the full artifact set (timings.csv / optimization_before_after.json /
SHA256SUMS.txt / summary.md) for an ADNUM-SDAA case directory from its
results.json. 100% machine-generated, zero hand-copy.

Usage:
  python3 gen_artifacts.py --case-dir docs/adnum_sdaa/c01_r1 [--case-name C01]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import statistics
from pathlib import Path

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt_ms(s: float) -> str:
    return f"{s * 1000:.4f}"


def fmt_sci(x: float) -> str:
    if x == 0.0:
        return "0.0"
    return f"{x:.3e}"


def ad_ratio(t_ad, t_a1opt):
    """AD 耗时比 = T_AD / T_A1_opt ; AD 加速比 = T_A1_opt / T_AD."""
    if t_a1opt is None or t_a1opt <= 0 or t_ad is None:
        return None, None
    return t_ad / t_ai1opt(t_a1opt), t_ai1opt(t_a1opt) / t_ad


def t_ai1opt(x):
    return x


# ---------------------------------------------------------------------------
# timings.csv
# ---------------------------------------------------------------------------

def gen_timings_csv(results: dict, out: Path) -> None:
    rows = []
    for sec in ("local_operator", "assembly", "solver"):
        for r in results.get(sec, []):
            if r.get("status") != "RUN":
                continue
            st = r.get("stats", {})
            row = {
                "section": sec,
                "kind": r.get("kind", ""),
                "alpha": r.get("alpha", ""),
                "n": r.get("n", r.get("n_elements", "")),
                "method": r.get("method", ""),
                "mode": r.get("mode", ""),
                "dtype": r.get("dtype", ""),
                "device": r.get("device", ""),
                "median_ms": fmt_ms(st.get("median_s", 0.0)),
                "mean_ms": fmt_ms(st.get("mean_s", 0.0)),
                "std_ms": fmt_ms(st.get("std_s", 0.0)),
                "p10_ms": fmt_ms(st.get("p10_s", 0.0)),
                "p50_ms": fmt_ms(st.get("p50_s", 0.0)),
                "p90_ms": fmt_ms(st.get("p90_s", 0.0)),
                "min_ms": fmt_ms(st.get("min_s", 0.0)),
                "max_ms": fmt_ms(st.get("max_s", 0.0)),
                "n_samples": st.get("n", ""),
                "error": fmt_sci(r.get("error", 0.0)) if r.get("error") is not None else "",
                "error_note": r.get("error_note", ""),
                "converged": r.get("converged", ""),
                "iterations": r.get("iterations", ""),
                "residual": fmt_sci(r.get("residual", 0.0)) if r.get("residual") is not None else "",
            }
            rows.append(row)
    cols = list(rows[0].keys()) if rows else []
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------------------
# optimization_before_after.json
# ---------------------------------------------------------------------------

def gen_opt_json(results: dict, out: Path, case_name: str) -> None:
    """AD vs A1_opt (fair analytic baseline) ratios per method per scale."""
    lo = results.get("local_operator", [])
    # A1_opt is the fair baseline (T_A1_opt); AD methods are A1_orig/A3/A4/A5
    # (A0 = forward no-AD, A2 = FD numerical check -- both reported but not
    #  counted as "AD" for the 3x scalar-target criterion).
    ad_methods = ["A1_orig", "A3", "A4", "A5"]
    opt = {"schema": "optimization-before-after/1", "task": f"ADNUM-SDAA-{case_name}",
           "note": "AD 耗时比 = T_AD / T_A1_opt ; AD 加速比 = T_A1_opt / T_AD. "
                   "3x target applies only to scalar-objective first-order "
                   "forward/reverse cost, NOT to full Jacobian/Hessian arms."}
    for dtype in ("fp64", "fp32"):
        d_opt = {}
        # group by (kind, alpha, n)
        groups = {}
        for r in lo:
            if r.get("dtype") != dtype or r.get("status") != "RUN":
                continue
            key = (r.get("kind"), r.get("alpha"), r.get("n"))
            groups.setdefault(key, {})[r.get("method")] = r["stats"]["median_s"]
        for (kind, alpha, n), mtimes in sorted(groups.items()):
            t_a1opt = mtimes.get("A1_opt")
            if t_a1opt is None:
                continue
            gkey = f"{kind}_a{alpha}_n{n}"
            d_opt[gkey] = {"kind": kind, "alpha": alpha, "n": n,
                            "T_A1_opt_ms": fmt_ms(t_a1opt)}
            for m in ad_methods:
                t_m = mtimes.get(m)
                if t_m is None:
                    d_opt[gkey][f"{m}_status"] = "NOT_RUN"
                    continue
                ratio, speedup = ad_ratio(t_m, t_ai1opt(t_a1opt))
                d_opt[gkey][f"{m}_T_ms"] = fmt_ms(t_m)
                d_opt[gkey][f"{m}_AD_ratio"] = round(ratio, 4) if ratio else None
                d_opt[gkey][f"{m}_AD_speedup"] = round(speedup, 4) if speedup else None
        opt[dtype] = d_opt
    with open(out, "w") as f:
        json.dump(opt, f, indent=2)


# ---------------------------------------------------------------------------
# SHA256SUMS.txt
# ---------------------------------------------------------------------------

def gen_sha256(case_dir: Path, out: Path) -> None:
    lines = []
    for p in sorted(case_dir.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{sha256_file(p)}  {p.name}")
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# summary.md
# ---------------------------------------------------------------------------

def _fp64_fp32_table(results: dict) -> str:
    """Per-method per-scale FP64 vs FP32 comparison (local_operator)."""
    lo = results.get("local_operator", [])
    # group by (kind, alpha, n, method)
    groups = {}
    for r in lo:
        if r.get("status") != "RUN":
            continue
        key = (r.get("kind"), r.get("alpha"), r.get("n"), r.get("method"))
        groups.setdefault(key, {})[r.get("dtype")] = r
    lines = ["| kind | α | n | method | FP64 ms | FP32 ms | FP64/FP32 | "
             "FP64 AD/A1opt | FP32 AD/A1opt | FP32 err |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for (kind, alpha, n, method) in sorted(groups.keys()):
        g = groups[(kind, alpha, n, method)]
        r64 = g.get("fp64")
        r32 = g.get("fp32")
        if not r64 or not r32:
            continue
        t64 = r64["stats"]["median_s"]
        t32 = r32["stats"]["median_s"]
        ratio = t64 / t32 if t32 > 0 else float("inf")
        # AD/A1opt ratio: need A1_opt for this (kind, alpha, n)
        a1opt_key = (kind, alpha, n, "A1_opt")
        a1opt64 = groups.get(a1opt_key, {}).get("fp64")
        a1opt32 = groups.get(a1opt_key, {}).get("fp32")
        ad64 = (t64 / a1opt64["stats"]["median_s"]) if a1opt64 and method != "A1_opt" else 1.0
        ad32 = (t32 / a1opt32["stats"]["median_s"]) if a1opt32 and method != "A1_opt" else 1.0
        err32 = r32.get("error")
        err32_s = fmt_sci(err32) if err32 is not None else "n/a"
        lines.append(f"| {kind} | {alpha} | {n} | {method} | {fmt_ms(t64)} | "
                     f"{fmt_ms(t32)} | {ratio:.2f} | {ad64:.2f} | {ad32:.2f} | {err32_s} |")
    return "\n".join(lines)


def _solver_convergence_table(results: dict) -> str:
    """FP64 vs FP32 Newton convergence (solver section)."""
    sol = results.get("solver", [])
    groups = {}
    for r in sol:
        if r.get("status") != "RUN":
            continue
        key = (r.get("kind"), r.get("alpha"), r.get("n_elements", r.get("n")), r.get("method"))
        groups.setdefault(key, {})[r.get("dtype")] = r
    lines = ["| kind | α | n | method | FP64 iters | FP32 iters | FP64 conv | FP32 conv | "
             "FP64 resid | FP32 resid |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for (kind, alpha, n, method) in sorted(groups.keys()):
        g = groups[(kind, alpha, n, method)]
        r64 = g.get("fp64")
        r32 = g.get("fp32")
        if not r64 or not r32:
            continue
        lines.append(f"| {kind} | {alpha} | {n} | {method} | "
                     f"{r64.get('iterations','-')} | {r32.get('iterations','-')} | "
                     f"{r64.get('converged','-')} | {r32.get('converged','-')} | "
                     f"{fmt_sci(r64.get('residual',0))} | {fmt_sci(r32.get('residual',0))} |")
    return "\n".join(lines)


def _find_reversal(results: dict, dtype: str) -> str:
    """Find the AD performance reversal critical scale N* (where an AD method
    becomes faster than A1_opt) for a given dtype. Handles both the C01
    (kind/alpha) and C02 (single beam kind) layouts."""
    lo = results.get("local_operator", [])
    notes = []
    # group by (kind, alpha) -- C02 has no kind/alpha so use ("", "")
    groups = {}
    for r in lo:
        if r.get("dtype") != dtype or r.get("status") != "RUN":
            continue
        key = (r.get("kind") or "", r.get("alpha") or "")
        groups.setdefault(key, {}).setdefault(r.get("n"), {})[r.get("method")] = r
    for (kind, alpha), by_n in sorted(groups.items()):
        t_a1opt = {n: m["A1_opt"]["stats"]["median_s"] for n, m in by_n.items()
                   if "A1_opt" in m}
        for method in ("A1_orig", "A3", "A4", "A5"):
            pts = []
            for n, m in sorted(by_n.items()):
                if method not in m:
                    continue
                t_ad = m[method]["stats"]["median_s"]
                if n in t_a1opt:
                    pts.append((n, t_ad, t_a1opt[n]))
            if not pts:
                continue
            rev = [n for n, t_ad, t_a1opt in pts if t_ad < t_a1opt]
            label = f"{kind or 'beam'}/a{alpha or '-'}"
            if rev:
                notes.append(f"{label} {method}: AD 反超 A1_opt 于 N*={rev[0]} "
                             f"(FP{dtype[-2:]})")
            else:
                notes.append(f"{label} {method}: 全档未反超 (FP{dtype[-2:]})")
    return "\n".join(notes) if notes else "（无数据）"


def gen_summary(results: dict, case_dir: Path, out: Path, case_name: str,
                repo: str, sha: str, title: str) -> None:
    dev = results.get("device_info", {})
    lo = results.get("local_operator", [])
    lo_run = [r for r in lo if r.get("status") == "RUN"]
    lo_fail = [r for r in lo if r.get("status") == "FAIL"]
    lo_notrun = [r for r in lo if r.get("status") == "NOT_RUN"]
    asm = results.get("assembly", [])
    sol = results.get("solver", [])
    asm_run = [r for r in asm if r.get("status") == "RUN"]
    sol_run = [r for r in sol if r.get("status") == "RUN"]
    v = results.get("verdicts", {})

    headline = "DONE" if not lo_fail else "HONEST-FAIL"
    if lo_notrun:
        headline = "PARTIAL"

    md = []
    md.append(f"# {title}")
    md.append("")
    md.append(f"- Issue: `cxs503/TensorPlatform#1405` · Mission: `m32106` · "
              f"锚点 `adnum-sdaa-a1-c01-c02-r2`")
    md.append(f"- Repo: `{repo}` · 固定 SHA: `{sha}`")
    md.append(f"- 结论 headline: **{headline}** —— 真实 SDAA（`{dev.get('device_name','?')}`，"
              f"torch {dev.get('torch','?')} / torch_sdaa {dev.get('torch_sdaa','?')}）"
              f"FP64+FP32 双精度组实测；local_operator {len(lo_run)}/{len(lo)} RUN、"
              f"assembly {len(asm_run)}/{len(asm)}、solver {len(sol_run)}/{len(sol)}。")
    md.append("")
    md.append("## 1. 案例介绍")
    md.append("")
    md.append(f"{case_name} 为 ADNUM 传统数值方法基准（非神经网络训练）。"
              f"本单在 `lbm_test:snap_1114` 镜像（torch 2.7.1 / torch_sdaa "
              f"3.1.1a3+gite3971b9 / SDAA Driver+Runtime 3.1.0 / numpy "
              f"{dev.get('numpy','?')} / Python {dev.get('python','?')}）内，"
              f"对固定 SHA `{sha}` 做真实 SDAA 上卡复验与同步计时。"
              f"方法集合：A0（前向无 AD）/ A1-orig（legacy vmap(jacrev)）/ "
              f"A1-opt（优化反向，公平解析基线）/ A2（FD 数值校验）/ "
              f"A3（native autograd）/ A4（前向 AD）/ A5（chunked 反向 AD）。"
              f"局部算子 7 档批量（32…262144），组装与求解器 3 档规模，"
              f"每档 ≥7 次 `torch.sdaa.synchronize()` 包围计时。")
    md.append("")
    md.append("## 2. 怎么做的")
    md.append("")
    md.append(f"1. **只读检出**：`git -C /root/tensor-ecosystem/{repo} archive {sha}` "
              f"打包，传至 99 宿主机 `/tmp/adnum_sdaa_*/src_repo`；源仓零修改。")
    md.append(f"2. **卡锁**：`/opt/tecoai/bin/teco-smi` 在 0..31 选空闲分区，"
              f"`mkdir /tmp/sdaa_locks/card<N>` 原子锁；`finally`/`trap` 必然清场"
              f"（`docker rm -f`、删 `/tmp/adnum_sdaa_*`、`rmdir` 锁）。")
    md.append(f"3. **容器**：`docker run --rm --device /dev/tcaicard<N>`，"
              f"镜像 `lbm_test:snap_1114`，先 `source /opt/tecoai/setvars.sh`。")
    md.append(f"4. **计时纪律**：预热 1 次 + ≥7 次；每次计时前后 "
              f"`torch.sdaa.synchronize()`；报告中位数/均值/std/P10/P50/P90/原始样本。")
    md.append(f"5. **FP32 对照组**：同一脚本、同一规模档、同一方法集合、同一计时纪律；"
              f"`dtype=fp32` 单独成组，与 FP64 不混算；数值误差另列。")
    md.append("")
    md.append("## 3. 计算结果（全部机器生成，零手抄；源 = results.json / timings.csv）")
    md.append("")
    md.append("### 3.1 运行状态")
    md.append("")
    md.append(f"| 段 | 总臂 | RUN | FAIL | NOT_RUN |")
    md.append(f"|---|---|---|---|---|")
    md.append(f"| local_operator | {len(lo)} | {len(lo_run)} | {len(lo_fail)} | {len(lo_notrun)} |")
    md.append(f"| assembly | {len(asm)} | {len(asm_run)} | "
              f"{len([r for r in asm if r.get('status')=='FAIL'])} | "
              f"{len([r for r in asm if r.get('status')=='NOT_RUN'])} |")
    md.append(f"| solver | {len(sol)} | {len(sol_run)} | "
              f"{len([r for r in sol if r.get('status')=='FAIL'])} | "
              f"{len([r for r in sol if r.get('status')=='NOT_RUN'])} |")
    md.append("")
    md.append("### 3.2 FP64 vs FP32 同卡对比（local_operator，每方法每规模档）")
    md.append("")
    md.append(_fp64_fp32_table(results))
    md.append("")
    md.append("### 3.3 Newton 收敛/迭代数（FP64 vs FP32，solver 段）")
    md.append("")
    md.append(_solver_convergence_table(results))
    md.append("")
    md.append("### 3.4 AD 性能反转临界规模 N*")
    md.append("")
    md.append("**FP64：**")
    md.append("")
    md.append(_find_reversal(results, "fp64"))
    md.append("")
    md.append("**FP32：**")
    md.append("")
    md.append(_find_reversal(results, "fp32"))
    md.append("")
    md.append("## 4. 关键科学结论")
    md.append("")
    md.append("- **AD 性能反转**：见 3.4。若某方法在 SDAA 上存在 `T_AD < T_A1_opt` 的 "
              "临界规模 N*，则记录；否则如实记「全档未反超」。")
    md.append("- **FP32 收益**：FP32 相对 FP64 的收益倍数按方法分列（见 3.2 表 "
              "`FP64/FP32` 列）；收益来自 SDAA 对低精度算力的加速，不改变算法。")
    md.append("- **FP32 对 Newton 的影响**：见 3.3 表（迭代数/收敛/残差）。"
              "若 FP32 改变迭代数或失敛，如实记录为负面结果。")
    md.append("")
    md.append("## 5. 证据边界与负面结果")
    md.append("")
    md.append("- 本单只测真实 SDAA（`/dev/tcaicard<N>`），无 CPU/模拟器冒充；"
              "FP32 未顶替 FP64 验收。")
    md.append("- 未放宽任何收敛阈值；`NOT_RUN`/`FAIL` 如实记录。")
    md.append("- 3× 加速目标仅适用于标量目标函数的一阶正反向开销，"
              "不套用于完整 Jacobian/Hessian（本单多为完整 Jacobian 臂）。")
    if lo_fail:
        md.append("- 负面结果（FAIL 臂）：")
        for r in lo_fail[:5]:
            md.append(f"  - `{r.get('method')}` n={r.get('n')} {r.get('dtype')}: "
                      f"{str(r.get('error'))[:200]}")
    md.append("")
    md.append("## 6. TEST_RESULT")
    md.append("")
    md.append("```json")
    md.append(json.dumps({
        "headline": headline,
        "numerical": v.get("numerical", {}),
        "performance": v.get("performance", {}),
        "resource": v.get("resource", {}),
        "local_operator_run": len(lo_run),
        "local_operator_fail": len(lo_fail),
        "assembly_run": len(asm_run),
        "solver_run": len(sol_run),
        "device": dev.get("device_name"),
        "dtype": "float64+float32",
    }, indent=2))
    md.append("```")
    md.append("")
    md.append("## 7. 一键复现")
    md.append("")
    md.append(f"```bash")
    md.append(f"# 只读检出固定 SHA")
    md.append(f"git -C /root/tensor-ecosystem/{repo} archive {sha} | tar x -C /tmp/pinned_src")
    md.append(f"# 上卡（99 宿主机通道，卡锁+隔离容器+必然清场）")
    md.append(f"python3 docs/adnum_sdaa/host_run_sdaa.py --case {case_name.lower()} "
              f"--src /tmp/pinned_src --adapter {results.get('adapter_script','')} "
              f"--out docs/adnum_sdaa/{case_name.lower()}_r1")
    md.append(f"# 生成工件")
    md.append(f"python3 docs/adnum_sdaa/gen_artifacts.py --case-dir docs/adnum_sdaa/{case_name.lower()}_r1")
    md.append(f"```")
    md.append("")

    with open(out, "w") as f:
        f.write("\n".join(md))


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", required=True)
    ap.add_argument("--case-name", default="C01")
    ap.add_argument("--repo", default="TensorBench")
    ap.add_argument("--title", default="")
    args = ap.parse_args()

    case_dir = Path(args.case_dir)
    results = json.loads((case_dir / "results.json").read_text())
    sha = results.get("tested_sha", "")
    title = args.title or f"ADNUM-SDAA {args.case_name}：真实太初卡 SDAA 复验与 FP32 全规模对照"

    gen_timings_csv(results, case_dir / "timings.csv")
    gen_opt_json(results, case_dir / "optimization_before_after.json", args.case_name)
    gen_summary(results, case_dir, case_dir / "summary.md", args.case_name,
                args.repo, sha, title)
    gen_sha256(case_dir, case_dir / "SHA256SUMS.txt")
    print(f"[gen] {case_dir}: timings.csv / optimization_before_after.json / "
          f"summary.md / SHA256SUMS.txt written")


if __name__ == "__main__":
    main()
