"""Retrospective scan of historical reports for unachievable criteria.

Scans the tensor_reports table for error entries that exceed their
uncertainty floor, producing a list of UNACHIEVABLE / GAP items.

Domain-neutral: no ship-domain vocabulary lives in this module.
All domain semantics are injected via API payloads / external artifacts.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from services.reference_uq_adjudicator import adjudicate, AdjudicatorResult, _finite_real

logger = logging.getLogger(__name__)


def _extract_error_entries(report_markdown: str) -> List[Dict[str, Any]]:
    """Extract error entries from report markdown.

    Looks for structured error tables in markdown format:
    - Lines matching pattern: criterion_name | threshold | error | u_ref
    - JSON blocks embedded in markdown

    Returns list of dicts with keys: criterion_name, threshold, error, u_ref.
    """
    entries = []

    # Try to find JSON blocks in markdown
    import re
    json_pattern = r'\{[^{}]*"criterion_name"[^{}]*\}'
    for match in re.finditer(json_pattern, report_markdown):
        try:
            entry = json.loads(match.group())
            if "criterion_name" in entry and "threshold" in entry:
                entries.append(entry)
        except json.JSONDecodeError:
            continue

    # Try to find pipe-delimited error tables
    lines = report_markdown.split("\n")
    for line in lines:
        if "|" in line and any(kw in line.lower() for kw in ["threshold", "error", "criterion"]):
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3:
                entry = {}
                for i, part in enumerate(parts):
                    part_lower = part.lower()
                    if "criterion" in part_lower or "name" in part_lower:
                        entry["criterion_name"] = part
                    elif "threshold" in part_lower:
                        try:
                            entry["threshold"] = float(parts[i + 1]) if i + 1 < len(parts) else None
                        except ValueError:
                            pass
                    elif "error" in part_lower:
                        try:
                            entry["error"] = float(parts[i + 1]) if i + 1 < len(parts) else None
                        except ValueError:
                            pass
                    elif "u_ref" in part_lower or "uncertainty" in part_lower:
                        try:
                            entry["u_ref"] = float(parts[i + 1]) if i + 1 < len(parts) else None
                        except ValueError:
                            pass
                if "criterion_name" in entry and "threshold" in entry:
                    entries.append(entry)

    return entries


def _json_magnitude(value: Any) -> Optional[float]:
    """Expose unusable nonnumeric/nonfinite magnitudes as null, not JSON NaN.

    Preserve finite values (including negative values for diagnosis); the
    verdict already records their validity. The stored report is unchanged.
    """
    return value if type(value) in (int, float) and _finite_real(value) else None


def scan_reports_for_unachievable(
    db: Session,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Scan historical reports for unachievable criteria.

    Args:
        db: SQLAlchemy session.
        limit: Maximum number of reports to scan.

    Returns:
        List of dicts with report_id, criterion_name, threshold, u_ref,
        verdict, artifact_ref, explanation.
    """
    from sqlalchemy import text

    # Get recent reports with markdown content
    rows = db.execute(
        text("""
            SELECT id, title, markdown, mission_id, created_at
            FROM tensor_reports
            WHERE markdown IS NOT NULL
            ORDER BY created_at DESC
            LIMIT :limit
        """),
        {"limit": limit},
    ).mappings().all()

    results = []
    for row in rows:
        report_id = row["id"]
        markdown = row["markdown"] or ""
        mission_id = row.get("mission_id")

        # Extract error entries from markdown
        entries = _extract_error_entries(markdown)

        for entry in entries:
            criterion_name = entry.get("criterion_name", "unknown")
            threshold = entry.get("threshold")
            u_ref = entry.get("u_ref")
            error = entry.get("error")

            if threshold is None:
                continue

            # Run adjudicator
            result: AdjudicatorResult = adjudicate(
                threshold=threshold,
                u_ref=u_ref,
                k=entry.get("k", 2),
            )

            # Only include UNACHIEVABLE or GAP
            if result.verdict in ("UNACHIEVABLE", "GAP"):
                artifact_ref = None
                if mission_id:
                    # Try to get artifact ref from mission
                    try:
                        mission_row = db.execute(
                            text("""
                                SELECT result->>'artifacts' as artifacts
                                FROM tensor_dev_missions
                                WHERE id = :mid
                            """),
                            {"mid": mission_id},
                        ).mappings().first()
                        if mission_row and mission_row.get("artifacts"):
                            artifacts = json.loads(mission_row["artifacts"])
                            if artifacts and isinstance(artifacts, list):
                                artifact_ref = artifacts[0].get("path", "") if isinstance(artifacts[0], dict) else str(artifacts[0])
                    except Exception:
                        pass

                results.append({
                    "report_id": report_id,
                    "criterion_name": criterion_name,
                    "threshold": _json_magnitude(threshold),
                    "u_ref": _json_magnitude(u_ref),
                    "verdict": result.verdict,
                    "artifact_ref": artifact_ref,
                    "explanation": result.explanation,
                })

    return results


def count_unachievable_by_verdict(
    db: Session,
    limit: int = 100,
) -> Dict[str, int]:
    """Count unachievable criteria by verdict type.

    Returns dict like {"UNACHIEVABLE": 5, "GAP": 3}.
    """
    items = scan_reports_for_unachievable(db, limit=limit)
    counts: Dict[str, int] = {}
    for item in items:
        v = item["verdict"]
        counts[v] = counts.get(v, 0) + 1
    return counts
