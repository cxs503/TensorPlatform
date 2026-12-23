"""
能力台账新鲜度监控器（Capability Evidence Freshness Monitor）

设计目标（零领域语义：只认模式/阈值/结构，不含任何船舶/冰区域词条）
====================================================================
本模块实现能力台账的新鲜度闭环管理：

1. 能力-文件映射表（CapabilityFileMap）：capability_id → [file_paths]
2. Git 变更检测（GitChangeDetector）：监控 backend/services/ 和 backend/api/ 下关键文件的 git 变更
3. 重评估触发（ReverifyTrigger）：当能力相关文件变更时，自动将该能力标记为 REVERIFY
4. 过期自动降级（ExpirationDowngrader）：证据超过 N 天未更新的能力自动从 REAL 降为 WITHHELD

证据等级定义
============
- REAL:        有真实算法 + 对标验证通过
- MOCK:        硬编码/随机/误差超阈值
- STUB:        空壳实现
- WITHHELD:    证据不足（或过期降级）
- NOT_SUPPORTED: 不支持
- REVERIFY:    待重新评估（代码变更触发）

用法
----
::

    from services.capability_freshness_monitor import FreshnessMonitor

    monitor = FreshnessMonitor(
        repo_root="/path/to/repo",
        ledger_path="artifacts/capability_ledger/capability_ledger.json",
        freshness_days=90,
    )
    report = monitor.run()
    print(report["downgraded"])  # 降级列表
    print(report["reverified"])  # 标记重评估列表
"""
from __future__ import annotations

import json
import logging
import subprocess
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
EVIDENCE_REVERIFY = "REVERIFY"

EVIDENCE_LEVELS = [
    EVIDENCE_NOT_SUPPORTED,
    EVIDENCE_STUB,
    EVIDENCE_MOCK,
    EVIDENCE_WITHHELD,
    EVIDENCE_REAL,
    EVIDENCE_REVERIFY,
]

LEVEL_RANK = {level: i for i, level in enumerate(EVIDENCE_LEVELS)}

# ── 能力-文件映射表（核心配置） ──────────────────────────────────────
# 映射规则：capability_id → [相对路径列表]
# 路径相对于 repo_root，仅包含 backend/services/ 和 backend/api/ 下的关键文件
CAPABILITY_FILE_MAP: dict[str, list[str]] = {
    "propeller.open_water": [
        "backend/services/propulsion.py",
        "backend/api/calculations.py",
        "backend/api/propeller.py",
    ],
    "calc.stability": [
        "backend/services/stability.py",
        "backend/api/calculations.py",
    ],
    "calc.resistance": [
        "backend/services/resistance.py",
        "backend/api/calculations.py",
    ],
    "geometry.hydro_curves": [
        "backend/services/geometry.py",
        "backend/api/geometry.py",
    ],
    "geometry.generate": [
        "backend/services/geometry.py",
        "backend/api/geometry.py",
    ],
    "geometry.list_models": [
        "backend/services/geometry.py",
        "backend/api/geometry.py",
    ],
    "geometry.verify_official": [
        "backend/services/geometry.py",
        "backend/api/geometry.py",
    ],
    "shiphull.generate": [
        "backend/services/shiphull.py",
        "backend/api/shiphull.py",
    ],
    "stdmodels.lookup": [
        "backend/services/stdmodels.py",
        "backend/api/stdmodels.py",
    ],
    "gov.stats": [
        "backend/services/governance.py",
        "backend/api/governance.py",
    ],
    "knowledge.docs": [
        "backend/services/knowledge.py",
        "backend/api/knowledge.py",
    ],
    "dev.gate_5415": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.git": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.logs": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.nginx_audit": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.probe": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.restart": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "dev.services": [
        "backend/services/dev.py",
        "backend/api/dev.py",
    ],
    "ai.predict": [
        "backend/services/ai.py",
        "backend/api/ai.py",
    ],
    "methods.computation": [
        "backend/services/methods.py",
        "backend/api/methods.py",
    ],
    "misc.stubs": [
        "backend/services/misc.py",
        "backend/api/misc.py",
    ],
}

