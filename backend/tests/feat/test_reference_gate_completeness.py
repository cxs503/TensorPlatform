"""Regression for reference-gate completeness; not experimental validation."""
import copy
import json
import math
from pathlib import Path

import pytest

from services.benchmark_integrity import audit_case, audit_dataset

DATA = Path(__file__).resolve().parents[2] / "data" / "benchmark_reference.json"


def _suboff():
    return next(c for c in json.loads(DATA.read_text())["cases"]
                if c["case_id"] == "SUBOFF-01")


@pytest.mark.parametrize("field", ["reference_status", "froude_status", "rt_status"])
def test_explicit_source_withholding_survives_numeric_closure(field):
    row = _suboff()
    assert audit_case(row, identity_tol=0.01)["verdict"] == "PASS"
    row[field] = "WITHHELD"
    result = audit_case(row, identity_tol=0.01)
    assert result["verdict"] == "WITHHELD"
    assert any(c["check"] == field and c["status"] == "WITHHELD"
               for c in result["checks"])


def test_missing_body_diameter_is_not_a_pass():
    row = _suboff()
    del row["geometry"]["diameter_m"]
    result = audit_case(row, identity_tol=0.01)
    assert result["verdict"] == "WITHHELD"
    assert any(c["check"] == "form_bands" and c["status"] == "WITHHELD"
               for c in result["checks"])


def _closed_hull():
    # Analytic fixture to isolate missing geometry; not measured ship data.
    length, beam, draft, cb, rho, speed, area, ct = 100., 15., 5., .7, 1025., 5., 2500., .004
    return {"case_id": "analytic-fixture", "form_type": "displacement_hull",
            "reference_density_kg_m3": rho, "reference_kinematic_viscosity_m2_s": 1.188e-6,
            "speed_ms": speed, "froude_number": speed / math.sqrt(9.81 * length),
            "experimental_ct": ct, "experimental_rt_n": .5 * rho * speed**2 * area * ct,
            "geometry": {"length_m": length, "beam_m": beam, "draft_m": draft, "cb": cb,
                         "displacement_t": cb * length * beam * draft * rho / 1000.,
                         "wetted_surface_m2": area}}


@pytest.mark.parametrize("field", ["beam_m", "draft_m"])
def test_incomplete_hull_dimensions_are_withheld(field):
    row = _closed_hull()
    assert audit_case(row, identity_tol=0.01)["verdict"] == "PASS"
    del row["geometry"][field]
    result = audit_case(row, identity_tol=0.01)
    assert result["verdict"] == "WITHHELD"
    assert {c["check"] for c in result["checks"] if c["status"] == "WITHHELD"} >= {
        "displacement_closure", "form_bands"}


def test_source_withholding_does_not_mask_numerical_failure():
    row = _suboff()
    row["reference_status"] = "WITHHELD"
    row["experimental_rt_n"] *= 10
    assert audit_case(row, identity_tol=0.01)["verdict"] == "FAIL"


def test_real_canon_keeps_original_verdict_partition():
    before = DATA.read_bytes()
    result = audit_dataset(DATA)
    assert result["verdict_counts"] == {"PASS": 4, "WITHHELD": 8, "WARN": 0, "FAIL": 0}
    assert DATA.read_bytes() == before
