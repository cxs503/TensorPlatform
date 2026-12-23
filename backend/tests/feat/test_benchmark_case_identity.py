"""Analytic reference fixtures; no experimental or CFD accuracy claim."""
import math
import pytest
from services.benchmark_dataset_audit import assess_dataset, case_status_map


def coherent_case(case_id="analytic-01"):
    length, beam, draft, cb = 10.0, 2.0, 0.5, 0.6
    speed, rho, nu, ct, area = 2.0, 1000.0, 1e-6, 0.005, 30.0
    return {"case_id": case_id, "ship_type": "analytic-hull", "speed_ms": speed,
            "froude_number": speed / math.sqrt(9.81 * length),
            "experimental_ct": ct, "experimental_rt_n": ct * 0.5 * rho * speed**2 * area,
            "reference_density_kg_m3": rho, "reference_kinematic_viscosity_m2_s": nu,
            "geometry": {"length_m": length, "beam_m": beam, "draft_m": draft,
                         "cb": cb, "displacement_t": cb*length*beam*draft*rho/1000,
                         "wetted_surface_m2": area}}


@pytest.mark.parametrize("reverse", [False, True])
def test_conflicting_audit_records_cannot_overwrite(reverse):
    rows = [{"case_id": "X", "status": "INCONSISTENT"},
            {"case_id": "X", "status": "CONSISTENT"}]
    if reverse:
        rows.reverse()
    with pytest.raises(ValueError, match="Duplicate benchmark case_id"):
        case_status_map({"cases": rows})


@pytest.mark.parametrize("case_id", [None, "", " X", "X ", 3])
def test_invalid_identity_rejected(case_id):
    with pytest.raises(ValueError, match="Invalid benchmark case_id"):
        case_status_map({"cases": [{"case_id": case_id}]})


def test_missing_identity_rejected():
    with pytest.raises(ValueError, match="Invalid benchmark case_id"):
        case_status_map({"cases": [{}]})


def test_duplicate_cannot_inflate_verified_count():
    with pytest.raises(ValueError, match="Duplicate benchmark case_id"):
        assess_dataset(iter([coherent_case(), coherent_case()]))


def test_inconsistent_duplicate_cannot_be_used_as_reference():
    a, b = coherent_case(), coherent_case()
    a["experimental_rt_n"] *= 2
    with pytest.raises(ValueError, match="Duplicate benchmark case_id"):
        assess_dataset([a, b])


def test_unique_analytic_rows_keep_physical_adjudication():
    a, b = coherent_case("a"), coherent_case("b")
    b["experimental_rt_n"] *= 2
    result = assess_dataset(iter([a, b]))
    assert result["total_cases"] == 2
    assert result["verified_cases"] == 1
    assert result["withheld_cases"] == 1
    index = case_status_map(result)
    assert index["a"]["status"] == "CONSISTENT"
    assert index["b"]["status"] == "INCONSISTENT"


def test_empty_dataset():
    result = assess_dataset(iter([]))
    assert result["verified_cases"] == 0
    assert case_status_map(result) == {}
