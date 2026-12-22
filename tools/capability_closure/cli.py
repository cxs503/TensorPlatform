"""NOT_SUPPORTED 关闭协议 CLI —— 一键跑完整流程并落盘。

用法
----
    python3 -m tools.capability_closure.cli --run          # 处理台账全部 NOT_SUPPORTED
    python3 -m tools.capability_closure.cli --run --out /tmp/closure
    python3 -m tools.capability_closure.cli --verify       # 校验已落盘台账（C1-C4 自检）

数据源（全部从工作树读取，零手抄）：
  - 能力台账：artifacts/capability_ledger/capability_ledger.json
  - KPI 定义：backend/api/kpi.py + backend/services/platform metrics + tools/metrics/kpi_registry.json
  - 测试模式：config/capabilities.json（每能力的 test_patterns）
  - 测试文件：tests/ 目录扫描（按 test_patterns 匹配）
  - 消费者：config/capability_semantics.json（依赖边）+ backend/src 引用扫描

C4 负控：--run 时自动注入一条『可恢复但无消费者』合成条目（test_injection），
验证「消费者缺失 → 判废弃」的决策逻辑（C4 机器可算验收）。

退出码：0 = 全部自检通过；1 = 有违规；2 = 输入缺失。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.capability_closure.protocol import (
    ClosureProtocol,
    load_closure_ledger,
    write_closure_ledger,
)

LEDGER = ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"
CAPABILITIES_CFG = ROOT / "config" / "capabilities.json"
SEMANTICS_CFG = ROOT / "config" / "capability_semantics.json"
KPI_REGISTRY = ROOT / "tools" / "metrics" / "kpi_registry.json"
OUT_DIR = ROOT / "artifacts" / "capability_closure"
OUT_LEDGER = OUT_DIR / "closure_ledger.json"

# C4 负控注入条目：『可恢复但无消费者』（KPI 真 + 机器可算真 + 消费者假）
C4_INJECTION_ID = "test.inject.recoverable_no_consumer"


# ── 数据源装载 ───────────────────────────────────────────────────────────
def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_kpi_keys() -> List[str]:
    """从 KPI 定义提取全部 KPI 键（三处：kpi.py / platform_kpi.py / kpi_registry.json）。"""
    keys: List[str] = []
    # 1) backend/api/kpi.py —— KPI_TARGETS 常量
    kpi_py = ROOT / "backend" / "api" / "kpi.py"
    if kpi_py.is_file():
        m = re.search(r"KPI_TARGETS\s*=\s*\{(.*?)\}", kpi_py.read_text(encoding="utf-8"), re.S)
        if m:
            keys += re.findall(r'"([a-z_]+)"\s*:', m.group(1))
    # 2) backend/services/platform_kpi.py —— KPI_TARGETS 常量
    pk_py = ROOT / "backend" / "services" / "platform_kpi.py"
    if pk_py.is_file():
        m = re.search(r"KPI_TARGETS\s*=\s*\{(.*?)\}", pk_py.read_text(encoding="utf-8"), re.S)
        if m:
            keys += re.findall(r'"([a-z_]+)"\s*:', m.group(1))
    # 3) tools/metrics/kpi_registry.json —— kpis 键
    reg = _load_json(KPI_REGISTRY)
    keys += list((reg.get("kpis") or {}).keys())
    return list(dict.fromkeys(keys))


def load_test_patterns() -> Dict[str, List[str]]:
    """从 config/capabilities.json 读每能力的 test_patterns。"""
    cfg = _load_json(CAPABILITIES_CFG)
    out: Dict[str, List[str]] = {}
    for c in cfg.get("capabilities", []):
        cid = c.get("capability_id")
        if cid:
            out[cid] = list(c.get("test_patterns") or [])
    return out


def load_test_files() -> List[str]:
    """扫描 tests/ 目录，返回全部测试文件相对路径。"""
    tests_dir = ROOT / "tests"
    if not tests_dir.is_dir():
        return []
    return [str(p.relative_to(ROOT)) for p in tests_dir.rglob("test_*.py")]


def load_consumer_refs() -> List[str]:
    """消费者引用：依赖边（capability_semantics）+ backend/src 里的能力 id 引用。引用"""
    refs: List[str] = []
    # 1) 依赖边：capability_semantics.json 里 depends_on 指向的能力
    sem = _load_json(SEMANTICS_CFG)
    for c in sem.get("capabilities", []):
        for dep in c.get("depends_on") or []:
            refs.append(f"depends_on:{dep}")
    # 2) backend/src 里出现的能力 id（作为消费者/实现引用）
    for base in ("backend", "src"):
        d = ROOT / base
        if not d.is_dir():
            continue
        for p in d.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for cid in ("ai.predict", "methods.computation", "calc.resistance",
                        "calc.stability", "propeller.open_water"):
                if cid in txt:
                    refs.append(f"{base}:{p.relative_to(ROOT)}")
    return list(dict.fromkeys(refs))


# ── C4 负控注入 ───────────────────────────────────────────────────────────
def _c4_injection_entry() -> Dict[str, Any]:
    """构造 C4 负控注入条目：『可恢复但无消费者』。

    - KPI 锚点：真（注入一条含该 id 的 KPI 键）
    - 机器可算验收：真（注入一个匹配的测试文件）
    - 消费者：假（不注入任何消费者引用）
    """
    return {
        "id": C4_INJECTION_ID,
        "domain": "测试",
        "claimed_level": "NOT_SUPPORTED",
        "evidence": [],
        "note": "C4 负控注入：可恢复但无消费者，应判废弃。",
        "_test_injection": True,
    }


def _c4_kpi_keys() -> List[str]:
    """C4 注入的 KPI 键（含注入条目 id，使 Q1 为真）。"""
    return [f"kpi_{C4_INJECTION_ID}"]


def _c4_test_patterns() -> Dict[str, List[str]]:
    """C4 注入的测试模式（使 Q2 为真）。"""
    return {C4_INJECTION_ID: ["test_inject"]}


def _c4_test_files() -> List[str]:
    """C4 注入的测试文件（使 Q2 为真）。"""
    return ["tests/test_inject_recoverable_no_consumer.py"]


# ── 自检（C1-C4） ─────────────────────────────────────────────────────────
def _selfcheck(records: Sequence[Dict[str, Any]]) -> List[str]:
    """跑 C1-C4 自检，返回违规列表（空 = 全过）。"""
    violations: List[str] = []
    # C1 评估覆盖：≥3 条进入流程
    if len(records) < 3:
        violations.append(f"C1 评估覆盖：仅 {len(records)} 条进入流程（需 ≥3）")
    # C2 判定可复现：同一条目两次评估结果一致（由纯函数保证，这里做结构校验）
    #   —— 每条记录必须有 assessment 且三问字段齐全
    for r in records:
        a = r.get("assessment") or {}
        for q in ("q1_kpi_anchor", "q2_machine_accept", "q3_consumer"):
            if q not in a:
                violations.append(f"C2 判定可复现：{r.get('capability_id')} 缺 {q}")
    # C3 注销闭环：closed 条目 100% 带废弃理由与证据
    for r in records:
        if r.get("status") != "closed":
            violations.append(f"C3 注销闭环：{r.get('capability_id')} 未 closed")
        if not r.get("reason"):
            violations.append(f"C3 注销闭环：{r.get('capability_id')} 缺废弃理由")
        if not r.get("evidence"):
            violations.append(f"C3 注销闭环：{r.get('capability_id')} 缺证据链")
    # C4 负控：『可恢复但无消费者』→ 废弃（校验注入条目的判定）
    c4 = [r for r in records if r.get("capability_id") == C4_INJECTION_ID]
    if not c4:
        violations.append("C4 负控：未找到注入条目")
    else:
        r = c4[0]
        if r.get("decision") != "abandoned":
            violations.append(f"C4 负控：注入条目应判废弃，实际 {r.get('decision')}")
        if r.get("reason_code") != "ABANDON_NO_CONSUMER":
            violations.append(f"C4 负控：注入条目应命中 ABANDON_NO_CONSUMER，实际 {r.get('reason_code')}")
        a = r.get("assessment") or {}
        if not (a.get("q1_kpi_anchor") and a.get("q2_machine_accept") and not a.get("q3_consumer")):
            violations.append("C4 负控：注入条目的三问语义不符（应 Q1∧Q2 真、Q3 假）")
    return violations


# ── CLI ───────────────────────────────────────────────────────────────────
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NOT_SUPPORTED 关闭协议")
    ap.add_argument("--run", action="store_true", help="处理台账全部 NOT_SUPPORTED 并落盘")
    ap.add_argument("--apply", action="store_true", help="把关闭记录写回主台账（NOT_SUPPORTED→closed）")
    ap.add_argument("--verify", action="store_true", help="校验已落盘台账（C1-C4）")
    ap.add_argument("--out", type=str, default=str(OUT_LEDGER), help="输出路径")
    args = ap.parse_args(argv)

    if args.run:
        ledger = _load_json(LEDGER)
        if not ledger.get("capabilities"):
            print("ERR: 能力台账缺失或为空", file=sys.stderr)
            return 2
        kpi_keys = load_kpi_keys() + _c4_kpi_keys()
        patterns = load_test_patterns()
        patterns.update(_c4_test_patterns())
        test_files = load_test_files() + _c4_test_files()
        consumers = load_consumer_refs()
        proto = ClosureProtocol(
            kpi_keys=kpi_keys,
            test_patterns_map=patterns,
            test_files=test_files,
            consumer_refs=consumers,
        )
        # 真实条目 + C4 注入条目
        real_records = proto.run(ledger)
        c4_record = proto.process_entry(_c4_injection_entry())
        records = real_records + [c4_record]
        out = Path(args.out)
        write_closure_ledger(records, out)
        # 自检
        violations = _selfcheck([r.to_dict() for r in records])
        print(f"处理 {len(records)} 条 NOT_SUPPORTED（含 C4 注入）→ {out}")
        for r in records:
            tag = " [C4注入]" if r.capability_id == C4_INJECTION_ID else ""
            print(f"  {r.capability_id}: {r.decision} ({r.reason_code}){tag}")
        if violations:
            for v in violations:
                print(f"  VIOLATION: {v}")
            return 1
        print("C1-C4 自检全部通过")
        return 0

    if args.apply:
        # 把关闭记录写回主台账：给每条 NOT_SUPPORTED 条目加 closure 字段
        data = load_closure_ledger(Path(args.out))
        records = data.get("records") or []
        if not records:
            print("ERR: 关闭台账为空（先 --run）", file=sys.stderr)
            return 2
        ledger = _load_json(LEDGER)
        if not ledger.get("capabilities"):
            print("ERR: 主台账缺失或为空", file=sys.stderr)
            return 2
        by_id = {r["capability_id"]: r for r in records}
        updated = 0
        for cap in ledger["capabilities"]:
            if cap.get("claimed_level") == "NOT_SUPPORTED" and cap["id"] in by_id:
                cap["closure"] = {
                    "status": by_id[cap["id"]]["status"],
                    "decision": by_id[cap["id"]]["decision"],
                    "reason_code": by_id[cap["id"]]["reason_code"],
                    "reason": by_id[cap["id"]]["reason"],
                    "evidence": by_id[cap["id"]]["evidence"],
                    "closed_at": by_id[cap["id"]]["closed_at"],
                }
                updated += 1
        # 原子写回
        tmp = LEDGER.with_suffix(".tmp")
        tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(LEDGER)
        print(f"主台账更新：{updated} 条 NOT_SUPPORTED → closed（含 closure 字段）")
        return 0

    if args.verify:
        data = load_closure_ledger(Path(args.out))
        violations = _selfcheck(data.get("records") or [])
        if violations:
            for v in violations:
                print(f"  VIOLATION: {v}")
            return 1
        print(f"校验通过：{len(data.get('records') or [])} 条 closed 记录")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
