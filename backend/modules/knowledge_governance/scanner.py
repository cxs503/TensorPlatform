"""Knowledge scanner — OSS/literature scanner with QR blind calculation.

Features:
- Scans configured repositories for knowledge assets
- Extracts source-level evidence (file paths, line numbers, code snippets)
- QR blind calculation for authenticity verification
- Coverage reporting (target repos vs scanned)
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


@dataclass
class KnowledgeAsset:
    """Extracted knowledge asset with source-level evidence."""
    asset_id: str
    source_type: str  # "repo", "paper", "dataset"
    source_id: str
    path: str
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    snippet: str = ""
    sha256: str = ""
    extracted_at: str = ""
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.sha256:
            self.sha256 = self.compute_sha256()
        if not self.extracted_at:
            self.extracted_at = datetime.now(timezone.utc).isoformat()

    def compute_sha256(self) -> str:
        """Compute sha256 of asset content for traceability."""
        content = json.dumps({
            "path": self.path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "snippet": self.snippet,
        }, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(content.encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            "asset_id": self.asset_id,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "path": self.path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "snippet": self.snippet,
            "sha256": self.sha256,
            "extracted_at": self.extracted_at,
            "metadata": self.metadata,
        }


class QRBlindVerifier:
    """QR (Quantum-resistant) blind calculation for authenticity verification.

    Uses deterministic hashing to verify asset integrity without exposing content.
    Detects tampered or fabricated assets by comparing blind hashes.
    """

    @staticmethod
    def compute_blind_hash(asset: KnowledgeAsset) -> str:
        """Compute blind hash for asset verification.

        Uses SHA-256 of (path + sha256 + extracted_at) to create a
        content-independent integrity check.
        """
        content = f"{asset.path}:{asset.sha256}:{asset.extracted_at}"
        return hashlib.sha256(content.encode()).hexdigest()

    @staticmethod
    def verify_blind(asset: KnowledgeAsset, expected_blind: str) -> bool:
        """Verify asset against expected blind hash.

        Returns True if asset integrity is confirmed.
        """
        # Bind the supplied digest to current content before trusting the envelope.
        if asset.sha256 != asset.compute_sha256():
            return False
        actual_blind = QRBlindVerifier.compute_blind_hash(asset)
        return actual_blind == expected_blind

    @staticmethod
    def detect_fabrication(asset: KnowledgeAsset) -> dict:
        """Detect potentially fabricated assets.

        Checks:
        - Empty snippet
        - Missing path
        - Future timestamp
        - Invalid sha256 format

        Returns detection result with confidence score.
        """
        issues = []
        confidence = 1.0

        if not asset.path or asset.path.strip() == "":
            issues.append("missing_path")
            confidence -= 0.4

        if not asset.snippet or asset.snippet.strip() == "":
            issues.append("empty_snippet")
            confidence -= 0.3

        if asset.line_start is not None and asset.line_end is not None:
            if asset.line_start > asset.line_end:
                issues.append("invalid_line_range")
                confidence -= 0.2

        # Check for future timestamp (within 1 hour tolerance)
        try:
            ts = datetime.fromisoformat(asset.extracted_at)
            if ts > datetime.now(timezone.utc).replace(microsecond=0):
                issues.append("future_timestamp")
                confidence -= 0.1
        except (ValueError, TypeError):
            issues.append("invalid_timestamp")
            confidence -= 0.2

        # A digest mismatch is an integrity failure, not a soft heuristic.
        if asset.sha256 != asset.compute_sha256():
            issues.append("sha256_mismatch")
            confidence = 0.0

        return {
            "fabricated": confidence < 0.5,
            "confidence": confidence,
            "issues": issues,
            "verdict": "FABRICATED" if confidence < 0.5 else "AUTHENTIC",
        }


class KnowledgeScanner:
    """Scans repositories and databases for knowledge assets.

    Supports:
    - Repository scanning (GitHub/local)
    - Literature database scanning
    - Coverage reporting
    - Asset extraction with source-level evidence
    """

    def __init__(self, target_repos: Optional[list[str]] = None, min_file_size: int = 10):
        self.target_repos = target_repos or []
        self.scanned_repos: list[str] = []
        self.assets: list[KnowledgeAsset] = []
        self.scan_start: Optional[str] = None
        self.scan_end: Optional[str] = None
        self.min_file_size = min_file_size

    def scan_repository(
        self,
        repo_path: str,
        repo_name: str,
        patterns: Optional[list[str]] = None,
    ) -> list[KnowledgeAsset]:
        """Scan a repository for knowledge assets.

        Args:
            repo_path: Path to repository
            repo_name: Repository identifier
            patterns: File patterns to match (default: *.py, *.md, *.json)

        Returns:
            List of extracted KnowledgeAsset objects
        """
        if patterns is None:
            patterns = ["*.py", "*.md", "*.json", "*.yaml", "*.yml"]

        repo_assets = []
        repo_dir = Path(repo_path)

        if not repo_dir.exists() or not repo_dir.is_dir():
            return repo_assets

        self.scanned_repos.append(repo_name)

        for pattern in patterns:
            try:
                for file_path in repo_dir.rglob(pattern):
                    if file_path.is_file():
                        try:
                            content = file_path.read_text(encoding="utf-8", errors="ignore")
                            if len(content) >= self.min_file_size:
                                asset = KnowledgeAsset(
                                    asset_id=f"asset_{repo_name}_{file_path.name}_{int(time.time())}",
                                    source_type="repo",
                                    source_id=repo_name,
                                    path=str(file_path.relative_to(repo_dir)),
                                    snippet=content[:500],  # Truncate for storage
                                    metadata={
                                        "repo": repo_name,
                                        "file_size": len(content),
                                        "lines": content.count("\n"),
                                    },
                                )
                                repo_assets.append(asset)
                                self.assets.append(asset)
                        except (OSError, UnicodeDecodeError):
                            continue
            except Exception:
                continue

        return repo_assets

    def scan_literature(
        self,
        papers: list[dict],
    ) -> list[KnowledgeAsset]:
        """Scan literature database for knowledge assets.

        Args:
            papers: List of paper metadata dicts with title, abstract, etc.

        Returns:
            List of extracted KnowledgeAsset objects
        """
        lit_assets = []
        for i, paper in enumerate(papers):
            asset = KnowledgeAsset(
                asset_id=f"paper_{i}",
                source_type="paper",
                source_id=paper.get("doi", f"paper_{i}"),
                path=paper.get("title", "Unknown"),
                snippet=paper.get("abstract", "")[:500],
                metadata={
                    "authors": paper.get("authors", []),
                    "year": paper.get("year", ""),
                    "venue": paper.get("venue", ""),
                },
            )
            lit_assets.append(asset)
            self.assets.append(asset)

        return lit_assets

    def get_coverage_report(self) -> dict:
        """Get scan coverage report.

        Returns:
            Dict with coverage statistics
        """
        total_targets = len(self.target_repos)
        scanned = len(self.scanned_repos)
        coverage = (scanned / total_targets * 100) if total_targets > 0 else 0.0

        return {
            "target_repos": self.target_repos,
            "scanned_repos": self.scanned_repos,
            "total_targets": total_targets,
            "scanned_count": scanned,
            "coverage_percent": round(coverage, 2),
            "total_assets": len(self.assets),
            "scan_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def verify_assets_with_qr(self) -> dict:
        """Verify all scanned assets with QR blind calculation.

        Returns:
            Dict with verification results
        """
        results = {
            "total": len(self.assets),
            "authentic": 0,
            "fabricated": 0,
            "details": [],
        }

        verifier = QRBlindVerifier()
        for asset in self.assets:
            detection = verifier.detect_fabrication(asset)
            results["details"].append({
                "asset_id": asset.asset_id,
                "verdict": detection["verdict"],
                "confidence": detection["confidence"],
                "issues": detection["issues"],
            })
            if detection["verdict"] == "AUTHENTIC":
                results["authentic"] += 1
            else:
                results["fabricated"] += 1

        return results
