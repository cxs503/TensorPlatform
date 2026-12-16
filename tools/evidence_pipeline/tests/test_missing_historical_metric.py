"""Loss of an existing metric cannot be approved as reproducible drift."""
import pytest

from tools.evidence_pipeline.regression import compare, decide


def test_missing_historical_metric_cannot_be_reblessed():
    comparison = compare({"retained": 1.0}, {"retained": 1.0, "lost": 2.0}, 1e-6)
    assert not comparison["within_tolerance"]
    assert "lost" in comparison["drifted"]
    assert any("lost" in message for message in comparison["invalid"])
    decision = decide(comparison, [{"payload_digest": "same", "gate_passed": True}] * 3, True)
    assert decision["classification"] == "drift_unverified"
    assert not decision["passed"]


def test_first_run_remains_allowed():
    comparison = compare({"new": 1.0}, {}, 1e-6)
    assert not comparison["invalid"]
    assert decide(comparison, [], False)["classification"] == "no_baseline"


@pytest.mark.parametrize("update_baseline,accept_drift", [(False, False), (True, True)])
def test_runner_preserves_baseline_with_missing_metric(tmp_path, update_baseline, accept_drift):
    import helpers

    bench = "syn-alpha-quadrature"
    cfg = helpers.localise(bench, tmp_path)
    out_dir = tmp_path / "runs"
    baseline = tmp_path / "baselines" / f"{bench}.json"
    first = helpers.run(cfg, out_dir, update_baseline=True)
    assert first.status == "pass"
    # Controlled negative test: add an expected historical diagnostic that the
    # real generator does not emit. Never touch any committed historical asset.
    data = helpers.load_json(baseline)
    data["metrics"]["historical_diagnostic"] = 0.25
    helpers.write_json(baseline, data)
    before = baseline.read_bytes()
    result = helpers.run(cfg, out_dir, update_baseline=update_baseline,
                         accept_drift=accept_drift)
    assert result.verdict["passed"] and result.ingest["passed"]
    assert result.status == "regression_fail"
    assert result.exit_code == 4
    assert result.regression["decision"]["classification"] == "drift_unverified"
    assert not result.regression["baseline_updated"]
    assert not result.regression["reblessed"]
    assert baseline.read_bytes() == before
    assert len(result.attempts) == 1
    assert result.ledger.verify_chain()
