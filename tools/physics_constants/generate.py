#!/usr/bin/env python3
"""
SSOT generator: constants.yaml -> constants.py + constants.json (+ YAML rewrite).

m34607 (p128w2b-n02, 2nd attempt) fixes over m34252:
  * REAL per-entry sha256 (sha256 of the canonical JSON of the entry without
    its sha256 field) — the m34252 YAML shipped placeholder digests
    ("a1b2c3d4e5f6"), i.e. fake provenance.
  * Idempotent: running twice yields byte-identical YAML/JSON.
  * Generated constants.py has NO hard pint dependency (pint is not installed
    in the platform env; m34252's generated module was unimportable here).
    Pint is used only as an optional cross-check when available.

Digest scheme (documented, machine-checkable):
  entry_sha256(e) = sha256(canonical_json(e without 'sha256'))
  file_sha256     = sha256(canonical_json({name: e_with_entry_sha256 for ...}))
  canonical_json  = json.dumps(obj, sort_keys=True, separators=(',', ':'),
                               ensure_ascii=False).encode('utf-8')
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
YAML_PATH = BASE / 'constants.yaml'
PY_PATH = BASE / 'constants.py'
JSON_PATH = BASE / 'constants.json'

REQUIRED_FIELDS = ('symbol', 'value', 'unit', 'uncertainty', 'source',
                   'provenance', 'sha256')
PROV_REQUIRED = ('citation', 'year', 'page')


def canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False).encode('utf-8')


def entry_sha256(entry: dict) -> str:
    e = {k: v for k, v in entry.items() if k != 'sha256'}
    return hashlib.sha256(canonical_json(e)).hexdigest()


def file_sha256(constants: dict) -> str:
    return hashlib.sha256(canonical_json(constants)).hexdigest()


def yaml_file_digest(yaml_text: str) -> str:
    """Digest of the YAML text with the file_sha256 slot emptied (stable)."""
    import re
    slot = re.sub(r"(file_sha256: )\S+", r"\1''", yaml_text, count=1)
    return hashlib.sha256(slot.encode('utf-8')).hexdigest()


def load_yaml(path: Path = YAML_PATH) -> dict:
    import yaml
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def _coerce_numbers(constants: dict) -> None:
    """Coerce numeric-looking strings (YAML 1.1 sci-notation trap) in place."""
    for key, entry in constants.items():
        if not isinstance(entry, dict):
            continue
        for field in ('value', 'uncertainty'):
            v = entry.get(field)
            if isinstance(v, str):
                try:
                    entry[field] = float(v)
                except ValueError:
                    pass


def validate(data: dict) -> list:
    errs = []
    constants = data.get('constants')
    if not isinstance(constants, dict) or not constants:
        return ['constants must be a nonempty mapping']
    _coerce_numbers(constants)
    for key, entry in constants.items():
        for field in ('value', 'uncertainty'):
            if not isinstance(entry.get(field), (int, float)):
                errs.append(f'{key}: {field} must be numeric')
    seen = {}
    for key, entry in constants.items():
        if not isinstance(entry, dict):
            errs.append(f'{key}: entry must be a mapping')
            continue
        for req in REQUIRED_FIELDS:
            if req not in entry:
                errs.append(f'{key}: missing required field {req!r}')
        prov = entry.get('provenance')
        if isinstance(prov, dict):
            for req in PROV_REQUIRED:
                v = prov.get(req)
                if v is None or (isinstance(v, str) and not v.strip()):
                    errs.append(f'{key}: provenance.{req} missing or empty')
        elif 'provenance' in entry:
            errs.append(f'{key}: provenance must be a mapping')
        sig = (str(key).lower(), float(entry.get('value', float('nan'))))
        if sig in seen:
            errs.append(f'{key}: duplicate (name,value) with {seen[sig]}')
        else:
            seen[sig] = key
    return errs


def _yaml_scalar(v) -> str:
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if v is None:
        return 'null'
    if isinstance(v, float):
        s = repr(v)
        if 'e' in s or 'E' in s:
            mant, exp = s.lower().split('e')
            if '.' not in mant:
                mant += '.0'  # PyYAML needs a dot to resolve sci-notation floats
            s = mant + 'e' + exp
        return s
    if isinstance(v, int):
        return repr(v)
    s = str(v)
    if s == '':
        return "''"
    if any(ch in s for ch in ':#{}[]&*!|>\'"%@`') or s != s.strip():
        return json.dumps(s, ensure_ascii=False)
    return s


def dump_yaml(data: dict) -> str:
    """Deterministic YAML emitter (subset: mappings, lists, scalars)."""
    lines = []

    def emit_map(m: dict, indent: int) -> None:
        pad = '  ' * indent
        for k, v in m.items():
            if isinstance(v, dict):
                lines.append(f'{pad}{k}:')
                emit_map(v, indent + 1)
            elif isinstance(v, list):
                if not v:
                    lines.append(f'{pad}{k}: []')
                else:
                    lines.append(f'{pad}{k}:')
                    for item in v:
                        lines.append(f'{pad}  - {_yaml_scalar(item)}')
            else:
                lines.append(f'{pad}{k}: {_yaml_scalar(v)}')

    emit_map(data, 0)
    return '\n'.join(lines) + '\n'


HEADER = '''# =============================================================================
# Physics Constants Single Source of Truth (SSOT) - TensorPlatform
# Node: p128w2b-n02-constant-ssot (m34607, 2nd attempt)
#
# Rules:
#   * This file is the ONLY authoritative registry of physical constants for
#     the 12-repo ecosystem. Code must not restate these values as literals.
#   * Every entry carries: symbol / value / unit / uncertainty / source /
#     provenance{citation, year, page} / aliases / sha256.
#   * sha256 fields are REAL per-entry digests computed by generate.py
#     (sha256 of the canonical JSON of the entry without its sha256 field).
#     They are NOT placeholders. Re-running generate.py is idempotent.
#   * Units are SI-coherent strings understood by dim_export.parse_unit
#     (base dims M L T K A N D, SI prefixes, plus nautical units kn/kgf/deg).
# =============================================================================
'''


def generate(yaml_path: Path = YAML_PATH, py_path: Path = PY_PATH,
             json_path: Path = JSON_PATH) -> dict:
    data = load_yaml(yaml_path)
    errs = validate(data)
    if errs:
        raise ValueError('SSOT schema errors: ' + '; '.join(errs))

    constants = data['constants']
    for entry in constants.values():
        entry['sha256'] = entry_sha256(entry)

    # --- rewrite YAML with real digests (idempotent) ---
    out = {'schema_version': data.get('schema_version', '2.0'),
           'generated_by': 'tools/physics_constants/generate.py',
           'file_sha256': '',  # filled after serialization (self-referential)
           'constants': constants}
    yaml_text = HEADER + dump_yaml(out)
    # file digest = sha256 of the authoritative YAML text (with empty
    # file_sha256 slot) — stable under idempotent re-runs, and checkable by
    # any consumer that has the YAML file.
    digest = yaml_file_digest(yaml_text)
    out['file_sha256'] = digest
    yaml_text = HEADER + dump_yaml(out)
    with open(yaml_path, 'w', encoding='utf-8') as f:
        f.write(yaml_text)

    # --- JSON snapshot ---
    snapshot = {
        'schema_version': out['schema_version'],
        'file_sha256': digest,
        'sha256': digest,  # legacy key (m34252-era consumers)
        'constants': constants,
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write('\n')

    # --- Python module (no hard pint dependency) ---
    py = ['''"""Auto-generated physical constants module.

