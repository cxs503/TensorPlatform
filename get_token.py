import json
import urllib.request
import urllib.error

url = "http://127.0.0.1:8010/api/v1/auth/login"
data = json.dumps({"username": "eco_admin", "password": "EcoTest!2026pass"}).encode("utf-8")
req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
        print("Response:", json.dumps(result, indent=2))
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code, e.read().decode())
except Exception as e:
    print("Error:", e)
