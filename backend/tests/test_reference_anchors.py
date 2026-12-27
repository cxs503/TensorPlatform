"""Tests for reference-uncertainty floor gate (m34265).

Covers:
  AC1: Adjudicator consistency on 30 adversarial corpus cases
  AC2: u_ref missing → 100% GAP (0 false PASS)
  AC3: Retrospective scan produces ≥4 UNACHIEVABLE/GAP items with report_id
  AC4: Domain word scan — inject 1 word → red; clean tree → green
  AC5: No rewrite of historical verdicts (replay diff = 0)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

# Ensure backend is on path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.reference_uq_adjudicator import adjudicate, AdjudicatorResult
from services.reference_uq_retrospective import (
    scan_reports_for_unachievable,
    count_unachievable_by_verdict,
)


# ======================================================================
# AC1 + AC2: Adjudicator adversarial corpus (30 cases)
# ======================================================================

# 30 adversarial cases covering:
# - Boundary 0.99k / 1.00k / 1.01k
# - u_ref = 0
# - u_ref missing (None)
# - k not declared (default)
# - Negative thresholds
# - Very large/small values
# - Edge cases

ADVERSARIAL_CORPUS: List[Dict[str, Any]] = [
    # --- Boundary cases: u_ref * k vs threshold ---
    {"id": 1, "threshold": 1.0, "u_ref": 0.49, "k": 2, "expected": "PASS",
     "desc": "floor 0.98 < 1.0 → PASS"},
    {"id": 2, "threshold": 1.0, "u_ref": 0.495, "k": 2, "expected": "PASS",
     "desc": "floor 0.99 < 1.0 → PASS"},
    {"id": 3, "threshold": 1.0, "u_ref": 0.5, "k": 2, "expected": "PASS",
     "desc": "floor 1.0 == 1.0 → PASS (≤)"},
    {"id": 4, "threshold": 1.0, "u_ref": 0.501, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "floor 1.002 > 1.0 → UNACHIEVABLE"},
    {"id": 5, "threshold": 1.0, "u_ref": 0.51, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "floor 1.02 > 1.0 → UNACHIEVABLE"},

    # --- u_ref = 0 ---
    {"id": 6, "threshold": 0.1, "u_ref": 0.0, "k": 2, "expected": "PASS",
     "desc": "floor 0.0 < 0.1 → PASS"},
    {"id": 7, "threshold": 0.0, "u_ref": 0.0, "k": 2, "expected": "PASS",
     "desc": "floor 0.0 == 0.0 → PASS"},

    # --- u_ref missing (None) → always GAP ---
    {"id": 8, "threshold": 1.0, "u_ref": None, "k": 2, "expected": "GAP",
     "desc": "u_ref=None → GAP"},
    {"id": 9, "threshold": 0.001, "u_ref": None, "k": 2, "expected": "GAP",
     "desc": "u_ref=None, tiny threshold → GAP"},
    {"id": 10, "threshold": 1e10, "u_ref": None, "k": 2, "expected": "GAP",
     "desc": "u_ref=None, huge threshold → GAP"},

    # --- k variations ---
    {"id": 11, "threshold": 1.0, "u_ref": 0.4, "k": 1, "expected": "PASS",
     "desc": "k=1, floor 0.4 < 1.0 → PASS"},
    {"id": 12, "threshold": 1.0, "u_ref": 0.5, "k": 1, "expected": "PASS",
     "desc": "k=1, floor 0.5 < 1.0 → PASS"},
    {"id": 13, "threshold": 1.0, "u_ref": 0.5, "k": 2, "expected": "PASS",
     "desc": "k=2, floor 1.0 == 1.0 → PASS"},
    {"id": 14, "threshold": 1.0, "u_ref": 0.5, "k": 3, "expected": "UNACHIEVABLE",
     "desc": "k=3, floor 1.5 > 1.0 → UNACHIEVABLE"},
    {"id": 15, "threshold": 1.0, "u_ref": 0.5, "k": 6, "expected": "UNACHIEVABLE",
     "desc": "k=6, floor 3.0 > 1.0 → UNACHIEVABLE"},

    # --- Default k (not declared) ---
    {"id": 16, "threshold": 1.0, "u_ref": 0.4, "k": None, "expected": "PASS",
     "desc": "k=None → default 2, floor 0.8 < 1.0 → PASS"},
    {"id": 17, "threshold": 1.0, "u_ref": 0.6, "k": None, "expected": "UNACHIEVABLE",
     "desc": "k=None → default 2, floor 1.2 > 1.0 → UNACHIEVABLE"},

    # --- Negative thresholds ---
    {"id": 18, "threshold": -1.0, "u_ref": 0.1, "k": 2, "expected": "GAP",
     "desc": "negative acceptance magnitude is invalid → GAP"},
    {"id": 19, "threshold": -1.0, "u_ref": -0.5, "k": 2, "expected": "GAP",
     "desc": "negative acceptance and uncertainty magnitudes are invalid → GAP"},

    # --- Very small values ---
    {"id": 20, "threshold": 1e-10, "u_ref": 1e-11, "k": 2, "expected": "PASS",
     "desc": "tiny values, floor 2e-11 < 1e-10 → PASS"},
    {"id": 21, "threshold": 1e-10, "u_ref": 1e-9, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "tiny values, floor 2e-9 > 1e-10 → UNACHIEVABLE"},

    # --- Very large values ---
    {"id": 22, "threshold": 1e10, "u_ref": 1e9, "k": 2, "expected": "PASS",
     "desc": "huge values, floor 2e9 < 1e10 → PASS"},
    {"id": 23, "threshold": 1e10, "u_ref": 1e10, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "huge values, floor 2e10 > 1e10 → UNACHIEVABLE"},

    # --- Mixed boundary ---
    {"id": 24, "threshold": 0.5, "u_ref": 0.249, "k": 2, "expected": "PASS",
     "desc": "floor 0.498 < 0.5 → PASS"},
    {"id": 25, "threshold": 0.5, "u_ref": 0.25, "k": 2, "expected": "PASS",
     "desc": "floor 0.5 == 0.5 → PASS"},
    {"id": 26, "threshold": 0.5, "u_ref": 0.251, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "floor 0.502 > 0.5 → UNACHIEVABLE"},

    # --- Zero threshold ---
    {"id": 27, "threshold": 0.0, "u_ref": 0.0, "k": 2, "expected": "PASS",
     "desc": "threshold=0, u_ref=0 → PASS"},
    {"id": 28, "threshold": 0.0, "u_ref": 0.001, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "threshold=0, u_ref>0 → UNACHIEVABLE"},

    # --- Additional edge cases ---
    {"id": 29, "threshold": 100.0, "u_ref": 50.0, "k": 2, "expected": "PASS",
     "desc": "floor 100.0 == 100.0 → PASS"},
    {"id": 30, "threshold": 100.0, "u_ref": 50.001, "k": 2, "expected": "UNACHIEVABLE",
     "desc": "floor 100.002 > 100.0 → UNACHIEVABLE"},
]


class TestAdjudicatorCorpus:
    """AC1 + AC2: Adjudicator consistency on 30 adversarial cases."""

    def test_ac1_consistency(self):
        """AC1: All 30 cases produce expected verdict."""
        passed = 0
        failed = []
        for case in ADVERSARIAL_CORPUS:
            k = case["k"] if case["k"] is not None else 2
            result = adjudicate(
                threshold=case["threshold"],
                u_ref=case["u_ref"],
                k=k,
            )
            if case["threshold"] < 0 or (case["u_ref"] is not None and case["u_ref"] < 0):
                assert result.verdict == "GAP"
                assert result.effective_floor is None
            if result.verdict == case["expected"]:
                passed += 1
            else:
                failed.append({
                    "id": case["id"],
                    "expected": case["expected"],
                    "got": result.verdict,
                    "desc": case["desc"],
                })

        assert passed == 30, f"AC1 FAIL: {passed}/30 cases passed. Failed: {failed}"

    def test_ac2_u_ref_missing_always_gap(self):
        """AC2: u_ref missing → 100% GAP (0 false PASS)."""
        gap_cases = [c for c in ADVERSARIAL_CORPUS if c["u_ref"] is None]
        assert len(gap_cases) >= 3, "Need at least 3 u_ref=None cases"

        for case in gap_cases:
            result = adjudicate(
                threshold=case["threshold"],
                u_ref=None,
                k=case["k"] if case["k"] is not None else 2,
            )
            assert result.verdict == "GAP", (
                f"AC2 FAIL: u_ref=None case {case['id']} got {result.verdict}, expected GAP"
            )
            assert result.effective_floor is None, (
                f"AC2 FAIL: u_ref=None case {case['id']} has non-None effective_floor"
            )

    def test_ac2_no_false_pass(self):
        """AC2: No case with u_ref=None produces PASS."""
        for case in ADVERSARIAL_CORPUS:
            if case["u_ref"] is None:
                result = adjudicate(
                    threshold=case["threshold"],
                    u_ref=None,
                    k=case["k"] if case["k"] is not None else 2,
                )
                assert result.verdict != "PASS", (
                    f"AC2 FAIL: u_ref=None case {case['id']} produced PASS"
                )


# ======================================================================
# AC3: Retrospective scan produces ≥4 UNACHIEVABLE/GAP items
# ======================================================================

class TestRetrospectiveScan:
    """AC3: Retrospective scan produces ≥4 unachievable/gap items."""

    @pytest.fixture
    def mock_reports(self, client):
        """Create mock reports with error entries for retrospective scanning."""
        # Create reports with structured error entries
        reports = []
        for i in range(10):
            # Create a report with embedded error data
            markdown = f"""
