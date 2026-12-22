"""Config loader for verifiability_lint.

The rule set is fully externalized: changing detection patterns or admission
thresholds requires editing ONLY the JSON file, never this code (C5).
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

SCHEMA_VERSION = "verifiability-lint-rules/1.0"

# Repo-root relative default. Overridable via env or explicit path (C5: config is external).
_ENV_KEY = "VERIFIABILITY_LINT_CONFIG"


def default_config_path() -> str:
    env = os.environ.get(_ENV_KEY)
    if env:
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(here, os.pardir, os.pardir))
    return os.path.join(repo_root, "config", "verifiability_lint", "rules.v1.json")


def _compile(spec: dict[str, Any]) -> list[re.Pattern]:
    return [re.compile(p, re.IGNORECASE) for p in spec.get("any_of", [])]


def load_rules(path: str | None = None) -> dict[str, Any]:
    """Load + compile the external rule set. Fresh object each call (no shared state)."""
    p = os.path.abspath(path or default_config_path())
    with open(p, encoding="utf-8") as fh:
        raw = json.load(fh)
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"unsupported schema_version {raw.get('schema_version')!r}, want {SCHEMA_VERSION!r}"
        )
    elements = {}
    for name, spec in raw["elements"].items():
        elements[name] = {"patterns": _compile(spec), "description": spec.get("description", "")}
    return {
        "schema_version": raw["schema_version"],
        "elements": elements,
        "element_order": list(raw["elements"].keys()),
        "admission": dict(raw["admission"]),
        "raw": raw,
    }
