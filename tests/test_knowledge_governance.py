"""Tests for Knowledge Governance Infrastructure (P465W2-N10).

Covers:
- Trust state machine (transitions, self-review prohibition, history)
- Scanner (repo scan, literature scan, QR blind verification, coverage)
- Exporter (published export, trust labels, file output)
- API endpoints (trust transition, scan, export, health, QR verify)
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from modules.knowledge_governance import (
    EpistemicExporter,
    KnowledgeScanner,
    QRBlindVerifier,
    TrustStateMachine,
    TrustState,
    TrustTransitionError,
)
from api import knowledge_governance_api


# ── Fixtures ──

@pytest.fixture
def trust_machine():
    return TrustStateMachine()


@pytest.fixture
def scanner():
    return KnowledgeScanner(target_repos=["repo_a", "repo_b", "repo_c"])


@pytest.fixture
def exporter(trust_machine):
    return EpistemicExporter(trust_machine)


@pytest.fixture
def fresh_client():
    """Create a fresh FastAPI app with isolated knowledge governance router."""
    from fastapi import FastAPI
    # Reset global state
    knowledge_governance_api._trust_machine = TrustStateMachine()
    knowledge_governance_api._scanner = KnowledgeScanner()
    knowledge_governance_api._exporter = None
    
    app = FastAPI()
    app.include_router(knowledge_governance_api.router)
    return TestClient(app)


@pytest.fixture
def sample_entry():
    return {
        "entry_id": "ke_test123",
        "problem_statement": {"goal": "Test goal", "domain": "test"},
        "methodology": {"approach": "Test approach"},
        "evidence_chain": {"artifacts": [{"path": "test.txt"}]},
        "conclusion": {"summary": "Test conclusion"},
        "provenance": {"source_type": "test", "source_id": "1"},
    }


def _advance_trust(machine, entry_id, target):
    for state in ("production", "evidence", "reviewed", "published"):
        machine.transition(entry_id, state, "reviewer1" if state == "reviewed" else "user1", evidence_hash="a" * 64)
        if state == target:
            return


def _advance_trust_api(client, entry_id, target):
    for state in ("production", "evidence", "reviewed", "published"):
        response = client.post(f"/tensor/knowledge-governance/trust/{entry_id}/transition", json={
            "entry_id": entry_id, "to_state": state,
            "actor": "reviewer1" if state == "reviewed" else "user1",
            "evidence_hash": "a" * 64,
        })
        assert response.status_code == 200, response.text
        if state == target:
            return


# ── Trust State Machine Tests ──

class TestTrustStateMachine:
    def test_initial_state_none(self, trust_machine):
        assert trust_machine.get_state("entry1") is None

    def test_transition_production_to_evidence(self, trust_machine):
        record = trust_machine.transition("entry1", "production", "user1", "Initial")
        assert record.to_state == "production"
        assert trust_machine.get_state("entry1") == "production"

    def test_transition_evidence_to_reviewed(self, trust_machine):
        trust_machine.transition("entry1", "production", "user1", "Initial")
        trust_machine.transition("entry1", "evidence", "user1", "Evidence added", "hash123")
        record = trust_machine.transition(
            "entry1", "reviewed", "reviewer1", "Reviewed", "evidence_hash"
        )
        assert record.to_state == "reviewed"
        assert trust_machine.get_state("entry1") == "reviewed"

    def test_transition_reviewed_to_published(self, trust_machine):
        trust_machine.transition("entry1", "production", "user1", "Initial")
        trust_machine.transition("entry1", "evidence", "user1", "Evidence", "hash1")
        trust_machine.transition("entry1", "reviewed", "reviewer1", "Reviewed", "hash2")
        record = trust_machine.transition("entry1", "published", "admin1", "Approved")
        assert record.to_state == "published"
        assert trust_machine.get_state("entry1") == "published"

    def test_self_review_prohibited(self, trust_machine):
        trust_machine.set_producer("entry1", "producer1")
        trust_machine.transition("entry1", "production", "producer1", "Initial")
        trust_machine.transition("entry1", "evidence", "producer1", "Evidence", "hash1")
        with pytest.raises(TrustTransitionError, match="cannot self-review"):
            trust_machine.transition("entry1", "reviewed", "producer1", "Self review", "hash2")

    def test_evidence_hash_required(self, trust_machine):
        trust_machine.transition("entry1", "production", "user1", "Initial")
        trust_machine.transition("entry1", "evidence", "user1", "Evidence", "hash1")
        with pytest.raises(TrustTransitionError, match="Evidence hash required"):
            trust_machine.transition("entry1", "reviewed", "reviewer1", "Reviewed")

    def test_transition_history(self, trust_machine):
        trust_machine.transition("entry1", "production", "user1", "Initial")
        trust_machine.transition("entry1", "evidence", "user1", "Evidence", "hash1")
        history = trust_machine.get_history("entry1")
        assert len(history) == 2
        assert history[0]["to_state"] == "production"
        assert history[1]["to_state"] == "evidence"

    def test_exportable_entries(self, trust_machine):
        _advance_trust(trust_machine, "entry1", "published")
        _advance_trust(trust_machine, "entry2", "reviewed")
        exportable = trust_machine.get_exportable_entries()
        assert "entry1" in exportable
        assert "entry2" not in exportable

    def test_state_distribution(self, trust_machine):
        trust_machine.transition("entry1", "production", "user1", "Initial")
        _advance_trust(trust_machine, "entry2", "evidence")
        _advance_trust(trust_machine, "entry3", "published")
        dist = trust_machine.get_state_distribution()
        assert dist["production"] == 1
        assert dist["evidence"] == 1
        assert dist["published"] == 1

    def test_verify_producer_not_self_review(self, trust_machine):
        trust_machine.set_producer("entry1", "producer1")
        assert trust_machine.verify_producer_not_self_review("entry1", "reviewer1") is True
        assert trust_machine.verify_producer_not_self_review("entry1", "producer1") is False


# ── Scanner Tests ──

class TestKnowledgeScanner:
    def test_scan_repository(self, scanner, tmp_path):
        # Create test repo structure
        repo_dir = tmp_path / "test_repo"
        repo_dir.mkdir()
        (repo_dir / "test.py").write_text("print('hello world this is a test file')")
        (repo_dir / "readme.md").write_text("# Test Repository\n\nThis is a test readme file with enough content.")

        assets = scanner.scan_repository(str(repo_dir), "test_repo")
        assert len(assets) >= 2
        assert all(a.source_type == "repo" for a in assets)

    def test_scan_literature(self, scanner):
        papers = [
            {"doi": "10.1234/test", "title": "Test Paper", "abstract": "Abstract text with sufficient length for testing purposes."},
            {"doi": "10.5678/test2", "title": "Another Paper", "abstract": "More text content here for validation."},
        ]
        assets = scanner.scan_literature(papers)
        assert len(assets) == 2
        assert all(a.source_type == "paper" for a in assets)

    def test_coverage_report(self, scanner, tmp_path):
        scanner.target_repos = ["repo_a", "repo_b", "repo_c"]
        repo_dir = tmp_path / "repo_a"
        repo_dir.mkdir()
        (repo_dir / "test.py").write_text("code content here")
        scanner.scan_repository(str(repo_dir), "repo_a")

        report = scanner.get_coverage_report()
        assert report["total_targets"] == 3
        assert report["scanned_count"] == 1
        assert report["coverage_percent"] == pytest.approx(33.33, abs=0.1)

    def test_qr_blind_verification(self, scanner):
        from modules.knowledge_governance.scanner import KnowledgeAsset
        asset = KnowledgeAsset(
            asset_id="test1",
            source_type="repo",
            source_id="r1",
            path="test.py",
            snippet="print('hello')",
        )
        blind = QRBlindVerifier.compute_blind_hash(asset)
        assert QRBlindVerifier.verify_blind(asset, blind) is True
        assert QRBlindVerifier.verify_blind(asset, "wrong_hash") is False

    def test_fabrication_detection(self, scanner):
        from modules.knowledge_governance.scanner import KnowledgeAsset
        # Valid asset
        valid = KnowledgeAsset(
            asset_id="v1", source_type="repo", source_id="r1",
            path="test.py", snippet="code", line_start=1, line_end=10,
        )
        result = QRBlindVerifier.detect_fabrication(valid)
        assert result["verdict"] == "AUTHENTIC"
        assert result["confidence"] >= 0.8

        # Fabricated asset (empty snippet, future timestamp)
        from datetime import datetime, timezone, timedelta
        future_ts = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
        fake = KnowledgeAsset(
            asset_id="f1", source_type="repo", source_id="r1",
            path="", snippet="", line_start=10, line_end=5,
            extracted_at=future_ts,
        )
        result = QRBlindVerifier.detect_fabrication(fake)
        assert result["verdict"] == "FABRICATED"
        assert result["confidence"] < 0.5


# ── Exporter Tests ──

class TestEpistemicExporter:
    def test_export_published_only(self, exporter, trust_machine):
        _advance_trust(trust_machine, "entry1", "published")
        _advance_trust(trust_machine, "entry2", "reviewed")

        entries = [
            {"entry_id": "entry1", "problem_statement": {"goal": "G1"}, "methodology": {"approach": "M1"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C1"}, "provenance": {}},
            {"entry_id": "entry2", "problem_statement": {"goal": "G2"}, "methodology": {"approach": "M2"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C2"}, "provenance": {}},
        ]
        samples = exporter.export_published(entries)
        assert len(samples) == 1
        assert samples[0].sample_id == "entry1"

    def test_export_trust_labels(self, exporter, trust_machine):
        _advance_trust(trust_machine, "entry1", "published")
        entries = [{"entry_id": "entry1", "problem_statement": {"goal": "G"}, "methodology": {"approach": "M"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C"}, "provenance": {}}]
        samples = exporter.export_published(entries)
        assert samples[0].trust_state == "published"
        assert samples[0].trust_score == 1.0

    def test_export_to_jsonl(self, exporter, trust_machine, tmp_path):
        _advance_trust(trust_machine, "entry1", "published")
        entries = [{"entry_id": "entry1", "problem_statement": {"goal": "G"}, "methodology": {"approach": "M"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C"}, "provenance": {}}]
        samples = exporter.export_published(entries)
        filepath = exporter.export_to_file(str(tmp_path / "export.jsonl"), format="jsonl")
        assert Path(filepath).exists()
        with open(filepath) as f:
            line = f.readline()
            data = json.loads(line)
            assert data["sample_id"] == "entry1"

    def test_export_to_json(self, exporter, trust_machine, tmp_path):
        _advance_trust(trust_machine, "entry1", "published")
        entries = [{"entry_id": "entry1", "problem_statement": {"goal": "G"}, "methodology": {"approach": "M"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C"}, "provenance": {}}]
        samples = exporter.export_published(entries)
        filepath = exporter.export_to_file(str(tmp_path / "export.json"), format="json")
        assert Path(filepath).exists()
        with open(filepath) as f:
            data = json.load(f)
            assert len(data) == 1

    def test_export_stats(self, exporter, trust_machine):
        _advance_trust(trust_machine, "entry1", "published")
        entries = [{"entry_id": "entry1", "problem_statement": {"goal": "G"}, "methodology": {"approach": "M"}, "evidence_chain": {"artifacts": []}, "conclusion": {"summary": "C"}, "provenance": {}}]
        exporter.export_published(entries)
        stats = exporter.get_export_stats()
        assert stats["total_entries"] == 1
        assert "export_timestamp" in stats


# ── API Endpoint Tests ──

class TestKnowledgeGovernanceAPI:
    def test_health_check(self, fresh_client):
        resp = fresh_client.get("/tensor/knowledge-governance/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert "trust_states" in data

    def test_trust_transition(self, fresh_client):
        resp = fresh_client.post("/tensor/knowledge-governance/trust/entry1/transition", json={
            "entry_id": "entry1",
            "to_state": "production",
            "actor": "user1",
            "reason": "Initial",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["to_state"] == "production"

    def test_get_trust_state(self, fresh_client):
        _advance_trust_api(fresh_client, "entry1", "published")
        resp = fresh_client.get("/tensor/knowledge-governance/trust/entry1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["current_state"] == "published"
        assert data["is_exportable"] is True

    def test_reject_direct_publish(self, fresh_client):
        response = fresh_client.post("/tensor/knowledge-governance/trust/entry1/transition", json={
            "entry_id": "entry1", "to_state": "published", "actor": "admin1",
        })
        assert response.status_code == 400
        assert fresh_client.get("/tensor/knowledge-governance/trust/entry1").status_code == 404

    def test_trust_transition_404(self, fresh_client):
        resp = fresh_client.get("/tensor/knowledge-governance/trust/nonexistent")
        assert resp.status_code == 404

    def test_scan_repositories(self, fresh_client, tmp_path):
        repo_dir = tmp_path / "test_repo"
        repo_dir.mkdir()
        (repo_dir / "test.py").write_text("code content here for scanning")

        resp = fresh_client.post("/tensor/knowledge-governance/scan", json={
            "repo_paths": [str(repo_dir)],
            "repo_names": ["test_repo"],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_assets"] >= 1

    def test_scan_coverage(self, fresh_client):
        resp = fresh_client.get("/tensor/knowledge-governance/scan/coverage")
        assert resp.status_code == 200
        data = resp.json()
        assert "coverage_percent" in data

    def test_export_published(self, fresh_client):
        # First transition entry to published
        _advance_trust_api(fresh_client, "entry1", "published")

        resp = fresh_client.post("/tensor/knowledge-governance/export", json={
            "entries": [
                {
                    "entry_id": "entry1",
                    "problem_statement": {"goal": "G"},
                    "methodology": {"approach": "M"},
                    "evidence_chain": {"artifacts": []},
                    "conclusion": {"summary": "C"},
                    "provenance": {},
                }
            ],
            "format": "jsonl",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_exported"] == 1
        assert "export_path" in data

    def test_export_no_published(self, fresh_client):
        resp = fresh_client.post("/tensor/knowledge-governance/export", json={
            "entries": [
                {
                    "entry_id": "entry1",
                    "problem_statement": {"goal": "G"},
                    "methodology": {"approach": "M"},
                    "evidence_chain": {"artifacts": []},
                    "conclusion": {"summary": "C"},
                    "provenance": {},
                }
            ],
            "format": "jsonl",
        })
        assert resp.status_code == 400

    def test_export_stats(self, fresh_client):
        resp = fresh_client.get("/tensor/knowledge-governance/export/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_entries" in data

    def test_verify_qr_blind(self, fresh_client):
        resp = fresh_client.post("/tensor/knowledge-governance/verify/qr", json={
            "asset_id": "test1",
            "source_type": "repo",
            "source_id": "r1",
            "path": "test.py",
            "snippet": "print('hello')",
            "line_start": 1,
            "line_end": 10,
            "sha256": "abc123",
            "extracted_at": "2024-01-01T00:00:00+00:00",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "verdict" in data
        assert "confidence" in data

    def test_self_review_prohibited_via_api(self, fresh_client):
        # Set producer (simulated via transition with actor)
        fresh_client.post("/tensor/knowledge-governance/trust/entry1/transition", json={
            "entry_id": "entry1",
            "to_state": "production",
            "actor": "producer1",
            "reason": "Initial",
        })
        fresh_client.post("/tensor/knowledge-governance/trust/entry1/transition", json={
            "entry_id": "entry1",
            "to_state": "evidence",
            "actor": "producer1",
            "reason": "Evidence",
        })
        # Try self-review
        resp = fresh_client.post("/tensor/knowledge-governance/trust/entry1/transition", json={
            "entry_id": "entry1",
            "to_state": "reviewed",
            "actor": "producer1",
            "reason": "Self review",
        })
        assert resp.status_code == 400
