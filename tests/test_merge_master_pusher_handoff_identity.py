"""Controlled PR response regressions; no GitHub writes or merge authorization."""
from copy import deepcopy
import pytest
from ops.taskplane.tp_pusher import _pr_handoff_url

FULL = "cxs503/TensorPlatform"
URL = f"https://github.com/{FULL}/pull/1733"


def response(base="main"):
    return {"state": "open", "number": 1733, "html_url": URL,
            "head": {"ref": "agent/m123", "repo": {"full_name": FULL}},
            "base": {"ref": base, "repo": {"full_name": FULL}}}


@pytest.mark.parametrize("base", ["main", "master", "release/current"])
def test_correct_branch_pair(base):
    assert _pr_handoff_url(FULL, 123, base, response(base)) == URL


def test_case_insensitive_repo_identity():
    item = response()
    item["base"]["repo"]["full_name"] = FULL.upper()
    assert _pr_handoff_url(FULL, 123, "main", item) == URL


@pytest.mark.parametrize("kind", ["research_base", "foreign_base", "foreign_head", "wrong_head", "closed", "number_bool", "number_zero", "url_number", "url_repo", "missing_repo", "missing_base", "malformed"])
def test_reject_unbound_handoff(kind):
    item = deepcopy(response())
    if kind == "research_base": item["base"]["ref"] = "research/other"
    elif kind == "foreign_base": item["base"]["repo"]["full_name"] = "cxs503/TensorLBM"
    elif kind == "foreign_head": item["head"]["repo"]["full_name"] = "other/TensorPlatform"
    elif kind == "wrong_head": item["head"]["ref"] = "agent/m124"
    elif kind == "closed": item["state"] = "closed"
    elif kind == "number_bool": item["number"] = True
    elif kind == "number_zero": item["number"] = 0
    elif kind == "url_number": item["html_url"] = URL.replace("1733", "1734")
    elif kind == "url_repo": item["html_url"] = URL.replace("TensorPlatform", "TensorLBM")
    elif kind == "missing_repo": del item["head"]["repo"]
    elif kind == "missing_base": del item["base"]
    elif kind == "malformed": item = []
    assert _pr_handoff_url(FULL, 123, "main", item) is None
