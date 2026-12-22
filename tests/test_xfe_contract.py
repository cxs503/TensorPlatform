"""Contract + validator tests for the cross-solver field exchange framework.

Positive: every synthetic solver's contract is self-consistent and its own
export conforms to its contract.  Negative: each corruption class must be
*caught* (a validator that passes garbage is a rubber stamp, not a gate).
"""

from __future__ import annotations

import copy
import os
import sys

import numpy as np
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from tensorplatform.field_exchange_contract import (  # noqa: E402
    ContractValidator,
    ElementSolver,
    LatticeSolver,
    VolumeSolver,
)


@pytest.fixture(scope="module")
def validator() -> ContractValidator:
    return ContractValidator()


@pytest.fixture(scope="module")
def solvers():
    return {
        "lattice": LatticeSolver(),
        "volume": VolumeSolver(),
        "element": ElementSolver(),
    }


# --------------------------------------------------------------------------- #
# Positive: contracts are self-consistent, exports conform
# --------------------------------------------------------------------------- #
class TestContractPositive:
    def test_all_contracts_self_validate(self, validator, solvers):
        for name, solver in solvers.items():
            res = validator.validate_contract(solver.contract())
            assert res.ok, f"{name}: {res.violations}"

    def test_all_exports_conform_to_own_contract(self, validator, solvers):
        for name, solver in solvers.items():
            payload = solver.export()
            res = validator.validate_payload(payload, solver.contract())
            assert res.ok, f"{name}: {res.violations}"
            assert res.checks[0].passed  # schema
            assert res.checks[1].passed  # mesh

    def test_mesh_measures_sum_to_domain(self, solvers):
        for name, solver in solvers.items():
            total = sum(solver.mesh.measure)
            assert total == pytest.approx(1.0, rel=1e-12), f"{name}: domain measure {total}"


# --------------------------------------------------------------------------- #
# Negative: each corruption class is caught
# --------------------------------------------------------------------------- #
class TestValidatorNegative:
    def _payload(self, solvers):
        return solvers["lattice"].export()

    def test_wrong_value_count_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["fields"]["q"] = p["fields"]["q"][:-1]  # drop one value
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.field.size" for v in res.errors)

    def test_nan_value_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["fields"]["q"][5] = float("nan")
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.field.finite" for v in res.errors)

    def test_out_of_bounds_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["fields"]["q"][0] = 99.0  # bounds are [0, 10]
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.field.bounds" for v in res.errors)

    def test_missing_field_fails(self, validator, solvers):
        p = self._payload(solvers)
        del p["fields"]["e"]
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.field.missing" for v in res.errors)

    def test_solver_id_mismatch_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["solver_id"] = "impostor"
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.schema.solver" for v in res.errors)

    def test_bc_index_out_of_range_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["boundary_conditions"][0]["cells"] = [p["mesh"]["n_cells"] + 7]
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.bc.index" for v in res.errors)

    def test_conflicting_bc_fails(self, validator, solvers):
        p = self._payload(solvers)
        cell = p["boundary_conditions"][0]["cells"][0]
        p["boundary_conditions"].append(
            {"name": "rival_pin", "kind": "dirichlet", "cells": [cell], "value": 3.5}
        )
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.bc.conflict" for v in res.errors)

    def test_nonpositive_measure_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["mesh"]["measure"][3] = 0.0
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "mesh.measure.positive" for v in res.errors)

    def test_box_order_violation_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["mesh"]["hi"][0][0] = p["mesh"]["lo"][0][0] - 1e-3  # hi < lo
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "mesh.box.order" for v in res.errors)

    def test_unknown_bc_kind_fails(self, validator, solvers):
        p = self._payload(solvers)
        p["boundary_conditions"][0]["kind"] = "magnetic"
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert not res.ok
        assert any(v.code == "payload.bc.kind" for v in res.errors)

    def test_undeclared_field_is_warning_not_error(self, validator, solvers):
        p = self._payload(solvers)
        p["fields"]["ghost"] = [1.0] * p["mesh"]["n_cells"]
        res = validator.validate_payload(p, solvers["lattice"].contract())
        assert res.ok  # warning only
        assert any(v.code == "payload.field.undeclared" and v.severity == "warning" for v in res.violations)
