"""Regression: a stale or forged digest must not authenticate changed content."""
import pytest

from modules.knowledge_governance.scanner import KnowledgeAsset, QRBlindVerifier


def asset():
    return KnowledgeAsset(
        asset_id="evidence-1", source_type="repo", source_id="repo-a",
        path="solver.py", line_start=1, line_end=5,
        snippet="result = 42", extracted_at="2024-01-01T00:00:00+00:00",
    )


def test_unchanged_asset_verifies():
    item = asset()
    blind = QRBlindVerifier.compute_blind_hash(item)
    assert QRBlindVerifier.verify_blind(item, blind)
    assert QRBlindVerifier.detect_fabrication(item)["verdict"] == "AUTHENTIC"
    assert not QRBlindVerifier.verify_blind(item, "wrong_hash")


@pytest.mark.parametrize("field,value", [
    ("snippet", "result = 999"),
    ("line_start", 2),
    ("line_end", 6),
    ("path", "other.py"),
    ("sha256", "abc123"),
])
def test_integrity_mismatch_rejected(field, value):
    item = asset()
    original_blind = QRBlindVerifier.compute_blind_hash(item)
    setattr(item, field, value)
    assert not QRBlindVerifier.verify_blind(item, original_blind)
    # Even an envelope recalculated from the unverified digest is insufficient.
    forged_blind = QRBlindVerifier.compute_blind_hash(item)
    assert not QRBlindVerifier.verify_blind(item, forged_blind)
    detection = QRBlindVerifier.detect_fabrication(item)
    assert detection["fabricated"]
    assert detection["confidence"] == 0.0
    assert "sha256_mismatch" in detection["issues"]
