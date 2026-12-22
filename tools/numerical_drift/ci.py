"""CI 集成门：回归阻断 / 非回归放行（C2 判据）。

用法（GitHub Actions / 本地均可）::

    # 直接对比：给定黄金基线 + 观测结果 + 规则集
    python3 -m tools.numerical_drift.ci \
        --rules config/numerical_drift/rules.json \
        --golden artifacts/numerical_drift/golden.json \
        --observed artifacts/numerical_drift/observed.json \
        --report artifacts/numerical_drift/ci_report.json

    # 变更驱动：给定变更文件清单，只对受影响案例做判定
    python3 -m tools.numerical_drift.ci \
        --rules ... --golden ... --observed ... \
        --changed-files-file changed.txt

退出码（CI 语义）：

- ``0`` = 放行（无回归；含「无受影响案例」与「首跑标定」）
- ``1`` = **阻断**（检出回归：至少一个案例漂移超预注册容差）
- ``2`` = 运行/配置错误（规则/基线/观测装载失败）
- ``3`` = 不可验证（yellow：缺数/非有限，不能当绿放行——由调用方决定是否阻断）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import detector, golden as golden_mod, report as report_mod, rules as rules_mod
from .model import (
    GREEN,
    NO_BASELINE,
    RED,
    YELLOW,
    DriftReport,
    DriftVerdict,
    GoldenCase,
    ObservedCase,
)


def _load_observed(path: Path | str) -> Dict[str, ObservedCase]:
    """装载观测结果（与黄金基线同构，但用 ObservedCase）。"""
    p = Path(path)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise rules_mod.RulesError(f"cannot load observed from {p}: {exc}") from exc

    def _parse(raw_case: Dict) -> ObservedCase:
        case_id = raw_case.get("case_id")
        if not isinstance(case_id, str) or not case_id:
            raise rules_mod.RulesError("observed case must have case_id")
        return ObservedCase(
            case_id=case_id,
            metrics={k: float(v) for k, v in raw_case.get("metrics", {}).items()},
            profiles={k: [float(x) for x in v] for k, v in raw_case.get("profiles", {}).items()},
            meta=dict(raw_case.get("meta", {})),
        )

    if isinstance(raw, dict) and "cases" in raw and isinstance(raw["cases"], list):
        return {c.case_id: c for c in (_parse(x) for x in raw["cases"])}
    if isinstance(raw, dict) and "case_id" in raw:
        c = _parse(raw)
        return {c.case_id: c}
    if isinstance(raw, dict) and all(
        isinstance(v, dict) and "metrics" in v for v in raw.values()
    ):
        # dict-of-cases：{case_id: {metrics, profiles, ...}}（注入工件同构）
        return {cid: _parse({**v, "case_id": cid}) for cid, v in raw.items()}
    if isinstance(raw, list):
        return {c.case_id: c for c in (_parse(x) for x in raw)}
    raise rules_mod.RulesError(f"unrecognized observed format in {p}")


def _filter_by_changed(
    rules: rules_mod.RulesBundle,
    changed_files: Sequence[str],
) -> List:
    """按变更文件过滤受影响案例（规则集可带 ``paths`` 映射；缺省全量）。

    规则集 ``cases[].paths`` 是可选的「该案例受哪些源码路径影响」映射；
    变更文件命中任一 ``paths`` 前缀/glob 即视为受影响。无 ``paths`` 时
    视为全量受影响（保守：宁可多跑不可漏检）。
    """
    if not changed_files:
        return list(rules.rules)
    affected: List = []
    for rule in rules.rules:
        paths = rules.raw.get("case_paths", {}).get(rule.case_id, [])
        if not paths:
            affected.append(rule)  # 无路径映射 → 保守全量
            continue
        hit = False
        for cf in changed_files:
            for p in paths:
                if cf == p or cf.startswith(p):
                    hit = True
                    break
            if hit:
                break
        if hit:
            affected.append(rule)
    return affected


def run_gate(
    rules_path: Path | str,
    golden_path: Path | str,
    observed_path: Path | str,
    changed_files: Optional[Sequence[str]] = None,
    report_path: Optional[Path | str] = None,
) -> DriftReport:
    """执行一次数值漂移门判定，返回 DriftReport。"""
    bundle = rules_mod.load_rules(rules_path)
    golden_map = golden_mod.load_golden_file(golden_path)
    observed_map = _load_observed(observed_path)

    rules = _filter_by_changed(bundle, changed_files or [])
    verdicts = detector.evaluate_bundle(rules, golden_map, observed_map)

    # 组装报告（输入指纹 + 自指纹）
    golden_raw = {c.case_id: c.as_dict() for c in golden_map.values()}
    observed_raw = {c.case_id: c.metrics for c in observed_map.values()}
    report = report_mod.build_report(verdicts, golden_raw, observed_raw, bundle.raw)
    if report_path:
        report_mod.write_report(report, report_path)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="numerical drift gate (CI trigger)")
    ap.add_argument("--rules", required=True, help="检测规则集 JSON 路径")
    ap.add_argument("--golden", required=True, help="黄金基线 JSON 路径")
    ap.add_argument("--observed", required=True, help="观测结果 JSON 路径")
    ap.add_argument("--changed-files", default="", help="逗号分隔的变更文件")
    ap.add_argument("--changed-files-file", default="", help="每行一个变更文件")
    ap.add_argument("--report", default="", help="检测报告 JSON 输出路径")
    ap.add_argument("--block-on-yellow", action="store_true",
                    help="不可验证（yellow）也阻断（默认只阻断 red）")
    args = ap.parse_args(argv)

    try:
        changed = []
        if args.changed_files_file:
            changed = [l.strip() for l in Path(args.changed_files_file).read_text().splitlines() if l.strip()]
        elif args.changed_files:
            changed = [p for p in args.changed_files.split(",") if p]
        report = run_gate(args.rules, args.golden, args.observed,
                          changed_files=changed, report_path=args.report or None)
    except (rules_mod.RulesError, golden_mod.GoldenError) as exc:
        print(f"[numerical-drift] config error: {exc}", file=sys.stderr)
        return 2

    health = report.health()
    print(f"[numerical-drift] health={health['status']} "
          f"red={health['red']} yellow={health['yellow']} green={health['green']} "
          f"report_sha256={health['report_sha256'][:16]}...")
    for v in report.red:
        print(f"[numerical-drift] BLOCK {v.case_id}: {', '.join(v.drifted)}")
    for v in report.yellow:
        print(f"[numerical-drift] YELLOW {v.case_id}: {', '.join(v.reasons)}")

    if report.red:
        return 1
    if report.yellow and args.block_on_yellow:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
