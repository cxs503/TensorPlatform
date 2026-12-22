#!/usr/bin/env python3
import json
import urllib.request
import urllib.error
import os

# Get token
auth_url = f"{os.environ['TENSOR_API_BASE']}/auth/login"
auth_data = json.dumps({
    'username': os.environ['TENSOR_AGENT_USER'],
    'password': os.environ['TENSOR_AGENT_PASS']
}).encode()

req = urllib.request.Request(auth_url, data=auth_data, headers={'Content-Type': 'application/json'})
try:
    with urllib.request.urlopen(req) as resp:
        token = json.loads(resp.read())['access_token']
    print(f"Token obtained: {token[:20]}...")
except Exception as e:
    print(f"Auth error: {e}")
    exit(1)

# Post report
report_url = f"{os.environ['TENSOR_API_BASE']}/tensor/reports"
with open('/tmp/report.json') as f:
    report = json.load(f)

req2 = urllib.request.Request(report_url, 
    data=json.dumps(report).encode(), 
    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
try:
    with urllib.request.urlopen(req2) as resp:
        result = json.loads(resp.read())
        print(f"Report posted successfully: id={result.get('id', 'unknown')}")
except urllib.error.HTTPError as e:
    print(f"HTTP Error: {e.code} {e.read().decode()}")
except Exception as e:
    print(f"Error: {e}")
