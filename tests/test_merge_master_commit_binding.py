"""Commit identity comparisons; no live merge or scientific claim."""
import pytest
from tools.merge_master.commit_binding import binding_status, declared_sha


@pytest.mark.parametrize("value, expected", [
    (None, None), ("", None), ("A" * 40, "a" * 40),
    ("0" * 40, ""), ("a" * 39, ""), ("g" * 40, ""),
    (True, ""), (42, ""), ({"sha": "a" * 40}, ""),
])
def test_declared_sha(value, expected):
    assert declared_sha(value) == expected


@pytest.mark.parametrize("declared, current, expected", [
    (None, "a" * 40, "missing"), ("", "a" * 40, "invalid"),
    ("a" * 40, "A" * 40, "matched"),
    ("a" * 40, "b" * 40, "mismatch"),
    ("a" * 40, "", "current_unavailable"),
])
def test_binding_status(declared, current, expected):
    assert binding_status(declared, current) == expected
