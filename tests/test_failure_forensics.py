"""Pytest for tools/failure_forensics (synthetic fixtures, zero domain terms)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.failure_forensics.forensics import (  # noqa: E402
    STAGE_VOCAB,
    chi2_contingency,
    cluster_failures,
    defect_vs_cluster_table,
    derive_fail_stage,
    root_cause_label,
    task_spec_defect_flags,
)


# ---------------------------------------------------------------------------
# derive_fail_stage
# ---------------------------------------------------------------------------

def test_derive_prefers_canonical_evidence_stage():
    result = {"evidence": {"checks": {"fail_stage": "no_progress+forced_finish",
                                      "gate": "no-evidence"}},
              "stop_condition": "gateway_unavailable"}
    stage, source = derive_fail_stage(result)
    assert stage == "no_progress+forced_finish"
    assert source == "evidence.checks.fail_stage"


def test_derive_from_stop_condition_gateway():
    stage, source = derive_fail_stage({"stop_condition": "gateway_unavailable"})
    assert stage == "llm_error"
    assert source == "stop_condition"


def test_derive_from_stop_condition_budget():
    stage, _ = derive_fail_stage({"stop_condition": "budget_exhausted"})
    assert stage == "budget_exhausted"


def test_derive_from_stop_condition_timeout():
    stage, _ = derive_fail_stage({"stop_condition": "wall_timeout"})
    assert stage == "timeout"


def test_derive_no_evidence_gate_with_zero_changes():
    result = {"evidence": {"checks": {"gate": "no-evidence"}},
              "changed_files": []}
    stage, source = derive_fail_stage(result)
    assert stage == "no_progress"
    assert source == "gate+changed_files"


def test_derive_gate_fail():
    result = {"evidence": {"checks": {"gate": "evidence-rejected"}},
              "changed_files": ["a.py"]}
    stage, source = derive_fail_stage(result)
    assert stage == "gate_fail"
    assert source == "evidence.checks.gate"


def test_derive_no_finish_from_reason():
    result = {"evidence": {"checks": {"gate": "no-evidence",
                                      "reason": "模型未调用 finish（终局: llm_error）"}},
              "changed_files": ["a.py"]}
    stage, source = derive_fail_stage(result)
    assert stage == "no_finish"
    assert source == "evidence.checks.reason"


def test_derive_fallback_unknown():
    stage, source = derive_fail_stage({"foo": "bar"})
    assert stage == "unknown"
    assert source == "fallback"


def test_derive_none_result():
    stage, source = derive_fail_stage(None)
    assert stage == "unknown"
    assert source == "fallback"


def test_derive_stage_in_vocab_or_verbatim():
    for raw in ("llm_error", "no_progress", "budget_exhausted", "timeout"):
        stage, _ = derive_fail_stage(
            {"evidence": {"checks": {"fail_stage": raw}}})
        assert stage in STAGE_VOCAB


# ---------------------------------------------------------------------------
# root_cause_label
# ---------------------------------------------------------------------------

def test_root_cause_mapping():
    assert root_cause_label("llm_error") == "gateway_llm_failure"
    assert root_cause_label("no_progress") == "no_progress_forced"
    assert root_cause_label("no_progress+forced_finish") == "no_progress_forced"
    assert root_cause_label("budget_exhausted") == "budget_exhaustion"
    assert root_cause_label("timeout") == "wall_timeout"
    assert root_cause_label("gate_fail") == "acceptance_gate_reject"
    assert root_cause_label("no_finish") == "finish_protocol_violation"
    assert root_cause_label("unknown") == "unattributed"


def test_root_cause_forced_finish_split():
    assert root_cause_label("forced_finish", refill_present=True) == "budget_exhaustion"
    assert root_cause_label("forced_finish", refill_present=False) == "wall_timeout"


# ---------------------------------------------------------------------------
# task_spec_defect_flags
# ---------------------------------------------------------------------------

def test_defect_flags_ac_not_declared():
    m = {"result": {"acceptance_criteria": [],
                    "acceptance_criteria_status": "not_declared"},
         "budget": {"max_tokens": 50000000, "max_tool_calls": 100000,
                    "max_wall_seconds": 604800}}
    f = task_spec_defect_flags(m)
    assert f["ac_not_declared"] is True
    assert f["default_budget"] is True
    assert f["retry_attempt"] is False
    assert f["refill_present"] is False


def test_defect_flags_declared_and_tuned():
    m = {"result": {"acceptance_criteria": ["c1", "c2"],
                    "acceptance_criteria_status": "declared",
                    "refill": {"by": "x"}},
         "budget": {"max_tokens": 12345, "max_tool_calls": 500,
                    "max_wall_seconds": 3600},
         "parent_mission_id": 7}
    f = task_spec_defect_flags(m)
    assert f["ac_not_declared"] is False
    assert f["default_budget"] is False
    assert f["retry_attempt"] is True
    assert f["refill_present"] is True
    assert isinstance(f["model_family"], str) and f["model_family"]


def test_defect_flags_model_family_structural():
    m = {"result": {}, "budget": {}, "model": "SomeModel-9B-v2"}
    f = task_spec_defect_flags(m)
    assert f["model_family"] == "somemodel"


# ---------------------------------------------------------------------------
# cluster_failures
# ---------------------------------------------------------------------------

def _rec(mid, stage, cause, sc="", repo="repoA", model="m1"):
    return {"mission_id": mid, "fail_stage": stage, "root_cause": cause,
            "stop_condition": sc, "repo": repo, "model": model,
            "defect_flags": {"ac_not_declared": True}}


def test_cluster_groups_and_sorts():
    recs = [_rec(1, "llm_error", "gateway_llm_failure"),
            _rec(2, "llm_error", "gateway_llm_failure"),
            _rec(3, "no_progress", "no_progress_forced"),
            _rec(4, "no_progress", "no_progress_forced"),
            _rec(5, "no_progress", "no_progress_forced"),
            _rec(6, "budget_exhausted", "budget_exhaustion")]
    clusters = cluster_failures(recs, min_size=1)
    assert clusters[0]["root_cause"] == "no_progress_forced"
    assert clusters[0]["size"] == 3
    assert clusters[1]["root_cause"] == "gateway_llm_failure"
    assert clusters[1]["size"] == 2
    assert all(c["root_cause"] for c in clusters)


def test_cluster_min_size_filter():
    recs = [_rec(1, "llm_error", "gateway_llm_failure"),
            _rec(2, "budget_exhausted", "budget_exhaustion")]
    assert cluster_failures(recs, min_size=3) == []


# ---------------------------------------------------------------------------
# chi2
# ---------------------------------------------------------------------------

def test_chi2_independent_table_high_p():
    # perfectly balanced -> chi2 = 0
    table = [[10, 10], [10, 10]]
    res = chi2_contingency(table)
    assert res["chi2"] == 0.0
    assert res["p"] == 1.0
    assert res["dof"] == 1
    assert res["n"] == 40


def test_chi2_perfect_association_low_p():
    table = [[40, 0], [0, 40]]
    res = chi2_contingency(table)
    assert res["chi2"] > 50.0
    assert res["p"] < 0.001


def test_chi2_known_value():
    # 2x2 [[20,10],[5,15]] (n=50): chi2 = 8.333, p = erfc(sqrt(4.1667)) ~ 0.0039
    res = chi2_contingency([[20, 10], [5, 15]])
    assert abs(res["chi2"] - 8.3333) < 0.01
    assert abs(res["p"] - 0.00389) < 0.0005


def test_chi2_empty_table():
    res = chi2_contingency([[0, 0], [0, 0]])
    assert res["n"] == 0 and res["p"] == 1.0


def test_defect_vs_cluster_table_shape():
    recs = [_rec(1, "llm_error", "gateway_llm_failure"),
            _rec(2, "no_progress", "no_progress_forced"),
            _rec(3, "no_progress", "no_progress_forced")]
    recs[2]["defect_flags"] = {"ac_not_declared": False}
    table = defect_vs_cluster_table(recs, "ac_not_declared",
                                    ["llm_error|gateway_llm_failure|<null>",
                                     "no_progress|no_progress_forced|<null>"])
    assert table == [[1, 1], [0, 1]]


def test_end_to_end_synthetic_pipeline():
    """Full pipeline on synthetic records: derive -> label -> cluster -> chi2."""
    raw = [
        {"stop_condition": "gateway_unavailable",
         "result": {"acceptance_criteria": [],
                    "acceptance_criteria_status": "not_declared"}},
        {"stop_condition": "gateway_unavailable",
         "result": {"acceptance_criteria": ["x"],
                    "acceptance_criteria_status": "declared"}},
        {"result": {"evidence": {"checks": {"gate": "no-evidence"}},
                    "changed_files": [],
                    "acceptance_criteria": [],
                    "acceptance_criteria_status": "not_declared"}},
        {"result": {"evidence": {"checks": {"gate": "no-evidence"}},
                    "changed_files": [],
                    "acceptance_criteria": ["x"],
                    "acceptance_criteria_status": "declared"}},
    ]
    records = []
    for i, r in enumerate(raw):
        stage, _ = derive_fail_stage(r.get("result") or r)
        sc = r.get("stop_condition", "")
        records.append({
            "mission_id": i, "fail_stage": stage,
            "root_cause": root_cause_label(stage, sc, False),
            "repo": "repoA", "model": "m1",
            "defect_flags": task_spec_defect_flags(
                {"result": r.get("result") or {}, "budget": {}}),
        })
    clusters = cluster_failures(records, min_size=1)
    assert len(clusters) == 2
    order = [f"{c['fail_stage']}|{c['root_cause']}|{c['stop_condition']}"
             for c in clusters]
    table = defect_vs_cluster_table(records, "ac_not_declared", order)
    res = chi2_contingency(table)
    assert res["n"] == 4
    assert json.dumps(res)  # serializable
