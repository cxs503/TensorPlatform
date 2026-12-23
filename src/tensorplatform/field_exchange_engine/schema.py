"""FieldExchange JSON schema and machine validation (domain-neutral).

The contract is a plain JSON-serialisable dictionary describing one
cross-solver field exchange:

* ``source`` / ``target`` — solver id plus a mesh description
  (``structured`` grid, ``unstructured`` convex-polygon mesh or
  ``particles`` set);
* ``fields`` — the exchanged quantities: name, type (``scalar`` /
  ``vector``), conservation law (``density`` / ``extensive`` / ``scalar``)
  and optional physical bounds;
* ``mapping`` — the mapping method (``nearest`` / ``volume_weighted`` /
  ``mortar`` / ``rbf``) and the conservation correction
  (``none`` / ``global_scale`` / ``bounded``);
* ``conservation`` — the relative tolerance the caller commits to.

Validation is a pure function of the payload: required keys, enum values,
mesh self-consistency (cell counts, positive measures, dimension match) and
field/contract coherence.  It never mutates the payload and never bakes in a
domain threshold — the tolerance is *declared* here and *enforced* by the
caller.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List

__all__ = [
    "MappingMethod",
    "ConservationLaw",
    "FieldType",
    "MeshType",
    "FIELD_EXCHANGE_SCHEMA",
    "ContractError",
    "validate_contract",
]


class ContractError(ValueError):
    """Raised when a FieldExchange contract fails machine validation."""

    def __init__(self, violations: List[str]):
        self.violations = list(violations)
        super().__init__("contract validation failed: " + "; ".join(self.violations))


class MappingMethod(str, Enum):
    NEAREST = "nearest"
    VOLUME_WEIGHTED = "volume_weighted"
    MORTAR = "mortar"
    RBF = "rbf"


class ConservationLaw(str, Enum):
    DENSITY = "density"
    EXTENSIVE = "extensive"
    SCALAR = "scalar"

    @property
    def conserves_total(self) -> bool:
        return self is not ConservationLaw.SCALAR


class FieldType(str, Enum):
    SCALAR = "scalar"
    VECTOR = "vector"


class MeshType(str, Enum):
    STRUCTURED = "structured"
    UNSTRUCTURED = "unstructured"
    PARTICLES = "particles"


# --------------------------------------------------------------------------- #
# JSON Schema (draft-07) — the machine-readable contract shape
# --------------------------------------------------------------------------- #
FIELD_EXCHANGE_SCHEMA: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "FieldExchange",
    "type": "object",
    "required": ["contract_version", "source", "target", "fields", "mapping"],
    "additionalProperties": True,
    "properties": {
        "contract_version": {"type": "string", "minLength": 1},
        "source": {"$ref": "#/definitions/side"},
        "target": {"$ref": "#/definitions/side"},
        "fields": {
            "type": "array",
            "minItems": 1,
            "items": {"$ref": "#/definitions/field"},
        },
        "mapping": {
            "type": "object",
            "required": ["method"],
            "properties": {
                "method": {
                    "type": "string",
                    "enum": [m.value for m in MappingMethod],
                },
                "correction": {
                    "type": "string",
                    "enum": ["none", "global_scale", "bounded"],
                },
                "rbf_kernel": {
                    "type": "string",
                    "enum": ["thin_plate", "gaussian"],
                },
                "rbf_shape": {"type": "number", "exclusiveMinimum": 0},
            },
        },
        "conservation": {
            "type": "object",
            "properties": {
                "relative_tolerance": {"type": "number", "exclusiveMinimum": 0},
            },
        },
    },
    "definitions": {
        "side": {
            "type": "object",
            "required": ["solver_id", "mesh"],
            "properties": {
                "solver_id": {"type": "string", "minLength": 1},
                "mesh": {"$ref": "#/definitions/mesh"},
            },
        },
        "mesh": {
            "type": "object",
            "required": ["type", "dim"],
            "properties": {
                "type": {"type": "string", "enum": [m.value for m in MeshType]},
                "dim": {"type": "integer", "minimum": 1, "maximum": 3},
                "n_cells": {"type": "integer", "minimum": 1},
                # structured
                "shape": {"type": "array", "items": {"type": "integer", "minimum": 1}},
                "lo": {"type": "array", "items": {"type": "number"}},
                "hi": {"type": "array", "items": {"type": "number"}},
                # unstructured
                "polygons": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "array",
                        "minItems": 3,
                        "items": {
                            "type": "array",
                            "minItems": 2,
                            "maxItems": 2,
                            "items": {"type": "number"},
                        },
                    },
                },
                # particles
                "positions": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "number"},
                    },
                },
                "volumes": {"type": "array", "items": {"type": "number", "exclusiveMinimum": 0}},
            },
        },
        "field": {
            "type": "object",
            "required": ["name", "type", "law"],
            "properties": {
                "name": {"type": "string", "minLength": 1},
                "type": {"type": "string", "enum": [t.value for t in FieldType]},
                "law": {"type": "string", "enum": [l.value for l in ConservationLaw]},
                "components": {"type": "integer", "minimum": 1},
                "bounds": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 2,
                    "items": {"type": "number"},
                },
            },
        },
    },
}


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def _try_jsonschema(contract: Dict[str, Any]) -> List[str]:
    """Draft-07 validation when jsonschema is importable; [] otherwise."""
    try:
        import jsonschema
    except Exception:  # pragma: no cover - jsonschema is a hard dep in CI
        return []
    v = jsonschema.Draft7Validator(FIELD_EXCHANGE_SCHEMA)
    out: List[str] = []
    for err in sorted(v.iter_errors(contract), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "<root>"
        out.append(f"schema:{loc}: {err.message}")
    return out


def _check_side(contract: Dict[str, Any], key: str, violations: List[str]) -> None:
    side = contract.get(key)
    if not isinstance(side, dict):
        violations.append(f"{key}: missing or not an object")
        return
    mesh = side.get("mesh")
    if not isinstance(mesh, dict):
        violations.append(f"{key}.mesh: missing")
        return
    mtype = mesh.get("type")
    dim = mesh.get("dim")
    if mtype == MeshType.STRUCTURED.value:
        shape = mesh.get("shape")
        if not (isinstance(shape, list) and len(shape) == dim):
            violations.append(f"{key}.mesh.shape: must have {dim} entries")
        else:
            n = 1
            for s in shape:
                n *= int(s)
            if mesh.get("n_cells") not in (None, n):
                violations.append(f"{key}.mesh.n_cells: inconsistent with shape")
        lo, hi = mesh.get("lo"), mesh.get("hi")
        if not (isinstance(lo, list) and isinstance(hi, list) and len(lo) == dim and len(hi) == dim):
            violations.append(f"{key}.mesh: structured mesh needs lo/hi of length {dim}")
        elif any(h <= l for h, l in zip(hi, lo)):
            violations.append(f"{key}.mesh: structured mesh needs hi > lo")
    elif mtype == MeshType.UNSTRUCTURED.value:
        polys = mesh.get("polygons")
        if not (isinstance(polys, list) and len(polys) >= 1):
            violations.append(f"{key}.mesh.polygons: missing or empty")
        else:
            if mesh.get("n_cells") not in (None, len(polys)):
                violations.append(f"{key}.mesh.n_cells: inconsistent with polygons")
            if dim != 2:
                violations.append(f"{key}.mesh: unstructured polygon mesh is 2-D only")
    elif mtype == MeshType.PARTICLES.value:
        pos = mesh.get("positions")
        if not (isinstance(pos, list) and len(pos) >= 1):
            violations.append(f"{key}.mesh.positions: missing or empty")
        else:
            if mesh.get("n_cells") not in (None, len(pos)):
                violations.append(f"{key}.mesh.n_cells: inconsistent with positions")
            vols = mesh.get("volumes")
            if vols is not None:
                if not (isinstance(vols, list) and len(vols) == len(pos)):
                    violations.append(f"{key}.mesh.volumes: length must match positions")
                elif any(v <= 0 for v in vols):
                    violations.append(f"{key}.mesh.volumes: every volume must be > 0")


def validate_contract(contract: Dict[str, Any]) -> None:
    """Machine-validate a FieldExchange contract; raise :class:`ContractError`.

    Two layers: (1) JSON-Schema draft-07 shape check; (2) cross-field
    coherence (dimension match between sides, field component counts,
    bounds ordering).  A passing contract is *admissible*, not *correct*:
    conservation is measured by the engine, never assumed here.
    """
    violations: List[str] = []
    if not isinstance(contract, dict):
        raise ContractError(["contract: not an object"])
    violations.extend(_try_jsonschema(contract))

    for key in ("source", "target"):
        _check_side(contract, key, violations)

    src = contract.get("source", {})
    tgt = contract.get("target", {})
    if isinstance(src, dict) and isinstance(tgt, dict):
        ms, mt = src.get("mesh", {}), tgt.get("mesh", {})
        if isinstance(ms, dict) and isinstance(mt, dict) and ms.get("dim") != mt.get("dim"):
            violations.append(f"dim: source {ms.get('dim')} != target {mt.get('dim')}")

    fields = contract.get("fields", [])
    seen = set()
    for f in fields:
        if not isinstance(f, dict):
            continue
        name = f.get("name")
        if name in seen:
            violations.append(f"fields: duplicate name {name!r}")
        seen.add(name)
        if f.get("type") == FieldType.VECTOR.value and f.get("components") in (None, 1):
            # vector fields default to the mesh dimension; flag only explicit 1
            if f.get("components") == 1:
                violations.append(f"fields[{name}]: vector field with 1 component")
        b = f.get("bounds")
        if isinstance(b, list) and len(b) == 2 and b[0] > b[1]:
            violations.append(f"fields[{name}]: bounds lo > hi")

    if violations:
        raise ContractError(violations)
