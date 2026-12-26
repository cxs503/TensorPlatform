"""Bind registered platform capabilities from the packaged v1 declarations."""
from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from api.core.domain_provider import (
    DomainNotProvided,
    describe,
    load_registry,
    provide_domain,
    provided_names,
)

_DECLARATIONS = Path(__file__).resolve().parents[2] / "contracts" / "domain_bindings.v1.json"


@cache
def _declarations() -> dict[str, dict[str, str]]:
    try:
        doc = json.loads(_DECLARATIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DomainNotProvided(f"cannot load {_DECLARATIONS.name}") from exc
    if (
        not isinstance(doc, dict)
        or doc.get("contract") != "domain_bindings"
        or doc.get("version") != 1
        or not isinstance(doc.get("bindings"), dict)
    ):
        raise DomainNotProvided(f"invalid {_DECLARATIONS.name}")
    return doc["bindings"]


def bind_declared(name: str) -> Any:
    """Resolve a named reference, refusing an unrelated runtime registration."""
    spec = _declarations().get(name)
    if not isinstance(spec, dict) or not all(
        isinstance(spec.get(field), str) and spec[field] for field in ("target", "owner_repo")
    ):
        raise DomainNotProvided(f"missing or invalid binding for {name!r}")
    binding = {
        "target": spec["target"],
        "owner_repo": spec["owner_repo"],
        "source": _DECLARATIONS.name,
        "meta": {"as_reference": True},
    }
    if name not in provided_names():
        load_registry({name: binding})
    elif describe(name) != {"name": name, "expires": None, **binding}:
        raise DomainNotProvided(f"conflicting registration for {name!r}")
    return provide_domain(name)
