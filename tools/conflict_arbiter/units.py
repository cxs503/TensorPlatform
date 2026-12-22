"""Unit normalization for the cross-node conflict arbiter.

Self-contained SI-prefix + nautical-unit registry (no pint dependency in the
loong64 sandbox).  Every unit is mapped to a canonical SI base dimension with a
linear conversion factor ``value_SI = value_raw * factor``.

Supported families (per node spec):
  * SI prefixes:  y z a f p n u m c d da h k M G T P E  (μ == u)
  * length:       m, km, nm(nautical mile), ft, in, cm, mm
  * speed:        m/s, kn/kt (knot), km/h, mph
  * force:        N, kN, kgf (kilogram-force), MN
  * mass:         kg, g, t (tonne), mg
  * angle:        rad, deg, mrad, urad, arcmin
  * dimensionless: %, ppm, ppb, ‰
  * time:         s, ms, us, min, h, d
  * pressure:     Pa, kPa, MPa, bar
  * energy:       J, kJ, MJ, Wh, kWh
  * power:        W, kW, MW
  * temperature:  K, degC (offset handled separately)

Design: additive-only, no external deps, deterministic.  ``normalize`` returns
``(canonical_unit, factor, ok)``; ``ok=False`` means the unit string was not
recognized (caller decides whether to keep the raw value).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional, Tuple

# ---------------------------------------------------------------------------
# SI prefixes (value multiplier)
# ---------------------------------------------------------------------------
SI_PREFIXES: dict[str, float] = {
    "y": 1e-24, "z": 1e-21, "a": 1e-18, "f": 1e-15, "p": 1e-12,
    "n": 1e-9, "u": 1e-6, "μ": 1e-6, "m": 1e-3, "c": 1e-2, "d": 1e-1,
    "da": 1e1, "h": 1e2, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12,
    "P": 1e15, "E": 1e18,
}

# ---------------------------------------------------------------------------
# Base units -> (dimension, SI factor)
# ---------------------------------------------------------------------------
_BASE: dict[str, Tuple[str, float]] = {
    "m": ("length", 1.0),
    "s": ("time", 1.0),
    "kg": ("mass", 1.0),
    "g": ("mass", 1e-3),
    "N": ("force", 1.0),
    "Pa": ("pressure", 1.0),
    "J": ("energy", 1.0),
    "W": ("power", 1.0),
    "rad": ("angle", 1.0),
    "deg": ("angle", math.pi / 180.0),
    "K": ("temperature", 1.0),
    "Hz": ("frequency", 1.0),
    "A": ("current", 1.0),
    "V": ("voltage", 1.0),
    "C": ("charge", 1.0),
    "m2": ("area", 1.0),
    "m3": ("volume", 1.0),
    "m/s": ("speed", 1.0),
    "kg/m3": ("density", 1.0),
    "m/s2": ("acceleration", 1.0),
}

# ---------------------------------------------------------------------------
# Nautical / special units -> (canonical unit, factor)
# ---------------------------------------------------------------------------
_SPECIAL: dict[str, Tuple[str, float]] = {
    # speed
    "kn": ("m/s", 0.5144444444444445),   # international knot
    "kt": ("m/s", 0.5144444444444445),
    "knot": ("m/s", 0.5144444444444445),
    "knots": ("m/s", 0.5144444444444445),
    "km/h": ("m/s", 1000.0 / 3600.0),
    "kph": ("m/s", 1000.0 / 3600.0),
    "mph": ("m/s", 1609.344 / 3600.0),
    # force
    "kgf": ("N", 9.80665),
    "kgf/m2": ("Pa", 9.80665),
    "tf": ("N", 9806.65),               # tonne-force
    "dyn": ("N", 1e-5),
    # length
    "km": ("m", 1000.0),
    "nm": ("m", 1852.0),                # nautical mile
    "nmi": ("m", 1852.0),
    "ft": ("m", 0.3048),
    "in": ("m", 0.0254),
    "mi": ("m", 1609.344),
    "yd": ("m", 0.9144),
    # mass
    "t": ("kg", 1000.0),
    "ton": ("kg", 1000.0),
    "tonne": ("kg", 1000.0),
    "lb": ("kg", 0.45359237),
    # angle
    "mrad": ("rad", 1e-3),
    "urad": ("rad", 1e-6),
    "arcmin": ("rad", math.pi / 10800.0),
    "arcsec": ("rad", math.pi / 648000.0),
    # dimensionless
    "%": ("", 0.01),
    "pct": ("", 0.01),
    "ppm": ("", 1e-6),
    "ppb": ("", 1e-9),
    "ppt": ("", 1e-3),
    "‰": ("", 1e-3),
    # time
    "min": ("s", 60.0),
    "h": ("s", 3600.0),
    "hr": ("s", 3600.0),
    "d": ("s", 86400.0),
    "day": ("s", 86400.0),
    # pressure
    "bar": ("Pa", 1e5),
    "atm": ("Pa", 101325.0),
    "psi": ("Pa", 6894.757293168),
    # energy
    "Wh": ("J", 3600.0),
    "kWh": ("J", 3.6e6),
    "cal": ("J", 4.184),
    "kcal": ("J", 4184.0),
    # power
    "hp": ("W", 745.6998715822702),
    # temperature (offset handled in normalize)
    "degC": ("K", 1.0),
    "degF": ("K", 1.0),
}

# ---------------------------------------------------------------------------
# Compound-unit parser
# ---------------------------------------------------------------------------
_COMPOUND_RE = re.compile(
    r"^\s*(?P<num>[0-9.]+)?\s*(?P<unit>[A-Za-zμ°%‰]+(?:/[A-Za-zμ°%‰]+)?)\s*$"
)


@dataclass(frozen=True)
class NormalizedUnit:
    """Result of unit normalization."""
    canonical: str          # canonical SI unit string ("" for dimensionless)
    dimension: str          # physical dimension
    factor: float           # value_SI = value_raw * factor
    ok: bool                # recognized?
    raw: str                # original unit string


def _strip_parens(u: str) -> str:
    """Remove parenthesized annotations like '(m/s)' -> 'm/s'."""
    u = u.strip()
    if u.startswith("(") and u.endswith(")"):
        return u[1:-1].strip()
    return u


def _split_compound(u: str) -> Optional[Tuple[str, str]]:
    """Split 'kg/m3' -> ('kg','m3'); 'm/s' -> ('m','s')."""
    if "/" in u:
        num, den = u.split("/", 1)
        return num.strip(), den.strip()
    return None


def _dimension_of(canon: str) -> str:
    """Physical dimension of a canonical unit string."""
    if not canon:
        return "dimensionless"
    if canon in _BASE:
        return _BASE[canon][0]
    if canon in _SPECIAL:
        return _SPECIAL[canon][0]
    return canon


def _lookup_simple(u: str) -> Optional[Tuple[str, float]]:
    """Look up a single (possibly prefixed) unit token."""
    u = u.strip()
    if u in _SPECIAL:
        canon, f = _SPECIAL[u]
        return _dimension_of(canon), f
    if u in _BASE:
        return _BASE[u]
    # try SI prefix + base
    for pfx_len in (2, 1):
        pfx = u[:pfx_len]
        rest = u[pfx_len:]
        if pfx in SI_PREFIXES and rest in _BASE:
            dim, base_f = _BASE[rest]
            return dim, base_f * SI_PREFIXES[pfx]
    return None


def normalize(unit: str) -> NormalizedUnit:
    """Normalize a unit string to canonical SI.

    Examples::

        normalize("kn")   -> NormalizedUnit("m/s", "speed", 0.514444, True)
        normalize("deg")  -> NormalizedUnit("rad", "angle", pi/180, True)
        normalize("kgf")  -> NormalizedUnit("N", "force", 9.80665, True)
        normalize("%")    -> NormalizedUnit("", "dimensionless", 0.01, True)
        normalize("km")   -> NormalizedUnit("m", "length", 1000.0, True)
        normalize("m/s")  -> NormalizedUnit("m/s", "speed", 1.0, True)
    """
    if unit is None:
        return NormalizedUnit("", "unknown", 1.0, False, "")
    u = _strip_parens(str(unit).strip())
    if not u:
        return NormalizedUnit("", "dimensionless", 1.0, True, "")

    # temperature with offset
    if u in ("degC", "°C", "C"):
        return NormalizedUnit("K", "temperature", 1.0, True, u)
    if u in ("degF", "°F"):
        return NormalizedUnit("K", "temperature", 1.0, True, u)

    # full-string lookup first (e.g. 'm/s' is a speed unit, not length/time)
    full = _lookup_simple(u)
    if full is not None:
        dim, f = full
        return NormalizedUnit(dim, dim, f, True, u)

    # compound
    comp = _split_compound(u)
    if comp is not None:
        num_u, den_u = comp
        n = _lookup_simple(num_u)
        d = _lookup_simple(den_u)
        if n is not None and d is not None:
            n_dim, n_f = n
            d_dim, d_f = d
            # canonical compound: keep as-is with combined factor
            canon = f"{n_dim}/{d_dim}" if d_dim else n_dim
            return NormUnit(canon, f"{n_dim}/{d_dim}", n_f / d_f, True, u)
        return NormalizedUnit("", "unknown", 1.0, False, u)

    hit = _lookup_simple(u)
    if hit is not None:
        dim, f = hit
        return NormalizedUnit(dim, dim, f, True, u)

    return NormalizedUnit("", "unknown", 1.0, False, u)


def NormUnit(canonical: str, dimension: str, factor: float, ok: bool, raw: str) -> NormalizedUnit:
    """Small helper to keep the dataclass constructor ergonomic."""
    return NormalizedUnit(canonical, dimension, factor, ok, raw)


# ---------------------------------------------------------------------------
# Unit-suffix extraction from JSON keys (e.g. "speed_ms", "error_pct")
# ---------------------------------------------------------------------------
_SUFFIX_MAP: dict[str, str] = {
    "m": "m", "km": "km", "nm": "nm", "ft": "ft", "in": "in",
    "s": "s", "ms": "ms", "us": "us", "min": "min", "h": "h", "hr": "hr",
    "kg": "kg", "g": "g", "t": "t", "ton": "t", "lb": "lb",
    "N": "N", "kN": "kN", "kgf": "kgf", "MN": "MN", "tf": "tf",
    "Pa": "Pa", "kPa": "kPa", "MPa": "MPa", "bar": "bar",
    "J": "J", "kJ": "kJ", "MJ": "MJ", "Wh": "Wh", "kWh": "kWh",
    "W": "W", "kW": "kW", "MW": "MW", "hp": "hp",
    "rad": "rad", "deg": "deg", "mrad": "mrad", "urad": "urad",
    "pct": "%", "percent": "%", "%": "%", "ppm": "ppm", "ppb": "ppb",
    "kn": "kn", "kt": "kt", "knot": "kn", "knots": "kn",
    "K": "K", "degC": "degC", "degF": "degF",
    "m/s": "m/s", "ms": "m/s", "mps": "m/s",
    "m2": "m2", "m3": "m3", "kg/m3": "kg/m3",
}


def unit_from_key_suffix(key: str) -> Optional[str]:
    """Extract a unit from a JSON key's trailing underscore-suffix.

    ``"speed_ms"`` -> ``"m/s"``; ``"error_pct"`` -> ``"%"``;
    ``"gz_30_exact_m"`` -> ``"m"``; ``"phi_vanishing_exact_deg"`` -> ``"deg"``.
    Returns None when no recognizable suffix is present.
    """
    if not key:
        return None
    # try longest suffix first
    parts = key.split("_")
    if len(parts) < 2:
        return None
    for cand in reversed(parts):
        if cand in _SUFFIX_MAP:
            return _SUFFIX_MAP[cand]
    return None


def canonical_quantity_name(key: str) -> str:
    """Strip a unit suffix from a key to get the bare quantity name.

    ``"speed_ms"`` -> ``"speed"``; ``"error_pct"`` -> ``"error"``;
    ``"gz_30_exact_m"`` -> ``"gz_30_exact"``.
    """
    if not key:
        return key
    parts = key.split("_")
    if len(parts) < 2:
        return key
    for i in range(len(parts) - 1, 0, -1):
        if parts[i] in _SUFFIX_MAP:
            return "_".join(parts[:i])
    return key
