#!/usr/bin/env python3
"""Deterministic generator for backend/contracts/task_vocabulary.v1.json (P465W2-N08).

The task vocabulary is the platform's canonical task-type registry: 100 task
types (10 categories x 10 verbs), each with a parameter schema
(required/optional params + canonical param types). It is the *producer* side
of the task-vocabulary contract; the consumer side is the validation table the
API layer derives from the same file (backend/api/domain/contract_sources.py).

Zero-domain-semantics rule: every name here is a generic platform operation
(compute/data/model/deploy/audit/campaign/event/capability/tenant/governance),
never a ship-domain term. Domain task types are registered into this contract
by domain repos, not hardcoded here.

Determinism: no randomness, no timestamps — regenerating yields byte-identical
output (audit chain: the JSON is generated, not hand-copied).

Usage:
    python3 tools/contracts/gen_task_vocabulary.py            # write contract
    python3 tools/contracts/gen_task_vocabulary.py --check    # verify on-disk == generated
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "backend" / "contracts" / "task_vocabulary.v1.json"

CANONICAL_PARAM_TYPES = ("string", "integer", "number", "boolean", "object", "array")

# 10 categories x 10 verbs = 100 task types (generic platform operations only).
CATEGORIES: dict[str, tuple[str, ...]] = {
    "compute": ("submit", "status", "cancel", "fetch", "retry", "queue", "nodes", "usage", "kill", "logs"),
    "data": ("ingest", "query", "export", "profile", "clean", "split", "label", "version", "lineage", "retention"),
    "model": ("train", "eval", "register", "deploy", "rollback", "compare", "export", "import", "freeze", "audit"),
    "deploy": ("create", "scale", "terminate", "health", "config", "release", "canary", "blue_green", "drain", "snapshot"),
    "audit": ("scan", "report", "evidence", "trace", "replay", "diff", "seal", "verify", "revoke", "export"),
    "campaign": ("plan", "dispatch", "node", "gate", "heal", "pause", "resume", "abort", "report", "archive"),
    "event": ("emit", "query", "replay", "subscribe", "filter", "compact", "archive", "stats", "deadletter", "backfill"),
    "capability": ("declare", "evidence", "maturity", "reconcile", "graph", "health", "ledger", "digest", "upgrade", "retire"),
    "tenant": ("create", "bind", "quota", "billing", "invite", "suspend", "resume", "transfer", "audit", "delete"),
    "governance": ("policy", "enforce", "exempt", "review", "vote", "escalate", "comply", "report", "lint", "seal"),
}

# 10 parameter archetypes; assignment is deterministic:
# archetype = ARCHETYPES[(cat_index * 10 + verb_index) % 10].
ARCHETYPES: tuple[dict, ...] = (
    {"required": {"job_id": "string"}, "optional": {"timeout": "integer", "cores": "integer"}},
    {"required": {"ref_id": "string"}, "optional": {"limit": "integer", "offset": "integer"}},
    {"required": {"scope": "string"}, "optional": {"limit": "integer", "dry_run": "boolean"}},
    {"required": {"target": "string"}, "optional": {"force": "boolean", "reason": "string"}},
    {"required": {"name": "string", "payload": "object"}, "optional": {"ttl": "integer"}},
    {"required": {"target": "string", "value": "number"}, "optional": {"unit": "string"}},
    {"required": {"source": "string", "target": "string"}, "optional": {"mode": "string"}},
    {"required": {"subject": "string", "body": "string"}, "optional": {"tags": "array"}},
    {"required": {"ref_id": "string"}, "optional": {}},
    {"required": {"name": "string", "version": "integer"}, "optional": {"note": "string"}},
)


def build() -> dict:
    task_types = []
    for cat_index, (category, verbs) in enumerate(CATEGORIES.items()):
        for verb_index, verb in enumerate(verbs):
            arch = ARCHETYPES[(cat_index * 10 + verb_index) % len(ARCHETYPES)]
            task_types.append({
                "task_type": f"{category}_{verb}",
                "category": category,
                "params": {
                    "required": dict(arch["required"]),
                    "optional": dict(arch["optional"]),
                },
            })
    assert len(task_types) == 100, f"expected 100 task types, got {len(task_types)}"
    assert len({t["task_type"] for t in task_types}) == 100, "duplicate task_type"
    return {
        "contract": "task_vocabulary",
        "version": 1,
        "owner_repo": "TensorPlatform",
        "consumer_repos": ["TensorPhysics"],
        "description": (
            "Canonical platform task-type vocabulary (P465W2-N08, three-contract-source "
            "maturation). 100 task types = 10 categories x 10 generic platform verbs; "
            "each carries a parameter schema over CANONICAL_PARAM_TYPES. Producer side of "
            "the task-vocabulary contract: the API consumer derives its validation table "
            "from this file and contract tests assert diff=0 (structural + behavioral). "
            "New task types are registered here only (single source); zero domain "
            "semantics — domain repos register their task types into this contract."
        ),
        "param_types": list(CANONICAL_PARAM_TYPES),
        "categories": list(CATEGORIES.keys()),
        "task_types": task_types,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify on-disk file equals generated doc")
    args = ap.parse_args()
    doc = build()
    rendered = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        on_disk = OUT.read_text(encoding="utf-8")
        if on_disk != rendered:
            print("CHECK FAIL: on-disk task_vocabulary.v1.json != generated doc")
            return 2
        print(f"CHECK OK: {OUT} byte-identical to generated doc "
              f"({len(doc['task_types'])} task types)")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(rendered, encoding="utf-8")
    print(f"wrote {OUT} ({len(doc['task_types'])} task types, "
          f"{len(doc['categories'])} categories)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
