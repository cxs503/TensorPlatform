"""Wire-format tests: the payload must survive a JSON round-trip unchanged,
and an exchange replayed from serialised bytes must give identical numbers."""

from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from tensorplatform.field_exchange_contract import (  # noqa: E402
    ElementSolver,
    FieldExchange,
    LatticeSolver,
    VolumeSolver,
    payload_from_json,
    payload_to_json,
)


def test_payload_json_roundtrip_is_stable():
    solver = VolumeSolver()
    payload = solver.export()
    text = payload_to_json(payload)
    back = payload_from_json(text)
    assert back == payload


def test_exchange_replayed_from_json_matches_inmemory():
    src, dst = LatticeSolver(), VolumeSolver()
    fx = FieldExchange()

    r_mem = fx.exchange(src.export(), src.contract(), dst.contract())

    wire = payload_from_json(payload_to_json(src.export()))
    r_wire = fx.exchange(wire, src.contract(), dst.contract())

    assert r_wire.conservation == r_mem.conservation
    assert r_wire.max_conservation_error == r_mem.max_conservation_error
    assert r_wire.contract_pass is True


def test_all_three_solvers_roundtrip():
    for solver in (LatticeSolver(), VolumeSolver(), ElementSolver()):
        back = payload_from_json(payload_to_json(solver.export()))
        assert back == solver.export()
