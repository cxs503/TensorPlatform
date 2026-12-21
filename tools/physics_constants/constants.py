"""
Auto-generated physical constants module.
Source: tools/physics_constants/constants.yaml
SHA256: 4d5230b21aecf0eb4cf5c2908fe22c878b0bfc64688b0167508dd42378f5ab6b
Generated at: 2026-12-21T22:47:19.331357
"""
from typing import NamedTuple
from dataclasses import dataclass
from pint import UnitRegistry

@dataclass
class PhysicalConstant:
    name: str
    symbol: str
    value: float
    unit: str
    uncertainty: float
    source: str

# Initialize Unit Registry for dimensional typing
ureg = UnitRegistry()

# Constants Registry
CONSTANTS = {}


c = PhysicalConstant(
    name="speed_of_light",
    symbol="c",
    value=299792458.0,
    unit="m/s",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["speed_of_light"] = c

h = PhysicalConstant(
    name="planck_constant",
    symbol="h",
    value=6.62607015e-34,
    unit="J*s",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["planck_constant"] = h

e = PhysicalConstant(
    name="elementary_charge",
    symbol="e",
    value=1.602176634e-19,
    unit="C",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["elementary_charge"] = e

m_e = PhysicalConstant(
    name="electron_mass",
    symbol="m_e",
    value=9.1093837015e-31,
    unit="kg",
    uncertainty=2.8e-40,
    source="CODATA 2018"
)
CONSTANTS["electron_mass"] = m_e

m_p = PhysicalConstant(
    name="proton_mass",
    symbol="m_p",
    value=1.67262192369e-27,
    unit="kg",
    uncertainty=5.1e-37,
    source="CODATA 2018"
)
CONSTANTS["proton_mass"] = m_p

N_A = PhysicalConstant(
    name="avogadro_constant",
    symbol="N_A",
    value=6.02214076e+23,
    unit="mol^-1",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["avogadro_constant"] = N_A

k_B = PhysicalConstant(
    name="boltzmann_constant",
    symbol="k_B",
    value=1.380649e-23,
    unit="J/K",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["boltzmann_constant"] = k_B

R = PhysicalConstant(
    name="gas_constant",
    symbol="R",
    value=8.314462618,
    unit="J/(mol*K)",
    uncertainty=0.0,
    source="CODATA 2018"
)
CONSTANTS["gas_constant"] = R

G = PhysicalConstant(
    name="gravitational_constant",
    symbol="G",
    value=6.6743e-11,
    unit="m^3/(kg*s^2)",
    uncertainty=1.5e-15,
    source="CODATA 2018"
)
CONSTANTS["gravitational_constant"] = G

g = PhysicalConstant(
    name="standard_gravity",
    symbol="g",
    value=9.80665,
    unit="m/s^2",
    uncertainty=0.0,
    source="ITTC / CODATA"
)
CONSTANTS["standard_gravity"] = g

π = PhysicalConstant(
    name="pi",
    symbol="π",
    value=3.141592653589793,
    unit="dimensionless",
    uncertainty=0.0,
    source="Mathematical Constant"
)
CONSTANTS["pi"] = π

rho_sw = PhysicalConstant(
    name="sea_water_density",
    symbol="rho_sw",
    value=1025.0,
    unit="kg/m^3",
    uncertainty=5.0,
    source="ITTC Recommended Procedures"
)
CONSTANTS["sea_water_density"] = rho_sw

rho_fw = PhysicalConstant(
    name="fresh_water_density",
    symbol="rho_fw",
    value=998.2,
    unit="kg/m^3",
    uncertainty=0.5,
    source="ITTC Recommended Procedures"
)
CONSTANTS["fresh_water_density"] = rho_fw

mu_w_15 = PhysicalConstant(
    name="dynamic_viscosity_water_15c",
    symbol="mu_w_15",
    value=0.001138,
    unit="Pa*s",
    uncertainty=1e-05,
    source="ITTC Recommended Procedures"
)
CONSTANTS["dynamic_viscosity_water_15c"] = mu_w_15

mu_w_20 = PhysicalConstant(
    name="dynamic_viscosity_water_20c",
    symbol="mu_w_20",
    value=0.001002,
    unit="Pa*s",
    uncertainty=1e-05,
    source="ITTC Recommended Procedures"
)
CONSTANTS["dynamic_viscosity_water_20c"] = mu_w_20
