"""
Negative Findings Extractor
===========================
Extract negative findings from mission results, checks, and report criteria.

Schema:
- repo: str
- claim_fingerprint: str
- evidence_ref: str
- verdict: str
- strength: float
- date: str
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from database.config import SessionLocal


@dataclass
class NegativeFinding:
    """Represents a single negative finding."""

    repo: str
    claim_fingerprint: str
    evidence_ref: str
    verdict: str
    strength: float
    date: str
    mission_id: Optional[int] = None
    node_id: Optional[str] = None
    title: str = ""
    hypothesis: str = ""
    failure_reason: str = ""
    failure_kind: str = ""
    source_artifacts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repo": self.repo,
            "claim_fingerprint": self.claim_fingerprint,
            "evidence_ref": self.evidence_ref,
            "verdict": self.verdict,
            "strength": self.strength,
            "date": self.date,
            "mission_id": self.mission_id,
            "node_id": self.node_id,
            "title": self.title,
            "hypothesis": self.hypothesis,
            "failure_reason": self.failure_reason,
            "failure_kind": self.failure_kind,
            "source_artifacts": self.source_artifacts,
        }


class NegativeFindingsExtractor:
    """Extract negative findings from mission results and checks."""

    # Keywords indicating negative outcomes
    NEGATIVE_KEYWORDS = [
        "failed", "failure", "reject", "rejected", "invalid", "incorrect",
        "error", "exception", "timeout", "unreachable", "not supported",
        "mock", "stub", "not verified", "unverified", "disproved",
        "falsified", "negative", "no evidence", "insufficient",
    ]

    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()

    def _compute_fingerprint(self, repo: str, hypothesis: str) -> str:
        """Compute a SHA256 fingerprint for a hypothesis."""
        raw = f"{repo}:{hypothesis.strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]

    def _extract_from_result_json(self, result_json: Any) -> List[Dict[str, Any]]:
        """Extract negative findings from a mission result JSON."""
        findings = []
        if not isinstance(result_json, dict):
            return findings

        # Check for explicit negative findings
        if "negative_findings" in result_json:
            for nf in result_json["negative_findings"]:
                if isinstance(nf, dict):
                    findings.append(nf)

        # Check for checks/criteria with negative verdicts
        if "checks" in result_json:
            checks = result_json["checks"]
            if isinstance(checks, list):
                for check in checks:
                    if isinstance(check, dict):
                        verdict = check.get("verdict", "").lower()
                        if any(kw in verdict for kw in ["fail", "reject", "invalid", "error"]):
                            findings.append({
                                "check_name": check.get("name", ""),
                                "verdict": verdict,
                                "detail": check.get("detail", ""),
                            })

        # Check for report criteria failures
        if "report_criteria" in result_json:
            criteria = result_json["report_criteria"]
            if isinstance(criteria, list):
                for crit in criteria:
                    if isinstance(crit, dict):
                        status = crit.get("status", "").lower()
                        if status in ["fail", "rejected", "invalid"]:
                            findings.append({
                                "criteria_name": crit.get("name", ""),
                                "status": status,
                                "detail": crit.get("detail", ""),
                            })

        return findings

    def _parse_finding_to_nf(self, finding: Dict[str, Any], mission: Dict[str, Any]) -> NegativeFinding:
        """Parse a finding dict into a NegativeFinding object."""
        repo = mission.get("repo", "unknown")
        hypothesis = finding.get("hypothesis", finding.get("check_name", finding.get("criteria_name", "unknown")))
        failure_reason = finding.get("failure_reason", finding.get("detail", ""))
        verdict = finding.get("verdict", finding.get("status", "failed"))
        strength = finding.get("strength", 0.8)

        return NegativeFinding(
            repo=repo,
            claim_fingerprint=self._compute_fingerprint(repo, hypothesis),
            evidence_ref=finding.get("evidence_ref", f"mission:{mission.get('id')}"),
            verdict=verdict,
            strength=strength,
            date=mission.get("finished_at", datetime.utcnow().isoformat()),
            mission_id=mission.get("id"),
            node_id=finding.get("node_id"),
            title=finding.get("title", hypothesis),
            hypothesis=hypothesis,
            failure_reason=failure_reason,
            failure_kind=finding.get("failure_kind", "unknown"),
            source_artifacts=finding.get("source_artifacts", []),
        )

    def extract_from_mission(self, mission: Dict[str, Any]) -> List[NegativeFinding]:
        """Extract negative findings from a single mission."""
        result_json = mission.get("result")
        if not result_json:
            return []

        findings = self._extract_from_result_json(result_json)
        if not findings:
            return []

        return [self._parse_finding_to_nf(f, mission) for f in findings]

    def extract_from_db(self, limit: int = 1000) -> List[NegativeFinding]:
        """Extract negative findings from the database."""
        from sqlalchemy import text

        query = text("""
            SELECT id, repo, goal, result, status, created_at, finished_at
            FROM tensor_dev_missions
            WHERE status IN ('failed', 'stopped', 'revoked', 'succeeded')
              AND result IS NOT NULL
            ORDER BY finished_at DESC
            LIMIT :limit
        """)

        missions = self.db.execute(query, {"limit": limit}).mappings().all()
        all_findings = []

        for mission in missions:
            mission_dict = dict(mission)
            findings = self.extract_from_mission(mission_dict)
            all_findings.extend(findings)

        return all_findings

    def close(self):
        """Close the database session."""
        self.db.close()
