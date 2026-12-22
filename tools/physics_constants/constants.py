"""Auto-generated physical constants module.

Source: tools/physics_constants/constants.yaml (SSOT)
file_sha256: 3194119dec2ffb65e690d9d991b69a7658d054da7a98eef835d6694575d99c20
Regenerate with: python3 tools/physics_constants/generate.py
Do not edit by hand; do not restate these values as literals in code.
"""
from dataclasses import dataclass
from typing import Dict

FILE_SHA256 = "3194119dec2ffb65e690d9d991b69a7658d054da7a98eef835d6694575d99c20"


@dataclass(frozen=True)
class PhysicalConstant:
    name: str
    symbol: str
    value: float
    unit: str
    uncertainty: float
    source: str
    provenance: dict
    sha256: str


CONSTANTS: Dict[str, PhysicalConstant] = {
    'air_density': PhysicalConstant(
        name='air_density', symbol='rho_air', value=1.225,
        unit='kg/m^3', uncertainty=0.005, source='ISA (ICAO Doc 7488)',
        provenance={'citation': 'ICAO Doc 7488, International Standard Atmosphere, sea level 15 C', 'year': 1993, 'page': 'Sec. 4.2.2.2'}, sha256='7e5ec175d5d41d9c7cefd160ae397b2837c36aff71f101fadfcab8bbe515b618',
    ),
    'avogadro_constant': PhysicalConstant(
        name='avogadro_constant', symbol='N_A', value=6.02214076e+23,
        unit='1/mol', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, SI definition)'}, sha256='16e5584da8e2257152b205c4a78e8e3f0a12caeead67ea0383917885cc6bacfa',
    ),
    'boltzmann_constant': PhysicalConstant(
        name='boltzmann_constant', symbol='k_B', value=1.380649e-23,
        unit='J/K', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, SI definition)'}, sha256='550e13d463e404acf34d9422e3cf972ba159ee8bbb0a031e5d67ae40bc0582e8',
    ),
    'dynamic_viscosity_water_15c': PhysicalConstant(
        name='dynamic_viscosity_water_15c', symbol='mu_w_15', value=0.001138,
        unit='Pa*s', uncertainty=1e-05, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (dynamic viscosity, 15 C)'}, sha256='8c1658eae18471039ec277924aee80834417c8adf2ba58ff7643ef76e42b8a39',
    ),
    'dynamic_viscosity_water_20c': PhysicalConstant(
        name='dynamic_viscosity_water_20c', symbol='mu_w_20', value=0.001002,
        unit='Pa*s', uncertainty=1e-05, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (dynamic viscosity, 20 C)'}, sha256='cb4cb90165a0832f43bf4cca31b3aecdf40e0a8660506540289392e866411598',
    ),
    'electron_mass': PhysicalConstant(
        name='electron_mass', symbol='m_e', value=9.1093837015e-31,
        unit='kg', uncertainty=2.8e-40, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1'}, sha256='d6052e41fbcb954bd9c50db098844006d20c65cdb94dc43859b2ee780940151a',
    ),
    'elementary_charge': PhysicalConstant(
        name='elementary_charge', symbol='e', value=1.602176634e-19,
        unit='C', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, SI definition)'}, sha256='db4b86effd7e7c522748bf9fcbca9df209e8e6317cc110ece410e38755f670d8',
    ),
    'freshwater_density': PhysicalConstant(
        name='freshwater_density', symbol='rho_fw', value=998.2,
        unit='kg/m^3', uncertainty=0.5, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (fresh water, 15 C)'}, sha256='f0bd86577559d4e85bc28ac2dbe38812cfbe6703ecec6801e78a02b94eca8ef1',
    ),
    'gas_constant': PhysicalConstant(
        name='gas_constant', symbol='R', value=8.314462618,
        unit='J/(mol*K)', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, derived from N_A and h)'}, sha256='8d805af9b2c27f2ff94e6bf15f1201411edbc90f11a966691ddb2f3f854525c2',
    ),
    'gravitational_constant': PhysicalConstant(
        name='gravitational_constant', symbol='G', value=6.6743e-11,
        unit='m^3/(kg*s^2)', uncertainty=1.5e-18, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (6.67430(15)e-11)'}, sha256='ad6301019b808dc66184018ba6f7dc3bc57bf1a13e91d5b0b053d323862020d2',
    ),
    'ice_density': PhysicalConstant(
        name='ice_density', symbol='rho_ice', value=917.0,
        unit='kg/m^3', uncertainty=10.0, source='ITTC / literature typical',
        provenance={'citation': 'ITTC ice-committee typical values; Lindqvist (1977) ice-class context', 'year': 1977, 'page': 'typical range 900-925'}, sha256='ae35460172c75c49a7ca721f78df39f78fbfccd76611fe94fe326b64ede0ce09',
    ),
    'kinematic_viscosity': PhysicalConstant(
        name='kinematic_viscosity', symbol='nu', value=1e-06,
        unit='m^2/s', uncertainty=1e-08, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (model-scale water, 15 C)'}, sha256='49eb7ba368d4ae90fe514f39057b9191c862609cc2b0a4f95b4f5eb1ef942ce5',
    ),
    'knot_to_ms': PhysicalConstant(
        name='knot_to_ms', symbol='knot', value=0.5144444444444444,
        unit='m/s', uncertainty=0.0, source='International nautical mile definition',
        provenance={'citation': '1 knot = 1852 m / 3600 s (exact, international nautical mile)', 'year': 1975, 'page': 'Resolution 1, 16th CGPM'}, sha256='dcfe5f6b2039ff882662a1a89e248b00bd8c39583c456ea3b681462ba1dd748f',
    ),
    'pi': PhysicalConstant(
        name='pi', symbol='pi', value=3.141592653589793,
        unit='dimensionless', uncertainty=0.0, source='Mathematical constant',
        provenance={'citation': 'IEEE 754 / Python math.pi (double precision)', 'year': 2008, 'page': 'n/a (mathematical)'}, sha256='d14639fbbf4cb70987b64a266c1020763d39663819bf1c83c63bfa2881564b4c',
    ),
    'planck_constant': PhysicalConstant(
        name='planck_constant', symbol='h', value=6.62607015e-34,
        unit='J*s', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, SI definition)'}, sha256='5fc6d383e0f25e392c81ba1a6cb278ca3e2a8af6caa180eef80ba4c9f1ca494e',
    ),
    'proton_mass': PhysicalConstant(
        name='proton_mass', symbol='m_p', value=1.67262192369e-27,
        unit='kg', uncertainty=5.1e-37, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1'}, sha256='30fe9bf40c6f9e451e27a49e499740bf78c5615eb48e868f9f8c72448ed8fa9f',
    ),
    'seawater_density': PhysicalConstant(
        name='seawater_density', symbol='rho_sw', value=1025.0,
        unit='kg/m^3', uncertainty=5.0, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (recommended sea-water density)'}, sha256='17d985d0a6789170d2d319012b182b4bd2441cc2ddd1674294332ad8c464af44',
    ),
    'speed_of_light': PhysicalConstant(
        name='speed_of_light', symbol='c', value=299792458.0,
        unit='m/s', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, SI definition)'}, sha256='d84290f3b0f8dab2e5b19cc49c541d0d2e3ef024d6beaf06ede5294c8a299d4d',
    ),
    'speed_of_sound_in_water': PhysicalConstant(
        name='speed_of_sound_in_water', symbol='c_w', value=1500.0,
        unit='m/s', uncertainty=20.0, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (typical sea water, 15 C)'}, sha256='92860611ab98a9c1229dfe5ccd533291f5242dc660756d8ba51b904e86a46b70',
    ),
    'standard_atmosphere': PhysicalConstant(
        name='standard_atmosphere', symbol='p_atm', value=101325.0,
        unit='Pa', uncertainty=0.0, source='CGPM 1982',
        provenance={'citation': '17th CGPM Resolution 3 (1982): standard atmosphere exact', 'year': 1982, 'page': 'Resolution 3'}, sha256='a582056ed3820b19ad8b4f866729256fcf862127fc164155788032336335a0b0',
    ),
    'standard_gravity': PhysicalConstant(
        name='standard_gravity', symbol='g', value=9.80665,
        unit='m/s^2', uncertainty=0.0, source='CGPM 1901 / ITTC',
        provenance={'citation': '3rd CGPM Resolution 2 (1901); ITTC Recommended Procedures 7.5-03-01.7', 'year': 1901, 'page': 'Resolution 2 (exact conventional value)'}, sha256='63741e016afe87b5af58defaf8dd10d32ec43614810180c4358b0b9d773263f4',
    ),
    'stefan_boltzmann_constant': PhysicalConstant(
        name='stefan_boltzmann_constant', symbol='sigma_SB', value=5.670374419e-08,
        unit='W/(m^2*K^4)', uncertainty=0.0, source='CODATA 2018',
        provenance={'citation': 'CODATA 2018 recommended values, Tiesinga & Mohr, J. Res. NIST 97 (2018)', 'year': 2018, 'page': 'Table 1 (exact, derived)'}, sha256='d035fb44652fd52b8209c4d23b098709abeea785769d6560dbdf68f44114b875',
    ),
    'surface_tension': PhysicalConstant(
        name='surface_tension', symbol='sigma_st', value=0.072,
        unit='N/m', uncertainty=0.002, source='ITTC Recommended Procedures',
        provenance={'citation': 'ITTC Recommended Procedures and Methods, 7.5-03-01.7 (2017)', 'year': 2017, 'page': 'Sec. 2 (water-air, 15 C)'}, sha256='f19fd72e8ce60d92a039d1d420493591f8bf158dee4f41d78cc1de93d2b5b51b',
    ),
}


def get(name: str) -> PhysicalConstant:
    """Look up a constant by registry key, symbol or alias.

    Exact (case-sensitive) key/symbol match wins over the
    case-insensitive fallback (avoids G/g symbol collisions)."""
    for k, c in CONSTANTS.items():
        if name in (k, c.symbol):
            return c
    key = name.lower()
    for k, c in CONSTANTS.items():
        if key in (k.lower(), c.symbol.lower()):
            return c
    raise KeyError(name)


# Optional pint cross-check (pint not required at import time).
try:  # pragma: no cover - environment dependent
    from pint import UnitRegistry as _UnitRegistry
    UREG = _UnitRegistry()
except Exception:  # pragma: no cover
    UREG = None

