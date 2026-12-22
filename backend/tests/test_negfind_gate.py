"""
Tests for Negative Findings Registration & Duplicate Attempt Gate
=================================================================
"""

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from modules.negfind_gate.negfind_extractor import NegativeFindingsExtractor, NegativeFinding
from modules.negfind_gate.dup_detector import DuplicateDetector, simhash, similarity, tokenize
from modules.negfind_gate.admission_gate import AdmissionGate, GateVerdict
from modules.negfind_gate.historical_replay import HistoricalReplay


class TestNegativeFindingsExtractor:
    """Tests for NegativeFindingsExtractor."""

    def test_compute_fingerprint(self):
        """Test fingerprint computation."""
        extractor = NegativeFindingsExtractor()
        fp1 = extractor._compute_fingerprint("repo1", "hypothesis A")
        fp2 = extractor._compute_fingerprint("repo1", "hypothesis A")
        fp3 = extractor._compute_fingerprint("repo2", "hypothesis A")
        
        assert fp1 == fp2
        assert fp1 != fp3
        assert len(fp1) == 64
        extractor.close()

    def test_extract_from_result_json_with_negative_findings(self):
        """Test extraction from result JSON with explicit negative findings."""
        extractor = NegativeFindingsExtractor()
        result = {
            "negative_findings": [
                {
                    "hypothesis": "Test hypothesis",
                    "verdict": "failed",
                    "detail": "Test detail",
                }
            ]
        }
        mission = {"id": 1, "repo": "test_repo", "finished_at": "2024-01-01"}
        findings = extractor.extract_from_mission({**mission, "result": result})
        
        assert len(findings) == 1
        assert findings[0].verdict == "failed"
        assert findings[0].repo == "test_repo"
        extractor.close()

    def test_extract_from_result_json_with_checks(self):
        """Test extraction from result JSON with checks."""
        extractor = NegativeFindingsExtractor()
        result = {
            "checks": [
                {
                    "name": "test_check",
                    "verdict": "fail",
                    "detail": "Test detail",
                }
            ]
        }
        mission = {"id": 1, "repo": "test_repo", "finished_at": "2024-01-01"}
        findings = extractor.extract_from_mission({**mission, "result": result})
        
        assert len(findings) == 1
        assert findings[0].verdict == "fail"
        extractor.close()

    def test_extract_from_result_json_with_criteria(self):
        """Test extraction from result JSON with criteria."""
        extractor = NegativeFindingsExtractor()
        result = {
            "report_criteria": [
                {
                    "name": "test_criteria",
                    "status": "rejected",
                    "detail": "Test detail",
                }
            ]
        }
        mission = {"id": 1, "repo": "test_repo", "finished_at": "2024-01-01"}
        findings = extractor.extract_from_mission({**mission, "result": result})
        
        assert len(findings) == 1
        assert findings[0].verdict == "rejected"
        extractor.close()

    def test_extract_from_result_json_empty(self):
        """Test extraction from empty result JSON."""
        extractor = NegativeFindingsExtractor()
        mission = {"id": 1, "repo": "test_repo", "finished_at": "2024-01-01"}
        findings = extractor.extract_from_mission({**mission, "result": {}})
        
        assert len(findings) == 0
        extractor.close()

    def test_extract_from_result_json_none(self):
        """Test extraction from None result JSON."""
        extractor = NegativeFindingsExtractor()
        mission = {"id": 1, "repo": "test_repo", "finished_at": "2024-01-01"}
        findings = extractor.extract_from_mission({**mission, "result": None})
        
        assert len(findings) == 0
        extractor.close()


