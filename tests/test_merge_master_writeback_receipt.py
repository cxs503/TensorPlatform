import copy

import pytest

from tools.merge_master.writeback_receipt import confirmed_writeback


ARGS = dict(mission_id=42, state="merged", repo="TensorPlatform", pr=1704, sha="a" * 40)


def response():
    return {"status": 200, "json": {"id": 42, "status": "succeeded", "pr_gate": {
        "state": "merged", "repo": "TensorPlatform", "pr": 1704, "sha": "a" * 40}}}


def test_exact_response_and_case_insensitive_repo():
    r = response()
    assert confirmed_writeback(r, **ARGS)
    r["json"]["pr_gate"]["repo"] = "tensorplatform"
    assert confirmed_writeback(r, **ARGS)


@pytest.mark.parametrize("path,value", [
    (("status",), 409), (("json",), None), (("json",), []),
    (("json", "id"), 43), (("json", "id"), True),
    (("json", "status"), "awaiting_pr_merge"),
    (("json", "pr_gate"), None),
    (("json", "pr_gate", "state"), "open"),
    (("json", "pr_gate", "repo"), "TensorPhysics"),
    (("json", "pr_gate", "pr"), "1704"),
    (("json", "pr_gate", "sha"), "b" * 40),
])
def test_unconfirmed_receipt(path, value):
    r = copy.deepcopy(response())
    target = r
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert not confirmed_writeback(r, **ARGS)


def test_missing_sha_and_empty_success_body():
    r = response()
    del r["json"]["pr_gate"]["sha"]
    assert not confirmed_writeback(r, **ARGS)
    assert not confirmed_writeback({"status": 200, "json": {}}, **ARGS)
    assert not confirmed_writeback(None, **ARGS)


@pytest.mark.parametrize("state,status", [("open", "awaiting_pr_merge"), ("closed", "failed")])
def test_other_lifecycle_states(state, status):
    r = response()
    r["json"]["status"] = status
    r["json"]["pr_gate"].update(state=state, sha=None)
    assert confirmed_writeback(r, **dict(ARGS, state=state, sha=None))


@pytest.mark.parametrize("sha", [None, "", "a" * 7, "0" * 40, "0" * 64, "g" * 40, True, 123])
def test_merged_receipt_requires_real_commit_identity(sha):
    r = response()
    r["json"]["pr_gate"]["sha"] = sha
    assert not confirmed_writeback(r, **dict(ARGS, sha=sha))


def test_merged_receipt_accepts_full_sha256_identity():
    sha = "b" * 64
    r = response()
    r["json"]["pr_gate"]["sha"] = sha
    assert confirmed_writeback(r, **dict(ARGS, sha=sha))
