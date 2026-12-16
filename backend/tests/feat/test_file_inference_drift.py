"""Real serialized sklearn model + training sidecar drift regression."""
import json

import joblib
import pytest
from sklearn.linear_model import LinearRegression

from api import inference


@pytest.fixture
def trained_model(tmp_path):
    models = tmp_path / "models"
    runs = tmp_path / "runs"
    models.mkdir()
    runs.mkdir()
    model = LinearRegression().fit([[0.0], [1.0], [2.0]], [1.0, 3.0, 5.0])
    path = models / "demo_model.pkl"
    joblib.dump(model, path)
    return str(path), runs / "demo.json"


def write_baseline(path, baseline):
    path.write_text(json.dumps({"config": {"feature_baseline": baseline}}),
                    encoding="utf-8")


def test_later_row_drift_is_detected_with_real_predictions(trained_model):
    path, sidecar = trained_model
    write_baseline(sidecar, [{"name": "x", "mean": 0., "std": 1.}])
    result = inference._do_predict(1, path, {"features": [[0.], [4.], [6.]]})
    assert [item["prediction"] for item in result["predictions"]] == pytest.approx([1., 9., 13.])
    assert result["drift"]["assessment_status"] == "assessed"
    assert result["drift"]["drift_detected"] is True
    assert result["drift"]["drifted_features"] == [
        {"name": "x", "z": 6., "value": 6., "mean": 0.}]


def test_in_distribution_is_actually_assessed(trained_model):
    path, sidecar = trained_model
    write_baseline(sidecar, [{"name": "x", "mean": 0., "std": 1.}])
    result = inference._do_predict(1, path, {"features": [[0.], [3.]]})
    assert result["drift"] == {"assessment_status": "assessed",
                               "drift_detected": False, "drifted_features": []}


@pytest.mark.parametrize("baseline", [
    None,
    [{"name": "x", "mean": 0., "std": -1.}],
    [{"name": "x", "mean": float("nan"), "std": 1.}],
    [{"name": "x", "mean": 0., "std": 1.},
     {"name": "extra", "mean": 0., "std": 1.}],
])
def test_missing_or_invalid_baseline_not_assessed(trained_model, baseline):
    path, sidecar = trained_model
    if baseline is not None:
        write_baseline(sidecar, baseline)
    result = inference._do_predict(1, path, {"features": [[4.]]})
    assert result["predictions"][0]["prediction"] == pytest.approx(9.)
    assert result["drift"]["assessment_status"] == "unavailable"


def test_corrupt_sidecar_not_assessed(trained_model):
    path, sidecar = trained_model
    sidecar.write_bytes(b"\xff")
    result = inference._do_predict(1, path, {"features": [[4.]]})
    assert result["drift"]["assessment_status"] == "unavailable"
