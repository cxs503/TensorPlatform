#!/usr/bin/env python3
"""
Generate Python constants module and JSON snapshot from YAML SSOT.
"""
import yaml
import json
import hashlib
import sys
import os
from datetime import datetime

def generate_constants(yaml_path, py_path, json_path):
    with open(yaml_path, 'r') as f:
        content = f.read()
    
    # Compute SHA256 of the YAML content
    sha256_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    data = yaml.safe_load(content)
    constants = data['constants']
    
    # Update SHA256 in data
    for name, const in constants.items():
        const['sha256'] = sha256_hash
    
    # Generate Python module
    py_content = f'''"""
Auto-generated physical constants module.
Source: {yaml_path}
SHA256: {sha256_hash}
Generated at: {datetime.now().isoformat()}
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
CONSTANTS = {{}}

'''
    
    for name, const in constants.items():
        py_content += f'''
{const['symbol'].replace('*', '_').replace('^', '_').replace('/', '_').replace('-', '_')} = PhysicalConstant(
    name="{name}",
    symbol="{const['symbol']}",
    value={const['value']},
    unit="{const['unit']}",
    uncertainty={const['uncertainty']},
    source="{const['source']}"
)
CONSTANTS["{name}"] = {const['symbol'].replace('*', '_').replace('^', '_').replace('/', '_').replace('-', '_')}
'''
    
    with open(py_path, 'w') as f:
        f.write(py_content)
    
    # Generate JSON snapshot
    json_data = {
        "sha256": sha256_hash,
        "generated_at": datetime.now().isoformat(),
        "constants": constants
    }
    
    with open(json_path, 'w') as f:
        json.dump(json_data, f, indent=2)
    
    print(f"Generated {py_path} and {json_path}")
    print(f"SHA256: {sha256_hash}")

if __name__ == '__main__':
    yaml_path = sys.argv[1] if len(sys.argv) > 1 else 'tools/physics_constants/constants.yaml'
    py_path = sys.argv[2] if len(sys.argv) > 2 else 'tools/physics_constants/constants.py'
    json_path = sys.argv[3] if len(sys.argv) > 3 else 'tools/physics_constants/constants.json'
    
    generate_constants(yaml_path, py_path, json_path)
