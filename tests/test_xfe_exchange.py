"""Three-solver field exchange: the machine-acceptable acceptance tests.

Three exchanges across three discretisation families:

    lattice (box 40x40)  -> volume  (box 20x20)
    volume  (box 20x20)  -> element (polygon 10x10)
    element (polygon)    -> lattice (box 40x40)

Each exchange must (a) pass contract validation on both ends (100% pass rate)
and (b) conserve both declared fields to within the 1% gate.  Conservation is
*measured* from the exchanged totals, never asserted.
"""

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
)

CONSERVATION_GATE = 0.01  # 1% -- the acceptance tolerance, owned by the test


@pytest.fixture(scope="module")
def exchange() -> FieldExchange:
    return FieldExchange(operator="overlap")


@pytest.fixture(scope="module")
def solvers():
    return {
        "lattice": LatticeSolver(),
        "volume": VolumeSolver(),
        "element": ElementSolver(),
    }


# The three ordered exchanges (source, destination).
EXCHANGES = [
    ("lattice", "volume"),
    ("volume", "element"),
    ("element", "lattice"),
]


@pytest.mark.parametrize("src_name,dst_name", EXCHANGES)
def test_exchange_contract_passes(exchange, solvers, src_name, dst_name):
    src, dst = solvers[src_name], solvers[dst_name]
    result = exchange.exchange(src.export(), src.contract(), dst.contract())
    assert result.contract_pass, (
        f"{src_name}->{dst_name}: contract failed; "
        f"src={result.source_validation.violations} dst={result.dest_validation.violations}"
    )
    assert result.ok


@pytest.mark.parametrize("src_name,dst_name", EXCHANGES)
def test_exchange_conserves_fields(exchange, solvers, src_name, dst_name):
    src, dst = solvers[src_name], solvers[dst_name]
    result = exchange.exchange(src.export(), src.contract(), dst.contract())
    for field_name in ("q", "e"):
        err = result.conservation[field_name]
        assert err <= CONSERVATION_GATE, (
            f"{src_name}->{dst_name} field {field_name}: conservation error {err:.3e} > {CONSERVATION_GATE}"
        )
    assert result.max_conservation_error <= CONSERVATION_GATE


def test_contract_pass_rate_is_total(exchange, solvers):
    """All three exchanges pass contract validation -> 100% pass rate."""
    passed = 0
    for src_name, dst_name in EXCHANGES:
        src, dst = solvers[src_name], solvers[dst_name]
        result = exchange.exchange(src.export(), src.contract(), dst.contract())
        passed += int(result.contract_pass)
    rate = passed / len(EXCHANGES)
    assert rate == pytest.approx(1.0), f"contract pass rate {rate} < 1.0"


def test_destination_import_accepts_exchanged_payload(exchange, solvers):
    """The destination solver's own import() accepts what the exchange produced."""
    src, dst = solvers["lattice"], solvers["volume"]
    result = exchange.exchange(src.export(), src.contract(), dst.contract())
    res = dst.import_(result.dest_payload)
    assert res.ok, f"destination import rejected exchanged payload: {res.violations}"


def test_exchange_is_deterministic(exchange, solvers):
    src, dst = solvers["volume"], solvers["element"]
    r1 = exchange.exchange(src.export(), src.contract(), dst.contract())
    r2 = exchange.exchange(src.export(), src.contract(), dst.contract())
    assert r1.conservation == r2.conservation
    assert r1.max_conservation_error == r2.max_conservation_error
