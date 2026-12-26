import pytest

from services.benchmark_integrity import total_resistance_coefficient as ct

@pytest.mark.parametrize('value', [float('nan'), float('inf'), -0.003, True, 'bad'])
def test_invalid_explicit_coefficient(value):
    assert ct({'ct': value, 'total_resistance_n': 1000}, {'geometry': {'wetted_surface_m2': 100}}, 1000, 2) is None

@pytest.mark.parametrize('rho,speed,area,rt', [(0,2,100,1000),(1000,0,100,1000),(1000,-2,100,1000),(1000,2,-100,1000),(1000,2,100,float('nan')),(1000,2,100,-1000),(1000,1e200,100,1000)])
def test_invalid_derived_coefficient(rho,speed,area,rt):
    assert ct({'total_resistance_n': rt}, {'geometry': {'wetted_surface_m2': area}}, rho, speed) is None

def test_physical_identity_and_precedence():
    case = {'geometry': {'wetted_surface_m2': 100}}
    assert ct({'total_resistance_n': 1000},case,1000,2) == pytest.approx(0.005)
    assert ct({'ct': 0, 'total_resistance_n': 1000},case,1000,2) == pytest.approx(0.005)
    assert ct({'ct': 0.003, 'total_resistance_n': 1000},case,1000,2) == pytest.approx(0.003)
    assert ct({'total_resistance_n': 1000},{},1000,2) is None
