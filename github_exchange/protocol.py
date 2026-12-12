"""标准工作包协议与标签状态机。

定义可机读 JSON 契约（嵌入 GitHub Issue/PR 正文或评论的
``<!-- tensor-exchange:v1 ... -->`` 区块 + 人类可读摘要），涵盖：
    work_package_id, repo, source_mission_id, capability_gap, goal,
    acceptance_criteria, repro_command, failure_digest, target_branch,
    status, 以及可选追踪字段 wp_ids/req_ids/scn_ids/pr_template_hint。

规范 6 个状态标签及合法迁移：
    exchange:needs-strong-model → exchange:claimed → exchange:pr-ready
    → exchange:verifying → exchange:verified 或 exchange:changes-requested

支持识别外部 GPT/Codex 在 Issue/PR 上的自然协作信号：
    PR 正文 ``Closes #N`` / ``Exchange-Issue: #N``、评论里的 ``/verify`` 指令。

强幂等：按 ``(repo, pr_number, head_sha)`` 与 ``comment_digest`` 去重。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

# 工作包 XML 注释标记
WP_COMMENT_START = "<!-- tensor-exchange:v1"
WP_COMMENT_END = "-->"
WP_RESULT_COMMENT_START = "<!-- tensor-exchange-result:v1"
WP_RESULT_COMMENT_END = "-->"

# 状态标签
STATE_LABELS = [
    "exchange:needs-strong-model",
    "exchange:claimed",
    "exchange:pr-ready",
    "exchange:verifying",
    "exchange:verified",
    "exchange:changes-requested",
]

# 合法状态迁移
VALID_TRANSITIONS: dict[str, list[str]] = {
    "exchange:needs-strong-model": ["exchange:claimed"],
    "exchange:claimed": ["exchange:pr-ready", "exchange:needs-strong-model"],
    "exchange:pr-ready": ["exchange:verifying", "exchange:needs-strong-model"],
    "exchange:verifying": ["exchange:verified", "exchange:changes-requested", "exchange:pr-ready"],
    "exchange:verified": ["exchange:needs-strong-model"],  # 重新打开
    "exchange:changes-requested": ["exchange:pr-ready", "exchange:needs-strong-model"],
}

# PR 关联模式
EXCHANGE_ISSUE_PATTERN = re.compile(r"(?:\*\*)?Exchange-Issue(?:\*\*)?:\s*#(\d+)", re.IGNORECASE)
CLOSES_PATTERN = re.compile(r"Closes\s+#(\d+)", re.IGNORECASE)
CLOSED_PATTERN = re.compile(r"Closed\s+#(\d+)", re.IGNORECASE)
MERGED_PATTERN = re.compile(r"Merged\s+#(\d+)", re.IGNORECASE)

# /verify 指令
VERIFY_COMMAND_PATTERN = re.compile(r"^/verify\s*$", re.MULTILINE)


class WorkPackageStatus(str, Enum):
    """工作包状态。"""
    NEEDS_STRONG_MODEL = "exchange:needs-strong-model"
    CLAIMED = "exchange:claimed"
    PR_READY = "exchange:pr-ready"
    VERIFYING = "exchange:verifying"
    VERIFIED = "exchange:verified"
    CHANGES_REQUESTED = "exchange:changes-requested"

    @classmethod
    def from_label(cls, label: str) -> "WorkPackageStatus":
        for s in cls:
            if s.value == label:
                return s
        raise ValueError(f"Unknown status label: {label}")


@dataclass
class WorkPackage:
    """工作包对象。"""
    # 必填字段
    work_package_id: str
    repo: str  # owner/repo
    goal: str
    acceptance_criteria: list[str]
    repro_command: str
    target_branch: str = "main"

    # 可选字段
    source_mission_id: Optional[str] = None  # 内部映射，不暴露私有信息
    capability_gap: Optional[str] = None
    failure_digest: Optional[str] = None  # 已脱敏
    status: str = WorkPackageStatus.NEEDS_STRONG_MODEL.value

    # 追踪字段（TensorArchitect 等）
    wp_ids: list[str] = field(default_factory=list)
    req_ids: list[str] = field(default_factory=list)
    scn_ids: list[str] = field(default_factory=list)
    pr_template_hint: Optional[str] = None

    # 交换字段
    schema_version: int = 1
    exchange_id: Optional[str] = None
    base_sha: Optional[str] = None
    head_sha: Optional[str] = None
    allowed_paths: Optional[list[str]] = None
    depends_on: Optional[list[str]] = None
    verification_profile: Optional[dict] = None
    attempt: int = 1
    claimed_by: Optional[str] = None
    lease_expires_at: Optional[str] = None

    def to_dict(self) -> dict:
        """序列化为字典。"""
        d = {
            "schema_version": self.schema_version,
            "exchange_id": self.exchange_id,
            "work_package_id": self.work_package_id,
            "repo": self.repo,
            "source_mission_id": self.source_mission_id,
            "capability_gap": self.capability_gap,
            "goal": self.goal,
            "acceptance_criteria": self.acceptance_criteria,
            "repro_command": self.repro_command,
            "failure_digest": self.failure_digest,
            "target_branch": self.target_branch,
            "status": self.status,
            "wp_ids": self.wp_ids,
            "req_ids": self.req_ids,
            "scn_ids": self.scn_ids,
            "pr_template_hint": self.pr_template_hint,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "allowed_paths": self.allowed_paths,
            "depends_on": self.depends_on,
            "verification_profile": self.verification_profile,
            "attempt": self.attempt,
            "claimed_by": self.claimed_by,
            "lease_expires_at": self.lease_expires_at,
        }
        # 移除 None 值
        return {k: v for k, v in d.items() if v is not None}

    def to_xml_block(self) -> str:
        """序列化为 XML 注释块。"""
        data = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        return f"{WP_COMMENT_START}\n{data}\n{WP_COMMENT_END}"

    @classmethod
    def from_dict(cls, data: dict) -> "WorkPackage":
        """从字典反序列化。"""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @classmethod
    def from_xml_block(cls, xml_block: str) -> "WorkPackage":
        """从 XML 注释块反序列化。"""
        # 提取 JSON 内容
        match = re.search(rf"{re.escape(WP_COMMENT_START)}\s*(.*?)\s*{re.escape(WP_COMMENT_END)}",
                          xml_block, re.DOTALL)
        if not match:
            raise ValueError(f"Invalid work package XML block: {xml_block[:100]}")
        data = json.loads(match.group(1))
        return cls.from_dict(data)

    def generate_exchange_id(self) -> str:
        """生成全局唯一的 exchange_id。"""
        if self.exchange_id is None:
            ts = datetime.now(timezone.utc).isoformat()
            raw = f"{self.repo}:{self.work_package_id}:{ts}"
            self.exchange_id = hashlib.sha256(raw.encode()).hexdigest()[:16]
        return self.exchange_id


@dataclass
class VerificationResult:
    """验证结果对象。"""
    exchange_id: str
    pr_number: int
    head_sha: str
    base_sha: str
    source_tree_id: str  # 实际执行源码树标识
    run_id: str
    attempt: int
    environment: dict  # 执行环境与工具/依赖版本
    command: str  # 实际执行命令
    exit_code: int
    tests_passed: int = 0
    tests_failed: int = 0
    tests_skipped: int = 0
    reference_values: Optional[dict] = None  # 独立参考值 vs 实际计算值与误差
    actual_values: Optional[dict] = None
    error_threshold: Optional[float] = None  # 原验收门槛
    log_tail: str = ""  # 日志尾摘录（已脱敏）
    artifacts: Optional[dict] = None  # 日志与工件链接及 SHA256
    verdict: str = "passed"  # passed/failed/blocked/cancelled
    failure_reason: Optional[str] = None
    unverified_scope: Optional[list[str]] = None
    next_steps: Optional[list[str]] = None
    # 外部强模型要求的完整回执字段（GHX-3 回放补齐）
    schema_version: int = 1
    verification_profile: Optional[dict] = None  # 本次执行的验证档位
    checks: Optional[list[dict]] = None  # 逐检查项的命令/退出码/用例计数
    event_key: Optional[str] = None  # ghx 幂等去重键 compute_event_key(repo, pr, head_sha)

    def to_dict(self) -> dict:
        d = {
            "exchange_id": self.exchange_id,
            "pr_number": self.pr_number,
            "head_sha": self.head_sha,
            "base_sha": self.base_sha,
            "source_tree_id": self.source_tree_id,
            "run_id": self.run_id,
            "attempt": self.attempt,
            "environment": self.environment,
            "command": self.command,
            "exit_code": self.exit_code,
            "tests_passed": self.tests_passed,
            "tests_failed": self.tests_failed,
            "tests_skipped": self.tests_skipped,
            "reference_values": self.reference_values,
            "actual_values": self.actual_values,
            "error_threshold": self.error_threshold,
            "log_tail": self.log_tail,
            "artifacts": self.artifacts,
            "verdict": self.verdict,
            "failure_reason": self.failure_reason,
            "unverified_scope": self.unverified_scope,
            "next_steps": self.next_steps,
            "schema_version": self.schema_version,
            "verification_profile": self.verification_profile,
            "checks": self.checks,
            "event_key": self.event_key,
        }
        return {k: v for k, v in d.items() if v is not None}

    def to_xml_block(self) -> str:
        """序列化为 XML 注释块。"""
        data = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        return f"{WP_RESULT_COMMENT_START}\n{data}\n{WP_RESULT_COMMENT_END}"

    @classmethod
    def from_xml_block(cls, xml_block: str) -> "VerificationResult":
        """从 XML 注释块反序列化。"""
        match = re.search(rf"{re.escape(WP_RESULT_COMMENT_START)}\s*(.*?)\s*{re.escape(WP_RESULT_COMMENT_END)}",
                          xml_block, re.DOTALL)
        if not match:
            raise ValueError(f"Invalid verification result XML block: {xml_block[:100]}")
        data = json.loads(match.group(1))
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class StateMachine:
    """标签状态机。"""

    @staticmethod
    def can_transition(from_state: str, to_state: str) -> bool:
        """检查状态迁移是否合法。"""
        allowed = VALID_TRANSITIONS.get(from_state, [])
        return to_state in allowed

    @staticmethod
    def validate_transition(from_state: str, to_state: str) -> tuple[bool, str]:
        """验证状态迁移，返回 (合法, 消息)。"""
        if from_state == to_state:
            return True, "No state change"
        if from_state not in VALID_TRANSITIONS:
            return False, f"Unknown source state: {from_state}"
        if to_state not in VALID_TRANSITIONS.get(from_state, []):
            return False, f"Invalid transition: {from_state} → {to_state}"
        return True, "OK"

    @staticmethod
    def get_all_labels() -> list[str]:
        """获取所有状态标签。"""
        return STATE_LABELS.copy()

    @staticmethod
    def extract_status_from_labels(labels: list[str]) -> Optional[str]:
        """从标签列表中提取当前状态标签。"""
        for label in labels:
            if label.startswith("exchange:"):
                return label
        return None


def extract_exchange_issue_number(body: str) -> Optional[int]:
    """从 PR/Issue 正文中提取 Exchange-Issue 编号。"""
    match = EXCHANGE_ISSUE_PATTERN.search(body)
    if match:
        return int(match.group(1))
    # 也支持 Closes/Closed/Merged
    for pattern in [CLOSES_PATTERN, CLOSED_PATTERN, MERGED_PATTERN]:
        match = pattern.search(body)
        if match:
            return int(match.group(1))
    return None


def extract_verify_command(comment_body: str) -> bool:
    """检查评论是否包含 /verify 指令。"""
    return bool(VERIFY_COMMAND_PATTERN.search(comment_body))


def compute_comment_digest(body: str) -> str:
    """计算评论摘要（用于去重）。"""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def compute_event_key(repo: str, pr_number: int, head_sha: str) -> str:
    """计算事件键（用于去重）。"""
    raw = f"{repo}:{pr_number}:{head_sha}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def parse_pr_associations(body: str) -> list[int]:
    """解析 PR 正文中关联的所有 Issue 编号。"""
    numbers = []
    for pattern in [EXCHANGE_ISSUE_PATTERN, CLOSES_PATTERN, CLOSED_PATTERN, MERGED_PATTERN]:
        for match in pattern.finditer(body):
            numbers.append(int(match.group(1)))
    return list(set(numbers))
