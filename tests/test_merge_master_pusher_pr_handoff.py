import pytest
from ops.taskplane.tp_pusher import _record_pr_open_result

REPO = "cxs503/TensorPlatform"
URL = "https://github.com/cxs503/TensorPlatform/pull/1733"

@pytest.mark.parametrize("initial", ["success", "none", "pending_pr_open"])
@pytest.mark.parametrize("result", [f"PR {URL}", f"PR 已开 {URL}"])
def test_existing_or_created_pr_always_awaits_its_own_ci(initial, result):
    rec = {"ci": initial, "last_pr_open_error": "previous failure"}
    _record_pr_open_result(rec, REPO, result)
    assert rec == {"ci": "awaiting_pr_ci", "pr": result}

@pytest.mark.parametrize("result", ["PR 开启失败 403 Forbidden", "PR 异常 TimeoutError", "PR https://github.com/cxs503/TensorLBM/pull/1733", "PR https://github.com/cxs503/TensorPlatform/pull/0", None])
def test_unconfirmed_pr_does_not_leave_retry_queue(result):
    rec = {"status": "pushed", "ci": "success", "pr": "old error"}
    _record_pr_open_result(rec, REPO, result)
    assert rec == {"status": "pushed", "ci": "pending_pr_open", "last_pr_open_error": result}

def test_no_ahead_is_terminal_not_retry():
    result = "无领先提交（已全在 base）不开 PR"
    rec = {"last_pr_open_error": "old error"}
    _record_pr_open_result(rec, REPO, result)
    assert rec == {"ci": "no_ahead", "pr": result}
