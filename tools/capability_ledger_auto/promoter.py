"""自动升账引擎：三件套齐备 → WITHHELD→REAL 翻绿；篡改/复核失败 → 回滚。

台账契约（artifacts/capability_ledger/capability_ledger.json）
--------------------------------------------------------------
* 顶层新增 ``auto_promotion`` 字段：``{capability_slug: 升账记录}``，每条记录
  ``{capability_slug, promotion_timestamp, evidence_chain, state, history}``；
* 被升账能力的台账行同步追加一条 ``supports_real`` 证据行（asserted_level=REAL，
  report_id 前缀 ``auto:``），使既有对账逻辑（取最新证据 asserted_level）与
  消费者渲染（reconciled_level）一致翻绿；
* 回滚时追加 ``contradicts`` 证据行（asserted_level=WITHHELD）并置
  ``state=ROLLED_BACK``，历史行永不改写（append-only）。

审计日志（artifacts/capability_ledger/auto_promotion_audit.jsonl）
------------------------------------------------------------------
每次升账/回滚/拒绝追加一行：``{timestamp, node_id, capability_slug, action,
reason, evidence_chain_path, gates}``。append-only，永不改写。

零领域语义：本模块只操作台账 JSON 与证据链结构，不硬编码任何能力名。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .evidence import (
    LEVEL_RANK,
    PROMOTABLE_FROM,
    PROMOTED_TO,
    ROLLED_BACK_TO,
    EvidenceChain,
    EvidenceError,
    GateResult,
    check_artifact_sha256,
    check_independent_review,
    check_verdicts,
    register_artifacts,
    utc_now_iso,
)

STATE_PROMOTED = "PROMOTED"
STATE_ROLLED_BACK = "ROLLED_BACK"
STATE_REJECTED = "REJECTED"

ACTION_PROMOTE = "promote"
ACTION_ROLLBACK = "rollback"
ACTION_REJECT = "reject"


class PromotionError(EvidenceError):
    """升账引擎使用错误（能力不在台账 / 等级不可升 / 台账不可写）。"""


@dataclass
class PromotionDecision:
    """一次升账/回滚/拒绝裁决（机器可算）。"""

    capability_slug: str
    action: str                                   # promote / rollback / reject
    ok: bool
    gates: Dict[str, GateResult] = field(default_factory=dict)
    reason: str = ""
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    evidence_chain: Optional[Dict[str, Any]] = None
    audit_entry: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_slug": self.capability_slug,
            "action": self.action,
            "ok": self.ok,
            "gates": {k: g.to_dict() for k, g in self.gates.items()},
            "reason": self.reason,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "evidence_chain": self.evidence_chain,
            "audit_entry": self.audit_entry,
        }


def _atomic_write_json(path: Path, doc: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _append_jsonl(path: Path, entry: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


class AutoPromoter:
    """能力台账自动升账器（单台账文件 + 审计日志）。"""

    def __init__(self, ledger_path: Path | str, audit_log_path: Path | str | None = None) -> None:
        self.ledger_path = Path(ledger_path)
        if not self.ledger_path.is_file():
            raise PromotionError(f"台账不存在：{self.ledger_path}")
        self.audit_log_path = Path(audit_log_path) if audit_log_path else \
            self.ledger_path.parent / "auto_promotion_audit.jsonl"
        self._doc: Optional[Dict[str, Any]] = None

    # ── 台账读写 ────────────────────────────────────────────────
    @property
    def doc(self) -> Dict[str, Any]:
        if self._doc is None:
            try:
                self._doc = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as e:
                raise PromotionError(f"台账不可解析：{self.ledger_path}: {e}") from e
        return self._doc

    def save(self) -> None:
        _atomic_write_json(self.ledger_path, self.doc)
        self._doc = None  # 强制下次从盘上重读（防陈旧缓存）

    def capability_entry(self, slug: str) -> Dict[str, Any]:
        for cap in self.doc.get("capabilities", []):
            if cap.get("id") == slug:
                return cap
        raise PromotionError(f"能力不在台账 capabilities 列表：{slug}")

    def current_level(self, slug: str) -> str:
        """当前有效等级：auto_promotion 状态优先（PROMOTED→REAL / ROLLED_BACK→WITHHELD），
        否则取台账行 reconciled_level / 最新证据 asserted_level / claimed_level。"""
        promo = (self.doc.get("auto_promotion") or {}).get(slug)
        if promo:
            if promo.get("state") == STATE_PROMOTED:
                return PROMOTED_TO
            if promo.get("state") == STATE_ROLLED_BACK:
                return ROLLED_BACK_TO
        entry = self.capability_entry(slug)
        if entry.get("reconciled_level"):
            return str(entry["reconciled_level"])
        evidence = entry.get("evidence") or []
        if evidence:
            latest = sorted(evidence, key=lambda e: str(e.get("as_of", "")), reverse=True)[0]
            if latest.get("asserted_level"):
                return str(latest["asserted_level"])
        return str(entry.get("claimed_level", "WITHHELD"))

    # ── 审计日志 ────────────────────────────────────────────────
    def _audit(self, slug: str, action: str, node_id: Optional[str], reason: str,
               evidence_chain_path: Optional[str], gates: Dict[str, GateResult]) -> Dict[str, Any]:
        entry = {
            "timestamp": utc_now_iso(),
            "node_id": node_id,
            "capability_slug": slug,
            "action": action,
            "reason": reason,
            "evidence_chain_path": evidence_chain_path,
            "gates": {k: g.to_dict() for k, g in gates.items()},
        }
        _append_jsonl(self.audit_log_path, entry)
        return entry

    def audit_history(self) -> List[Dict[str, Any]]:
        if not self.audit_log_path.is_file():
            return []
        out = []
        for line in self.audit_log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    # ── 三件套裁决 ──────────────────────────────────────────────
    def evaluate_gates(
        self,
        slug: str,
        chain: EvidenceChain,
        artifacts_dir: Path | str,
        review_verdicts: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> Dict[str, GateResult]:
        """跑三道门（不写台账）。artifacts_dir 缺省时取证据链登记目录。"""
        root = self.ledger_path.resolve().parents[2]  # 仓根（artifacts/capability_ledger/ 上两级）
        report_path = Path(chain.verdict_report_path)
        if not report_path.is_absolute():
            report_path = root / report_path
        art_dir = Path(artifacts_dir) if artifacts_dir is not None else \
            report_path.parent / "artifacts"
        if not art_dir.is_absolute():
            art_dir = root / art_dir

        g1 = check_verdicts(report_path)
        g2 = check_artifact_sha256(art_dir, chain.artifact_sha256_list)
        g3 = check_independent_review(chain.review_node_id, chain.origin_node_id, review_verdicts)
        return {"verdict_gate": g1, "artifact_sha256_gate": g2, "review_gate": g3}

    # ── 升账 ────────────────────────────────────────────────────
    def promote(
        self,
        slug: str,
        chain: EvidenceChain,
        artifacts_dir: Path | str | None = None,
        review_verdicts: Optional[Sequence[Mapping[str, Any]]] = None,
        node_id: Optional[str] = None,
    ) -> PromotionDecision:
        """三件套齐备 → WITHHELD→REAL 翻绿；否则拒绝（不改状态）。"""
        entry = self.capability_entry(slug)
        prev = self.current_level(slug)
        gates = self.evaluate_gates(slug, chain, artifacts_dir, review_verdicts)
        failed = [g for g in gates.values() if not g.ok]
        chain.audit_timestamp = chain.audit_timestamp or utc_now_iso()
        chain.previous_state = prev

        # 幂等：已处于 PROMOTED → no-op（审计留痕，不改状态），先于越级检查
        promo = self.doc.setdefault("auto_promotion", {})
        rec = promo.get(slug)
        if rec is not None and rec.get("state") == STATE_PROMOTED:
            audit = self._audit(slug, ACTION_PROMOTE, node_id,
                                "already PROMOTED（幂等 no-op）", chain.verdict_report_path, gates)
            return PromotionDecision(slug, ACTION_PROMOTE, True, gates,
                                     "already PROMOTED（幂等 no-op）", prev, prev,
                                     chain.to_dict(), audit)

        if prev not in PROMOTABLE_FROM:
            reason = f"当前等级 {prev} 不在可升账起点 {PROMOTABLE_FROM}（禁止越级）"
            audit = self._audit(slug, ACTION_REJECT, node_id, reason,
                                chain.verdict_report_path, gates)
            return PromotionDecision(slug, ACTION_REJECT, False, gates, reason,
                                     prev, prev, chain.to_dict(), audit)

        if failed:
            reason = "；".join(f"{g.gate}: {g.reason}" for g in failed)
            audit = self._audit(slug, ACTION_REJECT, node_id, reason,
                                chain.verdict_report_path, gates)
            return PromotionDecision(slug, ACTION_REJECT, False, gates, reason,
                                     prev, prev, chain.to_dict(), audit)

        ts = chain.audit_timestamp
        # 1) 台账行追加 supports_real 证据行（对账逻辑取最新 → REAL）
        ev_row = {
            "report_id": f"auto:{slug}",
            "as_of": ts,
            "stance": "supports_real",
            "asserted_level": PROMOTED_TO,
            "quote_match": "auto_promotion",
            "note": (f"自动升账三件套齐备（判据 {gates['verdict_gate'].detail.get('n_pass')} PASS + "
                     f"工件 sha256 {gates['artifact_sha256_gate'].detail.get('n_checked')} 项一致 + "
                     f"独立复核 {chain.review_node_id}）；证据链见 auto_promotion[{slug}]"),
        }
        entry.setdefault("evidence", []).append(ev_row)
        entry["reconciled_level"] = PROMOTED_TO
        entry["divergence"] = "OK"
        if entry.get("claimed_level") and LEVEL_RANK.get(str(entry["claimed_level"]), 0) < LEVEL_RANK[PROMOTED_TO]:
            entry["claimed_level"] = PROMOTED_TO

        # 2) auto_promotion 字段（验收判据 a）
        rec = rec or {
            "capability_slug": slug,
            "promotion_timestamp": None,
            "evidence_chain": None,
            "state": None,
            "history": [],
        }
        rec.setdefault("history", []).append({
            "timestamp": ts, "action": ACTION_PROMOTE, "from": prev, "to": PROMOTED_TO,
            "node_id": node_id, "reason": "三件套齐备（判据全 PASS + 工件 sha256 一致 + 独立复核通过）",
        })
        rec.update({
            "capability_slug": slug,
            "promotion_timestamp": ts,
            "evidence_chain": chain.to_dict(),
            "state": STATE_PROMOTED,
        })
        promo[slug] = rec
        self.doc["auto_promotion"] = promo
        self.save()
        audit = self._audit(slug, ACTION_PROMOTE, node_id,
                            "三件套齐备：判据全 PASS + 工件 sha256 一致 + 独立复核通过",
                            chain.verdict_report_path, gates)
        return PromotionDecision(slug, ACTION_PROMOTE, True, gates,
                                 f"{prev}→{PROMOTED_TO}", prev, PROMOTED_TO,
                                 chain.to_dict(), audit)

    # ── 回滚 ────────────────────────────────────────────────────
    def rollback(
        self,
        slug: str,
        reason: str,
        node_id: Optional[str] = None,
        artifacts_dir: Path | str | None = None,
        chain: Optional[EvidenceChain] = None,
    ) -> PromotionDecision:
        """工件篡改 / 复核发现判据不通过 → 回滚为 WITHHELD 并记录原因。

        只对处于 PROMOTED 的能力生效；未升账/已回滚 → no-op（审计留痕）。
        """
        entry = self.capability_entry(slug)
        prev = self.current_level(slug)
        promo = (self.doc.get("auto_promotion") or {}).get(slug)
        if promo is None or promo.get("state") != STATE_PROMOTED:
            audit = self._audit(slug, ACTION_ROLLBACK, node_id,
                                f"no-op：当前状态非 PROMOTED（current={prev}）", None, {})
            return PromotionDecision(slug, ACTION_ROLLBACK, False, {}, 
                                     f"no-op：当前状态非 PROMOTED（current={prev}）", prev, prev,
                                     chain.to_dict() if chain else None, audit)

        ts = utc_now_iso()
        # 工件门复跑（若提供工件目录）：把篡改明细写进原因
        gates: Dict[str, GateResult] = {}
        if chain is not None and artifacts_dir is not None:
            root = self.ledger_path.resolve().parents[2]
            art_dir = Path(artifacts_dir)
            if not art_dir.is_absolute():
                art_dir = root / art_dir
            g2 = check_artifact_sha256(art_dir, chain.artifact_sha256_list)
            gates["artifact_sha256_gate"] = g2
            if not g2.ok:
                reason = f"{reason}（工件门明细：{g2.reason}）"

        ev_row = {
            "report_id": f"auto:{slug}:rollback",
            "as_of": ts,
            "stance": "contradicts",
            "asserted_level": ROLLED_BACK_TO,
            "quote_match": "auto_promotion_rollback",
            "note": f"自动升账回滚：{reason}",
        }
        entry.setdefault("evidence", []).append(ev_row)
        entry["reconciled_level"] = ROLLED_BACK_TO
        entry["divergence"] = "REVERIFY"
        promo.setdefault("history", []).append({
            "timestamp": ts, "action": ACTION_ROLLBACK, "from": PROMOTED_TO, "to": ROLLED_BACK_TO,
            "node_id": node_id, "reason": reason,
        })
        promo["state"] = STATE_ROLLED_BACK
        promo["rollback_timestamp"] = ts
        promo["rollback_reason"] = reason
        self.save()
        audit = self._audit(slug, ACTION_ROLLBACK, node_id, reason,
                            (chain.verdict_report_path if chain else None), gates)
        return PromotionDecision(slug, ACTION_ROLLBACK, True, gates,
                                 f"{PROMOTED_TO}→{ROLLED_BACK_TO}：{reason}",
                                 prev, ROLLED_BACK_TO,
                                 chain.to_dict() if chain else None, audit)

    # ── 状态视图 ────────────────────────────────────────────────
    def status(self, slug: Optional[str] = None) -> Dict[str, Any]:
        """台账 auto_promotion 状态视图（供 CLI / 测试 / 报告注入）。"""
        promos = self.doc.get("auto_promotion") or {}
        slugs = [slug] if slug else sorted(promos)
        out: Dict[str, Any] = {}
        for s in slugs:
            rec = promos.get(s)
            if rec is None:
                out[s] = {"state": "NOT_REGISTERED", "current_level": self.current_level(s)}
                continue
            out[s] = {
                "state": rec.get("state"),
                "current_level": self.current_level(s),
                "promotion_timestamp": rec.get("promotion_timestamp"),
                "evidence_chain": rec.get("evidence_chain"),
                "history": rec.get("history", []),
            }
        return out
