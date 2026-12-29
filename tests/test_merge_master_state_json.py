import io
import json

import pytest

from tools.merge_master.state_json import load_state_json


@pytest.mark.parametrize("raw", [
    '{"decided":{},"decided":{"TensorPlatform#1":{}}}',
    '{"writeback_pending":{"TensorPlatform#1":{"sha":"a","sha":"b"}}}',
    '{"observed_merge_receipts":{"TensorPlatform#1":{},"TensorPlatform#1":{}}}',
    '{"x": [{"mission_id":1,"mission_id":2}]}',
    '{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}', '{"x": 1e999}',
    'null', '[]', '{"writeback_pending":',
])
def test_ambiguous_or_invalid_durable_state_is_rejected(raw):
    with pytest.raises(ValueError):
        load_state_json(io.StringIO(raw))


def test_existing_valid_receipt_file_roundtrips(tmp_path):
    state = {"writeback_pending": {"TensorPlatform#42": {
        "sha": "a" * 40, "merge_commit": "b" * 40,
        "mission_id": 23, "note": "待复核"}}, "decided": {},
        "metrics": {"elapsed": 1.25, "retries": 0}}
    path = tmp_path / "state.json"
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    original = path.read_bytes()
    with path.open(encoding="utf-8") as stream:
        assert load_state_json(stream) == state
    assert path.read_bytes() == original


def test_corrupt_existing_file_is_not_rewritten(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"decided":{},"decided":null}', encoding="utf-8")
    original = path.read_bytes()
    # Show why the previous standard decoder was unsafe for durable state.
    assert json.loads(original) == {"decided": None}
    with path.open(encoding="utf-8") as stream, pytest.raises(ValueError):
        load_state_json(stream)
    assert path.read_bytes() == original
