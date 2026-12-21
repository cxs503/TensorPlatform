"""Exercise the actual governor function without reading production credentials."""
import ast
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
SHA = "a" * 40


def check(name="CI", head=SHA, status="completed", conclusion="success"):
    return dict(name=name, head_sha=head, status=status, conclusion=conclusion)


@pytest.mark.parametrize("checks,total,ignore,expected", [
    ([check()], 1, [], True),
    ([], 0, [], False),
    ([check()], 1, ["CI"], False),
    ([check()], 2, [], False),
    ([check(head="b" * 40)], 1, [], False),
    ([check(status="queued", conclusion=None)], 1, [], False),
    ([check(conclusion="cancelled")], 1, [], False),
    ([check(conclusion="failure")], 1, [], False),
    ([check()], None, [], False),
    ([check(name="advisory", conclusion="failure"), check()], 2, ["advisory"], False),
    ([check(name="advisory", status="queued", conclusion=None), check()], 2, ["advisory"], False),
    ([check(name="advisory", conclusion="cancelled"), check()], 2, ["advisory"], False),
    ([check(name="advisory"), check()], 2, ["advisory"], True),
])
def test_check_evidence(checks, total, ignore, expected):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "pr_checks_green")
    def api(url):
        assert f"/commits/{SHA}/check-runs" in url
        return 200, {"check_runs": checks, "total_count": total}
    ns = {"api": api}
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(SOURCE), "exec"), ns)
    assert ns["pr_checks_green"]("TensorPlatform", SHA, ignore)[0] is expected
