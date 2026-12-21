#!/usr/bin/env python3
"""
CI Gate: Check for unregistered physical constants.
Exits with error if any unregistered constants are found.
"""
import sys
import os
import yaml
import json
import subprocess

def check_unregistered_constants(yaml_path, json_path, scan_dirs):
    # Load SSOT
    with open(yaml_path, 'r') as f:
        yaml_data = yaml.safe_load(f.read())
    
    with open(json_path, 'r') as f:
        json_data = json.load(f)
    
    constants = yaml_data['constants']
    
    # Run drift scanner on each directory
    unregistered = []
    for scan_dir in scan_dirs:
        if not os.path.exists(scan_dir):
            continue
        
        # Import scanner
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
        from physics_constants.scan_drift import scan_directory
        
        drifts = scan_directory(scan_dir, constants)
        
        for d in drifts:
            if d['status'] == 'DRIFT':
                unregistered.append(d)
    
    if unregistered:
        print(f"Found {len(unregistered)} unregistered constants:")
        for d in unregistered:
            print(f"  {d['file']}:{d['line']} - {d['literal']} vs {d['symbol']} ({d['constant']}): {d['relative_diff']:.2e} [{d['status']}]")
        sys.exit(1)
    else:
        print("No unregistered constants found.")
        sys.exit(0)

if __name__ == '__main__':
    yaml_path = sys.argv[1] if len(sys.argv) > 1 else 'tools/physics_constants/constants.yaml'
    json_path = sys.argv[2] if len(sys.argv) > 2 else 'tools/physics_constants/constants.json'
    scan_dirs = sys.argv[3:] if len(sys.argv) > 3 else ['.', 'tools', 'src', 'tests']
    
    check_unregistered_constants(yaml_path, json_path, scan_dirs)
