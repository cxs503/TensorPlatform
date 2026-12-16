"""Regression tests for unambiguous JSON at both evidence ingress points."""
import json
import pytest

from tools.evidence_pipeline import PAYLOAD_SCHEMA
from tools.evidence_pipeline.artifact import verify_artifact
from tools.evidence_pipeline.config import BenchmarkConfig
from tools.evidence_pipeline.execution import execute_generator, validate_payload


def _cfg(tmp_path, raw):
    script = tmp_path / "generator.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\n"
        "Path(sys.argv[sys.argv.index('--out')+1]).write_bytes("
        + repr(raw) + ")\n",
        encoding="utf-8",
    )
    return BenchmarkConfig.parse({
        "node": "json-ingress",
        "generator": str(script),
        "params": {},
        "gates": [{"id": "g", "type": "numeric",
                   "thresholds": {"m": {"max": 1.0}}}],
    }, "<test>")


VALID = json.dumps({"schema": PAYLOAD_SCHEMA, "node": "json-ingress",
                    "metrics": {"m": 0.5}, "extra": {"values": [1, None, True]}})


@pytest.mark.parametrize("raw", [
    VALID.replace('"m": 0.5', '"m": 5.0, "m": 0.5').encode(),
    VALID.replace('"m": 0.5', '"m": 5.0, "\\u006d": 0.5').encode(),
    VALID.replace("[1, null, true]", "[NaN]").encode(),
    VALID.replace("[1, null, true]", "[Infinity]").encode(),
    VALID.replace("[1, null, true]", "[1e999]").encode(),
    b'[]', b'null', b'{', b'\xff',
])
def test_generator_rejects_invalid_raw_json(tmp_path, raw):
    cfg = _cfg(tmp_path, raw)
    result = execute_generator(cfg, out_path=tmp_path / "payload.json")
    assert result.returncode == 0
    assert not result.ok
    assert result.payload is None
    assert "invalid JSON evidence" in result.stderr
    assert (tmp_path / "payload.json").read_bytes() == raw


def test_generator_preserves_valid_json(tmp_path):
    cfg = _cfg(tmp_path, VALID.encode())
    result = execute_generator(cfg, out_path=tmp_path / "payload.json")
    assert result.ok, result.stderr
    assert result.payload == json.loads(VALID)
    assert validate_payload(result.payload, cfg) == []


@pytest.mark.parametrize("raw", [
    b'{"status":"fail","status":"pass"}',
    b'{"provenance":{"x":NaN}}',
    b'{"provenance":{"x":1e999}}',
    b'[]', b'null', b'{', b'\xff',
    b'{"verdict":"pass"}', b'{"generator":[]}', b'{"config":1}',
    b'{"gates":[null]}', b'{"gates":{}}',
])
def test_artifact_rejects_invalid_json_before_digest(tmp_path, raw):
    path = tmp_path / "artifact.json"
    path.write_bytes(raw)
    report = verify_artifact(path, replay=False)
    assert not report["passed"]
    assert report["checks"][0]["id"] == "A0_readable"
    assert report["checks"][0]["passed"] is False
    assert path.read_bytes() == raw


@pytest.mark.parametrize("mutation", [
    {"metrics": {"m": 10**400}},
    {"fields": {"src": {"mesh": {"lo": [[0]], "hi": [[1]]},
                        "values": [10**400]}}},
    {"extra": {"bad": float("inf")}},
])
def test_in_memory_payload_rejects_invalid_numeric_values(tmp_path, mutation):
    cfg = _cfg(tmp_path, VALID.encode())
    payload = json.loads(VALID)
    payload.update(mutation)
    assert validate_payload(payload, cfg)
