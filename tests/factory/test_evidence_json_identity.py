"""Regression fixtures for ambiguous structured evidence; not scientific results."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools/factory'))
from evidence_gates import evaluate, reference


@pytest.mark.parametrize('raw', [
    b'{"n":99,"n":3}',
    b'{"n":3,"nested":{"x":1,"x":2}}',
    br'{"n":99,"\u006e":3}',
    b'{"n":3,"other":NaN}',
    b'{"n":3,"other":Infinity}',
    b'{"n":3,"other":-Infinity}',
    b'{"n":3,"other":1e999}',
    b'{"n":3,"other":-1e999}',
])
def test_ambiguous_or_nonfinite_evidence_rejected(tmp_path, raw):
    (tmp_path / 'result.json').write_bytes(raw)
    claim = {'artifact': reference(tmp_path, 'result.json'),
             'pointer': '/n', 'expected': 3, 'unit': 'count'}
    gate = evaluate(tmp_path, [claim], [])
    assert gate['passed'] is False
    assert gate['checks'][0]['passed'] is False


@pytest.mark.parametrize('raw', [
    b'{"n":3,"other":-1.25e2}',
    b'{"n":3,"nested":[{"x":1},{"x":2}]}',
    br'{"\u006e":3,"other":"NaN"}',
])
def test_unambiguous_finite_evidence_accepted(tmp_path, raw):
    (tmp_path / 'result.json').write_bytes(raw)
    claim = {'artifact': reference(tmp_path, 'result.json'),
             'pointer': '/n', 'expected': 3, 'unit': 'count'}
    assert evaluate(tmp_path, [claim], [])['passed'] is True
