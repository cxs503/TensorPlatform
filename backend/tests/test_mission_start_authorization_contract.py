"""Source-level regression for the start endpoint's authorization/locking contract.

This is a static contract test, not a PostgreSQL concurrency or API integration test.
"""
import ast
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "api" / "tensor_missions.py"


def _function(name):
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return node, ast.get_source_segment(source, node)


def test_start_authorizes_before_any_database_mutation():
    node, source = _function("start_mission")
    first = node.body[0]
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
        first = node.body[1]
    assert isinstance(first, ast.Assign)
    assert isinstance(first.value, ast.Call)
    assert isinstance(first.value.func, ast.Name)
    assert first.value.func.id == "_authorize_agent"
    assert [ast.unparse(arg) for arg in first.value.args] == [
        "db", "mission_id", "body.claim_token", "user"
    ]
    assert source.index('row["status"] != "claimed"') < source.index("UPDATE tensor_dev_missions")
    assert source.index("verify_frozen_acceptance_criteria(") < source.index("UPDATE tensor_dev_missions")


def test_shared_authorizer_locks_and_checks_identity():
    _, source = _function("_authorize_agent")
    for required in (
        "require_factory_agent(user)",
        "FOR UPDATE",
        "resolved_org(None, user, db)",
        'row["claimed_user_id"] != user["id"]',
        'str(row["claim_token"]) != claim_token',
    ):
        assert required in source
