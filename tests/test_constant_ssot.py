"""
Tests for the constant-SSOT maturity node (p128w2b-n02, m34607).

Covers the machine acceptance criteria:
  C1  YAML SSOT exists, schema-complete, REAL per-entry sha256 (no placeholders)
  C2  generator outputs Python module + JSON snapshot; idempotent; digests agree
  C3  generated module importable WITHOUT pint; values match YAML
  C4  scanner grades CONSISTENT / APPROXIMATE / DRIFT at the spec'd thresholds
  C5  scanner does not report exact matches as drift
  C6  dim export carries unit + dimension; roundtrip within 1e-12
  C7  CI gate baseline mode: new unregistered constants = 0 passes, new drift fails
  C8  multi-repo scan on a synthetic 2-repo fixture finds the planted drift
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
TOOLS = BASE / 'tools'
PC = TOOLS / 'physics_constants'
sys.path.insert(0, str(TOOLS))

from physics_constants import generate as gen  # noqa: E402
from physics_constants import dim_export as de  # noqa: E402
from physics_constants import multi_repo_scan as mrs  # noqa: E402
from physics_constants.scan_drift import load_ssoT  # noqa: E402

YAML = PC / 'constants.yaml'
JSON = PC / 'constants.json'
PY = PC / 'constants.py'

PLACEHOLDER_RE = re.compile(r'^(a1b2c3d4|b2c3d4e5|c3d4e5f6|d4e5f6a1|e5f6a1b2|f6a1b2c3)')


def _load_yaml():
    import yaml
    return yaml.safe_load(YAML.read_text(encoding='utf-8'))


def _load_json():
    return json.loads(JSON.read_text(encoding='utf-8'))


# ------------------------------- C1: YAML SSOT -------------------------------

def test_c1_yaml_schema_complete():
    data = _load_yaml()
    constants = data['constants']
    assert len(constants) >= 20, 'SSOT must cover CODATA + ship domain'
    for key, e in constants.items():
        for field in ('symbol', 'value', 'unit', 'uncertainty', 'source',
                      'provenance', 'sha256'):
            assert field in e, f'{key}: missing {field}'
        prov = e['provenance']
        for field in ('citation', 'year', 'page'):
            assert prov.get(field) not in (None, ''), f'{key}: provenance.{field} empty'
        assert isinstance(prov['year'], int)


def test_c1_sha256_real_not_placeholder():
    """m34252 lesson: the first attempt shipped placeholder digests."""
    data = _load_yaml()
    for key, e in data['constants'].items():
        h = e['sha256']
        assert re.fullmatch(r'[0-9a-f]{64}', h), f'{key}: sha256 not a 64-hex digest'
        assert not PLACEHOLDER_RE.match(h), f'{key}: placeholder digest'
        # real digest: recompute from the entry without its sha256 field
        assert h == gen.entry_sha256(e), f'{key}: sha256 does not match recomputation'


def test_c1_file_digest_agrees():
    text = YAML.read_text(encoding='utf-8')
    data = _load_yaml()
    assert data['file_sha256'] == gen.yaml_file_digest(text)


# --------------------------- C2: generator outputs ---------------------------

def test_c2_generator_idempotent(tmp_path):
    y1, p1, j1 = tmp_path / 'c.yaml', tmp_path / 'c.py', tmp_path / 'c.json'
    y1.write_text(YAML.read_text(encoding='utf-8'))
    gen.generate(y1, p1, j1)
    snap1 = j1.read_text()
    yaml1 = y1.read_text()
    gen.generate(y1, p1, j1)
    assert y1.read_text() == yaml1, 'YAML not idempotent'
    assert j1.read_text() == snap1, 'JSON not idempotent'
    snap = json.loads(snap1)
    assert snap['file_sha256'] == gen.yaml_file_digest(y1.read_text())
    for key, e in snap['constants'].items():
        assert e['sha256'] == gen.entry_sha256(e)


def test_c2_committed_artifacts_consistent():
    """The committed YAML/JSON in the worktree must already be digest-consistent."""
    data = _load_yaml()
    snap = _load_json()
    assert data['file_sha256'] == snap['file_sha256']
    assert data['constants'] == snap['constants']


# ------------------------ C3: generated module importable --------------------

def test_c3_generated_module_importable_without_pint():
    spec = importlib.util.spec_from_file_location('pc_generated', PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    snap = _load_json()
    assert mod.FILE_SHA256 == snap['file_sha256']
    assert len(mod.CONSTANTS) == len(snap['constants'])
    for name, e in snap['constants'].items():
        c = mod.CONSTANTS[name]
        assert c.value == float(e['value'])
        assert c.unit == e['unit']
        assert c.sha256 == e['sha256']
    # lookup by symbol and alias
    assert mod.get('g').value == 9.80665
    assert mod.get('RHO_SW').value == 1025.0


# ------------------------- C4/C5: scanner grading ----------------------------

def _scan_source(source: str, constants: dict) -> list:
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as f:
        f.write(source)
        path = Path(f.name)
    try:
        return mrs.scan_file(path, constants, 'fixture', path.parent)
    finally:
        path.unlink()


@pytest.fixture(scope='module')
def constants():
    c, _ = load_ssoT(str(YAML), str(JSON))
    return c


def test_c4_grading_thresholds(constants):
    src = (
        'G_EXACT = 9.80665\n'      # CONSISTENT (rel 0)
        'G_APPROX = 9.81\n'        # APPROXIMATE (rel 3.4e-4)
        'G_DRIFT = 9.75\n'         # DRIFT (rel 5.8e-3)
    )
    hits = {h['context_name']: h for h in _scan_source(src, constants)}
    assert hits['G_EXACT']['grade'] == 'CONSISTENT'
    assert hits['G_APPROX']['grade'] == 'APPROXIMATE'
    assert hits['G_DRIFT']['grade'] == 'DRIFT'
    assert hits['G_EXACT']['relative_deviation'] <= 1e-12
    assert 1e-12 < hits['G_APPROX']['relative_deviation'] < 1e-3
    assert hits['G_DRIFT']['relative_deviation'] >= 1e-3


def test_c5_exact_match_not_drift(constants):
    src = 'RHO_SEA = 1025.0\nNU = 1e-06\nP_ATM = 101325.0\n'
    hits = _scan_source(src, constants)
    assert len(hits) == 3
    assert all(h['grade'] == 'CONSISTENT' for h in hits)
    assert all(h['confidence'] == 'HIGH' for h in hits)


def test_c4_detection_window_1pct(constants):
    # 1025.0 * 1.01 = 1035.25 -> rel 0.01, outside the <1% window: no hit
    src = 'RHO_X = 1035.25\n'
    assert _scan_source(src, constants) == []
    # 1025.0 * 1.009 = 1034.225 -> rel 0.009: inside window, DRIFT
    src = 'RHO_X = 1034.225\n'
    hits = _scan_source(src, constants)
    assert len(hits) == 1 and hits[0]['grade'] == 'DRIFT'


# --------------------------- C6: dim export roundtrip ------------------------

def test_c6_dim_export_roundtrip():
    snap = _load_json()
    table = de.export_dim_table(snap['constants'])
    assert len(table) == len(snap['constants'])
    for name, row in table.items():
        assert row['unit'] == snap['constants'][name]['unit']
        assert row['dimension']
        # roundtrip: si_value / scale == value within 1e-12
        dim, scale = de.parse_unit(row['unit'])
        back = row['si_value'] / scale
        assert abs(back - row['value']) / max(abs(row['value']), 1e-300) <= 1e-12
        # dimension string roundtrip
        assert de.parse_dimension(row['dimension']) == dim
    # spot-check known dimensions
    assert table['standard_gravity']['dimension'] == 'L*T^-2'
    assert table['seawater_density']['dimension'] == 'M*L^-3'
    assert table['kinematic_viscosity']['dimension'] == 'L^2*T^-1'
    assert table['stefan_boltzmann_constant']['dimension'] == 'M*T^-3*K^-4'
    assert table['knot_to_ms']['si_value'] == pytest.approx(1852.0 / 3600.0)


def test_c6_nautical_units():
    assert de.parse_unit('kn')[1] == pytest.approx(1852.0 / 3600.0)
    assert de.parse_unit('kgf')[1] == pytest.approx(9.80665)
    assert de.parse_unit('deg')[1] == pytest.approx(3.141592653589793 / 180.0)
    assert de.parse_unit('mol')[0] == (0, 0, 0, 0, 0, 1, 0)
    assert de.parse_unit('mm')[1] == pytest.approx(1e-3)
    assert de.parse_unit('1/mol')[0] == (0, 0, 0, 0, 0, -1, 0)


# --------------------------- C7: CI gate baseline ----------------------------

def test_c7_ci_gate_baseline(tmp_path):
    snap = _load_json()
    constants = snap['constants']
    good_dir = tmp_path / 'only_good'
    good_dir.mkdir()
    (good_dir / 'good.py').write_text('G = 9.80665\nRHO_SEA = 1025.0\n')
    bad_dir = tmp_path / 'with_bad'
    bad_dir.mkdir()
    (bad_dir / 'bad.py').write_text('ICE_DENSITY = 910.0\n')  # HIGH DRIFT vs 917.0

    # baseline built from the good dir with the same repo label the gate uses
    known = mrs.scan_file(good_dir / 'good.py', constants, 'scan', good_dir)
    baseline = {'schema_version': '1.0',
                'keys': sorted(mrs._entry_key(h) for h in known)}
    bpath = tmp_path / 'baseline.json'
    bpath.write_text(json.dumps(baseline))

    import physics_constants.ci_gate as gate
    # scan only the good dir -> 0 new -> pass
    assert gate.gate_baseline(bpath, [str(good_dir)], constants) == 0
    # scan the bad dir too -> 1 new -> fail
    assert gate.gate_baseline(bpath, [str(bad_dir)], constants) == 1


def test_c7_ci_gate_strict_mode(tmp_path):
    snap = _load_json()
    constants = snap['constants']
    f = tmp_path / 'f.py'
    f.write_text('G = 9.80665\n')
    import physics_constants.ci_gate as gate
    assert gate.gate_strict([str(tmp_path)], constants) == 0
    f.write_text('G = 9.75\n')  # rel 5.8e-3 -> DRIFT (inside 1% window)
    assert gate.gate_strict([str(tmp_path)], constants) == 1


# --------------------- C8: multi-repo scan on fixture ------------------------

def test_c8_multi_repo_scan_fixture(tmp_path):
    import yaml
    # repos sit directly under work_root (like /root/tp-agent/work/m<id>)
    repo_a = tmp_path / 'TensorFVM'
    repo_b = tmp_path / 'TensorLBM'
    (repo_a / 'src').mkdir(parents=True)
    (repo_b / 'src').mkdir(parents=True)
    (repo_a / 'src' / 'ok.py').write_text('NU = 1e-06\nG = 9.80665\n')
    (repo_b / 'src' / 'drift.py').write_text('ICE_DENSITY = 910.0\n')
    # real git repos so resolve_worktrees can attribute remotes
    for repo, name in ((repo_a, 'TensorFVM'), (repo_b, 'TensorLBM')):
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        subprocess.run(['git', '-C', str(repo), 'remote', 'add', 'origin',
                        f'https://github.com/cxs503/{name}.git'], check=True)

    manifest = {'repos': {'TensorFVM': {}, 'TensorLBM': {}}, 'work_root': str(tmp_path)}
    ledger = mrs.run_scan(manifest, str(tmp_path), tmp_path / 'ledger.json',
                          tmp_path / 'baseline.json')
    assert sorted(ledger['repos_scanned']) == ['TensorFVM', 'TensorLBM']
    assert ledger['repos_missing'] == []
    entries = ledger['entries']
    grades = {(h['repo'], h['context_name']): h['grade'] for h in entries}
    assert grades[('TensorFVM', 'NU')] == 'CONSISTENT'
    assert grades[('TensorFVM', 'G')] == 'CONSISTENT'
    assert grades[('TensorLBM', 'ICE_DENSITY')] == 'DRIFT'
    drift = [h for h in entries if h['context_name'] == 'ICE_DENSITY'][0]
    assert drift['confidence'] == 'HIGH'
    assert drift['relative_deviation'] == pytest.approx(7.0 / 917.0, rel=1e-6)
    # baseline written with the same keys
    base = json.loads((tmp_path / 'baseline.json').read_text())
    assert len(base['keys']) == len(entries)


# ------------------------- committed ledger sanity ----------------------------

def test_committed_ledger_shape():
    p = BASE / 'artifacts' / 'constant_ssot' / 'drift_ledger.json'
    if not p.exists():
        pytest.skip('ledger not generated in this checkout')
    led = json.loads(p.read_text(encoding='utf-8'))
    assert len(led['repos_scanned']) == 12
    assert led['repos_missing'] == []
    assert led['ssot_file_sha256'] == _load_json()['file_sha256']
    t = led['totals']
    assert t['n_entries'] == len(led['entries'])
    assert sum(t['by_grade'].values()) == t['n_entries']
    for h in led['entries']:
        for field in ('repo', 'file', 'line', 'literal', 'nearest_entry',
                      'nearest_symbol', 'relative_deviation', 'grade',
                      'confidence'):
            assert field in h
        assert h['relative_deviation'] < 1e-2, 'detection window violated'
        if h['grade'] == 'CONSISTENT':
            assert h['relative_deviation'] <= 1e-12
        elif h['grade'] == 'APPROXIMATE':
            assert 1e-12 < h['relative_deviation'] < 1e-3
        else:
            assert h['relative_deviation'] >= 1e-3
