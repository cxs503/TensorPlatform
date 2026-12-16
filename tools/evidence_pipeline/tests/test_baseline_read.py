import json
import pytest
from tools.evidence_pipeline.regression import load_baseline

NODE = 'bench'
GOOD = {'schema': 'evidence-pipeline/baseline/1', 'node': NODE, 'metrics': {'x': 0.1}}


@pytest.mark.parametrize('raw', [b'{', b'null', b'[]', b'{}', b'\xff',
    b'{"schema":"evidence-pipeline/baseline/1","node":"other","metrics":{"x":1}}',
    b'{"schema":"wrong","node":"bench","metrics":{"x":1}}',
    b'{"schema":"evidence-pipeline/baseline/1","node":"bench","metrics":{}}',
    b'{"schema":"evidence-pipeline/baseline/1","node":"bench","metrics":{"x":NaN}}',
    b'{"schema":"evidence-pipeline/baseline/1","node":"bench","metrics":{"x":1e999}}',
    b'{"schema":"evidence-pipeline/baseline/1","node":"bench","metrics":{"x":true}}',
    b'{"schema":"evidence-pipeline/baseline/1","node":"bench","metrics":{"x":1,"x":2}}'])
def test_corrupt_baseline_rejected(tmp_path, raw):
    p = tmp_path / 'baseline.json'
    p.write_bytes(raw)
    with pytest.raises(ValueError):
        load_baseline(p, NODE)
    assert p.read_bytes() == raw


def test_directory_rejected(tmp_path):
    with pytest.raises(ValueError):
        load_baseline(tmp_path, NODE)


def test_dangling_symlink_rejected(tmp_path):
    p = tmp_path / 'baseline.json'
    p.symlink_to(tmp_path / 'missing')
    with pytest.raises(ValueError):
        load_baseline(p, NODE)


def test_absent(tmp_path):
    assert load_baseline(tmp_path / 'missing.json', NODE) is None


def test_valid(tmp_path):
    p = tmp_path / 'baseline.json'
    p.write_text(json.dumps(GOOD))
    assert load_baseline(p, NODE) == GOOD


@pytest.mark.parametrize('raw', [b'{', b'null', b'{}', b'[]'])
@pytest.mark.parametrize('update_baseline,accept_drift', [(False, False), (True, True)])
def test_runner_preserves_corrupted_baseline(tmp_path, raw, update_baseline, accept_drift):
    import helpers

    bench = 'syn-alpha-quadrature'
    cfg_path = helpers.localise(bench, tmp_path)
    out_dir = tmp_path / 'runs'
    baseline = tmp_path / 'baselines' / f'{bench}.json'
    first = helpers.run(cfg_path, out_dir, update_baseline=True)
    assert first.status == 'pass'
    baseline.write_bytes(raw)
    result = helpers.run(cfg_path, out_dir, update_baseline=update_baseline,
                         accept_drift=accept_drift)
    assert result.verdict['passed'] and result.ingest['passed']
    assert result.status == 'regression_fail'
    assert result.exit_code == 4
    assert result.regression['decision']['classification'] == 'drift_unverified'
    assert result.regression['comparison']['invalid']
    assert not result.regression['baseline_updated']
    assert not result.regression['reblessed']
    assert baseline.read_bytes() == raw
    assert result.ledger.verify_chain()
    assert len(result.attempts) == 1
    record = helpers.load_json(helpers.record_of(out_dir, bench))
    assert record['regression']['baseline_path'] == str(baseline)
    assert record['status'] == 'regression_fail'
