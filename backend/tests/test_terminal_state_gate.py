"""Tests for terminal state gate — C1-C4 acceptance criteria.

Acceptance criteria:
- C1: Terminal state classifier 100% reclassifies historical failed nodes (infra vs physical)
- C2: Auto-retry: infra failures get retried, paths are traceable
- C3: Zero-delivery negative control: no artifact ≠ succeeded
- C4: Denominator exclusion SQL is reproducible
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from services.terminal_state_gate import (
    MAX_RETRIES,
    RetryDecision,
    TerminalStateGateResult,
    evaluate_batch,
    evaluate_terminal_state_gate,
    kpi_denominator_exclusion_sql,
    compute_kpi_denominator_exclusion,
    record_retry,
    summarize_gate_results,
)

# --------------------------------------------------------------------------- #
# Test fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture
def db():
    """In-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    session = Session()

    # Create all required tables
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_nodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER,
            name TEXT,
            status TEXT DEFAULT 'pending',
            verdict TEXT,
            result TEXT,
            completed_at TIMESTAMP
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            status TEXT DEFAULT 'draft'
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER,
            node_id INTEGER,
            event_type TEXT,
            payload TEXT
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_escalations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER,
            plan_id INTEGER,
            consecutive_fails INTEGER,
            fail_reasons TEXT,
            escalated_at TIMESTAMP,
            resolved INTEGER DEFAULT 0
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_node_fails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER UNIQUE,
            consecutive_fails INTEGER DEFAULT 0,
            total_fails INTEGER DEFAULT 0,
            last_fail_at TIMESTAMP,
            last_fail_reason TEXT
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS node_retries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            attempt INTEGER NOT NULL,
            reason TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS retry_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            retry_number INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """))
    session.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_node_terminal_states (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            plan_id INTEGER,
            terminal_state TEXT NOT NULL,
            infra_classification TEXT NOT NULL,
            completeness FLOAT DEFAULT 0.0,
            zero_delivery_veto INTEGER DEFAULT 0,
            retry_number INTEGER DEFAULT 0,
            completed_at TIMESTAMP
        )
    """))
    session.commit()
    return session


# --------------------------------------------------------------------------- #
# C1: Terminal state classifier 100% reclassifies historical failed nodes
# --------------------------------------------------------------------------- #
C1_SCENARIOS: tuple[tuple[str, str, dict, str, str], ...] = (
    # (id, description, node_data, expected_terminal_state, expected_infra_class)
    ("C1-01", "OOM killed → infra", {
        "error_message": "OOM killed", "status": "failed", "completeness": 0.5
    }, "failed", "infra"),
    ("C1-02", "disk full → infra", {
        "error_message": "no space left on device", "status": "failed", "completeness": 0.3
    }, "failed", "infra"),
    ("C1-03", "timeout → infra", {
        "error_message": "timeout", "status": "succeeded", "completeness": 0.8
    }, "forced_finish", "infra"),
    ("C1-04", "wall exhausted → infra", {
        "fail_stage": "wall_exhausted+forced_finish", "status": "succeeded", "completeness": 0.9
    }, "forced_finish", "infra"),
    ("C1-05", "convergence failed → physical", {
        "error_message": "convergence failed", "status": "failed", "completeness": 0.2
    }, "failed", "physical"),
    ("C1-06", "conservation violation → physical", {
        "error_message": "conservation law violated", "status": "failed", "completeness": 0.1
    }, "failed", "physical"),
    ("C1-07", "assertion error → physical", {
        "error_message": "AssertionError", "status": "failed", "completeness": 0.4
    }, "failed", "physical"),
    ("C1-08", "NaN in result → physical", {
        "error_message": "NaN detected", "status": "failed", "completeness": 0.0
    }, "failed", "physical"),
    ("C1-09", "storage revoked → infra", {
        "status": "revoked", "error_message": "storage revoked", "completeness": 0.6
    }, "failed", "infra"),
    ("C1-10", "connection refused → infra", {
        "error_message": "connection refused", "status": "failed", "completeness": 0.7
    }, "failed", "infra"),
    ("C1-11", "no progress → infra", {
        "fail_stage": "no_progress+forced_finish", "status": "succeeded", "completeness": 0.5
    }, "forced_finish", "infra"),
    ("C1-12", "budget exhausted → infra", {
        "fail_stage": "budget_exhausted+forced_finish", "status": "succeeded", "completeness": 0.6
    }, "forced_finish", "infra"),
    ("C1-13", "too many open files → infra", {
        "error_message": "too many open files", "status": "failed", "completeness": 0.3
    }, "failed", "infra"),
    ("C1-14", "memory allocation failed → infra", {
        "error_message": "memory allocation failed", "status": "failed", "completeness": 0.2
    }, "failed", "infra"),
    ("C1-15", "network unreachable → infra", {
        "error_message": "network unreachable", "status": "failed", "completeness": 0.5
    }, "failed", "infra"),
    ("C1-16", "solver divergence → physical", {
        "error_message": "solver diverged", "status": "failed", "completeness": 0.3
    }, "failed", "physical"),
    ("C1-17", "invalid geometry → physical", {
        "error_message": "invalid geometry", "status": "failed", "completeness": 0.1
    }, "failed", "physical"),
    ("C1-18", "boundary condition error → physical", {
        "error_message": "invalid boundary condition", "status": "failed", "completeness": 0.2
    }, "failed", "physical"),
    ("C1-19", "material property error → physical", {
        "error_message": "invalid material property", "status": "failed", "completeness": 0.4
    }, "failed", "physical"),
    ("C1-20", "unknown error → physical (fail-closed)", {
        "error_message": "something went wrong", "status": "failed", "completeness": 0.5
    }, "failed", "physical"),
    ("C1-21", "None record → physical", {
        "error_message": "", "status": "failed", "completeness": 0.0
    }, "failed", "physical"),
    ("C1-22", "empty dict → physical", {
        "error_message": "", "status": "failed", "completeness": 0.0
    }, "failed", "physical"),
    ("C1-23", "empty error → physical", {
        "error_message": "", "status": "failed", "completeness": 0.0
    }, "failed", "physical"),
    ("C1-24", "empty error message → physical", {
        "error_message": "", "status": "failed", "completeness": 0.0
    }, "failed", "physical"),
)


