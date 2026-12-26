"""Convert an authorized reuse request into a frozen, idempotent MissionCreate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from services.criteria_computability import EXCHANGE_MARK, exchange_line
from services.breakthrough_admission import admission_decision
from services.mission_acceptance import (
    acceptance_criteria_sha256,
    canonicalize_acceptance_criteria,
    verify_frozen_acceptance_criteria,
)
from services.resident_binding import resident_binding
from .reuse_preflight import prepare_work_package

MISSIONS = "/api/v1/tensor/missions"
BUDGET_LIMITS = {"max_tool_calls": (1, 2000), "max_wall_seconds": (60, 86400),
                 "max_tokens": (1000, 50_000_000)}


def _digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _exchange_context(wp):
    return "Exchange reference (reviewed scope):\n" + json.dumps({
        "work_package_id": wp.work_package_id, "paths": wp.allowed_paths,
        "profile": wp.verification_profile,
    }, sort_keys=True, ensure_ascii=False, allow_nan=False)


def build_mission(request, receipt, heads, admission):
    """Bind the reviewed package and admission to the existing task key and criteria."""
    wp = prepare_work_package(request, receipt, heads)
    if wp.depends_on:
        raise ValueError("unresolved work-package dependencies")
    if admission.get("schema") != "tensor.reuse-admission/1":
        raise ValueError("unknown admission schema")
    project = admission["project"]
    if (wp.repo != admission["target_repo"] or project != wp.repo.split("/")[1]
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,119}", project)):
        raise ValueError("unreviewed target mapping")
    budget = admission["budget"]
    if (not isinstance(budget, dict) or set(budget) != set(BUDGET_LIMITS)
            or any(type(budget[k]) is not int or not low <= budget[k] <= high
                   for k, (low, high) in BUDGET_LIMITS.items())):
        raise ValueError("explicit bounded mission budget required")
    metrics = admission["metrics"]
    if not isinstance(metrics, list) or not metrics:
        raise ValueError("mandatory machine-checkable metrics required")
    names = set()
    for m in metrics:
        if (not isinstance(m, dict) or not isinstance(m.get("metric"), str)
                or not m["metric"].strip() or m["metric"].strip() in names
                or not _number(m.get("target")) or not _number(m.get("tolerance"))
                or m["tolerance"] < 0 or m.get("required", True) is not True):
            raise ValueError("unique mandatory numeric metrics with non-negative tolerance required")
        names.add(m["metric"].strip())
    tree = admission["problem_tree"]
    if not isinstance(tree, list) or any(not isinstance(x, str) or not x.strip() for x in tree):
        raise ValueError("invalid problem tree")
    # Embed the original statements and exact work-package identity in the immutable
    # server-side criteria. Approval and evidence remain the factory's responsibility.
    criteria = canonicalize_acceptance_criteria([
        *({"statement": s, "required": True, "requires_test": True}
          for s in wp.acceptance_criteria),
        *({**m, "required": True} for m in metrics),
    ])
    criteria[0]["exchange_binding"] = {
        "exchange_id": wp.exchange_id, "work_package_sha256": _digest(wp.to_dict()),
        "reuse_receipt_sha256": wp.verification_profile["reuse_receipt_sha256"],
        "admission_sha256": _digest(admission),
    }
    executor = {}
    if "resident_binding" in admission:
        pair = resident_binding([{"resident_binding": admission["resident_binding"]}])
        criteria[0]["resident_binding"] = pair
        executor = pair["executor"]
    admission_fields = dict(task_class="research", difficulty=3, problem_tree=tree,
                            baseline_summary=admission["baseline_summary"],
                            baseline_gap=admission["baseline_gap"], acceptance_criteria=criteria)
    verdict = admission_decision(**admission_fields)
    if not verdict["admitted"]:
        raise ValueError(f"admission rejected: {verdict['missing']}")
    context = _exchange_context(wp)
    if EXCHANGE_MARK in wp.goal or EXCHANGE_MARK in context:
        raise ValueError("reserved exchange marker")
    goal = "\n".join([wp.goal.strip(), exchange_line(criteria, wp.repro_command), context])
    criteria[0]["exchange_binding"]["goal_sha256"] = hashlib.sha256(goal.encode()).hexdigest()
    if len(goal) > 12000:
        raise ValueError("mission goal exceeds the API limit")
    return dict(repo=project, goal=goal, runner="native", origin="agent",
                task_key="exchange:" + wp.exchange_id, base_ref=wp.base_sha,
                budget=budget, **executor, **admission_fields)


def enqueue(client, body, headers):
    """Submit once, then require a matching readback. Replay the same key on uncertainty."""
    pair = resident_binding(body["acceptance_criteria"])
    if pair:
        if any(body.get(k) != v for k, v in pair["executor"].items()):
            raise ValueError("executor does not match frozen binding")
        routing = client.get(f"{MISSIONS}/resident-routing", headers=headers)
        routing.raise_for_status()
        if routing.json().get("schema") != "tensor.resident-routing/1":
            raise ValueError("factory does not support resident routing")
    creation = client.post(MISSIONS, json=body, headers=headers)
    creation.raise_for_status()
    created = creation.json()
    mission_id = created["id"]
    if type(mission_id) is not int or mission_id < 1:
        raise ValueError("malformed mission id")
    readback = client.get(f"{MISSIONS}/{mission_id}", headers=headers)
    readback.raise_for_status()
    row = readback.json()
    fields = ("repo", "base_ref", "task_key", "runner", "origin", "goal", "budget")
    if pair:
        fields += tuple(pair["executor"])
    digest = acceptance_criteria_sha256(body["acceptance_criteria"])
    if (row["id"] != mission_id or row["session_id"] != created["session_id"]
            or any(row[field] != body[field] for field in fields)
            or row["acceptance_criteria_sha256"] != digest
            or row["acceptance_criteria_integrity"] != "verified"
            or row["acceptance_criteria_freeze_source"] != "mission_created"
            or not verify_frozen_acceptance_criteria(row["acceptance_criteria"], digest)):
        raise ValueError("mission persisted with unexpected scope or criteria")
    return {"schema": "tensor.reuse-dispatch/1", "id": mission_id,
            "session_id": row["session_id"], "task_key": row["task_key"],
            "status": row["status"], "acceptance_criteria_sha256": digest,
            "idempotent": created.get("idempotent", False)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "receipt", "heads", "admission"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--api-base", help="Trusted installed factory HTTPS URL ending in /api/v1")
    args = parser.parse_args()
    body = build_mission(*(json.loads(getattr(args, n).read_bytes())
                           for n in ("request", "receipt", "heads", "admission")))
    if not args.apply:
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return
    import httpx
    url = urlsplit(args.api_base or "")
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.path.rstrip("/") != "/api/v1" or url.query or url.fragment):
        parser.error("explicit HTTPS factory origin + /api/v1 required")
    token = os.environ.get("TENSOR_MISSION_TOKEN")
    if not token:
        parser.error("missing TENSOR_MISSION_TOKEN")
    with httpx.Client(base_url=f"https://{url.netloc}", follow_redirects=False,
                      trust_env=False, timeout=30) as client:
        result = enqueue(client, body, {"Authorization": "Bearer " + token})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
