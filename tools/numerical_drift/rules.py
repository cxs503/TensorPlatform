"""检测规则集：外置 JSON 配置的装载与校验（零领域语义自检）。

规则集是**外置 JSON**（``config/numerical_drift/rules.json`` 或任意 ``--rules`` 路径），
本模块只负责：

1. 装载：``{schema_version, defaults, cases}`` → ``DriftRule`` 对象列表；
2. 校验：schema 版本、容差为正有限数、abs_floor 为正、case_id 唯一；
3. **零领域语义自检**：规则集内不得出现域特定字段（由调用方传入域词表，
   本模块只做「字段名 vs 词表」的机械比对，不内置任何域词）。

规则集字段命名约定（全部通用，无领域含义）：

- ``case_id``：案例标识（如 ``synth.case_01``）
- ``metrics``：要监控的**标量指标名**列表
- ``profiles``：要监控的**剖面名**列表
- ``tolerance``：``{目标名: 相对容差}``（可选，缺省用 ``defaults.rel_tol``）
- ``defaults.rel_tol``：全局默认相对容差（正有限数）
- ``defaults.abs_floor``：零点保护尺度（正有限数）
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .model import DriftRule, is_finite

SCHEMA_VERSION = 1


class RulesError(Exception):
    """规则集装载/校验失败。"""


@dataclass
class RulesBundle:
    """装载后的规则集（含原始 JSON 的 sha256 指纹，供报告 pin）。"""
    rules: List[DriftRule]
    raw: Dict[str, Any]
    raw_sha256: str
    schema_version: int

    def by_case(self) -> Dict[str, DriftRule]:
        return {r.case_id: r for r in self.rules}


def _validate_rule(raw: Dict[str, Any], defaults: Dict[str, Any]) -> DriftRule:
    case_id = raw.get("case_id")
    if not isinstance(case_id, str) or not case_id:
        raise RulesError("rule.case_id must be a non-empty string")

    metrics = raw.get("metrics", [])
    profiles = raw.get("profiles", [])
    if not isinstance(metrics, list) or not all(isinstance(m, str) for m in metrics):
        raise RulesError(f"rule[{case_id}].metrics must be a list of strings")
    if not isinstance(profiles, list) or not all(isinstance(p, str) for p in profiles):
        raise RulesError(f"rule[{case_id}].profiles must be a list of strings")

    default_tol = defaults.get("rel_tol", 0.03)
    abs_floor = defaults.get("abs_floor", 1e-12)
    if not (is_finite(default_tol) and default_tol > 0):
        raise RulesError("defaults.rel_tol must be a positive finite number")
    if not (is_finite(abs_floor) and abs_floor > 0):
        raise RulesError("defaults.abs_floor must be a positive finite number")

    tolerance = raw.get("tolerance", {})
    if not isinstance(tolerance, dict):
        raise RulesError(f"rule[{case_id}].tolerance must be a dict")
    tol_map: Dict[str, float] = {}
    for name, tol in tolerance.items():
        if not (is_finite(tol) and tol > 0):
            raise RulesError(f"rule[{case_id}].tolerance[{name}] must be a positive finite number")
        tol_map[name] = float(tol)

    method_tolerance = raw.get("method_tolerance", {})
    if not isinstance(method_tolerance, dict):
        raise RulesError(f"rule[{case_id}].method_tolerance must be a dict")
    mtol_map: Dict[str, float] = {}
    for name, mtol in method_tolerance.items():
        if not (is_finite(mtol) and mtol > 0):
            raise RulesError(
                f"rule[{case_id}].method_tolerance[{name}] must be a positive finite number")
        mtol_map[name] = float(mtol)

    return DriftRule(
        case_id=case_id,
        metrics=tuple(metrics),
        profiles=tuple(profiles),
        tolerance=tol_map,
        method_tolerance=mtol_map,
        default_tol=float(default_tol),
        abs_floor=float(abs_floor),
    )


def load_rules(path: Path | str) -> RulesBundle:
    """从 JSON 文件装载规则集。"""
    p = Path(path)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RulesError(f"cannot load rules from {p}: {exc}") from exc
    return parse_rules(raw)


def parse_rules(raw: Dict[str, Any]) -> RulesBundle:
    """从已解析的 dict 装载规则集（供测试/内存注入）。"""
    if not isinstance(raw, dict):
        raise RulesError("rules must be a JSON object")
    schema = raw.get("schema_version")
    if schema != SCHEMA_VERSION:
        raise RulesError(f"unsupported schema_version {schema!r} (expected {SCHEMA_VERSION})")
    defaults = raw.get("defaults", {})
    if not isinstance(defaults, dict):
        raise RulesError("defaults must be a dict")
    cases = raw.get("cases", [])
    if not isinstance(cases, list):
        raise RulesError("cases must be a list")

    rules = [_validate_rule(c, defaults) for c in cases]
    seen: Dict[str, int] = {}
    for r in rules:
        seen[r.case_id] = seen.get(r.case_id, 0) + 1
    dup = [cid for cid, n in seen.items() if n > 1]
    if dup:
        raise RulesError(f"duplicate case_id in rules: {dup}")

    raw_sha = _sha256(raw)
    return RulesBundle(rules=rules, raw=raw, raw_sha256=raw_sha, schema_version=schema)


def _sha256(obj: Any) -> str:
    import hashlib
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def domain_semantics_check(
    rules: RulesBundle,
    domain_words: Sequence[str],
    field_names: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """零领域语义自检：规则集字段名/值不得命中域词表。

    ``domain_words``：域词表（如 ``config/domain_word_denylist.json`` 的 ascii_words）。
    ``field_names``：可选，额外要扫描的字段名（缺省扫描规则集全部 key 与 case_id）。

    返回 ``{ok, hits, scanned}``；``hits`` 非空即不通过（C3 判据）。
    """
    hits: List[str] = []
    scanned: List[str] = []

    def _scan_text(text: str, where: str) -> None:
        scanned.append(where)
        low = text.lower()
        for w in domain_words:
            wl = w.lower()
            if wl and wl in low:
                hits.append(f"{where} contains domain word {w!r}")

    # 扫描规则集全部 key（含嵌套）
    def _walk(obj: Any, prefix: str) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                _scan_text(k, f"{prefix}.{k}")
                _walk(v, f"{prefix}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                _walk(v, f"{prefix}[{i}]")
        elif isinstance(obj, str):
            _scan_text(obj, prefix)

    _walk(rules.raw, "rules")
    if field_names:
        for f in field_names:
            _scan_text(f, f"field:{f}")

    return {"ok": not hits, "hits": hits, "scanned": len(scanned)}
