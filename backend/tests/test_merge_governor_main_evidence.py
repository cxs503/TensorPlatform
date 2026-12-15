"""Run the real main ratchet function against controlled API responses."""
import ast
import re
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
SHA, OTHER = "a" * 40, "b" * 40


def run(**kwargs):
    return dict(dict(name="CI", head_sha=SHA, head_branch="main", event="push",
                     status="completed", conclusion="success"), **kwargs)


@pytest.mark.parametrize("runs,total,heads,branch_status,expected", [
    ([run()], 1, [SHA, SHA], 200, True),
    ([], 0, [SHA], 200, False),
    ([run(status="queued", conclusion=None)], 1, [SHA], 200, False),
    ([run(status="in_progress", conclusion=None)], 1, [SHA], 200, False),
    ([run(head_sha=OTHER)], 1, [SHA], 200, False),
    ([run(event="schedule")], 1, [SHA], 200, False),
    ([run(head_branch="other")], 1, [SHA], 200, False),
    ([run()], 2, [SHA], 200, False),
    ([run()], None, [SHA], 200, False),
    ([run(conclusion="failure")], 1, [SHA], 200, False),
    ([run(conclusion="cancelled")], 1, [SHA], 200, False),
    ([run(), run(conclusion="failure")], 2, [SHA], 200, False),
    ([run()], 1, [SHA, OTHER], 200, False),
    ([run()], 1, [SHA], 503, False),
    ([run()], 1, [None], 200, False),
])
def test_main_evidence(runs, total, heads, branch_status, expected):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main_green")
    remaining = iter(heads)

    def api(url):
        if url.endswith("/branches/main"):
            return branch_status, {"commit": {"sha": next(remaining)}}
        return 200, {"workflow_runs": runs, "total_count": total}

    ns = {"api": api, "re": re}
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(SOURCE), "exec"), ns)
    assert ns["main_green"]("TensorPlatform")[0] is expected
