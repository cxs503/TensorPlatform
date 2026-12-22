"""Tests for infra failure classifier — machine-verifiable acceptance criteria.

Acceptance criteria (all must pass):
- (a) 100% classification accuracy on the 24-scenario matrix
- (b) Zero false positives on physical failures (no physical → infra)
- (c) Zero false negatives on infra failures (no infra → physical)
- (d) Zero domain semantics (no ship/physics terms in patterns)
"""
from __future__ import annotations

import pytest

from services.infra_failure_classifier import (
    INFRA_PATTERNS,
    InfraClassification,
    classify_batch,
    classify_infra_failure,
    compute_infra_metrics,
    is_infra_failure,
)

# --------------------------------------------------------------------------- #
# 24-scenario matrix: (id, description, record, expected_category)
# --------------------------------------------------------------------------- #
SCENARIOS: tuple[tuple[str, str, dict | None, str], ...] = (
    # Infra failures (12 scenarios)
    ("I01", "OOM killed", {"error_message": "OOM killed", "status": "failed"}, "infra"),
    ("I02", "out of memory", {"error_message": "out of memory error"}, "infra"),
    ("I03", "std::bad_alloc", {"error_message": "std::bad_alloc"}, "infra"),
    ("I04", "SIGKILL signal 9", {"error_message": "received SIGKILL signal 9"}, "infra"),
    ("I05", "disk full", {"error_message": "no space left on device"}, "infra"),
    ("I06", "ENOSPC", {"error_message": "ENOSPC: No space left on device"}, "infra"),
    ("I07", "quota exceeded", {"error_message": "quota exceeded"}, "infra"),
    ("I08", "timeout", {"error_message": "timeout waiting for response"}, "infra"),
    ("I09", "wall clock exhausted", {"fail_stage": "wall_exhausted+forced_finish"}, "infra"),
    ("I10", "budget exhausted", {"fail_stage": "budget_exhausted+forced_finish"}, "infra"),
    ("I11", "no progress", {"fail_stage": "no_progress+forced_finish"}, "infra"),
    ("I12", "connection refused", {"error_message": "connection refused"}, "infra"),
    ("I13", "storage revoked", {"status": "revoked", "error_message": "storage revoked"}, "infra"),
    ("I14", "too many open files", {"error_message": "too many open files"}, "infra"),
    ("I15", "memory allocation failed", {"error_message": "memory allocation failed"}, "infra"),
    ("I16", "network unreachable", {"error_message": "network unreachable"}, "infra"),

    # Physical failures (8 scenarios)
    ("P01", "convergence failed", {"error_message": "convergence failed after 100 iterations"}, "physical"),
    ("P02", "conservation violation", {"error_message": "conservation law violated"}, "physical"),
    ("P03", "assertion error", {"error_message": "AssertionError: expected x == y"}, "physical"),
    ("P04", "NaN in result", {"error_message": "NaN detected in output"}, "physical"),
    ("P05", "invalid geometry", {"error_message": "invalid geometry: self-intersecting"}, "physical"),
    ("P06", "solver divergence", {"error_message": "solver diverged"}, "physical"),
    ("P07", "boundary condition error", {"error_message": "invalid boundary condition"}, "physical"),
    ("P08", "material property error", {"error_message": "invalid material property"}, "physical"),

    # Edge cases (4 scenarios)
    ("E01", "None record", None, "physical"),
    ("E02", "empty dict", {}, "physical"),
    ("E03", "unknown error", {"error_message": "something went wrong"}, "physical"),
    ("E04", "empty error", {"error_message": "", "status": "failed"}, "physical"),
)

CLASSIFIABLE = tuple(s for s in SCENARIOS if s[3] in ("infra", "physical"))


def classify(record: dict | None) -> str:
    """Classify a record and return the category."""
    return classify_infra_failure(record).category


# --------------------------------------------------------------------------- #
# (a) 100% classification accuracy on the 24-scenario matrix
# --------------------------------------------------------------------------- #
def test_scenario_matrix_accuracy_is_1_00():
    """All 24 scenarios must be classified correctly."""
    wrong = [(sid, desc, classify(r), expected) for sid, desc, r, expected in SCENARIOS
             if classify(r) != expected]
    accuracy = (len(SCENARIOS) - len(wrong)) / len(SCENARIOS)
    assert accuracy == 1.0, f"misclassified: {wrong}"


def test_confusion_matrix_is_identity():
    """Confusion matrix must be identity (no off-diagonal errors)."""
    matrix = {truth: {pred: 0 for pred in ("infra", "physical", "unknown")}
              for truth in ("infra", "physical", "unknown")}
    for _sid, _desc, record, expected in CLASSIFIABLE:
        matrix[expected][classify(record)] += 1
    off_diagonal = sum(
        v for truth in ("infra", "physical", "unknown")
        for pred, v in matrix[truth].items() if pred != truth
    )
    assert off_diagonal == 0, matrix
    assert sum(sum(row.values()) for row in matrix.values()) == len(CLASSIFIABLE)


# --------------------------------------------------------------------------- #
# (b) Zero false positives on physical failures
# --------------------------------------------------------------------------- #
def test_no_physical_false_positives():
    """No physical failure should be classified as infra."""
    physical_scenarios = [s for s in SCENARIOS if s[3] == "physical"]
    for sid, desc, record, _expected in physical_scenarios:
        cat = classify(record)
        assert cat != "infra", f"{sid} ({desc}): physical classified as infra"