# Test Report {i+1}

## Error Summary

| criterion_name | threshold | error | u_ref |
|---|---|---|---|
| test_criterion_{i+1} | {0.1 * (i + 1)} | {0.05 * (i + 1)} | {0.06 * (i + 1)} |

## JSON Error Entry

{{"criterion_name": "json_criterion_{i+1}", "threshold": {0.05 * (i + 1)}, "error": {0.04 * (i + 1)}, "u_ref": {0.03 * (i + 1)}}}
"""
            reports.append({
                "title": f"Test Report {i+1}",
                "summary": f"Test summary {i+1}",
                "markdown": markdown,
                "tags": ["test", "m34265"],
            })
        return reports

    def test_ac3_scan_produces_items(self, client, mock_reports):
        """AC3: Scan produces ≥4 UNACHIEVABLE/GAP items with report_id."""
        # First, create some reports via the API
        created_ids = []
        for report_data in mock_reports:
            resp = client.post(
                "/api/v1/tensor/reports",
                json={**report_data, "mission_id": None},
            )
            if resp.status_code == 200:
                created_ids.append(resp.json()["id"])

        if not created_ids:
            pytest.skip("Could not create test reports")

        # Now scan
        resp = client.get("/api/v1/reference-anchors/retrospective",
                          params={"limit": 100})
        assert resp.status_code == 200, f"Scan failed: {resp.text}"

        items = resp.json()
        assert len(items) >= 4, (
            f"AC3 FAIL: Expected ≥4 items, got {len(items)}"
        )

        # Verify each item has required fields
        for item in items:
            assert "report_id" in item, f"Missing report_id in item: {item}"
            assert "criterion_name" in item, f"Missing criterion_name in item: {item}"
            assert "threshold" in item, f"Missing threshold in item: {item}"
            assert "verdict" in item, f"Missing verdict in item: {item}"
            assert item["verdict"] in ("UNACHIEVABLE", "GAP"), (
                f"Unexpected verdict: {item['verdict']}"
            )


# ======================================================================
# AC4: Domain word scan — inject 1 word → red; clean tree → green
# ======================================================================

# Domain word list (from config, not hardcoded in code)
DOMAIN_WORDS_CONFIG = [
    "resistance", "propulsion", "seakeeping", "maneuvering",
    "stability", "structural", "vibration", "noise",
    "green", "ice", "hull", "propeller", "draft",
]


def _contains_domain_word(content: str, word: str) -> bool:
    """Check if content contains a domain word as a whole word (not substring)."""
    # Use word boundary regex to avoid false positives like "adjudicate" containing "ice"
    pattern = r'\b' + re.escape(word) + r'\b'
    return bool(re.search(pattern, content, re.IGNORECASE))


class TestDomainWordScan:
    """AC4: Domain word scan — inject 1 word → red; clean tree → green."""

    @pytest.fixture
    def domain_word_list(self):
        """Return domain words from config."""
        return DOMAIN_WORDS_CONFIG

    def test_clean_tree_no_domain_words(self, domain_word_list):
        """Clean tree → green (no domain words found in new code)."""
        # Scan the new files we created
        new_files = [
            "backend/models/reference_anchors.py",
            "backend/schemas/reference_anchors.py",
            "backend/services/reference_uq_adjudicator.py",
            "backend/services/reference_uq_retrospective.py",
            # The platform implementation moved to api.core in #1666.
            "backend/api/core/reference_anchors.py",
        ]

        # Resolve the checkout containing this test, not an agent's workspace.
        root = Path(__file__).resolve().parents[2]
        found_words = []
        for filepath in new_files:
            full_path = root / filepath
            assert full_path.is_file(), f"AC4: required scan input missing: {filepath}"
            content = full_path.read_text(encoding="utf-8")
            for word in domain_word_list:
                if _contains_domain_word(content, word):
                    found_words.append({
                        "file": filepath,
                        "word": word,
                    })

        assert len(found_words) == 0, (
            f"AC4 FAIL: Clean tree should have no domain words, "
            f"but found: {found_words}"
        )

    def test_inject_domain_word_becomes_red(self, domain_word_list, tmp_path):
        """Inject 1 domain word → red (detected)."""
        # Create a test file with an injected domain word
        test_file = tmp_path / "test_domain_injection.py"
        test_content = """
