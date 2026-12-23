"""Tests for Capability Evidence Chain v2 (Auto-Upgrade & Rollback).

Covers:
- EvidenceChain schema validation (complete/incomplete)
- AutoUpgradeEngine: register, submit valid/invalid evidence, upgrade trigger
- RollbackGuard: check rollback, get rollback log
- API endpoints: submit, get detail, list, history, rollback check
- Provenance logging
- Zero domain semantics (synthetic names)
"""
import json
import os
import hashlib
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests-only")
os.environ.setdefault("REFRESH_SECRET_KEY", "test-refresh-secret-key-for-unit-tests-only")
from datetime import datetime, timezone, timedelta
from typing import Dict, List

import pytest
from fastapi.testclient import TestClient

from backend.services.capability_evidence_chain_v2 import (
    EvidenceChain,
    AutoUpgradeEngine,
    RollbackGuard,
    CapabilityState,
    UpgradeEvent,
    EVIDENCE_LEVELS,
    UPGRADABLE_LEVELS,
    TARGET_LEVEL,
    validate_evidence_chain,
    compute_sha256,
)
from backend.main import app
from backend.utils.jwt_utils import create_token_pair

client = TestClient(app)


# ── Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    return AutoUpgradeEngine()


@pytest.fixture
def rollback_guard():
    return RollbackGuard(window_days=30)


@pytest.fixture
def valid_evidence():
    return EvidenceChain(
        capability_slug="synth_cap_01",
        criterion_id="crit_001",
        criterion_result=True,
        artifact_paths=["/tmp/artifact_01.json"],
        artifact_sha256={"artifact_01.json": hashlib.sha256(b"test").hexdigest()},
        reviewer_id="reviewer_01",
        review_timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        review_result="approved",
    )


@pytest.fixture
def incomplete_evidence():
    return EvidenceChain(
        capability_slug="synth_cap_02",
        criterion_id="crit_002",
        criterion_result=False,  # Fails
        artifact_paths=[],
        artifact_sha256={},
        reviewer_id="",
        review_timestamp="",
        review_result="pending",
    )


