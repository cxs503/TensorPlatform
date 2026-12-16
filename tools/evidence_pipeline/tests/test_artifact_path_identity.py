"""Malformed evidence identities must return a rejection, not crash ingestion."""
import json

import pytest

from tools.evidence_pipeline import PAYLOAD_SCHEMA
from tools.evidence_pipeline.artifact import (
    artifact_digest, build_artifact, main, verify_artifact, write_artifact,
)
from tools.evidence_pipeline.config import load_config
from tools.evidence_pipeline.gate import run_gates


def _fixture(tmp_path):
    payload = {
        "schema": PAYLOAD_SCHEMA, "node": "identity-path",
        "metrics": {"m": 0.5},
    }
    marker = tmp_path / "executed"
    script = tmp_path / "generator.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\n"
        + "Path(" + repr(str(marker)) + ").write_text('executed')\n"
        + "Path(sys.argv[sys.argv.index('--out')+1]).write_text("
        + repr(json.dumps(payload)) + ", encoding='utf-8')\n",
        encoding="utf-8",
    )
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "node": "identity-path", "generator": str(script), "params": {},
        "gates": [{"id": "g", "type": "numeric",
                   "thresholds": {"m": {"max": 1.0}}}],
    }), encoding="utf-8")
    cfg = load_config(config)
    body = build_artifact(cfg, payload, run_gates(cfg, payload), {})
    return body, config, marker


@pytest.mark.parametrize("section", ["generator", "config"])
@pytest.mark.parametrize("value", [None, True, 42, [], {}, "", "  ", "bad\x00path"])
def test_malformed_path_rejected_before_replay(tmp_path, section, value):
    body, _, marker = _fixture(tmp_path)
    body[section]["path"] = value
    body["self_sha256"] = artifact_digest(body)
    path = write_artifact(body, tmp_path / "artifact.json")
    before = path.read_bytes()
    for replay in (True, False):
        report = verify_artifact(path, replay=replay)
        assert not report["passed"], report
        assert report["checks"][0]["id"] == "A0_readable"
        assert f"artifact.{section}.path" in report["checks"][0]["detail"]
    assert not marker.exists()
    assert path.read_bytes() == before


@pytest.mark.parametrize("section,check", [
    ("generator", "A7_generator_identity"), ("config", "A8_config_identity"),
])
def test_overlong_path_is_structured_rejection(tmp_path, section, check):
    body, _, _ = _fixture(tmp_path)
    body[section]["path"] = str(tmp_path / ("x" * 5000))
    body["self_sha256"] = artifact_digest(body)
    path = write_artifact(body, tmp_path / "artifact.json")
    before = path.read_bytes()
    report = verify_artifact(path, replay=False)
    assert not report["passed"], report
    assert any(c["id"] == check and not c["passed"] for c in report["checks"])
    assert path.read_bytes() == before


def test_invalid_config_encoding_is_structured_rejection(tmp_path):
    body, config, marker = _fixture(tmp_path)
    path = write_artifact(body, tmp_path / "artifact.json")
    config.write_bytes(b"\xff\xfe")
    report = verify_artifact(path, replay=True)
    assert not report["passed"], report
    assert any(c["id"] == "A8_config_identity" and not c["passed"]
               for c in report["checks"])
    assert not marker.exists()


def test_cli_rejects_malformed_path_without_crash(tmp_path, capsys):
    body, _, marker = _fixture(tmp_path)
    body["generator"]["path"] = 42
    body["self_sha256"] = artifact_digest(body)
    path = write_artifact(body, tmp_path / "artifact.json")
    assert main(["--gate", str(path)]) == 3
    assert json.loads(capsys.readouterr().out)["passed"] is False
    assert not marker.exists()


def test_valid_identity_still_executes_real_replay(tmp_path):
    body, _, marker = _fixture(tmp_path)
    path = write_artifact(body, tmp_path / "artifact.json")
    report = verify_artifact(path, replay=True)
    assert report["passed"], report
    assert marker.read_text() == "executed"
