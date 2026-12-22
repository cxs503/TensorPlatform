#!/usr/bin/env python3
"""Post report to TensorPlatform API."""
import json
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

# Try to get token from auth endpoint
try:
    import urllib.request
    import urllib.error
    
    api_base = os.environ.get('TENSOR_API_BASE', 'http://localhost:8010')
    user = os.environ.get('TENSOR_AGENT_USER', 'eco')
    password = os.environ.get('TENSOR_AGENT_PASS', 'password')
    
    # Get token - try different auth endpoints
    auth_endpoints = [
        f"{api_base}/api/v1/auth/login",
        f"{api_base}/auth/login",
        f"{api_base}/api/v1/auth/token",
    ]
    
    token = None
    for auth_url in auth_endpoints:
        try:
            auth_data = json.dumps({
                'username': user,
                'password': password
            }).encode()
            
            req = urllib.request.Request(auth_url, data=auth_data, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                token = json.loads(resp.read())['access_token']
            print(f"Token obtained from {auth_url}: {token[:20]}...")
            break
        except Exception as e:
            print(f"Failed {auth_url}: {e}")
            continue
    
    if not token:
        raise Exception("No auth endpoint worked")
    
    # Post report - try different report endpoints
    report_endpoints = [
        f"{api_base}/api/v1/tensor/reports",
        f"{api_base}/tensor/reports",
    ]
    
    report_path = Path(__file__).resolve().parent / "docs" / "m34445" / "report.json"
    
    with open(report_path) as f:
        report = json.load(f)
    
    for report_url in report_endpoints:
        try:
            req2 = urllib.request.Request(report_url, 
                data=json.dumps(report).encode(), 
                headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req2, timeout=10) as resp:
                result = json.loads(resp.read())
                print(f"Report posted successfully from {report_url}: id={result.get('id', 'unknown')}")
                sys.exit(0)
        except Exception as e:
            print(f"Failed {report_url}: {e}")
            continue
            
    raise Exception("No report endpoint worked")
        
except Exception as e:
    print(f"Error posting report: {e}")
    print("Falling back to local save only.")
    # Save report locally as fallback
    report_path = Path(__file__).resolve().parent / "docs" / "m34445" / "report.json"
    print(f"Report saved to: {report_path}")
