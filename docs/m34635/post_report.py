#!/usr/bin/env python3
"""Post the m34635 paper-level report to the Tensor API.

Builds /tmp/report_m34635.json from docs/m34635/REPORT.md + figures (base64),
logs in with the agent credentials, and POSTs to /tensor/reports.
"""

import base64
import json
import os
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
api_base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
user = os.environ.get("TENSOR_AGENT_USER", "")
pw = os.environ.get("TENSOR_AGENT_PASS", "")

# ---- build payload ----------------------------------------------------------
markdown = (HERE / "REPORT.md").read_text(encoding="utf-8")
results = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
verdict = json.loads((HERE / "verdict.json").read_text(encoding="utf-8"))

figures = []
for name, caption in [
    ("fig1_field_map.png", "图 1：lattice→volume 场交换云图（源场 / 交换后目标场 / 差图）"),
    ("fig2_conservation.png", "图 2：三条交换 × 两场的守恒误差（对数轴）与 1% 门限"),
    ("fig3_contract.png", "图 3：每条交换源端 / 目标端契约校验裁决"),
]:
    png = (HERE / "figures" / name).read_bytes()
    figures.append(
        {
            "name": name,
            "caption": caption,
            "png_base64": base64.b64encode(png).decode("ascii"),
        }
    )

m = results["metrics"]
payload = {
    "title": "跨求解器场交换契约验证（m34635 / p9051w2-n02）：契约通过率 100%，守恒误差 4.1e-14",
    "summary": (
        f"建立跨求解器场交换契约验证框架（接口=网格/场量/边界条件 + 契约校验器 + 保守交换引擎），"
        f"对 3 种离散族求解器（box 细 / box 粗 / 凸多边形）的 3 条场交换做机器验收："
        f"契约校验通过率 {m['contract_pass_rate']:.0%}（3/3），最大守恒误差 {m['max_conservation_error']:.3e}"
        f"（无量纲，门限 1%）。总体判定 {verdict['overall']}。26 例 pytest 全过。"
    ),
    "scenario_key": "p9051w2-n02",
    "mission_id": 34635,
    "tags": ["cross-solver", "field-exchange", "contract", "conservation", "m34635"],
    "markdown": markdown,
    "figures": figures,
}

out = Path("/tmp/report_m34635.json")
out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
print(f"payload written: {out} ({out.stat().st_size} bytes)")

# ---- auth -------------------------------------------------------------------
token = None
for url in [
    f"{api_base}/auth/login",
    f"{api_base}/tensor/auth/login",
    f"{api_base}/auth/token",
]:
    try:
        data = json.dumps({"username": user, "password": pw}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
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

# ---- post -------------------------------------------------------------------
for url in [f"{api_base}/tensor/reports"]:
    try:
        data = json.dumps(payload, ensure_ascii=False).encode()
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode()
            print(f"POST {url} -> {resp.status}")
            print(body[:400])
            break
    except Exception as e:  # noqa: BLE001
        print(f"post fail {url}: {e}")
        raise SystemExit(1)
