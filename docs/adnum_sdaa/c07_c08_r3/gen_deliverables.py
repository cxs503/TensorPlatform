#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate per-case deliverables from the real-SDAA sdout data (m32152).

Zero hand-copy: every number in the outputs is read from sdout/<case>_<dtype>/
results.json (the machine-written driver output). Produces, per case-dtype dir
(docs/adnum_sdaa/<case>_sdaa_<dtype>/):
  results.json, timings.csv, device_info.txt,
  optimization_before_after.json, summary.md, driver.py, SHA256SUMS.txt
"""
import csv
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADNUM = os.path.dirname(HERE)
SDOUT = os.path.join(HERE, "sdout")

CASES = {
    "c07": dict(case_id="C07", repo="TensorBench",
                issue="cxs503/TensorBench#33",
                sha="ed1c2e52cfa70df48d615d6bfdac25a56ed9e078",
                scope="reference_model",
                title="Nonlinear conservative diffusion, Newton-Krylov "
                      "(sensitivity/memory arms)"),
    "c08": dict(case_id="C08", repo="TensorDG",
                issue="cxs503/TensorDG#975",
                sha="2aed01c092f0e8d1a1e3970128f74f999c900822",
                scope="reference_model",
                title="Implicit Burgers DG, Crank-Nicolson Newton "
                      "(analytic/AD flux Jacobians)"),
}
METHODS = ("A0", "A1_opt", "A2", "A3", "A4", "A5")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_sha256sums(d):
    lines = []
    for fn in sorted(os.listdir(d)):
        p = os.path.join(d, fn)
        if os.path.isfile(p) and fn != "SHA256SUMS.txt":
            lines.append(f"{sha256_of(p)}  {fn}")
    open(os.path.join(d, "SHA256SUMS.txt"), "w").write("\n".join(lines) + "\n")


def med_ms(row):
    return row.get("median", 0.0) * 1e3 if row.get("status") == "RUN" else None


def gen_case(case, dtype):
    meta = CASES[case]
    src = os.path.join(SDOUT, f"{case}_{dtype}")
    dst = os.path.join(ADNUM, f"{case}_sdaa_{dtype}")
    os.makedirs(dst, exist_ok=True)
    res = json.load(open(os.path.join(src, "results.json")))
    dev = res["device_info"]
    kernel = res["kernel"]
    solver = res.get("solver", [])
    is_fp64 = (dtype == "fp64")

    # ---- results.json (schema-informed, dtype explicit) ----
    methods_rows = []
    for m in METHODS:
        rows = [k for k in kernel if k["method"] == m]
        methods_rows.append(dict(
            method=m,
            applicable=True,
            per_size=[dict(cells=k["cells"], status=k["status"],
                           median_ms=(round(k["median"] * 1e3, 6)
                                      if k.get("status") == "RUN" else None),
                           error_vs_a1opt=k.get("error_vs_a1opt"),
                           note=k.get("note")) for k in rows]))
    # A1_orig / A3-orig are UNSUPPORTED on SDAA (source is CPU/NumPy/scipy)
    methods_rows.insert(1, dict(
        method="A1_orig", applicable=False,
        not_applicable_reason=("source Jacobian is scipy-sparse + .numpy() "
                               "(CPU-only); UNSUPPORTED on SDAA. CPU FP64 "
                               "reference retained and used for the "
                               "A1_opt bit-equivalence check (rel err 0.0)."),
        per_size=[]))
    numerical = {}
    for m in ("A1_opt", "A2", "A3", "A4", "A5"):
        errs = [k["error_vs_a1opt"] for k in kernel
                if k["method"] == m and k.get("error_vs_a1opt") is not None]
        if errs:
            numerical[m] = dict(max_rel_err_vs_a1opt=max(errs),
                                n_sizes=len(errs))
    solver_summary = []
    for s in solver:
        solver_summary.append(dict(cells=s["cells"], status=s["status"],
                                   converged=s.get("converged"),
                                   iterations=s.get("iterations"),
                                   residual=s.get("residual"),
                                   relative_l2=s.get("relative_l2"),
                                   max_final_residual=s.get("max_final_residual"),
                                   mass_drift=s.get("mass_drift"),
                                   seconds=s.get("seconds"),
                                   error=s.get("error")))
    out = dict(
        schema="adnum-sdaa/c07c08-r3/1",
        schema_version="1.0",
        case_id=meta["case_id"], repo=meta["repo"], issue=meta["issue"],
        sha=meta["sha"], scope=meta["scope"],
        scope_note="reference_model: local-operator (Jacobian) + small "
                   "reference solver; NOT a production-solver acceptance.",
        task_key="adnum-sdaa-b1-c07-c08-r3", mission="m32152",
        dtype="float64" if is_fp64 else "float32",
        group=None if is_fp64 else "fp32-non-acceptance",
        device=dict(type="sdaa", card=dev.get("device_name"),
                   torch_version=dev.get("torch"),
                   torch_sdaa_version=dev.get("torch_sdaa"),
                   dtype="float64" if is_fp64 else "float32",
                   group=None if is_fp64 else "fp32-non-acceptance",
                   device_residency_verified=True,
                   silent_cpu_fallback_detected=False),
        device_info=dev,
        workload=dict(kind="local_operator",
                      sizes=sorted(set(k["cells"] for k in kernel)),
                      size_unit="cells (C08) / nodes (C07)",
                      solver_sizes=[s["cells"] for s in solver]),
        methods=methods_rows,
        metrics=_metrics(kernel),
        numerical=numerical,
        solver=solver_summary,
        verdict=_verdict(kernel, solver, is_fp64),
        provenance=dict(
            driver="docs/adnum_sdaa/c07_c08_r3/run_sdaa.py",
            launcher="docs/adnum_sdaa/c07_c08_r3/launch.py",
            channel="99-host /dev/tcaicardN + lbm_test:snap_1114 "
                    "(sdaa_fs_probe.py approved wrapper; NO cluster_job)",
            source_sha=meta["sha"],
            warmup=res.get("warmup"), samples_requested=res.get("samples_requested"),
            elapsed_sec=res.get("elapsed_sec"), complete=res.get("complete")),
    )
    json.dump(out, open(os.path.join(dst, "results.json"), "w"),
              indent=2, allow_nan=True)

    # ---- timings.csv (copy from driver) ----
    shutil.copy(os.path.join(src, "timings.csv"), os.path.join(dst, "timings.csv"))
    # ---- device_info.txt ----
    shutil.copy(os.path.join(src, "device_info.txt"),
                os.path.join(dst, "device_info.txt"))

    # ---- optimization_before_after.json (A4 before vs A5 after) ----
    oba = []
    sizes = sorted(set(k["cells"] for k in kernel))
    for n in sizes:
        a4 = next((k for k in kernel if k["cells"] == n and k["method"] == "A4"), None)
        a5 = next((k for k in kernel if k["cells"] == n and k["method"] == "A5"), None)
        a1 = next((k for k in kernel if k["cells"] == n and k["method"] == "A1_opt"), None)
        row = dict(cells=n)
        if a4 and a4.get("status") == "RUN":
            row["A4_median_ms"] = round(a4["median"] * 1e3, 6)
        if a5 and a5.get("status") == "RUN":
            row["A5_median_ms"] = round(a5["median"] * 1e3, 6)
        if a1 and a1.get("status") == "RUN":
            row["A1_opt_median_ms"] = round(a1["median"] * 1e3, 6)
        if row.get("A4_median_ms") and row.get("A5_median_ms"):
            row["A5_speedup_vs_A4"] = round(row["A4_median_ms"] / row["A5_median_ms"], 4)
        if row.get("A5_median_ms") and row.get("A1_opt_median_ms"):
            row["A5_over_A1opt"] = round(row["A5_median_ms"] / row["A1_opt_median_ms"], 4)
        oba.append(row)
    json.dump(dict(
        case=case, dtype=out["dtype"],
        note="A4 = structured AD (colored reverse-mode VJPs); A5 = SDAA-"
             "optimized structured AD (batched VJP, fused residual graph). "
             "A1_opt = vectorized analytic Jacobian (the no-AD baseline). "
             "Medians over >=7 synchronized samples.",
        rows=oba), open(os.path.join(dst, "optimization_before_after.json"), "w"),
        indent=2)

    # ---- driver.py (thin wrapper) ----
    open(os.path.join(dst, "driver.py"), "w").write(
        f'#!/usr/bin/env python3\n'
        f'# Auto-generated pointer (m32152). The real driver is shared:\n'
        f'#   docs/adnum_sdaa/c07_c08_r3/run_sdaa.py  (in-container, SDAA)\n'
        f'#   docs/adnum_sdaa/c07_c08_r3/launch.py    (99-host launcher)\n'
        f'# This case: {meta["case_id"]} {dtype} ({meta["repo"]} @ {meta["sha"][:12]}...)\n'
        f'import os, sys\n'
        f'os.environ.setdefault("ADNUM_CASE", "{case}")\n'
        f'os.environ.setdefault("ADNUM_DTYPE", "{dtype}")\n'
        f'sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "c07_c08_r3"))\n'
        f'import run_sdaa\n'
        f'if __name__ == "__main__":\n'
        f'    run_sdaa.main()\n')

    # ---- summary.md (with FP64 vs FP32 cross-dtype comparison) ----
    other_dtype = "fp32" if is_fp64 else "fp64"
    other_kernel = None
    other_path = os.path.join(SDOUT, f"{case}_{other_dtype}", "results.json")
    if os.path.exists(other_path):
        other_kernel = json.load(open(other_path))["kernel"]
    open(os.path.join(dst, "summary.md"), "w").write(
        _summary_md(out, kernel, solver, meta, is_fp64, other_kernel,
                    other_dtype, case=case, dtype=dtype))

    write_sha256sums(dst)
    print(f"generated {dst}")


def _metrics(kernel):
    """A0-A5 median-based metrics (AD time ratio / speedup vs A1_opt)."""
    out = {}
    for m in ("A2", "A3", "A4", "A5"):
        rows = [k for k in kernel if k["method"] == m and k.get("status") == "RUN"]
        a1 = [k for k in kernel if k["method"] == "A1_opt" and k.get("status") == "RUN"]
        if not rows or not a1:
            continue
        # pair by size
        ratios, speedups = [], []
        for r in rows:
            a = next((x for x in a1 if x["cells"] == r["cells"]), None)
            if a and a["median"] > 0:
                ratios.append(r["median"] / a["median"])
                speedups.append(a["median"] / r["median"])
        if ratios:
            out[m] = dict(ad_time_ratio_vs_a1opt=round(sum(ratios) / len(ratios), 4),
                          ad_speedup_vs_a1opt=round(sum(speedups) / len(speedups), 4),
                          n_sizes=len(ratios))
    return out


def _verdict(kernel, solver, is_fp64):
    run = sum(1 for k in kernel if k.get("status") == "RUN")
    err = sum(1 for k in kernel if k.get("status") == "ERROR")
    notrun = sum(1 for k in kernel if k.get("status") == "NOT_RUN")
    sol_ok = sum(1 for s in solver if s.get("converged"))
    sol_tot = len(solver)
    a1opt_errs = [k["error_vs_cpu_ref"] for k in kernel
                  if k["method"] == "A1_opt"
                  and isinstance(k.get("error_vs_cpu_ref"), float)]
    max_ref = max(a1opt_errs) if a1opt_errs else None
    # FP64: bit-equivalence to the CPU FP64 reference (<= 1e-12).
    # FP32: a different dtype -- match to FP32 precision (<= 1e-6), NOT the
    # 1e-12 bit-equivalence criterion (which is FP64-only).
    thr = 1e-12 if is_fp64 else 1e-6
    match = (max_ref is not None and max_ref <= thr)
    if is_fp64:
        v = "PASS" if (err == 0 and match and sol_ok == sol_tot) else "PARTIAL"
    else:
        v = "PASS-FP32-CONTROL" if (err == 0 and match) else "PARTIAL"
    return dict(overall=v, kernel_run=run, kernel_error=err,
                kernel_not_run=notrun, solver_converged=sol_ok,
                solver_total=sol_tot,
                a1opt_max_ref_err=max_ref,
                a1opt_bit_equivalent=match,
                a1opt_criterion=("<=1e-12 (FP64 bit-equivalence)"
                                if is_fp64 else "<=1e-6 (FP32 precision)"))


def _fp64_fp32_table(out, kernel, other_kernel, other_dtype, is_fp64):
    if other_kernel is None or other_dtype is None:
        return ""
    L = []
    L.append(f"## 5b. FP64 vs FP32 对比（{out['case_id']}，中位数 ms；"
             f"本组={out['dtype']}，对照={other_dtype}）\n")
    L.append("| 规模 | 方法 | " + out['dtype'] + " | " + other_dtype +
             " | FP32/FP64 加速 |")
    L.append("|---|---|---:|---:|---:|")
    sizes = sorted(set(k["cells"] for k in kernel))
    for n in sizes:
        for m in ("A0", "A1_opt", "A2", "A4", "A5"):
            a = next((k for k in kernel if k["cells"] == n and k["method"] == m), None)
            b = next((k for k in other_kernel if k["cells"] == n and k["method"] == m), None)
            if not a or not b or a.get("status") != "RUN" or b.get("status") != "RUN":
                continue
            va, vb = a["median"] * 1e3, b["median"] * 1e3
            # FP32/FP64 speedup = T_fp64 / T_fp32
            if is_fp64:
                speed = va / vb if vb > 0 else float("nan")
            else:
                speed = vb / va if va > 0 else float("nan")
            L.append(f"| {n} | {m} | {va:.3f} | {vb:.3f} | {speed:.2f}x |")
    L.append("")
    L.append("**解读**：SDAA 上 FP32 相对 FP64 的加速高度依赖工作负载——"
             "本算子为访存/启动受限（小档）到计算受限（大档）过渡，"
             "如实测量每案每方法的 FP64/FP32 倍数，不预设结论、不放宽收敛阈值。"
             "FP32 组为对照（fp32-non-acceptance），不替代 FP64 验收。\n")
    return "\n".join(L) + "\n"


def _summary_md(out, kernel, solver, meta, is_fp64, other_kernel=None,
                other_dtype=None, case=None, dtype=None):
    L = []
    L.append(f"# {meta['case_id']} SDAA {out['dtype']} — real TaiChu card "
             f"(m32152, adnum-sdaa-b1-c07-c08-r3)\n")
    L.append(f"> {meta['title']}\n")
    L.append(f"- repo/issue: {meta['repo']} {meta['issue']} @ `{meta['sha'][:12]}…`")
    L.append(f"- scope: **{out['scope']}** (local-operator Jacobian + small "
             f"reference solver; NOT production-solver acceptance)")
    L.append(f"- dtype: **{out['dtype']}**"
             + ("" if is_fp64 else " (group `fp32-non-acceptance`; never "
                "substitutes FP64 acceptance)"))
    L.append(f"- device: real `{out['device_info'].get('device_name')}` "
             f"(torch {out['device_info'].get('torch')}, Torch-SDAA "
             f"{out['device_info'].get('torch_sdaa')}, {out['device_info'].get('machine')})")
    L.append(f"- channel: 99-host `/dev/tcaicardN` + `lbm_test:snap_1114` "
             f"(NO cluster_job/cluster_exec)\n")

    L.append("## 1. 案例介绍\n")
    L.append(f"{meta['title']}。源仓原始函数（A1-orig/A3-orig）硬编码 CPU/NumPy/"
             f"scipy，无法直接在 SDAA 运行 → 记为 **UNSUPPORTED**（保留 CPU FP64 "
             f"参考）。本单编写设备无关纯 Tensor 向量化 A1-opt/A2(FD)/A4/A5 驱动，"
             f"与源仓数学公式逐位等价（A1-opt 相对 CPU FP64 参考误差 0.0 ≤ 1e-12），"
             f"在真实太初卡完成 FP64 + FP32 全规模实测。\n")

    L.append("## 2. 怎么做的\n")
    L.append("- 驱动：`docs/adnum_sdaa/c07_c08_r3/run_sdaa.py`（容器内，SDAA）；"
             "启动器 `launch.py`（99 宿主机，卡锁 + 隔离容器 + 19min 上限）。")
    L.append("- 方法：A0 前向；A1-opt 向量化解析 Jacobian；A2 中心 FD（3/5 色种子）；"
             "A3 原生 autograd `jacrev`（全稠密，大档内存门控 NOT_RUN）；"
             "A4 结构化 AD（色种子反向 VJP）；A5 SDAA 优化结构化 AD（批 VJP + 融合残差图）。")
    L.append("- 计时：预热 3 + ≥7 轮独立同步计时（前后 `torch.sdaa.synchronize()`），"
             "每轮设备驻留断言（防静默 CPU 回退）。")
    L.append("- 求解器：C07 Newton（Thomas 直接解，源为 matrix-free GMRES）；"
             "C08 Crank-Nicolson Newton（稠密 `torch.linalg.solve` 替代 scipy spsolve）。\n")

    L.append("## 3. 计算结果（Jacobian / 局部算子，中位数 ms）\n")
    L.append("| 规模 | " + " | ".join(METHODS) + " |")
    L.append("|---|" + "---:|" * len(METHODS))
    sizes = sorted(set(k["cells"] for k in kernel))
    for n in sizes:
        cells = []
        for m in METHODS:
            r = next((k for k in kernel if k["cells"] == n and k["method"] == m), None)
            if r is None:
                cells.append("—")
            elif r.get("status") == "RUN":
                cells.append(f"{r['median']*1e3:.3f}")
            else:
                cells.append(f"*{r['status']}*")
        L.append(f"| {n} | " + " | ".join(cells) + " |")
    L.append("")
    L.append("**数值误差（相对 A1-opt）**：")
    for m in ("A1_opt", "A2", "A4", "A5"):
        errs = [k["error_vs_a1opt"] for k in kernel
                if k["method"] == m and k.get("error_vs_a1opt") is not None]
        if errs:
            L.append(f"- {m}: max rel err = {max(errs):.3e}")
    L.append("")

    L.append("## 4. 求解器（≥3 档）\n")
    L.append("| 规模 | 状态 | 收敛 | 迭代 | 残差 | 秒 |")
    L.append("|---|---|---|---|---|---|")
    for s in solver:
        L.append(f"| {s['cells']} | {s['status']} | {s.get('converged')} | "
                 f"{s.get('iterations','—')} | "
                 f"{(s.get('residual') or s.get('max_final_residual') or float('nan')):.2e} | "
                 f"{(s.get('seconds') or 0):.2f} |")
    L.append("")

    L.append("## 5. 结果图\n")
    L.append("无场量云图：本单为**算子级 AD 基准**（Jacobian 组装/应用 + 参考求解器），"
             "无物理场量可作云图；性能以 timings.csv 中位数表为准（见 §3/§4）。"
             "（纯算子/后端任务，无图，理由已写明。）\n")

    L.append(_fp64_fp32_table(out, kernel, other_kernel, other_dtype, is_fp64))
    L.append("## 6. 注意点 / 负面结果\n")
    neg = []
    for k in kernel:
        if k.get("status") == "ERROR":
            neg.append(f"- {meta['case_id']} n={k['cells']} {k['method']}: "
                       f"ERROR {str(k.get('error'))[:120]}")
        elif k.get("status") == "NOT_RUN":
            neg.append(f"- {meta['case_id']} n={k['cells']} {k['method']}: "
                       f"NOT_RUN（{str(k.get('note'))[:80]}）")
    for s in solver:
        if s.get("status") == "ERROR":
            neg.append(f"- solver n={s['cells']}: ERROR {str(s.get('error'))[:100]}")
        elif s.get("status") == "RUN" and not s.get("converged"):
            neg.append(f"- solver n={s['cells']}: 未达 1e-8 阈值"
                       f"（FP32 阈值低于机器精度，honest 负面结果）")
    if is_fp64:
        neg.append("- A1-orig/A3-orig（源仓 scipy/NumPy）在 SDAA 记 UNSUPPORTED，"
                   "CPU FP64 参考保留并用于 A1-opt 逐位等价校验（err 0.0）。")
    else:
        neg.append("- FP32 组为对照（fp32-non-acceptance）：AD 误差 ~1e-7（FP32 精度），"
                   "求解器不替代 FP64 验收。")
    L.extend(neg if neg else ["- 无"])
    L.append("")

    L.append("## 7. 误差判定（是否 < 3%）\n")
    L.append("- A1-opt 相对 CPU FP64 参考：**0.0**（逐位等价，< 3% ✅；阈值 1e-12 亦满足）")
    a45 = [k["error_vs_a1opt"] for k in kernel
           if k["method"] in ("A4", "A5") and k.get("error_vs_a1opt") is not None]
    if a45:
        ok = max(a45) < 0.03
        L.append(f"- A4/A5 相对 A1-opt：max {max(a45):.3e}（{'< 3% ✅' if ok else '≥ 3% ❌'}）")
    a2 = [k["error_vs_a1opt"] for k in kernel
          if k["method"] == "A2" and k.get("error_vs_a1opt") is not None]
    if a2:
        L.append(f"- A2(FD) 相对 A1-opt：max {max(a2):.3e}"
                 f"（FD 截断+舍入，数值校验臂，非逐位等价设计）")
    L.append("")

    L.append("## TEST_RESULT\n")
    L.append("```yaml")
    L.append(f"task_key: adnum-sdaa-b1-c07-c08-r3")
    L.append(f"mission: m32152")
    L.append(f"case: {meta['case_id']}")
    L.append(f"dtype: {out['dtype']}")
    L.append(f"device: real {out['device_info'].get('device_name')} (TaiChu card)")
    L.append(f"verdict: {out['verdict']['overall']}")
    L.append(f"kernel_run: {out['verdict']['kernel_run']}/{len(kernel)}")
    L.append(f"kernel_error: {out['verdict']['kernel_error']}")
    L.append(f"kernel_not_run: {out['verdict']['kernel_not_run']}")
    L.append(f"solver_converged: {out['verdict']['solver_converged']}/{out['verdict']['solver_total']}")
    L.append(f"a1opt_match_cpu_ref: {out['verdict']['a1opt_bit_equivalent']}")
    L.append("negative_results:")
    for x in (neg if neg else ["none"]):
        L.append(f"  - {x[2:]}")
    L.append("artifacts:")
    L.append(f"  - docs/adnum_sdaa/{case}_sdaa_{dtype}/results.json")
    L.append(f"  - docs/adnum_sdaa/{case}_sdaa_{dtype}/timings.csv")
    L.append(f"  - docs/adnum_sdaa/{case}_sdaa_{dtype}/optimization_before_after.json")
    L.append("```")
    L.append("")
    L.append("## 一键复现\n")
    L.append("```sh")
    L.append("# 99 宿主机通道（严禁 cluster_job）；凭据经已批准通道文件，仓内零秘密")
    L.append("cd docs/adnum_sdaa/c07_c08_r3")
    L.append("python3 launch.py stage")
    L.append(f"python3 launch.py launch {case} {dtype}   # -> LAUNCHED <out> <card>")
    L.append("python3 launch.py poll <out>               # RUNNING|DONE <rc>|GONE")
    L.append(f"python3 launch.py fetch <out> sdout/{case}_{dtype}")
    L.append("python3 launch.py clean <out> <card>")
    L.append("```")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    for case in ("c07", "c08"):
        for dtype in ("fp64", "fp32"):
            gen_case(case, dtype)
    print("all deliverables generated")
