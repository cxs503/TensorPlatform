"""Configuration identity must be unambiguous before a generator runs."""
import json

import pytest

from tools.evidence_pipeline import PipelineError
from tools.evidence_pipeline.config import BenchmarkConfig, load_config


def config(tmp_path):
    generator = tmp_path / "generator.py"
    generator.write_text("pass\n", encoding="utf-8")
    return {
        "node": "config-identity",
        "generator": str(generator),
        "params": {"nested": [1, {"value": 2.5}]},
        "gates": [{"id": "accuracy", "type": "numeric",
                   "thresholds": {"error": {"max": 0.01}}}],
        "regression": {"enabled": True},
    }


@pytest.mark.parametrize("old,new", [
    ('"max": 0.01', '"max": 0.01, "max": 100'),
    ('"enabled": true', '"enabled": true, "enabled": false'),
    ('"value": 2.5', '"value": 2.5, "value": 3.5'),
    ('"value": 2.5', '"value": 2.5, "\\u0076alue": 3.5'),
])
def test_duplicate_keys_rejected(tmp_path, old, new):
    raw = json.dumps(config(tmp_path))
    assert old in raw
    path = tmp_path / "config.json"
    path.write_text(raw.replace(old, new), encoding="utf-8")
    with pytest.raises(PipelineError, match="duplicate JSON key"):
        load_config(path)


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e999", "-1e999"])
def test_nested_nonfinite_file_rejected(tmp_path, literal):
    raw = json.dumps(config(tmp_path))
    path = tmp_path / "config.json"
    path.write_text(raw.replace("2.5", literal), encoding="utf-8")
    with pytest.raises(PipelineError, match="finite"):
        load_config(path)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nested_nonfinite_memory_rejected(tmp_path, value):
    data = config(tmp_path)
    data["params"]["nested"][1]["value"] = value
    with pytest.raises(PipelineError, match="finite"):
        BenchmarkConfig.parse(data)


@pytest.mark.parametrize("enabled", [0, 1, None, "", "false", [], {}])
def test_regression_enabled_requires_boolean(tmp_path, enabled):
    data = config(tmp_path)
    data["regression"]["enabled"] = enabled
    with pytest.raises(PipelineError, match="regression.enabled"):
        BenchmarkConfig.parse(data)


@pytest.mark.parametrize("enabled", [True, False])
def test_valid_configuration_keeps_identity(tmp_path, enabled):
    data = config(tmp_path)
    data["regression"]["enabled"] = enabled
    data["params"]["options"] = [None, True, "text", -3, 0.0]
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    parsed = load_config(path)
    assert parsed.params == data["params"]
    assert parsed.regression.enabled is enabled
    assert parsed.digest() == BenchmarkConfig.parse(data).digest()
