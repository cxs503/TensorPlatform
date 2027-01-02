"""A failed pre-PR push must remain eligible for observation, not merging."""
import ast

from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "ops/taskplane/tp_pusher.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
MAIN = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "main")
GATE = next(n.test for n in ast.walk(MAIN) if isinstance(n, ast.If)
            and 'rec.get(\'status\') == \'pushed\'' in ast.unparse(n.test)
            and 'awaiting_pr_ci' in ast.unparse(n.test))
RED = "CI 红，未开 PR（分支保留待修）"


@pytest.mark.parametrize("record,expected", [
    ({"status": "pushed", "ci": "red", "pr": RED, "pushed_at": 101}, True),
    ({"status": "pushed", "ci": "red", "pr": RED, "pushed_at": 99}, False),
    ({"status": "pushed", "ci": "red", "pr": RED}, False),
    ({"status": "pushed", "ci": "red", "pr": RED, "pushed_at": "bad"}, False),
    ({"status": "pushed", "ci": "red", "pr": "legacy", "pushed_at": 101}, False),
    ({"status": "pushed", "ci": "awaiting_pr_ci", "pr": "PR url"}, True),
    ({"status": "pushed", "ci": "observed_pr_ci_green", "pr": "PR url"}, False),
    ({"status": "pushed"}, True),
    ({"status": "skipped", "ci": "red", "pr": RED, "pushed_at": 101}, False),
])
def test_active_queue_gate(record, expected):
    assert eval(compile(ast.Expression(GATE), str(SOURCE), "eval"),
                {"rec": record, "LEGACY_CUTOFF": 100}) is expected


@pytest.mark.parametrize("ci,age,record,expected", [
    ("none", 2000, {"ci": "red"}, True),
    ("none", 2000, {}, False),
    ("none", 100, {}, True),
    ("success", 2000, {"ci": "red"}, False),
])
def test_no_evidence_cannot_erase_known_failure(ci, age, record, expected):
    guard = next(n.test for n in ast.walk(MAIN) if isinstance(n, ast.If)
                 and "ci == 'none'" in ast.unparse(n.test) and "age < 1800" in ast.unparse(n.test))
    assert eval(compile(ast.Expression(guard), str(SOURCE), "eval"),
                {"ci": ci, "age": age, "rec": record}) is expected


@pytest.mark.parametrize("record,expected", [
    ({"ci": "red", "pr": RED, "last_push_ci_failure": "run-1"}, True),
    ({"ci": "red", "pr": RED, "last_push_ci_failure": "run-2"}, False),
    ({"ci": "red", "pr": RED}, False),
])
def test_unchanged_failure_does_not_consume_write_budget(record, expected):
    branch = next(n for n in ast.walk(MAIN) if isinstance(n, ast.If)
                  and ast.unparse(n.test) == "ci == 'failure'")
    first = branch.body[0]
    unchanged = isinstance(first, ast.If) and eval(
        compile(ast.Expression(first.test), str(SOURCE), "eval"),
        {"rec": record, "run_url": "run-1"})
    assert bool(unchanged) is expected
    if unchanged:
        assert isinstance(first.body[0], ast.Continue)
