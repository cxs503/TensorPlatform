#!/usr/bin/env python3
"""m28999 报告发布：登录 + POST /tensor/reports（载荷 <250KB）。"""
import json
import os
import urllib.request

base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1").rstrip("/")
user = os.environ.get("TENSOR_AGENT_USER", "")
pwd = os.environ.get("TENSOR_AGENT_PASS", "")


def post(path, payload, token=None):
    req = urllib.request.Request(
        base + path, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {token}"} if token else {})},
        method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read().decode("utf-8")
        return r.status, b


st, body = post("/auth/login", {"username": user, "password": pwd})
doc = json.loads(body)
body_show = body[:400]
token = doc.get("access_token") or doc.get("token")
if not token:
    print("LOGIN_FAILED", st, body_show)
    raise SystemExit(1)
rep = json.load(open("/tmp/report_m28999.json", encoding="utf-8"))
st2, body2 = post("/tensor/reports", rep, token)
print("REPORT_POSTED", st2, body2[:400])
