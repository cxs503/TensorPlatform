#!/usr/bin/env python3
"""
Dimensional typing exit for the constant SSOT (p128w2b-n02, m34607).

Provides a machine-consumable dimension table for pint / dim-check tooling:
  * parse_unit("kg/m^3") -> (dimension vector over M L T K A N D, SI scale)
  * SI prefixes y..E, compound units, and nautical units
    (kn, kgf, deg, rad, %, km, bar, atm, ft, in, lbf, mmHg)
  * export_dim_table(): {name: {symbol, value, unit, dimension, si_value,
    si_base_unit}} for every SSOT entry
  * roundtrip_check(): value * scale(unit) -> si_value, then si_value /
    scale(unit) -> value, and dimension string -> reparse -> same vector.
    All within 1e-12 relative tolerance (the CONSISTENT band of the drift
    ledger). This is the "exit carries its own roundtrip consistency test".
  * Optional pint cross-check when pint is importable (skipped otherwise).

Self-contained on purpose: pint is NOT installed in the platform env, so the
dimension algebra is built in (base-dim vectors + prefix table). When pint IS
available, export_dim_table(pint_check=True) additionally verifies that every
unit string parses in pint with the same dimensionality.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_DIMS = ('M', 'L', 'T', 'K', 'A', 'N', 'D')

# SI prefixes (symbol -> factor). 'da' must be tried before 'd'.
SI_PREFIXES = {
    'Y': 1e24, 'Z': 1e21, 'E': 1e18, 'P': 1e15, 'T': 1e12, 'G': 1e9,
    'M': 1e6, 'k': 1e3, 'h': 1e2, 'da': 1e1,
    'c': 1e-2, 'm': 1e-3, 'u': 1e-6, 'µ': 1e-6, 'n': 1e-9, 'p': 1e-12,
    'f': 1e-15, 'a': 1e-18, 'z': 1e-21, 'y': 1e-24,
}

# Base unit -> (dimension vector, scale to SI).
_BASE_UNITS: Dict[str, Tuple[Tuple[int, ...], float]] = {
    'kg': ((1, 0, 0, 0, 0, 0, 0), 1.0),
    'g': ((1, 0, 0, 0, 0, 0, 0), 1e-3),
    'mg': ((1, 0, 0, 0, 0, 0, 0), 1e-6),
    't': ((1, 0, 0, 0, 0, 0, 0), 1e3),
    'm': ((0, 1, 0, 0, 0, 0, 0), 1.0),
    'cm': ((0, 1, 0, 0, 0, 0, 0), 1e-2),
    'mm': ((0, 1, 0, 0, 0, 0, 0), 1e-3),
    'km': ((0, 1, 0, 0, 0, 0, 0), 1e3),
    'um': ((0, 1, 0, 0, 0, 0, 0), 1e-6),
    'nm': ((0, 1, 0, 0, 0, 0, 0), 1e-9),
    'ft': ((0, 1, 0, 0, 0, 0, 0), 0.3048),
    'in': ((0, 1, 0, 0, 0, 0, 0), 0.0254),
    's': ((0, 0, 1, 0, 0, 0, 0), 1.0),
    'ms': ((0, 0, 1, 0, 0, 0, 0), 1e-3),
    'min': ((0, 0, 1, 0, 0, 0, 0), 60.0),
    'h': ((0, 0, 1, 0, 0, 0, 0), 3600.0),
    'K': ((0, 0, 0, 1, 0, 0, 0), 1.0),
    'C': ((0, 0, 0, 0, 1, 0, 0), 1.0),
    'A': ((0, 0, 0, 0, 1, 0, 0), 1.0),
    'mol': ((0, 0, 0, 0, 0, 1, 0), 1.0),
    'cd': ((0, 0, 0, 0, 0, 0, 1), 1.0),
    'rad': ((0, 0, 0, 0, 0, 0, 0), 1.0),
    'sr': ((0, 0, 0, 0, 0, 0, 0), 1.0),
    'Hz': ((0, 0, -1, 0, 0, 0, 0), 1.0),
    'N': ((1, 1, -2, 0, 0, 0, 0), 1.0),
    'kN': ((1, 1, -2, 0, 0, 0, 0), 1e3),
    'kgf': ((1, 1, -2, 0, 0, 0, 0), 9.80665),
    'lbf': ((1, 1, -2, 0, 0, 0, 0), 4.4482216152605),
    'Pa': ((1, -1, -2, 0, 0, 0, 0), 1.0),
    'kPa': ((1, -1, -2, 0, 0, 0, 0), 1e3),
    'MPa': ((1, -1, -2, 0, 0, 0, 0), 1e6),
    'GPa': ((1, -1, -2, 0, 0, 0, 0), 1e9),
    'bar': ((1, -1, -2, 0, 0, 0, 0), 1e5),
    'atm': ((1, -1, -2, 0, 0, 0, 0), 101325.0),
    'mmHg': ((1, -1, -2, 0, 0, 0, 0), 133.322387415),
    'J': ((1, 2, -2, 0, 0, 0, 0), 1.0),
    'kJ': ((1, 2, -2, 0, 0, 0, 0), 1e3),
    'MJ': ((1, 2, -2, 0, 0, 0, 0), 1e6),
    'W': ((1, 2, -3, 0, 0, 0, 0), 1.0),
    'kW': ((1, 2, -3, 0, 0, 0, 0), 1e3),
    'MW': ((1, 2, -3, 0, 0, 0, 0), 1e6),
    'V': ((1, 2, -3, -1, 0, 0, 0), 1.0),
    'm2': ((0, 2, 0, 0, 0, 0, 0), 1.0),
    'm3': ((0, 3, 0, 0, 0, 0, 0), 1.0),
    'm/s': ((0, 1, -1, 0, 0, 0, 0), 1.0),
    'm^2/s': ((0, 2, -1, 0, 0, 0, 0), 1.0),
    'm/s^2': ((0, 1, -2, 0, 0, 0, 0), 1.0),
    'kn': ((0, 1, -1, 0, 0, 0, 0), 1852.0 / 3600.0),
    'deg': ((0, 0, 0, 0, 0, 0, 0), math.pi / 180.0),
    '%': ((0, 0, 0, 0, 0, 0, 0), 0.01),
    'dimensionless': ((0, 0, 0, 0, 0, 0, 0), 1.0),
    '1': ((0, 0, 0, 0, 0, 0, 0), 1.0),
}

_TOKEN_RE = re.compile(r'([A-Za-zµ][A-Za-z0-9]*)(?:\^(-?\d+))?')


def _vec_mul(a: Tuple[int, ...], b: Tuple[int, ...]) -> Tuple[int, ...]:
    return tuple(x * y for x, y in zip(a, b))


def _vec_add(a: Tuple[int, ...], b: Tuple[int, ...]) -> Tuple[int, ...]:
    return tuple(x + y for x, y in zip(a, b))


def _vec_sub(a: Tuple[int, ...], b: Tuple[int, ...]) -> Tuple[int, ...]:
    return tuple(x - y for x, y in zip(a, b))


def _split_prefix(token: str) -> Tuple[str, float]:
    """Split a unit token into (base token, prefix factor).

    Base-unit-aware: the full token is preferred; a prefix is only stripped
    if the remainder is itself a known base unit (so 'mol' stays 'mol',
    'mm' -> ('m', 1e-3), 'daN' -> ('N', 10)).
    """
    if token in _BASE_UNITS:
        return token, 1.0
    for pref in ('da',):  # two-char prefix first
        if token.startswith(pref) and len(token) > len(pref) \
                and token[len(pref):] in _BASE_UNITS:
            return token[len(pref):], SI_PREFIXES[pref]
    if len(token) > 1 and token[0] in SI_PREFIXES \
            and token[1:] in _BASE_UNITS:
        return token[1:], SI_PREFIXES[token[0]]
    return token, 1.0


def parse_unit(unit: str) -> Tuple[Tuple[int, ...], float]:
    """Parse a unit string -> (dimension vector over M L T K A N D, scale).

    Supports: base units, SI prefixes, products, quotients, integer powers
    ('m^2', 'kg/m^3', 'J/(mol*K)', 'W/(m^2*K^4)', 'Pa*s', 'N/m').
    """
    unit = unit.strip()
    if unit in ('', '1', 'dimensionless', '-'):
        return (0, 0, 0, 0, 0, 0, 0), 1.0

    dim = (0, 0, 0, 0, 0, 0, 0)
    scale = 1.0

    # split on '/' keeping structure: numerator / denominator
    parts = unit.split('/')
    num = parts[0]
    dens = parts[1:]

    def factor(expr: str, sign: int) -> Tuple[Tuple[int, ...], float]:
        nonlocal dim, scale
        for tok, exp_s in _TOKEN_RE.findall(expr):
            if tok == '1':
                continue  # dimensionless numerator/denominator marker
            exp = int(exp_s) if exp_s else 1
            base, pf = _split_prefix(tok)
            if base not in _BASE_UNITS:
                raise ValueError(f'unknown unit token: {tok!r} (in {unit!r})')
            d, s = _BASE_UNITS[base]
            dim = _vec_add(dim, _vec_mul(d, (sign * exp,) * 7))
            scale *= (s * pf) ** (sign * exp)

    factor(num, +1)
    for dpart in dens:
        factor(dpart, -1)
    return dim, scale


def dimension_string(dim: Tuple[int, ...]) -> str:
    """Canonical dimension string, e.g. (1,-1,-2,0,0,0,0) -> 'M*L^-1*T^-2'."""
    out = []
    for name, exp in zip(BASE_DIMS, dim):
        if exp == 0:
            continue
        out.append(name if exp == 1 else f'{name}^{exp}')
    return '*'.join(out) if out else 'dimensionless'


_DIM_TOKEN_RE = re.compile(r'([MLTKAND])(?:\^(-?\d+))?')


def parse_dimension(s: str) -> Tuple[int, ...]:
    """Parse a canonical dimension string back to a vector (roundtrip half)."""
    if s in ('dimensionless', '', '1'):
        return (0, 0, 0, 0, 0, 0, 0)
    vec = [0] * 7
    for name, exp in _DIM_TOKEN_RE.findall(s):
        vec[BASE_DIMS.index(name)] = int(exp) if exp else 1
    return tuple(vec)


def to_si(value: float, unit: str) -> Tuple[float, str]:
    """Convert (value, unit) -> (si_value, si_base_unit_string)."""
    dim, scale = parse_unit(unit)
    return value * scale, dimension_string(dim)


def roundtrip_check(entry: dict, rel_tol: float = 1e-12) -> dict:
    """Roundtrip consistency for one SSOT entry.

    value * scale(unit) -> si_value; si_value / scale(unit) -> value;
    dimension_string(parse_unit(unit)) -> reparse -> same vector.
    Returns a per-entry report; 'ok' is True iff all within rel_tol.
    """
    name = entry.get('_name', '?')
    value = float(entry['value'])
    unit = entry['unit']
    try:
        dim, scale = parse_unit(unit)
    except ValueError as exc:
        return {'name': name, 'ok': False, 'error': str(exc)}
    si_value = value * scale
    back = si_value / scale
    rel = abs(back - value) / max(abs(value), 1e-300)
    dim2 = parse_dimension(dimension_string(dim))
    ok = rel <= rel_tol and dim2 == dim
    return {
        'name': name, 'ok': bool(ok),
        'unit': unit, 'dimension': dimension_string(dim),
        'si_value': si_value, 'rel_error': rel,
    }


def export_dim_table(constants: Dict[str, dict], pint_check: bool = False) -> dict:
    """Build the dimension table consumed by pint / dim-check tooling."""
    table = {}
    for name, entry in constants.items():
        rep = roundtrip_check({**entry, '_name': name})
        if not rep['ok']:
            raise ValueError(f'dim export roundtrip failed for {name}: {rep}')
        table[name] = {
            'symbol': entry['symbol'],
            'value': float(entry['value']),
            'unit': entry['unit'],
            'dimension': rep['dimension'],
            'si_value': rep['si_value'],
            'si_base_unit': rep['dimension'],
            'sha256': entry.get('sha256', ''),
        }
    if pint_check:
        try:
            from pint import UnitRegistry
        except Exception:
            pint_check = False
        else:
            ureg = UnitRegistry()
            for name, row in table.items():
                q = ureg(row['unit'])
                pint_dim = tuple(q.dimensionality.get(d, 0)
                                 for d in ('[length]', '[mass]', '[time]',
                                           '[temperature]', '[current]',
                                           '[amount]', '[luminous_intensity]'))
                ours = parse_unit(row['unit'])[0]
                if pint_dim != ours:
                    raise ValueError(
                        f'pint dimension mismatch for {name}: '
                        f'pint={pint_dim} ours={ours}')
    return table


def write_dim_table(constants: Dict[str, dict], out_path: Path,
                    file_sha256: str) -> dict:
    table = export_dim_table(constants)
    payload = {
        'schema_version': '1.0',
        'ssot_file_sha256': file_sha256,
        'base_dims': list(BASE_DIMS),
        'roundtrip_rel_tol': 1e-12,
        'entries': table,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write('\n')
    return payload


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=str(Path(__file__).resolve().parent / 'constants.json'))
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    snap = json.load(open(args.json, encoding='utf-8'))
    out = Path(args.out) if args.out else Path(args.json).parent / 'dim_table.json'
    payload = write_dim_table(snap['constants'], out, snap.get('file_sha256', ''))
    print(json.dumps({'out': str(out), 'n_entries': len(payload['entries'])}))
