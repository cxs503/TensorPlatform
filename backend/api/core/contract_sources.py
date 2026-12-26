"""Three contract sources (P465W2-N08): task vocabulary / event stream schema /
capability registry vocabulary — machine-judgeable contract machinery.

Design (mirrors the G-A/B/C status-contract pattern in status_contracts.py):

* **Producer** = the canonical JSON files under ``backend/contracts/``
  (``task_vocabulary.v1.json``, ``event_stream_schema.v{1,2}.json``,
  ``capability_registry_vocab.v1.json``). They are the single source; new
  words/fields/declarations are registered there only.
* **Consumer** = the validation tables the API layer derives from the same
  files (``TaskVocabularyConsumer`` / ``EventConsumer`` /
  ``RegistryCompletenessChecker``). The consumer representation is a
  *different shape* from the raw producer doc, so the diff engine is a real
  equivalence check, not a file self-comparison.
* **Diff engine** = ``diff_task_vocabulary`` / ``diff_event_schemas`` /
  ``diff_registry``: each returns a list of diff entries; empty list ==
  diff=0. Contract tests (backend/tests/test_contract_sources.py) assert
  diff=0 on the clean tree and 100% detection on injected drift (negative
  controls).

Zero-domain-semantics rule: this module and its contract files contain only
generic platform vocabulary; domain repos register their task types /
capabilities into the contracts, they never hardcode domain terms here.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

_CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"

CANONICAL_PARAM_TYPES = ("string", "integer", "number", "boolean", "object", "array")


def _load(filename: str, expected_contract: str) -> dict[str, Any]:
    path = _CONTRACTS_DIR / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("contract") != expected_contract:
        raise ValueError(f"{filename}: contract field {data.get('contract')!r} != {expected_contract!r}")
    if not isinstance(data.get("version"), int):
        raise ValueError(f"{filename}: version must be an integer")
    return data


# ---------------------------------------------------------------------------
# Contract loaders (producer side)
# ---------------------------------------------------------------------------

def task_vocabulary_contract() -> dict[str, Any]:
    """Canonical platform task-type vocabulary (100 task types, v1)."""
    return _load("task_vocabulary.v1.json", "task_vocabulary")


def event_schema_contract(version: int = 1) -> dict[str, Any]:
    """Versioned event-stream field schema (v1 baseline / v2 superset)."""
    return _load(f"event_stream_schema.v{version}.json", "event_stream_schema")


def capability_registry_contract() -> dict[str, Any]:
    """Capability-declaration registry vocabulary (evidence-level completeness)."""
    return _load("capability_registry_vocab.v1.json", "capability_registry_vocab")


# ---------------------------------------------------------------------------
# Violation types
# ---------------------------------------------------------------------------

class ContractViolation(Exception):
    """Consumer rejected input against the contract; ``diffs`` pinpoints why."""

    def __init__(self, code: str, diffs: list[dict[str, Any]]):
        super().__init__(f"{code}: {diffs}")
        self.code = code
        self.diffs = diffs


class SchemaDriftError(ContractViolation):
    """Event field type/required drift detected by a versioned consumer."""

    def __init__(self, field: str, expected: str, got: Any):
        super().__init__("schema_drift", [{
            "field": field, "expected": expected, "got": type(got).__name__,
        }])
        self.field = field
        self.expected = expected
        self.got = got


def _type_ok(value: Any, type_name: str) -> bool:
    """Strict JSON-type check (bool is NOT an integer/number)."""
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    return False


# ---------------------------------------------------------------------------
# 1) Task vocabulary: producer doc vs consumer validation table
# ---------------------------------------------------------------------------

class TaskVocabularyConsumer:
    """Consumer-side validation table derived from the producer contract doc.

    The table is a *normalized* re-shaping of the producer doc (task_type ->
    category + required/optional param maps), so ``diff_task_vocabulary``
    compares two genuinely different representations.
    """

    def __init__(self, producer_doc: dict[str, Any]):
        self._doc = producer_doc
        self.table: dict[str, dict[str, Any]] = {}
        for entry in producer_doc["task_types"]:
            tt = entry["task_type"]
            self.table[tt] = {
                "category": entry["category"],
                "required": dict(entry["params"]["required"]),
                "optional": dict(entry["params"]["optional"]),
            }

    def validate(self, task_type: str, params: dict[str, Any]) -> dict[str, Any]:
        """Validate one task spec; raise ContractViolation on any mismatch."""
        if task_type not in self.table:
            raise ContractViolation("unknown_task_type", [{"task_type": task_type}])
        row = self.table[task_type]
        diffs: list[dict[str, Any]] = []
        for name, ptype in row["required"].items():
            if name not in params:
                diffs.append({"param": name, "kind": "missing_required", "type": ptype})
            elif not _type_ok(params[name], ptype):
                diffs.append({"param": name, "kind": "type_mismatch",
                              "expected": ptype, "got": type(params[name]).__name__})
        for name, ptype in row["optional"].items():
            if name in params and not _type_ok(params[name], ptype):
                diffs.append({"param": name, "kind": "type_mismatch",
                              "expected": ptype, "got": type(params[name]).__name__})
        known = set(row["required"]) | set(row["optional"])
        for name in params:
            if name not in known:
                diffs.append({"param": name, "kind": "unknown_param"})
        if diffs:
            raise ContractViolation("task_spec_violation", diffs)
        return {"category": row["category"], "defaults_applied": []}


def diff_task_vocabulary(producer_doc: dict[str, Any],
                         consumer: TaskVocabularyConsumer) -> list[dict[str, Any]]:
    """Structural diff: producer doc vs consumer table. Empty list == diff=0."""
    diffs: list[dict[str, Any]] = []
    prod = {t["task_type"]: t for t in producer_doc["task_types"]}
    for tt in sorted(set(prod) | set(consumer.table)):
        if tt not in consumer.table:
            diffs.append({"task_type": tt, "kind": "producer_only"})
            continue
        if tt not in prod:
            diffs.append({"task_type": tt, "kind": "consumer_only"})
            continue
        p_entry, c_row = prod[tt], consumer.table[tt]
        if p_entry["category"] != c_row["category"]:
            diffs.append({"task_type": tt, "kind": "category_mismatch",
                          "producer": p_entry["category"], "consumer": c_row["category"]})
        for section in ("required", "optional"):
            p_map, c_map = p_entry["params"][section], c_row[section]
            for name in sorted(set(p_map) | set(c_map)):
                if name not in c_map:
                    diffs.append({"task_type": tt, "kind": f"{section}_missing_in_consumer", "param": name})
                elif name not in p_map:
                    diffs.append({"task_type": tt, "kind": f"{section}_extra_in_consumer", "param": name})
                elif p_map[name] != c_map[name]:
                    diffs.append({"task_type": tt, "kind": "param_type_mismatch", "param": name,
                                  "producer": p_map[name], "consumer": c_map[name]})
    return diffs


# ---------------------------------------------------------------------------
# 2) Event stream schema: versioned fields, backward-compatible parsing
# ---------------------------------------------------------------------------

class EventConsumer:
    """Consumer pinned to one schema version; parses events per the rules:

    * required field missing            -> ContractViolation(missing_required)
    * present field with wrong type     -> SchemaDriftError (drift detection)
    * optional field missing            -> filled with the declared default
    * field unknown to this version     -> ignored (forward-compatible)
    * kind not in the kinds contract    -> ContractViolation(unknown_kind)
    """

    def __init__(self, schema_doc: dict[str, Any]):
        self.version = schema_doc["version"]
        self.fields: dict[str, dict[str, Any]] = schema_doc["fields"]
        kinds_file = schema_doc.get("kinds_source")
        if kinds_file:
            kinds_doc = json.loads((_CONTRACTS_DIR / kinds_file).read_text(encoding="utf-8"))
            self.kinds: frozenset[str] = frozenset(kinds_doc["kinds"])
        else:
            self.kinds = frozenset()

    def parse(self, event: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event, dict):
            raise ContractViolation("event_not_object", [{"got": type(event).__name__}])
        parsed: dict[str, Any] = {}
        defaults_applied: list[str] = []
        ignored: list[str] = []
        for name, spec in self.fields.items():
            if name not in event:
                if spec["required"]:
                    raise ContractViolation("missing_required",
                                            [{"field": name, "type": spec["type"]}])
                parsed[name] = copy.deepcopy(spec["default"])
                defaults_applied.append(name)
                continue
            value = event[name]
            if not _type_ok(value, spec["type"]):
                raise SchemaDriftError(name, spec["type"], value)
            parsed[name] = value
        if "kind" in parsed and self.kinds and parsed["kind"] not in self.kinds:
            raise ContractViolation("unknown_kind", [{"kind": parsed["kind"]}])
        for name in event:
            if name not in self.fields:
                ignored.append(name)
        return {"parsed": parsed, "defaults_applied": defaults_applied,
                "ignored_fields": sorted(ignored)}


def diff_event_schemas(base_doc: dict[str, Any],
                       newer_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Backward-compatibility diff: ``newer`` must be a strict superset of
    ``base`` — every base field keeps its exact type/required/default.
    Empty list == no breaking drift."""
    diffs: list[dict[str, Any]] = []
    base, newer = base_doc["fields"], newer_doc["fields"]
    for name, spec in base.items():
        if name not in newer:
            diffs.append({"field": name, "kind": "base_field_removed"})
            continue
        n_spec = newer[name]
        for key in ("type", "required", "default"):
            if spec[key] != n_spec[key]:
                diffs.append({"field": name, "kind": f"base_field_{key}_changed",
                              "base": spec[key], "newer": n_spec[key]})
    return diffs


