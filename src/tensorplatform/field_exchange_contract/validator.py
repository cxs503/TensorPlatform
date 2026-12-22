"""Contract validator: machine-checkable conformance of a payload to a contract.

A *payload* is what a solver actually hands over: the mesh it computed on, the
field values, and the boundary conditions it applied.  The validator answers
one question -- *does this payload honour the contract?* -- with a structured
verdict (per-check booleans + a list of violations) instead of a bare boolean,
so a failure is always explainable and auditable.

Checks (all domain-neutral, no baked thresholds):

- ``schema``    required keys present, correct types, contract version known;
- ``mesh``      family known, ``n_cells`` consistent, measures positive and
                finite, centres finite and ``d``-wide, box cells ``lo < hi``,
                polygons convex-ish (>= 3 finite vertices);
- ``fields``    every contracted field present, value count matches the mesh,
                all values finite, values inside the declared bounds;
- ``boundary``  every BC kind known, cell indices in range, no two BCs pin the
                same cell to different values (conflict).

The validator never *fixes* data; it only reports.  A payload that fails any
``error``-severity check is non-conformant (``ok == False``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from .contract import (
    BC_KINDS,
    CONTRACT_VERSION,
    FIELD_LAWS,
    MESH_FAMILIES,
    FieldExchangeContract,
)


@dataclass
class Violation:
    """One conformance failure (or warning)."""

    code: str
    message: str
    severity: str = "error"  # "error" | "warning"


@dataclass
class ValidationCheck:
    """Outcome of one named check group."""

    name: str
    passed: bool
    detail: str = ""


@dataclass
class ValidationResult:
    """Structured verdict of one validation run."""

    ok: bool
    checks: List[ValidationCheck] = field(default_factory=list)
    violations: List[Violation] = field(default_factory=list)

    @property
    def errors(self) -> List[Violation]:
        return [v for v in self.violations if v.severity == "error"]

    @property
    def warnings(self) -> List[Violation]:
        return [v for v in self.violations if v.severity == "warning"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "checks": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in self.checks],
            "violations": [
                {"code": v.code, "message": v.message, "severity": v.severity} for v in self.violations
            ],
        }


def _finite(x: float) -> bool:
    return math.isfinite(x)


class ContractValidator:
    """Validates contracts (self-consistency) and payloads (conformance)."""

    KNOWN_VERSIONS = (CONTRACT_VERSION,)

    # ------------------------------------------------------------------ contract
    def validate_contract(self, contract: FieldExchangeContract) -> ValidationResult:
        """Check the contract itself is well-formed (independent of any payload)."""
        violations: List[Violation] = []
        checks: List[ValidationCheck] = []

        if contract.contract_version not in self.KNOWN_VERSIONS:
            violations.append(
                Violation("contract.version", f"unknown contract_version {contract.contract_version!r}")
            )
        if not contract.solver_id:
            violations.append(Violation("contract.solver_id", "solver_id must be a non-empty string"))
        if not contract.fields:
            violations.append(Violation("contract.fields", "contract must declare at least one field"))
        names = [f.name for f in contract.fields]
        if len(set(names)) != len(names):
            violations.append(Violation("contract.fields.duplicate", f"duplicate field names: {names}"))
        for f in contract.fields:
            if f.law not in FIELD_LAWS:
                violations.append(Violation("contract.field.law", f"field {f.name!r}: unknown law {f.law!r}"))
            if f.bounds is not None and f.bounds[0] > f.bounds[1]:
                violations.append(
                    Violation("contract.field.bounds", f"field {f.name!r}: bounds lo > hi")
                )

        mesh_ok = self._check_mesh(contract.mesh, violations)
        checks.append(ValidationCheck("contract.mesh", mesh_ok))
        checks.append(
            ValidationCheck(
                "contract.schema",
                not any(v.code.startswith(("contract.version", "contract.solver_id", "contract.fields")) for v in violations),
            )
        )
        ok = not violations
        return ValidationResult(ok=ok, checks=checks, violations=violations)

    # ------------------------------------------------------------------ payload
    def validate_payload(
        self, payload: Dict[str, Any], contract: FieldExchangeContract
    ) -> ValidationResult:
        """Check a handed-over payload against the contract it claims to honour."""
        violations: List[Violation] = []
        checks: List[ValidationCheck] = []

        # -- schema -----------------------------------------------------------
        schema_ok = True
        for key in ("mesh", "fields", "solver_id"):
            if key not in payload:
                violations.append(Violation("payload.schema.missing", f"payload missing key {key!r}"))
                schema_ok = False
        if not schema_ok:
            checks.append(ValidationCheck("schema", False, "missing required keys"))
            return ValidationResult(ok=False, checks=checks, violations=violations)

        if payload["solver_id"] != contract.solver_id:
            violations.append(
                Violation(
                    "payload.schema.solver",
                    f"payload solver_id {payload['solver_id']!r} != contract solver_id {contract.solver_id!r}",
                )
            )
            schema_ok = False
        checks.append(ValidationCheck("schema", schema_ok))

        # -- mesh -------------------------------------------------------------
        mesh = payload["mesh"]
        mesh_ok = self._check_mesh(mesh, violations)
        checks.append(ValidationCheck("mesh", mesh_ok))
        n_cells = int(mesh.get("n_cells", -1))

        # -- fields -----------------------------------------------------------
        fields_ok = True
        declared = {f.name: f for f in contract.fields}
        got = payload.get("fields", {})
        for name, spec in declared.items():
            if name not in got:
                violations.append(Violation("payload.field.missing", f"contracted field {name!r} absent from payload"))
                fields_ok = False
                continue
            values = np.asarray(got[name], dtype=float).reshape(-1)
            if values.size != n_cells:
                violations.append(
                    Violation(
                        "payload.field.size",
                        f"field {name!r}: {values.size} values for {n_cells} cells",
                    )
                )
                fields_ok = False
                continue
            if not np.all(np.isfinite(values)):
                violations.append(Violation("payload.field.finite", f"field {name!r}: non-finite value present"))
                fields_ok = False
            if spec.bounds is not None:
                lo, hi = spec.bounds
                if np.any(values < lo) or np.any(values > hi):
                    violations.append(
                        Violation(
                            "payload.field.bounds",
                            f"field {name!r}: values outside declared bounds [{lo}, {hi}]",
                        )
                    )
                    fields_ok = False
        for name in got:
            if name not in declared:
                violations.append(
                    Violation("payload.field.undeclared", f"field {name!r} not declared in contract", severity="warning")
                )
        checks.append(ValidationCheck("fields", fields_ok))

        # -- boundary conditions ----------------------------------------------
        bc_ok = True
        bcs = payload.get("boundary_conditions", [])
        seen: Dict[int, tuple] = {}
        for bc in bcs:
            kind = bc.get("kind")
            if kind not in BC_KINDS:
                violations.append(Violation("payload.bc.kind", f"BC {bc.get('name')!r}: unknown kind {kind!r}"))
                bc_ok = False
            cells = bc.get("cells", [])
            for c in cells:
                if not isinstance(c, int) or c < 0 or (n_cells >= 0 and c >= n_cells):
                    violations.append(
                        Violation("payload.bc.index", f"BC {bc.get('name')!r}: cell index {c!r} out of range")
                    )
                    bc_ok = False
                    continue
                if kind in ("dirichlet", "neumann"):
                    key = (c, kind)
                    if key in seen and seen[key] != bc.get("value"):
                        violations.append(
                            Violation(
                                "payload.bc.conflict",
                                f"cell {c}: conflicting {kind} values {seen[key]} vs {bc.get('value')}",
                            )
                        )
                        bc_ok = False
                    seen[key] = bc.get("value")
        checks.append(ValidationCheck("boundary", bc_ok))

        ok = not any(v.severity == "error" for v in violations)
        return ValidationResult(ok=ok, checks=checks, violations=violations)

    # ------------------------------------------------------------------ helpers
    def _check_mesh(self, mesh: Any, violations: List[Violation]) -> bool:
        """Shared mesh consistency checks; ``mesh`` is a MeshSpec or a dict."""
        ok = True
        if isinstance(mesh, dict):
            family = mesh.get("family")
            dim = mesh.get("dim")
            n_cells = mesh.get("n_cells")
            measure = mesh.get("measure")
            centers = mesh.get("centers")
            lo = mesh.get("lo")
            hi = mesh.get("hi")
            polygons = mesh.get("polygons")
        else:  # MeshSpec
            family, dim, n_cells = mesh.family, mesh.dim, mesh.n_cells
            measure, centers = mesh.measure, mesh.centers
            lo, hi, polygons = mesh.lo, mesh.hi, mesh.polygons

        if family not in MESH_FAMILIES:
            violations.append(Violation("mesh.family", f"unknown family {family!r}"))
            ok = False
        if not isinstance(n_cells, int) or n_cells < 0:
            violations.append(Violation("mesh.n_cells", f"bad n_cells {n_cells!r}"))
            ok = False
            return ok

        measure = np.asarray(measure, dtype=float).reshape(-1) if measure is not None else np.array([])
        centers = np.asarray(centers, dtype=float) if centers is not None else np.array([])

        if measure.size != n_cells:
            violations.append(Violation("mesh.measure.size", f"{measure.size} measures for {n_cells} cells"))
            ok = False
        elif not np.all(np.isfinite(measure)) or np.any(measure <= 0.0):
            violations.append(Violation("mesh.measure.positive", "measures must be finite and > 0"))
            ok = False

        if centers.size == 0:
            violations.append(Violation("mesh.centers", "centres missing"))
            ok = False
        else:
            centers = centers.reshape(-1, centers.shape[-1]) if centers.ndim > 1 else centers.reshape(-1, 1)
            if centers.shape[0] != n_cells:
                violations.append(Violation("mesh.centers.size", f"{centers.shape[0]} centres for {n_cells} cells"))
                ok = False
            if not np.all(np.isfinite(centers)):
                violations.append(Violation("mesh.centers.finite", "non-finite centre coordinate"))
                ok = False
            if isinstance(dim, int) and centers.shape[1] != dim:
                violations.append(Violation("mesh.centers.dim", f"centres are {centers.shape[1]}-D, mesh is {dim}-D"))
                ok = False

        if family == "box":
            if lo is None or hi is None:
                violations.append(Violation("mesh.box.lo_hi", "box mesh requires lo and hi"))
                ok = False
            else:
                lo = np.asarray(lo, dtype=float)
                hi = np.asarray(hi, dtype=float)
                if lo.shape != (n_cells, dim) or hi.shape != (n_cells, dim):
                    violations.append(Violation("mesh.box.shape", "lo/hi must be (n_cells, dim)"))
                    ok = False
                elif not (np.all(np.isfinite(lo)) and np.all(np.isfinite(hi))):
                    violations.append(Violation("mesh.box.finite", "non-finite lo/hi coordinate"))
                    ok = False
                elif np.any(hi <= lo):
                    violations.append(Violation("mesh.box.order", "box cells require hi > lo per axis"))
                    ok = False
        elif family == "polygon":
            if polygons is None:
                violations.append(Violation("mesh.polygon.missing", "polygon mesh requires polygons"))
                ok = False
            else:
                if len(polygons) != n_cells:
                    violations.append(Violation("mesh.polygon.size", f"{len(polygons)} polygons for {n_cells} cells"))
                    ok = False
                for k, poly in enumerate(polygons):
                    arr = np.asarray(poly, dtype=float)
                    if arr.ndim != 2 or arr.shape[0] < 3:
                        violations.append(Violation("mesh.polygon.vertices", f"cell {k}: needs >= 3 vertices"))
                        ok = False
                        break
                    if not np.all(np.isfinite(arr)):
                        violations.append(Violation("mesh.polygon.finite", f"cell {k}: non-finite vertex"))
                        ok = False
                        break
        return ok
