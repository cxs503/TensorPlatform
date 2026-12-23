"""Redundant displacement representations must agree before closure is evaluated."""
import pytest
from services.benchmark_ref_audit import audit_dataset
from .test_benchmark_ref_eligibility import complete_case


def audit(row):
    return audit_dataset({"cases": [row]})


@pytest.mark.parametrize("unit", ["kg", "t", "both", "null_kg"])
def test_consistent_mass_representations(unit):
    row = complete_case()
    geo = row["geometry"]
    mass = geo["displacement_kg"]
    if unit != "kg":
        geo["displacement_t"] = mass / 1000
    if unit == "t":
        del geo["displacement_kg"]
    elif unit == "null_kg":
        geo["displacement_kg"] = None
    result = audit(row)
    assert result["baseline_usable"] is True
    assert result["cases"][0]["checks"][2]["declared"] == pytest.approx(mass)


@pytest.mark.parametrize("tonnes", [0, -1, float("nan"), float("inf"), True, "bad", 1e308])
def test_invalid_redundant_tonnes_rejected(tonnes):
    row = complete_case()
    row["geometry"]["displacement_t"] = tonnes
    result = audit(row)
    assert result["baseline_usable"] is False
    assert result["cases"][0]["status"] == "INCONSISTENT"


def test_conflicting_mass_cannot_pass_due_to_double_conversion():
    row = complete_case()
    geo = row["geometry"]
    mass = geo["displacement_kg"]
    geo["displacement_kg"] = mass / 1000
    geo["displacement_t"] = mass / 1000
    result = audit(row)
    assert result["baseline_usable"] is False
    assert result["cases"][0]["status"] == "INCONSISTENT"
