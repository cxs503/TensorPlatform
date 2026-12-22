"""证据链数据结构 + 三道门（判据 / 工件 sha256 / 独立复核）。

零领域语义：本模块只认「report.json 的 verdicts 字段」「artifacts 目录的
sha256」「复核节点 node_id」，不认任何能力名 / 物理量 / 域词条。

证据链（capability_slug → 记录）::

    {
      "capability_slug": "...",
      "verdict_report_path": "docs/m.../evidence/<slug>/report.json",
      "artifact_sha256_list": {"<relpath>": "<sha256>", ...},
      "review_node_id": "node-X（非原节点）",
      "audit_timestamp": "ISO8601",
      "previous_state": "WITHHELD"
    }
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

LEVELS = ("NOT_SUPPORTED", "STUB", "MOCK", "WITHHELD", "REAL")
LEVEL_RANK = {"NOT_SUPPORTED": 0, "STUB": 1, "MOCK": 2, "WITHHELD": 3, "REAL": 4}

#: 可自动升账的起点等级（只有 WITHHELD→REAL 是本机制的翻绿路径；
#: 更低的等级必须先经人工审计抬到 WITHHELD，禁止一步越级）。
PROMOTABLE_FROM = ("WITHHELD",)
PROMOTED_TO = "REAL"
ROLLED_BACK_TO = "WITHHELD"


class EvidenceError(ValueError):
    """证据链结构错误（缺字段 / 等级非法 / 路径不可读）。"""


class VerdictGateError(EvidenceError):
    """判据门不通过：report.json verdicts 存在非 PASS 项。"""


class ArtifactTamperError(EvidenceError):
    """工件 sha256 门不通过：登记哈希与当前文件不一致（篡改或缺失）。"""


class ReviewGateError(EvidenceError):
    """独立复核门不通过：复核节点缺失 / 与原节点相同 / 复核判据不通过。"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _norm_node_id(node_id: str) -> str:
    return re.sub(r"\s+", "", str(node_id)).lower()