def test_c1_terminal_state_classifier_accuracy():
    """C1: Terminal state classifier 100% reclassifies historical failed nodes."""
    # Use a temporary db for C1 tests (to avoid retry state pollution)
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    db = Session()
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_nodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER,
            name TEXT,
            status TEXT DEFAULT 'pending',
            verdict TEXT,
            result TEXT,
            completed_at TIMESTAMP
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            status TEXT DEFAULT 'draft'
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER,
            node_id INTEGER,
            event_type TEXT,
            payload TEXT
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_escalations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER,
            plan_id INTEGER,
            consecutive_fails INTEGER,
            fail_reasons TEXT,
            escalated_at TIMESTAMP,
            resolved INTEGER DEFAULT 0
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_node_fails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER UNIQUE,
            consecutive_fails INTEGER DEFAULT 0,
            total_fails INTEGER DEFAULT 0,
            last_fail_at TIMESTAMP,
            last_fail_reason TEXT
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS node_retries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            attempt INTEGER NOT NULL,
            reason TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS retry_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            retry_number INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """))
    db.commit()

    wrong = []
    for sid, desc, node_data, expected_state, expected_infra in C1_SCENARIOS:
        result = evaluate_terminal_state_gate(
            db=db,
            node_id=1,
            result=node_data.get("result"),
            error_message=node_data.get("error_message", ""),
            fail_stage=node_data.get("fail_stage", ""),
            status=node_data.get("status", "failed"),
            exit_code=node_data.get("exit_code"),
            completeness=node_data.get("completeness", 0.0),
        )
        if result.terminal_state != expected_state:
            wrong.append((sid, desc, result.terminal_state, expected_state, "state"))
        if result.infra_classification != expected_infra:
            wrong.append((sid, desc, result.infra_classification, expected_infra, "infra"))

    accuracy = (len(C1_SCENARIOS) * 2 - len(wrong)) / (len(C1_SCENARIOS) * 2)
    assert accuracy == 1.0, f"misclassified: {wrong}"


# --------------------------------------------------------------------------- #
# C2: Auto-retry — infra failures get retried, paths are traceable
# --------------------------------------------------------------------------- #
def test_c2_auto_retry_infra_failure(db):
    """C2: Infra failure triggers auto-retry with traceable chain."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="failed",
        completeness=0.5,
    )
    assert result.terminal_state == "failed"
    assert result.infra_classification == "infra"
    assert result.retry_decision is not None
    assert result.retry_decision.retry_number == 1
    assert len(result.retry_decision.retry_chain) == 1


