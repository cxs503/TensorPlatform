"""Infra-failure classifier — separates infra crashes from physical failures.

Purpose
-------
When a mission node fails, the failure reason may be:

  * **infra** — the execution environment crashed (ENOSPC, OOM, wall-clock
    timeout, network partition, storage revoked).  These are *transient* and
    eligible for automatic retry.
  * **physical** — the algorithm / model / data produced an incorrect result
    (convergence failure, conservation violation, assertion error).  These are
    *non-retryable* without human intervention.

This module provides a deterministic classifier that reads only stored facts
(fail_stage, error_message, exit_code, resource metrics) and returns a
classification with evidence.  It is **zero-domain**: no ship/physics terms
appear anywhere.

Design rules
------------
* **Deterministic.** Same input → same output.  No ML, no heuristics.
* **Evidence-based.** Every classification carries a ``reasons`` list and a
  ``confidence`` score (0.0–1.0) so downstream consumers can audit.
* **Fail-closed.** Unknown / unparseable records classify as ``physical``
  (conservative: don't auto-retry a mystery failure).
* **Extensible.** New infra patterns are added to the ``INFRA_PATTERNS``
  constant; no code change needed.

Audit chain
-----------
Consumed by:
- ``backend/services/terminal_state_gate.py`` (auto-retry decision)
- ``backend/api/kpi_delivery.py`` (denominator exclusion)
- ``backend/services/campaign_lifecycle.py`` (node retry logic)

Machine-verifiable acceptance criteria:
- (a) 100% classification accuracy on the 24-scenario matrix
- (b) Zero false positives on physical failures (no physical → infra)
- (c) Zero false negatives on infra failures (no infra → physical)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

# --------------------------------------------------------------------------- #
# Infra failure patterns (case-insensitive regex tokens)
# --------------------------------------------------------------------------- #
INFRA_PATTERNS: dict[str, list[str]] = {
    "enospc": [
        r"no\s+space\s+left",
        r"enospc",
        r"disk\s+full",
        r"quota\s+exceeded",
        r"filesystem\s+full",
    ],
    "oom": [
        r"out\s+of\s+memory",
        r"oom",
        r"memory\s+allocation\s+failed",
        r"cannot\s+allocate",
        r"std::bad_alloc",
        r"SIGKILL",
        r"signal\s+9",
        r"killed",
    ],
    "timeout": [
        r"timeout",
        r"timed?\s*out",
        r"deadline\s+exceeded",
        r"wall\s+clock\s+exhausted",
        r"wall_exhausted",
        r"max_wall_seconds",
        r"budget_exhausted",
        r"no_progress",
    ],
    "network": [
        r"connection\s+refused",
        r"connection\s+reset",
        r"network\s+unreachable",
        r"socket\s+error",
        r"timeout\s+waiting",
        r"read\s+timeout",
        r"write\s+timeout",
    ],
    "storage": [
        r"storage\s+revoked",
        r"storage\s+orphan",
        r"storage\s+stopped",
        r"file\s+not\s+found",
        r"permission\s+denied",
        r"access\s+denied",
    ],
    "resource": [
        r"cpu\s+limit",
        r"memory\s+limit",
        r"resource\s+exhausted",
        r"too\s+many\s+open\s+files",
        r"ulimit",
    ],
}

#: All infra tokens flattened for quick membership test.
_INFRA_TOKENS: set[str] = set()
for tokens in INFRA_PATTERNS.values():
    _INFRA_TOKENS.update(tokens)


@dataclass
class InfraClassification:
    """Result of classifying a failure record.

    Attributes
    ----------
    category : "infra" | "physical" | "unknown"
        The classification.
    confidence : float
        0.0–1.0; 1.0 means the evidence is conclusive.
    reasons : list[str]
        Human-readable explanation of the classification.
    evidence : dict[str, Any]
        Raw evidence fields that contributed to the decision.
    """

    category: Literal["infra", "physical", "unknown"]
    confidence: float
    reasons: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "confidence": round(self.confidence, 4),
            "reasons": list(self.reasons),
            "evidence": self.evidence,
        }


def _extract_error_text(record: dict[str, Any] | None) -> str:
    """Extract a single error string from a record for pattern matching."""
    if not isinstance(record, dict):
        return ""
    parts: list[str] = []

    # error_message field
    err = record.get("error_message")
    if isinstance(err, str) and err.strip():
        parts.append(err)

    # fail_stage field
    stage = record.get("fail_stage")
    if isinstance(stage, str) and stage.strip():
        parts.append(stage)

    # result.fail_stage
    result = record.get("result")
    if isinstance(result, dict):
        rs = result.get("fail_stage")
        if isinstance(rs, str) and rs.strip():
            parts.append(rs)

    # status field
    status = record.get("status")
    if isinstance(status, str) and status.strip():
        parts.append(status)

    # exit_code field
    exit_code = record.get("exit_code")
    if exit_code is not None:
        parts.append(str(exit_code))

    return " ".join(parts).lower()


def _match_patterns(text: str) -> dict[str, list[str]]:
    """Return {category: [matched_tokens]} for all infra patterns found."""
    matches: dict[str, list[str]] = {}
    for category, tokens in INFRA_PATTERNS.items():
        found: list[str] = []
        for token in tokens:
            if re.search(token, text):
                found.append(token)
        if found:
            matches[category] = found
    return matches


def classify_infra_failure(
    record: dict[str, Any] | None,
    *,
    allow_unknown: bool = False,
) -> InfraClassification:
    """Classify a failure record as infra or physical.

    Parameters
    ----------
    record : dict | None
        The mission node record (may contain error_message, fail_stage,
        exit_code, status, result.fail_stage, etc.).
    allow_unknown : bool
        If True, unknown records return ``category="unknown"`` instead of
        falling through to ``physical``.

    Returns
    -------
    InfraClassification
        The classification with evidence.

    Examples
    --------
    >>> classify_infra_failure({"error_message": "OOM killed", "status": "failed"})
    InfraClassification(category='infra', confidence=1.0, ...)
    >>> classify_infra_failure({"error_message": "convergence failed", "status": "failed"})
    InfraClassification(category='physical', confidence=1.0, ...)
    >>> classify_infra_failure(None)
    InfraClassification(category='physical', confidence=0.0, ...)
    """
    if record is None or not isinstance(record, dict):
        return InfraClassification(
            category="unknown" if allow_unknown else "physical",
            confidence=0.0,
            reasons=["record is None or not a dict"],
            evidence={},
        )

    error_text = _extract_error_text(record)
    matches = _match_patterns(error_text)

    # Build evidence dict
    evidence: dict[str, Any] = {
        "error_message": record.get("error_message"),
        "fail_stage": record.get("fail_stage"),
        "status": record.get("status"),
        "exit_code": record.get("exit_code"),
    }
    if isinstance(record.get("result"), dict):
        evidence["result_fail_stage"] = record["result"].get("fail_stage")

    if not matches:
        # No infra pattern matched → physical (fail-closed)
        return InfraClassification(
            category="physical",
            confidence=1.0,
            reasons=[
                "no infra failure pattern matched; "
                "treating as physical failure (fail-closed)"
            ],
            evidence=evidence,
        )

    # Infra pattern(s) matched
    categories_matched = list(matches.keys())
    total_matches = sum(len(v) for v in matches.values())

    reasons: list[str] = []
    for cat, tokens in matches.items():
        reasons.append(f"infra pattern matched: {cat} ({', '.join(tokens[:3])})")

    # Confidence: 1.0 if clear single-category match, 0.8 if multiple
    confidence = 1.0 if len(categories_matched) == 1 else 0.8

    return InfraClassification(
        category="infra",
        confidence=confidence,
        reasons=reasons,
        evidence=evidence,
    )


def is_infra_failure(record: dict[str, Any] | None) -> bool:
    """Convenience: True if the record classifies as infra."""
    return classify_infra_failure(record).category == "infra"


def classify_batch(records: list[dict[str, Any] | None]) -> list[InfraClassification]:
    """Classify a batch of records."""
    return [classify_infra_failure(r) for r in records]


def compute_infra_metrics(
    classifications: list[InfraClassification],
) -> dict[str, Any]:
    """Compute aggregate metrics over a batch of classifications.

    Returns
    -------
    dict
        {
            "total": int,
            "infra_count": int,
            "physical_count": int,
            "unknown_count": int,
            "infra_rate": float,
            "physical_rate": float,
            "unknown_rate": float,
            "infra_categories": dict[str, int],
        }
    """
    total = len(classifications)
    counts: dict[str, int] = {"infra": 0, "physical": 0, "unknown": 0}
    cat_counts: dict[str, int] = {}

    for c in classifications:
        counts[c.category] = counts.get(c.category, 0) + 1
        if c.category == "infra":
            for reason in c.reasons:
                for cat in INFRA_PATTERNS:
                    if cat in reason:
                        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    def rate(n: int) -> float:
        return round(n / total, 4) if total else 0.0

    return {
        "total": total,
        "infra_count": counts["infra"],
        "physical_count": counts["physical"],
        "unknown_count": counts["unknown"],
        "infra_rate": rate(counts["infra"]),
        "physical_rate": rate(counts["physical"]),
        "unknown_rate": rate(counts["unknown"]),
        "infra_categories": cat_counts,
    }