# ---------------------------------------------------------------------------
# 3) Capability registry vocabulary: evidence-level completeness
# ---------------------------------------------------------------------------

class RegistryCompletenessChecker:
    """Consumer-side registry view: capability -> evidence_level.

    Completeness rule: a declaration is an *orphan* when it lacks an
    evidence_level or its level is not a member of the canonical set.
    """

    def __init__(self, registry_doc: dict[str, Any]):
        self._doc = registry_doc
        self.evidence_levels: frozenset[str] = frozenset(registry_doc["evidence_levels"])
        self.table: dict[str, str] = {}
        for decl in registry_doc["declarations"]:
            self.table[decl["capability"]] = decl.get("evidence_level")

    def orphans(self, declarations: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        """Orphan declarations (no valid evidence level). Empty == complete."""
        decls = self._doc["declarations"] if declarations is None else declarations
        orphans = []
        for decl in decls:
            level = decl.get("evidence_level")
            if level is None:
                orphans.append({"capability": decl.get("capability"), "kind": "missing_evidence_level"})
            elif level not in self.evidence_levels:
                orphans.append({"capability": decl.get("capability"), "kind": "invalid_evidence_level",
                                "level": level})
        return orphans

    def validate_declaration(self, capability: str,
                             evidence_level: str | None) -> dict[str, Any]:
        if evidence_level is None:
            raise ContractViolation("missing_evidence_level",
                                     [{"capability": capability}])
        if evidence_level not in self.evidence_levels:
            raise ContractViolation("invalid_evidence_level",
                                     [{"capability": capability, "level": evidence_level,
                                       "canonical": sorted(self.evidence_levels)}])
        return {"capability": capability, "evidence_level": evidence_level,
                "registered": capability in self.table}


def diff_registry(producer_doc: dict[str, Any],
                  consumer: RegistryCompletenessChecker) -> list[dict[str, Any]]:
    """Structural diff: producer declarations vs consumer table. Empty == diff=0."""
    diffs: list[dict[str, Any]] = []
    prod = {d["capability"]: d.get("evidence_level") for d in producer_doc["declarations"]}
    for cap in sorted(set(prod) | set(consumer.table)):
        if cap not in consumer.table:
            diffs.append({"capability": cap, "kind": "producer_only"})
        elif cap not in prod:
            diffs.append({"capability": cap, "kind": "consumer_only"})
        elif prod[cap] != consumer.table[cap]:
            diffs.append({"capability": cap, "kind": "evidence_level_mismatch",
                          "producer": prod[cap], "consumer": consumer.table[cap]})
    return diffs
