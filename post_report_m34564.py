"""Post the m34564 report to the Tensor API (token via auth, then /tensor/reports)."""
import json
import os
import sys
import urllib.request
from pathlib import Path

api_base = os.environ.get("TENSOR_API_BASE", "http://localhost:8010")
user = os.environ.get("TENSOR_AGENT_USER", "")
pw = os.environ.get("TENSOR_AGENT_PASS", "")

auth_endpoints = [
    f"{api_base}/api/v1/auth/login",
    f"{api_base}/auth/login",
    f"{api_base}/api/v1/auth/token",
    f"{api_base}/tensor/auth/login",
]
token = None
for url in auth_endpoints:
    try:
        data = json.dumps({"username": user, "password": pw}).encode()
        req = urllib.request.Request(url, data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            d = json.loads(resp.read())
            token = d.get("access_token") or d.get("token")
            if token:
                print(f"token from {url}: {token[:16]}...")
                break
    except Exception as e:  # noqa: BLE001
        print(f"auth fail {url}: {e}")
if not token:
    raise SystemExit("no auth endpoint worked")

payload = json.loads(Path("/tmp/report_m34564.json").read_text(encoding="utf-8"))
report_endpoints = [
    f"{api_base}/api/v1/tensor/reports",
    f"{api_base}/tensor/reports",
]
for url in report_endpoints:
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            print(f"POSTED {url} id={result.get('id', result)}")
            sys.exit(0)
    except Exception as e:  # noqa: BLE001
        print(f"report fail {url}: {e}")
raise SystemExit("no report endpoint worked")
