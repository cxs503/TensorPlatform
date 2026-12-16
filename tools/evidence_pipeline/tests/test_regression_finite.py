"""Regression evidence must never certify invalid numerical observations."""
import math

import pytest

from tools.evidence_pipeline.regression import compare, decide


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf'), True, '1', 10**400])
@pytest.mark.parametrize('side', ['baseline', 'current'])
def test_bad_measurement(bad, side):
    current, baseline = {'x': 1.0, 'ok': 2.0}, {'x': 1.0, 'ok': 2.0}
    (baseline if side == 'baseline' else current)['x'] = bad
    result = compare(current, baseline, 1e-6)
    assert not result['within_tolerance']
    assert 'x' in result['drifted']
    assert math.isinf(result['max_rel_drift'])
    decision = decide(result, [{'payload_digest': 'same'}] * 2, True)
    assert not decision['passed']
    assert decision['classification'] == 'drift_unverified'


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -1.0, True])
@pytest.mark.parametrize('control', ['tol', 'floor'])
def test_bad_control(bad, control):
    result = compare({'x': 2.0}, {'x': 1.0}, bad if control == 'tol' else 1e-6,
                     {'x': bad} if control == 'floor' else None)
    assert not result['within_tolerance']
    assert not decide(result, [{'payload_digest': 'same'}] * 2, True)['passed']
    assert decide(result, [{'payload_digest': 'same'}] * 2, True)['classification'] == 'drift_unverified'


def test_overflowed_difference():
    result = compare({'x': 1e308}, {'x': -1e308}, 1e-6)
    assert not result['within_tolerance']
    assert decide(result, [{'payload_digest': 'same'}] * 2, True)['classification'] == 'drift_unverified'


def test_invalid_first_run():
    result = compare({'x': float('nan')}, {}, 1e-6)
    assert not decide(result, [], False)['passed']


def test_missing_metric_not_hidden_by_finite_max():
    result = compare({'x': 1.0}, {'x': 1.0, 'missing': 2.0}, 1e-6)
    assert not result['within_tolerance']
    assert math.isinf(result['max_rel_drift'])


def test_first_valid_run():
    assert decide(compare({'x': 1.0}, {}, 1e-6), [], False)['classification'] == 'no_baseline'


def test_finite_near_zero_and_signed_metrics():
    result = compare({'x': 2e-16, 'signed': -2.0}, {'x': 0.0, 'signed': -2.0}, 1e-6, {'x': 1e-9})
    assert result['within_tolerance']
    assert result['max_rel_drift'] == pytest.approx(2e-7)
    assert decide(result, [], True)['classification'] == 'stable'


def test_legitimate_reproducible_drift():
    result = compare({'x': 2.0}, {'x': 1.0}, 1e-6)
    assert decide(result, [{'payload_digest': 'same'}] * 2, True)['classification'] == 'drift_reproducible'
