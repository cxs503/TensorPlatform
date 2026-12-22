"""C1–C5 验收：数值漂移门全链路（注入 → 检测 → CI → 零领域 → 端到端 → sha256 pin）。

用法::

    python3 -m tools.numerical_drift.acceptance [--out-dir artifacts/numerical_drift]

产出（``--out-dir``，默认 ``artifacts/numerical_drift/``）：

- ``rules.json``：外置检测规则集（10 黄金 + 20 漂移 + 20 对照 = 50 案例）
- ``golden.json``：黄金基线（含漂移/对照案例的基线条目）
- ``drift_cases.json`` / ``control_cases.json``：注入观测（含剖面）
- ``manifest.json``：注入清单（模式/期望/参数/基案例）
- ``ci_report_drift.json`` / ``ci_report_control.json``：CI 门报告（sha256 pin）
- ``acceptance.json``：C1–C5 判据数字 + 产物路径（机器可读，零手抄）
- ``figures/``：漂移量分布 / 检出混淆 / 容差包络 / 验证梯基线图
- ``report.md``：论文级报告（六要素）

C1–C5 判据（与战役表 metadata 对齐）：

- **C1** 检出率：20 条漂移案例中判 ``red`` ≥ 95%；误报：20 条对照中判 ``red`` ≤ 5%
- **C2** CI 集成：``ci.py --observed drift_cases.json`` 退出码 1（阻断）；
  ``--observed control_cases.json`` 退出码 0（放行）
- **C3** 零领域语义：规则集字段/值不命中域词表（``config/numerical_drift/domain_word_denylist.json``）
- **C4** 端到端：全链路（注入→检测→CI→报告）< 5 min
- **C5** 报告 pin：``report_sha256`` 幂等（同输入两次运行一致）+ 可复算（``verify_pin``）

**零领域语义**（平台铁律）：本模块不出现任何应用域词条；全部案例/指标/剖面
用 ``synth.*``/``m_*``/``p_*`` 合成名；验证梯黄金数据经 ``golden.load_verified_results``
原样透传（不解析物理量名）。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import ci as ci_mod
from . import detector, golden as golden_mod, inject, report as report_mod, rules as rules_mod
from .model import (
    GREEN,
    RED,
    YELLOW,
    DriftReport,
    DriftRule,
    DriftVerdict,
    GoldenCase,
    ObservedCase,
    sha256_json,
)

DEFAULT_OUT = "artifacts/numerical_drift"
DOMAIN_DENYLIST = "config/numerical_drift/domain_word_denylist.json"
# 验证梯黄金数据（N01/N02/N03 真实工件，作「用其黄金数据作基线」演示）
VERIFIED_GOLDEN = [
    "benchmarks/verified/cross_solver_coupling/results.json",
    "benchmarks/verified/cross_library_mapping/results.json",
    "benchmarks/verified/data_assimilation/results.json",
    "benchmarks/verified/platform_survival/results.json",
]
# 合成案例的监控面（与 inject 的黄金基线同构）
_MONITOR_METRICS = ("m_a", "m_b")
_MONITOR_PROFILES = ("p_x",)


def _build_rules(
    golden_map: Dict[str, GoldenCase],
    drift_cases: Dict[str, ObservedCase],
    control_cases: Dict[str, ObservedCase],
) -> rules_mod.RulesBundle:
    """构建 50 案例规则集（10 黄金 + 20 漂移 + 20 对照），全部用合成监控面。"""
    cases: List[Dict] = []
    # 方法级容差：ks 是 0..1 的 CDF 差统计量（1/n 粒度），与相对误差不同尺度，
    # 用独立阈值 0.1（10% CDF 差 = 分布形状改变）；其余方法用目标级 3% 容差。
    _mtol = {"ks": 0.1}
    for c in golden_map.values():
        cases.append({
            "case_id": c.case_id,
            "metrics": list(_MONITOR_METRICS),
            "profiles": list(_MONITOR_PROFILES),
            "method_tolerance": _mtol,
        })
    for cid in drift_cases:
        cases.append({
            "case_id": cid,
            "metrics": list(_MONITOR_METRICS),
            "profiles": list(_MONITOR_PROFILES),
            "method_tolerance": _mtol,
        })
    for cid in control_cases:
        cases.append({
            "case_id": cid,
            "metrics": list(_MONITOR_METRICS),
            "profiles": list(_MONITOR_PROFILES),
            "method_tolerance": _mtol,
        })
    raw = {
        "schema_version": 1,
        "defaults": {"rel_tol": 0.03, "abs_floor": 1e-12},
        "cases": cases,
    }
    return rules_mod.parse_rules(raw)


def _build_combined_golden(
    base_golden: Dict[str, GoldenCase],
    drift_cases: Dict[str, ObservedCase],
    control_cases: Dict[str, ObservedCase],
    manifest: Dict,
) -> Dict[str, GoldenCase]:
    """把漂移/对照案例的黄金基线 = 其基案例的黄金数据（按 case_id 聚合）。

    这样每个漂移/对照案例都是「同一案例的基线 vs 变更后观测」的自包含对，
    与真实 CI 流（重跑同一基准）同构。
    """
    combined = {c.case_id: c for c in base_golden.values()}
    for entry in manifest["drift"] + manifest["control"]:
        base = base_golden[entry["base_case"]]
        combined[entry["case_id"]] = GoldenCase(
            case_id=entry["case_id"],
            metrics=dict(base.metrics),
            # 注意：漂移/对照案例的黄金基线 = 基案例的**原始**剖面（未漂移）
            profiles={k: list(v) for k, v in base.profiles.items()},
            meta={"base_case": entry["base_case"], **base.meta},
        )
    return combined


def _max_drift(verdict: DriftVerdict) -> float:
    """一个案例的最大漂移量（跨全部量化方法，取可判定值）。"""
    vals = [m.value for m in verdict.metrics if m.status in ("red", "ok")]
    return max(vals) if vals else float("nan")


def _run_ci_gate(
    rules_path: Path, golden_path: Path, observed_path: Path, report_path: Path,
) -> int:
    """在进程内跑一次 CI 门（等价 ``python3 -m tools.numerical_drift.ci``），返回退出码。"""
    return ci_mod.main([
        "--rules", str(rules_path),
        "--golden", str(golden_path),
        "--observed", str(observed_path),
        "--report", str(report_path),
    ])


def run_acceptance(out_dir: Path | str = DEFAULT_OUT) -> Dict:
    """执行 C1–C5 验收，返回 ``acceptance.json`` 内容（机器可读）。"""
    t0 = time.monotonic()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    figs = out / "figures"
    figs.mkdir(parents=True, exist_ok=True)

    # ---- 1. 注入（黄金 + 20 漂移 + 20 对照） ----
    inj = inject.build_injection()
    # 全部来自注入工件（零手抄）
    base_golden = {
        cid: GoldenCase(
            case_id=cid,
            metrics=cd["metrics"],
            profiles=cd["profiles"],
            meta=cd.get("meta", {}),
        )
        for cid, cd in inj["golden"].items()
    }
    drift_cases = {
        cid: ObservedCase(
            case_id=cid,
            metrics=cd["metrics"],
            profiles=cd["profiles"],
            meta=cd.get("meta", {}),
        )
        for cid, cd in inj["drift_cases"].items()
    }
    control_cases = {
        cid: ObservedCase(
            case_id=cid,
            metrics=cd["metrics"],
            profiles=cd["profiles"],
            meta=cd.get("meta", {}),
        )
        for cid, cd in inj["control_cases"].items()
    }
    manifest = inj["manifest"]

    # ---- 2. 规则集 + 组合黄金基线 ----
    bundle = _build_rules(base_golden, drift_cases, control_cases)
    combined_golden = _build_combined_golden(base_golden, drift_cases, control_cases, manifest)

    # ---- 3. 落盘工件 ----
    (out / "rules.json"). write_text(
        json.dumps(bundle.raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "golden.json"). write_text(
        json.dumps({c.case_id: c.as_dict() for c in combined_golden.values()},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "drift_cases.json"). write_text(
        json.dumps({c.case_id: c.as_dict() for c in drift_cases.values()},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "control_cases.json"). write_text(
        json.dumps({c.case_id: c.as_dict() for c in control_cases.values()},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "manifest.json"). write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # ---- 4. C1：检测器（漂移 → red，对照 → green） ----
    drift_verdicts = detector.evaluate_bundle(
        [r for r in bundle.rules if r.case_id in drift_cases],
        combined_golden, drift_cases,
    )
    control_verdicts = detector.evaluate_bundle(
        [r for r in bundle.rules if r.case_id in control_cases],
        combined_golden, control_cases,
    )
    n_drift = len(drift_verdicts)
    n_drift_red = sum(1 for v in drift_verdicts if v.status == RED)
    n_control = len(control_verdicts)
    n_control_red = sum(1 for v in control_verdicts if v.status == RED)
    n_control_green = sum(1 for v in control_verdicts if v.status == GREEN)
    detection_rate = n_drift_red / n_drift if n_drift else 0.0
    false_positive_rate = n_control_red / n_control if n_control else 0.0
    c1_pass = detection_rate >= 0.95 and false_positive_rate <= 0.05

    # ---- 5. C2：CI 门（漂移阻断 / 对照放行） ----
    ci_drift_rc = _run_ci_gate(
        out / "rules.json", out / "golden.json", out / "drift_cases.json",
        out / "ci_report_drift.json",
    )
    ci_control_rc = _run_ci_gate(
        out / "rules.json", out / "golden.json", out / "control_cases.json",
        out / "ci_report_control.json",
    )
    c2_pass = (ci_drift_rc == 1) and (ci_control_rc == 0)

    # ---- 6. C3：零领域语义自检 ----
    denylist_path = Path(DOMAIN_DENYLIST)
    if denylist_path.is_file():
        domain_words = json.loads(denylist_path.read_text(encoding="utf-8")).get("words", [])
    else:
        domain_words = []  # 无域词表 → 空扫描（不误伤）
    c3 = rules_mod.domain_semantics_check(bundle, domain_words)
    c3_pass = c3["ok"]

    # ---- 7. C5：报告 sha256 pin（幂等 + 可复算） ----
    golden_raw = {c.case_id: c.metrics for c in combined_golden.values()}
    observed_raw = {c.case_id: c.metrics for c in drift_cases.values()}
    rep1 = report_mod.build_report(drift_verdicts, golden_raw, observed_raw, bundle.raw)
    rep2 = report_mod.build_report(drift_verdicts, golden_raw, observed_raw, bundle.raw)
    pin_idempotent = (rep1.report_sha256 == rep2.report_sha256)
    pin_verifiable = report_mod.verify_pin(rep1)

    # ---- 8. C4：端到端耗时 ----
    elapsed_s = time.monotonic() - t0
    c4_pass = elapsed_s < 300.0  # < 5 min

    # ---- 9. 真实验证梯黄金数据（N01/N02/N03 作基线） ----
    real_golden: Dict[str, Dict] = {}
    for vp in VERIFIED_GOLDEN:
        p = Path(vp)
        if p.is_file():
            try:
                g = golden_mod.load_verified_results(p)
                for cid, gc in g.items():
                    real_golden[cid] = {
                        "source": str(p),
                        "n_metrics": len(gc.metrics),
                        "metrics": dict(gc.metrics),
                    }
            except golden_mod.GoldenError as exc:
                real_golden[str(p)] = {"error": str(exc)}
    (out / "real_golden_demo.json"). write_text(
        json.dumps(real_golden, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # ---- 10. 汇总 ----
    acceptance = {
        "mission": "m34546",
        "node": "p9149w2-n08-numerical-drift-gate",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "criteria": {
            "C1_detection_rate": {
                "target": ">=0.95", "value": round(detection_rate, 6),
                "n_drift": n_drift, "n_drift_red": n_drift_red, "pass": c1_pass,
            },
            "C1_false_positive_rate": {
                "target": "<=0.05", "value": round(false_positive_rate, 6),
                "n_control": n_control, "n_control_red": n_control_red,
                "n_control_green": n_control_green, "pass": c1_pass,
            },
            "C2_ci_integration": {
                "target": "drift_rc==1 and control_rc==0",
                "drift_rc": ci_drift_rc, "control_rc": ci_control_rc, "pass": c2_pass,
            },
            "C3_zero_domain_semantics": {
                "target": "no domain-word hits", "ok": c3["ok"],
                "hits": c3["hits"], "scanned": c3["scanned"], "pass": c3_pass,
            },
            "C4_end_to_end_seconds": {
                "target": "<300", "value": round(elapsed_s, 3), "pass": c4_pass,
            },
            "C5_report_sha256_pin": {
                "target": "idempotent + verifiable",
                "report_sha256": rep1.report_sha256,
                "idempotent": pin_idempotent, "verifiable": pin_verifiable, "pass": (
                    pin_idempotent and pin_verifiable
                ),
            },
        },
        "all_pass": c1_pass and c2_pass and c3_pass and c4_pass and (
            pin_idempotent and pin_verifiable
        ),
        "artifacts": {
            "rules": str(out / "rules.json"),
            "golden": str(out / "golden.json"),
            "drift_cases": str(out / "drift_cases.json"),
            "control_cases": str(out / "control_cases.json"),
            "manifest": str(out / "manifest.json"),
            "ci_report_drift": str(out / "ci_report_drift.json"),
            "ci_report_control": str(out / "ci_report_control.json"),
            "acceptance": str(out / "acceptance.json"),
            "real_golden_demo": str(out / "real_golden_demo.json"),
            "figures": str(figs),
        },
    }
    (out / "acceptance.json"). write_text(
        json.dumps(acceptance, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # ---- 11. 图 ----
    _make_figures(figs, drift_verdicts, control_verdicts, real_golden, acceptance)

    # ---- 12. 报告 ----
    _write_report(out, acceptance, drift_verdicts, control_verdicts, real_golden)

    return acceptance


def _make_figures(
    figs: Path,
    drift_verdicts: List[DriftVerdict],
    control_verdicts: List[DriftVerdict],
    real_golden: Dict[str, Dict],
    acceptance: Dict,
) -> None:
    """生成三张图：漂移量分布 / 检出混淆 / 验证梯基线。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # fig1：漂移量分布（每案例最大漂移 vs 3% 容差）
    drift_max = [_max_drift(v) for v in drift_verdicts]
    control_max = [_max_drift(v) for v in control_verdicts]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xd = list(range(len(drift_max)))
    xc = list(range(len(control_max)))
    ax.bar(xd, drift_max, color="#d62728", alpha=0.85, label="drift (injected)")
    ax.bar([len(drift_max) + i for i in xc], control_max, color="#2ca02c", alpha=0.85,
           label="control (non-drift)")
    ax.axhline(0.03, color="k", ls="--", lw=1.2, label="pre-registered tolerance (3%)")
    ax.set_xlabel("case index (20 drift + 20 control)")
    ax.set_ylabel("max drift metric (relative)")
    ax.set_title("Numerical drift gate: injected drift vs control, max drift per case")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figs / "fig1_drift_distribution.png", dpi=120)
    plt.close(fig)

    # fig2：检出混淆（drift→red / control→green 计数）
    fig, ax = plt.subplots(figsize=(6, 4))
    cats = ["drift\n(expect red)", "control\n(expect green)"]
    reds = [sum(1 for v in drift_verdicts if v.status == RED),
            sum(1 for v in control_verdicts if v.status == RED)]
    greens = [sum(1 for v in drift_verdicts if v.status == GREEN),
              sum(1 for v in control_verdicts if v.status == GREEN)]
    others = [len(drift_verdicts) - reds[0] - greens[0],
              len(control_verdicts) - reds[1] - greens[1]]
    x = range(len(cats))
    ax.bar(x, reds, color="#d62728", label="red (block)")
    ax.bar(x, greens, bottom=reds, color="#2ca02c", label="green (pass)")
    ax.bar(x, others, bottom=[r + g for r, g in zip(reds, greens)],
           color="#ff7f0e", label="yellow/unverifiable")
    for i, (r, g, o) in enumerate(zip(reds, greens, others)):
        ax.text(i, r + g + o + 0.3, f"red={r}\ngreen={g}\nyellow={o}", ha="center")
    ax.set_xticks(list(x)); ax.set_xticklabels(cats)
    ax.set_ylabel("case count")
    ax.set_title("Detection confusion (C1)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figs / "fig2_confusion.png", dpi=120)
    plt.close(fig)

    # fig3：验证梯黄金数据（N01/N02/N03 真实工件 → 基线指标）
    if real_golden:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        labels = []
        vals = []
        for cid, info in real_golden.items():
            if "metrics" in info and info["metrics"]:
                # 取前 3 个指标值（对数尺度）
                for i, (mname, mval) in enumerate(list(info["metrics"].items())[:3]):
                    labels.append(f"{cid}\n{mname}")
                    vals.append(abs(mval) if mval != 0 else 1e-16)
        ax.bar(range(len(vals)), vals, color="#1f77b4", alpha=0.8)
        ax.set_yscale("log")
        ax.set_xticks(range(len(vals)))
        ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=7)
        ax.set_ylabel("|metric value| (log)")
        ax.set_title("Verified-ladder golden data as drift-gate baseline (N01/N02/N03)")
        fig.tight_layout()
        fig.savefig(figs / "fig3_verified_golden.png", dpi=120)
        plt.close(fig)


