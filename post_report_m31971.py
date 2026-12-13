#!/usr/bin/env python3
"""Post the m31971 (ADNUM-SDAA-OPT-01 phase1 C12/C14) report."""
import json, os, sys, urllib.request

api_base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
user = os.environ.get("TENSOR_AGENT_USER", "eco_admin")
passwd = os.environ.get("TENSOR_AGENT_PASS", "")

login_data = json.dumps({"username": user, "password": passwd}).encode()
req = urllib.request.Request(f"{api_base}/auth/login", data=login_data,
                             headers={"Content-Type": "application/json"})
try:
    resp = urllib.request.urlopen(req, timeout=10)
    token = json.loads(resp.read())["access_token"]
    print("Login successful", file=sys.stderr)
except Exception as e:
    print(f"Login failed: {e}", file=sys.stderr)
    sys.exit(1)

with open("/tmp/report.json") as f:
    report = json.load(f)

body = json.dumps(report, ensure_ascii=False).encode()
req2 = urllib.request.Request(f"{api_base}/tensor/reports", data=body,
                              headers={"Content-Type": "application/json",
                                       "Authorization": f"Bearer {token}"})
try:
    resp2 = urllib.request.urlopen(req2, timeout=30)
    result = json.loads(resp2.read())
    print(f"Report posted successfully: id={result.get('id', 'N/A')} "
          f"title={result.get('title', '')[:60]}")
except Exception as e:
    print(f"Post failed: {e}", file=sys.stderr)
    if hasattr(e, 'read'):
        print(e.read().decode(), file=sys.stderr)
    sys.exit(1)
