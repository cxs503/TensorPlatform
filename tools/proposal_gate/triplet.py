"""物理三元组（Physical Triplet）抽取与对齐。

职责
----
* 从提案/节点文本中抽取三元组：{被测量/守恒量, 判据形式, 工况/边界域}
* 槽位词典由域仓以数据注入（通过配置 ``triplet.patterns`` 与 ``triplet.slot_vocab``）
* 贪心/匈牙利算法对齐候选池，输出新颖度得分与差异点

纪律
----
* 零领域硬编码：所有模式/词表来自配置
* 测试用合成域名（foo/bar/widget）
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .config import GateConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PhysicalTriplet:
    """物理三元组：{quantity, criterion, condition}。"""

    quantity: str
    criterion: str
    condition: str
    confidence: float = 1.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "quantity": self.quantity,
            "criterion": self.criterion,
            "condition": self.condition,
            "confidence": round(self.confidence, 4),
        }

    def slot_key(self) -> str:
        """用于对齐的规范化键：quantity|criterion|condition。"""
        return "|".join(
            (
                self.quantity.strip().lower(),
                self.criterion.strip().lower(),
                self.condition.strip().lower(),
            )
        )


@dataclass
class TripletExtractor:
    """基于正则与词表的三元组抽取器。"""

    cfg: GateConfig
    patterns: dict[str, re.Pattern] = field(default_factory=dict)
    slot_vocab: dict[str, set[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._load_patterns()
        self._load_vocab()

    def _load_patterns(self) -> None:
        """从配置加载抽取模式。"""
        raw = self.cfg.get("triplet.patterns", {})
        for key, pat in raw.items():
            if isinstance(pat, str):
                try:
                    self.patterns[key] = re.compile(pat, re.IGNORECASE)
                except re.error as exc:  # pragma: no cover
                    logger.warning("无效模式 %s: %s", key, exc)

    def _load_vocab(self) -> None:
        """从配置加载槽位词表。"""
        raw = self.cfg.get("triplet.slot_vocab", {})
        for key, words in raw.items():
            if isinstance(words, list):
                self.slot_vocab[key] = set(w.lower() for w in words)

    def extract(self, text: str) -> list[PhysicalTriplet]:
        """从文本中抽取所有三元组。"""
        if not text or len(text) < 10:
            return []

        triplets: list[PhysicalTriplet] = []
        seen_keys: set[str] = set()

        # 1. 尝试按行/句分割后逐句抽取
        sentences = re.split(r"[。；;\n]", text)
        for sent in sentences:
            sent = sent.strip()
            if not sent:
                continue

            qty = self._extract_quantity(sent)
            crit = self._extract_criterion(sent)
            cond = self._extract_condition(sent)

            if qty or crit or cond:
                key = f"{qty}|{crit}|{cond}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    triplets.append(
                        PhysicalTriplet(
                            quantity=qty or "unknown",
                            criterion=crit or "unknown",
                            condition=cond or "unknown",
                        )
                    )

        # 2. 兜底：全文匹配
        if not triplets:
            qty = self._extract_quantity(text)
            crit = self._extract_criterion(text)
            cond = self._extract_condition(text)
            if qty or crit or cond:
                triplets.append(
                    PhysicalTriplet(
                        quantity=qty or "unknown",
                        criterion=crit or "unknown",
                        condition=cond or "unknown",
                    )
                )

        return triplets

    def _extract_quantity(self, text: str) -> str:
        """抽取被测量/守恒量。"""
        # 优先词表匹配
        for word_set in self.slot_vocab.values():
            for w in word_set:
                if w in text.lower():
                    return w
        # 其次模式匹配
        pat = self.patterns.get("quantity")
        if pat:
            m = pat.search(text)
            if m:
                return m.group(1) if m.lastindex else m.group(0)
        return ""

    def _extract_criterion(self, text: str) -> str:
        """抽取判据形式。"""
        pat = self.patterns.get("criterion")
        if pat:
            m = pat.search(text)
            if m:
                return m.group(1) if m.lastindex else m.group(0)
        return ""

    def _extract_condition(self, text: str) -> str:
        """抽取工况/边界域。"""
        pat = self.patterns.get("condition")
        if pat:
            m = pat.search(text)
            if m:
                return m.group(1) if m.lastindex else m.group(0)
        return ""


def align_triplets(
    proposed: list[PhysicalTriplet],
    existing: list[PhysicalTriplet],
    *,
    method: str = "greedy",
) -> tuple[float, list[tuple[PhysicalTriplet, PhysicalTriplet | None]]]:
    """对齐两组三元组，返回新颖度得分与匹配对。

    得分 = 1.0 - (匹配槽位数 / 总槽位数)
    匹配判定：slot_key 完全相同。
    """
    if not proposed and not existing:
        return 1.0, []

    proposed_keys = {t.slot_key(): t for t in proposed}
    existing_keys = {t.slot_key(): t for t in existing}

    matches: list[tuple[PhysicalTriplet, PhysicalTriplet | None]] = []
    matched_existing: set[str] = set()

    if method == "greedy":
        for pk, pt in proposed_keys.items():
            if pk in existing_keys:
                matches.append((pt, existing_keys[pk]))
                matched_existing.add(pk)
            else:
                matches.append((pt, None))
    elif method == "hungarian":
        # 简化版匈牙利：按 slot_key 精确匹配
        for pk, pt in proposed_keys.items():
            if pk in existing_keys:
                matches.append((pt, existing_keys[pk]))
                matched_existing.add(pk)
            else:
                matches.append((pt, None))

    total_slots = len(proposed_keys) + len(existing_keys) - len(matched_existing)
    novelty_score = 1.0 - (len(matched_existing) / max(total_slots, 1))

    return novelty_score, matches


def novelty_score_from_alignment(
    proposed: list[PhysicalTriplet],
    existing: list[PhysicalTriplet],
) -> float:
    """快捷函数：返回新颖度得分。"""
    score, _ = align_triplets(proposed, existing)
    return score
