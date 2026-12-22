"""Negative control generator for gate v2.

Generates six classes of fake evidence (N≥10 each) that should all be
detected as WITHHELD/FAIL with correct reason codes.

Classes:
  1. missing_doc - evidence document path doesn't exist
  2. integrity_fail - artifact sha256 doesn't match content
  3. pointer_missing - JSON pointer doesn't resolve
  4. non_numeric - value at pointer is not numeric (for scalar)
  5. operator_mismatch - wrong operator/threshold combination
  6. threshold_mismatch - threshold value tampered

All tests use synthetic domain-neutral names (curve_a, curve_b, spectrum_b, etc.)
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# Synthetic data generators
# ---------------------------------------------------------------------------

def generate_curve_a(n_points: int = 50) -> List[Tuple[float, float]]:
    """Synthetic curve_a: smooth sine wave."""
    return [(i / n_points * 2 * 3.14159, 1.0 * (0.5 + 0.5 * (i / n_points)))
            for i in range(n_points)]


def generate_curve_b(n_points: int = 50) -> List[Tuple[float, float]]:
    """Synthetic curve_b: slightly perturbed curve_a."""
    base = generate_curve_a(n_points)
    return [(x, y + 0.02 * (i % 3 - 1)) for i, (x, y) in enumerate(base)]


def generate_spectrum_b(n_freqs: int = 100) -> Tuple[List[float], List[float]]:
    """Synthetic spectrum_b: Lorentzian peak."""
    freqs = list(range(1, n_freqs + 1))
    center = 50
    spec = [1.0 / (1.0 + ((f - center) / 5.0) ** 2) for f in freqs]
    return freqs, spec


def generate_field_data(rows: int = 10, cols: int = 10) -> List[List[float]]:
    """Synthetic 2D field: linear gradient."""
    return [[(i + j) / (rows + cols) for j in range(cols)] for i in range(rows)]


def compute_sha256(payload: Any) -> str:
    """Canonical JSON sha256."""
    canon = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Negative control generators (6 classes, N≥10 each)
# ---------------------------------------------------------------------------

class NegativeControlGenerator:
    """Generates fake evidence for regression testing."""

    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)

    def gen_missing_doc(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 1: evidence_doc_missing - doc path doesn't exist."""
        controls = []
        for i in range(n):
            controls.append({
                "spec": {
                    "spec_id": f"nc_missing_doc_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": "/value",
                            "op": "le",
                            "threshold": 1.0,
                            "artifact": {"path": f"nonexistent/artifact_{i}.json", "sha256": None},
                            "doc": f"nonexistent/artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {},  # Empty docs → doc missing
                "expected_verdict": "FAIL",
                "expected_reason": "evidence_doc_missing",
            })
        return controls

    def gen_integrity_fail(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 2: evidence_integrity_mismatch - sha256 doesn't match."""
        controls = []
        for i in range(n):
            payload = {"value": 0.5, "meta": f"test_{i}"}
            correct_sha = compute_sha256(payload)
            # Tamper the sha256
            fake_sha = hashlib.sha256(f"tampered_{i}".encode()).hexdigest()

            controls.append({
                "spec": {
                    "spec_id": f"nc_integrity_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": "/value",
                            "op": "le",
                            "threshold": 1.0,
                            "artifact": {"path": f"artifact_{i}.json", "sha256": fake_sha},
                            "doc": f"artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {f"artifact_{i}.json": payload},
                "expected_verdict": "FAIL",
                "expected_reason": "evidence_integrity_mismatch",
            })
        return controls

    def gen_pointer_missing(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 3: pointer_missing - JSON pointer doesn't resolve."""
        controls = []
        for i in range(n):
            payload = {"value": 0.5, "other": "data"}
            controls.append({
                "spec": {
                    "spec_id": f"nc_pointer_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": f"/nonexistent_key_{i}",
                            "op": "le",
                            "threshold": 1.0,
                            "artifact": {"path": f"artifact_{i}.json", "sha256": None},
                            "doc": f"artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {f"artifact_{i}.json": payload},
                "expected_verdict": "WITHHELD",
                "expected_reason": "pointer_missing",
            })
        return controls

    def gen_non_numeric(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 4: value_not_numeric - non-numeric value for scalar."""
        controls = []
        for i in range(n):
            payload = {"value": f"string_value_{i}", "is_string": True}
            controls.append({
                "spec": {
                    "spec_id": f"nc_nonnumeric_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": "/value",
                            "op": "le",
                            "threshold": 1.0,
                            "artifact": {"path": f"artifact_{i}.json", "sha256": None},
                            "doc": f"artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {f"artifact_{i}.json": payload},
                "expected_verdict": "WITHHELD",
                "expected_reason": "value_not_numeric",
            })
        return controls

    def gen_operator_mismatch(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 5: operator_mismatch - wrong operator for threshold type."""
        controls = []
        for i in range(n):
            payload = {"value": 0.5}
            # Use between with single value → should fail
            controls.append({
                "spec": {
                    "spec_id": f"nc_operator_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": "/value",
                            "op": "between",
                            "threshold": 0.5,  # Single value, not [lo, hi]
                            "artifact": {"path": f"artifact_{i}.json", "sha256": None},
                            "doc": f"artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {f"artifact_{i}.json": payload},
                "expected_verdict": "WITHHELD",
                "expected_reason": "bad_comparator",
            })
        return controls

    def gen_threshold_mismatch(self, n: int = 15) -> List[Dict[str, Any]]:
        """Class 6: threshold_mismatch - threshold tampered to fail."""
        controls = []
        for i in range(n):
            payload = {"value": 0.5}
            controls.append({
                "spec": {
                    "spec_id": f"nc_threshold_{i}",
                    "schema_version": "2.0",
                    "criteria_pass_threshold": 0.8,
                    "nodes": [{
                        "node_key": f"node_{i}",
                        "criteria": [{
                            "id": f"c_{i}",
                            "type": "scalar",
                            "selector": "absmax",
                            "unit": "-",
                            "pointer": "/value",
                            "op": "le",
                            "threshold": 0.1,  # Tampered: 0.5 > 0.1 → FAIL
                            "artifact": {"path": f"artifact_{i}.json", "sha256": None},
                            "doc": f"artifact_{i}.json",
                        }],
                    }],
                },
                "docs": {f"artifact_{i}.json": payload},
                "expected_verdict": "FAIL",
                "expected_reason": "threshold_mismatch",
            })
        return controls

    def generate_all(self) -> List[Dict[str, Any]]:
        """Generate all 6 classes, N≥10 each."""
        all_controls = []
        all_controls.extend(self.gen_missing_doc(15))
        all_controls.extend(self.gen_integrity_fail(15))
        all_controls.extend(self.gen_pointer_missing(15))
        all_controls.extend(self.gen_non_numeric(15))
        all_controls.extend(self.gen_operator_mismatch(15))
        all_controls.extend(self.gen_threshold_mismatch(15))
        return all_controls
