#!/usr/bin/env python3
"""
Constant-site registry: extraction, schema validation, matching, coverage.

Population definition (documented, machine-checkable)
-----------------------------------------------------
A "constant site" is a float literal in a Python file that is bound to a
constant-convention name:
  (a) an assignment whose target is a Name matching ^[A-Z][A-Z0-9_]*$
      (module, class, or function level), or
  (b) a `default=` keyword argument of an assignment value
      (e.g. Pydantic `Field(default=1025.0)`), attributed to the
      assignment target name.

Exclusions (not constant sites):
  - literals inside collection literals (Dict/List/Tuple/Set) or collection
    constructor calls (dict(...)/list(...)/tuple(...)/set(...)): those are
    tables, not named constants;
  - integer-valued float literals (v == int(v)) that occur inside a
    sub-expression (e.g. the `2.0` in `TWO_PI = 2.0 * math.pi`): those are
    multipliers/units, not the declared constant. An integer-valued float
    that IS the direct assigned value (e.g. `X = 2.0`) still counts.

Physical-constant subpopulation (C1 coverage denominator)
----------------------------------------------------------
`is_physical_name()` classifies a site name as a physical constant via a
conservative, documented grammar (gravity, densities, viscosities, ice
properties, elastic moduli, unit conversions, environmental fields). The
coverage metric C1 is measured over this subpopulation: it is the set of
"hardcoded constants" whose provenance must be traceable to a standard or
literature. Non-physical numeric parameters (EPS, TOL, thresholds, test
fixtures) are out of the C1 denominator but ARE still gated by the
pre-commit gate (which checks every constant site and offers the
`local-const` marker as the documented escape hatch).

Matching rule
-------------
A site (name, value) matches a registry entry iff
  - name (case-insensitive) equals the entry name, symbol, or an alias, AND
  - |value - entry.value| / max(|entry.value|, 1e-300) <= 1e-9.
Approximations (e.g. 9.81 vs 9.80665) must be registered as their own
entries with their own provenance; they never match silently.

Schema (C3/C4): every entry must carry
    symbol, value, unit, uncertainty, source, sha256,
    provenance: {citation, year, page}   (literature/standard + year + page)
Entries of class 'code-defined' (design defaults, code-internal parameters)
carry provenance.citation = 'code-defined' plus provenance.defined_in =
'file:line' and page = 'n/a (code-defined)'.
"""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

CONST_NAME_RE = re.compile(r'^[A-Z][A-Z0-9_]*$')
VALUE_REL_TOL = 1e-9
LOCAL_CONST_MARKER = 'local-const'

PROVENANCE_REQUIRED = ('citation', 'year', 'page')
ENTRY_REQUIRED = ('symbol', 'value', 'unit', 'uncertainty', 'source', 'sha256', 'provenance')

# Conservative physical-constant name grammar (case-insensitive).
PHYSICAL_NAME_PATTERNS = (
    r'^(G|GRAVITY|G_ACC|G_STD|G_STD_GRAVITY|G0)$',
    r'^RHO(_[A-Z0-9]+)*$',
    r'^NU(_[A-Z0-9]+)*$',
    r'^MU(_[A-Z0-9]+)*$',
    r'^(E_STEEL|E_YOUNG|E_MODULUS|YOUNGS_MODULUS|YOUNG_MODULUS)$',
    r'^(KNOT|KNOTS|KNOT_TO_MS|MS_TO_KNOT)$',
    r'^(PI|TWO_PI|TAU)$',
    r'^(C_LIGHT|SPEED_OF_LIGHT|LIGHT_SPEED)$',
    r'^(SPEED_OF_SOUND|C_SOUND|A_SOUND)$',
    r'^SURFACE_TENSION(_[A-Z0-9]+)*$',
    r'^ICE(_[A-Z0-9]+)*$',
    r'^(SALINITY|REL_HUMIDITY|T_AIR_C|T_WATER_C|WIND_SPEED|AIR_DENSITY|'
    r'WATER_DENSITY|SEA_WATER_DENSITY|FRESH_WATER_DENSITY|KINEMATIC_VISCOSITY|'
    r'DYNAMIC_VISCOSITY|DENSITY)$',
)
_PHYSICAL_RX = tuple(re.compile(p, re.IGNORECASE) for p in PHYSICAL_NAME_PATTERNS)

COLLECTION_TYPES = (ast.Dict, ast.List, ast.Tuple, ast.Set)
COLLECTION_CONSTRUCTORS = {'dict', 'list', 'tuple', 'set'}


@dataclass(frozen=True)
class ConstantSite:
    file: str
    line: int
    name: str
    value: float
    kind: str  # 'assign' | 'field-default'
    physical: bool = False


