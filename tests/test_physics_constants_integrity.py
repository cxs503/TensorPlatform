import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from physics_constants.scan_drift import load_ssoT

@pytest.fixture
def assets(tmp_path):
    y = tmp_path / 'constants.yaml'
    j = tmp_path / 'constants.json'
    source = {'constants': {'standard_gravity': {'value': 9.80665, 'symbol': 'g', 'unit': 'm/s^2', 'sha256': 'placeholder'}}}
    y.write_text(yaml.safe_dump(source), encoding='utf-8')
    digest = hashlib.sha256(y.read_text(encoding='utf-8').encode('utf-8')).hexdigest()
    j.write_text(json.dumps({'sha256': digest, 'constants': {n: {**c, 'sha256': digest} for n,c in source['constants'].items()}}))
    root = tmp_path / 'src'
    root.mkdir()
    (root / 'case.py').write_text('g = 9.80665\n')
    return y,j,root,digest

def gate(y,j,*roots):
    return subprocess.run([sys.executable,str(TOOLS/'physics_constants/ci_gate.py'),str(y),str(j),*map(str,roots)],capture_output=True,text=True)

def test_valid(assets):
    y,j,root,digest = assets
    assert load_ssoT(y,j)[1] == digest
    assert gate(y,j,root).returncode == 0

def test_changed_yaml(assets):
    y,j,root,_ = assets
    y.write_text(y.read_text()+'\n# changed\n')
    with pytest.raises(ValueError,match='digest mismatch'):
        load_ssoT(y,j)
    assert gate(y,j,root).returncode != 0

@pytest.mark.parametrize('field,value',[('value',10.0),('unit','kg'),('sha256','bad')])
def test_changed_snapshot(assets,field,value):
    y,j,root,_ = assets
    data = json.loads(j.read_text()); data['constants']['standard_gravity'][field] = value
    j.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='constants mismatch'):
        load_ssoT(y,j)
    assert gate(y,j,root).returncode != 0

def test_missing_root(assets):
    y,j,root,_ = assets
    assert gate(y,j,root,root/'missing').returncode != 0

def test_file_root(assets):
    y,j,root,_ = assets
    assert gate(y,j,root/'case.py').returncode != 0

def test_existing_drift_still_fails(assets):
    y,j,root,_ = assets
    # 9.9 vs 9.80665: rel 9.5e-3 -> DRIFT, inside the spec'd <1% detection
    # window (m34607: the window is 1%, so 10.0 at 1.97% is out of scope).
    (root/'case.py').write_text('g = 9.9\n')
    assert gate(y,j,root).returncode == 1
