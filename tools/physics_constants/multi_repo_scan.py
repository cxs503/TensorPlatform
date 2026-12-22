#!/usr/bin/env python3
"""
Cross-repo physical-constant drift scanner (p128w2b-n02, m34607).

m34252 lesson: scanning only TensorPlatform and matching ANY float within 1%
of ANY registry value produced ~10k noise hits (e.g. `3.0` flagged against pi,
`1000.0` against sea-water density). This scanner keeps the spec'd detection
window (relative deviation < 1% vs the nearest registry entry) but adds:

  * a 12-repo manifest (repo_manifest.yaml) with auto-resolution of local
    worktrees, so the audit actually covers the ecosystem;
  * context-aware confidence:
      HIGH    - the literal is bound to a name equal to the entry's
                name/symbol/alias (case-insensitive);
      MEDIUM  - the binding name matches the documented physical-name grammar
                (registry.is_physical_name);
      LOW     - unbound literal or non-physical name (kept in the ledger for
                completeness, excluded from the RED headline count).
  * the spec'd grading:
      CONSISTENT  rel_dev <= 1e-12
      APPROXIMATE 1e-12 < rel_dev < 1e-3
      DRIFT       rel_dev >= 1e-3   (RED)

Ledger record: (repo, file, line, literal, nearest_entry, nearest_symbol,
relative_deviation, grade, confidence, context_name).
All numbers come from the AST scan; nothing is transcribed by hand.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))

from physics_constants.registry import is_physical_name  # noqa: E402

MANIFEST_PATH = BASE / 'repo_manifest.yaml'

# Grading thresholds (spec).
CONSISTENT_TOL = 1e-12
APPROX_TOL = 1e-3
DETECT_TOL = 1e-2  # detection window: <1% relative deviation

SKIP_PARTS = ('.git', '__pycache__', '.recycle', 'node_modules', '.venv',
              'venv', 'dist', 'build', '.mypy_cache', '.pytest_cache')
MAX_FILE_KB = 4096


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    import yaml
    with open(path, encoding='utf-8') as f:
        return yaml.safe_load(f)


def resolve_worktrees(manifest: dict, work_root: str) -> Dict[str, Optional[str]]:
    """Resolve each repo to its newest local worktree under work_root.

    A worktree is a directory with a .git file/dir whose `git remote get-url
    origin` ends with <repo>.git. The candidate with the largest numeric
    mission id (m<digits>) wins; ties broken by mtime.
    """
    import os
    import subprocess
    work = Path(work_root)
    resolved: Dict[str, Optional[str]] = {}
    if not work.is_dir():
        return {r: None for r in manifest.get('repos', {})}
    candidates: Dict[str, List[Tuple[int, float, str]]] = {
        r: [] for r in manifest.get('repos', {})}
    for d in sorted(work.iterdir()):
        if not d.is_dir():
            continue
        gitf = d / '.git'
        if not (gitf.is_dir() or gitf.is_file()):
            continue
        try:
            url = subprocess.run(
                ['git', '-C', str(d), 'remote', 'get-url', 'origin'],
                capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            continue
        for repo in candidates:
            if url.endswith(f'{repo}.git') or url.endswith(f'{repo}.git/'):
                m = re.match(r'^m(\d+)$', d.name)
                key = int(m.group(1)) if m else 0
                candidates[repo].append((key, d.stat().st_mtime, str(d)))
    for repo, cands in candidates.items():
        if cands:
            cands.sort()
            resolved[repo] = cands[-1][2]
        else:
            resolved[repo] = None
    return resolved


def iter_float_sites(source: str) -> List[Tuple[int, float, Optional[str]]]:
    """All float literals with their nearest enclosing assignment target name.

    Returns (lineno, value, context_name). context_name is the Name target of
    the closest enclosing Assign/AnnAssign (module/class/function level), or
    None for unbound literals.
    """
    sites: List[Tuple[int, float, Optional[str]]] = []

    class V(ast.NodeVisitor):
        def __init__(self):
            self.stack: List[Optional[str]] = [None]

        def _target_name(self, node) -> Optional[str]:
            if isinstance(node, ast.Assign):
                t = node.targets[0] if node.targets else None
                return t.id if isinstance(t, ast.Name) else None
            if isinstance(node, ast.AnnAssign):
                return node.target.id if isinstance(node.target, ast.Name) else None
            return None

        def _visit_assign(self, node):
            if node.value is None:
                return
            name = self._target_name(node)
            self.stack.append(name)
            self.visit(node.value)
            self.stack.pop()

        def visit_Assign(self, node):
            self._visit_assign(node)

        def visit_AnnAssign(self, node):
            self._visit_assign(node)

        def visit_FunctionDef(self, node):
            self.stack.append(None)
            self.generic_visit(node)
            self.stack.pop()

        def visit_AsyncFunctionDef(self, node):
            self.visit_FunctionDef(node)

        def visit_ClassDef(self, node):
            self.stack.append(None)
            self.generic_visit(node)
            self.stack.pop()

        def visit_Constant(self, node):
            if isinstance(node.value, float):
                sites.append((node.lineno, node.value, self.stack[-1]))
            self.generic_visit(node)

    V().visit(ast.parse(source))
    return sites


def nearest_entry(value: float, constants: Dict[str, dict]
                  ) -> Tuple[Optional[str], Optional[str], float]:
    """Nearest registry entry by relative deviation. Returns (key, symbol, rel_dev)."""
    best: Tuple[Optional[str], Optional[str], float] = (None, None, float('inf'))
    for key, entry in constants.items():
        ev = float(entry['value'])
        denom = max(abs(ev), 1e-300)
        rel = abs(value - ev) / denom
        if rel < best[2]:
            best = (key, entry.get('symbol'), rel)
    return best


def _entry_names(entry: dict) -> set:
    names = {str(entry.get('symbol', '')).lower()}
    for a in entry.get('aliases', []) or []:
        names.add(str(a).lower())
    return names


def grade_of(rel_dev: float) -> str:
    if rel_dev <= CONSISTENT_TOL:
        return 'CONSISTENT'
    if rel_dev < APPROX_TOL:
        return 'APPROXIMATE'
    return 'DRIFT'


def confidence_of(context: Optional[str], entry_key: str, entry: dict) -> str:
    if context is None:
        return 'LOW'
    c = context.lower()
    if c == entry_key.lower() or c in _entry_names(entry):
        return 'HIGH'
    if is_physical_name(context):
        return 'MEDIUM'
    return 'LOW'


def scan_file(path: Path, constants: Dict[str, dict], repo: str,
              rel_prefix: Path) -> List[dict]:
    try:
        if path.stat().st_size > MAX_FILE_KB * 1024:
            return []
        source = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return []
    try:
        sites = iter_float_sites(source)
    except SyntaxError:
        return []
    out = []
    for lineno, value, ctx in sites:
        if value == 0.0 or abs(value) < 1e-300:
            continue
        key, symbol, rel = nearest_entry(value, constants)
        if key is None or rel >= DETECT_TOL:
            continue
        out.append({
            'repo': repo,
            'file': str(path.relative_to(rel_prefix)),
            'line': lineno,
            'literal': value,
            'nearest_entry': key,
            'nearest_symbol': symbol,
            'relative_deviation': rel,
            'grade': grade_of(rel),
            'confidence': confidence_of(ctx, key, constants[key]),
            'context_name': ctx,
        })
    return out


def scan_repo(repo: str, root: str, constants: Dict[str, dict]) -> List[dict]:
    rootp = Path(root)
    out = []
    for path in sorted(rootp.rglob('*.py')):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        out.extend(scan_file(path, constants, repo, rootp))
    return out


def run_scan(manifest: dict, work_root: str,
             out_path: Path, baseline_path: Optional[Path] = None) -> dict:
    import yaml
    snap = json.load(open(BASE / 'constants.json', encoding='utf-8'))
    constants = snap['constants']
    file_sha = snap.get('file_sha256', '')

    resolved = resolve_worktrees(manifest, work_root)
    repos_scanned, repos_missing = [], []
    entries: List[dict] = []
    per_repo = {}
    for repo, root in resolved.items():
        if root is None:
            repos_missing.append(repo)
            continue
        hits = scan_repo(repo, root, constants)
        repos_scanned.append(repo)
        per_repo[repo] = {
            'worktree': root,
            'n_hits': len(hits),
            'n_drift_high': sum(1 for h in hits
                                if h['grade'] == 'DRIFT' and h['confidence'] == 'HIGH'),
            'n_drift_medium': sum(1 for h in hits
                                  if h['grade'] == 'DRIFT' and h['confidence'] == 'MEDIUM'),
            'n_drift_low': sum(1 for h in hits
                               if h['grade'] == 'DRIFT' and h['confidence'] == 'LOW'),
        }
        entries.extend(hits)

    by_grade = {'CONSISTENT': 0, 'APPROXIMATE': 0, 'DRIFT': 0}
    for h in entries:
        by_grade[h['grade']] += 1

    ledger = {
        'schema_version': '1.0',
        'ssot_file_sha256': file_sha,
        'n_constants': len(constants),
        'detect_rel_tol': DETECT_TOL,
        'consistent_tol': CONSISTENT_TOL,
        'approx_tol': APPROX_TOL,
        'repos_scanned': repos_scanned,
        'repos_missing': repos_missing,
        'totals': {
            'n_entries': len(entries),
            'by_grade': by_grade,
            'drift_high_confidence': by_grade['DRIFT'] and sum(
                1 for h in entries if h['grade'] == 'DRIFT'
                and h['confidence'] in ('HIGH', 'MEDIUM')),
        },
        'per_repo': per_repo,
        'entries': entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(ledger, f, indent=1, ensure_ascii=False)
        f.write('\n')
    if baseline_path is not None:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline = {
            'schema_version': '1.0',
            'ssot_file_sha256': file_sha,
            'keys': sorted(_entry_key(h) for h in entries),
        }
        with open(baseline_path, 'w', encoding='utf-8') as f:
            json.dump(baseline, f, indent=1, ensure_ascii=False)
            f.write('\n')
    return ledger


def _entry_key(h: dict) -> str:
    return '|'.join([h['repo'], h['file'], str(h['line']),
                     repr(h['literal']), h['nearest_entry']])


def merge_ledgers(paths, out_path: Path, baseline_path: Optional[Path] = None) -> dict:
    """Merge per-repo ledger fragments into one ledger (deterministic order)."""
    frags = [json.load(open(p, encoding='utf-8')) for p in paths]
    entries = []
    per_repo = {}
    repos_scanned, repos_missing = [], []
    file_sha = ''
    n_const = 0
    for f in frags:
        file_sha = file_sha or f.get('ssot_file_sha256', '')
        n_const = n_const or f.get('n_constants', 0)
        repos_scanned.extend(f.get('repos_scanned', []))
        repos_missing.extend(f.get('repos_missing', []))
        per_repo.update(f.get('per_repo', {}))
        entries.extend(f.get('entries', []))
    by_grade = {'CONSISTENT': 0, 'APPROXIMATE': 0, 'DRIFT': 0}
    for h in entries:
        by_grade[h['grade']] += 1
    ledger = {
        'schema_version': '1.0',
        'ssot_file_sha256': file_sha,
        'n_constants': n_const,
        'detect_rel_tol': DETECT_TOL,
        'consistent_tol': CONSISTENT_TOL,
        'approx_tol': APPROX_TOL,
        'repos_scanned': sorted(set(repos_scanned)),
        'repos_missing': sorted(set(repos_missing)),
        'totals': {
            'n_entries': len(entries),
            'by_grade': by_grade,
            'drift_high_confidence': sum(1 for h in entries
                                         if h['grade'] == 'DRIFT'
                                         and h['confidence'] in ('HIGH', 'MEDIUM')),
        },
        'per_repo': per_repo,
        'entries': entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(ledger, f, indent=1, ensure_ascii=False)
        f.write('\n')
    if baseline_path is not None:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline = {
            'schema_version': '1.0',
            'ssot_file_sha256': file_sha,
            'keys': sorted(_entry_key(h) for h in entries),
        }
        with open(baseline_path, 'w', encoding='utf-8') as f:
            json.dump(baseline, f, indent=1, ensure_ascii=False)
            f.write('\n')
    return ledger


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default=str(MANIFEST_PATH))
    ap.add_argument('--work-root', default='/root/tp-agent/work')
    ap.add_argument('--out', default='artifacts/constant_ssot/drift_ledger.json')
    ap.add_argument('--baseline', default='artifacts/constant_ssot/baseline.json')
    ap.add_argument('--repo', action='append', default=None,
                    help='scan only this repo (repeatable)')
    ap.add_argument('--merge', nargs='+', default=None,
                    help='merge these ledger fragments into --out and exit')
    args = ap.parse_args()
    if args.merge:
        ledger = merge_ledgers(args.merge, Path(args.out),
                               Path(args.baseline) if args.baseline else None)
        t = ledger['totals']
        print(json.dumps({'repos_scanned': len(ledger['repos_scanned']),
                          'totals': t, 'out': args.out}, indent=2))
        return 0
    manifest = load_manifest(Path(args.manifest))
    if args.repo:
        manifest = {**manifest, 'repos': {k: v for k, v in manifest['repos'].items()
                                          if k in args.repo}}
    ledger = run_scan(manifest, args.work_root, Path(args.out), Path(args.baseline))
    t = ledger['totals']
    print(json.dumps({
        'repos_scanned': len(ledger['repos_scanned']),
        'repos_missing': ledger['repos_missing'],
        'totals': t,
        'out': args.out,
    }, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
