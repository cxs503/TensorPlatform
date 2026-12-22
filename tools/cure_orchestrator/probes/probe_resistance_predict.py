#!/usr/bin/env python3
"""清偿探针：calc.resistance（能力 calc.resistance，审计 graded WITHHELD→REAL 候选）。

主判据（继承自阻力物理恒等式，不依赖外部文献数值）：
  R1 单调性：总阻力随航速单调不减；
  R2 功率恒等式：P_E = R_T·V·(1kn/1.852km·h⁻¹) 换算系数 0.5144，相对误差 ≤1%；
  R3 摩擦线一致性：由 R_F 反推湿面积 S 在各航速下一致（极差/均值 ≤1%），
     即 R_F = 0.5·ρ·S·V²·C_f(Re)，C_f 为 ITTC-57/78 摩擦线。
负控：负航速必须被拒绝（4xx/5xx）。
收敛：两次调用逐字节一致 + 湿面积一致性复判仍 PASS。

输出契约：stdout 末尾 JSON {"checks": [...]}；exit 0 = 全过。
"""
from __future__ import annotations

import json
import math
import sys
import urllib.request

BASE = "http://127.0.0.1:8002"
THRESHOLD_VERBATIM = "≤1%"
KN2MS = 0.514444
RHO = 1025.0
HULL = {"Lwl": 100.0, "Lpp": 96.0, "B": 10.0, "T": 6.0,
        "displacement": 4200.0, "Cb": 0.7, "speeds": [4.0, 5.0, 6.0]}


def _post(path: str, body: dict):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def _implied_s(row: dict) -> float:
    """由 R_F 反推湿面积（R_F 单位 kN → N）。"""
    v = row["speed"]
    re_ = row["reynolds_number"]
    cf = 0.075 / (math.log10(re_) - 2.0) ** 2
    return row["friction_resistance"] * 1000.0 / (0.5 * RHO * v * v * cf)


def main() -> int:
    checks = []
    s1, rows = _post("/api/v1/resistance/predict", HULL)
    if s1 == 200 and isinstance(rows, list) and len(rows) >= 2:
        rt = [r["total_resistance"] for r in rows]
        mono = all(a <= b for a, b in zip(rt, rt[1:]))
        checks.append({"name": "rt_monotonic_in_speed", "kind": "main", "passed": mono,
                       "detail": f"R_T={rt} 随航速{'单调不减' if mono else '非单调'}"})
        perr = [abs(r["effective_power"] / (r["total_resistance"] * r["speed"] * KN2MS) - 1.0)
                for r in rows]
        checks.append({"name": "power_identity", "kind": "main",
                       "passed": max(perr) <= 0.01,
                       "detail": "P_E=R_T·V·0.5144 相对误差 max="
                                 f"{max(perr):.3e}（判据 {THRESHOLD_VERBATIM}）"})
        ss = [_implied_s(r) for r in rows]
        spread = (max(ss) - min(ss)) / (sum(ss) / len(ss))
        checks.append({"name": "friction_line_consistency", "kind": "main",
                       "passed": spread <= 0.01,
                       "detail": f"反推湿面积 S={[round(x, 1) for x in ss]} m²，"
                                 f"极差/均值={spread:.3e}（判据 {THRESHOLD_VERBATIM}）"})
        # 收敛：重复调用逐字节一致
        s2, rows2 = _post("/api/v1/resistance/predict", HULL)
        checks.append({"name": "conv_reproducibility", "kind": "convergence",
                       "passed": s2 == 200 and rows2 == rows,
                       "detail": f"两次独立调用{'逐字节一致' if rows2 == rows else '不一致'}"
                                 f"（相对差 0 {THRESHOLD_VERBATIM}）"})
        # 收敛：加密航速采样复判（继承判据原样复用）
        fine = dict(HULL, speeds=[4.0, 4.5, 5.0, 5.5, 6.0])
        s3, rows3 = _post("/api/v1/resistance/predict", fine)
        if s3 == 200:
            rt3 = [r["total_resistance"] for r in rows3]
            ss3 = [_implied_s(r) for r in rows3]
            sp3 = (max(ss3) - min(ss3)) / (sum(ss3) / len(ss3))
            ok3 = all(a <= b for a, b in zip(rt3, rt3[1:])) and sp3 <= 0.01
            checks.append({"name": "conv_refined_recheck", "kind": "convergence",
                           "passed": ok3,
                           "detail": f"加密 5 点航速复测：单调性与湿面积一致性"
                                     f"（{THRESHOLD_VERBATIM}）{'仍 PASS' if ok3 else 'FAIL'}"})
        else:
            checks.append({"name": "conv_refined_recheck", "kind": "convergence",
                           "passed": False, "detail": f"加密复测失败 status={s3}"})
    else:
        checks.append({"name": "rt_monotonic_in_speed", "kind": "main", "passed": False,
                       "detail": f"阻力预测失败 status={s1}"})
    # 负控：负航速必须被拒绝
    s4, _ = _post("/api/v1/resistance/predict", dict(HULL, speeds=[-5.0]))
    checks.append({"name": "nc_negative_speed", "kind": "negative",
                   "passed": s4 >= 400,
                   "detail": f"负航速 → status={s4}，期望 4xx/5xx 拒绝"})
    print(json.dumps({"checks": checks}, ensure_ascii=False))
    return 0 if all(c["passed"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
