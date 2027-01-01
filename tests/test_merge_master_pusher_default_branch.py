"""Pure metadata validation and source wiring checks; no live GitHub writes."""
import ast
import inspect
import pytest
from ops.taskplane import tp_pusher


@pytest.mark.parametrize("branch", ["main", "master", "release/current"])
def test_authoritative_default_branch(branch):
    assert tp_pusher._branch_from_response(200, {"default_branch": branch}) == branch


@pytest.mark.parametrize("status,data", [(403, {}), (503, {"default_branch": "main"}),
    (200, {}), (200, None), (200, {"default_branch": ""}),
    (200, {"default_branch": 3}), (200, {"default_branch": " main"})])
def test_unknown_default_is_not_a_main_fallback(status, data):
    with pytest.raises(ValueError):
        tp_pusher._branch_from_response(status, data)


def test_substance_uses_authoritative_default_branch():
    tree = ast.parse(inspect.getsource(tp_pusher.substance))
    assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
               and n.func.id == "_default_branch" for n in ast.walk(tree))
    assert not any(isinstance(n, ast.Constant) and isinstance(n.value, str)
                   and "/compare/main..." in n.value for n in ast.walk(tree))


def test_default_lookup_does_not_cache_or_guess():
    tree = ast.parse(inspect.getsource(tp_pusher._default_branch))
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name)}
    assert {"gh", "_branch_from_response"} <= calls
    assert not any(isinstance(n, ast.Name) and n.id == "_DEF" for n in ast.walk(tree))