# ── 数据结构 ─────────────────────────────────────────────────────────


@dataclass
class ChangeRecord:
    """单条变更记录。"""

    capability_id: str
    changed_files: list[str]
    detected_at: str = ""

    def __post_init__(self):
        if not self.detected_at:
            self.detected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DowngradeRecord:
    """单条降级记录。"""

    capability_id: str
    old_level: str
    new_level: str
    reason: str
    last_verified_at: str
    downgraded_at: str = ""

    def __post_init__(self):
        if not self.downgraded_at:
            self.downgraded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FreshnessReport:
    """新鲜度监控报告。"""

    total_capabilities: int
    changed_capabilities: int
    reverified_capabilities: list[str]
    downgraded_capabilities: list[str]
    change_records: list[ChangeRecord] = field(default_factory=list)
    downgrade_records: list[DowngradeRecord] = field(default_factory=list)
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_capabilities": self.total_capabilities,
            "changed_capabilities": self.changed_capabilities,
            "reverified_capabilities": self.reverified_capabilities,
            "downgraded_capabilities": self.downgraded_capabilities,
            "change_records": [r.to_dict() for r in self.change_records],
            "downgrade_records": [r.to_dict() for r in self.downgrade_records],
            "timestamp": self.timestamp,
        }


# ── 核心引擎 ─────────────────────────────────────────────────────────