@dataclass
class Violation:
    file: str
    line: int
    name: str
    value: float
    reason: str


def is_physical_name(name: str) -> bool:
    return any(rx.match(name) for rx in _PHYSICAL_RX)


def _float_literals(expr: ast.AST, direct: bool) -> List[Tuple[int, float]]:
    """Float literals of an expression, applying the documented exclusions.

    direct=True  -> the expression is the assigned value itself; an
                    integer-valued float counts.
    direct=False -> inside a sub-expression; integer-valued floats are
                    multipliers/units and are skipped.
    """
    out: List[Tuple[int, float]] = []

    def walk(node: ast.AST, in_collection: bool, is_direct: bool) -> None:
        if isinstance(node, COLLECTION_TYPES):
            in_collection = True
        if (isinstance(node, ast.Call) and not in_collection
                and isinstance(node.func, ast.Name)
                and node.func.id in COLLECTION_CONSTRUCTORS):
            in_collection = True
        if (isinstance(node, ast.Constant) and isinstance(node.value, float)
                and not in_collection):
            v = node.value
            if is_direct or v != int(v):
                out.append((node.lineno, v))
            return
        for child in ast.iter_child_nodes(node):
            walk(child, in_collection, False)

    walk(expr, False, direct)
    return out


def iter_constant_sites(source: str, filename: str = '<string>') -> List[ConstantSite]:
    """Extract constant sites (population definition above) from Python source."""
    tree = ast.parse(source)
    sites: List[ConstantSite] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            if not isinstance(target, ast.Name):
                continue
            name = target.id
            if CONST_NAME_RE.match(name):
                for lineno, value in _float_literals(node.value, direct=True):
                    sites.append(ConstantSite(
                        filename, lineno, name, value, 'assign',
                        physical=is_physical_name(name)))
            for kw in ast.walk(node.value):
                if isinstance(kw, ast.keyword) and kw.arg == 'default':
                    for lineno, value in _float_literals(kw.value, direct=True):
                        sites.append(ConstantSite(
                            filename, lineno, name, value, 'field-default',
                            physical=is_physical_name(name)))
    return sites


def iter_constant_sites_file(path: str) -> List[ConstantSite]:
    source = Path(path).read_text(encoding='utf-8')
    return iter_constant_sites(source, str(path))


def _entry_names(entry: dict) -> set:
    names = {str(entry.get('name', '')).lower(), str(entry['symbol']).lower()}
    for alias in entry.get('aliases', []) or []:
        names.add(str(alias).lower())
    names.discard('')
    return names


def values_match(value: float, entry_value: float) -> bool:
    denom = max(abs(entry_value), 1e-300)
    return abs(value - entry_value) / denom <= VALUE_REL_TOL


def match_site(site: ConstantSite, constants: Dict[str, dict]) -> Optional[str]:
    """Return the registry key matching the site, or None."""
    for key, entry in constants.items():
        if site.name.lower() in _entry_names(entry) and values_match(site.value, entry['value']):
            return key
    return None


