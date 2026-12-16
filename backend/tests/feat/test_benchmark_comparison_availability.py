"""Transport failure is not evidence of resistance-model inaccuracy.

Failure injection exercises the API orchestration, not physical validation.
The live path uses the real in-process resistance kernel and shipped dataset.
"""
import pytest

from api.domain import ship_benchmark as sb


def validate(ship="SUBOFF", case="SUBOFF-01"):
    return sb.benchmark_validate(sb.BenchmarkValidateRequest(
        ship_type=ship, benchmark_id=case))


@pytest.mark.parametrize("result, status", [
    (None, "UPSTREAM_UNAVAILABLE"),
    ({"rt_n": 1.0}, "CONTRACT_VIOLATION"),
])
def test_no_accuracy_claim_on_missing_comparison(monkeypatch, result, status):
    monkeypatch.delenv("BENCHMARK_ALLOW_LOCAL_FALLBACK", raising=False)
    monkeypatch.setattr(sb, "_call_resistance_api", lambda *a: result)
    response = validate()
    row = response.results[0]
    summary = response.summary
    assert row.comparison_status == status
    assert row.verified_error_pct is None
    assert not row.pass_
    assert summary["verified_cases"] == 1
    assert summary["verified_compared"] == 0
    assert summary["verified_incomplete"] == 1
    assert summary["pass_rate_verified"] is None
    assert summary["algorithm_upgrade_recommended"] is False
    assert summary["unavailable_comparison_count"] == 1
    assert "INCOMPLETE VERIFIED COMPARISONS" in summary["recommendation"]


def test_withheld_reference_remains_counted_on_transport_failure(monkeypatch):
    monkeypatch.delenv("BENCHMARK_ALLOW_LOCAL_FALLBACK", raising=False)
    monkeypatch.setattr(sb, "_call_resistance_api", lambda *a: None)
    response = validate("KVLCC2", "KVLCC2-01")
    assert response.results[0].withheld
    assert response.summary["withheld_cases"] == ["KVLCC2-01"]
    assert response.summary["withheld_count"] == 1
    assert response.summary["verified_compared"] == 0
    assert response.summary["algorithm_upgrade_recommended"] is False


def test_real_in_process_comparison_preserves_reported_error(monkeypatch):
    monkeypatch.delenv("SHIP_BENCHMARK_REMOTE", raising=False)
    monkeypatch.delenv("BENCHMARK_ALLOW_LOCAL_FALLBACK", raising=False)
    response = validate()
    row = response.results[0]
    assert row.comparison_status == "COMPARED"
    assert row.calc_ct > 0 and row.calc_rt_n > 0
    assert row.verified_error_pct == pytest.approx(
        round(abs(row.calc_ct - row.ref_ct) / row.ref_ct * 100, 2))
    assert response.summary["verified_compared"] == 1
    assert response.summary["verified_incomplete"] == 0


def test_partial_real_comparisons_do_not_trigger_hull_wide_recommendation(monkeypatch):
    monkeypatch.delenv("SHIP_BENCHMARK_REMOTE", raising=False)
    monkeypatch.delenv("BENCHMARK_ALLOW_LOCAL_FALLBACK", raising=False)
    real_call = sb._call_resistance_api

    def partial_call(ship, speed, geometry):
        if speed == 3.0:
            return None
        return real_call(ship, speed, geometry)

    monkeypatch.setattr(sb, "_call_resistance_api", partial_call)
    response = validate(case="all")
    summary = response.summary
    assert summary["verified_cases"] == 4
    assert summary["verified_compared"] == 3
    assert summary["verified_incomplete"] == 1
    assert summary["pass_rate_verified"] == round(summary["verified_passed"] / 3 * 100, 1)
    assert summary["algorithm_upgrade_recommended"] is False
    assert "INCOMPLETE VERIFIED COMPARISONS" in summary["recommendation"]
