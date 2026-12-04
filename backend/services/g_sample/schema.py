"""G-SAMPLE schema loading, profile merging and record validation.

The base schema (``schemas/g_sample.schema.json``) is structural and
domain-neutral.  Domain-specific constraints — which input keys a corpus
must carry, physical ranges, id conventions — are *data*: JSON Schema
fragments (profiles) merged into the base at validation time.  Nothing in
this module names a discipline or a geometry class.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping

import jsonschema

SCHEMA_VERSION = "g-sample/1.0"
DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[3] / "schemas" / "g_sample.schema.json"
)


def load_schema(path: str | Path = DEFAULT_SCHEMA_PATH) -> Dict[str, Any]:
    """Load a JSON Schema document and check it is a valid draft 2020-12 schema."""
    schema = json.loads(Path(path).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


def _deep_merge(dst: Dict[str, Any], src: Dict[str, Any]) -> None:
    for key, value in src.items():
        if isinstance(value, dict) and isinstance(dst.get(key), dict):
            _deep_merge(dst[key], value)
        else:
            dst[key] = copy.deepcopy(value)


def merge_profile(base: Mapping[str, Any],
                  profile: Mapping[str, Any] | None) -> Dict[str, Any]:
    """Merge a profile fragment into the base schema.

    Profile shape (all sections optional)::

        {"properties": {...}, "required": [...], "allOf": [...]}

    Property entries are deep-merged (profile wins on scalar conflicts),
    ``required`` lists are unioned and ``allOf`` fragments are appended.
    The base mapping is never mutated; the result is a fresh document that
    is itself a valid draft 2020-12 schema.
    """
    merged = copy.deepcopy(dict(base))
    if not profile:
        return merged
    props = profile.get("properties") or {}
    if props:
        merged_props = merged.setdefault("properties", {})
        for key, frag in props.items():
            if (key in merged_props and isinstance(merged_props[key], dict)
                    and isinstance(frag, dict)):
                _deep_merge(merged_props[key], frag)
            else:
                merged_props[key] = copy.deepcopy(frag)
    required = profile.get("required")
    if required:
        base_required = list(merged.get("required") or [])
        merged["required"] = base_required + [
            r for r in required if r not in base_required
        ]
    all_of = profile.get("allOf")
    if all_of:
        merged.setdefault("allOf", []).extend(copy.deepcopy(all_of))
    jsonschema.Draft202012Validator.check_schema(merged)
    return merged


def make_validator(schema: Mapping[str, Any]) -> jsonschema.Draft202012Validator:
    return jsonschema.Draft202012Validator(schema)


def validate_record(record: Mapping[str, Any],
                    schema: Mapping[str, Any]) -> List[str]:
    """Validate one record; return the list of error messages (empty = valid)."""
    validator = make_validator(schema)
    errors = sorted(validator.iter_errors(record),
                    key=lambda e: list(e.absolute_path))
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in errors
    ]
