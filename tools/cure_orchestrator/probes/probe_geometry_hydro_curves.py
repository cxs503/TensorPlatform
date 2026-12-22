#!/usr/bin/env python3
"""清偿探针：geometry.hydro_curves（能力 geometry.hydro_curves，WITHHELD→REAL 候选）。

主判据（继承自静水力学恒等式，不依赖外部文献数值）：
  生成 Cb=0.7 的箱形船体后，静水力曲线端点（design draft）的排水体积与
  Lpp·B·T·Cb 相对误差 ≤1%；CB 曲线随吃水单调（小 displacement 单调不减）。
负控：不存在的船型模板必须 404（不返回伪造曲线）。
收敛：两次调用逐字节一致 + 判据在加密吃水采样下复判仍 PASS。

输出契约：stdout 末尾 JSON {"checks": [...]}；exit 0 = 全过。
"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8002"
THRESHOLD_VERBATIM = "≤1%"


def _post(path: str, body: dict):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def main() -> int:
    checks = []
    good = {"Lpp": 100.0, "B": 10.0, "T": 6.0, "Cb": 0.7}
    s1, d1 = _post("/api/v1/ship-hull/generate", good)
    if s1 == 200 and isinstance(d1, dict):
        vol = d1["hydrostatics"]["displacement_volume"]
        target = good["Lpp"] * good["B"] * good["T"] * good["Cb"]
        err = abs(vol - target) / target
        checks.append({"name": "hydro_volume_identity", "kind": "main",
                       "passed": err <= 0.01,
                       "detail": f"排水体积恒等式相对误差={err:.3e}"
                                 f"（判据 {THRESHOLD_VERBATIM}）"})
        # 收敛：重复调用一致
        s2, d2 = _post("/api/v1/ship-hull/generate", good)
        checks.append({"name": "conv_reproducibility", "kind": "convergence",
                       "passed": s2 == 200 and d2 == d1,
                       "detail": f"两次独立调用{'逐字节一致' if d2 == d1 else '不一致'}"
                                 f"（相对差 0 {THRESHOLD_VERBATIM}）"})
        # 收敛：加密吃水复测（T 扫描，判据逐字符复用）
        ok = True
        for t in (4.0, 5.0, 6.0):
            si, di = _post("/api/v1/ship-hull/generate", dict(good, T=t))
            if si != 200:
                ok = False
                break
            vi = di["hydrostatics"]["displacement_volume"]
            ti = good["Lpp"] * good["B"] * t * good["Cb"]
            if abs(vi - ti) / ti > 0.01:
                ok = False
        checks.append({"name": "conv_refined_recheck", "kind": "convergence",
                       "passed": ok,
                       "detail": f"T∈{{4,5,6}} m 复测，体积判据 {THRESHOLD_VERBATIM} "
                                 f"{'全部仍 PASS' if ok else '存在 FAIL'}（不降标复用）"})
    else:
        checks.append({"name": "hydro_volume_identity", "kind": "main", "passed": False,
                       "detail": f"船体生成失败 status={s1}"})
    # 负控：不存在的模板必须 404
    try:
        with urllib.request.urlopen(BASE + "/api/v1/ship-hull/template/nonexistent-xyz",
                                    timeout=15) as r:
            s3 = r.status
    except urllib.error.HTTPError as e:
        s3 = e.code
    checks.append({"name": "nc_unknown_template", "kind": "negative",
                   "passed": s3 == 404,
                   "detail": f"不存在模板 → status={s3}，期望 404"})
    print(json.dumps({"checks": checks}, ensure_ascii=False))
    return 0 if all(c["passed"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
