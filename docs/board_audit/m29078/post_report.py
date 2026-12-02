#!/usr/bin/env python3
"""m29078 报告发布：登录 + POST /tensor/reports（交差核验 m8637 报告）。"""
import json
import os
import urllib.request

base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1").rstrip("/")
user = os.environ.get("TENSOR_AGENT_USER", "eco_admin")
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
token = doc.get("access_token") or doc.get("token")
if not token:
    print("LOGIN_FAILED", st, body[:400])
    raise SystemExit(1)
print("LOGIN_OK", st)

md = open("/root/tp-agent/work/m29078/docs/board_audit/m29078/AUDIT_REPORT.md", encoding="utf-8").read()
rep = {
    "title": "交差核验 m8637（FEAT-OSS-PLAYBOOK）：三件套取证 + 判级 L3（系统集成）",
    "summary": (
        "board-audit m29078 核验 m8637（OSS→知识→开发改进五步正典，TensorPlatform，PR#831 已并）："
        "三件套全部真存在——run_artifacts（git a75a00da7 取回 metrics_2026-11-09.json/doc_claims_check.txt 13/13）、"
        "repro_cmd 四条全实测可跑（pytest 9 passed / machine_blocks 190 块 / playbook_metrics 四门限 / plot PNG）、"
        "报告六段齐全（tensor_reports id=9945）；基准裁判 tensor_benchmark_cases 对 FEAT-OSS-PLAYBOOK 0 行（L4 缺位）；"
        "机器块校验器被下游 SPH 域单 m8684 真实 import（lammps_sph_multiphase_report.py:29）→ 判 L3。"
        "anchored_ratio 门限 0.1122<0.50 为诚实 FAIL（设计意图）。落表 tensor_maturity_verdicts id=976。"
    ),
    "scenario_key": "oss-playbook-audit",
    "mission_id": 29078,
    "tags": ["board-audit", "cross-audit", "FEAT-OSS-PLAYBOOK", "maturity-verdict"],
    "markdown": md,
    "figures": [],
}
st2, body2 = post("/tensor/reports", rep, token)
print("REPORT_POSTED", st2, body2[:600])