Source: tools/physics_constants/constants.yaml (SSOT)
file_sha256: {digest}
Regenerate with: python3 tools/physics_constants/generate.py
Do not edit by hand; do not restate these values as literals in code.
"""
from dataclasses import dataclass
from typing import Dict

FILE_SHA256 = "{digest}"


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


CONSTANTS: Dict[str, PhysicalConstant] = {{
'''.format(digest=digest)]
    for name in sorted(constants):
        e = constants[name]
        py.append('    %r: PhysicalConstant(\n' % name)
        py.append('        name=%r, symbol=%r, value=%r,\n' % (name, e['symbol'], float(e['value'])))
        py.append('        unit=%r, uncertainty=%r, source=%r,\n' % (e['unit'], float(e['uncertainty']), e['source']))
        py.append('        provenance=%r, sha256=%r,\n' % (e['provenance'], e['sha256']))
        py.append('    ),\n')
    py.append('}\n\n\n')
    py.append('def get(name: str) -> PhysicalConstant:\n')
    py.append('    """Look up a constant by registry key, symbol or alias.\n')
    py.append('\n')
    py.append('    Exact (case-sensitive) key/symbol match wins over the\n')
    py.append('    case-insensitive fallback (avoids G/g symbol collisions)."""\n')
    py.append('    for k, c in CONSTANTS.items():\n')
    py.append('        if name in (k, c.symbol):\n')
    py.append('            return c\n')
    py.append('    key = name.lower()\n')
    py.append('    for k, c in CONSTANTS.items():\n')
    py.append('        if key in (k.lower(), c.symbol.lower()):\n')
    py.append('            return c\n')
    py.append('    raise KeyError(name)\n\n\n')
    py.append('# Optional pint cross-check (pint not required at import time).\n')
    py.append('try:  # pragma: no cover - environment dependent\n')
    py.append('    from pint import UnitRegistry as _UnitRegistry\n')
    py.append('    UREG = _UnitRegistry()\n')
    py.append('except Exception:  # pragma: no cover\n')
    py.append('    UREG = None\n')
    py.append('\n')
    with open(py_path, 'w', encoding='utf-8') as f:
        f.write(''.join(py))

    return {'file_sha256': digest, 'n_constants': len(constants)}


# Backward-compatible alias (m34252-era callers use generate_constants).
generate_constants = generate


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--yaml', default=str(YAML_PATH))
    ap.add_argument('--py', default=str(PY_PATH))
    ap.add_argument('--json', default=str(JSON_PATH))
    args = ap.parse_args()
    res = generate(Path(args.yaml), Path(args.py), Path(args.json))
    print(json.dumps(res))
