"""Post the m34687 report (unique temp file name; per bootstrap trap 2026-11-07)."""
import base64
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "m34687"
api_base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
user = os.environ.get("TENSOR_AGENT_USER", "")
pw = os.environ.get("TENSOR_AGENT_PASS", "")

req = urllib.request.Request(
    f"{api_base}/auth/login",
    data=json.dumps({"username": user, "password": pw}).encode(),
    headers={"Content-Type": "application/json"},
)
tok = json.load(urllib.request.urlopen(req, timeout=6)).get("access_token")
assert tok, "no token"

figures = []
for name, caption in [
    ("fig1_triangle.png", "一致性三角：三探针（WORLD 行 / health / 战役聚合）× 三规则（R1 日期-心跳、R2 断言-聚合、R3 台账 sha256）+ 陷阱降级通道"),
    ("fig2_drift_timeline.png", "真实运行 R1 漂移时间线：WORLD ts 2026-12-23 02:49:58 vs DB 心跳 2027-02-08 18:53:57（缺口 1144.07 h > 24 h 阈值）；根因=plan 9289 六个未来日期节点行"),
    ("fig3_trap_audit.png", "陷阱审计：合成 5/5（2 探测通过→STALE，3 失败→VALID）；真实 bootstrap 16 条全部 PROBE_MISSING（未注册探测=审计缺口，不降级）"),
    ("fig4_injection_matrix.png", "注入实验矩阵：基线 0 条、三类单注入各恰 1 条（recall 3/3、FP 0）；真实运行 attempt1 因共享 token 文件 401 判输入错误，attempt2 为验收运行"),
]:
    b64 = base64.b64encode((DOCS / name).read_bytes()).decode()
    figures.append({"name": name, "caption": caption, "png_base64": b64})

payload = {
    "title": "冷启动包三方一致性：WORLD行×dispatcher心跳×战役实时态漂移检测+陷阱条目降级审计 (P34153W3-N06, m34687)",
    "summary": "新模块 tools/bootstrap_consistency：三方探针(WORLD行解析/GET health/战役聚合只读GET)+三角规则R1/R2a/R2b/R3+陷阱消解探测降级(VALID→STALE,append-only)。判据(a)注入recall 3/3、FP 0；(b)真实运行1条真实漂移(R1,1144h,根因=plan 9289未来日期行)工件sha256已录；(c)陷阱5/5；(d)域词0命中；(e)prereg先冻结。pytest 19 passed。",
    "scenario_key": "p34153w3-n06-bootstrap-triangulation",
    "mission_id": 34687,
    "tags": ["bootstrap-consistency", "drift-detection", "trap-audit", "zero-domain", "read-only-audit"],
    "markdown": (DOCS / "REPORT.md").read_text(encoding="utf-8"),
    "figures": figures,
}
body = json.dumps(payload, ensure_ascii=False).encode()
print("payload bytes:", len(body))
req = urllib.request.Request(
    f"{api_base}/tensor/reports", data=body,
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
)
with urllib.request.urlopen(req, timeout=30) as resp:
    d = json.loads(resp.read())
    print("posted report id:", d.get("id"), "status:", d.get("status"))
