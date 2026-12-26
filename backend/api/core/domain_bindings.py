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


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """JSON's default last-write-wins rule could silently replace a guard."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise DomainNotProvided(f"duplicate key {key!r} in {_DECLARATIONS.name}")
        result[key] = value
    return result


def _token(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and not any(c.isspace() for c in value)


@cache
def _declarations(path: Path = _DECLARATIONS) -> dict[str, dict[str, str]]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (OSError, ValueError) as exc:
        raise DomainNotProvided(f"cannot load {path.name}") from exc
    if (
        not isinstance(doc, dict)
        or doc.get("contract") != "domain_bindings"
        or type(doc.get("version")) is not int
        or doc["version"] != 1
        or not _token(doc.get("owner_repo"))
        or not isinstance(doc.get("bindings"), dict)
        or not doc["bindings"]
    ):
        raise DomainNotProvided(f"invalid {path.name}")
    # Validate the complete document before registering even the first name.
    for name, spec in doc["bindings"].items():
        if (
            not _token(name)
            or not isinstance(spec, dict)
            or not _token(spec.get("owner_repo"))
            or not _token(spec.get("target"))
        ):
            raise DomainNotProvided(f"invalid binding for {name!r}")
        module, _, attr = spec["target"].partition(":")
        if not attr.isidentifier() or not all(part.isidentifier() for part in module.split(".")):
            raise DomainNotProvided(f"invalid target for {name!r}")
    return doc["bindings"]


def bind_declared(name: str) -> Any:
    """Resolve a named reference, refusing an unrelated runtime registration."""
    spec = _declarations().get(name)
    if spec is None:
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
