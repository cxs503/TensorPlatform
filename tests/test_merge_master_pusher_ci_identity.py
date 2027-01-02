"""Controlled CI observation regressions: no GitHub mutation or merge approval."""
import pytest
from ops.taskplane import tp_pusher as pusher

FULL = "cxs503/TensorPlatform"
SHA = "a" * 40
URL = f"https://github.com/{FULL}/pull/1733"

@pytest.mark.parametrize("kind,expected", [
    ("valid", "success"), ("valid_master", "success"),
    ("retargeted", "pending"), ("foreign_base", "pending"),
    ("missing_base", "pending"), ("wrong_number", "pending"),
    ("wrong_url", "pending"), ("unknown_default", "pending"),
    ("wrong_sha", "pending"), ("failure", "failure"),
    ("queued", "pending"), ("push", "success"),
])
def test_ci_observation_rebinds_handoff(monkeypatch, kind, expected):
    base = "master" if kind == "valid_master" else "main"
    pr = {"state": "open", "number": 1733, "html_url": URL,
          "head": {"ref": "agent/m123", "repo": {"full_name": FULL}, "sha": SHA},
          "base": {"ref": base, "repo": {"full_name": FULL}}}
    if kind == "retargeted": pr["base"]["ref"] = "research/other"
    elif kind == "foreign_base": pr["base"]["repo"]["full_name"] = "other/TensorPlatform"
    elif kind == "missing_base": del pr["base"]
    elif kind == "wrong_number": pr.update(number=1734, html_url=URL.replace("1733", "1734"))
    elif kind == "wrong_url": pr["html_url"] = URL.replace("1733", "1734")
    elif kind == "wrong_sha": pr["head"]["sha"] = "b" * 40
    event = "push" if kind == "push" else "pull_request"
    run = {"id": 42, "head_sha": SHA, "event": event,
           "status": "completed", "conclusion": "success", "repository": {"full_name": FULL}}
    if kind == "failure": run["conclusion"] = "failure"
    elif kind == "queued": run.update(status="queued", conclusion=None)
    called = []
    def gh(method, path, body=None):
        called.append(path)
        assert method == "GET"
        if path == f"/repos/{FULL}":
            return (403, {}) if kind == "unknown_default" else (200, {"default_branch": base})
        if path.endswith("/git/ref/heads/agent/m123"): return 200, {"object": {"sha": SHA}}
        if path.endswith("/pulls/1733"): return 200, pr
        if "/actions/runs?" in path: return 200, {"total_count": 1, "workflow_runs": [run]}
        raise AssertionError(path)
    monkeypatch.setattr(pusher, "gh", gh, raising=False)
    result, _ = pusher.ci_state(FULL, 123, SHA[:12], event=event, pr_number=1733)
    assert result == expected
    if kind in {"retargeted", "foreign_base", "missing_base", "wrong_number", "wrong_url", "unknown_default"}:
        assert not any("/actions/runs?" in path for path in called)
