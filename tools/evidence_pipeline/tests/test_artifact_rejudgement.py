"""An ingest verdict must follow the configured gates, not its own hash."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from tools.evidence_pipeline.artifact import (
    artifact_digest,
    build_artifact,
    verify_artifact,
    write_artifact,
)
from tools.evidence_pipeline.config import ROOT, load_config
from tools.evidence_pipeline.execution import execute_generator
from tools.evidence_pipeline.gate import run_gates


def _case(tmp_path, *, control=False, tight=False):
    """Execute the existing generator; only temporary test configs are changed."""
    name = (
        "controls/syn-delta-nonconservative.json"
        if control
        else "benchmarks/syn-alpha-quadrature.json"
    )
    data = json.loads((ROOT / "config/evidence_pipeline" / name).read_text())
    if not control:
        data["regression"]["baseline"] = str(tmp_path / "baseline.json")
        if tight:
            data["gates"][0]["thresholds"]["p_order"]["min"] = 5.0
        else:
            # A second independent configured gate must not disappear at ingest.
            data["gates"].append({
                "id": "fine_error",
                "type": "numeric",
                "thresholds": {"err_fine": {"max": 0.002}},
            })
    cfg_path = tmp_path / "case.json"
    cfg_path.write_text(json.dumps(data), encoding="utf-8")
    cfg = load_config(cfg_path)
    result = execute_generator(cfg, out_path=tmp_path / "payload.json")
    assert result.ok, result.stderr
    outcomes = run_gates(cfg, result.payload)
    art = build_artifact(cfg, result.payload, outcomes, {"test": "rejudgement"}, str(cfg_path))
    return cfg, cfg_path, art


def _reseal(tmp_path, artifact):
    artifact["self_sha256"] = artifact_digest(artifact)
    return write_artifact(artifact, tmp_path / "artifact.json")


def _reported_pass(artifact):
    for gate in artifact["gates"]:
        gate["passed"] = True
        gate["failures"] = []
    artifact["verdict"] = {
        "n_gates": len(artifact["gates"]),
        "n_passed": len(artifact["gates"]),
        "passed": True,
        "failures": {},
    }
    artifact["status"] = "pass"


def _assert_rejected(tmp_path, cfg_path, artifact, replay, *, node_mismatch=False):
    report = verify_artifact(
        _reseal(tmp_path, artifact), config_path=str(cfg_path), replay=replay
    )
    checks = {c["id"]: c["passed"] for c in report["checks"]}
    # All earlier digest/config and recorded-flag checks are satisfied.
    for key in ("A3_self_digest", "A4_status_pass", "A5_verdict_consistency",
                "A6_payload_digest", "A7_generator_identity", "A8_config_identity",
                "A9_replay"):
        assert checks[key] is True, (key, report)
    if replay and not node_mismatch:
        assert checks["A9a_node_match"] is True
    assert report["passed"] is False, report
    assert checks["A10_configured_gates"] is False


@pytest.mark.parametrize("replay", [True, False])
def test_pristine_artifact_is_still_accepted(tmp_path, replay):
    _, cfg_path, artifact = _case(tmp_path)
    report = verify_artifact(
        _reseal(tmp_path, artifact), config_path=str(cfg_path), replay=replay
    )
    assert report["passed"] is True, report
    assert {c["id"]: c["passed"] for c in report["checks"]}["A10_configured_gates"]


@pytest.mark.parametrize("replay", [True, False])
@pytest.mark.parametrize("control", [False, True])
def test_resealed_failed_calculation_is_rejected(tmp_path, replay, control):
    _, cfg_path, artifact = _case(tmp_path, control=control, tight=not control)
    assert artifact["status"] == "fail"
    assert not artifact["verdict"]["passed"]
    _reported_pass(artifact)
    _assert_rejected(tmp_path, cfg_path, artifact, replay)


@pytest.mark.parametrize("replay", [True, False])
@pytest.mark.parametrize("mutation", [
    "missing_gate", "gate_id", "threshold", "measurement", "verdict_count",
    "params", "generator", "node",
])
def test_resealed_record_must_match_configuration(tmp_path, replay, mutation):
    cfg, cfg_path, artifact = _case(tmp_path)
    assert artifact["status"] == "pass"
    if mutation == "missing_gate":
        artifact["gates"].pop()
        _reported_pass(artifact)
    elif mutation == "gate_id":
        artifact["gates"][0]["id"] = "other"
    elif mutation == "threshold":
        artifact["gates"][0]["thresholds"]["p_order"]["min"] = 0.0
    elif mutation == "measurement":
        # The original canonical digest maps floats to their hexadecimal strings.
        # Do not treat a string as the same typed measurement.
        value = artifact["gates"][0]["metrics"]["p_order"]
        artifact["gates"][0]["metrics"]["p_order"] = value.hex()
    elif mutation == "verdict_count":
        artifact["verdict"]["n_passed"] = 999
    elif mutation == "params":
        artifact["params"]["n0"] = 64
    elif mutation == "generator":
        other = tmp_path / "same_bytes.py"
        shutil.copyfile(cfg.generator_path, other)
        artifact["generator"]["path"] = str(other)
    elif mutation == "node":
        artifact["node"] = "other"
    _assert_rejected(tmp_path, cfg_path, artifact, replay, node_mismatch=(mutation == "node"))
