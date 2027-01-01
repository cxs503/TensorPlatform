"""Compare response classification; no live GitHub mutation or science claim."""
import pytest
from ops.taskplane.tp_pusher import _substance_response, _record_substance_hold


@pytest.mark.parametrize("status,data", [
    (403, {"message": "Resource not accessible by integration"}),
    (429, {"message": "rate limit"}),
    (503, {}),
    (200, {}),
    (200, {"files": None}),
    (200, {"files": [{"filename": "docs/a.md", "additions": 1}]}),
    (200, {"files": [{"filename": "src/a.py", "additions": -1, "deletions": 9}]}),
])
def test_incomplete_compare_is_retryable(status, data):
    decision, note = _substance_response(status, data)
    assert decision is None
    rec = {"status": "pushed"}
    assert _record_substance_hold(rec, note)
    assert rec["status"] == "pushed" and "pr" not in rec
    assert not _record_substance_hold(rec, note)


def test_complete_compare_retains_existing_policy():
    docs = {"filename": "docs/a.md", "additions": 10, "deletions": 0}
    code = {"filename": "tests/test_a.py", "additions": 5, "deletions": 0}
    assert _substance_response(200, {"files": [docs]})[0] is False
    assert _substance_response(200, {"files": []})[0] is False
    assert _substance_response(200, {"files": [docs, code]})[0] is True


def test_capped_compare_does_not_claim_no_development():
    docs = [{"filename": f"docs/{i}.md", "additions": 1, "deletions": 0}
            for i in range(300)]
    assert _substance_response(200, {"files": docs})[0] is None
    docs[-1] = {"filename": "src/a.py", "additions": 5, "deletions": 0}
    assert _substance_response(200, {"files": docs})[0] is True
