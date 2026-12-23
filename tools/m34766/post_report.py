"""Post the P219-N06 report to the tensor reports API (token from /tmp/tok or login)."""
import json
import os
import urllib.request
import urllib.error

API = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
PAYLOAD = "/tmp/report_m34766.json"


def _login() -> str:
    user = os.environ.get("TENSOR_AGENT_USER", "")
    pw = os.environ.get("TENSOR_AGENT_PASS", "")
    body = json.dumps({"username": user, "password": pw}).encode()
    req = urllib.request.Request(
        API + "/auth/login", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    return data.get("access_token") or data.get("token") or ""


def _token() -> str:
    try:
        return _login()
    except Exception:
        pass
    for p in ("/tmp/tok", "/tmp/m34766_token.txt"):
        try:
            t = open(p).read().strip()
            if t:
                return t
        except OSError:
            pass
    return _login()


def main() -> None:
    payload = json.load(open(PAYLOAD, encoding="utf-8"))
    tok = _token()
    req = urllib.request.Request(
        API + "/tensor/reports",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            print("posted:", r.status, r.read().decode()[:500])
    except urllib.error.HTTPError as exc:
        print("HTTP", exc.code, exc.read().decode()[:800])
        raise


if __name__ == "__main__":
    main()
