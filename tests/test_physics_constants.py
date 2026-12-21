import pytest
import yaml
import json
import os
import sys
import tempfile
import shutil
from pathlib import Path

# Add tools to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
from physics_constants.generate import generate_constants
from physics_constants.scan_drift import scan_file, load_ssoT

# Paths
BASE_DIR = Path(__file__).parent.parent
YAML_PATH = BASE_DIR / 'tools' / 'physics_constants' / 'constants.yaml'
JSON_PATH = BASE_DIR / 'tools' / 'physics_constants' / 'constants.json'
PY_PATH = BASE_DIR / 'tools' / 'physics_constants' / 'constants.py'

@pytest.fixture
def ssot_data():
    with open(YAML_PATH, 'r') as f:
        return yaml.safe_load(f.read())

@pytest.fixture
def constants(ssot_data):
    return ssot_data['constants']

def test_yaml_exists():
    assert YAML_PATH.exists(), "YAML SSOT file not found"

def test_yaml_valid():
    with open(YAML_PATH, 'r') as f:
        data = yaml.safe_load(f.read())
    assert 'constants' in data, "YAML must contain 'constants' key"
    assert len(data['constants']) > 0, "YAML must contain at least one constant"

def test_generate_creates_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_yaml = os.path.join(tmpdir, 'constants.yaml')
        tmp_py = os.path.join(tmpdir, 'constants.py')
        tmp_json = os.path.join(tmpdir, 'constants.json')
        
        shutil.copy(YAML_PATH, tmp_yaml)
        generate_constants(tmp_yaml, tmp_py, tmp_json)
        
        assert os.path.exists(tmp_py), "Python module not generated"
        assert os.path.exists(tmp_json), "JSON snapshot not generated"

def test_json_contains_sha256():
    with open(JSON_PATH, 'r') as f:
        data = json.load(f)
    assert 'sha256' in data, "JSON must contain 'sha256' key"
    assert len(data['sha256']) == 64, "SHA256 must be 64 characters"

def test_constants_have_required_fields():
    with open(YAML_PATH, 'r') as f:
        data = yaml.safe_load(f.read())
    
    required_fields = ['symbol', 'value', 'unit', 'uncertainty', 'source', 'sha256']
    for name, const in data['constants'].items():
        for field in required_fields:
            assert field in const, f"Constant '{name}' missing field '{field}'"

def test_scan_detects_drift():
    # Create a test file with a drifted constant (9.81 vs 9.80665 is ~0.03% diff, which is APPROXIMATE)
    # Let's use a bigger drift: 10.0 vs 9.80665 is ~2% diff, which is DRIFT
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write('x = 10.0  # standard gravity is 9.80665\n')
        f.flush()
        
        constants, _ = load_ssoT(YAML_PATH, JSON_PATH)
        drifts = scan_file(f.name, constants)
        
        assert len(drifts) > 0, "Drift scanner should detect drift"
        assert drifts[0]['constant'] == 'standard_gravity', "Should detect standard_gravity drift"
        assert drifts[0]['status'] == 'DRIFT', "10.0 vs 9.80665 should be DRIFT"
        
        os.unlink(f.name)

def test_scan_no_drift():
    # Create a test file with exact constant
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write('x = 9.80665  # exact standard gravity\n')
        f.flush()
        
        constants, _ = load_ssoT(YAML_PATH, JSON_PATH)
        drifts = scan_file(f.name, constants)
        
        # Should not detect drift for exact match
        assert len(drifts) == 0, "Scanner should not detect drift for exact match"
        
        os.unlink(f.name)

def test_dimensional_export():
    with open(JSON_PATH, 'r') as f:
        data = json.load(f)
    
    # Check that units are present for dimensional typing
    for name, const in data['constants'].items():
        assert 'unit' in const, f"Constant '{name}' missing unit for dimensional typing"
