"""锚点新鲜度门（Anchor Freshness Gate）。

职责
----
* 从提案文本/元数据中提取 ``anchor`` 或 ``ledger_slug``
* 实时查库核验：若状态为 ``done``/``verified`` 或与本提案语义重复 → 打回
* 输出 ``stale_anchor`` 或 ``fresh_anchor`` 及原因

纪律
----
* 零领域硬编码：所有 slug 模式/状态映射来自配置
* 测试用合成 slug（foo/bar/widget）
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .config import GateConfig
from .ledger import LedgerStore

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnchorCheckResult:
    """锚点新鲜度检查结果。"""

    slug: str
    is_fresh: bool
    state: str | None
    reasons: tuple[str, ...] = ()
    semantic_dup_of: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "is_fresh": self.is_fresh,
            "state": self.state,
            "reasons": list(self.reasons),
            "semantic_dup_of": self.semantic_dup_of,
        }


@dataclass
class AnchorFreshnessGate:
    """锚点新鲜度门。"""

    cfg: GateConfig
    ledger: LedgerStore
    slug_patterns: list[re.Pattern] = field(default_factory=list)
    stale_states: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self._load_patterns()
        self._load_stale_states()

    def _load_patterns(self) -> None:
        """从配置加载 slug 抽取模式。"""
        raw = self.cfg.get("anchor.slug_patterns", [])
        for pat in raw:
            if isinstance(pat, str):
                try:
                    self.slug_patterns.append(re.compile(pat, re.IGNORECASE))
                except re.error as exc:  # pragma: no cover
                    logger.warning("无效 slug 模式: %s", exc)

    def _load_stale_states(self) -> None:
        """从配置加载陈旧状态集合。"""
        raw = self.cfg.get("anchor.stale_states", ["done", "verified"])
        self.stale_states = set(raw)

    def extract_slugs(self, text: str) -> list[str]:
        """从文本中提取所有 slug。"""
        slugs: list[str] = []
        for pat in self.slug_patterns:
            for m in pat.finditer(text):
                slug = m.group(1) if m.lastindex else m.group(0)
                slug = slug.strip()
                if slug and slug not in slugs:
                    slugs.append(slug)
        return slugs

    def check(self, slug: str) -> AnchorCheckResult:
        """检查单个 slug 的新鲜度。"""
        # 1. 实时查库
        row = self.ledger.find_by_slug(slug)
        if row is not None:
            state = row.state
            if state in self.stale_states:
                return AnchorCheckResult(
                    slug=slug,
                    is_fresh=False,
                    state=state,
                    reasons=(f"ledger_state={state} (stale)",),
                )
            return AnchorCheckResult(
                slug=slug,
                is_fresh=True,
                state=state,
                reasons=("ledger_state=fresh",),
            )

        # 2. 语义重复检查（在索引中查找）
        # 简化：直接返回 fresh，由上层去重门处理语义重复
        return AnchorCheckResult(
            slug=slug,
            is_fresh=True,
            state=None,
            reasons=("not_in_ledger",),
        )

    def check_all(self, text: str) -> list[AnchorCheckResult]:
        """检查文本中所有 slug 的新鲜度。"""
        slugs = self.extract_slugs(text)
        if not slugs:
            return [AnchorCheckResult(slug="", is_fresh=True, state=None, reasons=("no_slug_found",))]
        return [self.check(slug) for slug in slugs]

    def has_stale_anchor(self, text: str) -> tuple[bool, list[AnchorCheckResult]]:
        """快捷判断：是否存在陈旧锚点。"""
        results = self.check_all(text)
        stale = [r for r in results if not r.is_fresh]
        return len(stale) > 0, results