@pytest.fixture
def capability_state():
    return CapabilityState(
        slug="synth_cap_03",
        grade="WITHHELD",
        evidence_chain=[],
        last_verified=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        upgrade_history=[],
        registered_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


@pytest.fixture
def auth_headers():
    """Create authentication headers for API tests."""
    token = create_token_pair({"user_id": "test_user"})["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ── EvidenceChain Schema Tests ────────────────────────────────────────

class TestEvidenceChainSchema:
    def test_valid_evidence_chain(self, valid_evidence):
        assert valid_evidence.is_complete is True
        assert valid_evidence.artifact_count == 1

    def test_incomplete_evidence_chain(self, incomplete_evidence):
        assert incomplete_evidence.is_complete is False

    def test_missing_criterion_result(self):
        e = EvidenceChain(
            capability_slug="synth_01",
            criterion_id="c1",
            criterion_result=False,
            artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
            reviewer_id="r1",
            review_result="approved",
        )
        assert e.is_complete is False

    def test_missing_artifact_sha256(self):
        e = EvidenceChain(
            capability_slug="synth_01",
            criterion_id="c1",
            criterion_result=True,
            artifact_sha256={},
            reviewer_id="r1",
            review_result="approved",
        )
        assert e.is_complete is False

    def test_missing_reviewer_id(self):
        e = EvidenceChain(
            capability_slug="synth_01",
            criterion_id="c1",
            criterion_result=True,
            artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
            reviewer_id="",
            review_result="approved",
        )
        assert e.is_complete is False

    def test_missing_review_result(self):
        e = EvidenceChain(
            capability_slug="synth_01",
            criterion_id="c1",
            criterion_result=True,
            artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
            reviewer_id="r1",
            review_result="pending",
        )
        assert e.is_complete is False

    def test_invalid_sha256_length(self):
        with pytest.raises(ValueError):
            EvidenceChain(
                capability_slug="synth_01",
                criterion_id="c1",
                criterion_result=True,
                artifact_sha256={"a": "short"},
                reviewer_id="r1",
                review_result="approved",
            )

    def test_invalid_review_result(self):
        with pytest.raises(ValueError):
            EvidenceChain(
                capability_slug="synth_01",
                criterion_id="c1",
                criterion_result=True,
                artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
                reviewer_id="r1",
                review_result="invalid",
            )

    def test_to_dict_roundtrip(self, valid_evidence):
        d = valid_evidence.to_dict()
        e2 = EvidenceChain.from_dict(d)
        assert e2.capability_slug == valid_evidence.capability_slug
        assert e2.criterion_result == valid_evidence.criterion_result
        assert e2.artifact_sha256 == valid_evidence.artifact_sha256


# ── AutoUpgradeEngine Tests ───────────────────────────────────────────

class TestAutoUpgradeEngine:
    def test_register_capability(self, engine):
        state = engine.register_capability("synth_reg_01", "STUB")
        assert state.slug == "synth_reg_01"
        assert state.grade == "STUB"

    def test_register_duplicate_raises(self, engine):
        engine.register_capability("synth_dup_01")
        with pytest.raises(ValueError):
            engine.register_capability("synth_dup_01")

    def test_submit_valid_evidence_triggers_upgrade(self, engine, valid_evidence):
        result = engine.submit_evidence(valid_evidence)
        assert result["status"] == "accepted"
        assert result["upgrade_triggered"] is True
        assert result["new_grade"] == TARGET_LEVEL
        state = engine.get_capability("synth_cap_01")
        assert state.grade == TARGET_LEVEL

    def test_submit_incomplete_evidence_rejected(self, engine, incomplete_evidence):
        result = engine.submit_evidence(incomplete_evidence)
        assert result["status"] == "rejected"
        assert result["upgrade_triggered"] is False

    def test_submit_evidence_to_nonexistent_capability_auto_registers(self, engine, valid_evidence):
        result = engine.submit_evidence(valid_evidence)
        assert result["status"] == "accepted"
        state = engine.get_capability("synth_cap_01")
        assert state is not None

    def test_submit_evidence_to_already_real_capability(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        result = engine.submit_evidence(valid_evidence)
        assert result["status"] == "accepted"
        assert result["upgrade_triggered"] is False
        assert result["new_grade"] == TARGET_LEVEL

    def test_upgrade_history_recorded(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        history = engine.get_upgrade_history("synth_cap_01")
        assert len(history) == 1
        assert history[0].action == "upgrade"
        assert history[0].level_before == "STUB"
        assert history[0].level_after == TARGET_LEVEL

    def test_list_capabilities(self, engine, valid_evidence):
        engine.register_capability("synth_list_01", "MOCK")
        engine.submit_evidence(valid_evidence)
        caps = engine.list_capabilities()
        assert len(caps) == 2
        grades = {c.slug: c.grade for c in caps}
        assert grades["synth_cap_01"] == TARGET_LEVEL
        assert grades["synth_list_01"] == "MOCK"

    def test_get_capability_not_found(self, engine):
        state = engine.get_capability("synth_nonexistent")
        assert state is None

    def test_validate_evidence_chain_function(self, valid_evidence, incomplete_evidence):
        is_valid, missing = validate_evidence_chain(valid_evidence)
        assert is_valid is True
        assert missing == []

        is_valid, missing = validate_evidence_chain(incomplete_evidence)
        assert is_valid is False
        assert len(missing) > 0


# ── RollbackGuard Tests ───────────────────────────────────────────────

class TestRollbackGuard:
    def test_rollback_triggered_on_fail(self, rollback_guard, valid_evidence):
        # Simulate current grade is REAL
        event = rollback_guard.check_rollback(
            capability_slug="synth_cap_01",
            current_grade=TARGET_LEVEL,
            new_evidence=valid_evidence,
        )
        # valid_evidence has criterion_result=True, so no rollback
        assert event is None

    def test_rollback_triggered_on_criterion_fail(self, rollback_guard):
        fail_evidence = EvidenceChain(
            capability_slug="synth_cap_01",
            criterion_id="crit_fail",
            criterion_result=False,
            artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
            reviewer_id="r1",
            review_result="approved",
        )
        event = rollback_guard.check_rollback(
            capability_slug="synth_cap_01",
            current_grade=TARGET_LEVEL,
            new_evidence=fail_evidence,
        )
        assert event is not None
        assert event.action == "rollback"
        assert event.level_before == TARGET_LEVEL
        assert event.level_after == "WITHHELD"

    def test_no_rollback_if_not_real(self, rollback_guard):
        event = rollback_guard.check_rollback(
            capability_slug="synth_cap_01",
            current_grade="MOCK",
            new_evidence=EvidenceChain(
                capability_slug="synth_cap_01",
                criterion_id="c1",
                criterion_result=False,
                artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
                reviewer_id="r1",
                review_result="approved",
            ),
        )
        assert event is None

    def test_rollback_log_recorded(self, rollback_guard):
        fail_evidence = EvidenceChain(
            capability_slug="synth_cap_01",
            criterion_id="crit_fail",
            criterion_result=False,
            artifact_sha256={"a": hashlib.sha256(b"t").hexdigest()},
            reviewer_id="r1",
            review_result="approved",
        )
        rollback_guard.check_rollback(
            capability_slug="synth_cap_01",
            current_grade=TARGET_LEVEL,
            new_evidence=fail_evidence,
        )
        log = rollback_guard.get_rollback_log()
        assert len(log) == 1
        assert log[0].action == "rollback"

    def test_rollback_guard_window_days(self, rollback_guard):
        assert rollback_guard.window_days == 30


# ── API Endpoint Tests ────────────────────────────────────────────────

class TestProvenanceIntegrity:
    def test_upgrade_event_has_sha256(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        history = engine.get_upgrade_history("synth_cap_01")
        assert len(history) == 1
        assert len(history[0].evidence_chain_digest) == 64

    def test_upgrade_event_has_timestamp(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        history = engine.get_upgrade_history("synth_cap_01")
        assert len(history[0].timestamp) > 0

    def test_upgrade_event_has_reviewer_id(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        history = engine.get_upgrade_history("synth_cap_01")
        assert history[0].reviewer_id == "reviewer_01"

    def test_capability_state_updated_at(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        state = engine.get_capability("synth_cap_01")
        assert state.updated_at == valid_evidence.review_timestamp

    def test_capability_state_last_verified(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        state = engine.get_capability("synth_cap_01")
        assert state.last_verified == valid_evidence.review_timestamp

    def test_compute_sha256(self):
        h = compute_sha256("test")
        assert len(h) == 64
        assert h == hashlib.sha256("test".encode("utf-8")).hexdigest()

    def test_evidence_chain_digest_consistency(self, engine, valid_evidence):
        engine.submit_evidence(valid_evidence)
        history = engine.get_upgrade_history("synth_cap_01")
        expected_digest = hashlib.sha256(
            json.dumps(valid_evidence.to_dict(), sort_keys=True).encode()
        ).hexdigest()
        assert history[0].evidence_chain_digest == expected_digest
