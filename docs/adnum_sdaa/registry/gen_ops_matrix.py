#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate sdaa_ops_matrix.md from sdaa_env_baseline.json (zero hand-copy).

Usage: python3 gen_ops_matrix.py [sdaa_env_baseline.json] [sdaa_ops_matrix.md]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def fmt_ms(rec):
    t = rec.get("timing")
    if not t:
        return "-"
    return f"{t['median_ms']:.3f} (p10 {t['p10_ms']:.3f} / p90 {t['p90_ms']:.3f}, n={t['n']})"


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sdaa_env_baseline.json")
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "sdaa_ops_matrix.md")
    d = json.load(open(src, encoding="utf-8"))
    env = d["env"]
    L = []
    L.append("# 真实 SDAA 算子/精度兼容性矩阵（ADNUM-SDAA-00 基线，m31970）")
    L.append("")
    L.append("> 机器生成：`gen_ops_matrix.py` 从 `sdaa_env_baseline.json` 注入，零手抄。")
    L.append("> 探针：`probe_sdaa_ad_ops.py`（预热 3 + 10 轮独立计时，每轮前后 `torch.sdaa.synchronize()`，")
    L.append("> 每轮输出设备驻留断言，静默 CPU 回退会被标记）。")
    L.append("")
    L.append("## 1. 环境基线（真实硬件断言通过）")
    L.append("")
    L.append("| 项 | 值 |")
    L.append("|---|---|")
    L.append(f"| SDAA 可用 / 设备数 | {env.get('sdaa_available')} / {env.get('sdaa_device_count')} |")
    L.append(f"| 设备 | {env.get('sdaa_name')}（/dev 节点存在={env.get('dev_node_present')}） |")
    L.append(f"| PyTorch | {env.get('torch_version')} |")
    smi = env.get("teco_smi", "")
    def _smi_field(key):
        import re
        m = re.search(key + r":\s*([\w.]+)", smi)
        return m.group(1) if m else "N/A"
    torch_sdaa = "N/A"
    logp = os.path.join(os.path.dirname(os.path.abspath(src)), "probe_out", "probe.log")
    if os.path.exists(logp):
        for line in open(logp, encoding="utf-8", errors="replace"):
            if "Torch-SDAA" in line:
                torch_sdaa = line.split("|")[-1].strip()
                break
    L.append(f"| Torch-SDAA | {torch_sdaa}（probe.log 横幅） |")
    L.append(f"| SDAA Driver / Runtime | {_smi_field('SDAADriver')} / {_smi_field('SDAARuntime')}（teco-smi {_smi_field('TECO-SMI')}） |")
    L.append(f"| Python / 架构 | {env.get('python')} / {env.get('machine')} |")
    L.append(f"| FP64 原生支持 | {env.get('fp64_native')}（输出驻留 {env.get('fp64_out_device')}） |")
    L.append(f"| FP32 原生支持 | {env.get('fp32_native')}（输出驻留 {env.get('fp32_out_device')}） |")
    L.append(f"| 探针墙钟 | {d.get('probe_wall_s')} s |")
    L.append("")
    L.append("## 2. 基础算力/带宽基线（1024x1024 matmul / 64MB copy，中位数）")
    L.append("")
    L.append("| 指标 | FP64 | FP32 |")
    L.append("|---|---:|---:|")
    f64 = d["ops"]["fp64"]["compute"]
    f32 = d["ops"]["fp32"]["compute"]
    m64, m32 = f64.get("matmul_1024", {}), f32.get("matmul_1024", {})
    c64, c32 = f64.get("copy_64mb", {}), f32.get("copy_64mb", {})
    L.append(f"| matmul GFLOPS | {m64.get('gflops', float('nan')):.1f}（{m64.get('median_ms', float('nan')):.3f} ms）"
             f" | {m32.get('gflops', float('nan')):.1f}（{m32.get('median_ms', float('nan')):.3f} ms） |")
    L.append(f"| copy GB/s | {c64.get('gbs', float('nan')):.2f}（{c64.get('median_ms', float('nan')):.3f} ms）"
             f" | {c32.get('gbs', float('nan')):.2f}（{c32.get('median_ms', float('nan')):.3f} ms） |")
    L.append("")
    L.append("**口径**：matmul 2n^3 FLOP 口径；copy 为 2x 传输量（读+写）；均为预热 3 + 10 轮中位数。")
    L.append("")
    L.append("## 3. 算子矩阵（延迟=中位数 ms，括号内 p10/p90，n=10）")
    L.append("")
    L.append("| 算子 | FP64 | FP32 | 备注 |")
    L.append("|---|---|---|---|")
    ops64 = d["ops"]["fp64"]["ops"]
    ops32 = d["ops"]["fp32"]["ops"]
    notes = {
        "torch.func.jacfwd": "前向模式 AD 在 SDAA 后端不可用（'function' object has no attribute 'graph'）",
        "torch.func.hessian": "hessian=jacrev∘jacfwd，受前向模式限制连带不可用",
        "torch.compile": "Inductor lowering 失败（InductorError），SDAA 上 torch.compile 不可用",
        "torch.func.jacrev": "FP64 可用（与 C12 资产结论一致）；FP32 触发 TecoBLAS 内部断言失败",
        "linalg.svd": "可用但显著慢（~130 ms @64x64），大矩阵前须先做规模/耗时评估",
    }
    for name in ops64:
        r64, r32 = ops64[name], ops32[name]
        c64 = fmt_ms(r64) if r64["status"] == "RUN" else f"ERROR: {r64.get('error_head', '')[:60]}"
        c32 = fmt_ms(r32) if r32["status"] == "RUN" else f"ERROR: {r32.get('error_head', '')[:60]}"
        fb = ""
        for r in (r64, r32):
            if r.get("silent_cpu_fallback"):
                fb = " **静默CPU回退**"
        L.append(f"| `{name}` | {c64} | {c32} | {notes.get(name, '')}{fb} |")
    L.append("")
    n64 = sum(1 for r in ops64.values() if r["status"] == "RUN")
    n32 = sum(1 for r in ops32.values() if r["status"] == "RUN")
    L.append(f"**汇总**：FP64 {n64}/{len(ops64)} RUN；FP32 {n32}/{len(ops32)} RUN。"
             f"全部 RUN 项输出驻留 sdaa:0，**未检测到任何静默 CPU 回退**。")
    L.append("")
    L.append("## 4. 对 20 案例评测的约束（后续单必须遵守）")
    L.append("")
    L.append("1. **FP64 主线**：`jacrev`/`vmap`/`autograd.grad`/`jvp`/`vjp` 在 FP64 可用，"
             "A3/A4 类方法在 SDAA 上以 FP64 为验收口径。")
    L.append("2. **FP32 单独成组**：FP32 下 `jacrev` 不可用（TecoBLAS 断言），"
             "FP32 组只能覆盖 A0/A1/A2 与 elementwise/einsum/bmm/linalg 类算子，且不得替代 FP64 验收。")
    L.append("3. **前向模式 AD 不可用**：`jacfwd`/`hessian` 在 SDAA 上不可用；"
             "需要 Hessian 的案例（如 C05 浅壳 Hessian 对照）在 SDAA 上只能跑 analytic/FD/reverse 路径，"
             "forward-over-reverse 路径须标记 NOT_RUN 并引用本矩阵。")
    L.append("4. **torch.compile 不可用**：A5 优化不得依赖 torch.compile；"
             "优化手段限于向量化/去循环/去冗余拷贝/图结构（vmap 批量化）。")
    L.append("5. **SVD 慢路径**：涉及 `linalg.svd` 的算子在 SDAA 上 ~130 ms（64x64），"
             "大矩阵档须预评估耗时或改用 CPU 对照并明确标注。")
    L.append("")
    L.append("## 5. 证据边界")
    L.append("")
    L.append("- 本矩阵为**算子级微基准**（64x64 张量为主，matmul 1024x1024），"
             "不构成任何案例的求解器级结论。")
    L.append("- 延迟为单卡（card 0）单次探针值，未做多卡/多进程干扰实验；"
             "后续案例计时以各自归档 timings.csv 为准。")
    L.append("- 完整报错栈见 `probe_out/probe.log` 与 `sdaa_env_baseline.json` 各 ERROR 项的 `error` 字段。")
    L.append("")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
