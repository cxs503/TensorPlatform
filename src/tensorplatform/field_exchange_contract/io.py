"""Payload serialisation: the wire format a payload travels in between solvers.

A payload is a plain JSON-serialisable dict (see :meth:`_BaseSolver.export`).
These helpers give it a stable round-trip so an exchange can be replayed from a
file exactly as it was handed over -- the contract is checked on the *received*
bytes, not on the in-memory object.
"""

from __future__ import annotations

import json
from typing import Any, Dict


def payload_to_dict(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise a payload to a JSON-safe dict (deep copy, ordered)."""
    return json.loads(json.dumps(payload, sort_keys=True))


def payload_from_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """Inverse of :func:`payload_to_dict` (identity for well-formed dicts)."""
    return json.loads(json.dumps(d, sort_keys=True))


def payload_to_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload_to_dict(payload), indent=2, sort_keys=True)


def payload_from_json(text: str) -> Dict[str, Any]:
    return payload_from_dict(json.loads(text))
