#!/usr/bin/env python3
"""
AST-based drift scanner for physical constants.
Scans Python files for hardcoded floats and compares against SSOT.
"""
import ast
import sys
import os
import yaml
import json
import hashlib
from pathlib import Path
import math

# Load SSOT (m34607 digest scheme: file_sha256 = sha256 of the YAML text
# with the file_sha256 slot emptied; per-entry sha256 = entry digest).
def load_ssoT(yaml_path, json_path):
    with open(yaml_path, 'r', encoding='utf-8') as f:
        content = f.read()
    yaml_data = yaml.safe_load(content)
    with open(json_path, 'r', encoding='utf-8') as f:
        json_data = json.load(f)
    constants = yaml_data['constants']
    if not isinstance(constants, dict) or not constants:
        raise ValueError('SSOT constants must be a nonempty mapping')
    if 'file_sha256' in yaml_data:
        # m34607 scheme: file_sha256 = sha256(YAML text with slot emptied)
        from .generate import yaml_file_digest
        digest = yaml_file_digest(content)
        if yaml_data.get('file_sha256') != digest:
            raise ValueError('SSOT YAML file_sha256 digest mismatch')
        if json_data.get('file_sha256') != digest:
            raise ValueError('SSOT YAML/JSON digest mismatch')
        if json_data.get('constants') != constants:
            raise ValueError('SSOT YAML/JSON constants mismatch')
    else:
        # legacy m34252 scheme: sha256 = sha256(YAML text); per-entry
        # sha256 = file digest (kept for backward compatibility)
        digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
        if json_data.get('sha256') != digest:
            raise ValueError('SSOT YAML/JSON digest mismatch')
        expected = {name: {**const, 'sha256': digest}
                    for name, const in constants.items()}
        if json_data.get('constants') != expected:
            raise ValueError('SSOT YAML/JSON constants mismatch')
    return constants, digest

# Extract float literals from AST
class FloatLiteralVisitor(ast.NodeVisitor):
    def __init__(self):
        self.floats = []

    def visit_Constant(self, node):
        if isinstance(node.value, float):
            self.floats.append((node.lineno, node.value))
        self.generic_visit(node)

def scan_file(filepath, constants, threshold=1e-3):
    with open(filepath, 'r') as f:
        try:
            tree = ast.parse(f.read())
        except SyntaxError:
            return []

    visitor = FloatLiteralVisitor()
    visitor.visit(tree)

    drifts = []
    for lineno, value in visitor.floats:
        # Skip very small or very large values that are unlikely to be physical constants
        if abs(value) < 1e-10 or abs(value) > 1e20:
            continue

        # Check against all constants
        for name, const in constants.items():
            const_value = const['value']
            if const_value == 0:
                continue

            # Check for exact match first (within floating point precision)
            if math.isclose(value, const_value, rel_tol=1e-12):
                continue  # Skip exact matches

            relative_diff = abs(value - const_value) / abs(const_value)

            # Detect any float that is close to a constant (within 5% threshold)
            if relative_diff < 0.05:  # 5% threshold for detection
                drifts.append({
                    'file': str(filepath),
                    'line': lineno,
                    'literal': value,
                    'constant': name,
                    'symbol': const['symbol'],
                    'relative_diff': relative_diff,
                    'status': 'CONSISTENT' if relative_diff < 1e-12 else 'APPROXIMATE' if relative_diff < 1e-3 else 'DRIFT'
                })

    return drifts

def scan_directory(directory, constants, threshold=1e-3):
    drifts = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                drifts.extend(scan_file(filepath, constants, threshold))
    return drifts

if __name__ == '__main__':
    yaml_path = sys.argv[1] if len(sys.argv) > 1 else 'tools/physics_constants/constants.yaml'
    json_path = sys.argv[2] if len(sys.argv) > 2 else 'tools/physics_constants/constants.json'
    scan_dir = sys.argv[3] if len(sys.argv) > 3 else '.'

    constants, sha256 = load_ssoT(yaml_path, json_path)
    drifts = scan_directory(scan_dir, constants)

    print(f"Scanned {scan_dir}")
    print(f"Found {len(drifts)} potential drifts")
    for d in drifts:
        print(f"  {d['file']}:{d['line']} - {d['literal']} vs {d['symbol']} ({d['constant']}): {d['relative_diff']:.2e} [{d['status']}]")
