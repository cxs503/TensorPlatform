"""Regression for the legacy audit's external-baseline eligibility, not solver accuracy."""
import math

from services.benchmark_ref_audit import audit_dataset


def complete_case(case_id="complete"):
    # Independent arithmetic for an internally closed test row.
    # This is a gate unit test, not experimental ship evidence.
    length, beam, draft, cb = 100.0, 16.0, 6.0, 0.7
    rho, speed, area, ct = 1025.0, 6.0, 1700.0, 0.004
    return {
        "case_id": case_id,
        "ship_type": "GATE_TEST",
        "speed_ms": speed,
        "froude_number": speed / math.sqrt(9.80665 * length),
        "experimental_ct": ct,
        "experimental_rt_n": 0.5 * rho * speed**2 * area * ct,
        "geometry": {
            "length_m": length, "beam_m": beam, "draft_m": draft, "cb": cb,
            "wetted_surface_m2": area,
            "displacement_kg": rho * cb * length * beam * draft,
        },
    }


def assert_rejected(rows):
    result = audit_dataset({"cases": rows})
    assert result["baseline_usable"] is False
    assert result["verdict"] == "DATASET_REJECTED_AS_EXTERNAL_BASELINE"
    return result


def test_empty_dataset_rejected():
    assert_rejected([])


def test_all_checks_withheld_rejected():
    result = assert_rejected([{"case_id": "missing"}])
    assert result["partial_withheld"] == ["missing"]
    assert all(c["status"] == "WITHHELD" for c in result["cases"][0]["checks"])


def test_one_missing_identity_rejected():
    row = complete_case("partial")
    del row["experimental_rt_n"]
    result = assert_rejected([row])
    assert result["partial_withheld"] == ["partial"]
    assert [c["status"] for c in result["cases"][0]["checks"]] == ["PASS", "WITHHELD", "PASS"]


def test_mixed_complete_and_partial_dataset_rejected():
    partial = complete_case("partial")
    del partial["geometry"]["displacement_kg"]
    assert_rejected([complete_case(), partial])


def test_complete_dataset_accepted():
    result = audit_dataset({"cases": [complete_case()]})
    assert result["baseline_usable"] is True
    assert result["verdict"] == "DATASET_ACCEPTED"
    assert all(c["status"] == "PASS" for c in result["cases"][0]["checks"])


def test_inconsistent_dataset_rejected():
    row = complete_case("inconsistent")
    row["experimental_rt_n"] *= 2
    result = assert_rejected([row])
    assert result["inconsistent"] == 1
