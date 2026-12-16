"""Scientific acceptance controls must be finite before generator execution."""
import json

import pytest

from tools.evidence_pipeline import PipelineError
from tools.evidence_pipeline.config import BenchmarkConfig, GateSpec, RegressionSpec, load_config


BAD_NUMBERS = [float("nan"), float("inf"), -float("inf"), 10**400]
GEN = "tools/evidence_pipeline/generators/syn_alpha_quadrature.py"


def base_config(**overrides):
    data = {
        "node": "syn-alpha-quadrature",
        "generator": GEN,
        "gates": [{"id": "g", "type": "numeric", "thresholds": {"p_order": {"min": 1.9}}}],
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize("bad", BAD_NUMBERS)
@pytest.mark.parametrize("bound", ["min", "max"])
def test_numeric_bound_requires_finite_number(bad, bound):
    with pytest.raises(PipelineError, match="finite number"):
        GateSpec.parse({"id": "g", "type": "numeric", "thresholds": {"x": {bound: bad}}}, 0)


@pytest.mark.parametrize("bad", BAD_NUMBERS)
@pytest.mark.parametrize("metric", ["sum_rel_residual", "moment_rel_residual",
                                    "nonneg_violation", "overshoot_ratio"])
def test_conservation_bound_requires_finite_number(bad, metric):
    limits = {"sum_rel_residual": 1e-12, "moment_rel_residual": 1e-12,
              "nonneg_violation": 1e-12, "overshoot_ratio": 1.0}
    limits[metric] = bad
    with pytest.raises(PipelineError, match="finite number"):
        GateSpec.parse({"id": "g", "type": "conservation", "thresholds": limits}, 0)


@pytest.mark.parametrize("bad", BAD_NUMBERS)
@pytest.mark.parametrize("control", ["tol", "floor"])
def test_regression_control_requires_finite_number(bad, control):
    data = {"tol": bad} if control == "tol" else {"floors": {"x": bad}}
    with pytest.raises(PipelineError, match="finite number"):
        RegressionSpec.parse(data)


def test_negative_floor_rejected_before_execution():
    with pytest.raises(PipelineError, match="regression.floors.x"):
        RegressionSpec.parse({"floors": {"x": -1.0}})


@pytest.mark.parametrize("bad", BAD_NUMBERS + [0.5, 0, -1, True])
def test_timeout_invalid_values_rejected_as_config_error(bad):
    with pytest.raises(PipelineError, match="timeout_s"):
        BenchmarkConfig.parse(base_config(timeout_s=bad))


def test_json_exponent_overflow_cannot_open_gate(tmp_path):
    path = tmp_path / "bad.json"
    text = json.dumps(base_config(gates=[{"id": "g", "type": "numeric",
                                         "thresholds": {"p_order": {"max": 123456}}}]))
    path.write_text(text.replace("123456", "1e999"), encoding="utf-8")
    with pytest.raises(PipelineError, match="finite number"):
        load_config(path)


def test_valid_controls_preserve_existing_values():
    cfg = BenchmarkConfig.parse(base_config(timeout_s=120,
                                          regression={"tol": 0.0, "floors": {"x": 0.0}}))
    assert cfg.gates[0].thresholds == {"p_order": {"min": 1.9}}
    assert cfg.regression.tol == 0.0
    assert cfg.regression.floors == {"x": 0.0}
    assert cfg.timeout_s == 120
