"""NOT_SUPPORTED 条目正式关闭协议 —— 核心机制（纯函数，可离线复算）。

协议四步（对应战役节点 P336W3-N05 的物理目标）：

1. **评估**（assess）：对每条 NOT_SUPPORTED 条目做三问可行性/价值评估
   - Q1 KPI 锚点：该能力是否出现在任一 KPI 定义键里（有 KPI 才值得恢复）
   - Q2 机器可算验收：是否存在匹配该能力 test_patterns 的测试/基准文件
     （能机器验证才谈得上"修好"）
   - Q3 消费者：是否存在下游消费者（依赖边 / 服务 / 报告引用）
     （有人用才有恢复的必要）
2. **判定**（decide）：可恢复 = Q1 ∧ Q2 ∧ Q3；任一为否 → 正式废弃。
   （C4 负控：『可恢复但无消费者』= Q1∧Q2 真、Q3 假 → 必须判废弃。）
3. **文档化**（document）：废弃/恢复理由、证据（含负证据）、影响面写入 ClosureRecord。
4. **注销**（close）：台账状态 NOT_SUPPORTED → closed，附证据链。

确定性（C2）：assess/decide 是输入数据的纯函数——同一条目、同一数据源
两次运行，评估与判定逐字节一致；时间戳只作关闭元数据，不参与判定。

零领域语义：KPI 键、测试模式、消费者集合全部由调用方注入（数据驱动），
本模块不硬编码任何域词条。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA = "capability-closure/1.0"
CLOSED = "closed"
RECOVERABLE = "recoverable"
ABANDONED = "abandoned"


# ── 数据模型 ────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Assessment:
    """三问评估结果（frozen：不可变，保证复算一致）。"""
    capability_id: str
    q1_kpi_anchor: bool
    q2_machine_accept: bool
    q3_consumer: bool
    kpi_hits: List[str] = field(default_factory=list)
    test_hits: List[str] = field(default_factory=list)
    consumer_hits: List[str] = field(default_factory=list)

    def all_yes(self) -> bool:
        return self.q1_kpi_anchor and self.q2_machine_accept and self.q3_consumer

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "q1_kpi_anchor": self.q1_kpi_anchor,
            "q2_machine_accept": self.q2_machine_accept,
            "q3_consumer": self.q3_consumer,
            "kpi_hits": sorted(self.kpi_hits),
            "test_hits": sorted(self.test_hits),
            "consumer_hits": sorted(self.consumer_hits),
        }


@dataclass(frozen=True)
class ClosureDecision:
    """判定结果：recoverable / abandoned + 理由码。"""
    capability_id: str
    decision: str  # RECOVERABLE | ABANDONED
    reason_code: str  # 机器可裁原因码（不吞成人话）
    assessment: Assessment

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "decision": self.decision,
            "reason_code": self.reason_code,
            "assessment": self.assessment.to_dict(),
        }


@dataclass
class ClosureRecord:
    """关闭记录：评估 + 判定 + 文档化 + 注销（含证据链）。"""
    capability_id: str
    decision: str
    reason_code: str
    reason: str
    evidence: List[Dict[str, Any]]
    impact: str
    assessment: Assessment
    closed_at: str = ""
    status: str = CLOSED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "status": self.status,
            "decision": self.decision,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "impact": self.impact,
            "evidence": self.evidence,
            "assessment": self.assessment.to_dict(),
            "closed_at": self.closed_at,
        }


# ── 评估（三问） ─────────────────────────────────────────────────────────
def _kpi_anchor(capability_id: str, kpi_keys: Iterable[str]) -> tuple[bool, List[str]]:
    """Q1：能力 id 是否出现在任一 KPI 定义键里。"""
    hits = [k for k in kpi_keys if capability_id in k or k in capability_id]
    return bool(hits), hits


def _machine_accept(capability_id: str, test_patterns: Sequence[str],
                    test_files: Iterable[str]) -> tuple[bool, List[str]]:
    """Q2：是否存在匹配 test_patterns 的测试/基准文件。

    匹配规则：测试文件名（basename）包含任一 test_pattern 子串。
    纯字符串匹配，不读文件内容——保证离线可复算、无 IO 依赖。
    """
    hits: List[str] = []
    for f in test_files:
        base = Path(f).name.lower()
        for pat in test_patterns:
            if pat.lower() in base:
                hits.append(f)
                break
    return bool(hits), list(dict.fromkeys(hits))


def _consumer(capability_id: str, consumer_refs: Iterable[str]) -> tuple[bool, List[str]]:
    """Q3：是否存在下游消费者（依赖边 / 服务 / 报告引用）。"""
    hits = [r for r in consumer_refs if capability_id in r]
    return bool(hits), hits


def assess(capability_id: str, *, kpi_keys: Iterable[str] = (),
           test_patterns: Sequence[str] = (), test_files: Iterable[str] = (),
           consumer_refs: Iterable[str] = ()) -> Assessment:
    """三问评估（纯函数）。"""
    q1, kpi_hits = _kpi_anchor(capability_id, kpi_keys)
    q2, test_hits = _machine_accept(capability_id, test_patterns, test_files)
    q3, consumer_hits = _consumer(capability_id, consumer_refs)
    return Assessment(
        capability_id=capability_id,
        q1_kpi_anchor=q1,
        q2_machine_accept=q2,
        q3_consumer=q3,
        kpi_hits=kpi_hits,
        test_hits=test_hits,
        consumer_hits=consumer_hits,
    )


# ── 判定 ─────────────────────────────────────────────────────────────────
def decide(assessment: Assessment) -> ClosureDecision:
    """判定：可恢复 = 三问全真；任一为否 → 正式废弃。

    理由码（机器可裁）：
      - RECOVERABLE_ALL_YES     三问全真 → 生成恢复任务
      - ABANDON_NO_KPI          Q1 假（无 KPI 锚点）
      - ABANDON_NO_ACCEPT       Q2 假（无机器可算验收）
      - ABANDON_NO_CONSUMER     Q3 假（无消费者）—— C4 负控必须命中此码
    """
    if assessment.all_yes():
        return ClosureDecision(
            capability_id=assessment.capability_id,
            decision=RECOVERABLE,
            reason_code="RECOVERABLE_ALL_YES",
            assessment=assessment,
        )
    if not assessment.q1_kpi_anchor:
        code = "ABANDON_NO_KPI"
    elif not assessment.q2_machine_accept:
        code = "ABANDON_NO_ACCEPT"
    else:
        code = "ABANDON_NO_CONSUMER"
    return ClosureDecision(
        capability_id=assessment.capability_id,
        decision=ABANDONED,
        reason_code=code,
        assessment=assessment,
    )


# ── 文档化 ───────────────────────────────────────────────────────────────
def _reason_text(decision: ClosureDecision) -> str:
    """把理由码展开成人读理由（证据从 assessment 注入，零手抄）。"""
    a = decision.assessment
    if decision.decision == RECOVERABLE:
        return (
            f"三问全真：KPI 锚点 {len(a.kpi_hits)} 处、机器可算验收 {len(a.test_hits)} 处、"
            f"消费者 {len(a.consumer_hits)} 处 → 生成恢复任务。"
        )
    parts = []
    if not a.q1_kpi_anchor:
        parts.append("无 KPI 锚点（能力 id 未出现在任何 KPI 定义键）")
    if not a.q2_machine_accept:
        parts.append("无机器可算验收（无匹配测试/基准文件）")
    if not a.q3_consumer:
        parts.append("无消费者（无依赖边/服务/报告引用）")
    return "；".join(parts) + " → 正式废弃。"


def _evidence_chain(decision: ClosureDecision, source_refs: Mapping[str, str]) -> List[Dict[str, Any]]:
    """证据链：每条证据 = {kind, ref, sha256}（sha256 对 ref 规范化后求值）。

    含**负证据**：三问中任一为否，也落一条「absent」证据（证明该问确实无命中），
    保证废弃条目 100% 有证据链（C3）。
    """
    a = decision.assessment
    out: List[Dict[str, Any]] = []
    # 正证据：命中的 KPI / 测试 / 消费者
    for k in a.kpi_hits:
        ref = source_refs.get("kpi", "kpi_registry")
        out.append({"kind": "kpi_anchor", "ref": f"{ref}:{k}",
                    "sha256": _sha(f"{ref}:{k}")})
    for t in a.test_hits:
        ref = source_refs.get("test", "tests")
        out.append({"kind": "machine_accept", "ref": f"{ref}:{t}",
                    "sha256": _sha(f"{ref}:{t}")})
    for c in a.consumer_hits:
        ref = source_refs.get("consumer", "capability_semantics")
        out.append({"kind": "consumer", "ref": f"{ref}:{c}",
                    "sha256": _sha(f"{ref}:{c}")})
    # 负证据：三问中任一为否 → 落 absent 证据
    if not a.q1_kpi_anchor:
        ref = source_refs.get("kpi", "kpi_registry")
        out.append({"kind": "kpi_anchor_absent", "ref": f"{ref}:no_match",
                    "sha256": _sha(f"{ref}:no_match:{a.capability_id}")})
    if not a.q2_machine_accept:
        ref = source_refs.get("test", "tests")
        out.append({"kind": "machine_accept_absent", "ref": f"{ref}:no_match",
                    "sha256": _sha(f"{ref}:no_match:{a.capability_id}")})
    if not a.q3_consumer:
        ref = source_refs.get("consumer", "capability_semantics")
        out.append({"kind": "consumer_absent", "ref": f"{ref}:no_match",
                    "sha256": _sha(f"{ref}:no_match:{a.capability_id}")})
    return out


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def document(decision: ClosureDecision, *, impact: str = "",
             source_refs: Optional[Mapping[str, str]] = None) -> ClosureRecord:
    """文档化：废弃/恢复理由 + 证据链（含负证据） + 影响面 → ClosureRecord。"""
    src = source_refs or {"kpi": "kpi_registry", "test": "tests", "consumer": "capability_semantics"}
    return ClosureRecord(
        capability_id=decision.capability_id,
        decision=decision.decision,
        reason_code=decision.reason_code,
        reason=_reason_text(decision),
        evidence=_evidence_chain(decision, src),
        impact=impact,
        assessment=decision.assessment,
    )


# ── 注销（台账更新） ─────────────────────────────────────────────────────
def close(record: ClosureRecord, *, now: Optional[str] = None) -> ClosureRecord:
    """注销：把记录标记为 closed（附关闭时间戳）。

    幂等：已 closed 的记录再次 close 不改变内容（只刷新时间戳）。
    """
    record.status = CLOSED
    record.closed_at = now or datetime.now(timezone.utc).isoformat()
    return record


# ── 协议编排 ─────────────────────────────────────────────────────────────
class ClosureProtocol:
    """NOT_SUPPORTED 关闭协议：评估 → 判定 → 文档化 → 注销。

    用法：
        proto = ClosureProtocol(kpi_keys=..., test_patterns=..., test_files=...,
                                consumer_refs=...)
        records = proto.run(capability_ledger)   # 处理全部 NOT_SUPPORTED 条目
    """

    def __init__(self, *, kpi_keys: Iterable[str] = (),
                 test_patterns_map: Mapping[str, Sequence[str]] = None,
                 test_files: Iterable[str] = (),
                 consumer_refs: Iterable[str] = (),
                 source_refs: Optional[Mapping[str, str]] = None):
        self.kpi_keys = list(kpi_keys)
        self.test_patterns_map = dict(test_patterns_map or {})
        self.test_files = list(test_files)
        self.consumer_refs = list(consumer_refs)
        self.source_refs = source_refs

    def process_entry(self, capability: Mapping[str, Any],
                      *, now: Optional[str] = None) -> ClosureRecord:
        """处理单条能力（须为 NOT_SUPPORTED 或显式注入）。"""
        cid = capability["id"]
        patterns = self.test_patterns_map.get(cid, [])
        a = assess(
            cid,
            kpi_keys=self.kpi_keys,
            test_patterns=patterns,
            test_files=self.test_files,
            consumer_refs=self.consumer_refs,
        )
        d = decide(a)
        rec = document(d, impact=capability.get("note", ""), source_refs=self.source_refs)
        return close(rec, now=now)

    def run(self, ledger: Mapping[str, Any]) -> List[ClosureRecord]:
        """处理台账里全部 NOT_SUPPORTED 条目，返回关闭记录列表。"""
        records = []
        for cap in ledger.get("capabilities", []):
            if cap.get("claimed_level") == "NOT_SUPPORTED":
                records.append(self.process_entry(cap))
        return records


def run_closure(ledger: Mapping[str, Any], *, kpi_keys: Iterable[str] = (),
                test_patterns_map: Mapping[str, Sequence[str]] = None,
                test_files: Iterable[str] = (),
                consumer_refs: Iterable[str] = (),
                source_refs: Optional[Mapping[str, str]] = None) -> List[ClosureRecord]:
    """一键跑完整协议（便捷入口）。"""
    proto = ClosureProtocol(
        kpi_keys=kpi_keys,
        test_patterns_map=test_patterns_map,
        test_files=test_files,
        consumer_refs=consumer_refs,
        source_refs=source_refs,
    )
    return proto.run(ledger)


# ── 持久化 ───────────────────────────────────────────────────────────────
def write_closure_ledger(records: Sequence[ClosureRecord], path: str | Path) -> Path:
    """把关闭记录落盘为 closure_ledger.json（原子写）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(records),
        "records": [r.to_dict() for r in records],
    }
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(p)
    return p


def load_closure_ledger(path: str | Path) -> Dict[str, Any]:
    """读取 closure_ledger.json（缺失 → 空台账）。"""
    p = Path(path)
    if not p.is_file():
        return {"schema": SCHEMA, "generated_at": "", "count": 0, "records": []}
    return json.loads(p.read_text(encoding="utf-8"))
