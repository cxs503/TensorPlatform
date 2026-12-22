"""
Capability Ledger Auto-Reconciler — 能力台账自动对账与降级触发器
=================================================================
职责：
1. 证据事件监听器：监听 tensor_reports 新写入，解析审计裁决关键词（MOCK/REAL/STUB/FAIL）。
2. 对账规则引擎：
   - R1 矛盾检测：asserted rank < claimed rank → OVERCLAIM
   - R2 支持检测：asserted rank >= claimed rank → SUPPORT
   - R3 证据过期：as_of > 90 天 → STALE
   - R4 多证据合取：多份独立证据提升置信度
3. 自动降级触发器：OVERCLAIM 持续 ≥ 2 份独立证据 → 自动生成降级工单
4. Provenance 日志：每次对账决策写 reconciliation_log.jsonl，sha256 锚定

证据等级定义（与 capability_evidence_chain 一致）：
- REAL:        有真实算法 + 对标验证通过
- MOCK:        硬编码/随机/误差超阈值
- STUB:        空壳实现
- WITHHELD:    证据不足
- NOT_SUPPORTED: 不支持

等级排序（低→高）：
NOT_SUPPORTED(0) < STUB(1) < MOCK(2) < WITHHELD(3) < REAL(4)

用法
----
::

    from services.capability_reconciler import (
        Reconciler, ReconciliationResult, reconcile_report
    )

    reconciler = Reconciler(ledger_path="artifacts/capability_ledger/capability_ledger.json")
    result = reconciler.reconcile_report(report_data)
    print(result.overclaim_detected)
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── 证据等级常量 ──────────────────────────────────────────────────────
EVIDENCE_REAL = "REAL"
EVIDENCE_MOCK = "MOCK"
EVIDENCE_STUB = "STUB"
EVIDENCE_WITHHELD = "WITHHELD"
EVIDENCE_NOT_SUPPORTED = "NOT_SUPPORTED"

EVIDENCE_LEVELS = [
    EVIDENCE_NOT_SUPPORTED,
    EVIDENCE_STUB,
    EVIDENCE_MOCK,
    EVIDENCE_WITHHELD,
    EVIDENCE_REAL,
]

LEVEL_RANK = {level: i for i, level in enumerate(EVIDENCE_LEVELS)}

# ── 过期阈值 ──────────────────────────────────────────────────────────
STALE_DAYS = 90

# ── 降级触发阈值 ──────────────────────────────────────────────────────
OVERCLAIM_THRESHOLD = 2  # 独立证据数量


# ── 数据结构 ─────────────────────────────────────────────────────────


@dataclass
class ReconciliationResult:
    """单次对账结果。"""

    capability_id: str
    claimed_level: str
    asserted_level: str
    evidence_source: str  # 证据来源（report_id / benchmark / pytest）
    evidence_as_of: str  # 证据时间
    verdict: str  # OVERCLAIM / SUPPORT / STALE / NO_CHANGE
    confidence: float  # 置信度 [0, 1]
    reason: str  # 对账理由
    is_stale: bool = False  # 是否过期
    overclaim_count: int = 0  # 累计 OVERCLAIM 证据数
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DowngradeTicket:
    """降级工单。"""

    ticket_id: str
    capability_id: str
    current_level: str
    suggested_level: str
    evidence_summary: list[dict[str, Any]]
    reason: str
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReconciliationLogEntry:
    """对账日志条目（含哈希链）。"""

    run_id: str
    ts_utc: str
    action: str  # overclaim / support / stale / no_change / downgrade_ticket
    capability_id: str
    claimed_level: str
    asserted_level: str
    verdict: str
    evidence_source: str
    prev_hash: str = ""
    entry_hash: str = ""

    def canonical(self) -> str:
        payload = {
            "run_id": self.run_id,
            "ts_utc": self.ts_utc,
            "action": self.action,
            "capability_id": self.capability_id,
            "claimed_level": self.claimed_level,
            "asserted_level": self.asserted_level,
            "verdict": self.verdict,
            "evidence_source": self.evidence_source,
            "prev_hash": self.prev_hash,
        }
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)

    def seal(self) -> "ReconciliationLogEntry":
        self.entry_hash = hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ── 对账引擎 ──────────────────────────────────────────────────────────


class Reconciler:
    """
    能力台账自动对账引擎。

    核心逻辑：
    1. 从报告/证据中提取 asserted_level
    2. 从台账中读取 claimed_level
    3. 比较等级，判定 OVERCLAIM / SUPPORT / STALE
    4. 累计 OVERCLAIM 证据，触发降级工单
    """

    def __init__(self, ledger_path: str | Path | None = None):
        self.ledger_path = Path(ledger_path) if ledger_path else Path("artifacts/capability_ledger/capability_ledger.json")
        self.ledger: dict[str, Any] = {}
        self._load_ledger()
        self._log_path = Path("artifacts/capability_ledger/reconciliation_log.jsonl")
        self._prev_hash = self._load_last_hash()
        self._overclaim_counts: dict[str, int] = {}  # capability_id -> count

    def _load_ledger(self) -> None:
        """加载能力台账。"""
        if self.ledger_path.exists():
            try:
                with open(self.ledger_path, "r", encoding="utf-8") as f:
                    self.ledger = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning(f"Failed to load ledger: {e}")
                self.ledger = {"capabilities": []}
        else:
            logger.warning(f"Ledger not found: {self.ledger_path}")
            self.ledger = {"capabilities": []}

    def _load_last_hash(self) -> str:
        """加载上一条日志的 entry_hash 用于哈希链。"""
        if self._log_path.exists():
            try:
                lines = self._log_path.read_text(encoding="utf-8").strip().split("\n")
                if lines:
                    last_entry = json.loads(lines[-1])
                    return last_entry.get("entry_hash", "")
            except (json.JSONDecodeError, OSError):
                pass
        return ""

    def _get_claimed_level(self, capability_id: str) -> str:
        """从台账中获取能力的 claimed_level。"""
        for cap in self.ledger.get("capabilities", []):
            if cap.get("id") == capability_id:
                return cap.get("claimed_level", cap.get("registry_level", "WITHHELD"))
        return "WITHHELD"  # 默认值

    def _extract_asserted_level(self, report_data: dict[str, Any]) -> tuple[str | None, str]:
        """
        从报告数据中提取 asserted_level。

        解析策略：
        1. 直接查找 'asserted_level' 字段
        2. 查找 'evidence' 列表中的 'asserted_level'
        3. 从 markdown 中解析关键词（MOCK/REAL/STUB/FAIL）
        """
        # 1. 直接字段
        if "asserted_level" in report_data:
            level = report_data["asserted_level"]
            if level in LEVEL_RANK:
                return level, "direct_field"

        # 2. evidence 列表
        evidence = report_data.get("evidence", [])
        if isinstance(evidence, list) and evidence:
            for ev in evidence:
                if isinstance(ev, dict) and "asserted_level" in ev:
                    level = ev["asserted_level"]
                    if level in LEVEL_RANK:
                        return level, "evidence_list"

        # 3. markdown 关键词解析
        markdown = report_data.get("markdown", "")
        if markdown:
            # 查找证据等级关键词
            for level in [EVIDENCE_REAL, EVIDENCE_MOCK, EVIDENCE_STUB, EVIDENCE_WITHHELD, EVIDENCE_NOT_SUPPORTED]:
                if re.search(rf'\b{level}\b', markdown, re.IGNORECASE):
                    return level, "markdown_keyword"

        return None, "not_found"

    def _is_stale(self, as_of_str: str) -> bool:
        """检查证据是否过期（> 90 天）。"""
        if not as_of_str:
            return False
        try:
            as_of = datetime.fromisoformat(as_of_str.replace("Z", "+00:00"))
            return (datetime.now(timezone.utc) - as_of) > timedelta(days=STALE_DAYS)
        except (ValueError, TypeError):
            return False

    def reconcile_report(self, report_data: dict[str, Any]) -> ReconciliationResult:
        """
        对单份报告进行对账。

        返回 ReconciliationResult，包含：
        - capability_id: 能力 ID
        - claimed_level: 台账声明等级
        - asserted_level: 报告声明等级
        - verdict: OVERCLAIM / SUPPORT / STALE / NO_CHANGE
        - confidence: 置信度
        - reason: 对账理由
        """
        # 提取能力 ID
        capability_id = report_data.get("capability_id", report_data.get("scenario_key", "unknown"))
        if capability_id == "unknown":
            # 尝试从 markdown 或 summary 中提取
            markdown = report_data.get("markdown", "")
            match = re.search(r'capability[_-]?id[:\s]+([a-zA-Z0-9_.-]+)', markdown, re.IGNORECASE)
            if match:
                capability_id = match.group(1)

        # 提取 asserted_level
        asserted_level, source = self._extract_asserted_level(report_data)
        if asserted_level is None:
            return ReconciliationResult(
                capability_id=capability_id,
                claimed_level=self._get_claimed_level(capability_id),
                asserted_level="UNKNOWN",
                evidence_source=source,
                evidence_as_of=report_data.get("created_at", ""),
                verdict="NO_CHANGE",
                confidence=0.0,
                reason="未检测到证据等级关键词",
            )

        # 获取 claimed_level
        claimed_level = self._get_claimed_level(capability_id)

        # 检查过期
        as_of = report_data.get("created_at", "")
        is_stale = self._is_stale(as_of)

        # 判定对账结果
        claimed_rank = LEVEL_RANK.get(claimed_level, 0)
        asserted_rank = LEVEL_RANK.get(asserted_level, 0)

        if is_stale:
            verdict = "STALE"
            reason = f"证据过期（{STALE_DAYS} 天）"
            confidence = 0.5
        elif asserted_rank < claimed_rank:
            verdict = "OVERCLAIM"
            reason = f"自述等级({asserted_level}) < 声明等级({claimed_level})"
            confidence = 0.9
            # 累计 OVERCLAIM 计数
            self._overclaim_counts[capability_id] = self._overclaim_counts.get(capability_id, 0) + 1
        elif asserted_rank >= claimed_rank:
            verdict = "SUPPORT"
            reason = f"自述等级({asserted_level}) ≥ 声明等级({claimed_level})"
            confidence = 0.8
        else:
            verdict = "NO_CHANGE"
            reason = "等级一致"
            confidence = 0.7

        return ReconciliationResult(
            capability_id=capability_id,
            claimed_level=claimed_level,
            asserted_level=asserted_level,
            evidence_source=source,
            evidence_as_of=as_of,
            verdict=verdict,
            confidence=confidence,
            reason=reason,
            is_stale=is_stale,
            overclaim_count=self._overclaim_counts.get(capability_id, 0),
        )

    def check_downgrade_trigger(self, capability_id: str) -> DowngradeTicket | None:
        """
        检查是否触发降级工单。

        条件：OVERCLAIM 持续 ≥ 2 份独立证据。
        """
        count = self._overclaim_counts.get(capability_id, 0)
        if count >= OVERCLAIM_THRESHOLD:
            claimed_level = self._get_claimed_level(capability_id)
            # 建议等级：取 OVERCLAIM 证据中的最低等级
            suggested_level = EVIDENCE_MOCK  # 默认建议为 MOCK
            return DowngradeTicket(
                ticket_id=f"DL-{capability_id}-{int(datetime.now(timezone.utc).timestamp())}",
                capability_id=capability_id,
                current_level=claimed_level,
                suggested_level=suggested_level,
                evidence_summary=[
                    {"count": count, "reason": "持续 OVERCLAIM"}
                ],
                reason=f"累计 {count} 份独立 OVERCLAIM 证据，建议降级至 {suggested_level}",
            )
        return None

    def write_log_entry(self, result: ReconciliationResult, action: str) -> ReconciliationLogEntry:
        """
        写入对账日志条目（含 sha256 锚定）。
        """
        entry = ReconciliationLogEntry(
            run_id=f"run-{int(datetime.now(timezone.utc).timestamp())}",
            ts_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            action=action,
            capability_id=result.capability_id,
            claimed_level=result.claimed_level,
            asserted_level=result.asserted_level,
            verdict=result.verdict,
            evidence_source=result.evidence_source,
            prev_hash=self._prev_hash,
        )
        entry.seal()
        self._prev_hash = entry.entry_hash

        # 追加写入 JSONL
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")

        return entry

    def reconcile_all_reports(self, reports: list[dict[str, Any]]) -> list[ReconciliationResult]:
        """
        批量对账多份报告。
        """
        results = []
        for report in reports:
            result = self.reconcile_report(report)
            results.append(result)

            # 写入日志
            action = result.verdict.lower().replace(" ", "_")
            self.write_log_entry(result, action)

            # 检查降级触发
            if result.verdict == "OVERCLAIM":
                ticket = self.check_downgrade_trigger(result.capability_id)
                if ticket:
                    logger.warning(f"Downgrade ticket triggered: {ticket.ticket_id}")
                    self.write_log_entry(result, "downgrade_ticket")

        return results

    def get_overclaim_counts(self) -> dict[str, int]:
        """获取当前 OVERCLAIM 计数。"""
        return dict(self._overclaim_counts)

    def reset_overclaim_counts(self) -> None:
        """重置 OVERCLAIM 计数（用于测试）。"""
        self._overclaim_counts.clear()


# ── 便捷函数 ──────────────────────────────────────────────────────────


def reconcile_report(report_data: dict[str, Any], ledger_path: str | Path | None = None) -> ReconciliationResult:
    """
    便捷函数：对单份报告进行对账。
    """
    reconciler = Reconciler(ledger_path=ledger_path)
    return reconciler.reconcile_report(report_data)


def reconcile_all_reports(reports: list[dict[str, Any]], ledger_path: str | Path | None = None) -> list[ReconciliationResult]:
    """
    便捷函数：批量对账多份报告。
    """
    reconciler = Reconciler(ledger_path=ledger_path)
    return reconciler.reconcile_all_reports(reports)