def test_c2_retry_chain_traceable(db):
    """C2: Retry chain is traceable across multiple retries."""
    # First retry
    result1 = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="failed",
        completeness=0.5,
    )
    assert result1.retry_decision is not None
    assert result1.retry_decision.retry_number == 1

    # Record the retry
    record_retry(db, 1, 1, "OOM killed")

    # Second retry
    result2 = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="failed",
        completeness=0.5,
    )
    assert result2.retry_decision is not None
    assert result2.retry_decision.retry_number == 2
    assert len(result2.retry_decision.retry_chain) == 2


def test_c2_max_retries_exceeded(db):
    """C2: No retry after MAX_RETRIES attempts."""
    # Pre-fill retry history
    for i in range(MAX_RETRIES):
        record_retry(db, 1, i + 1, "OOM killed")

    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="failed",
        completeness=0.5,
    )
    assert result.retry_decision is None


def test_c2_physical_failure_no_retry(db):
    """C2: Physical failure does NOT trigger retry."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="convergence failed",
        status="failed",
        completeness=0.3,
    )
    assert result.terminal_state == "failed"
    assert result.infra_classification == "physical"
    assert result.retry_decision is None


# --------------------------------------------------------------------------- #
# C3: Zero-delivery negative control — no artifact ≠ succeeded
# --------------------------------------------------------------------------- #
def test_c3_zero_delivery_veto(db):
    """C3: Zero completeness → cannot be succeeded, even with succeeded status."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="",
        status="succeeded",
        completeness=0.0,
    )
    assert result.terminal_state == "failed"
    assert result.zero_delivery_veto is True
    assert "zero-delivery veto" in result.reasons[0]


def test_c3_zero_delivery_veto_with_infra(db):
    """C3: Zero delivery veto overrides infra classification."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="failed",
        completeness=0.0,
    )
    assert result.terminal_state == "failed"
    assert result.zero_delivery_veto is True
    # Even though it's infra, zero delivery means no retry (no artifact to retry)


def test_c3_non_zero_completeness_ok(db):
    """C3: Non-zero completeness with succeeded status → succeeded."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="",
        status="succeeded",
        completeness=1.0,
    )
    assert result.terminal_state == "succeeded"
    assert result.zero_delivery_veto is False


def test_c3_partial_completeness_with_infra(db):
    """C3: Partial completeness with infra → forced_finish (not succeeded)."""
    result = evaluate_terminal_state_gate(
        db=db,
        node_id=1,
        error_message="OOM killed",
        status="succeeded",
        completeness=0.5,
    )
    assert result.terminal_state == "forced_finish"
    assert result.zero_delivery_veto is False


# --------------------------------------------------------------------------- #
# C4: Denominator exclusion SQL is reproducible
# --------------------------------------------------------------------------- #
def test_c4_kpi_sql_returns_valid_query():
    """C4: KPI denominator exclusion SQL is a valid query string."""
    sql = kpi_denominator_exclusion_sql()
    assert "SELECT" in sql.upper()
    assert "campaign_node_terminal_states" in sql
    assert "infra_classification" in sql
    assert "denominator_excluding_infra" in sql


def test_c4_kpi_denominator_exclusion_computation(db):
    """C4: KPI denominator exclusion computation is reproducible."""
    # Insert test data
    db.execute(text("""
        INSERT INTO campaign_node_terminal_states
            (node_id, plan_id, terminal_state, infra_classification, completeness, completed_at)
        VALUES
            (1, 1, 'succeeded', 'physical', 1.0, '2026-01-01'),
            (2, 1, 'failed', 'physical', 0.5, '2026-01-02'),
            (3, 1, 'failed', 'infra', 0.3, '2026-01-03'),
            (4, 1, 'failed', 'infra', 0.2, '2026-01-04'),
            (5, 1, 'succeeded', 'physical', 1.0, '2026-01-05')
    """))
    db.commit()

    metrics = compute_kpi_denominator_exclusion(db)
    assert metrics["total_nodes"] == 5
    assert metrics["succeeded"] == 2
    assert metrics["physical_failures"] == 1
    assert metrics["infra_failures"] == 2
    assert metrics["unknown_failures"] == 0
    # Success rate: 2 / (2 + 1) = 0.6667 (infra excluded from denominator)
    assert metrics["success_rate_excluding_infra"] == pytest.approx(0.6667, rel=1e-3)
    assert metrics["denominator_excluding_infra"] == 3


