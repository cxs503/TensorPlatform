"""Typed JSON comparison regression cases (not scientific evidence)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from services.mission_acceptance import criterion_evidence_matches


@pytest.mark.parametrize("actual,expected,match", [
    ({"passed": True}, {"passed": 1}, False),
    ([1], [True], False),
    ({"nested": [{"n": 1.0}]}, {"nested": [{"n": 1}]}, False),
    ([{"n": False}], [{"n": 0}], False),
    ([1.0], [1], False),
    ({"n": 0}, {"n": False}, False),
    ({"n": 1, "ok": True}, {"ok": True, "n": 1}, True),
    ([{"n": 1.0}, None, False], [{"n": 1.0}, None, False], True),
    ([1, 2], [2, 1], False),
    ({"n": 1}, {"n": 1, "extra": None}, False),
    (True, 1, False),
    (None, None, True),
])
def test_structured_evidence_preserves_exact_leaf_types(actual, expected, match):
    assert criterion_evidence_matches(
        {"evidence_pointer": "/result", "expected": expected},
        {"result": actual},
    ) is match
