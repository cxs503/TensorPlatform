"""
Admission Gate
==============
Gate logic for proposals/nodes.

Fail-closed: Reject duplicates unless 'why_different'/'new_evidence' is provided.
Fail-open: Allow if 'new_evidence' branch is taken (with audit logging).
"""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from database.config import SessionLocal

from .dup_detector import DuplicateDetector


@dataclass
class GateVerdict:
    """Verdict from the admission gate."""

    allowed: bool
    reason: str
    duplicate_of: Optional[str] = None
    new_evidence_provided: bool = False
    audit_log: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "duplicate_of": self.duplicate_of,
            "new_evidence_provided": self.new_evidence_provided,
            "audit_log": self.audit_log,
        }


class AdmissionGate:
    """Admission gate for proposals/nodes."""

    def __init__(self, db: Optional[Session] = None, threshold: float = 0.72):
        self.db = db or SessionLocal()
        self.detector = DuplicateDetector(threshold=threshold)
        self._load_index()

    def _load_index(self):
        """Load existing proposals/nodes into the duplicate detector."""
        from sqlalchemy import text

        # Load proposals
        query = text("""
            SELECT id, sha256, blob, reasons
            FROM proposal_gate_ledger
            WHERE verdict = 'approved'
        """)
        rows = self.db.execute(query).mappings().all()
        for row in rows:
            blob = row.get("blob", "")
            if blob:
                try:
                    blob_json = json.loads(blob)
                    text_to_index = json.dumps(blob_json, sort_keys=True)
                    self.detector.add(f"proposal:{row['id']}", text_to_index)
                except json.JSONDecodeError:
                    pass

        # Load nodes
        query = text("""
            SELECT id, name, metadata
            FROM campaign_nodes
            WHERE status IN ('done', 'failed', 'blocked')
        """)
        rows = self.db.execute(query).mappings().all()
        for row in rows:
            metadata = row.get("metadata", {})
            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except json.JSONDecodeError:
                    metadata = {}
            text_to_index = f"{row['name']}:{json.dumps(metadata, sort_keys=True)}"
            self.detector.add(f"node:{row['id']}", text_to_index)

    def check(self, proposal: Dict[str, Any]) -> GateVerdict:
        """Check a proposal against the duplicate index."""
        title = proposal.get("title", "")
        goal = proposal.get("goal", "")
        text_to_check = f"{title} {goal}"

        # Check for duplicates
        dup_result = self.detector.is_duplicate(text_to_check)

        if dup_result:
            dup_id, sim = dup_result
            # Check if new evidence is provided
            new_evidence = proposal.get("new_evidence", "")
            why_different = proposal.get("why_different", "")

            if new_evidence or why_different:
                # Fail-open: Allow with audit log
                audit_log = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "duplicate_of": dup_id,
                    "similarity": sim,
                    "new_evidence": new_evidence[:200] if new_evidence else "",
                    "why_different": why_different[:200] if why_different else "",
                }
                return GateVerdict(
                    allowed=True,
                    reason=f"Duplicate detected (sim={sim:.2f}) but new evidence provided",
                    duplicate_of=dup_id,
                    new_evidence_provided=True,
                    audit_log=audit_log,
                )
            else:
                # Fail-closed: Reject
                return GateVerdict(
                    allowed=False,
                    reason=f"Duplicate detected (sim={sim:.2f}) without new evidence",
                    duplicate_of=dup_id,
                    new_evidence_provided=False,
                    audit_log={},
                )

        # No duplicate found
        return GateVerdict(
            allowed=True,
            reason="No duplicate found",
            duplicate_of=None,
            new_evidence_provided=False,
            audit_log={},
        )

    def register_negative_finding(self, finding: Dict[str, Any]):
        """Register a negative finding in the ledger."""
        from sqlalchemy import text

        # Compute fingerprint
        hypothesis = finding.get("hypothesis", "")
        repo = finding.get("repo", "unknown")
        fingerprint = hashlib.sha256(f"{repo}:{hypothesis}".encode()).hexdigest()[:64]

        # Check if already registered
        query = text("""
            SELECT id FROM negative_knowledge_ledger
            WHERE entry_id = :entry_id
        """)
        existing = self.db.execute(query, {"entry_id": fingerprint}).mappings().first()
        if existing:
            return  # Already registered

        # Insert new finding
        insert_query = text("""
            INSERT INTO negative_knowledge_ledger (
                entry_id, mission_id, plan_id, node_id, title, hypothesis,
                falsification_evidence, failure_reason, failure_kind,
                applicable_conditions, keywords, domain_tags,
                differentiation_required, source_artifacts, confidence,
                schema_version, registered_by, status
            ) VALUES (
                :entry_id, :mission_id, :plan_id, :node_id, :title, :hypothesis,
                :falsification_evidence, :failure_reason, :failure_kind,
                :applicable_conditions, :keywords, :domain_tags,
                :differentiation_required, :source_artifacts, :confidence,
                :schema_version, :registered_by, :status
            )
        """)

        self.db.execute(insert_query, {
            "entry_id": fingerprint,
            "mission_id": finding.get("mission_id"),
            "plan_id": finding.get("plan_id"),
            "node_id": finding.get("node_id"),
            "title": finding.get("title", ""),
            "hypothesis": hypothesis,
            "falsification_evidence": finding.get("evidence_ref", ""),
            "failure_reason": finding.get("failure_reason", ""),
            "failure_kind": finding.get("failure_kind", "unknown"),
            "applicable_conditions": json.dumps(finding.get("applicable_conditions", [])),
            "keywords": json.dumps(finding.get("keywords", [])),
            "domain_tags": json.dumps(finding.get("domain_tags", [])),
            "differentiation_required": json.dumps(finding.get("differentiation_required", [])),
            "source_artifacts": json.dumps(finding.get("source_artifacts", [])),
            "confidence": finding.get("confidence", 0.8),
            "schema_version": "1.0",
            "registered_by": finding.get("registered_by", "system"),
            "status": "active",
        })
        self.db.commit()

    def close(self):
        """Close the database session."""
        self.db.close()
