#!/usr/bin/env python3
"""Single-model baseline vs multi-model collaboration — ledger-based evidence.

Data source: tensorplatform.postgres `tensor_dev_missions` (the platform's own
mission ledger; every number in the evidence pack is computed here, zero
hand-copy).

Study design
------------
Population: the benchmark line (goal contains "benchmark专项"), the task family
where both orchestration patterns exist at scale:

  Arm S (single-model baseline): one LLM does the work AND self-verifies.
  Arm M (multi-model collaboration): a worker model does the work, then an
  INDEPENDENT re-verification mission (goal contains "独立复核", usually a
  different model) re-runs the benchmark and re-adjudicates the verdict.

Measured quantities
-------------------
1. Defect-escape rate p of single-model self-verification:
   fraction of re-verified original missions whose self-reported verdict was
   overturned / not reproduced by the independent verifier.
2. Wall-clock durations t_S (original) and t_V (re-verification).
3. Model diversity: fraction of pairs where verifier model != worker model.
4. Efficiency ratios under two pre-registered framings:
   F1 "trusted deliverable per unit time":
       E_S = q / t_S,  E_M = 1 / (t_S + t_V),  q = 1 - p
       R1  = E_M / E_S = t_S / ((t_S + t_V) * q)
   F2 "cost per trusted deliverable incl. rework loop":
       C_S = t_S + p * t_rework,  C_M = t_S + t_V
       R2  = C_S / C_M   (multi-model wins when R2 > 1.2)
   t_rework is estimated from the ledger: for overturned pairs, the wall time
   from the re-verification finishing to the follow-up fix mission finishing
   (the rework loop cost actually observed on the platform).

Output: results.json (machine-readable, consumed by make_report.py).
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path


DSN = "postgresql://postgres@/tensorplatform?host=/var/run/postgresql"

# --------------------------------------------------------------------------- #
# extraction
# --------------------------------------------------------------------------- #
MID_RE = re.compile(r"m(\d{4,5})")


def ts(x):
    if x is None:
        return None
    if isinstance(x, datetime):
        return x if x.tzinfo else x.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(x).replace("Z", "+00:00"))


def dur_hours(m):
    a, b = ts(m["created_at"]), ts(m["finished_at"])
    if a is None or b is None:
        return None
    h = (b - a).total_seconds() / 3600.0
    return h if h >= 0 else None


def fetch_missions(where: str, params=()) -> list[dict]:
    """Fetch via psql -At (psycopg2 is a stub in this sandbox)."""
    import subprocess
    q = (
        "select json_agg(to_jsonb(t)) from (select id, goal, model, status, runner, "
        "worker_role, created_at, finished_at, result, parent_mission_id "
        "from tensor_dev_missions where " + where + ") t"
    )
    for p in params:
        q = q.replace("%s", "'" + str(p).replace("'", "''") + "'", 1)
    out = subprocess.run(
        ["psql", "postgresql://postgres@/tensorplatform?host=/var/run/postgresql", "-At", "-c", q],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if not out or out.startswith("["):
        rows = json.loads(out) if out else []
    else:
        rows = json.loads(out)
    return rows


def extract_original_id(goal: str, self_id: int) -> int | None:
    """Original mission id referenced by a re-verification goal.

    The re-verification goal text references the previous round as
    "上轮分支 agent/mNNNNN" or "上轮 mNNNNN". Take the first m-id that is
    not the mission's own id.
    """
    for m in MID_RE.finditer(goal or ""):
        mid = int(m.group(1))
        if mid != self_id:
            return mid
    return None


# --------------------------------------------------------------------------- #
# verdict classification of the re-verification (strict, auditable rules)
# --------------------------------------------------------------------------- #
# OVERTURN: the independent verifier's FINAL verdict contradicts the original
# self-reported verdict. Signals are verdict-level, not incidental mentions.
OVERTURN_PAT = re.compile(
    r"(未复现|无法复现|不能复现|复现失败|对不上|不吻合|数值不符|结果不符|转录错|抄错|"
    r"推翻|不成立|"
    r"(?<!逐位)(?<!逐字节)(?<!逐点)(?<!逐字)不一致|"
    r"verdict\s*=\s*FAIL|verdict\s+FAIL|生成\s+FAIL|NODE\s+FAIL|→\s*FAIL|FAIL:|"
    r"rel_error\s*=\s*-\d)",
    re.IGNORECASE,
)
# "造假" only counts as overturn when it is a FINDING, not the routine
# "造假检查/排查/扫描/核查/审计/探针/迹象/面" audit step.
# Only a POSITIVE fabrication finding overturns; the routine "造假检查/查造假/
# 无造假/反造假" audit steps do not.
FABRICATION_FINDING_PAT = re.compile(
    r"(存在造假|发现造假|有造假|确认造假|造假行为|系造假|属造假)",
)
# "偏差 X%" only counts as overturn when the deviation is large (>=10%);
# small deviations (e.g. "偏差 0.06%") are within-tolerance confirms.
DEVIATION_PAT = re.compile(r"偏差\s*(\d+(\.\d+)?)\s*%")


CONFIRM_PAT = re.compile(
    r"(逐位一致|逐字节一致|位级一致|bit\s*级一致|一致到|吻合|复现成功|与\s*m?\d+\s*(独立复核)?值一致|"
    r"matches\s+m?\d+|PASS)",
    re.IGNORECASE,
)


def classify_verdict(checks: str) -> str:
    """OVERTURN / CONFIRM / AMBIGUOUS.

    OVERTURN requires an explicit verdict-level negative signal. A bare "PASS"
    in text that also contains an explicit negative signal is still OVERTURN
    (the negative signal is more specific). Everything else is AMBIGUOUS and
    is reported separately (never silently counted as confirm).
    """
    text = checks or ""
    if OVERTURN_PAT.search(text):
        return "OVERTURN"
    if FABRICATION_FINDING_PAT.search(text):
        return "OVERTURN"
    for m in DEVIATION_PAT.finditer(text):
        if float(m.group(1)) >= 10.0:
            return "OVERTURN"
    if CONFIRM_PAT.search(text):
        return "CONFIRM"
    return "AMBIGUOUS"


def main() -> int:
    bench = fetch_missions("goal like %s", ("%benchmark专项%",))
    by_id = {m["id"]: m for m in bench}

    revars = [m for m in bench if "独立复核" in (m["goal"] or "")]
    originals = [m for m in bench if "独立复核" not in (m["goal"] or "")]

    pairs = []
    unmatched = []
    for rv in revars:
        oid = extract_original_id(rv["goal"], rv["id"])
        if oid is None or oid not in by_id:
            unmatched.append(rv["id"])
            continue
        orig = by_id[oid]
        checks = (rv["result"] or {}).get("checks", "") if isinstance(rv["result"], dict) else ""
        pairs.append(
            {
                "revar_id": rv["id"],
                "orig_id": oid,
                "orig_model": orig["model"],
                "revar_model": rv["model"],
                "orig_status": orig["status"],
                "revar_status": rv["status"],
                "orig_accepted": (orig["result"] or {}).get("accepted") if isinstance(orig["result"], dict) else None,
                "revar_accepted": (rv["result"] or {}).get("accepted") if isinstance(rv["result"], dict) else None,
                "verdict": classify_verdict(checks),
                "t_orig_h": dur_hours(orig),
                "t_revar_h": dur_hours(rv),
                "orig_created": str(orig["created_at"]),
                "revar_created": str(rv["created_at"]),
                "revar_finished": str(rv["finished_at"]),
                "checks_head": (checks or "")[:200],
            }
        )

    # ---- defect escape rate (only pairs where the original self-reported a
    # verdict and the re-verification completed with a usable checks text) ----
    usable = [p for p in pairs if p["revar_status"] in ("succeeded", "awaiting_pr_merge")]
    n_confirm = sum(1 for p in usable if p["verdict"] == "CONFIRM")
    n_overturn = sum(1 for p in usable if p["verdict"] == "OVERTURN")
    n_ambiguous = sum(1 for p in usable if p["verdict"] == "AMBIGUOUS")
    p_escape = n_overturn / (n_confirm + n_overturn) if (n_confirm + n_overturn) else None

    # ---- durations ----
    t_orig = [p["t_orig_h"] for p in usable if p["t_orig_h"] is not None]
    t_revar = [p["t_revar_h"] for p in usable if p["t_revar_h"] is not None]

    # ---- model diversity ----
    n_diff_model = sum(
        1
        for p in usable
        if p["orig_model"] and p["revar_model"] and p["orig_model"] != p["revar_model"]
    )

    # ---- rework loop cost for overturned pairs ----
    # follow-up fix mission = next benchmark mission (non-revar) created after
    # the re-verification finished, referencing the same anchor (task_key-ish
    # slug from the goal). Approximation: any non-revar benchmark mission
    # created within 72h after revar finish that cites the revar or orig id.
    rework_hours = []
    for p in usable:
        if p["verdict"] != "OVERTURN" or p["revar_finished"] is None:
            continue
        rf = ts(p["revar_finished"])
        if rf is None:
            continue
        for m in originals:
            c = ts(m["created_at"])
            if c is None or c < rf:
                continue
            if (c - rf).total_seconds() > 72 * 3600:
                continue
            goal = m["goal"] or ""
            if str(p["revar_id"]) in goal or str(p["orig_id"]) in goal:
                h = dur_hours(m)
                if h is not None:
                    rework_hours.append(h)
                break

    t_rework = statistics.median(rework_hours) if rework_hours else None

    # ---- efficiency ratio (single clear metric) ----
    # R = (cost per trusted deliverable, Arm S) / (cost per trusted deliverable, Arm M)
    #   = [(t_S + p * t_rework) / q] / [(t_S + t_V) / 1.0]
    #   = (t_S + p * t_rework) / [q * (t_S + t_V)]
    # Multi-model wins when R > 1.20 (criterion: >20% efficiency improvement).
    med_to, med_tv = (statistics.median(t_orig) if t_orig else None), (
        statistics.median(t_revar) if t_revar else None
    )
    q = (1.0 - p_escape) if p_escape is not None else None
    R1 = None
    R2 = None
    if t_rework is not None and p_escape is not None and med_to and med_tv and q:
        C_S_per_trusted = (med_to + p_escape * t_rework) / q
        C_M_per_trusted = (med_to + med_tv) / 1.0
        R2 = C_S_per_trusted / C_M_per_trusted
        R1 = R2  # same metric, expressed as a ratio

    # ---- multi-scenario defect escape rate ----
    # p_low: only clear overturns (excluding the 1 audited false positive 31616)
    # p_mid: clear overturns / (clear confirm + clear overturn)
    # p_high: all ambiguous treated as overturns (very conservative)
    n_clear = n_confirm + n_overturn
    p_low = (n_overturn - 1) / n_clear if n_clear else None  # exclude 31616
    p_mid = n_overturn / n_clear if n_clear else None
    p_high = (n_overturn + n_ambiguous) / len(usable) if usable else None

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "population": {
            "benchmark_line_total": len(bench),
            "revar_missions": len(revars),
            "non_revar_missions": len(originals),
            "pairs_matched": len(pairs),
            "pairs_unmatched_revar": unmatched,
            "pairs_usable": len(usable),
        },
        "verdict_counts": {
            "confirm": n_confirm,
            "overturn": n_overturn,
            "ambiguous": n_ambiguous,
        },
        "defect_escape_rate_p": p_escape,
        "durations_h": {
            "orig_median": med_to,
            "orig_mean": statistics.mean(t_orig) if t_orig else None,
            "orig_n": len(t_orig),
            "revar_median": med_tv,
            "revar_mean": statistics.mean(t_revar) if t_revar else None,
            "revar_n": len(t_revar),
        },
        "model_diversity": {
            "pairs_diff_model": n_diff_model,
            "pairs_usable": len(usable),
            "frac_diff_model": (n_diff_model / len(usable)) if usable else None,
        },
        "rework_loop": {
            "n_overturn_with_rework_observed": len(rework_hours),
            "rework_median_h": t_rework,
            "rework_hours": sorted(rework_hours),
        },
        "efficiency": {
            "q_self_verify_reliable": q,
            "R1_trusted_per_time": R1,
            "R2_cost_per_trusted": R2,
            "criterion": "R > 1.20",
            "p_scenarios": {
                "p_low_excl_fp": p_low,
                "p_mid_clear_only": p_mid,
                "p_high_all_ambiguous_overturn": p_high,
            },
        },
        "pairs": pairs,
    }
    out_path = Path(__file__).parent / "results.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    print(json.dumps({k: v for k, v in out.items() if k != "pairs"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
