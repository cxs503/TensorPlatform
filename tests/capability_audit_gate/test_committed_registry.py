"""Verify the checked-in audit projections against the actual registry and review data."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_audit_projection_preserves_all_patterns_and_only_reviewed_bindings():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))["capabilities"]

    registry = load("config/capabilities.json")
    curated = load("config/capability_audit_gate/curated.json")
    actual = load("config/capability_audit_gate/spec.json")
    ids = [entry["capability_id"] for entry in registry]
    assert len(set(ids)) == len(ids)
    assert [entry["id"] for entry in actual] == ids
    assert set(curated) <= set(ids)
    for raw, generated in zip(registry, actual, strict=True):
        cid = raw["capability_id"]
        reviewed = curated.get(cid, {})
        assert generated["patterns"] == {
            "code": raw.get("code_patterns", []),
            "tests": raw.get("test_patterns", []),
        }, cid
        assert generated["bindings"] == reviewed.get("bindings", {}), cid
        assert generated["benchmark"] == reviewed.get("benchmark"), cid
        assert generated["expected_level"] is None, cid
