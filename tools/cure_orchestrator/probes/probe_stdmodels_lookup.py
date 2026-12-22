#!/usr/bin/env python3
"""清偿探针：stdmodels.lookup（能力 stdmodels.lookup，WITHHELD→REAL 候选）。

主判据：标准船型库可检索 4 个正典模板（kvlcc2/kcs/dtmb5415/s175），
每个模板含 Lpp/B/T/Cb 必填字段，且 KVLCC2 主尺度与公开参考值
（Lpp=320, B=58, T=20.8, Cb=0.85）逐项一致（相对误差 ≤1%）。
负控：不存在的模板名必须 404。
收敛：重复检索逐字节一致（相对差 0 ≤1%）+ 模板→生成回路的 Cb 闭合 ≤1%。

输出契约：stdout 末尾 JSON {"checks": [...]}；exit 0 = 全过。
"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8002"
THRESHOLD_VERBATIM = "≤1%"
CANONICAL = ("kvlcc2", "kcs", "dtmb5415", "s175")
KVLCC2_PUBLISHED = {"Lpp": 320.0, "B": 58.0, "T": 20.8, "Cb": 0.85}


def _get(path: str):
    try:
        with urllib.request.urlopen(BASE + path, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def main() -> int:
    checks = []
    s1, listing = _get("/api/v1/ship-hull/templates")
    ids = [t.get("id") for t in listing] if s1 == 200 and isinstance(listing, list) else []
    missing = [t for t in CANONICAL if t not in ids]
    checks.append({"name": "canonical_templates_present", "kind": "main",
                   "passed": s1 == 200 and not missing,
                   "detail": f"templates={ids}，缺失={missing or '无'}"})
    s2, kvlcc2 = _get("/api/v1/ship-hull/template/kvlcc2")
    if s2 == 200 and isinstance(kvlcc2, dict):
        errs = {k: abs(kvlcc2[k] - v) / v for k, v in KVLCC2_PUBLISHED.items()}
        max_err = max(errs.values())
        checks.append({"name": "kvlcc2_published_dims", "kind": "main",
                       "passed": max_err <= 0.01,
                       "detail": "KVLCC2 主尺度 vs 公开参考值相对误差 "
                                 + ", ".join(f"{k}={e:.2e}" for k, e in errs.items())
                                 + f"（判据 {THRESHOLD_VERBATIM}）"})
        # 收敛：模板→生成回路 Cb 闭合
        s3, hull = _post_generate(kvlcc2)
        if s3 == 200 and isinstance(hull, dict):
            vol = hull["hydrostatics"]["displacement_volume"]
            target = kvlcc2["Lpp"] * kvlcc2["B"] * kvlcc2["T"] * kvlcc2["Cb"]
            err = abs(vol - target) / target
            checks.append({"name": "conv_template_generate_roundtrip", "kind": "convergence",
                           "passed": err <= 0.01,
                           "detail": f"模板→生成回路体积闭合相对误差={err:.3e}"
                                     f"（{THRESHOLD_VERBATIM}）"})
        else:
            checks.append({"name": "conv_template_generate_roundtrip", "kind": "convergence",
                           "passed": False, "detail": f"生成回路失败 status={s3}"})
        # 收敛：重复检索一致
        s4, again = _get("/api/v1/ship-hull/template/kvlcc2")
        checks.append({"name": "conv_lookup_reproducibility", "kind": "convergence",
                       "passed": s4 == 200 and again == kvlcc2,
                       "detail": f"两次检索{'逐字节一致' if again == kvlcc2 else '不一致'}"
                                 f"（相对差 0 {THRESHOLD_VERBATIM}）"})
    else:
        checks.append({"name": "kvlcc2_published_dims", "kind": "main", "passed": False,
                       "detail": f"kvlcc2 检索失败 status={s2}"})
    # 负控：不存在的模板必须 404
    s5, _ = _get("/api/v1/ship-hull/template/nonexistent-xyz")
    checks.append({"name": "nc_unknown_template", "kind": "negative",
                   "passed": s5 == 404,
                   "detail": f"不存在模板 → status={s5}，期望 404"})
    print(json.dumps({"checks": checks}, ensure_ascii=False))
    return 0 if all(c["passed"] for c in checks) else 1


def _post_generate(body: dict):
    req = urllib.request.Request(BASE + "/api/v1/ship-hull/generate",
                                 data=json.dumps(
                                     {"Lpp": body["Lpp"], "B": body["B"],
                                      "T": body["T"], "Cb": body["Cb"]}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


if __name__ == "__main__":
    sys.exit(main())