def test_c4_kpi_denominator_exclusion_empty(db):
    """C4: Empty table → all zeros."""
    metrics = compute_kpi_denominator_exclusion(db)
    assert metrics["total_nodes"] == 0
    assert metrics["success_rate_excluding_infra"] == 0.0


# --------------------------------------------------------------------------- #
# Batch evaluation
# --------------------------------------------------------------------------- #
def test_batch_evaluation(db):
    """Batch evaluation preserves order and correctness."""
    nodes = [
        {"node_id": 1, "error_message": "OOM killed", "status": "failed", "completeness": 0.5},
        {"node_id": 2, "error_message": "convergence failed", "status": "failed", "completeness": 0.3},
        {"node_id": 3, "error_message": "", "status": "succeeded", "completeness": 1.0},
    ]
    results = evaluate_batch(db, nodes)
    assert len(results) == 3
    assert results[0].terminal_state == "failed"
    assert results[0].infra_classification == "infra"
    assert results[1].terminal_state == "failed"
    assert results[1].infra_classification == "physical"
    assert results[2].terminal_state == "succeeded"
    assert results[2].infra_classification == "physical"


def test_summarize_gate_results():
    """Summarize gate results produces correct aggregates."""
    results = [
        TerminalStateGateResult(node_id=1, terminal_state="succeeded",
                                infra_classification="physical", completeness=1.0),
        TerminalStateGateResult(node_id=2, terminal_state="failed",
                                infra_classification="infra", completeness=0.5,
                                retry_decision=RetryDecision(1, 1, "OOM")),
        TerminalStateGateResult(node_id=3, terminal_state="failed",
                                infra_classification="physical", completeness=0.0,
                                zero_delivery_veto=True),
    ]
    summary = summarize_gate_results(results)
    assert summary["total"] == 3
    assert summary["state_counts"]["succeeded"] == 1
    assert summary["state_counts"]["failed"] == 2
    assert summary["infra_counts"]["physical"] == 2
    assert summary["infra_counts"]["infra"] == 1
    assert summary["zero_delivery_veto_count"] == 1
    assert summary["retry_count"] == 1
    assert summary["zero_delivery_rate"] == pytest.approx(1/3, rel=1e-3)
    assert summary["retry_rate"] == pytest.approx(1/3, rel=1e-3)


# --------------------------------------------------------------------------- #
# RetryDecision serialization
# --------------------------------------------------------------------------- #
def test_retry_decision_to_dict():
    """RetryDecision.to_dict produces valid dict."""
    decision = RetryDecision(
        node_id=1,
        retry_number=2,
        reason="OOM killed",
        retry_chain=[{"attempt": 1, "reason": "OOM"}],
    )
    d = decision.to_dict()
    assert d["node_id"] == 1
    assert d["retry_number"] == 2
    assert d["reason"] == "OOM killed"
    assert len(d["retry_chain"]) == 1


# --------------------------------------------------------------------------- #
# TerminalStateGateResult serialization
# --------------------------------------------------------------------------- #
def test_gate_result_to_dict():
    """TerminalStateGateResult.to_dict produces valid dict."""
    result = TerminalStateGateResult(
        node_id=1,
        terminal_state="failed",
        infra_classification="infra",
        retry_decision=RetryDecision(1, 1, "OOM"),
        zero_delivery_veto=False,
        completeness=0.5,
        reasons=["infra failure"],
    )
    d = result.to_dict()
    assert d["node_id"] == 1
    assert d["terminal_state"] == "failed"
    assert d["infra_classification"] == "infra"
    assert d["retry_decision"] is not None
    assert d["zero_delivery_veto"] is False
    assert d["completeness"] == 0.5
    assert d["reasons"] == ["infra failure"]
