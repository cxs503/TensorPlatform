#!/usr/bin/env python3
"""Build + post the m32110 (ADNUM-SDAA-F1-C19-C20-R2) paper-grade report."""
import base64
import json
import os
import sys
import urllib.request

ROOT = "/root/tp-agent/work/m32110"
api_base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
user = os.environ.get("TENSOR_AGENT_USER", "eco_admin")
passwd = os.environ.get("TENSOR_AGENT_PASS", "")


def b64(p):
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode()


def load_md(p):
    with open(p) as f:
        return f.read()


# ---- build report ----
c19_md = load_md(f"{ROOT}/docs/adnum_sdaa/c19_1544/summary.md")
c20_md = load_md(f"{ROOT}/docs/adnum_sdaa/c20_630/summary.md")

markdown = f"""# ADNUM-SDAA-F1-C19-C20-R2 — 真实太初卡 SDAA 双精度实测（FP64+FP32 全规模对照组）

## 摘要
C19（TensorFEM#1544 双向热弹性 LINE2 耦合）与 C20（TensorPhysics#630 非线性附加质量 FSI）
在真实 SDAA 卡上完成 FP64 主线 + FP32 全规模对照组：7 档局部算子（32..262144）× 7 方法（A0/A1-orig/A1-opt/A2(FD)/A3/A4/A5）× 双精度，
每档 ≥7 次 `torch.sdaa.synchronize()` 包围计时（报告中位数/均值/std/P10/P50/P90/原始样本）。

**核心结论**：
1. **AD 性能反转**：两案均无——A4/A5（vmap AD）在全部规模恒慢于 A1-opt（公平解析基线）。
   C19 的 AD/A1-opt 比 3.2–8.6×；C20 的 7–6800×（FP64）/3.6–78×（FP32）。
2. **FP32 收益（按方法分列）**：C20 的 AD 方法（A4/A5）FP32 加速 54–120×（稠密 Jacobian 内存减半 + SDAA FP32 吞吐）；
   C20 的 A0（残差）12–20×；C19 因单元小（4×4）FP32 收益有限（0.9–1.4×，部分方法大规模反而 FP32 更慢）。
3. **FP32 对 Newton**：两案 FP32 求解器在 FP64 收敛阈值 1e-10 下全部 **Newton 线搜索失败**（残差噪声底 ~1e-7 > 1e-10），
   真实负面结果，未以放宽收敛阈值换取速度。

**上一单 m31978 空交付**：0 commit、无产物；本单（m32110）回队续跑，上一轮因 auto-requeue#2 网关终局 llm_error 中断，
工作树未提交工件由本单接续补齐（C20 FP64 缺档重跑 + C20 FP32 新增 + 全部 summary 工件）。

## C19 详情
{c19_md}

## C20 详情
{c20_md}
"""

figs = [
    {"name": "c19_fig1_timings.png", "caption": "C19 局部算子 FP64 vs FP32 中位耗时（log-log，真实 SDAA 卡1）",
     "png_base64": b64(f"{ROOT}/docs/adnum_sdaa/c19_1544/fig1_timings.png")},
    {"name": "c19_fig2_ad_ratio.png", "caption": "C19 AD/A1-opt 比 vs 规模（反转分析，无反转）",
     "png_base64": b64(f"{ROOT}/docs/adnum_sdaa/c19_1544/fig2_ad_ratio.png")},
    {"name": "c20_fig1_timings.png", "caption": "C20 局部算子 FP64 vs FP32 中位耗时（log-log，真实 SDAA 卡0）",
     "png_base64": b64(f"{ROOT}/docs/adnum_sdaa/c20_630/fig1_timings.png")},
    {"name": "c20_fig2_ad_ratio.png", "caption": "C20 AD/A1-opt 比 vs 规模（反转分析，无反转）",
     "png_base64": b64(f"{ROOT}/docs/adnum_sdaa/c20_630/fig2_ad_ratio.png")},
]

report = {
    "title": "ADNUM-SDAA-F1-C19-C20-R2: 真实太初卡 SDAA 双精度实测（C19 热力耦合 FEM + C20 非线性附加质量 FSI）",
    "summary": "C19/C20 在真实 SDAA 卡完成 FP64+FP32 全规模对照组（7 档×7 方法×双精度，每档≥7 次同步计时）；"
               "两案无 AD 性能反转；C20 AD 方法 FP32 加速 54–120×；FP32 求解器在 1e-10 阈值下全部 Newton 失败（真实负面）。",
    "scenario_key": "adnum-sdaa-f1-c19-c20-r2",
    "mission_id": 32110,
    "tags": ["adnum", "sdaa", "fp32", "c19", "c20", "tensorfem", "tensorphysics"],
    "markdown": markdown,
    "figures": figs,
}

with open("/tmp/report_m32110.json", "w") as f:
    json.dump(report, f, ensure_ascii=False)
print(f"report json: {os.path.getsize('/tmp/report_m32110.json')/1e6:.2f} MB")

# ---- login + post ----
login_data = json.dumps({"username": user, "password": passwd}).encode()
req = urllib.request.Request(f"{api_base}/auth/login", data=login_data,
                             headers={"Content-Type": "application/json"})
try:
    resp = urllib.request.urlopen(req, timeout=10)
    token = json.loads(resp.read())["access_token"]
    print("Login OK", file=sys.stderr)
except Exception as e:
    print(f"Login failed: {e}", file=sys.stderr)
    sys.exit(1)

body = json.dumps(report, ensure_ascii=False).encode()
req2 = urllib.request.Request(f"{api_base}/tensor/reports", data=body,
                              headers={"Content-Type": "application/json",
                                       "Authorization": f"Bearer {token}"})
try:
    resp2 = urllib.request.urlopen(req2, timeout=60)
    result = json.loads(resp2.read())
    print(f"Report posted: id={result.get('id','N/A')} title={result.get('title','')[:60]}")
except Exception as e:
    print(f"Post failed: {e}", file=sys.stderr)
    if hasattr(e, "read"):
        print(e.read().decode(), file=sys.stderr)
    sys.exit(1)
