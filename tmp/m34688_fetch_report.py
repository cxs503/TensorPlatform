#!/usr/bin/env python3
"""Fetch previous-attempt report for mission 34688 (read-only)."""
import json
import os
import urllib.request

base = os.environ["TENSOR_API_BASE"]
user = os.environ["TENSOR_AGENT_USER"]
pw = os.environ["TENSOR_AGENT_PASS"]

def post(path, payload):
    req = urllib.request.Request(
        base + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def get(path, tok):
    req = urllib.request.Request(base + path, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

tok = ""
for ep in ("/api/v1/auth/login", "/auth/login", "/tensor/auth/login"):
    try:
        tok = post(ep, {"username": user, "password": pw}).get("token", "")
        if tok:
            print("login ok via", ep, "len", len(tok))
            break
    except Exception as e:
        print("ERR", ep, e)
open("/tmp/m34688_tok.txt", "w").write(tok)

for path in ("/api/v1/tensor/reports?mission_id=34688",
             "/tensor/reports?mission_id=34688"):
    try:
        data = get(path, tok)
        print("==", path)
        print(json.dumps(data, ensure_ascii=False)[:5000])
        break
    except Exception as e:
        print("ERR", path, e)
