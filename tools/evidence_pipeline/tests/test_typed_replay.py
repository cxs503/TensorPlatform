"""Replay must preserve JSON types even when the legacy digest collides."""
import json

import pytest

from tools.coupling.provenance import canonical_digest
from tools.evidence_pipeline import PAYLOAD_SCHEMA
from tools.evidence_pipeline.artifact import (
    build_artifact, verify_artifact, write_artifact,
)
from tools.evidence_pipeline.config import load_config
from tools.evidence_pipeline.gate import run_gates


def _case(tmp_path, original, recorded):
    actual = {
        "schema": PAYLOAD_SCHEMA, "node": "typed-replay",
        "metrics": {"m": 0.5}, "metadata": original,
    }
    script = tmp_path / "generator.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\n"
        "Path(sys.argv[sys.argv.index('--out')+1]).write_text("
        + repr(json.dumps(actual, allow_nan=False)) + ", encoding='utf-8')\n",
        encoding="utf-8",
    )
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "node": "typed-replay", "generator": str(script), "params": {},
        "gates": [{"id": "g", "type": "numeric",
                   "thresholds": {"m": {"max": 1.0}}}],
    }), encoding="utf-8")
    cfg = load_config(config)
    payload = dict(actual, metadata=recorded)
    assert canonical_digest(payload) == canonical_digest(actual)
    body = build_artifact(cfg, payload, run_gates(cfg, payload), {})
    path = write_artifact(body, tmp_path / "artifact.json")
    before = path.read_bytes()
    report = verify_artifact(path, config_path=str(config), replay=True)
    assert path.read_bytes() == before
    return report


@pytest.mark.parametrize("actual,recorded", [
    ({"x": 0.5}, {"x": float(0.5).hex()}),
    ({"x": [float(0.5).hex()]}, {"x": [0.5]}),
    ({"x": [{"y": -0.0}]}, {"x": [{"y": 0.0}]}),
    ({"x": 0.0}, {"x": -0.0}),
])
def test_legacy_digest_collision_is_not_replay_identity(tmp_path, actual, recorded):
    report = _case(tmp_path, actual, recorded)
    assert not report["passed"], report
    failed = [c["id"] for c in report["checks"] if not c["passed"]]
    assert failed == ["A9_replay"], report
    assert "typed_match=False" in next(
        c["detail"] for c in report["checks"] if c["id"] == "A9_replay"
    )


@pytest.mark.parametrize("actual,recorded", [
    ({"x": -0.0}, {"x": -0.0}),
    ({"x": [0.5, True, None, "0x1.0p-1"]},
     {"x": [0.5, True, None, "0x1.0p-1"]}),
    ({"a": 0.5, "b": 2}, {"b": 2, "a": 0.5}),
])
def test_typed_replay_preserves_valid_evidence(tmp_path, actual, recorded):
    report = _case(tmp_path, actual, recorded)
    assert report["passed"], report