class FreshnessMonitor:
    """能力台账新鲜度监控器。

    Parameters
    ----------
    repo_root : str | Path
        仓库根目录。
    ledger_path : str | Path
        能力台账 JSON 路径。
    freshness_days : int
        证据过期天数阈值（默认 90）。
    """

    def __init__(
        self,
        repo_root: str | Path = ".",
        ledger_path: str | Path = "artifacts/capability_ledger/capability_ledger.json",
        freshness_days: int = 90,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.ledger_path = Path(ledger_path)
        self.freshness_days = freshness_days
        self._ledger: dict[str, Any] = {}
        self._capabilities: dict[str, dict[str, Any]] = {}

    def load_ledger(self) -> dict[str, Any]:
        """加载能力台账 JSON。"""
        if not self.ledger_path.exists():
            logger.warning(f"Ledger not found: {self.ledger_path}, creating empty.")
            self._ledger = {"schema_version": "2.0", "capabilities": []}
        else:
            with open(self.ledger_path, "r", encoding="utf-8") as f:
                self._ledger = json.load(f)
        # 构建 capability_id → cap_dict 索引
        self._capabilities = {
            cap["id"]: cap for cap in self._ledger.get("capabilities", [])
        }
        return self._ledger

    def save_ledger(self) -> None:
        """保存能力台账 JSON。"""
        self._ledger["capabilities"] = list(self._capabilities.values())
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ledger_path, "w", encoding="utf-8") as f:
            json.dump(self._ledger, f, indent=2, ensure_ascii=False)
        logger.info(f"Ledger saved to {self.ledger_path}")

    def detect_changes(self) -> set[str]:
        """检测 backend/services/ 和 backend/api/ 下的 git 变更。

        Returns
        -------
        set[str]
            变更文件路径集合（相对路径）。
        """
        try:
            # 优先检测最近一次 commit 的变更
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD~1", "HEAD"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                # 回退到未暂存/未提交的变更
                result = subprocess.run(
                    ["git", "diff", "--name-only"],
                    cwd=self.repo_root,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
            if result.returncode != 0:
                logger.warning(f"git diff failed: {result.stderr}")
                return set()
            all_changed = set(result.stdout.strip().splitlines())
            # 过滤只保留 backend/services/ 和 backend/api/ 下的文件
            monitored = set()
            for f in all_changed:
                if f.startswith("backend/services/") or f.startswith("backend/api/"):
                    monitored.add(f)
            return monitored
        except Exception as e:
            logger.error(f"Git change detection failed: {e}")
            return set()

    def map_changes_to_capabilities(
        self, changed_files: set[str]
    ) -> dict[str, list[str]]:
        """将变更文件映射到能力 ID。

        Parameters
        ----------
        changed_files : set[str]
            变更文件路径集合。

        Returns
        -------
        dict[str, list[str]]
            capability_id → [changed_files] 映射。
        """
        mapping: dict[str, list[str]] = {}
        for cap_id, file_list in CAPABILITY_FILE_MAP.items():
            matched = [f for f in file_list if f in changed_files]
            if matched:
                mapping[cap_id] = matched
        return mapping

    def trigger_reverify(self, cap_ids: list[str]) -> list[str]:
        """将指定能力标记为 REVERIFY。

        Parameters
        ----------
        cap_ids : list[str]
            需要重评估的能力 ID 列表。

        Returns
        -------
        list[str]
            实际被标记的能力 ID 列表。
        """
        reverified: list[str] = []
        for cap_id in cap_ids:
            if cap_id in self._capabilities:
                cap = self._capabilities[cap_id]
                old_level = cap.get("claimed_level", "WITHHELD")
                if old_level != EVIDENCE_REVERIFY:
                    cap["claimed_level"] = EVIDENCE_REVERIFY
                    cap["last_verified_at"] = datetime.now(timezone.utc).isoformat(
                        timespec="seconds"
                    )
                    reverified.append(cap_id)
                    logger.info(f"Marked {cap_id} as REVERIFY (was {old_level})")
        return reverified

    def check_expiration(self) -> list[DowngradeRecord]:
        """检查证据过期并自动降级。

        Returns
        -------
        list[DowngradeRecord]
            降级记录列表。
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.freshness_days)
        downgrades: list[DowngradeRecord] = []

        for cap_id, cap in self._capabilities.items():
            current_level = cap.get("claimed_level", "WITHHELD")
            if current_level != EVIDENCE_REAL:
                continue

            # 获取最后验证时间
            last_verified_str = cap.get("last_verified_at", "")
            if not last_verified_str:
                # 无时间戳视为已过期
                cap["claimed_level"] = EVIDENCE_WITHHELD
                cap["last_verified_at"] = datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                )
                downgrades.append(
                    DowngradeRecord(
                        capability_id=cap_id,
                        old_level=EVIDENCE_REAL,
                        new_level=EVIDENCE_WITHHELD,
                        reason="No last_verified_at timestamp",
                        last_verified_at="",
                    )
                )
                continue

            try:
                last_verified = datetime.fromisoformat(last_verified_str)
                if last_verified.tzinfo is None:
                    last_verified = last_verified.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                last_verified = cutoff  # 解析失败视为过期

            if last_verified < cutoff:
                old_level = cap["claimed_level"]
                cap["claimed_level"] = EVIDENCE_WITHHELD
                cap["last_verified_at"] = datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                )
                downgrades.append(
                    DowngradeRecord(
                        capability_id=cap_id,
                        old_level=old_level,
                        new_level=EVIDENCE_WITHHELD,
                        reason=f"Evidence expired: last_verified={last_verified_str} > {self.freshness_days} days",
                        last_verified_at=last_verified_str,
                    )
                )
                logger.info(
                    f"Downgraded {cap_id} from {old_level} to {EVIDENCE_WITHHELD} (expired)"
                )

        return downgrades

    def run(self) -> FreshnessReport:
        """执行完整的新鲜度监控流程。

        Returns
        -------
        FreshnessReport
            监控报告。
        """
        self.load_ledger()
        changed_files = self.detect_changes()
        cap_changes = self.map_changes_to_capabilities(changed_files)

        change_records = [
            ChangeRecord(capability_id=cap_id, changed_files=files)
            for cap_id, files in cap_changes.items()
        ]

        reverified = self.trigger_reverify(list(cap_changes.keys()))
        downgrades = self.check_expiration()
        downgraded_ids = [d.capability_id for d in downgrades]

        self.save_ledger()

        return FreshnessReport(
            total_capabilities=len(self._capabilities),
            changed_capabilities=len(cap_changes),
            reverified_capabilities=reverified,
            downgraded_capabilities=downgraded_ids,
            change_records=change_records,
            downgrade_records=downgrades,
        )
