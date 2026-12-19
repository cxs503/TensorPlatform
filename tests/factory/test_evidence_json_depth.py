"""Explicit depth contract for digest-bound evidence; synthetic regression inputs."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools/factory'))
from evidence_gates import evaluate, reference, strict_json_loads


def nested(depth, kind):
    raw = b'0'
    for i in range(depth):
        if kind == 'object' or (kind == 'mixed' and i % 2 == 0):
            raw = b'{"x":' + raw + b'}'
        else:
            raw = b'[' + raw + b']'
    return raw


@pytest.mark.parametrize('kind', ['array', 'object', 'mixed'])
@pytest.mark.parametrize('depth', [127, 128])
def test_depth_boundary_accepts(kind, depth):
    assert strict_json_loads(nested(depth, kind)) is not None


@pytest.mark.parametrize('kind', ['array', 'object', 'mixed'])
@pytest.mark.parametrize('depth', [129, 200])
def test_overdepth_rejected(kind, depth):
    with pytest.raises(ValueError, match='JSON nesting'):
        strict_json_loads(nested(depth, kind))


def test_empty_container_counts_toward_depth():
    raw = b'[' * 128 + b'{}' + b']' * 128
    with pytest.raises(ValueError, match='JSON nesting'):
        strict_json_loads(raw)


def test_brackets_in_strings_do_not_count():
    raw = b'{"text":"' + b'[{' * 200 + b'"}'
    assert len(strict_json_loads(raw)['text']) == 400


def test_digest_bound_gate_rejects_unclaimed_overdepth_field(tmp_path):
    raw = b'{"n":3,"extra":' + nested(128, 'mixed') + b'}'
    (tmp_path / 'result.json').write_bytes(raw)
    claim = {'artifact': reference(tmp_path, 'result.json'),
             'pointer': '/n', 'expected': 3, 'unit': 'count'}
    result = evaluate(tmp_path, [claim], [])
    assert result['passed'] is False
    assert 'JSON nesting' in result['checks'][0]['reason']


def test_digest_bound_gate_accepts_at_limit(tmp_path):
    raw = b'{"n":3,"extra":' + nested(127, 'mixed') + b'}'
    (tmp_path / 'result.json').write_bytes(raw)
    claim = {'artifact': reference(tmp_path, 'result.json'),
             'pointer': '/n', 'expected': 3, 'unit': 'count'}
    assert evaluate(tmp_path, [claim], [])['passed'] is True
