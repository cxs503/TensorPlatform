"""An audit-only execution must never authorize production evidence."""
import pytest

import helpers


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("update,accept", [(False, False), (True, False), (True, True)])
def test_audit_only_cannot_accept_or_write_baseline(tmp_path, existing, update, accept):
    node = "syn-alpha-quadrature"
    cfg = helpers.localise(node, tmp_path)
    baseline = tmp_path / "baselines" / f"{node}.json"
    if existing:
        first = helpers.run(cfg, tmp_path / "verified", update_baseline=True)
        assert first.status == "pass"
    before = baseline.read_bytes() if baseline.exists() else None
    out = tmp_path / "audit"
    result = helpers.run(cfg, out, replay_ingest=False,
                         update_baseline=update, accept_drift=accept)
    assert result.verdict["passed"]
    assert result.status == "ingest_rejected"
    assert result.exit_code == 3
    assert not result.ingest["passed"]
    assert any(c["id"] == "runner_replay_required" and not c["passed"]
               for c in result.ingest["checks"])
    assert result.ledger.verify_chain()
    record = helpers.load_json(helpers.record_of(out, node))
    assert record["status"] == "ingest_rejected"
    assert record["exit_code"] == 3
    assert not record["ingest"]["passed"]
    assert not result.regression
    if before is None:
        assert not baseline.exists()
    else:
        assert baseline.read_bytes() == before


def test_replayed_run_still_accepts_and_writes_baseline(tmp_path):
    node = "syn-alpha-quadrature"
    cfg = helpers.localise(node, tmp_path)
    result = helpers.run(cfg, tmp_path / "runs", update_baseline=True)
    assert result.status == "pass"
    assert result.ingest["passed"]
    assert (tmp_path / "baselines" / f"{node}.json").exists()
    assert result.ledger.verify_chain()
