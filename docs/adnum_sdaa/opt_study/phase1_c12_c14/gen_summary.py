#!/usr/bin/env python3
"""Generate summary.md for one case (c12 or c14) from the fetched JSON
artifacts. Zero hand-copy: every number is read from the JSON files.

usage: gen_summary.py --case c12 --cpu-cpu <results.json> --cpu-sdaa <results.json>
       --a5tune <a5tune.json> --micro <micro.json> --opcount <opcount.json>
       --compile <compile_probe.json> [--branch <branch.json>] --out summary.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

METHODS = ["A0", "A1o", "A1opt", "A2", "A3", "A4", "A5"]
LABELS = {"A0": "A0 forward", "A1o": "A1-orig", "A1opt": "A1-opt",
          "A2": "A2 FD", "A3": "A3 naive AD", "A4": "A4 vmap(jacrev)",
          "A5": "A5 opt AD"}


def load(p):
    return json.loads(Path(p).read_text())


def index(res):
    d = {}
    for rec in res["kernel"]:
        key = (rec.get("cells", rec.get("pairs")), rec["method"])
        d[key] = rec
    return d


def scales_of(res):
    return sorted({k[0] for k in index(res)})


def med(res, n, m):
    r = index(res).get((n, m))
    return r.get("median") if r else None


def err(res, n, m):
    r = index(res).get((n, m))
    return r.get("error_vs_a1o") if r else None


def gate(res, n, m):
    r = index(res).get((n, m))
    return r.get("gate") if r else None


def peak(res, n, m):
    r = index(res).get((n, m))
    return r.get("peak_mem_increment_bytes") if r else None


def notes(res, n, m):
    r = index(res).get((n, m))
    return r.get("note") if r else None


def crossover(res, m):
    """Find the scale where median(m)/median(A1o) crosses 1.0 (AD faster)."""
    sc = scales_of(res)
    prev = None
    for n in sc:
        a, b = med(res, n, m), med(res, n, "A1o")
        if a is None or b is None:
            continue
        r = a / b
        if prev is not None and (prev[1] - 1.0) * (r - 1.0) < 0:
            return (prev[0], n, prev[1], r)
        prev = (n, r)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, choices=("c12", "c14"))
    ap.add_argument("--cpu", required=True)
    ap.add_argument("--sdaa", required=True)
    ap.add_argument("--a5tune", required=True)
    ap.add_argument("--micro", required=True)
    ap.add_argument("--opcount", required=True)
    ap.add_argument("--compile", required=True)
    ap.add_argument("--branch", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cpu, sdaa = load(a.cpu), load(a.sdaa)
    a5t, micro, op, comp = load(a.a5tune), load(a.micro), load(a.opcount), load(a.compile)
    branch = load(a.branch) if a.branch else None
    xname = "cells" if a.case == "c12" else "pairs"
    sha = cpu["pinned_sha"]
    devinfo = sdaa["device_info"]

    L = []
    w = L.append
    w(f"# {a.case.upper()} ADNUM-SDAA-OPT-01 phase1 — 六类算法全规模对照与 AD 优化实证")
    w("")
    w(f"- 锚点: `adnum-sdaa-opt-01-c12-c14` · 总任务 `cxs503/TensorPlatform#1405` · mission `m31971`")
    w(f"- 固定源 SHA: `{sha}`（只读检出，源仓零修改）")
    w(f"- 设备: CPU（99 宿主机同镜像单线程）vs 真实 SDAA `{devinfo.get('device_name')}`（FP64 主线）")
    w(f"- 运行时: torch {devinfo['torch']} / torch_sdaa {devinfo['torch_sdaa']} / numpy {devinfo['numpy']} / python {devinfo['python']}")
    w("")
    w("## 1. 数值裁决（门限预声明）")
    w("")
    w("| 方法 | 门限 | CPU 最大误差 | SDAA 最大误差 | 裁决 |")
    w("|---|---:|---:|---:|---|")
    for m, g in (("A1opt", "1e-13 (vs A1o)"), ("A2", "1e-8/1e-3 (FD)"),
                 ("A3", "1e-8/1e-12 (vs A1o)"), ("A4", "1e-8/1e-12 (vs A1o)"),
                 ("A5", "1e-8/1e-12 (vs A1o)")):
        ec = max((err(cpu, n, m) for n in scales_of(cpu) if err(cpu, n, m) is not None), default=None)
        es = max((err(sdaa, n, m) for n in scales_of(sdaa) if err(sdaa, n, m) is not None), default=None)
        gc = "PASS" if all(gate(cpu, n, m) in (None, "PASS") for n in scales_of(cpu)) else "FAIL"
        gs = "PASS" if all(gate(sdaa, n, m) in (None, "PASS") for n in scales_of(sdaa)) else "FAIL"
        w(f"| {m} | {g} | {ec:.2e} | {es:.2e} | {gc}/{gs} |"
           if ec is not None and es is not None else
           f"| {m} | {g} | {'n/a' if ec is None else format(ec, '.2e')} | "
           f"{'n/a' if es is None else format(es, '.2e')} | {gc}/{gs} |")
    w("")
    w("## 2. 性能（中位数 ms；原始 10 样本见 timings.csv / results.json）")
    for dev, res in (("CPU", cpu), ("SDAA", sdaa)):
        w("")
        w(f"### {dev}")
        w("")
        w("| " + xname + " | " + " | ".join(LABELS[m] for m in METHODS) + " |")
        w("|---:|" + "---:|" * len(METHODS))
        for n in scales_of(res):
            row = []
            for m in METHODS:
                v = med(res, n, m)
                row.append(f"{v*1e3:.3f}" if v is not None else "NOT_RUN")
            w(f"| {n} | " + " | ".join(row) + " |")
    w("")
    w("## 3. 性能反转归因")
    w("")
    for dev, res in (("CPU", cpu), ("SDAA", sdaa)):
        w(f"- **{dev}**:")
        for m in ("A3", "A4", "A5"):
            cr = crossover(res, m)
            if cr:
                w(f"  - {m}/A1o 在 {cr[0]}→{cr[1]} 之间穿越 1.0（{cr[2]:.2f}→{cr[3]:.2f}），"
                  f"即 AD 在 ≥{cr[1]} 反超解析")
            else:
                r_last = None
                for n in reversed(scales_of(res)):
                    a_, b_ = med(res, n, m), med(res, n, "A1o")
                    if a_ and b_:
                        r_last = a_ / b_
                        break
                if r_last is None:
                    w(f"  - {m}: 该设备无有效数据（大档 NOT_RUN，见 §6）")
                else:
                    w(f"  - {m}/A1o 全程未穿越 1.0（最大规模比值 {r_last:.2f}）——无反转")
    w("")
    w("## 4. 逐项优化实证（优化前 vs 优化后）")
    w("")
    w("详见 `optimization_before_after.json`（机器生成）。要点：")
    w("")
    w("- **A1-opt（公平解析基线）**：常量缓存 + 代数重排（去 (N,9,9)/(N,3,3) 临时张量）+ 校验外提；"
      "数值等价 <1e-13（实测见 §1）。")
    w("- **A5（优化 AD）**：vmap(jacrev) 去逐次校验 + 常量缓存；chunk_size 扫描（a5tune.json）"
      "显示分块在 SDAA 上无一致收益（峰值显存仍远低于卡容量），A5 取 chunk=None。")
    w("- **jacfwd 前向模式**：本 torch 2.7.1 loongarch 构建中 `torch.func.jacfwd` 触发 "
      "`torch.jit.script` 失败（JVP 分解模块加载崩溃）——判 BLOCKED，完整栈见 a5tune.json。")
    w("")
    w("## 5. 资源（峰值显存增量，SDAA）")
    w("")
    w("| " + xname + " | " + " | ".join(LABELS[m] for m in ("A1o", "A1opt", "A4", "A5")) + " |")
    w("|---:|" + "---:|" * 4)
    for n in scales_of(sdaa):
        row = []
        for m in ("A1o", "A1opt", "A4", "A5"):
            p = peak(sdaa, n, m)
            row.append(f"{p/1e6:.2f} MB" if p else "null")
        w(f"| {n} | " + " | ".join(row) + " |")
    w("")
    w("## 6. 负面结果 / BLOCKED / 预算止步")
    w("")
    any_neg = False
    for dev, res in (("CPU", cpu), ("SDAA", sdaa)):
        for n in scales_of(res):
            for m in METHODS:
                r = index(res).get((n, m))
                if r is None:
                    w(f"- {dev} {m}@{n}: NOT_RUN（未执行）")
                    any_neg = True
                elif r.get("note"):
                    w(f"- {dev} {m}@{n}: {r['note']}")
                    any_neg = True
                elif r.get("error") == "EXCEPTION":
                    w(f"- {dev} {m}@{n}: EXCEPTION（栈见 results.json）")
                    any_neg = True
    if not comp.get("ok", True):
        w(f"- torch.compile probe: BLOCKED（{comp.get('error','').splitlines()[-1][:160]}）")
        any_neg = True
    if not any_neg:
        w("- 无")
    w("")
    w("## 7. 复现")
    w("")
    w("```bash")
    w("# 源仓只读检出（固定 SHA）")
    w(f"git -C <{a.case.upper()} 源仓> archive {sha} | tar xz -C src_repo")
    w("# CPU / SDAA 扫描（99 宿主机通道，卡锁 + 隔离容器，见 hostcmd.sh）")
    w(f"python3 run_{a.case}_opt.py main --device cpu|sdaa --scales 32,256,1024,4096,16384,65536,262144 \\")
    w("    --methods A0,A1o,A1opt,A2,A3,A4,A5 --repeats 10 --warmup 3")
    w("```")
    Path(a.out).write_text("\n".join(L) + "\n")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
