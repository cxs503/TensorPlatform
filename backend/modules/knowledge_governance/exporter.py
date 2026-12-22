"""Epistemic exporter — exports knowledge for AI training with trust labels.

Features:
- Exports only reviewed+published knowledge
- Attaches trust labels (production/evidence/reviewed/published)
- Formats for different training pipelines (JSONL, Parquet)
- Provenance preservation
"""
from __future__ import annotations

import json
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .trust_state_machine import TrustStateMachine, TrustState


@dataclass
class TrainingSample:
    """Single training sample with trust metadata."""
    sample_id: str
    content: str
    trust_state: str
    trust_score: float
    provenance: dict
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "sample_id": self.sample_id,
            "content": self.content,
            "trust_state": self.trust_state,
            "trust_score": self.trust_score,
            "provenance": self.provenance,
            "metadata": self.metadata,
        }


class EpistemicExporter:
    """Exports knowledge assets for AI training with epistemic layering.

    Rules:
    - Only published entries are exported
    - Trust labels are attached to each sample
    - Provenance chain is preserved
    - Export format configurable (JSONL, Parquet, etc.)
    """

    TRUST_SCORES = {
        "production": 0.2,
        "evidence": 0.5,
        "reviewed": 0.8,
        "published": 1.0,
    }

    def __init__(
        self,
        trust_machine: TrustStateMachine,
        output_dir: Optional[str] = None,
    ):
        self.trust_machine = trust_machine
        self.output_dir = Path(output_dir) if output_dir else None
        self.samples: list[TrainingSample] = []

    def export_published(
        self,
        entries: list[dict],
        format: str = "jsonl",
    ) -> list[TrainingSample]:
        """Export published knowledge entries for training.

        Args:
            entries: List of knowledge entry dicts
            format: Export format (jsonl, parquet, json)

        Returns:
            List of TrainingSample objects
        """
        self.samples = []

        for entry in entries:
            entry_id = entry.get("entry_id", "")
            current_state = self.trust_machine.get_state(entry_id)

            # Only export published entries
            if current_state != TrustState.PUBLISHED:
                continue

            # Build training sample
            content = self._build_content(entry)
            trust_score = self.TRUST_SCORES.get(current_state, 0.0)

            sample = TrainingSample(
                sample_id=entry_id,
                content=content,
                trust_state=current_state,
                trust_score=trust_score,
                provenance=entry.get("provenance", {}),
                metadata={
                    "exported_at": datetime.now(timezone.utc).isoformat(),
                    "format": format,
                    "trust_label": current_state,
                },
            )
            self.samples.append(sample)

        return self.samples

    def _build_content(self, entry: dict) -> str:
        """Build training content from entry.

        Combines problem statement, methodology, evidence, and conclusion.
        """
        parts = []

        problem = entry.get("problem_statement", {})
        if problem.get("goal"):
            parts.append(f"PROBLEM: {problem['goal']}")

        methodology = entry.get("methodology", {})
        if methodology.get("approach"):
            parts.append(f"METHODOLOGY: {methodology['approach']}")

        evidence = entry.get("evidence_chain", {})
        if evidence.get("artifacts"):
            parts.append(f"EVIDENCE: {json.dumps(evidence['artifacts'])}")

        conclusion = entry.get("conclusion", {})
        if conclusion.get("summary"):
            parts.append(f"CONCLUSION: {conclusion['summary']}")

        return "\n\n".join(parts)

    def export_to_file(
        self,
        filepath: Optional[str] = None,
        format: str = "jsonl",
    ) -> str:
        """Export samples to file.

        Args:
            filepath: Output file path (auto-generated if None)
            format: Export format

        Returns:
            Path to exported file
        """
        if not filepath:
            if self.output_dir:
                filepath = str(self.output_dir / f"training_export_{int(time.time())}.{format}")
            else:
                # Use temp directory as fallback
                tmpdir = tempfile.mkdtemp(prefix="kg_export_")
                filepath = str(Path(tmpdir) / f"training_export_{int(time.time())}.{format}")

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as f:
            if format == "jsonl":
                for sample in self.samples:
                    f.write(json.dumps(sample.to_dict(), ensure_ascii=False) + "\n")
            elif format == "json":
                json.dump([s.to_dict() for s in self.samples], f, ensure_ascii=False, indent=2)
            else:
                raise ValueError(f"Unsupported format: {format}")

        return filepath

    def get_export_stats(self) -> dict:
        """Get export statistics."""
        return {
            "total_entries": len(self.samples),
            "by_trust_state": {},
            "avg_trust_score": 0.0,
            "export_timestamp": datetime.now(timezone.utc).isoformat(),
        }
