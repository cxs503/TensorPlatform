"""capability_ledger_auto — 能力台账自动升账机制（零领域语义）

三件套齐备 → WITHHELD→REAL 翻绿；工件篡改或复核失败 → 回滚 WITHHELD。

模块结构
--------
* :mod:`.evidence`   —— 证据链数据结构 + 三道门（判据 / sha256 / 独立复核）
* :mod:`.promoter`   —— 自动升账引擎（读台账 → 三门裁决 → 写 auto_promotion 字段 → 审计日志）
* :mod:`.cli`        —— 命令行入口（register / promote / verify / rollback / status）

设计铁律
--------
* 零领域语义：本包不硬编码任何能力名 / 域词条 / 物理判据；能力 slug、
  判据、工件路径全部由调用方（验证节点 report.json）注入。
* 防篡改：工件 sha256 登记后，任何字节变化 → 升账回滚 + 审计日志。
* 独立复核：复核节点 node_id 必须不同于原验证节点 node_id。
* 向后兼容：既有 REAL 能力不受 auto_promotion 字段影响。
"""
from __future__ import annotations

from .evidence import (
    ArtifactTamperError,
    EvidenceChain,
    GateResult,
    ReviewGateError,
    VerdictGateError,
    check_artifact_sha256,
    check_independent_review,
    check_verdicts,
)
from .promoter import AutoPromoter, PromotionDecision

__all__ = [
    "ArtifactTamperError",
    "AutoPromoter",
    "EvidenceChain",
    "GateResult",
    "PromotionDecision",
    "ReviewGateError",
    "VerdictGateError",
    "check_artifact_sha256",
    "check_independent_review",
    "check_verdicts",
]
