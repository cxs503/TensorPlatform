"""Core failure-forensics logic (pure, DB-free, zero domain semantics).

Inputs are structural task/execution metadata only:
  - mission.result jsonb (evidence.checks.*, stop_condition, changed_files,
    tool_calls, acceptance_criteria*, refill, model)
  - mission.budget jsonb (max_tokens / max_tool_calls / max_wall_seconds)
  - mission scalar columns (status, parent_mission_id, repo, model, task_key)

No domain vocabulary is hardcoded. All outputs are execution-stage and
root-cause categories defined over that structural metadata.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# Canonical fail_stage vocabulary (execution stages, not domain concepts).
STAGE_VOCAB: Tuple[str, ...] = (
    "llm_error",            # gateway/model terminal error
    "no_progress",          # finished with zero worktree changes
    "no_progress+forced_finish",  # zero changes + forced stop (canonical compound)
    "forced_finish",        # forced stop with partial progress
    "budget_exhausted",     # budget cap hit before completion
    "timeout",              # wall-clock timeout
    "gate_fail",            # acceptance gate rejected the evidence
    "no_finish",            # protocol violation: finish never called
    "agent_lost",           # worker session lost (infrastructure)
    "unknown",              # unattributable from available metadata
)

# Root-cause labels (cluster representatives).
ROOT_CAUSE_VOCAB: Tuple[str, ...] = (
    "gateway_llm_failure",
    "no_progress_forced",
    "budget_exhaustion",
    "wall_timeout",
    "acceptance_gate_reject",
    "finish_protocol_violation",
    "worker_session_lost",
    "unattributed",
)

# Platform-default budget caps (structural constant of the task pool, not a
# domain value): a mission seeded with exactly these caps was not budget-tuned.
DEFAULT_BUDGET_CAPS: Dict[str, float] = {
    "max_tokens": 50_000_000.0,
    "max_tool_calls": 100_000.0,
    "max_wall_seconds": 604_800.0,
}


def _as_dict(x: Any) -> Dict[str, Any]:
    return x if isinstance(x, dict) else {}


def _norm_stage(raw: Any) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    s = raw.strip().lower().replace(" ", "")
    if not s:
        return None
    if s in STAGE_VOCAB:
        return s
    # tolerate compound forms like "no_progress+forced_finish" already canonical
    parts = [p for p in s.split("+") if p]
    if all(p in STAGE_VOCAB for p in parts) and parts:
        return "+".join(parts)
    return s  # keep unknown tokens verbatim (auditability), flagged by caller


def derive_fail_stage(result: Optional[Dict[str, Any]]) -> Tuple[str, str]:
    """Derive (fail_stage, source) from a mission's result jsonb.

    Priority (structural metadata only):
      1. evidence.checks.fail_stage  (canonical, written by the gate)
      2. stop_condition              (gateway/budget/timeout signals)
      3. evidence.checks.gate + changed_files (no-evidence with zero changes)
      4. evidence.checks.reason      (generic protocol signals)
      5. fallback "unknown"
    """
    r = _as_dict(result)
    ev = _as_dict(r.get("evidence"))
    checks = _as_dict(ev.get("checks"))
    summary = _as_dict(ev.get("summary"))

    fs = _norm_stage(checks.get("fail_stage"))
    if fs:
        return fs, "evidence.checks.fail_stage"

    sc = str(r.get("stop_condition") or "").strip().lower()
    if "gateway" in sc or "llm" in sc:
        return "llm_error", "stop_condition"
    if "budget" in sc:
        return "budget_exhausted", "stop_condition"
    if "timeout" in sc or sc.endswith("_time"):
        return "timeout", "stop_condition"
    if "agent_lost" in sc or "agent" in sc and "lost" in sc:
        return "agent_lost", "stop_condition"

    gate = str(checks.get("gate") or "").strip().lower()
    changed = r.get("changed_files")
    if changed is None:
        changed = summary.get("changed_files")
    changed = changed if isinstance(changed, list) else []

    if gate == "no-evidence" and not changed:
        return "no_progress", "gate+changed_files"
    if gate and gate not in ("no-evidence", "pass", "ok"):
        return "gate_fail", "evidence.checks.gate"

    reason = str(checks.get("reason") or "").strip()
    rl = reason.lower()
    if "finish" in rl and ("未调用" in reason or "not call" in rl or "never" in rl):
        return "no_finish", "evidence.checks.reason"
    if "budget" in rl or "预算" in reason:
        return "budget_exhausted", "evidence.checks.reason"
    if "timeout" in rl or "超时" in reason:
        return "timeout", "evidence.checks.reason"
    if "改动" in reason and ("无" in reason or "零" in reason):
        return "no_progress", "evidence.checks.reason"

    return "unknown", "fallback"


def root_cause_label(stage: str, stop_condition: str = "",
                     refill_present: bool = False) -> str:
    """Map a fail_stage to its representative root-cause label."""
    s = (stage or "unknown").strip().lower()
    sc = (stop_condition or "").strip().lower()
    if s == "llm_error" or "gateway" in sc:
        return "gateway_llm_failure"
    if s in ("no_progress", "no_progress+forced_finish"):
        return "no_progress_forced"
    if s == "forced_finish":
        return "budget_exhaustion" if refill_present else "wall_timeout"
    if s == "budget_exhausted":
        return "budget_exhaustion"
    if s == "timeout":
        return "wall_timeout"
    if s == "gate_fail":
        return "acceptance_gate_reject"
    if s == "no_finish":
        return "finish_protocol_violation"
    if s == "agent_lost":
        return "worker_session_lost"
    return "unattributed"


def task_spec_defect_flags(mission: Dict[str, Any]) -> Dict[str, bool]:
    """Structural task-spec defect elements (zero domain semantics).

    mission: dict with keys result (jsonb), budget (jsonb),
    parent_mission_id (optional), model (optional).
    """
    r = _as_dict(mission.get("result"))
    budget = _as_dict(mission.get("budget"))

    ac = r.get("acceptance_criteria")
    ac_status = str(r.get("acceptance_criteria_status") or "").strip().lower()
    ac_not_declared = (not isinstance(ac, list) or len(ac) == 0) or ac_status == "not_declared"

    caps = {k: float(v) for k, v in budget.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)}
    default_budget = bool(caps) and all(
        abs(caps.get(k, float("nan")) - v) < 1e-9 for k, v in DEFAULT_BUDGET_CAPS.items()
    )

    return {
        "ac_not_declared": bool(ac_not_declared),
        "default_budget": bool(default_budget),
        "retry_attempt": mission.get("parent_mission_id") is not None,
        "refill_present": r.get("refill") is not None,
        "model_family": _model_family(mission.get("model") or r.get("model")),
    }


def _model_family(model: Any) -> str:
    m = str(model or "").strip()
    if not m:
        return "unknown"
    # structural: first token before '-' or '.' (model family identifier)
    for sep in ("-", "."):
        if sep in m:
            return m.split(sep)[0].lower()
    return m.lower()


def cluster_failures(records: Iterable[Dict[str, Any]],
                     min_size: int = 1) -> List[Dict[str, Any]]:
    """Cluster failure records by (fail_stage, root_cause_label).

    records: list of dicts with keys mission_id, fail_stage, root_cause,
    stop_condition, repo, model, task_key, defect_flags.
    Returns clusters sorted by size desc; each cluster carries a
    representative root-cause label and member list.
    """
    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for rec in records:
        key = (str(rec.get("fail_stage") or "unknown"),
               str(rec.get("root_cause") or "unattributed"),
               str(rec.get("stop_condition") or "<null>"))
        groups.setdefault(key, []).append(rec)
    clusters = []
    for (stage, label, sc), members in groups.items():
        if len(members) < min_size:
            continue
        repos: Dict[str, int] = {}
        models: Dict[str, int] = {}
        for m in members:
            repos[m.get("repo") or "?"] = repos.get(m.get("repo") or "?", 0) + 1
            models[m.get("model") or "?"] = models.get(m.get("model") or "?", 0) + 1
        clusters.append({
            "fail_stage": stage,
            "root_cause": label,
            "stop_condition": sc,
            "size": len(members),
            "top_repos": sorted(repos.items(), key=lambda kv: (-kv[1], kv[0]))[:5],
            "top_models": sorted(models.items(), key=lambda kv: (-kv[1], kv[0]))[:5],
            "member_mission_ids": sorted(int(m["mission_id"]) for m in members
                                         if m.get("mission_id") is not None),
        })
    clusters.sort(key=lambda c: (-c["size"], c["fail_stage"], c["root_cause"],
                                 c["stop_condition"]))
    return clusters


# ---------------------------------------------------------------------------
# chi-square (scipy-free fallback: regularized upper incomplete gamma)
# ---------------------------------------------------------------------------

def _gammln(xx: float) -> float:
    coef = [76.18009172947146, -86.50532032941677, 24.01409824083091,
            -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5]
    x = xx
    y = xx
    tmp = x + 5.5
    tmp -= (x + 0.5) * math.log(tmp)
    ser = 1.000000000190015
    for c in coef:
        y += 1.0
        ser += c / y
    return -tmp + math.log(2.5066282746310005 * ser / x)


def _gser(a: float, x: float) -> float:
    itmax, eps, fpm = 100, 3.0e-14, 1.0 / a
    ap, sumv, del_ = a, fpm, fpm
    for _ in range(itmax):
        ap += 1.0
        del_ *= x / ap
        sumv += del_
        if abs(del_) < abs(sumv) * eps:
            break
    return sumv * math.exp(-x + a * math.log(x) - _gammln(a))


def _gcf(a: float, x: float) -> float:
    itmax, eps, fpmin = 100, 3.0e-14, 1.0e-30
    b = x + 1.0 - a
    c = 1.0 / fpmin
    d = 1.0 / b
    h = d
    for i in range(1, itmax + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < fpmin:
            d = fpmin
        c = b + an / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        del_ = d * c
        h *= del_
        if abs(del_ - 1.0) < eps:
            break
    return h * math.exp(-x + a * math.log(x) - _gammln(a))


def _gammp(a: float, x: float) -> float:
    if x <= 0.0 or a <= 0.0:
        return 0.0
    if x < a + 1.0:
        return _gser(a, x)
    return 1.0 - _gcf(a, x)


def chi2_sf(x: float, dof: int) -> float:
    """Survival function of the chi-square distribution (scipy-free)."""
    if x <= 0.0:
        return 1.0
    if dof <= 0:
        raise ValueError("dof must be positive")
    # chi2 survival = upper regularized gamma Q(dof/2, x/2) = 1 - P
    return 1.0 - _gammp(dof / 2.0, x / 2.0)


def chi2_contingency(table: Sequence[Sequence[int]]) -> Dict[str, float]:
    """Pearson chi-square on a 2-D contingency table.

    Returns {"chi2": float, "dof": int, "p": float, "n": int}.
    Cells with expected count < 5 are still included (standard Pearson);
    callers should prefer tables with adequate expected counts.
    """
    rows = [list(map(int, r)) for r in table]
    n = sum(sum(r) for r in rows)
    if n == 0:
        return {"chi2": 0.0, "dof": 0, "p": 1.0, "n": 0}
    col_sums = [sum(rows[i][j] for i in range(len(rows))) for j in range(len(rows[0]))]
    row_sums = [sum(r) for r in rows]
    chi2 = 0.0
    for i in range(len(rows)):
        for j in range(len(rows[0])):
            e = row_sums[i] * col_sums[j] / n
            if e > 0:
                chi2 += (rows[i][j] - e) ** 2 / e
    dof = (len(rows) - 1) * (len(rows[0]) - 1)
    p = chi2_sf(chi2, dof) if dof > 0 else 1.0
    return {"chi2": chi2, "dof": dof, "p": p, "n": n}


def defect_vs_cluster_table(records: Sequence[Dict[str, Any]],
                            defect_key: str,
                            cluster_order: Sequence[str]) -> List[List[int]]:
    """Contingency table: defect flag (2 rows) x root-cause cluster (cols)."""
    cols = list(cluster_order)
    pos = [0] * len(cols)
    neg = [0] * len(cols)
    for rec in records:
        flags = rec.get("defect_flags") or {}
        label = (f"{rec.get('fail_stage') or 'unknown'}|"
                 f"{rec.get('root_cause') or 'unattributed'}|"
                 f"{rec.get('stop_condition') or '<null>'}")
        if label not in cols:
            continue
        j = cols.index(label)
        if flags.get(defect_key):
            pos[j] += 1
        else:
            neg[j] += 1
    return [pos, neg]