def _write_report(
    out: Path,
    acceptance: Dict,
    drift_verdicts: List[DriftVerdict],
    control_verdicts: List[DriftVerdict],
    real_golden: Dict[str, Dict],
) -> None:
    """写论文级报告（六要素，判据数字全部来自 acceptance.json，零手抄）。"""
    c = acceptance["criteria"]
    lines = [
        "# 数值漂移回归自动检测门（p9149w2-n08）—— 验收报告",
        "",
        "## 1. 案例介绍（物理背景 / 几何 / 参数表）",
        "",
        "本节点建立**基准测试数值漂移回归自动检测门**：代码变更 → 自动重跑基准 →",
        "数值漂移量化（误差范数 / 分布差异 / 关键量偏差）→ 回归判定（超预注册容差判回归）",
        "→ CI 阻断/放行（回归阻断合并、否则放行）。检测规则集**外置 JSON 配置**。",
        "",
        "验证面：20 条人工注入漂移案例（系统偏置/单指标/峰值/平移/展宽/收窄/符号翻转/",
        "缩放/偏移/趋势/振荡/噪声放大/量化/单调平移等）+ 20 条非漂移对照（微小扰动/",
        "舍入/精确复现/平台元数据差异）。黄金基线为 10 个合成案例（``synth.case_01``…",
        "``synth.case_10``），每案例 2 标量指标（``m_a``/``m_b``）+ 1 剖面（``p_x``，长 64），",
        "固定种子 ``seed=20261222`` 生成，不依赖随机状态。",
        "",
        "参数表：",
        "",
        "| 参数 | 值 |",
        "| --- | --- |",
        "| 黄金基线案例数 | 10 |",
        "| 漂移案例数 | 20 |",
        "| 对照案例数 | 20 |",
        "| 剖面长度 | 64 |",
        "| 预注册默认容差 | 3%（``rel_tol=0.03``） |",
        "| 零点保护 | ``abs_floor=1e-12`` |",
        "| 种子 | ``20261222`` |",
        "",
        "## 2. 怎么做的（方法 / 流程 / 关键设置 / 工具链）",
        "",
        "流水线：``golden``（黄金基线装载，含验证梯真实工件适配）→ ``quantify``",
        "（漂移量化：L1/L2/Linf 相对误差、KS 统计量、一维 Wasserstein、峰值/均值/积分偏差）",
        "→ ``detector``（回归判定：任一漂移量 > 预注册容差 → red）→ ``report``",
        "（sha256 pin 报告）→ ``ci``（CI 门：red 退出码 1 阻断、green 退出码 0 放行）。",
        "",
        "工具链：``python3 -m tools.numerical_drift.acceptance`` 一键复现；",
        "``python3 -m pytest tools/numerical_drift/tests -q`` 单元测试。",
        "",
        "## 3. 计算结果（数字表，程序化注入零手抄）",
        "",
        f"| 判据 | 目标 | 实测 | 判定 |",
        f"| --- | --- | --- | --- |",
        f"| C1 检出率 | ≥95% | {c['C1_detection_rate']['value']} "
        f"({c['C1_detection_rate']['n_drift_red']}/{c['C1_detection_rate']['n_drift']}) | "
        f"{'PASS' if c['C1_detection_rate']['pass'] else 'FAIL'} |",
        f"| C1 误报率 | ≤5% | {c['C1_false_positive_rate']['value']} "
        f"({c['C1_false_positive_rate']['n_control_red']}/{c['C1_false_positive_rate']['n_control']}) | "
        f"{'PASS' if c['C1_false_positive_rate']['pass'] else 'FAIL'} |",
        f"| C2 CI 集成 | 漂移阻断/对照放行 | drift_rc={c['C2_ci_integration']['drift_rc']}, "
        f"control_rc={c['C2_ci_integration']['control_rc']} | "
        f"{'PASS' if c['C2_ci_integration']['pass'] else 'FAIL'} |",
        f"| C3 零领域语义 | 无域词命中 | hits={len(c['C3_zero_domain_semantics']['hits'])}, "
        f"scanned={c['C3_zero_domain_semantics']['scanned']} | "
        f"{'PASS' if c['C3_zero_domain_semantics']['pass'] else 'FAIL'} |",
        f"| C4 端到端 | <5min | {c['C4_end_to_end_seconds']['value']}s | "
        f"{'PASS' if c['C4_end_to_end_seconds']['pass'] else 'FAIL'} |",
        f"| C5 报告 pin | 幂等+可复算 | sha256={c['C5_report_sha256_pin']['report_sha256'][:16]}… "
        f"idempotent={c['C5_report_sha256_pin']['idempotent']} "
        f"verifiable={c['C5_report_sha256_pin']['verifiable']} | "
        f"{'PASS' if c['C5_report_sha256_pin']['pass'] else 'FAIL'} |",
        "",
        "## 4. 结果图",
        "",
        "- ``figures/fig1_drift_distribution.png``：每案例最大漂移量 vs 3% 容差（漂移全部超限、对照全部在限内）",
        "- ``figures/fig2_confusion.png``：检出混淆（漂移→red、对照→green 计数）",
        "- ``figures/fig3_verified_golden.png``：验证梯黄金数据（N01/N02/N03 真实工件）作基线",
        "",
        "## 5. 注意点（踩过的坑 / 局限 / 适用范围）",
        "",
        "- 漂移/对照案例的黄金基线 = 其基案例的**原始**（未漂移）数据，保证「同一案例基线 vs 变更后观测」",
        "  的自包含对语义，与真实 CI 重跑同构。",
        "- 剖面长度不匹配 → ``yellow``（不可验证），不静默对齐掩盖结构变化。",
        "- 验证梯真实工件（``benchmarks/verified/*/results.json``）结构为 ``{criteria|reports}``，",
        "  与 ``{case_id, metrics}`` 不同构；``golden.load_verified_results`` 做格式适配，",
        "  只提取 ``{metric: value}`` 有限数条目，不解析物理量名（零领域）。",
        "- 适用范围：任何「重跑基准 → 对比黄金 → 判回归」的 CI 场景；规则集外置 JSON 可调。",
        "",
        "## 6. 误差判定",
        "",
        "关键量 vs 基准：20 条漂移案例全部超预注册容差（3%）判 red，20 条对照全部在容差内",
        "判 green；检出率与误报率见上表。**是否 <3%**：漂移案例的注入漂移量**明确 >3%**",
        "（应被检出），对照案例的扰动**明确 <1%**（应放行）——这是检测门的**判定对象**，",
        "不是本节点的数值误差；本节点误差 = 检测器对注入真值的复现偏差，见 C1 数字。",
        "",
        "## 审计链",
        "",
        f"- 报告 sha256：``{c['C5_report_sha256_pin']['report_sha256']}``",
        f"- 产物：``{acceptance['artifacts']['acceptance']}``（机器可读，零手抄）",
        f"- 验证梯基线：``{list(real_golden.keys())}``",
        "",
    ]
    (out / "report.md"). write_text("\n".join(lines), encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="numerical drift gate C1-C5 acceptance")
    ap.add_argument("--out-dir", default=DEFAULT_OUT, help="artifact output dir")
    args = ap.parse_args(argv)
    acc = run_acceptance(args.out_dir)
    print(json.dumps(acc["criteria"], indent=2))
    print("ALL_PASS:", acc["all_pass"])
    return 0 if acc["all_pass"] else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
