"""Fail-closed pin input controls (temporary synthetic ledger, no science claim)."""
import json

import pytest

from tools.audit import ledger_paths as LP


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.delenv("TP_CAP_LEDGER", raising=False)
    for rel in (LP.PIN_REL,):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
    return tmp_path


@pytest.mark.parametrize("raw", [
    b"null", b"[]", b"{}", b"{", b"\xff",
    b'{"schema_version":"2.0"}',
    json.dumps({"sha256": "a" * 64}).encode(),
    json.dumps({"sha256": "z" * 64, "schema_version": "2.0"}).encode(),
    json.dumps({"sha256": "a" * 64, "schema_version": 2}).encode(),
    json.dumps({"sha256": "a" * 64, "schema_version": ""}).encode(),
])
def test_read_pin_rejects_malformed(world, raw):
    (world / LP.PIN_REL).write_bytes(raw)
    assert LP._read_pin(world) == (None, "PIN_INVALID")


def test_read_pin_missing_distinct_from_invalid(world):
    assert LP._read_pin(world) == (None, "PIN_MISSING")
    (world / LP.PIN_REL).mkdir()
    assert LP._read_pin(world) == (None, "PIN_INVALID")


def test_read_pin_symlink_is_invalid(world):
    (world / LP.PIN_REL).symlink_to(world / "absent")
    assert LP._read_pin(world) == (None, "PIN_INVALID")


def test_read_pin_accepts_well_formed_record(world):
    record = {"sha256": "a" * 64, "schema_version": "2.0"}
    (world / LP.PIN_REL).write_text(json.dumps(record))
    assert LP._read_pin(world) == (record, None)


def test_invalid_pin_blocks_gate_and_selfheal(world, monkeypatch):
    from tools.audit import ledger_contract_gate as GATE
    from tools.audit import ledger_selfheal as SH

    for rel in (LP.LEDGER_REL, LP.RESOLVED_REL):
        (world / rel).write_text('{"schema_version":"2.0","capabilities":[]}')
    p = world / LP.PIN_REL
    p.write_bytes(b"{}")
    ref = LP.resolve_ledger(world)
    assert ref["status"] == LP.STATUS_DEGRADED
    assert "PIN_INVALID" in ref["reasons"]
    assert "PIN_MISSING" not in ref["reasons"]
    # Controlled four-consumer input: even apparently healthy consumers cannot
    # override an invalid pin. This is not a live-consumer integration result.
    monkeypatch.setattr(LP, "consumer_refs", lambda: {
        n: {"sha256": ref["sha256"], "status": LP.STATUS_OK,
            "path": ref["path_rel"], "error": None} for n in LP.CONSUMERS})
    assert "C3_no_ledger_drift" in GATE.run(str(world))["failed"]
    assert SH.fix(world)["action_taken"] == SH.ACTION_REFUSED
    assert p.read_bytes() == b"{}"
    p.unlink()
    assert SH.fix(world)["action_taken"] == SH.ACTION_WROTE_PIN
    assert LP.resolve_ledger(world)["status"] == LP.STATUS_OK
    assert GATE.run(str(world))["verdict"] == "PASS"