# ────────────────────────────────────────── 证据链
@dataclass
class EvidenceChain:
    """一条能力的升账证据链（三件套的登记态）。"""

    capability_slug: str
    verdict_report_path: str                      # report.json（含 verdicts 字段）
    artifact_sha256_list: Dict[str, str] = field(default_factory=dict)
    review_node_id: Optional[str] = None
    audit_timestamp: Optional[str] = None
    previous_state: Optional[str] = None
    #: 原验证节点 id（独立复核门要求 review_node_id != 本字段）
    origin_node_id: Optional[str] = None
    #: 附加登记（scope / known_limitations / dependencies 等，原样透传）
    meta: Dict[str, Any] = field(default_factory=dict)

    # -- 序列化 ----------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "capability_slug": self.capability_slug,
            "verdict_report_path": self.verdict_report_path,
            "artifact_sha256_list": dict(sorted(self.artifact_sha256_list.items())),
            "review_node_id": self.review_node_id,
            "audit_timestamp": self.audit_timestamp,
            "previous_state": self.previous_state,
        }
        if self.origin_node_id is not None:
            d["origin_node_id"] = self.origin_node_id
        if self.meta:
            d["meta"] = dict(self.meta)
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "EvidenceChain":
        return cls(
            capability_slug=str(d["capability_slug"]),
            verdict_report_path=str(d["verdict_report_path"]),
            artifact_sha256_list={str(k): str(v) for k, v in (d.get("artifact_sha256_list") or {}).items()},
            review_node_id=d.get("review_node_id"),
            audit_timestamp=d.get("audit_timestamp"),
            previous_state=d.get("previous_state"),
            origin_node_id=d.get("origin_node_id"),
            meta=dict(d.get("meta") or {}),
        )

    def digest(self) -> str:
        """证据链内容指纹（不含 audit_timestamp：时间戳不参与防篡改语义）。"""
        body = self.to_dict()
        body.pop("audit_timestamp", None)
        return hashlib.sha256(
            json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()


# ────────────────────────────────────────── 门 1：判据通过
def load_verdicts(report_path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """读 report.json → (verdicts 列表, 报告头)。

    契约：report.json 顶层 ``verdicts`` 字段是判据列表，每项
    ``{"id": ..., "criterion": ..., "status": "PASS|FAIL|...", "value": ..., "limit": ...}``。
    缺 verdicts 字段 / 空列表 → EvidenceError（无判据不得升账）。
    """
    p = Path(report_path)
    if not p.is_file():
        raise EvidenceError(f"verdict report 不存在：{p}")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        raise EvidenceError(f"verdict report 不可解析：{p}: {e}") from e
    if not isinstance(doc, dict):
        raise EvidenceError(f"verdict report 顶层必须是对象：{p}")
    verdicts = doc.get("verdicts")
    if not isinstance(verdicts, list) or not verdicts:
        raise EvidenceError(f"verdict report 缺非空 verdicts 字段：{p}")
    for i, v in enumerate(verdicts):
        if not isinstance(v, dict) or "status" not in v:
            raise EvidenceError(f"verdicts[{i}] 缺 status 字段：{p}")
    return verdicts, doc


def check_verdicts(report_path: Path) -> GateResult:
    """门 1：acceptance_criteria 全部 PASS（从 report.json 的 verdicts 字段提取）。"""
    try:
        verdicts, doc = load_verdicts(report_path)
    except EvidenceError as e:
        return GateResult(False, "verdict_gate", str(e), {"n_verdicts": 0})
    failed = [v for v in verdicts if str(v.get("status", "")).upper() != "PASS"]
    if failed:
        detail = {
            "n_verdicts": len(verdicts),
            "n_pass": len(verdicts) - len(failed),
            "failed": [
                {"id": v.get("id"), "criterion": v.get("criterion"), "status": v.get("status"),
                 "value": v.get("value"), "limit": v.get("limit")}
                for v in failed
            ],
        }
        return GateResult(False, "verdict_gate",
                          f"{len(failed)}/{len(verdicts)} 判据非 PASS", detail)
    return GateResult(True, "verdict_gate",
                      f"{len(verdicts)}/{len(verdicts)} 判据全部 PASS",
                      {"n_verdicts": len(verdicts), "n_pass": len(verdicts),
                       "report_id": doc.get("report_id"), "mission_id": doc.get("mission_id")})


# ────────────────────────────────────────── 门 2：工件 sha256
def register_artifacts(artifacts_dir: Path) -> Dict[str, str]:
    """登记 artifacts 目录下所有文件的 sha256（相对路径 → 哈希）。

    空目录 → EvidenceError（无工件不得升账）。
    """
    d = Path(artifacts_dir)
    if not d.is_dir():
        raise EvidenceError(f"artifacts 目录不存在：{d}")
    files = sorted(p for p in d.rglob("*") if p.is_file())
    if not files:
        raise EvidenceError(f"artifacts 目录为空（无工件不得升账）：{d}")
    return {str(p.relative_to(d)): sha256_file(p) for p in files}


def check_artifact_sha256(artifacts_dir: Path, registered: Mapping[str, str]) -> GateResult:
    """门 2：当前工件与登记 sha256 逐项一致（防篡改）。

    三类失败：登记缺失（文件被删）、哈希不符（文件被改）、新增未登记文件。
    """
    d = Path(artifacts_dir)
    if not d.is_dir():
        return GateResult(False, "artifact_sha256_gate", f"artifacts 目录不存在：{d}", {})
    current = {str(p.relative_to(d)): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()}
    problems: List[str] = []
    for rel, sha in sorted(registered.items()):
        if rel not in current:
            problems.append(f"missing:{rel}")
        elif current[rel] != sha:
            problems.append(f"mismatch:{rel}")
    for rel in sorted(set(current) - set(registered)):
        problems.append(f"unregistered:{rel}")
    if problems:
        return GateResult(False, "artifact_sha256_gate",
                          f"{len(problems)} 项工件不一致（篡改/缺失/未登记）",
                          {"problems": problems, "n_registered": len(registered), "n_current": len(current)})
    return GateResult(True, "artifact_sha256_gate",
                      f"{len(registered)}/{len(registered)} 工件 sha256 一致",
                      {"n_checked": len(registered)})


# ────────────────────────────────────────── 门 3：独立复核
def check_independent_review(
    review_node_id: Optional[str],
    origin_node_id: Optional[str],
    review_verdicts: Optional[Sequence[Mapping[str, Any]]] = None,
) -> GateResult:
    """门 3：另一节点（非原节点）独立复核确认判据通过。

    * review_node_id 必填且非空；
    * review_node_id != origin_node_id（独立性）；
    * 若提供 review_verdicts（复核节点独立复跑产出的判据），必须全部 PASS。
    """
    if not review_node_id or not str(review_node_id).strip():
        return GateResult(False, "review_gate", "缺复核节点 node_id（独立复核门未满足）", {})
    if origin_node_id and _norm_node_id(review_node_id) == _norm_node_id(origin_node_id):
        return GateResult(False, "review_gate",
                          f"复核节点 {review_node_id} 与原验证节点相同（独立性不满足）",
                          {"review_node_id": review_node_id, "origin_node_id": origin_node_id})
    if review_verdicts is not None:
        if not review_verdicts:
            return GateResult(False, "review_gate", "复核判据列表为空", {})
        failed = [v for v in review_verdicts if str(v.get("status", "")).upper() != "PASS"]
        if failed:
            return GateResult(False, "review_gate",
                              f"复核判据 {len(failed)}/{len(review_verdicts)} 非 PASS（升账拒绝）",
                              {"failed": [dict(v) for v in failed]})
    return GateResult(True, "review_gate",
                      f"独立复核通过（review={review_node_id}"
                      + (f", origin={origin_node_id}" if origin_node_id else "") + "）",
                      {"review_node_id": review_node_id, "origin_node_id": origin_node_id,
                       "n_review_verdicts": len(review_verdicts) if review_verdicts is not None else None})


# ────────────────────────────────────────── 门结果
@dataclass
class GateResult:
    ok: bool
    gate: str
    reason: str
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "gate": self.gate, "reason": self.reason, "detail": self.detail}