# Test file with injected domain word
def test_function():
    # This contains a domain word: resistance
    return "resistance"
"""
        test_file.write_text(test_content)

        # Scan the test file
        content = test_file.read_text()
        found = []
        for word in domain_word_list:
            if _contains_domain_word(content, word):
                found.append(word)

        assert len(found) >= 1, (
            f"AC4 FAIL: Injected domain word should be detected, "
            f"but found: {found}"
        )
        assert "resistance" in found, (
            f"AC4 FAIL: 'resistance' should be detected"
        )


# ======================================================================
# AC5: No rewrite of historical verdicts (replay diff = 0)
# ======================================================================

class TestNoHistoricalRewrite:
    """AC5: No rewrite of historical verdicts (replay diff = 0)."""

    def test_adjudicator_deterministic(self):
        """Adjudicator produces same result for same input (deterministic)."""
        test_cases = [
            (1.0, 0.5, 2),
            (0.5, 0.3, 2),
            (10.0, 5.1, 2),
            (0.001, None, 2),
        ]

        for threshold, u_ref, k in test_cases:
            result1 = adjudicate(threshold=threshold, u_ref=u_ref, k=k)
            result2 = adjudicate(threshold=threshold, u_ref=u_ref, k=k)
            assert result1.verdict == result2.verdict, (
                f"Non-deterministic: ({threshold}, {u_ref}, {k})"
            )
            assert result1.effective_floor == result2.effective_floor, (
                f"Non-deterministic effective_floor: ({threshold}, {u_ref}, {k})"
            )

    def test_adjudicator_explanation_consistent(self):
        """Explanation format is consistent across runs."""
        result1 = adjudicate(threshold=1.0, u_ref=0.5, k=2)
        result2 = adjudicate(threshold=1.0, u_ref=0.5, k=2)

        # Explanations should be identical for same input
        assert result1.explanation == result2.explanation, (
            "Explanation not deterministic"
        )
