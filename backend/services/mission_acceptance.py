"""Canonical, immutable acceptance-criteria snapshots for TensorPlatform missions."""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Mapping


class AcceptanceCriteriaError(ValueError):
    """Acceptance criteria are malformed or their frozen fingerprint drifted."""


def approval_evidence_sha256(evidence: dict) -> str:
    """Fingerprint the exact evidence reviewed before an approval decision."""
    return hashlib.sha256(json.dumps(
        evidence, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")).hexdigest()


def approval_evidence_matches(snapshot, current) -> bool:
    """Compare the stored approval snapshot with current locked mission evidence."""
    if not isinstance(snapshot, dict) or not isinstance(current, dict):
        return False
    try:
        return approval_evidence_sha256(snapshot) == approval_evidence_sha256(current)
    except (TypeError, ValueError):
        return False


def _valid_evidence_pointer(pointer: Any) -> bool:
    """Validate the supported non-root, bounded RFC 6901 pointer syntax."""
    return (isinstance(pointer, str) and pointer.startswith("/")
            and len(pointer) <= 512 and re.search(r"~(?![01])", pointer) is None)


def canonicalize_acceptance_criteria(value: Any) -> list[dict[str, Any]]:
    """Validate criteria and assign deterministic IDs without changing their meaning.

    Empty criteria remain legal for legacy/simple engineering work, but their
    absence is explicit and downstream evaluation must remain inconclusive.
    Criteria may be quantitative (metric/target/tolerance) or qualitative
    (a non-empty statement); downstream evaluation decides whether the
    corresponding evidence is sufficient.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        raise AcceptanceCriteriaError("acceptance_criteria must be an array")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(value, start=1):
        if isinstance(raw, str):
            item = {
                "statement": raw,
                "requires_code": True,
                "requires_test": True,
            }
        elif isinstance(raw, Mapping):
            item = dict(raw)
        else:
            raise AcceptanceCriteriaError(f"criterion {index} must be an object or non-empty string")

        metric = item.get("metric")
        target = item.get("target")
        tolerance = item.get("tolerance")
        statement = item.get("statement")
        if metric is not None:
            if not isinstance(metric, str) or not metric.strip():
                raise AcceptanceCriteriaError(f"criterion {index} metric must be a non-empty string")
            if target is None or isinstance(target, bool) or not isinstance(target, (str, int, float)):
                raise AcceptanceCriteriaError(f"criterion {index} target must be a string or finite number")
            if isinstance(target, float) and not math.isfinite(target):
                raise AcceptanceCriteriaError(f"criterion {index} target must be finite")
            if isinstance(target, str) and not target.strip():
                raise AcceptanceCriteriaError(f"criterion {index} target must not be blank")
            if tolerance is None or isinstance(tolerance, bool) or not isinstance(tolerance, (str, int, float)):
                raise AcceptanceCriteriaError(f"criterion {index} tolerance must be a string or finite number")
            if isinstance(tolerance, float) and not math.isfinite(tolerance):
                raise AcceptanceCriteriaError(f"criterion {index} tolerance must be finite")
            if isinstance(tolerance, str) and not tolerance.strip():
                raise AcceptanceCriteriaError(f"criterion {index} tolerance must not be blank")
            item["metric"] = metric.strip()
        elif not isinstance(statement, str) or not statement.strip():
            raise AcceptanceCriteriaError(
                f"criterion {index} requires metric/target/tolerance or a non-empty statement"
            )
        else:
            item["statement"] = statement.strip()

        for flag in ("required", "requires_code", "requires_test"):
            if flag in item and not isinstance(item[flag], bool):
                raise AcceptanceCriteriaError(f"criterion {index} {flag} must be boolean")
        for refs_field in ("evidence_refs", "test_ids"):
            if refs_field in item and (
                not isinstance(item[refs_field], list)
                or any(not isinstance(ref, str) or not ref.strip() for ref in item[refs_field])
            ):
                raise AcceptanceCriteriaError(f"criterion {index} {refs_field} must be an array of non-empty strings")
        if "evidence_pointer" in item:
            pointer = item["evidence_pointer"]
            if not _valid_evidence_pointer(pointer):
                raise AcceptanceCriteriaError(f"criterion {index} evidence_pointer must be a bounded JSON pointer")
            if "expected" not in item:
                raise AcceptanceCriteriaError(f"criterion {index} evidence_pointer requires expected")
            try:
                json.dumps(item["expected"], ensure_ascii=False, allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise AcceptanceCriteriaError(f"criterion {index} expected must be JSON-safe") from exc
        criterion_id = item.get("criterion_id", item.get("id"))
        if criterion_id is None:
            criterion_id = f"C{index:03d}"
        if not isinstance(criterion_id, str) or not criterion_id.strip():
            raise AcceptanceCriteriaError(f"criterion {index} has an invalid criterion_id")
        criterion_id = criterion_id.strip()
        if criterion_id in seen:
            raise AcceptanceCriteriaError(f"duplicate criterion_id: {criterion_id}")
        seen.add(criterion_id)
        item["criterion_id"] = criterion_id
        item.pop("id", None)
        if metric is not None:
            item["metric"] = metric.strip()
        normalized.append(item)
    return normalized


def acceptance_criteria_sha256(criteria: Any) -> str:
    """Return a stable digest of a canonical criteria list."""
    canonical = canonicalize_acceptance_criteria(criteria)
    try:
        payload = json.dumps(
            canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise AcceptanceCriteriaError(f"criteria must contain JSON-safe values: {exc}") from exc
    return hashlib.sha256(payload).hexdigest()


def verify_frozen_acceptance_criteria(criteria: Any, expected_sha256: str | None) -> bool:
    """Verify the stored snapshot against its immutable fingerprint."""
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        return False
    try:
        return acceptance_criteria_sha256(criteria) == expected_sha256.lower()
    except (AcceptanceCriteriaError, TypeError, ValueError):
        return False


def _exact_json_value(actual: Any, expected: Any) -> bool:
    """Preserve JSON value types at every level, not just the root."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _exact_json_value(actual[key], item) for key, item in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _exact_json_value(a, b) for a, b in zip(actual, expected)
        )
    return actual == expected


def criterion_evidence_matches(criterion: Mapping[str, Any], evidence: Mapping[str, Any]) -> bool:
    """Evaluate an exact, declared JSON-pointer evidence assertion.

    This is a reusable platform primitive: criteria remain authored by the
    task owner/domain adapter, while the harness enforces the frozen assertion
    without asking a reviewer model to infer whether a value is present.
    """
    pointer = criterion.get("evidence_pointer")
    if not _valid_evidence_pointer(pointer) or "expected" not in criterion:
        return False
    value: Any = evidence
    try:
        for token in pointer[1:].split("/"):
            token = token.replace("~1", "/").replace("~0", "~")
            if isinstance(value, Mapping):
                value = value[token]
            elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", token):
                value = value[int(token)]
            else:
                return False
    except (KeyError, IndexError, TypeError, ValueError):
        return False
    expected = criterion["expected"]
    try:
        return _exact_json_value(value, expected)
    except RecursionError:
        return False
