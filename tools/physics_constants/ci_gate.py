#!/usr/bin/env python3
"""
CI gate for the constant SSOT (p128w2b-n02, m34607).

Spec'd gate: "new unregistered constants = 0" (新增未注册常量=0).

Modes
-----
baseline (default):
    python3 tools/physics_constants/ci_gate.py --baseline <baseline.json> \
        --scan <dir> [<dir> ...]
    Runs the drift scan over the given dirs (repo label = dir basename),
    compares against the baseline ledger keys, and FAILS (exit 1) iff there
    is at least one NEW drift-grade site (grade DRIFT, confidence HIGH or
    MEDIUM) whose key is not in the baseline. Known drift stays a tracked
    debt, not a gate failure; NEW unregistered constants must be zero.

strict (legacy m34252 behaviour, kept for compatibility):
    python3 tools/physics_constants/ci_gate.py --strict --scan <dir> ...
    FAILS on any DRIFT-grade hit regardless of baseline.

Exit codes: 0 = pass, 1 = gate failed, 2 = usage/environment error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))

from physics_constants.multi_repo_scan import (  # noqa: E402
    _entry_key, scan_file,
)
from physics_constants.scan_drift import load_ssoT  # noqa: E402


def _load_constants(yaml_path: Path, json_path: Path):
    constants, _digest = load_ssoT(str(yaml_path), str(json_path))
    return constants


def _scan_dirs(scan_dirs, constants, repo_label='scan') -> list:
    hits = []
    for d in scan_dirs:
        root = Path(d)
        if not root.is_dir():
            raise FileNotFoundError(f'scan dir not found: {d}')
        for path in sorted(root.rglob('*.py')):
            if any(p in ('.git', '__pycache__', '.recycle', 'node_modules',
                         '.venv', 'venv', 'dist', 'build') for p in path.parts):
                continue
            hits.extend(scan_file(path, constants, repo_label, root))
    return hits


def gate_baseline(baseline_path: Path, scan_dirs, constants) -> int:
    baseline = json.load(open(baseline_path, encoding='utf-8'))
    known = set(baseline.get('keys', []))
    hits = _scan_dirs(scan_dirs, constants)
    new = [h for h in hits
           if h['grade'] == 'DRIFT' and h['confidence'] in ('HIGH', 'MEDIUM')
           and _entry_key(h) not in known]
    if new:
        print(f'CI GATE FAIL: {len(new)} NEW unregistered constant site(s) '
              f'(baseline {baseline_path.name} has {len(known)} known keys)')
        for h in new[:50]:
            print(f"  {h['repo']}:{h['file']}:{h['line']} {h['literal']!r} "
                  f"vs {h['nearest_entry']} ({h['nearest_symbol']}): "
                  f"{h['relative_deviation']:.3e} [{h['grade']}/{h['confidence']}]")
        if len(new) > 50:
            print(f'  ... {len(new) - 50} more')
        return 1
    print(f'CI GATE PASS: 0 new unregistered constants '
          f'({len(hits)} hits total, {len(known)} baseline keys)')
    return 0


def gate_strict(scan_dirs, constants) -> int:
    hits = _scan_dirs(scan_dirs, constants)
    drift = [h for h in hits if h['grade'] == 'DRIFT']
    if drift:
        print(f'CI GATE FAIL (strict): {len(drift)} DRIFT-grade hit(s)')
        for h in drift[:50]:
            print(f"  {h['repo']}:{h['file']}:{h['line']} {h['literal']!r} "
                  f"vs {h['nearest_entry']}: {h['relative_deviation']:.3e}")
        return 1
    print('CI GATE PASS (strict): no DRIFT-grade hits')
    return 0


def main() -> int:
    argv = sys.argv[1:]
    # Legacy positional form (m34252): ci_gate.py <yaml> <json> <scan_dir>...
    if argv and not argv[0].startswith('--'):
        pos, flags = [], []
        i = 0
        while i < len(argv):
            if argv[i] == '--strict':
                flags.append(argv[i]); i += 1
            elif argv[i] == '--baseline':
                flags += argv[i:i + 2]; i += 2
            else:
                pos.append(argv[i]); i += 1
        if len(pos) >= 3:
            yaml_path, json_path, scan_dirs = pos[0], pos[1], pos[2:]
            baseline = (flags[flags.index('--baseline') + 1]
                        if '--baseline' in flags else None)
            constants = _load_constants(Path(yaml_path), Path(json_path))
            if '--strict' in flags or not baseline:
                return gate_strict(scan_dirs, constants)
            return gate_baseline(Path(baseline), scan_dirs, constants)
    ap = argparse.ArgumentParser()
    ap.add_argument('--yaml', default=str(BASE / 'constants.yaml'))
    ap.add_argument('--json', default=str(BASE / 'constants.json'))
    ap.add_argument('--baseline', default=None)
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--scan', nargs='+', required=True)
    args = ap.parse_args()
    constants = _load_constants(Path(args.yaml), Path(args.json))
    # No --baseline means strict mode (legacy behaviour).
    if args.strict or not args.baseline:
        return gate_strict(args.scan, constants)
    return gate_baseline(Path(args.baseline), args.scan, constants)


if __name__ == '__main__':
    sys.exit(main())