def validate_registry(data: dict) -> List[str]:
    """Schema validation (C3 format + C4 source completeness). Returns errors."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return ['registry root must be a mapping']
    constants = data.get('constants')
    if not isinstance(constants, dict) or not constants:
        return ["registry must contain a nonempty 'constants' mapping"]
    if 'schema_version' not in data:
        errors.append("missing top-level 'schema_version'")
    seen: Dict[Tuple[str, float], str] = {}
    for key, entry in constants.items():
        if not isinstance(entry, dict):
            errors.append(f"{key}: entry must be a mapping")
            continue
        for req in ENTRY_REQUIRED:
            if req not in entry:
                errors.append(f"{key}: missing required field '{req}'")
        prov = entry.get('provenance')
        if isinstance(prov, dict):
            for req in PROVENANCE_REQUIRED:
                v = prov.get(req)
                if v is None or (isinstance(v, str) and not v.strip()):
                    errors.append(f"{key}: provenance.{req} missing or empty")
            year = prov.get('year')
            if year is not None and not isinstance(year, int):
                errors.append(f"{key}: provenance.year must be an integer")
            if entry.get('class', 'physical') == 'code-defined' \
                    and not prov.get('defined_in'):
                errors.append(f"{key}: code-defined entry needs provenance.defined_in")
        elif 'provenance' in entry:
            errors.append(f"{key}: provenance must be a mapping")
        value = entry.get('value')
        if isinstance(value, (int, float)):
            sig = (str(key).lower(), float(value))
            if sig in seen:
                errors.append(f"{key}: duplicate (name,value) with {seen[sig]}")
            else:
                seen[sig] = key
    return errors


def gate_source(source: str, filename: str, constants: Dict[str, dict]) -> List[Violation]:
    """Gate one source string: violations for unregistered constant sites.

    Every constant site (physical or not) must either match the registry or
    carry the `local-const` marker on its line (documented escape hatch for
    non-physical numeric parameters).
    """
    lines = source.splitlines()
    violations: List[Violation] = []
    for site in iter_constant_sites(source, filename):
        if match_site(site, constants) is not None:
            continue
        line_text = lines[site.line - 1] if 0 < site.line <= len(lines) else ''
        if LOCAL_CONST_MARKER in line_text:
            continue
        violations.append(Violation(
            file=site.file, line=site.line, name=site.name, value=site.value,
            reason='unregistered constant: add an entry with provenance '
                   '(citation + year + page) to the SSOT, or mark the line '
                   f'"{LOCAL_CONST_MARKER}" if it is a non-physical parameter',
        ))
    return violations


def gate_files(paths: Iterable[str], constants: Dict[str, dict]) -> List[Violation]:
    violations: List[Violation] = []
    for path in paths:
        p = Path(path)
        if not p.is_file() or p.suffix != '.py':
            continue
        violations.extend(gate_source(p.read_text(encoding='utf-8'), str(p), constants))
    return violations


# Library code scope for the C1 coverage metric: production/benchmark code.
# One-off mission scripts (docs/, tools/, scripts/), agent workspaces and
# test corpora are excluded (documented limitation).
COVERAGE_SCOPE = (
    'backend', 'src', 'api', 'domains', 'benchmarks', 'optimizer', 'ops',
    'drivers', 'examples', 'data', 'eval_set', 'ice_route_optimization',
    'pinned_src_c01', 'tensorphysics', 'tests_broken_ice',
)
COVERAGE_SKIP_PARTS = ('.git', '__pycache__', '.recycle')


def coverage_report(root: str, constants: Dict[str, dict],
                    scope: Tuple[str, ...] = COVERAGE_SCOPE,
                    skip_parts: Tuple[str, ...] = COVERAGE_SKIP_PARTS) -> dict:
    """Scan a directory tree; return coverage of the physical-constant
    subpopulation (C1) plus the full-site census for transparency."""
    total_phys = 0
    matched_phys = 0
    unmatched: List[dict] = []
    total_all = 0
    root_path = Path(root)
    for path in sorted(root_path.rglob('*.py')):
        if path.parts and path.parts[0] not in scope:
            continue
        if any(part in skip_parts for part in path.parts):
            continue
        try:
            sites = iter_constant_sites_file(str(path))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for site in sites:
            total_all += 1
            if not site.physical:
                continue
            total_phys += 1
            key = match_site(site, constants)
            if key is not None:
                matched_phys += 1
            else:
                unmatched.append({
                    'file': str(path), 'line': site.line,
                    'name': site.name, 'value': site.value, 'kind': site.kind,
                })
    ratio = (matched_phys / total_phys) if total_phys else 1.0
    return {
        'root': str(root),
        'total_sites_all': total_all,
        'total_physical_sites': total_phys,
        'matched_physical_sites': matched_phys,
        'unmatched_physical_sites': len(unmatched),
        'coverage': ratio,
        'unmatched': unmatched,
    }


def load_registry(yaml_path: str, json_path: str) -> Tuple[dict, dict]:
    """Load SSOT (YAML authoritative, JSON digest-checked). Returns (constants, raw_json)."""
    import yaml
    from .scan_drift import load_ssoT
    constants, _digest = load_ssoT(yaml_path, json_path)
    with open(json_path, 'r', encoding='utf-8') as f:
        raw = json.load(f)
    return constants, raw


if __name__ == '__main__':
    import sys
    base = Path(__file__).parent
    constants, raw = load_registry(str(base / 'constants.yaml'), str(base / 'constants.json'))
    errs = validate_registry(raw)
    if errs:
        print('REGISTRY SCHEMA ERRORS:')
        for e in errs:
            print('  -', e)
        sys.exit(1)
    target = sys.argv[1] if len(sys.argv) > 1 else '.'
    rep = coverage_report(target, constants)
    print(json.dumps({k: v for k, v in rep.items() if k != 'unmatched'}, indent=2))
    for u in rep['unmatched'][:200]:
        print(f"  UNMATCHED {u['file']}:{u['line']} {u['name']}={u['value']} [{u['kind']}]")
    if rep['unmatched']:
        print(f"  ... {len(rep['unmatched'])} unmatched total")
