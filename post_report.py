import json
import urllib.request
import urllib.error

# Get token
url = "http://127.0.0.1:8010/api/v1/auth/login"
data = json.dumps({"username": "eco_admin", "password": "EcoTest!2026pass"}).encode("utf-8")
req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req) as resp:
    result = json.loads(resp.read())
    token = result["access_token"]

# Post report
report_url = "http://127.0.0.1:8010/api/v1/tensor/reports"
with open("/root/tp-agent/work/m34652/report.json", "r") as f:
    report_data = json.load(f)

req = urllib.request.Request(
    report_url,
    data=json.dumps(report_data).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }
)
try:
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
        print("Report posted successfully!")
        print("Response:", json.dumps(result, indent=2))
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code, e.read().decode())
except Exception as e:
    print("Error:", e)