# --------------------------------------------------------------------------- #
# (c) Zero false negatives on infra failures
# --------------------------------------------------------------------------- #
def test_no_infra_false_negatives():
    """No infra failure should be classified as physical."""
    infra_scenarios = [s for s in SCENARIOS if s[3] == "infra"]
    for sid, desc, record, _expected in infra_scenarios:
        cat = classify(record)
        assert cat == "infra", f"{sid} ({desc}): infra classified as {cat}"


# --------------------------------------------------------------------------- #
# (d) Zero domain semantics
# --------------------------------------------------------------------------- #
def test_zero_domain_semantics():
    """No ship/physics terms should appear in infra patterns."""
    domain_terms = [
        "ship", "hull", "resistance", "propulsion", "seakeeping",
        "maneuvering", "stability", "ice", "wave", "current",
        "drag", "lift", "thrust", "torque", "rpm",
    ]
    for category, tokens in INFRA_PATTERNS.items():
        for token in tokens:
            for term in domain_terms:
                assert term not in token.lower(), (
                    f"Domain term '{term}' found in pattern '{token}' "
                    f"(category={category})"
                )


# --------------------------------------------------------------------------- #
# Confidence scores
# --------------------------------------------------------------------------- #
def test_infra_confidence_is_1_0_for_single_match():
    """Single-category infra match → confidence 1.0."""
    record = {"error_message": "OOM killed"}
    result = classify_infra_failure(record)
    assert result.category == "infra"
    assert result.confidence == 1.0


def test_infra_confidence_is_0_8_for_multi_match():
    """Multi-category infra match → confidence 0.8."""
    # A record that matches both timeout and network patterns
    record = {"error_message": "timeout waiting for connection"}
    result = classify_infra_failure(record)
    assert result.category == "infra"
    assert result.confidence == 0.8


def test_physical_confidence_is_1_0():
    """Physical failure → confidence 1.0."""
    record = {"error_message": "convergence failed"}
    result = classify_infra_failure(record)
    assert result.category == "physical"
    assert result.confidence == 1.0


def test_none_record_confidence_is_0_0():
    """None record → confidence 0.0."""
    result = classify_infra_failure(None)
    assert result.category == "physical"
    assert result.confidence == 0.0


# --------------------------------------------------------------------------- #
# is_infra_failure convenience
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("record,expected", [
    ({"error_message": "OOM killed"}, True),
    ({"error_message": "convergence failed"}, False),
    (None, False),
    ({}, False),
])
def test_is_infra_failure(record, expected):
    assert is_infra_failure(record) == expected


# --------------------------------------------------------------------------- #
# Batch classification
# --------------------------------------------------------------------------- #
def test_batch_classification_preserves_order():
    """Batch classification preserves input order."""
    records = [
        {"error_message": "OOM killed"},
        {"error_message": "convergence failed"},
        None,
    ]
    results = classify_batch(records)
    assert len(results) == 3
    assert results[0].category == "infra"
    assert results[1].category == "physical"
    assert results[2].category == "physical"


def test_compute_infra_metrics():
    """Metrics computation on mixed batch."""
    classifications = [
        InfraClassification(category="infra", confidence=1.0, reasons=["oom"]),
        InfraClassification(category="infra", confidence=1.0, reasons=["timeout"]),
        InfraClassification(category="physical", confidence=1.0, reasons=["convergence"]),
        InfraClassification(category="physical", confidence=1.0, reasons=["assertion"]),
        InfraClassification(category="unknown", confidence=0.0, reasons=["empty"]),
    ]
    metrics = compute_infra_metrics(classifications)
    assert metrics["total"] == 5
    assert metrics["infra_count"] == 2
    assert metrics["physical_count"] == 2
    assert metrics["unknown_count"] == 1
    assert metrics["infra_rate"] == pytest.approx(0.4)
    assert metrics["physical_rate"] == pytest.approx(0.4)
    assert metrics["unknown_rate"] == pytest.approx(0.2)


def test_compute_infra_metrics_empty():
    """Metrics on empty list."""
    metrics = compute_infra_metrics([])
    assert metrics["total"] == 0
    assert metrics["infra_rate"] == 0.0


# --------------------------------------------------------------------------- #
# Evidence dict
# --------------------------------------------------------------------------- #
def test_evidence_dict_contains_fields():
    """Evidence dict should contain relevant fields."""
    record = {
        "error_message": "OOM killed",
        "fail_stage": "budget_exhausted+forced_finish",
        "status": "failed",
        "exit_code": 137,
    }
    result = classify_infra_failure(record)
    assert "error_message" in result.evidence
    assert "fail_stage" in result.evidence
    assert "status" in result.evidence
    assert "exit_code" in result.evidence


# --------------------------------------------------------------------------- #
# to_dict serialization
# --------------------------------------------------------------------------- #
def test_to_dict_serialization():
    """to_dict should produce a valid dict."""
    result = classify_infra_failure({"error_message": "OOM killed"})
    d = result.to_dict()
    assert d["category"] == "infra"
    assert d["confidence"] == 1.0
    assert isinstance(d["reasons"], list)
    assert isinstance(d["evidence"], dict)
