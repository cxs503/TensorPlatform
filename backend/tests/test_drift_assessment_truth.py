"""Scientific drift assessment: real metrics, explicit unavailable/partial results."""
import math

import pytest

from services import drift_detection_service as drift
from api import drift_detection as api


def _detector(method, baseline, threshold=0.1):
    detector = drift.DriftDetector(method, threshold)
    detector.set_baseline(baseline)
    return detector


def test_psi_without_scipy_matches_closed_form(monkeypatch):
    # Inject the dependency-availability condition, not the numerical result.
    monkeypatch.setattr(drift, "SCIPY_AVAILABLE", False)
    reference = [0.0] * 400 + [1.0] * 600
    current = [0.0] * 700 + [1.0] * 300
    expected = (0.7 - 0.4) * math.log(0.7 / 0.4) + (0.3 - 0.6) * math.log(0.3 / 0.6)
    result = _detector("psi", reference).detect(current)
    assert result["psi"] == pytest.approx(expected, abs=1e-12)
    assert result["method"] == "PSI"
    assert result["drift_detected"] is True


def test_ks_without_scipy_has_no_statistical_verdict(monkeypatch):
    monkeypatch.setattr(drift, "SCIPY_AVAILABLE", False)
    detector = _detector("ks", [0.0, 1.0, 2.0])
    for _ in range(3):
        result = detector.detect([10.0, 11.0, 12.0])
        assert "unavailable" in result["error"]
        assert "p_value" not in result
        assert result["drift_detected"] is False


def test_ddm_without_scipy_still_computes_real_score(monkeypatch):
    monkeypatch.setattr(drift, "SCIPY_AVAILABLE", False)
    result = _detector("ddm", [0.0, 2.0]).detect([2.0, 4.0])
    assert result["drift_score"] == pytest.approx(2.0, abs=1e-8)
    assert result["drift_detected"] is True


def test_constant_psi_is_unavailable_not_zero_evidence():
    result = _detector("psi", [3.0] * 100).detect([1.0, 5.0, 9.0])
    assert result["error"] == "constant_reference"
    assert result["psi"] is None


@pytest.mark.parametrize("current", [[], [float("nan"), 1.0], [float("inf"), 1.0]])
def test_invalid_samples_do_not_produce_verdict(current):
    assert "error" in _detector("psi", [0.0, 1.0]).detect(current)


def _service():
    service = drift.DriftDetectionService()
    for name in ("x", "y"):
        service.register_model("r45", name, "psi")
        assert service.set_baseline("r45", name, [0.0] * 40 + [1.0] * 60)
    return service


def test_registered_feature_missing_from_first_row_is_partial(monkeypatch):
    service = _service()
    service.record_prediction("r45", 0.0, {"x": 1.0})
    service.record_prediction("r45", 0.0, {"x": 1.0, "y": 0.0})
    # The dependency is a real service with real computations, not a fake result.
    monkeypatch.setattr(drift, "_drift_service", service)
    result = api.detect_drift("r45", 2)
    assert result["feature_drift"]["x"]["drift_detected"] is True
    assert "Missing feature" in result["feature_drift"]["y"]["error"]
    assert result["assessment_status"] == "partial"
    assert result["sufficient_data"] is False
    assert result["drift_detected"] is True


def test_all_features_missing_is_not_assessed(monkeypatch):
    service = _service()
    service.record_prediction("r45", 0.0, {})
    service.record_prediction("r45", 0.0, {})
    monkeypatch.setattr(drift, "_drift_service", service)
    result = api.detect_drift("r45", 2)
    assert result["assessment_status"] == "not_assessed"
    assert result["sufficient_data"] is False
    assert all("error" in v for v in result["feature_drift"].values())


def test_complete_unchanged_window_is_assessed(monkeypatch):
    service = _service()
    for value in [0.0] * 40 + [1.0] * 60:
        service.record_prediction("r45", 0.0, {"x": value, "y": value})
    monkeypatch.setattr(drift, "_drift_service", service)
    result = api.detect_drift("r45", 100)
    assert result["assessment_status"] == "complete"
    assert result["sufficient_data"] is True
    assert result["drift_detected"] is False
    assert result["feature_drift"]["x"]["psi"] == pytest.approx(0.0, abs=1e-12)


def test_zero_window_not_assessed(monkeypatch):
    service = _service()
    service.record_prediction("r45", 0.0, {"x": 1.0, "y": 1.0})
    monkeypatch.setattr(drift, "_drift_service", service)
    result = api.detect_drift("r45", 0)
    assert result["sufficient_data"] is False
    assert result["assessment_status"] == "not_assessed"