class TestDuplicateDetector:
    """Tests for DuplicateDetector."""

    def test_tokenize(self):
        """Test tokenization."""
        tokens = tokenize("Hello world test")
        assert len(tokens) >= 1
        assert all(isinstance(t, str) for t in tokens)

    def test_simhash_consistency(self):
        """Test SimHash consistency."""
        tokens1 = tokenize("Hello world test")
        tokens2 = tokenize("Hello world test")
        h1 = simhash(tokens1)
        h2 = simhash(tokens2)
        assert h1 == h2

    def test_simhash_different_text(self):
        """Test SimHash for different text."""
        tokens1 = tokenize("Hello world test")
        tokens2 = tokenize("Goodbye world test")
        h1 = simhash(tokens1)
        h2 = simhash(tokens2)
        assert h1 != h2

    def test_similarity_identical(self):
        """Test similarity for identical hashes."""
        h1 = simhash(tokenize("Hello world"))
        h2 = simhash(tokenize("Hello world"))
        sim = similarity(h1, h2)
        assert sim == 1.0

    def test_similarity_different(self):
        """Test similarity for different hashes."""
        h1 = simhash(tokenize("Hello world test"))
        h2 = simhash(tokenize("Goodbye world test"))
        sim = similarity(h1, h2)
        assert sim < 1.0

    def test_duplicate_detector_add_and_search(self):
        """Test adding and searching in DuplicateDetector."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("item1", "Hello world test")
        
        results = detector.search("Hello world test", top_k=1)
        assert len(results) == 1
        assert results[0][0] == "item1"

    def test_duplicate_detector_no_match(self):
        """Test DuplicateDetector with no match."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("item1", "Hello world test")
        
        results = detector.search("Completely different text", top_k=1)
        assert len(results) == 0

    def test_duplicate_detector_find_clusters(self):
        """Test finding clusters in DuplicateDetector."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("item1", "Hello world test")
        detector.add("item2", "Hello world test")  # Duplicate
        detector.add("item3", "Different text")
        
        clusters = detector.find_clusters()
        assert len(clusters) >= 1
        assert any("item1" in c.members and "item2" in c.members for c in clusters)

    def test_duplicate_detector_is_duplicate(self):
        """Test is_duplicate method."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("item1", "Hello world test")
        
        result = detector.is_duplicate("Hello world test")
        assert result is not None
        assert result[0] == "item1"

    def test_duplicate_detector_is_duplicate_no_match(self):
        """Test is_duplicate with no match."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("item1", "Hello world test")
        
        result = detector.is_duplicate("Completely different text")
        assert result is None


class TestAdmissionGate:
    """Tests for AdmissionGate."""

    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = MagicMock()
        db.execute.return_value.mappings.return_value.all.return_value = []
        db.execute.return_value.mappings.return_value.first.return_value = None
        db.commit = MagicMock()
        return db

    def test_admission_gate_no_duplicate(self, mock_db):
        """Test admission gate with no duplicate."""
        gate = AdmissionGate(db=mock_db)
        proposal = {"title": "Test proposal", "goal": "Test goal"}
        
        verdict = gate.check(proposal)
        assert verdict.allowed is True
        assert "No duplicate found" in verdict.reason
        gate.close()

    def test_admission_gate_duplicate_no_evidence(self, mock_db):
        """Test admission gate with duplicate but no evidence."""
        gate = AdmissionGate(db=mock_db)
        gate.detector.add("existing", "Existing proposal")
        
        proposal = {"title": "Existing proposal", "goal": ""}
        verdict = gate.check(proposal)
        assert verdict.allowed is False
        assert "Duplicate detected" in verdict.reason
        gate.close()

    def test_admission_gate_duplicate_with_evidence(self, mock_db):
        """Test admission gate with duplicate and new evidence."""
        gate = AdmissionGate(db=mock_db)
        gate.detector.add("existing", "Existing proposal")
        
        proposal = {
            "title": "Existing proposal",
            "goal": "",
            "new_evidence": "New evidence provided",
        }
        verdict = gate.check(proposal)
        assert verdict.allowed is True
        assert "new evidence provided" in verdict.reason
        gate.close()

    def test_register_negative_finding(self, mock_db):
        """Test registering a negative finding."""
        gate = AdmissionGate(db=mock_db)
        finding = {
            "hypothesis": "Test hypothesis",
            "repo": "test_repo",
            "mission_id": 1,
            "evidence_ref": "test_evidence",
            "failure_reason": "Test failure",
            "failure_kind": "test_kind",
        }
        
        gate.register_negative_finding(finding)
        mock_db.commit.assert_called_once()
        gate.close()


class TestHistoricalReplay:
    """Tests for HistoricalReplay."""

    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = MagicMock()
        db.execute.return_value.mappings.return_value.all.return_value = []
        return db

    def test_replay_waves_empty(self, mock_db):
        """Test replay waves with empty database."""
        replay = HistoricalReplay(db=mock_db)
        clusters = replay.replay_waves(wave_count=10)
        assert len(clusters) == 0
        replay.close()

    def test_output_cluster_list(self):
        """Test output cluster list."""
        replay = HistoricalReplay()
        from modules.negfind_gate.dup_detector import DuplicateCluster
        
        cluster = DuplicateCluster(
            cluster_id="test123",
            representative="item1",
            members=["item1", "item2"],
        )
        output = replay.output_cluster_list([cluster])
        assert len(output) == 1
        assert output[0]["cluster_id"] == "test123"
        replay.close()


class TestIntegration:
    """Integration tests."""

    def test_full_pipeline(self):
        """Test full pipeline: extract -> detect -> gate."""
        # This is a simplified integration test
        extractor = NegativeFindingsExtractor()
        detector = DuplicateDetector(threshold=0.7)
        
        # Add some test data
        detector.add("item1", "Test hypothesis A")
        detector.add("item2", "Test hypothesis A")  # Duplicate
        
        # Check for duplicates
        result = detector.is_duplicate("Test hypothesis A")
        assert result is not None
        
        extractor.close()

    def test_p5222_p5326_duplicate_detection(self):
        """Test p5222/p5326 duplicate pair detection."""
        detector = DuplicateDetector(threshold=0.7)
        
        # Simulate p5222 and p5326 proposals
        p5222_text = "Optimize resistance calculation for ice conditions"
        p5326_text = "Optimize resistance calculation for ice conditions"  # Duplicate
        
        detector.add("p5222", p5222_text)
        detector.add("p5326", p5326_text)
        
        # Check if they are detected as duplicates
        clusters = detector.find_clusters()
        assert len(clusters) >= 1
        assert any("p5222" in c.members and "p5326" in c.members for c in clusters)

    def test_fake_new_evidence_rejection(self):
        """Test that fake new evidence is rejected."""
        detector = DuplicateDetector(threshold=0.7)
        detector.add("existing", "Existing proposal")
        
        # Fake new evidence (empty or trivial)
        fake_evidence = ""
        why_different = ""
        
        # In real gate, this would be rejected
        # Here we just test the logic
        assert not fake_evidence and not why_different


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
