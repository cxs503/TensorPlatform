"""数值漂移门（tools.numerical_drift）单元测试。

覆盖：数据模型 / 漂移量化 / 回归判定 / 规则集装载与零领域自检 /
黄金基线（含验证梯真实工件）/ 注入夹具 / CI 门 / 报告 sha256 pin / C1–C5 验收。

全部用合成 case id（``synth.*``/``drift.*``/``control.*``）与合成指标名
（``m_*``/``p_*``），不出现任何应用域词条（零领域语义）。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from tools.numerical_drift import (
    acceptance,
    ci,
    detector,
    golden,
    inject,
    model,
    quantify,
    report,
    rules,
)

# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------


def test_sha256_json_canonical_and_idempotent():
    a = {"b": 1, "a": [2, 3], "c": "x"}
    b = {"c": "x", "a": [2, 3], "b": 1}
    assert model.sha256_json(a) == model.sha256_json(b)
    assert model.sha256_json(a) == model.sha256_json(a)


def test_is_finite_rejects_nan_inf():
    assert model.is_finite(1.0)
    assert model.is_finite([1.0, 2.0])
    assert not model.is_finite(float("nan"))
    assert not model.is_finite(float("inf"))
    assert not model.is_finite([1.0, float("nan")])


def test_drift_rule_tol_for_method_priority():
    r = model.DriftRule(
        case_id="c", tolerance={"p_x": 0.03}, method_tolerance={"ks": 0.1},
    )
    assert r.tol_for("p_x") == 0.03
    assert r.tol_for_method("ks", "p_x") == 0.1   # 方法级优先
    assert r.tol_for_method("l2_rel", "p_x") == 0.03  # 目标级兜底
    assert r.tol_for_method("l2_rel", "other") == 0.03  # 默认


def test_drift_report_health_red_priority():
    v_green = model.DriftVerdict(case_id="g", status=model.GREEN)
    v_red = model.DriftVerdict(case_id="r", status=model.RED)
    rep = model.DriftReport(verdicts=[v_green, v_red])
    assert rep.health()["status"] == model.RED
    assert rep.red == [v_red]


# ---------------------------------------------------------------------------
# 漂移量化
# ---------------------------------------------------------------------------


def test_l1_rel_exact_and_drift():
    assert quantify.l1_rel(1.0, 1.0) == 0.0
    assert quantify.l1_rel(1.0, 1.1) == pytest.approx(0.1)
    assert quantify.l1_rel(0.0, 0.0) == 0.0  # 零点保护


def test_l2_rel_known_value():
    base = [1.0, 2.0, 3.0]
    obs = [1.1, 2.1, 3.1]
    # ||obs-base||_2 = sqrt(0.03) ≈ 0.1732; ||base||_2 = sqrt(14) ≈ 3.7417
    assert quantify.l2_rel(base, obs) == pytest.approx(
        math.sqrt(0.03) / math.sqrt(14), rel=1e-6)


def test_linf_rel_known_value():
    base = [1.0, 2.0, 3.0]
    obs = [1.0, 2.0, 3.5]
    assert quantify.linf_rel(base, obs) == pytest.approx(0.5 / 3.0)


def test_ks_stat_range_and_sensitivity():
    # 相同分布 → 0；完全错位 → 大
    assert quantify.ks_stat([1, 2, 3], [1, 2, 3]) == 0.0
    assert 0.0 <= quantify.ks_stat([1, 2, 3], [3, 2, 1]) <= 1.0
    # 均匀平移（全部点 +ε）→ CDF 完全分离 → KS=1.0（最大差，正确行为）
    assert quantify.ks_stat([1.0] * 64, [1.0 + 1e-9] * 64) == 1.0
    # 交错扰动 → CDF 交织 → KS 小（<0.1）
    k = quantify.ks_stat(
        [1.0 + (i % 2) * 1e-9 for i in range(64)],
        [1.0 + ((i + 1) % 2) * 1e-9 for i in range(64)],
    )
    assert k is not None and k < 0.1


def test_wasserstein_normalized():
    base = [1.0, 2.0, 3.0]
    obs = [1.0, 2.0, 3.0]
    assert quantify.wasserstein_1d(base, obs) == 0.0
    # 整体放大 10% → 归一化后 ≈ 0.1
    obs2 = [1.1, 2.2, 3.3]
    assert quantify.wasserstein_1d(base, obs2) == pytest.approx(0.1, rel=1e-6)


def test_peak_mean_integral_dev():
    base = [1.0, 2.0, 3.0]
    obs = [1.0, 2.0, 3.3]
    assert quantify.peak_dev(base, obs) == pytest.approx(0.3 / 3.0)
    assert quantify.mean_dev(base, obs) == pytest.approx(0.1 / 2.0)
    assert quantify.integral_dev(base, obs) == pytest.approx(0.3 / 6.0)


def test_quantify_profile_all_methods_present():
    q = quantify.quantify_profile([1.0] * 8, [1.1] * 8)
    for m in ("l2_rel", "linf_rel", "ks", "wasserstein", "peak", "mean", "integral"):
        assert m in q
        assert q[m] is not None


# ---------------------------------------------------------------------------
# 回归判定
# ---------------------------------------------------------------------------


def _mk_golden(cid="synth.case_01"):
    return model.GoldenCase(
        case_id=cid,
        metrics={"m_a": 1.0, "m_b": 2.0},
        profiles={"p_x": [1.0, 2.0, 3.0, 4.0]},
    )


def _mk_rule(cid="synth.case_01", mtol=None):
    return model.DriftRule(
        case_id=cid, metrics=("m_a", "m_b"), profiles=("p_x",),
        method_tolerance=mtol or {"ks": 0.1},
    )


def test_evaluate_case_green_within_tolerance():
    g = _mk_golden()
    o = model.ObservedCase(case_id=g.case_id, metrics={"m_a": 1.01, "m_b": 2.0},
                           profiles={"p_x": [1.0, 2.0, 3.0, 4.0]})
    v = detector.evaluate_case(_mk_rule(), g, o)
    assert v.status == model.GREEN


def test_evaluate_case_red_drift_exceeds_tolerance():
    g = _mk_golden()
    o = model.ObservedCase(case_id=g.case_id, metrics={"m_a": 1.10, "m_b": 2.0},
                           profiles={"p_x": [1.0, 2.0, 3.0, 4.0]})
    v = detector.evaluate_case(_mk_rule(), g, o)
    assert v.status == model.RED
    assert "m_a:l1_rel" in v.drifted


def test_evaluate_case_no_baseline_first_run():
    v = detector.evaluate_case(_mk_rule(), None, _mk_golden())
    assert v.status == model.NO_BASELINE


def test_evaluate_case_yellow_missing_observed():
    v = detector.evaluate_case(_mk_rule(), _mk_golden(), None)
    assert v.status == model.YELLOW


def test_evaluate_case_yellow_profile_length_mismatch():
    g = _mk_golden()
    o = model.ObservedCase(case_id=g.case_id, metrics={"m_a": 1.0, "m_b": 2.0},
                           profiles={"p_x": [1.0, 2.0]})  # 长度不匹配
    v = detector.evaluate_case(_mk_rule(), g, o)
    assert v.status == model.YELLOW


def test_evaluate_bundle_mixed():
    g = _mk_golden()
    o_ok = model.ObservedCase(case_id=g.case_id, metrics={"m_a": 1.0, "m_b": 2.0},
                              profiles={"p_x": [1.0, 2.0, 3.0, 4.0]})
    o_bad = model.ObservedCase(case_id=g.case_id, metrics={"m_a": 1.5, "m_b": 2.0},
                               profiles={"p_x": [1.0, 2.0, 3.0, 4.0]})
    vs = detector.evaluate_bundle([_mk_rule()], {g.case_id: g}, {g.case_id: o_bad})
    assert vs[0].status == model.RED


# ---------------------------------------------------------------------------
# 规则集装载与零领域自检
# ---------------------------------------------------------------------------


def test_parse_rules_valid():
    raw = {
        "schema_version": 1,
        "defaults": {"rel_tol": 0.03, "abs_floor": 1e-12},
        "cases": [{"case_id": "synth.case_01", "metrics": ["m_a"], "profiles": ["p_x"]}],
    }
    b = rules.parse_rules(raw)
    assert len(b.rules) == 1
    assert b.rules[0].case_id == "synth.case_01"
    assert b.rules[0].default_tol == 0.03


def test_parse_rules_rejects_bad_schema():
    with pytest.raises(rules.RulesError):
        rules.parse_rules({"schema_version": 99, "cases": []})


def test_parse_rules_rejects_duplicate_case_id():
    raw = {
        "schema_version": 1,
        "cases": [
            {"case_id": "a", "metrics": []},
            {"case_id": "a", "metrics": []},
        ],
    }
    with pytest.raises(rules.RulesError):
        rules.parse_rules(raw)


def test_parse_rules_rejects_nonpositive_tolerance():
    raw = {
        "schema_version": 1,
        "cases": [{"case_id": "a", "metrics": [], "tolerance": {"m": -1}}],
    }
    with pytest.raises(rules.RulesError):
        rules.parse_rules(raw)


def test_domain_semantics_check_no_hits():
    raw = {
        "schema_version": 1,
        "cases": [{"case_id": "synth.case_01", "metrics": ["m_a"], "profiles": ["p_x"]}],
    }
    b = rules.parse_rules(raw)
    c = rules.domain_semantics_check(b, ["ship", "ice", "tensorfvm"])
    assert c["ok"] is True
    assert c["hits"] == []


def test_domain_semantics_check_detects_hit():
    raw = {
        "schema_version": 1,
        "cases": [{"case_id": "ship.case_01", "metrics": ["m_a"]}],
    }
    b = rules.parse_rules(raw)
    c = rules.domain_semantics_check(b, ["ship"])
    assert c["ok"] is False
    assert any("ship" in h for h in c["hits"])


# ---------------------------------------------------------------------------
# 黄金基线（含验证梯真实工件）
# ---------------------------------------------------------------------------


def test_load_golden_file_single_case(tmp_path):
    p = tmp_path / "golden.json"
    p.write_text(json.dumps({
        "case_id": "synth.case_01",
        "metrics": {"m_a": 1.0},
        "profiles": {"p_x": [1.0, 2.0]},
    }))
    g = golden.load_golden_file(p)
    assert "synth.case_01" in g
    assert g["synth.case_01"].metrics["m_a"] == 1.0


def test_load_golden_file_dict_of_cases(tmp_path):
    p = tmp_path / "golden.json"
    p.write_text(json.dumps({
        "synth.case_01": {"metrics": {"m_a": 1.0}, "profiles": {"p_x": [1.0]}},
        "synth.case_02": {"metrics": {"m_a": 2.0}, "profiles": {"p_x": [2.0]}},
    }))
    g = golden.load_golden_file(p)
    assert len(g) == 2


def test_load_golden_file_rejects_nan(tmp_path):
    p = tmp_path / "golden.json"
    p.write_text(json.dumps({"case_id": "c", "metrics": {"m": float("nan")}}))
    with pytest.raises(golden.GoldenError):
        golden.load_golden_file(p)


def test_load_verified_results_real_artifact():
    """验证梯真实工件（N02 黄金数据）→ 提取 {metric: value} 作基线。"""
    g = golden.load_verified_results(
        "benchmarks/verified/cross_solver_coupling/results.json")
    assert "P148W2-N02" in g
    gc = g["P148W2-N02"]
    assert "mass_rel_error" in gc.metrics
    assert gc.metrics["mass_rel_error"] == 0.0


def test_load_verified_results_measured_dict_flatten():
    """platform_survival 工件：measured 为 dict → 展平有限标量。"""
    g = golden.load_verified_results(
        "benchmarks/verified/platform_survival/results.json")
    assert "P148W2-N01" in g
    assert len(g["P148W2-N01"].metrics) >= 10


# ---------------------------------------------------------------------------
# 注入夹具
# ---------------------------------------------------------------------------


def test_build_injection_counts():
    inj = inject.build_injection()
    assert len(inj["golden"]) == 10
    assert len(inj["drift_cases"]) == 20
    assert len(inj["control_cases"]) == 20
    assert len(inj["manifest"]["drift"]) == 20
    assert len(inj["manifest"]["control"]) == 20


def test_build_injection_drift_cases_have_profiles():
    """漂移/对照案例必须含剖面（供检测器做剖面判定）。"""
    inj = inject.build_injection()
    for cid, cd in inj["drift_cases"].items():
        assert "profiles" in cd and "p_x" in cd["profiles"]
    for cid, cd in inj["control_cases"].items():
        assert "profiles" in cd and "p_x" in cd["profiles"]


def test_build_injection_deterministic():
    a = inject.build_injection()
    b = inject.build_injection()
    assert a["golden"] == b["golden"]
    assert a["drift_cases"] == b["drift_cases"]


def test_write_injection_roundtrip(tmp_path):
    d = inject.write_injection(tmp_path)
    assert (d / "golden.json").is_file()
    assert (d / "drift_cases.json").is_file()
    assert (d / "control_cases.json").is_file()
    assert (d / "manifest.json").is_file()


# ---------------------------------------------------------------------------
# CI 门
# ---------------------------------------------------------------------------


def test_ci_run_gate_drift_blocks(tmp_path):
    """C2：漂移案例 → CI 退出码 1（阻断）。"""
    inj = inject.build_injection()
    # 写规则 + 黄金 + 漂移观测
    (tmp_path / "rules.json").write_text(
        json.dumps(_acceptance_rules_raw(inj)), encoding="utf-8")
    (tmp_path / "golden.json").write_text(
        json.dumps(_acceptance_golden_raw(inj)), encoding="utf-8")
    (tmp_path / "drift.json").write_text(
        json.dumps(inj["drift_cases"]), encoding="utf-8")
    rc = ci.main(["--rules", str(tmp_path / "rules.json"),
                  "--golden", str(tmp_path / "golden.json"),
                  "--observed", str(tmp_path / "drift.json")])
    assert rc == 1


def test_ci_run_gate_control_passes(tmp_path):
    """C2：非漂移（对照）→ CI 退出码 0（放行）。"""
    inj = inject.build_injection()
    (tmp_path / "rules.json").write_text(
        json.dumps(_acceptance_rules_raw(inj)), encoding="utf-8")
    (tmp_path / "golden.json").write_text(
        json.dumps(_acceptance_golden_raw(inj)), encoding="utf-8")
    (tmp_path / "control.json").write_text(
        json.dumps(inj["control_cases"]), encoding="utf-8")
    rc = ci.main(["--rules", str(tmp_path / "rules.json"),
                  "--golden", str(tmp_path / "golden.json"),
                  "--observed", str(tmp_path / "control.json")])
    assert rc == 0


def test_ci_run_gate_bad_config_returns_2(tmp_path):
    rc = ci.main(["--rules", str(tmp_path / "nope.json"),
                  "--golden", str(tmp_path / "nope.json"),
                  "--observed", str(tmp_path / "nope.json")])
    assert rc == 2


def _acceptance_rules_raw(inj):
    cases = []
    for cid in list(inj["golden"].keys()) + list(inj["drift_cases"].keys()) + \
            list(inj["control_cases"].keys()):
        cases.append({"case_id": cid, "metrics": ["m_a", "m_b"],
                      "profiles": ["p_x"], "method_tolerance": {"ks": 0.1}})
    return {"schema_version": 1, "defaults": {"rel_tol": 0.03, "abs_floor": 1e-12},
            "cases": cases}


def _acceptance_golden_raw(inj):
    # 组合黄金：漂移/对照案例的基线 = 其基案例的原始数据
    out = {}
    for cid, cd in inj["golden"].items():
        out[cid] = cd
    for entry in inj["manifest"]["drift"] + inj["manifest"]["control"]:
        base = inj["golden"][entry["base_case"]]
        out[entry["case_id"]] = {
            "case_id": entry["case_id"],
            "metrics": dict(base["metrics"]),
            "profiles": {k: list(v) for k, v in base["profiles"].items()},
            "meta": {"base_case": entry["base_case"]},
        }
    return out


# ---------------------------------------------------------------------------
# 报告 sha256 pin
# ---------------------------------------------------------------------------


def test_report_build_and_verify_pin():
    v = [model.DriftVerdict(case_id="c", status=model.GREEN)]
    rep = report.build_report(v, {"c": {}}, {"c": {}}, {"schema_version": 1})
    assert len(rep.report_sha256) == 64  # 64 hex chars
    assert report.verify_pin(rep) is True


def test_report_pin_idempotent():
    v = [model.DriftVerdict(case_id="c", status=model.GREEN)]
    r1 = report.build_report(v, {"c": {}}, {"c": {}}, {"schema_version": 1})
    r2 = report.build_report(v, {"c": {}}, {"c": {}}, {"schema_version": 1})
    assert r1.report_sha256 == r2.report_sha256


def test_report_write_roundtrip(tmp_path):
    v = [model.DriftVerdict(case_id="c", status=model.GREEN)]
    rep = report.build_report(v, {"c": {}}, {"c": {}}, {"schema_version": 1})
    p = report.write_report(rep, tmp_path / "r.json")
    loaded = json.loads(p.read_text())
    assert loaded["report_sha256"] == rep.report_sha256


# ---------------------------------------------------------------------------
# C1–C5 验收（端到端）
# ---------------------------------------------------------------------------


def test_acceptance_all_criteria_pass(tmp_path):
    """C1–C5 全链路：注入 → 检测 → CI → 零领域 → 端到端 → pin，全部 PASS。"""
    acc = acceptance.run_acceptance(tmp_path)
    assert acc["all_pass"] is True
    c = acc["criteria"]
    assert c["C1_detection_rate"]["value"] >= 0.95
    assert c["C1_false_positive_rate"]["value"] <= 0.05
    assert c["C2_ci_integration"]["drift_rc"] == 1
    assert c["C2_ci_integration"]["control_rc"] == 0
    assert c["C3_zero_domain_semantics"]["ok"] is True
    assert c["C4_end_to_end_seconds"]["value"] < 300
    assert c["C5_report_sha256_pin"]["idempotent"] is True
    assert c["C5_report_sha256_pin"]["verifiable"] is True
