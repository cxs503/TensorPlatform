"""Audit malformed physical evidence without crashing or endorsing it."""
import json
import pytest
from services.benchmark_ref_audit import audit_dataset
from .test_benchmark_ref_eligibility import complete_case


@pytest.mark.parametrize('field,value', [('length_m', -100.0), ('length_m', float('nan')), ('wetted_surface_m2', -1.0), ('displacement_kg', float('inf')), ('cb', 1.2)])
def test_invalid_geometry_is_rejected(field, value):
    row = complete_case()
    row['geometry'][field] = value
    result = audit_dataset({'cases': [row]})
    assert result['baseline_usable'] is False
    assert result['cases'][0]['status'] == 'INCONSISTENT'
    json.dumps(result, allow_nan=False)


def test_missing_length_with_estimated_area_is_withheld():
    row = complete_case()
    del row['geometry']['length_m']
    del row['geometry']['wetted_surface_m2']
    result = audit_dataset({'cases': [row]})
    assert result['baseline_usable'] is False
    assert result['cases'][0]['checks'][1]['status'] == 'WITHHELD'


def test_negative_matching_drag_is_rejected():
    row = complete_case()
    row['experimental_ct'] *= -1
    row['experimental_rt_n'] *= -1
    result = audit_dataset({'cases': [row]})
    assert result['baseline_usable'] is False
    assert result['cases'][0]['status'] == 'INCONSISTENT'


def test_zero_recomputed_mass_does_not_crash():
    row = complete_case()
    row['geometry']['cb'] = 1e-320
    row['geometry']['beam_m'] = 1e-320
    result = audit_dataset({'cases': [row]})
    assert result['baseline_usable'] is False
    json.dumps(result, allow_nan=False)
